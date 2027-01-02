"""K1 Max components from Guilouz b46787a. Plan changes without writing files."""
from pathlib import Path
import hashlib
import os
import re
import sys

INCLUDES = {
    "buzzer-support.cfg": "buzzer-support/buzzer-support.cfg",
    "nozzle-cleaning-fan-control.cfg": "nozzle-cleaning-fan-control/nozzle-cleaning-fan-control.cfg",
    "fans-control.cfg": "macros/fans-control.cfg",
    "improved-shapers/improved-shapers.cfg": "improved-shapers/improved-shapers.cfg",
    "useful-macros.cfg": "macros/useful-macros.cfg",
    "save-zoffset.cfg": "macros/save-zoffset.cfg",
    "screws-tilt-adjust.cfg": "screws-tilt-adjust/screws-tilt-adjust-k1max.cfg",
    "timelapse.cfg": "moonraker-timelapse/timelapse.cfg",
}

MODULES = {
    "prtouch_v2_fan/__init__.py": "nozzle-cleaning-fan-control/__init__.py",
    "prtouch_v2_fan/prtouch_v2_fan.pyc": "nozzle-cleaning-fan-control/prtouch_v2_fan.pyc",
    "calibrate_shaper_config.py": "improved-shapers/calibrate_shaper_config.py",
    "screws_tilt_adjust.py": "screws-tilt-adjust/screws_tilt_adjust.py",
}

TIMELAPSE = """[timelapse]
output_path: /usr/data/printer_data/timelapse/
frame_path: /usr/data/printer_data/frames/
ffmpeg_binary_path: /usr/data/K1-Max-CFS-Mod/packages/ffmpeg
snapshoturl: http://localhost:8080/?action=snapshot
"""
FONT = "ft2font.cpython-38-mipsel-linux-gnu.so"
FONT_HASH = "52987ea1c021adc39468a16fe58f3e0df81c4291af9da65c7acea74129541600"
FAN_HASH = "1e1fd7181dd8b0b939dd826a941d0558801f4f9163bc073a96339ecfd3a2f862"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def disable(api, text, title):
    if not api.sections(text, title):
        return text
    body = api.section(text, title)
    return api.replace(text, title, "".join("# " + line if line.strip() else line
                                            for line in body.splitlines(True)))


def timelapse_renderer(api, text):
    """Migrate only the stock renderer path, retaining custom settings."""
    title = "[timelapse]"
    if not api.sections(text, title):
        return text
    body = api.section(text, title)
    body = re.sub(r"(?m)^([ \t]*ffmpeg_binary_path[ \t]*[:=][ \t]*)/opt/bin/ffmpeg([ \t]*)$",
                  r"\1/usr/data/K1-Max-CFS-Mod/packages/ffmpeg\2", body)
    return api.replace(text, title, body)


