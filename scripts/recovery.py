"""Read a private Klipper-Backup snapshot without checking out executable files."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

PREFIX = "printer_data/config/"
CONFIGS = (
    "printer.cfg", "gcode_macro.cfg", "printer_params.cfg", "sensorless.cfg",
    "box.cfg", "fw_retract.cfg", "ssh_rescue.cfg", "klipper_backup.cfg",
    "moonraker.conf", "Helper-Script/variables.cfg", "Helper-Script/KAMP/KAMP_Settings.cfg",
)


def fetch(api, settings, expected=None):
    text = settings.decode()
    def setting(key):
        matches = re.findall(r"(?m)^" + key + r"=([^\r\n]+)$", text)
        api.require(len(matches) == 1, "Missing or duplicate backup setting: " + key)
        value = matches[0].strip().strip(chr(39) + chr(34))
        api.require(re.fullmatch(r"[a-zA-Z0-9_.-]+", value), "Invalid backup setting: " + key)
        return value

    owner = setting("github_username")
    name = setting("github_repository")
    branch = setting("branch_name")
    url = "https://github.com/" + owner + "/" + name + ".git"
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", KB_GITHUB_TOKEN=setting("github_token"))
    # Use the same HTTPS credential helper as Klipper-Backup. Never put the token in the URL.
    helper = '!f() { echo username=x-access-token; echo "password=$KB_GITHUB_TOKEN"; }; f'
    with tempfile.TemporaryDirectory(dir=str(api.DATA)) as temp:
        def git(*args):
            result = subprocess.run(["git", "-c", "credential.helper=", "-c",
                                     "credential.helper=" + helper, *args], cwd=temp,
                                    env=env, capture_output=True, timeout=90)
            api.require(result.returncode == 0, "Cannot read the configured GitHub backup (" + args[0] + ").")
            return result.stdout
        git("init", "-q")
        git("fetch", "--depth=1", "--no-tags", url, "refs/heads/" + branch)
        commit = git("rev-parse", "FETCH_HEAD").decode().strip()
        api.require(not expected or expected == commit, "Backup changed after preflight. Review before restoring.")
        files = {}
        for entry in git("ls-tree", "-r", "-z", "FETCH_HEAD", "--", PREFIX).split(b"\0"):
            if not entry:
                continue
            info, path = entry.split(b"\t", 1)
            name = path.decode()[len(PREFIX):]
            if name not in CONFIGS:
                continue
            mode, kind, oid = info.decode().split()
            api.require(mode == "100644" and kind == "blob", "Unexpected backup file type: " + name)
            api.require(int(git("cat-file", "-s", oid)) <= 1024 * 1024, "Oversized backup file: " + name)
            data = git("cat-file", "blob", oid)
            api.require(b"\0" not in data and data.strip(), "Invalid backup file: " + name)
            data.decode("utf-8")
            files[api.CFG / name] = data
    for name in ("printer.cfg", "gcode_macro.cfg", "box.cfg", "moonraker.conf"):
        api.require(api.CFG / name in files, "Missing backup file: " + name)
    api.require(api.sections(files[api.CFG / "box.cfg"].decode(), "[box]"), "Missing CFS configuration.")
    return commit, files


def prepare(api, files):
    """Keep printer settings while dropping update entries for software absent after reset."""
    result = dict(files)
    moon = result[api.MOON].decode()
    for name in ("helixscreen", "klipper-backup"):
        title = "[update_manager " + name + "]"
        if api.sections(moon, title):
            moon = api.replace(moon, title, "")
    result[api.MOON] = moon.encode()
    for path in result:
        api.require(not path.is_symlink() and api.CFG.resolve() in path.resolve().parents,
                    "Unsafe restore destination: " + str(path))
    return result
