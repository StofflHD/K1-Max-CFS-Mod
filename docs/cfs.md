# CFS and adaptive KAMP

## Slot overview in Fluidd

Run `CFS_AFC_STATUS` to see the connected units, loaded slot, mappings,
materials, colors and filament status. Run `CFS_SLOTS` to open a slot
overview in the macro panel or console.

The bridge presents Creality's CFS data through Fluidd's AFC panel.
It uses the original CFS backend. HelixScreen can continue to use that
backend directly. A separate AFC installation is unnecessary.

When idle, the bridge supports tool changes, unloading and editing the
tool mapping, color, material and weight. Check the selected lane and
the physical spool before using a control. The bridge rejects tool
operations during a print or pause.

The `[cfs_afc_bridge]` section in `printer.cfg` accepts these options.

| Setting | Default | Effect |
| --- | --- | --- |
| `enable_commands` | `True` | Set to `False` to disable tool movement and mapping, color and material commands. |
| `restore_temp` | `True` | Restore the previous nozzle target after bridge load and unload actions. |
| `toolhead_sensor` | `filament_switch_sensor filament_sensor_2` | Sensor used to check the toolhead. |
| `fallback_temp` | `250` | Fallback target in °C when material data is unavailable. Check the material before use. |

Manual edits to managed files can block later reinstallation or recovery.
Keep a copy of your settings. See [backup and recovery](recovery.md).

## Print start

1. `START_PRINT` resets the first-tool flag. With CFS enabled it checks
   the toolhead sensor and stops if filament is already present.
2. `BOX_START_PRINT` initializes CFS. `CFS_PRECHECK_FILAMENT` checks the
   selected slot before the longer preparation. A known empty slot stops
   the print. If the slot cannot be identified, the firmware's own check
   remains responsible for material loading.
3. The profile keeps full preparation enabled even when HelixScreen sends
   `PRINT_PREPARED`. This preserves nozzle cleaning and Z homing.
4. KAMP meshes the printed area. CFS loads the start filament before the
   purge line. Adaptive mesh and adaptive purge are the defaults.
5. The first redundant `T0`–`T3` after the start is skipped once. Later tool
   changes invoke the original CFS commands. The end macro resets the flag.

Use `KAMP_BED_MESH_SETTINGS` to select adaptive, full or no mesh and
`KAMP_PURGE_LINE_SETTINGS` to select adaptive or classic purge.
Adaptive behavior depends on [object labels](orca.md).

## Temperature after a change or pause

The tool macros remember the previous nozzle target and restore it after
the flush. A later slicer temperature command can override that target.
After RESUME, the wrapper schedules a check ten seconds later and restores
the saved target only if printing is active and the target is positive.

The tool-change setting `_CFS_TOOLCHANGE.restore_temp` is separate from the
bridge setting of the same name. The former controls print changes and
RESUME. The latter controls actions initiated through the AFC panel.
