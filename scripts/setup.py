"""Install the CFS-only profile. Python 3.8, standard library only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
import fcntl
import urllib.request
import extensions
import entware

REPO = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("K1MC_ROOT", "/")).resolve()
TEST = "K1MC_ROOT" in os.environ
if TEST and ROOT == Path("/"):
    raise SystemExit("Invalid test root")
DATA = ROOT / "usr/data"
CFG = DATA / "printer_data/config"
EXTRAS = ROOT / "usr/share/klipper/klippy/extras"
KAMP = CFG / "Helper-Script/KAMP"
PRINTER = CFG / "printer.cfg"
MACROS = CFG / "gcode_macro.cfg"
MOON = CFG / "moonraker.conf"
BACKUPS = DATA / "K1-Max-CFS-Mod-backup"
STATE = BACKUPS / "installed.json"
ORIGIN = "https://github.com/StofflHD/K1-Max-CFS-Mod.git"
BRANCH = "k1-cfs"
NAME = "K1-Max-CFS-Mod"
# Original K1-Max-CFS bridge from cf6822c. Only this known predecessor is migratable.
LEGACY_BRIDGE = "324c88fc004c121e4725176473bc54bb536802ec83edf19ad593d0fed66199d2"
MODULES = ("virtual_pins.py", "gcode_shell_command.py", "cfs_afc_bridge.py")
KAMP_FILES = ("Start_Print.cfg", "Adaptive_Meshing.cfg", "Line_Purge.cfg", "Smart_Park.cfg")
START = "[gcode_macro START_PRINT]"
BRIDGE = "[cfs_afc_bridge]"
BOX = "[include box.cfg]"
SETTINGS = "[include Helper-Script/KAMP/KAMP_Settings.cfg]"
UPDATE = "[update_manager K1-Max-CFS-Mod]"
RESET = "SET_GCODE_VARIABLE MACRO=START_PRINT VARIABLE=skip_first_tool VALUE=0"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def query(path):
    with urllib.request.urlopen("http://127.0.0.1:7125/" + path, timeout=5) as response:
        return json.load(response)["result"]


def print_state():
    if TEST:
        return os.environ.get("K1MC_PRINT_STATE", "unknown")
    try:
        return query("printer/objects/query?print_stats=state")["status"]["print_stats"]["state"]
    except (OSError, KeyError, ValueError, TypeError):
        return "unknown"


def idle():
    state = print_state()
    require(state in ("standby", "complete", "cancelled"),
            "Cannot confirm an idle printer (state: %s)." % state)


def check_git():
    if TEST:
        return
    require(REPO == DATA / NAME, "Install the checkout in /usr/data/" + NAME)
    for args, expected in ((["remote", "get-url", "origin"], ORIGIN),
                           (["symbolic-ref", "--short", "HEAD"], BRANCH),
                           (["status", "--porcelain"], "")):
        actual = subprocess.check_output(["git", "-C", str(REPO)] + args, text=True).strip()
        require(actual == expected, "Check the Git origin, branch and local changes.")


def read(path):
    return path.read_text(encoding="utf-8")


def sections(text, title):
    pattern = r"(?m)^[ \t]*" + re.escape(title) + r"[ \t]*(?:[#;].*)?$"
    starts = list(re.finditer(pattern, text, re.I))
    require(len(starts) <= 1, "Duplicate section: " + title)
    if not starts:
        return None
    start = starts[0].start()
    next_header = re.search(r"(?m)^[ \t]*\[", text[starts[0].end():])
    end = starts[0].end() + next_header.start() if next_header else len(text)
    return start, end


def section(text, title):
    bounds = sections(text, title)
    require(bounds, "Missing section: " + title)
    return text[slice(*bounds)]


def replace(text, title, value):
    start, end = sections(text, title)
    return text[:start] + value + text[end:]


def enable_macro(text, title, before, after):
    body = section(text, title)
    if after in body:
        return text
    require(body.count(before) == 1, "Unsupported macro layout: " + title)
    return replace(text, title, body.replace(before, after))


def macros(text):
    if sections(text, START):
        body = section(text, START)
        require("gcode:" in body and "CX_PRINT_DRAW_ONE_LINE" in body,
                "Custom START_PRINT detected. Review it before installation.")
        text = replace(text, START, "".join("# " + line if line.strip() else line
                                             for line in body.splitlines(True)))
    prepared = "[gcode_macro PRINT_PREPARED]"
    body = section(text, prepared)
    if "print prepared (ignored - full preparation will run)" not in body:
        original = 'SET_GCODE_VARIABLE MACRO=START_PRINT VARIABLE=prepare VALUE=1'
        require(body.count(original) == 1, "Unsupported PRINT_PREPARED layout.")
        text = replace(text, prepared, body.replace(original, "# Original: " + original).replace(
            '{action_respond_info("print prepared")}',
            '{action_respond_info("print prepared (ignored - full preparation will run)")}'))
    return enable_macro(text, "[gcode_macro END_PRINT_NO_M84]", "  BOX_END\n",
                        "  " + RESET + "\n  BOX_END\n")


def printer(text, options):
    require(sections(text, BOX), "Missing [include box.cfg].")
    require(not re.search(r"(?im)^\s*\[include .*M600-support.*\]", text),
            "Remove M600 Support before installing. It conflicts with CFS RESUME.")
    require(not sections(text, START), "Custom START_PRINT in printer.cfg.")
    require(sections(text, "[include gcode_macro.cfg]"), "Missing gcode_macro.cfg include.")
    for title in ("[virtual_pins]", "[respond]", SETTINGS):
        if not sections(text, title):
            text = title + "\n" + text
    if not sections(text, "[exclude_object]"):
        text = "[exclude_object]\n" + text
    # Keep manual bridge options, even if the old block is below box.cfg.
    bridge = section(text, BRIDGE) if sections(text, BRIDGE) else BRIDGE + "\n"
    if sections(text, BRIDGE):
        text = replace(text, BRIDGE, "")
    text = re.sub(r"(?m)^# (?:>>>|<<<) K1-Max-CFS:.*\n|^# must come (?:BEFORE|AFTER) box\.cfg .*\n", "", text)
    includes = ["cfs_tool_skip.cfg", "cfs_slots.cfg"]
    for name in ("ssh_rescue.cfg", "klipper_backup.cfg"):
        if name in options or sections(text, "[include %s]" % name):
            includes.append(name)
    for name in includes:
        title = "[include %s]" % name
        if sections(text, title):
            text = re.sub(r"(?m)^[ \t]*" + re.escape(title) + r"[ \t]*(?:#.*)?\n", "", text)
    anchor = re.search(r"(?m)^\[include box\.cfg\][ \t]*(?:#.*)?$", text)
    require(anchor, "Unsupported box.cfg include.")
    lines = "".join("[include %s]\n" % f for f in includes)
    return text[:anchor.start()] + bridge.rstrip() + "\n" + BOX + "\n" + lines.rstrip() + text[anchor.end():]


def moonraker(text):
    if not sections(text, "[update_manager]"):
        text = text.rstrip() + "\n\n[update_manager]\nenable_system_updates: False\n"
    if not sections(text, "[file_manager]"):
        text = text.rstrip() + "\n\n[file_manager]\n"
    body = section(text, "[file_manager]")
    setting = r"(?im)^[ \t]*enable_object_processing[ \t]*[:=].*$"
    if re.search(setting, body):
        body = re.sub(setting, "enable_object_processing: True", body)
    else:
        body = body.rstrip() + "\nenable_object_processing: True\n\n"
    text = replace(text, "[file_manager]", body)
    block = ("%s\ntype: git_repo\nchannel: dev\npath: /usr/data/%s\norigin: %s\n"
             "primary_branch: %s\nis_system_service: False\n" % (UPDATE, NAME, ORIGIN, BRANCH))
    if sections(text, UPDATE):
        end = sections(text, UPDATE)[1]
        return replace(text, UPDATE, block + ("\n" if end < len(text) else ""))
    return text.rstrip() + "\n\n" + block


def plan(args, fresh=False):
    for path in (PRINTER, MACROS, CFG / "box.cfg"):
        require(path.is_file(), "Missing: " + str(path))
    require(EXTRAS.is_dir(), "Klipper extras directory missing.")
    options = set()
    if args.ssh:
        options.add("ssh_rescue.cfg")
    if args.backup:
        options.add("klipper_backup.cfg")
        from bootstrap import backup_settings
        backup_settings(supplied=getattr(args, "backup_input", None))
        require(not (CFG / ".git").exists(), "Existing configuration Git directory. Review before enabling backup.")
    restored = getattr(args, "restored", {})
    def config(path):
        return restored[path].decode() if path in restored else read(path)

    updated = printer(config(PRINTER), options)
    files = dict(restored)
    files[PRINTER] = updated.encode()
    files[MACROS] = macros(config(MACROS)).encode()
    moon = read(REPO / "files/moonraker/moonraker.conf") if fresh and MOON not in restored else config(MOON)
    files[MOON] = moonraker(moon).encode()
    for name in MODULES:
        path = EXTRAS / name
        if name != "cfs_afc_bridge.py" and path.is_file():
            if not (path.is_symlink() and str(path.resolve()).startswith("/usr/data/helper-script/files/")
                    and path.read_bytes() == (REPO / "klippy/extras" / name).read_bytes()):
                continue
        if name == "cfs_afc_bridge.py" and path.is_file() and not path.is_symlink():
            existing = path.read_bytes()
            require(existing == (REPO / "klippy/extras" / name).read_bytes() or
                    hashlib.sha256(existing).hexdigest() == LEGACY_BRIDGE,
                    "Existing bridge differs. Save it before installing.")
        files[path] = REPO / "klippy/extras" / name
    for name in KAMP_FILES:
        files[KAMP / name] = REPO / "files/kamp" / name
    prusa = KAMP / "Prusa_Slicer.cfg"
    source = REPO / "files/kamp/Prusa_Slicer.cfg"
    if not prusa.exists() or (prusa.is_symlink() and prusa.read_bytes() == source.read_bytes()):
        files[prusa] = source
    settings = KAMP / "KAMP_Settings.cfg"
    if settings not in restored and not settings.exists():
        files[settings] = (REPO / "files/kamp/KAMP_Settings.cfg").read_bytes()
    else:
        existing = config(settings)
        if sections(existing, "[respond]"):
            files[settings] = re.sub(r"(?m)^\[respond\].*\n", "", existing).encode()
        for name in KAMP_FILES:
            require(sections(existing, "[include %s]" % name),
                    "Missing KAMP include: " + name)
    for name in ("cfs_tool_skip.cfg", "cfs_slots.cfg", "ssh_rescue.cfg", "klipper_backup.cfg"):
        if sections(updated, "[include %s]" % name):
            target = CFG / name
            # Existing optional macros may contain local commands and backup settings.
            if name in ("ssh_rescue.cfg", "klipper_backup.cfg") and (target.is_file() or target in restored):
                continue
            files[target] = REPO / "config" / name
    if args.helixscreen:
        path = CFG / "helixscreen/settings.json"
        data = json.loads(read(path))
        data.setdefault("display", {})["gcode_render_mode"] = 3
        files[path] = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()
    if args.timezone:
        require((ROOT / "usr/share/zoneinfo/Europe/Berlin").is_file(), "Missing Europe/Berlin timezone.")
        files[ROOT / "etc/localtime"] = Path("/usr/share/zoneinfo/Europe/Berlin")
    if getattr(args, "fresh", False):
        for name in ("web-server", "Monitor"):
            stock = ROOT / "usr/bin" / name
            if stock.is_file():
                files[stock] = None
    extensions.add_profile(sys.modules[__name__], files)
    extensions.fluidd_logos(sys.modules[__name__], files)
    files[MOON] = extensions.protect_fluidd(sys.modules[__name__], files[MOON].decode()).encode()
    return files


def snapshot(path):
    if path.is_symlink():
        return Path(os.readlink(path))
    if path.is_file():
        return path.read_bytes()
    require(not path.exists(), "Unexpected directory: " + str(path))
    return None


def fingerprint(value):
    if isinstance(value, Path):
        return "link:" + str(value)
    if value is None:
        return "absent"
    return hashlib.sha256(value).hexdigest()


def write(path, value, mode=0o644):
    if value is None:
        if path.is_symlink() or path.is_file():
            path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(path.parent)) as tmp:
        staged = Path(tmp) / "new"
        if isinstance(value, Path):
            staged.symlink_to(value)
        else:
            staged.write_bytes(value)
            staged.chmod(mode)
        os.replace(str(staged), str(path))


def mode(path):
    return stat.S_IMODE(path.stat().st_mode) if path.is_file() and not path.is_symlink() else 0o644


def load_state():
    return json.loads(read(STATE)) if STATE.is_file() else {}


def safe_path(key):
    path = ROOT / key
    require(not Path(key).is_absolute() and ".." not in Path(key).parts,
            "Invalid backup path.")
    parent = path.parent.resolve()
    require(parent == ROOT or ROOT in parent.parents, "Backup path outside printer root.")
    return path


def save_backup(path, value, directory):
    record = {"mode": mode(path)}
    if isinstance(value, Path):
        record["link"] = str(value)
    elif value is not None:
        target = directory / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(value)
        record["file"] = str(target.relative_to(BACKUPS))
        record["sha256"] = fingerprint(value)
    return record


def restore(record):
    if "link" in record:
        return Path(record["link"])
    if "file" in record:
        source = BACKUPS / record["file"]
        require(BACKUPS in source.resolve().parents, "Invalid backup record.")
        value = source.read_bytes()
        require(fingerprint(value) == record["sha256"], "Backup checksum mismatch.")
        return value
    return None


def service(name, action):
    if not TEST:
        subprocess.run([str(ROOT / "etc/init.d" / name), action], check=True, timeout=30)


def wait_ready(timeout=75):
    """Wait for a live Moonraker connection, not just an init script exit code."""
    deadline = time.monotonic() + timeout
    last = "unreachable"
    while time.monotonic() < deadline:
        try:
            last = query("server/info").get("klippy_state", "unknown")
            if last == "ready":
                return
            require(last not in ("error", "shutdown"),
                    "Klipper reported %s. Check klippy.log before printing." % last)
        except (OSError, KeyError, json.JSONDecodeError):
            pass
        time.sleep(1)
    raise ValueError("Services did not become ready (%s). Check Moonraker and Klipper logs." % last)


def restart_services():
    if TEST:
        return
    # The K1 init script can return 1 from restart and leave a stale PID.
    # Stop and start separately, then verify the HTTP endpoint.
    service("S56moonraker_service", "stop")
    time.sleep(7)
    service("S56moonraker_service", "start")
    wait_ready()
    idle()
    req = urllib.request.Request("http://127.0.0.1:7125/printer/restart", method="POST")
    with urllib.request.urlopen(req, timeout=20) as response:
        require(json.load(response).get("result") == "ok", "Klipper restart rejected.")
    time.sleep(2)
    wait_ready()
    idle()


def verify_profile():
    if TEST:
        return
    objects = query("printer/objects/list")["objects"]
    required = ("cfs_afc_bridge", "AFC", "box", "gcode_macro CFS_SLOTS",
                "gcode_macro START_PRINT", "gcode_macro KAMP_BED_MESH_SETTINGS")
    require(all(name in objects for name in required), "Missing active Klipper objects.")
    commands = query("printer/gcode/help")
    require("CFS_PRECHECK_FILAMENT" in commands and "CFS_AFC_STATUS" in commands,
            "Missing CFS bridge commands.")
    for attempt in range(20):
        status = query("machine/update/status")["version_info"].get(NAME, {})
        if status.get("is_valid") and not status.get("is_dirty"):
            break
        time.sleep(1)
    else:
        raise ValueError("Moonraker has not validated the checkout. Check Update Manager.")
    for command in ("BEEP", "M106", "M141", "SCREWS_CALIBRATION", "INPUT_SHAPER_CALIBRATION",
                    "WARMUP", "TIMELAPSE_TAKE_FRAME"):
        require(command in commands, "Missing Klipper command: " + command)
    require("timelapse" in query("server/info").get("components", []), "Timelapse is not loaded.")
    print("Verified: Klipper Ready, CFS commands, extensions and Moonraker update entry.")


def sync_moonraker_baseline(record, current):
    """Retain unrelated edits made after the initial setup, including on removal."""
    import difflib
    original = restore(record)
    require(isinstance(original, bytes), "No original Moonraker configuration.")
    text = original.decode()
    expected = moonraker(text)
    if fingerprint(expected.encode()) != record["installed"]:
        # New profiles also introduce Timelapse if no existing section is present.
        if not sections(expected, "[timelapse]"):
            expected = expected.rstrip() + "\n\n" + extensions.TIMELAPSE
    protected = fingerprint(expected.encode()) != record["installed"]
    if protected:
        expected = extensions.protect_fluidd(sys.modules[__name__], expected)
    renderer = fingerprint(expected.encode()) != record["installed"]
    if renderer:
        expected = extensions.timelapse_renderer(sys.modules[__name__], expected)
    require(fingerprint(expected.encode()) == record["installed"],
            "Moonraker configuration differs from the managed baseline.")
    live = current.decode()
    for title in (UPDATE, "[file_manager]", "[timelapse]"):
        if sections(expected, title):
            require(sections(live, title) and section(expected, title).strip() == section(live, title).strip(),
                    "Managed Moonraker section changed: " + title)
    old = text.splitlines(True)
    installed = expected.splitlines(True)
    actual = live.splitlines(True)
    source = difflib.SequenceMatcher(None, old, installed, autojunk=False)
    mapping = {}
    for a, b, size in source.get_matching_blocks():
        for i in range(size):
            mapping[b + i] = a + i
    edits = []
    for tag, a, b, c, d in difflib.SequenceMatcher(None, installed, actual, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if a == b:
            require(a in mapping and a > 0 and a - 1 in mapping and mapping[a] == mapping[a - 1] + 1,
                    "Ambiguous Moonraker insertion. Review configuration first.")
            start = end = mapping[a]
        else:
            require(all(i in mapping for i in range(a, b)) and mapping[b - 1] - mapping[a] == b - a - 1,
                    "Moonraker change overlaps installer settings.")
            start, end = mapping[a], mapping[b - 1] + 1
        edits.append((start, end, actual[c:d]))
    for start, end, values in reversed(edits):
        old[start:end] = values
    restored = "".join(old)
    reproduced = moonraker(restored)
    if sections(expected, "[timelapse]") and not sections(reproduced, "[timelapse]"):
        reproduced = reproduced.rstrip() + "\n\n" + extensions.TIMELAPSE
    if protected:
        reproduced = extensions.protect_fluidd(sys.modules[__name__], reproduced)
    if renderer:
        reproduced = extensions.timelapse_renderer(sys.modules[__name__], reproduced)
    require(reproduced == live, "Cannot safely merge the modified Moonraker configuration.")
    return restored.encode()


def verify_managed(state, allow_fluidd_update=False):
    rebased = None
    for key, record in state.items():
        path = safe_path(key)
        if allow_fluidd_update and path.parent == DATA / "fluidd":
            continue
        value = snapshot(path)
        if fingerprint(value) == record["installed"]:
            continue
        if path == MOON and isinstance(value, bytes):
            rebased = sync_moonraker_baseline(record, value)
            continue
        raise ValueError("Local changes detected: %s. Save them before continuing." % path)
    return rebased


def apply(files, uninstall=False, restart=True, web_only=False):
    state = load_state()
    if not uninstall:
        # Fluidd updates replace its web root. Use the new release as the baseline
        # and re-merge the presets rather than restoring an obsolete config.json.
        for key in list(state):
            path = safe_path(key)
            if path.parent == DATA / "fluidd" and fingerprint(snapshot(path)) != state[key]["installed"]:
                del state[key]
    rebased = verify_managed(state)
    if uninstall:
        require(state, "No installation record found.")
        files = {safe_path(k): restore(v) for k, v in state.items()}
        if rebased is not None:
            files[MOON] = rebased
    changes = {p: v for p, v in files.items() if snapshot(p) != v}
    if not changes and rebased is None:
        if uninstall and state:
            write(STATE, None)
        print("Already up to date.")
        if not uninstall and restart:
            verify_profile()
        return
    if not TEST and restart:
        require((ROOT / "etc/init.d/S56moonraker_service").is_file(), "Missing Moonraker service.")
    idle()
    BACKUPS.mkdir(mode=0o700, parents=True, exist_ok=True)
    BACKUPS.chmod(0o700)
    directory = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=str(BACKUPS)))
    print("Local backup:", directory)
    if rebased is not None and not uninstall:
        key = str(MOON.relative_to(ROOT))
        state[key] = save_backup(MOON, rebased, directory / "baseline")
        state[key]["installed"] = fingerprint(snapshot(MOON))
        print("Preserving unrelated Moonraker configuration changes.")
    before = {path: (snapshot(path), mode(path)) for path in changes}
    original_state = snapshot(STATE)
    for path, (value, _) in before.items():
        record = save_backup(path, value, directory)
        key = str(path.relative_to(ROOT))
        if not uninstall:
            state.setdefault(key, record)["installed"] = fingerprint(changes[path])
    display = CFG / "helixscreen/settings.json" in changes
    if display:
        service("S99helixscreen", "stop")
    try:
        for path, value in changes.items():
            key = str(path.relative_to(ROOT))
            permissions = state[key]["mode"] if uninstall else before[path][1]
            write(path, value, permissions)
        write(STATE, None if uninstall else json.dumps(state, indent=2).encode(), 0o600)
    except BaseException:
        for path, (value, permissions) in reversed(list(before.items())):
            write(path, value, permissions)
        write(STATE, original_state, 0o600)
        raise
    finally:
        if display:
            service("S99helixscreen", "start")
    if not TEST and not uninstall:
        removed = {str(path) for path, value in changes.items()
                   if value is None and path.parent == ROOT / "usr/bin"}
        if removed:
            for exe in Path("/proc").glob("[0-9]*/exe"):
                try:
                    if os.readlink(str(exe)).replace(" (deleted)", "") in removed:
                        os.kill(int(exe.parent.name), 15)
                except (FileNotFoundError, ProcessLookupError, PermissionError):
                    continue
    if restart and changes:
        restart_services()
        if not uninstall:
            verify_profile()
        print("Check Klipper Ready and Moonraker Update Manager before printing.")
    elif not web_only and changes:
        print("Restart Moonraker and Klipper before using the configuration.")


def status():
    print("Printer:", print_state())
    for path in (PRINTER, CFG / "box.cfg", MACROS, MOON, KAMP / "Start_Print.cfg",
                 EXTRAS / "cfs_afc_bridge.py"):
        print("  %-23s %s" % (path.name, "found" if path.is_file() else "missing"))
    print("Managed installation:", "yes" if STATE.is_file() else "no")
    print("Moonraker update entry:", "yes" if MOON.is_file() and sections(read(MOON), UPDATE) else "no")
    print("Backups:", BACKUPS)
    logo = DATA / "fluidd/logo_creality_v2.svg"
    print("Fluidd Creality logos:", "present" if logo.is_file() else "missing")
    for name in extensions.INCLUDES:
        target = CFG / "Helper-Script" / name
        active = PRINTER.is_file() and sections(read(PRINTER), "[include Helper-Script/%s]" % name)
        print("  %-36s %s" % (name, "configured" if active and target.is_file() else "missing"))
    for name, target in (("Entware", ROOT / "opt/bin/opkg"), ("Timelapse ffmpeg", REPO / "packages/ffmpeg")):
        print("  %-36s %s" % (name, "present" if target.is_file() else "missing"))


def main():
    parser = argparse.ArgumentParser(description="K1 Max + official CFS upgrade")
    parser.add_argument("action", choices=("status", "install", "uninstall", "check", "verify", "logos"))
    for flag in ("ssh", "backup", "timezone", "helixscreen", "no-restart", "fresh"):
        parser.add_argument("--" + flag, action="store_true")
    parser.add_argument("--backup-stdin", action="store_true")
    parser.add_argument("--restore-backup", action="store_true")
    parser.add_argument("--restore-commit")
    args = parser.parse_args()
    args.backup_input = None
    if args.backup_stdin:
        require(args.backup and args.fresh and args.action == "install",
                "Use --backup-stdin only with install --fresh --backup.")
        args.backup_input = sys.stdin.buffer.read(65537)
        require(0 < len(args.backup_input) <= 65536, "Invalid private backup profile size.")
    if args.action == "status":
        status()
        return
    require(TEST or os.geteuid() == 0, "Run as root on the printer.")
    check_git()
    if args.restore_backup:
        require(args.backup and args.action in ("check", "install") and
                (args.fresh or args.action == "check"), "Restore requires a fresh setup with backup enabled.")
        import recovery
        from bootstrap import backup_settings
        settings = backup_settings(supplied=args.backup_input)
        require(settings, "Missing private backup profile.")
        commit, files = recovery.fetch(sys.modules[__name__], settings, args.restore_commit)
        args.restored = recovery.prepare(sys.modules[__name__], files)
        if not args.fresh:
            idle()
            plan(args)
            for path, data in files.items():
                require(path.is_file() and path.read_bytes() == data,
                        "Backup differs from the active configuration: " + str(path.relative_to(CFG)))
            print("Verified backup commit:", commit)
            return
        print("Restoring backup commit:", commit)
    if args.fresh:
        require(args.action in ("install", "check"), "Use --fresh only with check or install.")
        require(not args.no_restart, "A fresh installation requires service startup.")
        from bootstrap import check_stack, install_stack
        check_stack()
        entware.check(sys.modules[__name__])
        plan(args, fresh=True)
        if args.action == "check":
            print("Fresh setup preflight passed. No files changed.")
            return
        if args.backup:
            from bootstrap import backup_setup, backup_settings
            backup_setup(backup_settings(prompt=True, supplied=args.backup_input))
        entware.ensure_ffmpeg(sys.modules[__name__])
        install_stack()
        wait_ready()
    idle()
    if args.action == "logos":
        require((DATA / "fluidd/config.json").is_file(), "Fluidd is not installed.")
        files = {}
        extensions.fluidd_logos(sys.modules[__name__], files)
        files[MOON] = extensions.protect_fluidd(sys.modules[__name__], read(MOON)).encode()
        changed = snapshot(MOON) != files[MOON]
        apply(files, restart=False, web_only=True)
        if changed:
            print("Restart Moonraker to activate Fluidd logo protection.")
        print("Select Creality V1 or Creality V2 in Fluidd theme settings. Refresh the browser.")
        return
    if args.action == "verify":
        verify_profile()
        return
    if args.action == "uninstall":
        apply({}, uninstall=True, restart=not args.no_restart)
        return
    files = plan(args)
    if not TEST:
        entware.check(sys.modules[__name__])
    if args.action == "check":
        verify_managed(load_state(), allow_fluidd_update=True)
        print("Preflight passed. No files changed.")
        for path, value in files.items():
            if snapshot(path) != value:
                print("  %-8s %s" % ("replace" if path.exists() else "add", path))
        return
    if not TEST and not args.fresh:
        verify_managed(load_state(), allow_fluidd_update=True)
        if args.backup:
            from bootstrap import backup_setup, backup_settings
            backup_setup(backup_settings(prompt=True, supplied=args.backup_input))
        entware.ensure_ffmpeg(sys.modules[__name__])
    apply(files, restart=not args.no_restart)


if __name__ == "__main__":
    try:
        # Keep concurrent SSH sessions from modifying the same profile.
        descriptor = os.open(str(DATA), os.O_RDONLY)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            main()
        finally:
            os.close(descriptor)
    except (OSError, ValueError, subprocess.CalledProcessError, KeyError) as error:
        sys.exit("ERROR: " + str(error))
