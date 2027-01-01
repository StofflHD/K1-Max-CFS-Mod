# Troubleshooting

## The installer reports an unknown printer state

Use menu option **1**. On an existing installation, check that Moonraker
is running and that Klipper reports **Ready**. A paused print is still
an active job. Finish or cancel the job before applying changes.
Do not bypass the state check.

## Partial web stack

Option 2 installs the web stack and CFS profile together on a fresh printer.
If an existing service, runtime
directory or configuration blocks it, inspect the existing setup first.
If a download fails, verify network access and free space. A failed
checksum means the package was rejected. Do not substitute another archive.

If installation stopped after copying files, check the service output
and `/usr/data/printer_data/logs/moonraker.log`. Option 6 restores the
CFS profile only. It cannot remove a partially installed web stack.

## Missing update entry

Confirm the repository is at `/usr/data/K1-Max-CFS-Mod` and that the
active branch is `k1-cfs`. Check the `[update_manager K1-Max-CFS-Mod]`
section in `moonraker.conf`. If you skipped the restart, restart
Moonraker and Klipper before refreshing Fluidd. Check Moonraker's log
for configuration or Git errors. See [update settings](updates.md).

## Klipper reports duplicate macros or missing files

Check `/usr/data/printer_data/logs/klippy.log` for the first configuration
error. There should be one active `START_PRINT`, one KAMP settings include
and one CFS bridge section. The bridge must load before `[include box.cfg]`,
and `cfs_tool_skip.cfg` and `cfs_slots.cfg` must load after it.

Check for old Helper Script includes, broken links or custom macros that
register the same commands. Preserve the current files before making changes.
If the installer reports a conflict, review it instead of forcing a replacement.

## CFS data or filament is missing

Run `CFS_AFC_STATUS` and `CFS_SLOTS`. Compare the displayed lane with
the actual spool and tool assignment. If no unit appears, confirm that
the official CFS backend is enabled and communicating. An empty-slot
error requires a loaded slot or a corrected slicer mapping.

If the toolhead sensor reports filament at print start, resolve the
existing load using the printer's normal CFS controls before retrying.
Do not disable the sensor to bypass the check.

## A restore refuses to overwrite a file

A managed file has changed since installation. Save the current version
and compare it with the original backup. Keep `installed.json` and the
backup folders together. See [recovery](recovery.md).

## Slot dialog fails with an unknown Jinja tag

Older revisions used the unsupported `do` tag. The fix is included from
commit `d44ebef` onward. Check the checkout revision and the active
`cfs_slots.cfg` link. If Klipper cannot load the configuration, keep
the printer idle and use SSH to inspect the checkout and recovery copies.