def add_profile(api, files):
    """Preserve already configured extensions; install missing components only."""
    root = api.ROOT
    repo = api.REPO / "files"
    folder = api.CFG / "Helper-Script"
    printer = files[api.PRINTER].decode()
    macros = files[api.MACROS].decode()
    moon = files[api.MOON].decode()
    missing = []
    fingerprints = {name: digest for digest, name in
                    (line.split() for line in (repo / "guilouz.sha256").read_text().splitlines())}

    def link(target, source):
        # Only take over verified Guilouz links. Keep user-owned files and other links.
        ref = repo / source
        api.require(ref.is_file(), "Missing extension file: " + source)
        if target.is_symlink():
            api.require(target.is_file(), "Broken link: " + str(target))
            if (str(target.resolve()).startswith("/usr/data/helper-script/files/") and
                    sha(target) == fingerprints["files/" + source]):
                files[target] = ref
        elif not target.is_file():
            files[target] = ref

    for name, source in INCLUDES.items():
        target = folder / name
        title = "[include Helper-Script/%s]" % name
        if not api.sections(printer, title):
            missing.append(title)
        link(target, source)
    if missing:
        anchor = "[include printer_params.cfg]"
        pos = api.sections(printer, anchor)
        if not pos:
            pos = api.sections(printer, "[include gcode_macro.cfg]")
        api.require(pos, "Missing configuration anchor.")
        printer = printer[:pos[1]] + "\n".join(missing) + "\n" + printer[pos[1]:]
    for title in ("[duplicate_pin_override]", "[temperature_fan chamber_fan]"):
        printer = disable(api, printer, title)
    for title in ("[gcode_macro M106]", "[gcode_macro M141]"):
        macros = disable(api, macros, title)
    macros = re.sub(r"(?m)^[ \t]*variable_autotune_shapers:", r"# \g<0>", macros)
    macros = macros.replace("SHAPER_CALIBRATE AXIS=y", "SHAPER_CALIBRATE")
    for title in ("[temperature_fan soc_fan]", "[save_variables]", "[screws_tilt_adjust]",
                  "[prtouch_v2_fan]", "[calibrate_shaper_config]"):
        api.require(not api.sections(printer, title), "Conflicting section: " + title)
    if not api.sections(moon, "[timelapse]"):
        moon = moon.rstrip() + "\n\n" + TIMELAPSE
    moon = timelapse_renderer(api, moon)
    files[api.PRINTER] = printer.encode()
    files[api.MACROS] = macros.encode()
    files[api.MOON] = moon.encode()
    for name, source in MODULES.items():
        target = api.EXTRAS / name
        link(target, source)
        if name == "screws_tilt_adjust.py" and not target.is_symlink():
            # The stock Klipper extra is replaced by the K1 Max variant.
            files[target] = repo / source
    for script in ("calibrate_shaper.py", "graph_belts.py", "shaper_calibrate.py", "shaper_defs.py"):
        target = folder / "improved-shapers/scripts" / script
        if not target.is_file():
            files[target] = repo / "improved-shapers/scripts" / script
    target = api.DATA / "moonraker/moonraker/moonraker/components/timelapse.py"
    link(target, "moonraker-timelapse/timelapse.py")
    font = root / "usr/lib/python3.8/site-packages/matplotlib" / FONT
    if not api.TEST:
        api.require(os.uname().machine == "mips" and sys.version_info[:2] == (3, 8),
                    "The K1 Max fan and graph modules require MIPS Python 3.8.")
        api.require((root / "usr/lib/python3.8/site-packages/matplotlib-2.2.3-py3.8.egg-info").is_dir(),
                    "Unsupported matplotlib installation. The K1 Max graph module requires 2.2.3.")
        api.require((root / "usr/bin/aplay").is_file(), "The firmware audio player is missing.")
    api.require(sha(repo / "nozzle-cleaning-fan-control/prtouch_v2_fan.pyc") == FAN_HASH,
                "Invalid nozzle cleaning fan module.")
    font_source = repo / "improved-shapers" / FONT
    api.require(sha(font_source) == FONT_HASH, "Invalid graph font module.")
    if not font.is_file() or sha(font) != FONT_HASH:
        files[font] = font_source.read_bytes()
    # Do not replace variables.cfg: it stores the user's Z offset.
    return files


def protect_fluidd(api, text):
    """Preserve the two logos and their theme definitions across Fluidd updates."""
    title = "[update_manager fluidd]"
    if not api.sections(text, title):
        return text
    body = api.section(text, title)
    if not re.search(r"(?im)^[ \t]*type[ \t]*[:=][ \t]*web[ \t]*$", body):
        return text
    names = ("logo_creality_v1.svg", "logo_creality_v2.svg", "config.json")
    match = re.search(r"(?im)^([ \t]*persistent_files[ \t]*[:=])([^\n]*)(?:\n[ \t]+[^\n]+)*", body)
    if match:
        existing = [line.strip() for line in match.group(0).split(":", 1)[-1].splitlines() if line.strip()]
        if "=" in match.group(1):
            existing = [line.strip() for line in match.group(0).split("=", 1)[-1].splitlines() if line.strip()]
        missing = [item for item in names if item not in existing]
        if not missing:
            return text
        body = body[:match.end()] + "".join("\n    " + item for item in missing) + body[match.end():]
    else:
        body = body.rstrip() + "\npersistent_files:\n" + "".join("    " + item + "\n" for item in names) + "\n"
    return api.replace(text, title, body)


def fluidd_logos(api, files):
    """Merge the two Guilouz presets without replacing Fluidd's own configuration."""
    import json
    folder = api.DATA / "fluidd"
    if not folder.is_dir():
        return
    config = folder / "config.json"
    api.require(config.is_file() and not config.is_symlink(), "Fluidd config.json is missing or linked.")
    data = json.loads(api.read(config))
    api.require(isinstance(data, dict), "Invalid Fluidd configuration.")
    presets = data.setdefault("themePresets", [])
    api.require(isinstance(presets, list) and all(isinstance(item, dict) for item in presets),
                "Invalid Fluidd theme presets.")
    source = api.REPO / "files/fluidd-logos"
    desired = json.loads(api.read(source / "presets.json"))
    changed = False
    for theme in desired:
        name = theme["name"]
        logo = theme["logo"]["src"]
        target = folder / logo
        api.require(not target.is_symlink(), "Unexpected Fluidd logo link: " + logo)
        current = [item for item in presets if item.get("name") == name]
        api.require(len(current) <= 1, "Duplicate Fluidd theme: " + name)
        if current:
            api.require(isinstance(current[0].get("logo"), dict) and current[0]["logo"].get("src") == logo,
                        "Custom Fluidd theme already uses the name " + name)
        else:
            presets.append(theme)
            changed = True
        content = (source / logo).read_bytes()
        api.require(not target.exists() or target.read_bytes() == content,
                    "Existing Fluidd logo differs: " + logo)
        files[target] = content
    if changed:
        files[config] = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
