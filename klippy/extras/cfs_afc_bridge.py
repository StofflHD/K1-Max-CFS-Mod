# CFS -> AFC status bridge for Creality K1 / K1 Max with the official CFS
#
# Stage 2: display + commands.
# Publishes the Creality CFS slots (Klipper object "box") as AFC-shaped
# status objects so Fluidd (>= 1.37.3) draws its AFC panel with colors,
# materials and the loaded slot, and maps the panel's AFC commands to the
# CFS command sequences HelixScreen uses on the K1 (ams_backend_cfs.cpp):
#   CHANGE_TOOL LANE=T1B          -> load / swap to slot T1B
#   TOOL_UNLOAD / LANE_UNLOAD     -> cut + retract the loaded slot
#   SET_MAP LANE=T1B MAP=T0       -> BOX_MODIFY_TN T1A=T1B
#   SET_COLOR LANE=T1B COLOR=..   -> BOX_MODIFY_TN_DATA ... PART=color_value
#   SET_MATERIAL LANE=T1B MAT..   -> BOX_MODIFY_TN_DATA ... PART=material_type
# All commands refuse while a print is running or paused.
# [cfs_afc_bridge] enable_commands: False  -> back to display only.
# [cfs_afc_bridge] restore_temp: False     -> keep flush temp after a change.
#
# Install:
#   copy to /usr/share/klipper/klippy/extras/cfs_afc_bridge.py
#   printer.cfg - BEFORE [include box.cfg]:
#     [cfs_afc_bridge]
#
# This file is not part of Klipper or Creality firmware. GPLv3, like Klipper.

import json
import logging
import os
import re

MATERIAL_DB_PATHS = [
    "/usr/data/creality/userdata/box/material_database.json",
    "/usr/data/printer_data/config/material_database.json",
]
WEIGHTS_PATH = "/usr/data/printer_data/config/cfs_afc_weights.json"
DEFAULT_WEIGHT = 1000
TN_DATA_PATHS = [
    "/usr/data/creality/userdata/box/tn_data.json",
]
LETTERS = ["A", "B", "C", "D"]
EMPTY_VALUES = ("", "-1", "none", "None", "unknown", None)
EXTRUDER_NAME = "extruder"
UNIT_TYPE = "CFS"

LANE_RE = re.compile(r"^T([1-4])([A-D])$")
TOOL_RE = re.compile(r"^T(\d{1,2})$")
HEX_RE = re.compile(r"^[0-9A-F]{6}$")

# Same envelope as HelixScreen's wrap_with_envelope_k1.
ENVELOPE_HEAD = ("SAVE_GCODE_STATE NAME=cfs_afc_bridge\n"
                 "BOX_SAVE_FAN\n"
                 "BOX_ERROR_CLEAR\n"
                 "BOX_CHECK_MATERIAL\n")
ENVELOPE_TAIL = ("\nBOX_RESTORE_FAN\n"
                 "BOX_MOVE_TO_SAFE_POS\n"
                 "RESTORE_GCODE_STATE NAME=cfs_afc_bridge")

# AFC commands with no CFS counterpart: answered with a short notice.
# AFC_SET_SPOOL_TEMP is deliberately NOT registered: Fluidd then hides the
# temperature fields in the lane dialog (temperatures come from the CFS DB).
UNSUPPORTED_COMMANDS = [
    "SET_SPOOL_ID", "SET_RUNOUT", "AFC_SELECT_TOOL",
    "AFC_UNSELECT_TOOL", "AFC_RESET", "AFC_PARK", "AFC_BRUSH", "AFC_CUT",
    "AFC_KICK", "AFC_CALIBRATION", "AFC_LANE_RESET", "SET_LONG_MOVE_SPEED",
    "SET_SPEED_MULTIPLIER", "SAVE_SPEED_MULTIPLIER", "SET_BUFFER_VELOCITY",
    "SET_BOWDEN_LENGTH", "TURN_OFF_AFC_LED", "TURN_ON_AFC_LED",
    "AFC_QUIET_MODE", "SET_BYPASS", "UNSET_BYPASS",
]


