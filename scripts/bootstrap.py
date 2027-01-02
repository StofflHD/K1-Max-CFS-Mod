"""Optional first-time setup for a stock, rooted K1 Max. Never replace an existing stack."""
import os
import re
import sys
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

from bundled import package
from setup import CFG, DATA, ROOT, REPO, TEST, require, service, write, check_git

PACKAGES = ("moonraker.tar.gz", "nginx.tar.gz", "fluidd.zip")


def extract(path, directory):
    if path.name == "fluidd.zip":
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                require(not name.startswith("/") and ".." not in name.split("/"), "Invalid ZIP path.")
            archive.extractall(directory / "fluidd")
        require((directory / "fluidd/index.html").is_file(), "Missing Fluidd index.")
        return
    root = path.name.split(".")[0]
    with tarfile.open(path) as archive:
        for entry in archive:
            require(entry.name.split("/")[0] == root and ".." not in entry.name.split("/"),
                    "Invalid archive path.")
            if entry.issym():
                require(entry.linkname == "python3" or
                        (entry.linkname.startswith("/usr/lib/python3.8/") and ".." not in entry.linkname),
                        "Unexpected link in runtime.")
            else:
                require(entry.isfile() or entry.isdir(), "Unexpected runtime entry.")
        archive.extractall(directory)


def check_stack():
    check_git()
    require((CFG / "box.cfg").is_file() and (CFG / "printer.cfg").is_file(),
            "Official CFS firmware required.")
    require((ROOT / "usr/lib/python3.8").is_dir(), "K1 Python 3.8 runtime required.")
    for name in (*PACKAGES, "ffmpeg"):
        package(name)
    destinations = {
        CFG / "moonraker.conf": REPO / "files/moonraker/moonraker.conf",
        DATA / "printer_data/moonraker.asvc": REPO / "files/moonraker/moonraker.asvc",
        **{ROOT / "usr/bin" / name: REPO / "files/fixes" / name
           for name in ("sudo", "systemctl", "supervisorctl")},
    }
    for name in ("S50nginx", "S56moonraker_service"):
        destinations[ROOT / "etc/init.d" / name] = REPO / "files/services" / name
    directories = [DATA / name for name in ("moonraker", "nginx", "fluidd")]
    for path in list(destinations) + directories:
        require(not path.exists() and not path.is_symlink(),
                "Already present: %s. Use the existing installation." % path)
    require(shutil.disk_usage(str(DATA)).free >= 250 * 1024**2, "At least 250 MiB free storage required.")
    return destinations, directories


def install_stack():
    require(not TEST, "Live bootstrap is disabled in test mode.")
    destinations, directories = check_stack()
    with tempfile.TemporaryDirectory(dir=str(DATA)) as temp:
        staging = Path(temp)
        for name in PACKAGES:
            print("Verifying and extracting", name, flush=True)
            extract(package(name), staging)
        for directory in directories:
            require((staging / directory.name).is_dir(), "Incomplete runtime.")
        for directory in directories:
            (staging / directory.name).rename(directory)
        for path, source in destinations.items():
            write(path, source.read_bytes(), 0o755 if path.name in
                  ("S50nginx", "S56moonraker_service", "supervisorctl", "sudo", "systemctl") else 0o644)
    service("S50nginx", "start")
    service("S56moonraker_service", "start")
    print("Stack installed. Check Fluidd on port 4408 and Klipper Ready before continuing.")


def backup_settings(prompt=False, supplied=None):
    """Reuse the local profile or collect new credentials only on an interactive install."""
    env = DATA / "klipper-backup/.env"
    require(not env.is_symlink(), "Refusing linked backup credentials.")
    if env.is_file():
        text = env.read_text()
    elif supplied is not None:
        text = supplied.decode("utf-8")
    else:
        text = (REPO / "scripts/klipper-backup.env.example").read_text()
        if not prompt:
            require(sys.stdin.isatty(), "Provide a private Klipper-Backup .env or run the menu interactively.")
            print("GitHub backup credentials will be requested during installation.")
            return None
        import getpass
        require(sys.stdin.isatty() and sys.stderr.isatty(), "Use an interactive terminal for backup credentials.")
        for key, label in (("github_username", "GitHub owner"), ("github_repository", "Private repository name"),
                           ("github_token", "GitHub token")):
            value = getpass.getpass(label + ": ") if key == "github_token" else input(label + ": ")
            require(re.fullmatch(r"[A-Za-z0-9_.-]+", value), "Invalid GitHub backup setting.")
            text = re.sub(r"(?m)^" + key + r"=.*$", key + "=" + value, text)
    values = dict(re.findall(r"(?m)^(github_(?:token|username|repository))=(.+)$", text))
    for key in ("github_token", "github_username", "github_repository"):
        value = values.get(key, "").strip().strip("\"'")
        require(value and not value.startswith(("DEIN_", "YOUR_")),
                "Complete the private backup settings before enabling automatic uploads.")
    return text.encode()


def backup_setup(settings=None):
    require(not TEST, "GitHub backup setup is disabled in test mode.")
    check_git()
    if settings is None:
        from setup import idle
        idle()
    folder = DATA / "klipper-backup"
    require(not (CFG / ".git").exists(), "Existing config Git directory. Review before enabling backup.")
    require(not folder.is_symlink() and (not folder.exists() or (folder / "script.sh").is_file()),
            "Incomplete Klipper-Backup installation. Review the existing directory.")
    import entware
    import setup
    entware.prepare(setup)
    entware.install_packages(setup, "bash", "rsync", "jq", "curl", "coreutils-readlink", "flock")
    if not folder.exists():
        with tempfile.TemporaryDirectory(dir=str(DATA)) as temp:
            stage = Path(temp) / "backup"
            stage.mkdir()
            with tarfile.open(package("klipper-backup.tar.gz")) as archive:
                for entry in archive:
                    require((entry.isfile() or entry.isdir()) and not entry.name.startswith("/")
                            and ".." not in entry.name.split("/"), "Invalid backup package path.")
                archive.extractall(stage)
            require((stage / "script.sh").is_file(), "Missing backup script.")
            stage.rename(folder)
    env = folder / ".env"
    if not env.exists():
        write(env, settings or (REPO / "scripts/klipper-backup.env.example").read_bytes(), 0o600)
    if settings is None:
        print("Configure the private .env file locally, then enable backup in the install menu.")
    else:
        print("Klipper-Backup is ready.")


if __name__ == "__main__":
    import sys
    try:
        require(len(sys.argv) == 2 and sys.argv[1] in ("stack", "backup"), "Choose stack or backup.")
        require(os.geteuid() == 0, "Run as root.")
        (install_stack if sys.argv[1] == "stack" else backup_setup)()
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError, zipfile.BadZipFile) as error:
        sys.exit("ERROR: " + str(error))
