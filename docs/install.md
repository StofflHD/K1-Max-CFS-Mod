# Installation

## Requirements

Use a rooted K1 Max with the official CFS firmware, working SSH access, Git
and Python 3.8 or newer. The printer needs the stock CFS `box.cfg` and
the usual Klipper configuration directory under `/usr/data/printer_data/config`.

Finish the current job before starting. Check that no print is queued to start,
and keep the printer idle during installation. Keep SSH available for recovery.
Use a trusted local network.

!!! warning "M600 conflicts with CFS"
    Remove the old Helper Script M600 Support extension through the tool that
    installed it. Its RESUME behavior conflicts with the CFS. The installer
    stops if it finds the M600 Support include in `printer.cfg`.

## Open the menu

Connect to the printer over SSH as root. On a first installation run:

```sh
cd /usr/data
git clone --branch k1-cfs --single-branch https://github.com/StofflHD/K1-Max-CFS-Mod.git
sh /usr/data/K1-Max-CFS-Mod/helper.sh
```

For an existing checkout, run just the last line. Keep the directory name
and location unchanged. Moonraker and the linked Klipper modules use that path.

| Option | Action |
| --- | --- |
| 1 | Show print state, configuration files and installation status. |
| 2 | Set up the web stack on a fresh printer. |
| 3 | Install or reapply the CFS profile. |
| 4 | Prepare optional Klipper-Backup. |
| 5 | Display the OrcaSlicer file paths. |
| 6 | Restore the pre-installation configuration. |
| 0 | Exit. |

## Fresh web stack

Use option **2** only when Moonraker, Nginx and Fluidd are absent. It requires
the K1 Python 3.8 runtime, free space under `/usr/data` and GitHub access.
Confirm idle status yourself because Moonraker is not running yet.

The installer verifies the downloaded Moonraker and Nginx archives and
Fluidd v1.38.2 against pinned SHA-256 digests, then starts the services.
Open `http://<printer-ip>:4408/` using the printer's address. Wait for
Klipper to report **Ready**. If the stack is only partly installed,
stop and review [troubleshooting](troubleshooting.md#partial-web-stack).

## Existing Moonraker

Choose **1** to check the status. If the web interface works, skip option 2.
The CFS profile accepts `standby`, `complete` or `cancelled` from Moonraker.
A paused or active job, an error or an unknown state blocks installation.

The installer supplies its own KAMP files and required Klipper modules.
It preserves existing KAMP tuning and bridge settings when it recognizes
the layout. Review custom start macros, old symlinks and other installers
before proceeding. Save any local changes to the files listed by the preflight.

## Apply the profile

1. Select **3**. The [optional settings](options.md) default to No.
2. Check the proposed replacements. Press Enter at the final prompt to cancel
   or answer `y` to apply the profile.
3. The installer saves a local recovery copy before editing the configuration.
   It normally restarts Moonraker and Klipper. If you skip service restarts,
   restart both before using the profile.
4. Check **Ready**, then run `CFS_AFC_STATUS` in Fluidd. Verify the unit,
   loaded slot and tool mappings. Check the [Moonraker update entry](updates.md).
5. Set up [OrcaSlicer](orca.md) before the first print.

## Command line

From `/usr/data/K1-Max-CFS-Mod`, choose the command for the task.

```sh
sh helper.sh status
sh helper.sh check
sh helper.sh install
sh helper.sh install --ssh --helixscreen --timezone
sh helper.sh uninstall
```

Use `--no-restart` with install or uninstall to defer service restarts.
The `--backup` flag requires a configured Klipper-Backup installation.
