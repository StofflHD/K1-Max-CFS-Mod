"""Offline-only checks for fresh and existing CFS/KAMP profiles."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import setup


class Installer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cfg = self.root / "usr/data/printer_data/config"
        self.cfg.mkdir(parents=True)
        self.extras = self.root / "usr/share/klipper/klippy/extras"
        self.extras.mkdir(parents=True)
        self.printer = self.cfg / "printer.cfg"
        self.macros = self.cfg / "gcode_macro.cfg"
        self.moon = self.cfg / "moonraker.conf"
        self.kamp = self.cfg / "Helper-Script/KAMP"
        self.printer.write_text("[include gcode_macro.cfg]\n[include box.cfg]\n[printer]\n")
        self.macros.write_text("""[gcode_macro START_PRINT]
gcode:
  CX_PRINT_DRAW_ONE_LINE

[gcode_macro PRINT_PREPARED]
gcode:
  SET_GCODE_VARIABLE MACRO=START_PRINT VARIABLE=prepare VALUE=1
  {action_respond_info("print prepared")}

[gcode_macro END_PRINT_NO_M84]
gcode:
  BOX_END
  BOX_END_PRINT
  Qmode_exit
""")
        (self.cfg / "box.cfg").touch()
        self.moon.write_text("[server]\nport: 7125\n[file_manager]\nenable_object_processing: False\n")

    def command(self, *args, state="standby", expected=0, keys=""):
        env = dict(os.environ, K1MC_ROOT=str(self.root), K1MC_PRINT_STATE=state)
        run = subprocess.run(["sh", "helper.sh", *args], input=keys, text=True,
                             cwd=REPO, env=env, capture_output=True)
        self.assertEqual(run.returncode, expected, run.stderr)
        return run.stdout

    def files(self):
        return {p: p.read_bytes() for p in self.cfg.rglob("*") if p.is_file()}

    def test_cfs_start_tool(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        sys.path.insert(0, str(REPO / "klippy/extras"))
        import cfs_afc_bridge as bridge
        mapping = self.root / "tn_data.json"
        mapping.write_text(json.dumps({"tnn_map": {"T1D": "T1C"}}))
        sd = SimpleNamespace(current_file=SimpleNamespace(name="job.gcode"),
                             get_first_Tn=lambda path: "T3")
        obj = bridge.CfsAfcBridge.__new__(bridge.CfsAfcBridge)
        obj.printer = SimpleNamespace(lookup_object=lambda name, default: sd)
        obj.tn_cache = (None, {})
        obj._now = lambda: 0
        box = {"enable": 1, "t_command": "T1"}
        obj.box = SimpleNamespace(get_status=lambda t: box)
        cmd = Mock()
        cmd.get.return_value = ""
        cmd.error = ValueError
        with patch.object(bridge, "TN_DATA_PATHS", [str(mapping)]):
            obj._build = lambda t: {"lane:T1C": {"load": True}, "AFC": {"current_lane": "T1D"}}
            obj._cmd_precheck_filament(cmd)
            self.assertEqual(obj.start_slot, "T1C")
            with self.assertRaisesRegex(ValueError, "T1C.*T1D"):
                obj._cmd_verify_start(cmd)
            obj._build = lambda t: {"lane:T1C": {"load": False}}
            with self.assertRaisesRegex(ValueError, "T1C is empty"):
                obj._cmd_precheck_filament(cmd)
            self.assertIsNone(obj.start_slot)
            cmd.get.return_value = "T1A"
            self.assertEqual(obj._precheck_target(cmd, box), "T1A")

    def test_complete_cycle(self):
        original = self.files()
        self.assertIn("Preflight passed", self.command("check"))
        self.assertEqual(original, self.files())
        self.command("install", "--ssh")
        self.assertEqual(self.printer.read_text().count("[cfs_afc_bridge]"), 1)
        self.assertLess(self.printer.read_text().index("[cfs_afc_bridge]"),
                        self.printer.read_text().index("[include box.cfg]"))
        self.assertLess(self.printer.read_text().index("[include box.cfg]"),
                        self.printer.read_text().index("[include cfs_tool_skip.cfg]"))
        self.assertNotIn("[include klipper_backup.cfg]", self.printer.read_text())
        self.assertIn("[include ssh_rescue.cfg]", self.printer.read_text())
        self.assertNotIn("\n[gcode_macro START_PRINT]", self.macros.read_text())
        self.assertIn("CFS_PRECHECK_FILAMENT", (self.kamp / "Start_Print.cfg").read_text())
        self.assertIn("enable_object_processing: True", self.moon.read_text())
        self.assertIn("primary_branch: k1-cfs", self.moon.read_text())
        self.assertIn("origin: " + setup.ORIGIN, self.moon.read_text())
        self.assertIn("is_system_service: False", self.moon.read_text())
        self.assertEqual(self.moon.read_text().count("[update_manager]"), 1)
        self.assertTrue((self.extras / "cfs_afc_bridge.py").is_symlink())
        installed = self.files()
        self.assertIn("Already up to date", self.command("install"))
        self.assertEqual(self.files(), installed)
        self.command("uninstall")
        self.assertEqual(original, self.files())
        self.assertFalse(any(f.is_file() or f.is_symlink() for f in self.extras.rglob("*")))

    def test_menu(self):
        original = self.files()
        output = self.command(keys="1\n5\n3\nn\nn\nn\nn\nn\nn\n0\n")
        self.assertIn("K1 Max CFS Mod", output)
        self.assertIn("machine_start_gcode.txt", output)
        self.assertEqual(original, self.files())
        self.command(keys="3\nn\nn\nn\nn\ny\ny\n0\n")
        self.assertIn("[update_manager K1-Max-CFS-Mod]", self.moon.read_text())
        self.command(keys="6\ny\n0\n")
        self.assertEqual(original, self.files())

    def test_existing_setup(self):
        self.kamp.mkdir(parents=True)
        settings = self.kamp / "KAMP_Settings.cfg"
        settings.write_text("[respond]\n" + (REPO / "files/kamp/KAMP_Settings.cfg").read_text()
                            .replace("variable_mesh_margin: 0", "variable_mesh_margin: 4"))
        (self.kamp / "Start_Print.cfg").write_text("original")
        self.printer.write_text("[virtual_pins]\n[include Helper-Script/KAMP/KAMP_Settings.cfg]\n"
                                "[cfs_afc_bridge]\nrestore_temp: False\n" + self.printer.read_text())
        self.macros.write_text(self.macros.read_text().replace("[gcode_macro START_PRINT]", "# [gcode_macro START_PRINT]"))
        self.moon.write_text(self.moon.read_text() + "\n[update_manager]\n[update_manager fluidd]\ntype: web\n")
        original = self.files()
        self.command("install")
        self.assertIn("variable_mesh_margin: 4", settings.read_text())
        self.assertIn("restore_temp: False", self.printer.read_text())
        self.assertIn("[update_manager fluidd]", self.moon.read_text())
        self.assertEqual(self.moon.read_text().count("[update_manager]"), 1)
        self.assertEqual(self.printer.read_text().count("[virtual_pins]"), 1)
        self.command("uninstall")
        self.assertEqual(original, self.files())

    def test_blocked(self):
        original = self.files()
        for state in ("unknown", "printing", "paused", "error"):
            self.command("install", state=state, expected=1)
        self.assertEqual(original, self.files())
        self.printer.write_text(self.printer.read_text() + "[include Helper-Script/M600-support.cfg]\n")
        self.command("install", expected=1)
        self.assertFalse(any(f.is_file() or f.is_symlink() for f in self.extras.rglob("*")))
        self.command("stack", expected=1)

    def test_preserve_local_changes(self):
        self.command("install")
        self.printer.write_text(self.printer.read_text() + "# user change\n")
        original = self.files()
        self.command("uninstall", expected=1)
        self.assertEqual(original, self.files())

    def test_legacy_bridge_and_existing_optional_files(self):
        bridge = self.extras / "cfs_afc_bridge.py"
        bridge.write_bytes(b"old bridge")
        self.command("install", expected=1)
        ssh = self.cfg / "ssh_rescue.cfg"
        backup = self.cfg / "klipper_backup.cfg"
        for path in (ssh, backup):
            path.write_bytes(b"local settings")
        self.printer.write_text(self.printer.read_text() +
                               "[include ssh_rescue.cfg]\n[include klipper_backup.cfg]\n")
        import hashlib
        from unittest.mock import patch
        with patch.dict(os.environ, K1MC_ROOT=str(self.root), K1MC_PRINT_STATE="standby"):
            import importlib.util
            spec = importlib.util.spec_from_file_location("migration", REPO / "scripts/setup.py")
            migration = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = migration
            self.addCleanup(sys.modules.pop, spec.name)
            spec.loader.exec_module(migration)
            migration.LEGACY_BRIDGE = hashlib.sha256(bridge.read_bytes()).hexdigest()
            args = type("Options", (), dict(ssh=False, backup=False, helixscreen=False, timezone=False))
            stock = self.root / "usr/bin/web-server"
            stock.parent.mkdir(parents=True)
            stock.write_bytes(b"stock")
            stock.chmod(0o755)
            self.assertNotIn(stock, migration.plan(args))
            args.fresh = True
            migration.apply(migration.plan(args))
            self.assertFalse(stock.exists())
            self.assertTrue(bridge.is_symlink())
            for path in (ssh, backup):
                self.assertEqual(path.read_bytes(), b"local settings")
            migration.apply({}, uninstall=True)
            self.assertEqual(stock.read_bytes(), b"stock")
            self.assertEqual(stock.stat().st_mode & 0o777, 0o755)
            self.assertEqual(bridge.read_bytes(), b"old bridge")

    def test_fresh_setup_preflight(self):
        self.moon.unlink()
        (self.root / "usr/lib/python3.8").mkdir(parents=True)
        before = self.files()
        self.assertIn("Fresh setup preflight passed", self.command("check", "--fresh", state="unknown"))
        self.assertEqual(self.files(), before)
        for name in ("sudo", "systemctl", "supervisorctl"):
            target = self.root / "usr/bin" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch()
            self.command("check", "--fresh", expected=1)
            target.unlink()
        self.command("install", "--fresh", state="unknown", expected=1)
        self.assertFalse(self.moon.exists())
        self.moon.touch()
        self.command("check", "--fresh", expected=1)
        self.assertFalse(any(f.is_file() or f.is_symlink() for f in self.extras.rglob("*")))

    def test_full_extensions_and_local_values(self):
        self.printer.write_text(self.printer.read_text() + "[duplicate_pin_override]\npins: PC0\n"
                                "[temperature_fan chamber_fan]\npin: PC0\n")
        self.macros.write_text(self.macros.read_text() + "[gcode_macro M106]\ngcode:\n  M400\n"
                               "[gcode_macro M141]\ngcode:\n  M400\n")
        variables = self.cfg / "Helper-Script/variables.cfg"
        variables.parent.mkdir(parents=True)
        variables.write_text("[Variables]\nzoffset = {'z': 0.1}\n")
        original = self.files()
        self.command("install")
        for name in setup.extensions.INCLUDES:
            self.assertTrue((self.cfg / "Helper-Script" / name).is_file())
            self.assertEqual(self.printer.read_text().count("[include Helper-Script/%s]" % name), 1)
        self.assertTrue((self.cfg / "Helper-Script/KAMP/Prusa_Slicer.cfg").is_file())
        for name in ("virtual_pins.py", "gcode_shell_command.py"):
            self.assertTrue((self.extras / name).is_file())
        self.assertIn("[timelapse]", self.moon.read_text())
        self.assertNotIn("\n[gcode_macro M141]", self.macros.read_text())
        self.assertNotIn("\n[temperature_fan chamber_fan]", self.printer.read_text())
        self.assertNotIn("/usr/data/helper-script/", (self.cfg / "Helper-Script/useful-macros.cfg").read_text())
        self.assertTrue((self.extras / "prtouch_v2_fan/prtouch_v2_fan.pyc").is_file())
        self.assertTrue((self.root / "usr/data/moonraker/moonraker/moonraker/components/timelapse.py").is_file())
        self.assertEqual(variables.read_bytes(), original[variables])
        self.assertIn("Already up to date", self.command("install"))
        self.command("uninstall")
        self.assertEqual(original, self.files())

    def test_timelapse_renderer(self):
        original = self.moon.read_text() + "\n[timelapse]\nffmpeg_binary_path: /opt/bin/ffmpeg\n"
        self.moon.write_text(original)
        self.command("install")
        self.assertIn("ffmpeg_binary_path: /usr/data/K1-Max-CFS-Mod/packages/ffmpeg", self.moon.read_text())
        self.command("uninstall")
        self.assertEqual(self.moon.read_text(), original)
        self.moon.write_text(original.replace("/opt/bin/ffmpeg", "/custom/ffmpeg"))
        self.command("install")
        self.assertIn("ffmpeg_binary_path: /custom/ffmpeg", self.moon.read_text())

    def test_fluidd_logos(self):
        folder = self.root / "usr/data/fluidd"
        folder.mkdir()
        config = folder / "config.json"
        original = {"themePresets": [{"name": "Custom", "color": "blue"}], "hosted": False}
        config.write_text(json.dumps(original))
        self.command("install")
        merged = json.loads(config.read_text())
        self.assertEqual(merged["themePresets"][0], original["themePresets"][0])
        self.assertEqual([x["name"] for x in merged["themePresets"][1:]], ["Creality V1", "Creality V2"])
        self.assertTrue((folder / "logo_creality_v2.svg").is_file())
        self.assertIn("Already up to date", self.command("logos"))
        # Simulate Fluidd replacing its own files during an update.
        original["new_setting"] = True
        config.write_text(json.dumps(original))
        (folder / "logo_creality_v1.svg").unlink()
        (folder / "logo_creality_v2.svg").unlink()
        self.command("logos")
        self.assertTrue(json.loads(config.read_text())["new_setting"])
        self.command("uninstall")
        self.assertEqual(json.loads(config.read_text()), original)
        self.assertFalse((folder / "logo_creality_v2.svg").exists())

    def test_unrelated_moonraker_edits(self):
        initial = self.moon.read_text().replace("[file_manager]", "[authorization]\ncors_domains:\n  *.lan\n  *.local\n\n[file_manager]")
        self.moon.write_text(initial)
        self.command("install")
        self.moon.write_text(self.moon.read_text().replace("  *.local", "  *.local\n  *.example.org"))
        self.command("check")
        self.command("install")
        self.command("uninstall")
        self.assertEqual(self.moon.read_text(), initial.replace("  *.local", "  *.local\n  *.example.org"))

    def test_fluidd_persistent_files(self):
        original = self.moon.read_text() + "\n[update_manager fluidd]\ntype: web\npersistent_files:\n    local.json\n\n[other]\noption: value\n"
        self.moon.write_text(original)
        self.command("install")
        installed = self.moon.read_text()
        for name in ("local.json", "config.json", "logo_creality_v1.svg", "logo_creality_v2.svg"):
            self.assertEqual(installed.count("    " + name), 1)
        self.command("install")
        self.assertEqual(installed, self.moon.read_text())
        self.command("uninstall")
        self.assertEqual(original, self.moon.read_text())

    def test_no_web_interface_restore(self):
        disabled = self.root / "usr/bin/web-server.disabled"
        disabled.parent.mkdir(parents=True)
        disabled.write_bytes(b"firmware")
        self.command("install")
        self.assertFalse((disabled.parent / "web-server").exists())
        self.assertTrue(disabled.is_file())

    def test_restore_profile(self):
        import recovery
        from types import SimpleNamespace
        from unittest.mock import patch
        files = {
            self.printer: self.printer.read_bytes() + b"[include fw_retract.cfg]\n",
            self.macros: self.macros.read_bytes(),
            self.moon: self.moon.read_bytes() + b"[update_manager helixscreen]\ntype: web\n",
            self.cfg / "box.cfg": b"[box]\n",
            self.cfg / "fw_retract.cfg": b"[firmware_retraction]\n",
            self.kamp / "KAMP_Settings.cfg": (REPO / "files/kamp/KAMP_Settings.cfg").read_bytes(),
        }
        args = SimpleNamespace(ssh=False, backup=False, timezone=False, helixscreen=False, fresh=True)
        with patch.multiple(setup, ROOT=self.root, DATA=self.root / "usr/data", CFG=self.cfg,
                            PRINTER=self.printer, MACROS=self.macros, MOON=self.moon, KAMP=self.kamp,
                            EXTRAS=self.extras, TEST=True):
            args.restored = recovery.prepare(setup, files)
            plan = setup.plan(args, fresh=True)
            self.assertEqual(plan[self.cfg / "fw_retract.cfg"], files[self.cfg / "fw_retract.cfg"])
            self.assertNotIn(b"update_manager helixscreen", plan[self.moon])
            self.assertIn(b"[include fw_retract.cfg]", plan[self.printer])
            self.assertEqual(plan[self.kamp / "Start_Print.cfg"], REPO / "files/kamp/Start_Print.cfg")
            self.assertEqual(plan[self.cfg / "cfs_slots.cfg"], REPO / "config/cfs_slots.cfg")

    def test_backup_in_single_install(self):
        import bootstrap
        from unittest.mock import patch
        data = self.root / "usr/data"
        env = data / "klipper-backup/.env"
        settings = (REPO / "scripts/klipper-backup.env.example").read_bytes()
        settings = settings.replace(b"DEIN_TOKEN", b"test-only").replace(b"YOUR_USERNAME", b"owner")
        settings = settings.replace(b"YOUR_PRIVATE_REPOSITORY", b"backup")
        with patch.multiple(bootstrap, DATA=data, CFG=self.cfg, TEST=False), \
                patch.object(bootstrap, "check_git"), patch.object(setup.entware, "prepare"), \
                patch.object(setup.entware, "install_packages") as packages:
            self.assertEqual(bootstrap.backup_settings(supplied=settings), settings)
            bootstrap.backup_setup(bootstrap.backup_settings(supplied=settings))
            self.assertIn("flock", packages.call_args.args)
            self.assertEqual(env.read_bytes(), settings)
            self.assertTrue((env.parent / "script.sh").is_file())
            self.assertEqual(bootstrap.backup_settings(supplied=b"replacement"), settings)
            bootstrap.backup_setup(b"replacement")
            self.assertEqual(env.read_bytes(), settings)
        self.command("install", "--backup")
        self.assertIn("[include klipper_backup.cfg]", self.printer.read_text())
        self.assertTrue((self.cfg / "klipper_backup.cfg").is_file())

    def test_backup_requires_configuration(self):
        folder = self.root / "usr/data/klipper-backup"
        folder.mkdir()
        (folder / "script.sh").touch()
        (folder / ".env").write_bytes((REPO / "scripts/klipper-backup.env.example").read_bytes())
        self.command("install", "--backup", expected=1)
        self.assertFalse(any(f.is_file() or f.is_symlink() for f in self.extras.rglob("*")))

    def test_options(self):
        (self.cfg / "helixscreen").mkdir()
        settings = self.cfg / "helixscreen/settings.json"
        settings.write_text('{"display":{"gcode_render_mode":1},"other":42}')
        tz = self.root / "usr/share/zoneinfo/Europe/Berlin"
        tz.parent.mkdir(parents=True)
        tz.touch()
        self.command("install", "--helixscreen", "--timezone")
        self.assertEqual(json.loads(settings.read_text())["display"]["gcode_render_mode"], 3)
        self.assertEqual(json.loads(settings.read_text())["other"], 42)
        self.assertTrue((self.root / "etc/localtime").is_symlink())
        self.command("uninstall")
        self.assertEqual(json.loads(settings.read_text())["display"]["gcode_render_mode"], 1)


if __name__ == "__main__":
    unittest.main()
