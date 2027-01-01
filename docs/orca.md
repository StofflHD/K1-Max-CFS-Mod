# OrcaSlicer

The printer installer cannot change a slicer profile on your computer.
Duplicate your current K1 Max profile first. Option **5** shows the local
paths for the two files. The links below open the same files on GitHub.

| Printer settings → Machine G-code | Source |
| --- | --- |
| Machine start G-code | [machine_start_gcode.txt](https://github.com/StofflHD/K1-Max-CFS-Mod/blob/k1-cfs/orca/machine_start_gcode.txt) |
| Change filament G-code | [change_filament_gcode.txt](https://github.com/StofflHD/K1-Max-CFS-Mod/blob/k1-cfs/orca/change_filament_gcode.txt) |

1. Copy the full text of each file into the matching field. Preserve the
   placeholders and conditional expressions.
2. Enable **Label objects** and **Exclude objects**. The installer enables
   Moonraker object processing and the Klipper `[exclude_object]` section.
3. Check the material and tool assignments against `CFS_AFC_STATUS`.
4. Preview the generated G-code before sending it. The start calls
   `START_PRINT` with the first-layer temperatures. The sample leaves the
   explicit initial tool line commented. CFS takes care of the initial load.
5. Leave print calibration off when the client offers a separate calibration
   pass. The profile already runs the selected mesh routine.

For a missing or full-bed mesh, check the object labels and the
[KAMP mesh mode](cfs.md#print-start) before changing any macros.