def _slot_name(unit, idx):
    return "T%d%s" % (unit, LETTERS[idx])


def _is_empty(value):
    return value is None or str(value).strip() in EMPTY_VALUES


def _to_int(value, default=None):
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return default


class _View(object):
    """Status object registered under one AFC name; delegates to the bridge."""

    def __init__(self, bridge, key):
        self.bridge = bridge
        self.key = key

    def get_status(self, eventtime):
        return self.bridge.status_for(self.key, eventtime)


def _clean(value):
    return str(value or "").strip().strip('"').strip("'").strip()


class CfsAfcBridge(object):
    def __init__(self, config):
        self.printer = config.get_printer()
        self.extruder_sensor_name = config.get(
            "toolhead_sensor", "filament_switch_sensor filament_sensor_2")
        self.enable_commands = config.getboolean("enable_commands", True)
        self.default_temp = config.getint("fallback_temp", 250,
                                          minval=180, maxval=300)
        # After load/unload, set the nozzle back to the target it had
        # before (0 = heater off again). False keeps the flush temperature.
        self.restore_temp = config.getboolean("restore_temp", True)
        self.start_slot = None
        self.box = None
        self.sensor = None
        self.print_stats = None
        self.busy = None
        self.message = {"message": None, "type": None}
        self.weights = self._load_weights()
        self.materials = {}
        self.tn_cache = (None, {})
        self.snapshot = {}
        self.snapshot_time = None

        # Fixed object set for up to 4 CFS units with 4 slots each. Objects of
        # units that are not connected stay registered but are not listed in
        # AFC.units / AFC.lanes, so Fluidd does not draw them.
        self.unit_names = ["%s %d" % (UNIT_TYPE, u) for u in range(1, 5)]
        self.all_lanes = [_slot_name(u, i)
                          for u in range(1, 5) for i in range(4)]
        self.printer.add_object("AFC", _View(self, "AFC"))
        self.printer.add_object("AFC_extruder " + EXTRUDER_NAME,
                                _View(self, "extruder"))
        for u in range(1, 5):
            self.printer.add_object("AFC_%s %d" % (UNIT_TYPE, u),
                                    _View(self, "unit%d" % u))
        for lane in self.all_lanes:
            self.printer.add_object("AFC_lane " + lane,
                                    _View(self, "lane:" + lane))

        self.printer.register_event_handler("klippy:connect",
                                            self._handle_connect)
        self.gcode = gcode = self.printer.lookup_object("gcode")
        handlers = {
            "CHANGE_TOOL": self._cmd_change_tool,
            "TOOL_UNLOAD": self._cmd_tool_unload,
            "LANE_UNLOAD": self._cmd_lane_unload,
            "SET_MAP": self._cmd_set_map,
            "SET_COLOR": self._cmd_set_color,
            "SET_MATERIAL": self._cmd_set_material,
            "SET_WEIGHT": self._cmd_set_weight,
            "AFC_CLEAR_MESSAGE": self._cmd_clear_message,
        }
        if not self.enable_commands:
            handlers = {"AFC_CLEAR_MESSAGE": self._cmd_clear_message,
                        "SET_WEIGHT": self._cmd_set_weight}
            for cmd in ["CHANGE_TOOL", "TOOL_UNLOAD", "LANE_UNLOAD",
                        "SET_MAP", "SET_COLOR", "SET_MATERIAL"]:
                handlers[cmd] = self._cmd_stub
        for cmd in UNSUPPORTED_COMMANDS:
            handlers.setdefault(cmd, self._cmd_stub)
        for cmd, func in handlers.items():
            try:
                gcode.register_command(cmd, func, desc="CFS AFC bridge")
            except Exception:
                logging.info("cfs_afc_bridge: %s already defined, skipped",
                             cmd)
        gcode.register_command("CFS_AFC_STATUS", self._cmd_status,
                               desc="Show what the CFS AFC bridge publishes")
        gcode.register_command("CFS_VERIFY_START", self._cmd_verify_start,
                               desc="Verify the loaded CFS slot before purging")
        gcode.register_command("CFS_PRECHECK_FILAMENT",
                               self._cmd_precheck_filament,
                               desc="Abort the print start if the selected "
                               "CFS slot is empty (read-only)")

    # ------------------------------------------------------------------
    def _handle_connect(self):
        self.box = self.printer.lookup_object("box", None)
        if self.box is None:
            logging.warning("cfs_afc_bridge: no [box] object - CFS missing?")
        self.sensor = self.printer.lookup_object(self.extruder_sensor_name,
                                                 None)
        self.print_stats = self.printer.lookup_object("print_stats", None)
        self._load_materials()

    def _load_materials(self):
        for path in MATERIAL_DB_PATHS:
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                result = {}
                for entry in data.get("result", {}).get("list", []):
                    base = entry.get("base", {})
                    kv = entry.get("kvParam", {})
                    mid = str(base.get("id", ""))
                    if not mid:
                        continue
                    result[mid] = {
                        "id": mid,
                        "name": base.get("name") or "",
                        "brand": base.get("brand") or "",
                        "type": base.get("meterialType") or "",
                        "density": base.get("density"),
                        "nozzle": _to_int(kv.get("nozzle_temperature")),
                        "bed": _to_int(kv.get("hot_plate_temp")),
                    }
                self.materials = result
                logging.info("cfs_afc_bridge: %d materials from %s",
                             len(result), path)
                return
            except Exception:
                continue
        logging.warning("cfs_afc_bridge: material database not found")

    def _tool_map(self):
        """Return {slot: [tools]} honouring a BOX_MODIFY_TN remap."""
        tnn_map = {}
        for path in TN_DATA_PATHS:
            try:
                mtime = os.path.getmtime(path)
                if self.tn_cache[0] != mtime:
                    with open(path, "r") as f:
                        self.tn_cache = (mtime,
                                         json.load(f).get("tnn_map") or {})
                tnn_map = self.tn_cache[1]
                break
            except Exception:
                continue
        result = {}
        for tool in range(16):
            default = _slot_name(tool // 4 + 1, tool % 4)
            actual = tnn_map.get(default, default)
            result.setdefault(actual, []).append("T%d" % tool)
        return result

    # ------------------------------------------------------------------
    def _build(self, eventtime):
        box = self.box.get_status(eventtime) if self.box else {}
        head_loaded = False
        if self.sensor is not None:
            try:
                head_loaded = bool(
                    self.sensor.get_status(eventtime).get("filament_detected"))
            except Exception:
                head_loaded = False

        names = {}
        for entry in box.get("same_material") or []:
            try:
                for slot in entry[2]:
                    names[slot] = entry[3]
            except Exception:
                continue

        tool_map = self._tool_map()
        units, lanes, unit_status, lane_status = [], [], {}, {}
        loaded_lane = None

        for u in range(1, 5):
            unit = box.get("T%d" % u) or {}
            unit_lanes = [_slot_name(u, i) for i in range(4)]
            unit_status[u] = {"lanes": [], "extruders": [EXTRUDER_NAME],
                              "hubs": [], "buffers": []}
            connected = str(unit.get("state")) == "connect"
            if connected:
                units.append(self.unit_names[u - 1])
                lanes.extend(unit_lanes)
                unit_status[u]["lanes"] = unit_lanes
                unit_status[u]["temperature"] = _to_int(
                    unit.get("temperature"))
                unit_status[u]["humidity"] = _to_int(
                    unit.get("dry_and_humidity"))
            active_letter = str(unit.get("filament"))

            colors = unit.get("color_value") or []
            mats = unit.get("material_type") or []
            remain = unit.get("remain_len") or []
            for i, slot in enumerate(unit_lanes):
                color_raw = str(colors[i]) if i < len(colors) else "-1"
                mat_raw = str(mats[i]) if i < len(mats) else "-1"
                present = connected and not (
                    _is_empty(color_raw) and _is_empty(mat_raw))
                color = None
                if present and len(color_raw) >= 7:
                    color = "#" + color_raw[-6:].upper()
                info = self.materials.get(mat_raw[1:]) if present and \
                    len(mat_raw) == 6 else None
                # material_type (live slot data) wins over same_material,
                # which the firmware only rebuilds at certain points.
                material = (info or {}).get("type") or names.get(slot) or None
                in_tool = present and head_loaded and \
                    active_letter == LETTERS[i]
                if in_tool:
                    loaded_lane = slot
                remain_pct = _to_int(remain[i]) if i < len(remain) else None
                tools = tool_map.get(slot, [])
                lane_status[slot] = {
                    "name": slot,
                    "unit": self.unit_names[u - 1],
                    "hub": None,
                    "extruder": EXTRUDER_NAME,
                    "buffer": None,
                    "buffer_status": None,
                    "lane": i + 1,
                    "map": tools[0] if len(tools) == 1 else (tools or None),
                    "load": present,
                    "prep": present,
                    "tool_loaded": in_tool,
                    "loaded_to_hub": in_tool,
                    "material": material if present else None,
                    "density": (info or {}).get("density"),
                    "diameter": 1.75,
                    "spool_id": None,
                    "color": color,
                    "weight": self.weights.get(slot, DEFAULT_WEIGHT)
                    if present else None,
                    "initial_weight": max(DEFAULT_WEIGHT,
                                          self.weights.get(slot, 0)),
                    "filament_name": (info or {}).get("name") or material,
                    "extruder_temp": (info or {}).get("nozzle"),
                    "bed_temp": (info or {}).get("bed"),
                    "runout_lane": None,
                    "filament_status": "In Tool" if in_tool else (
                        "Ready" if present else "Not Ready"),
                    "filament_status_led": "",
                    "status": "Tooled" if in_tool else (
                        "Loaded" if present else "None"),
                    "dist_hub": 0,
                    "remain_percent": remain_pct,
                }

        state = self.busy or (
            "Printing" if self._print_state(eventtime) == "printing"
            else "Idle")
        afc = {
            "current_load": loaded_lane,
            "current_lane": loaded_lane,
            "next_lane": None,
            "current_state": state,
            "current_toolchange": -1,
            "number_of_toolchanges": 0,
            "spoolman": None,
            "td1_present": False,
            "lane_data_enabled": False,
            "error_state": self.message.get("type") == "error",
            "bypass_state": False,
            "quiet_mode": False,
            "position_saved": False,
            "extruders": [EXTRUDER_NAME],
            "hubs": [],
            "units": units,
            "lanes": lanes,
            "buffers": [],
            "message": dict(self.message),
            "led_state": False,
        }
        extruder = {
            "name": EXTRUDER_NAME,
            "lane_loaded": loaded_lane,
            "tool_start": "filament_sensor_2",
            "tool_start_status": head_loaded,
            "tool_end": None,
            "tool_end_status": False,
            "buffer": None,
            "lanes": lanes,
            "status": self.busy or "Idle",
            "is_standalone": True,
            "on_shuttle": False,
        }
        snap = {"AFC": afc, "extruder": extruder}
        for u in range(1, 5):
            snap["unit%d" % u] = unit_status[u]
        for lane, data in lane_status.items():
            snap["lane:" + lane] = data
        return snap

    def status_for(self, key, eventtime):
        if self.snapshot_time != eventtime:
            try:
                self.snapshot = self._build(eventtime)
            except Exception:
                logging.exception("cfs_afc_bridge: status build failed")
            self.snapshot_time = eventtime
        return dict(self.snapshot.get(key, {}))

    def get_status(self, eventtime):
        return {"active": self.box is not None}

    # ------------------------------------------------------------------
    # Helpers for the commands
    def _now(self):
        return self.printer.get_reactor().monotonic()

    def _print_state(self, eventtime):
        if self.print_stats is None:
            return "standby"
        try:
            return str(self.print_stats.get_status(eventtime).get("state"))
        except Exception:
            return "standby"

    def _set_message(self, text, kind="info"):
        self.message = {"message": text, "type": kind}

    def _fail(self, gcmd, text):
        self._set_message(text, "error")
        raise gcmd.error("CFS AFC bridge: " + text)

    def _require_idle(self, gcmd):
        if self.box is None:
            self._fail(gcmd, "kein CFS-Objekt [box] gefunden")
        if self.busy:
            self._fail(gcmd, "es laeuft bereits eine CFS-Aktion (%s)"
                       % self.busy)
        state = self._print_state(self._now())
        if state in ("printing", "paused"):
            self._fail(gcmd, "nicht waehrend eines Drucks (%s)" % state)

    def _lane_param(self, gcmd, snap, name="LANE"):
        lane = _clean(gcmd.get(name, "")).upper()
        if not LANE_RE.match(lane):
            self._fail(gcmd, "ungueltiger Slot '%s' (erwartet T1A..T4D)"
                       % lane)
        if lane not in snap["AFC"]["lanes"]:
            self._fail(gcmd, "Slot %s gehoert zu keinem verbundenen CFS"
                       % lane)
        return lane

    def _run(self, script):
        self.gcode.run_script_from_command(script)

    def _ensure_homed(self):
        try:
            homed = self.printer.lookup_object("toolhead").get_status(
                self._now()).get("homed_axes", "")
        except Exception:
            homed = ""
        if not all(axis in homed for axis in "xyz"):
            self._run("G28")

    def _heat_to(self, temp):
        temp = int(temp)
        try:
            target = self.printer.lookup_object("extruder").get_status(
                self._now()).get("target", 0)
        except Exception:
            target = 0
        self._run("M109 S%d" % max(temp, int(target or 0)))
        return int(target or 0)

    def _restore_target(self, previous):
        if not self.restore_temp or previous is None:
            return
        try:
            self._run("M104 S%d" % previous)
        except Exception:
            logging.exception("cfs_afc_bridge: restoring nozzle target")

    def _lane_temp(self, snap, lane):
        if not lane:
            return None
        return snap.get("lane:" + lane, {}).get("extruder_temp")

    def _material_code(self, text, snap):
        """Material name or type -> firmware code, only from the box's DB.

        Generic entries (prefix 0) are always allowed. Other brands only when
        the box already reports that exact code somewhere, so no code is ever
        synthesized (same rule as HelixScreen).
        """
        wanted = _clean(text).lower()
        if not wanted:
            return None, None
        observed = set()
        try:
            box = self.box.get_status(self._now())
            for u in range(1, 5):
                for code in (box.get("T%d" % u) or {}).get(
                        "material_type") or []:
                    observed.add(str(code))
        except Exception:
            pass
        candidates = []
        for info in self.materials.values():
            generic = info["brand"].lower() == "generic"
            code = ("0" if generic else "1") + info["id"]
            if info["name"].lower() == wanted:
                candidates.insert(0, (code, info, generic))
            elif info["type"].lower() == wanted and generic:
                candidates.append((code, info, generic))
        for code, info, generic in candidates:
            if generic or code in observed:
                return code, info
        return None, None

    def _envelope(self, body):
        return ENVELOPE_HEAD + body + ENVELOPE_TAIL

    # ------------------------------------------------------------------
    # Commands
    def _cmd_stub(self, gcmd):
        gcmd.respond_info(
            "CFS AFC bridge: '%s' wird vom CFS nicht unterstuetzt bzw. ist "
            "abgeschaltet (enable_commands)." % gcmd.get_command())

    def _load_weights(self):
        try:
            with open(WEIGHTS_PATH, "r") as f:
                data = json.load(f)
            return dict((k, int(v)) for k, v in data.items()
                        if LANE_RE.match(k))
        except Exception:
            return {}

    def _cmd_set_weight(self, gcmd):
        # Only the bridge's own bookkeeping, the CFS has no weight. Allowed
        # during a print, it moves nothing.
        snap = self._build(self._now())
        lane = self._lane_param(gcmd, snap)
        try:
            weight = int(float(_clean(gcmd.get("WEIGHT", ""))))
        except ValueError:
            weight = -1
        if not 0 <= weight <= 5000:
            self._fail(gcmd, "ungueltiges Gewicht (0..5000 g)")
        self.weights[lane] = weight
        try:
            tmp = WEIGHTS_PATH + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.weights, f, indent=1, sort_keys=True)
            os.rename(tmp, WEIGHTS_PATH)
        except Exception as e:
            logging.warning("cfs_afc_bridge: weights not saved: %s", e)
        self._set_message("%s %d g" % (lane, weight))

    def _cmd_clear_message(self, gcmd):
        self._set_message(None, None)

    def _cmd_change_tool(self, gcmd):
        self._require_idle(gcmd)
        snap = self._build(self._now())
        lane = self._lane_param(gcmd, snap)
        data = snap["lane:" + lane]
        if not data["load"]:
            self._fail(gcmd, "Slot %s ist leer" % lane)
        try:
            if int(self.box.get_status(self._now()).get("enable", 1)) != 1:
                self._fail(gcmd, "CFS ist deaktiviert (Spulenhalter-Modus)")
        except (TypeError, ValueError):
            pass
        loaded = snap["AFC"]["current_load"]
        head = snap["extruder"]["tool_start_status"]
        if loaded == lane:
            self._set_message("%s ist bereits geladen" % lane)
            gcmd.respond_info("CFS AFC bridge: %s ist bereits geladen" % lane)
            return
        temp = data.get("extruder_temp")
        flush_temp = temp
        if not temp:
            self._fail(gcmd, "Material von %s unbekannt - erst Material "
                       "eintragen (SET_MATERIAL)" % lane)
        old_temp = self._lane_temp(snap, loaded)
        if head and old_temp:
            temp = max(temp, old_temp)
        elif head:
            temp = max(temp, self.default_temp)
        if head:
            body = ("BOX_CUT_MATERIAL\n"
                    "BOX_RETRUDE_MATERIAL\n"
                    "BOX_GO_TO_EXTRUDE_POS\n"
                    "BOX_NOZZLE_CLEAN\n"
                    "BOX_EXTRUDE_MATERIAL TNN=%s\n"
                    "BOX_EXTRUDER_EXTRUDE TNN=%s\n"
                    "BOX_MATERIAL_FLUSH TEMP=%d" % (lane, lane, flush_temp))
        else:
            body = ("BOX_GO_TO_EXTRUDE_POS\n"
                    "BOX_EXTRUDE_MATERIAL TNN=%s\n"
                    "BOX_EXTRUDER_EXTRUDE TNN=%s\n"
                    "BOX_MATERIAL_FLUSH TEMP=%d" % (lane, lane, flush_temp))
        gcmd.respond_info("CFS AFC bridge: %s %s (%d C)" % (
            "wechsle auf" if head else "lade", lane, temp))
        self.busy = "Loading"
        previous = None
        try:
            self._ensure_homed()
            previous = self._heat_to(temp)
            self._run(self._envelope(body))
        except Exception as e:
            self.busy = None
            self._restore_target(previous)
            self._set_message("Laden von %s fehlgeschlagen: %s" % (lane, e),
                              "error")
            raise
        self.busy = None
        self._restore_target(previous)
        self._set_message("%s geladen" % lane)

    def _unload(self, gcmd, snap):
        loaded = snap["AFC"]["current_load"]
        head = snap["extruder"]["tool_start_status"]
        if not head:
            self._set_message("kein Filament im Druckkopf")
            gcmd.respond_info("CFS AFC bridge: kein Filament im Druckkopf")
            return
        temp = self._lane_temp(snap, loaded) or self.default_temp
        gcmd.respond_info("CFS AFC bridge: entlade %s (%d C)"
                          % (loaded or "Druckkopf", temp))
        self.busy = "Ejecting"
        previous = None
        try:
            self._ensure_homed()
            previous = self._heat_to(temp)
            self._run(self._envelope("BOX_CUT_MATERIAL\n"
                                     "BOX_RETRUDE_MATERIAL"))
        except Exception as e:
            self.busy = None
            self._restore_target(previous)
            self._set_message("Entladen fehlgeschlagen: %s" % e, "error")
            raise
        self.busy = None
        self._restore_target(previous)
        self._set_message("%s entladen" % (loaded or "Druckkopf"))

    def _cmd_tool_unload(self, gcmd):
        self._require_idle(gcmd)
        snap = self._build(self._now())
        loaded = snap["AFC"]["current_load"]
        if _clean(gcmd.get("LANE", "")):
            lane = self._lane_param(gcmd, snap)
            if loaded and lane != loaded:
                self._fail(gcmd, "%s ist nicht geladen (geladen: %s)"
                           % (lane, loaded))
        self._unload(gcmd, snap)

    def _cmd_lane_unload(self, gcmd):
        self._require_idle(gcmd)
        snap = self._build(self._now())
        lane = self._lane_param(gcmd, snap)
        if snap["AFC"]["current_load"] == lane:
            self._unload(gcmd, snap)
            return
        self._set_message("%s steckt nicht im Druckkopf - nichts zu tun"
                          % lane)
        gcmd.respond_info("CFS AFC bridge: %s ist nicht im Druckkopf, das "
                          "CFS haelt nicht geladene Slots selbst" % lane)

    def _cmd_set_map(self, gcmd):
        self._require_idle(gcmd)
        snap = self._build(self._now())
        lane = self._lane_param(gcmd, snap)
        tool = _clean(gcmd.get("MAP", "")).upper()
        m = TOOL_RE.match(tool)
        if not m or not 0 <= int(m.group(1)) <= 15:
            self._fail(gcmd, "ungueltiges Tool '%s' (erwartet T0..T15)"
                       % tool)
        n = int(m.group(1))
        key = _slot_name(n // 4 + 1, n % 4)
        self._run("BOX_MODIFY_TN %s=%s" % (key, lane))
        self._set_message("%s -> %s" % (tool, lane))
        gcmd.respond_info("CFS AFC bridge: %s nutzt jetzt Slot %s "
                          "(BOX_MODIFY_TN %s=%s)" % (tool, lane, key, lane))

    def _cmd_set_color(self, gcmd):
        self._require_idle(gcmd)
        snap = self._build(self._now())
        lane = self._lane_param(gcmd, snap)
        color = _clean(gcmd.get("COLOR", "")).lstrip("#").upper()[:6]
        if not HEX_RE.match(color):
            self._fail(gcmd, "ungueltige Farbe '%s' (erwartet RRGGBB)"
                       % color)
        self._run("BOX_MODIFY_TN_DATA ADDR=%s NUM=%s PART=color_value "
                  "DATA=0%s\nBOX_UPDATE_SAME_MATERIAL_LIST"
                  % (lane[1], lane[2], color))
        self._set_message("%s Farbe #%s" % (lane, color))

    def _cmd_set_material(self, gcmd):
        self._require_idle(gcmd)
        snap = self._build(self._now())
        lane = self._lane_param(gcmd, snap)
        text = gcmd.get("MATERIAL", "")
        code, info = self._material_code(text, snap)
        if code is None:
            known = sorted(set(i["type"] for i in self.materials.values()
                               if i["brand"].lower() == "generic"))
            self._fail(gcmd, "Material '%s' nicht in der CFS-Datenbank. "
                       "Moeglich: %s" % (_clean(text), ", ".join(known)))
        self._run("BOX_MODIFY_TN_DATA ADDR=%s NUM=%s PART=material_type "
                  "DATA=%s\nBOX_UPDATE_SAME_MATERIAL_LIST"
                  % (lane[1], lane[2], code))
        self._set_message("%s = %s" % (lane, info["name"]))
        gcmd.respond_info("CFS AFC bridge: %s = %s (Code %s, Spuelen %s C)"
                          % (lane, info["name"], code, info["nozzle"]))


    def _precheck_target(self, gcmd, box):
        """Resolve the slot the print will load: explicit SLOT=, else the
        CFS-selected tool from box.t_command. Returns a slot name or None."""
        slot = _clean(gcmd.get("SLOT", "")).upper()
        if slot:
            return slot if LANE_RE.match(slot) else None
        sd = self.printer.lookup_object("virtual_sdcard", None)
        if sd is not None and getattr(sd, "current_file", None) is not None:
            # Creality reads the first standalone T command from the print file.
            # box.t_command can still refer to the previous selection here.
            tool = sd.get_first_Tn(sd.current_file.name)
            if tool:
                matches = [lane for lane, tools in self._tool_map().items()
                           if tool in tools]
                if len(matches) != 1 or not LANE_RE.fullmatch(matches[0]):
                    raise gcmd.error("CFS: ungueltige Werkzeugzuordnung fuer " + tool)
                gcmd.respond_info("CFS: Startwerkzeug %s -> %s" % (tool, matches[0]))
                return matches[0]
        tcmd = _clean(box.get("t_command", ""))
        m = re.match(r"T(\d+)$", tcmd)
        if not m:
            return None
        # CFS t_command is 1-based over the slots (T1 -> first slot, A);
        # the gcode tool index is 0-based, so subtract one.
        n = int(m.group(1)) - 1
        if n < 0:
            return None
        return _slot_name(n // 4 + 1, n % 4)

    def _cmd_precheck_filament(self, gcmd):
        self.start_slot = None
        # Read-only guard for START_PRINT: abort early if the selected slot is
        # empty, instead of failing minutes later during material loading.
        # Fail-open: if anything is unclear, let the print proceed (the CFS
        # firmware check stays as the backstop).
        if self.box is None:
            return
        try:
            box = self.box.get_status(self._now()) or {}
        except Exception:
            return
        try:
            if int(box.get("enable", 1)) != 1:
                return  # CFS disabled (spool-holder mode): nothing to check
        except (TypeError, ValueError):
            return
        slot = self._precheck_target(gcmd, box)
        if slot is None:
            gcmd.respond_info("CFS Vorabpruefung: Slot nicht bestimmbar, "
                              "uebersprungen")
            return
        snap = self._build(self._now())
        data = snap.get("lane:" + slot)
        if data is None:
            gcmd.respond_info("CFS Vorabpruefung: %s unbekannt, uebersprungen"
                              % slot)
            return
        if not data.get("load"):
            self._set_message("Slot %s ist leer - Druck abgebrochen" % slot,
                              "error")
            raise gcmd.error(
                "CFS: Slot %s ist leer. Spule einlegen oder im Slicer einen "
                "anderen Slot waehlen." % slot)
        self.start_slot = slot
        self._set_message("Startslot %s bereit" % slot)
        gcmd.respond_info("CFS Vorabpruefung: %s hat Filament" % slot)

    def _cmd_verify_start(self, gcmd):
        expected = self.start_slot
        self.start_slot = None
        if expected is None:
            return
        loaded = self._build(self._now())["AFC"]["current_lane"]
        if loaded != expected:
            msg = "CFS: Startslot %s erwartet, geladen: %s" % (expected, loaded or "unbekannt")
            self._set_message(msg, "error")
            raise gcmd.error(msg)
        gcmd.respond_info("CFS: Startslot %s bestaetigt" % expected)

    def _cmd_status(self, gcmd):
        snap = self._build(self.printer.get_reactor().monotonic())
        afc = snap["AFC"]
        lines = ["CFS AFC bridge: units=%s loaded=%s"
                 % (", ".join(afc["units"]) or "none",
                    afc["current_load"] or "none")]
        for lane in afc["lanes"]:
            d = snap["lane:" + lane]
            lines.append("%s  map=%s  %s  %s  %s" % (
                lane, d["map"], d["material"] or "-", d["color"] or "-",
                d["filament_status"]))
        gcmd.respond_info("\n".join(lines))


def load_config(config):
    return CfsAfcBridge(config)
