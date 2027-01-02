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
| 2 | Install the web stack and CFS profile together on a fresh printer. |
| 3 | Install or reapply the CFS profile. |
| 4 | Prepare optional Klipper-Backup. |
| 5 | Display the OrcaSlicer file paths. |
| 6 | Restore the pre-installation configuration. |
| 7 | Add or reapply Creality V1 and V2 themes in Fluidd. |
| 0 | Exit. |

## Fresh web stack

Use option **2** only when Moonraker, Nginx and Fluidd are absent. It requires
the K1 MIPS Python 3.8 runtime, matplotlib 2.2.3, the firmware audio player,
at least 250 MiB free under `/usr/data` and a complete installer checkout. All packages are included.
Confirm idle status yourself because Moonraker is not running yet.

Select **2** and confirm the printer is idle and the stack is absent.
Choose optional settings and confirm the installation. The script checks
the CFS profile before extracting the local packages. It verifies the Moonraker and
Nginx 1.30.9 archives and Fluidd v1.39.0 against pinned SHA-256 digests, starts
the web services and waits for Klipper to report **Ready**. It then
applies the CFS profile and [K1 Max extensions](options.md#included-extensions)
in the same run. Setup uses the bundled Entware feed and needs no upstream downloads.

Open `http://<printer-ip>:4408/` using the printer's address. Check the
CFS status and update entry as described below. Skip option 3 after a
successful fresh installation. If the stack is only partly installed,
stop and review [troubleshooting](troubleshooting.md#partial-web-stack).

## Existing Moonraker

Choose **1** to check the status. If the web interface works, skip option 2.
The CFS profile accepts `standby`, `complete` or `cancelled` from Moonraker.
A paused or active job, an error or an unknown state blocks installation.

The installer supplies its own KAMP files and required Klipper modules.
It preserves existing KAMP tuning and bridge settings when it recognizes
the layout. It can replace verified Guilouz links with links to this checkout.
Review custom start macros, old symlinks and other installers
before proceeding. Save any local changes to the files listed by the preflight.

## Apply the profile on an existing setup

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
sh helper.sh check --fresh
sh helper.sh install --fresh
sh helper.sh verify
sh helper.sh logos
sh helper.sh install
sh helper.sh install --ssh --helixscreen --timezone
sh helper.sh uninstall
```

Choose one setup path. Use `--fresh` only for an idle printer without
a web stack. `verify` checks the active Klipper objects, CFS commands
and the Moonraker update entry. Use `--no-restart` with a regular
installation or uninstall to defer service restarts.
Use `sh helper.sh install --fresh --backup` for a single interactive installation with GitHub backup.
