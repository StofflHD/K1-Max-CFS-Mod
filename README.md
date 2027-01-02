# K1 Max CFS Mod

One English setup menu for a rooted **Creality K1 Max with the official CFS upgrade**.
This fork combines the CFS-compatible parts of Guilouz's Helper Script, the
cmtergomes adaptive KAMP start sequence and StofflHD's CFS profile.
[Read the K1 Max CFS Mod wiki](https://stofflhd.github.io/K1-Max-CFS-Mod/) for setup, troubleshooting and recovery. The printer uses only `k1-cfs`.

## Start

Connect to the printer over SSH as root. Finish the current job first.
Requires Git, Python 3.8 or newer and the official CFS firmware with
`box.cfg`. Keep the checkout in this location for Moonraker.

```sh
cd /usr/data
git clone --branch k1-cfs --single-branch https://github.com/StofflHD/K1-Max-CFS-Mod.git
sh /usr/data/K1-Max-CFS-Mod/helper.sh
```

On subsequent visits run just the last command.

1. Choose **1** to see whether Moonraker and the CFS profile are present.
2. On a fresh printer without Moonraker, Nginx or Fluidd, choose **2**.
   Confirm the printer is idle manually. This installs the web stack,
   waits for Klipper Ready and applies the complete CFS profile in one run.
   Existing Moonraker installations should use option **3** instead.
3. Review the preflight and confirm the installation.
   The full profile installs KAMP, the CFS bridge, slot views, first-tool
   handling, temperature restoration, Moonraker updates and the K1 Max
   extensions listed below.
   The installer checks the print state and makes a local recovery copy.
4. Check **Ready**, the Moonraker update entry and `CFS_AFC_STATUS`.
   Use **5** for the [OrcaSlicer files](orca/). Enable object labels and
   exclude objects in the slicer. Keep the first print supervised.

The installer detects the Helper Script M600 extension and stops because
it conflicts with CFS RESUME. It leaves unrelated installed features alone.
Do not run two installers against the same profile at the same time.

## Included K1 Max extensions

The setup includes Entware and ffmpeg, G-code Shell Command, Buzzer Support,
Nozzle Cleaning Fan Control, Fans Control Macros, Improved Shapers
Calibrations, Useful Macros, Save Z-Offset, Screws Tilt Adjust for the
K1 Max and Moonraker Timelapse. On fresh setup only, the installer backs up and removes
the Creality web server and Monitor. Uninstall restores the saved binaries.

The extensions use the K1 MIPS Python 3.8 runtime, matplotlib 2.2.3 and
the official CFS firmware. Entware uses the MIPS little-endian feed.
Timelapse uses the bundled FFmpeg 9.0.3 renderer with JPEG input and H.264 MP4 output.
Existing installations keep their general-purpose Entware FFmpeg and custom renderer paths.
The factory CFS firmware, root access, SSH and Git remain prerequisites.

Existing verified Guilouz links are migrated to this checkout. The installer
preserves the Z-offset file, existing Timelapse settings, KAMP tuning and
local SSH and backup macros. Review replacements in the preflight before
confirming. After a Moonraker update, run option 3 again to adopt the links.

## Creality Dynamic Logos for Fluidd

Installation adds the **Creality V1** and **Creality V2** presets to Fluidd
while preserving existing themes, endpoints and settings. Select a theme
in Fluidd and refresh the browser if the list has not updated. Moonraker preserves both logos and config.json during Fluidd updates. For manual repair, use menu option **7** or `sh helper.sh logos`
to reapply the logos without restarting Klipper.

## Moonraker updates

In Fluidd open **Settings → Software Updates** and refresh the list.
The entry is **K1-Max-CFS-Mod**. Its configuration is added to the existing
`moonraker.conf` and uses the following settings.

```ini
[update_manager K1-Max-CFS-Mod]
type: git_repo
channel: dev
path: /usr/data/K1-Max-CFS-Mod
origin: https://github.com/StofflHD/K1-Max-CFS-Mod.git
primary_branch: k1-cfs
is_system_service: False
```

Update only while the printer is idle. Moonraker fetches the Git checkout.
The linked macros and bridge follow that checkout. After an update, rerun
option 3 to apply configuration changes. If no files changed, restart Klipper
manually to reload the linked code. The repository is not a system service,
so the Git update itself does not restart the printer. Existing Moonraker
update entries remain intact.

## Optional features

- **SSH startup recovery** adds the existing fixed recovery macro. It can
  restart Dropbear after Klipper becomes ready.
- **HelixScreen** sets the preview to Thumbnail Only. The display service
  restarts while this setting is changed.
- **Europe/Berlin** changes the timezone. Restart the printer to apply it fully.
- **Klipper-Backup** is separate from the local recovery copy. Choose backup during option 2 or 3.
  The installer sets up the bundled uploader and dependencies, including flock,
  and enables the macro in one run. It reuses /usr/data/klipper-backup/.env.
  If missing, enter the GitHub owner, private repository and token in the
  terminal. The token is hidden and stored locally. Option 4 prepares a
  template for custom settings. Review the upload paths before enabling backup.

## Recovery

Option **6** restores the pre-installation files, including original links,
and removes the managed Moonraker entry. It refuses to overwrite subsequent
edits to managed files. The first baseline and local recovery copies are
kept under `/usr/data/K1-Max-CFS-Mod-backup/`. Keep them private.
This restores the managed profile. The web stack, Entware and the
Klipper-Backup program remain installed. Do not delete the checkout while links are active.

## Command line

```sh
sh helper.sh status
sh helper.sh check
sh helper.sh check --fresh
sh helper.sh install --fresh
sh helper.sh install
sh helper.sh verify
sh helper.sh logos
sh helper.sh install --ssh --helixscreen --timezone
sh helper.sh uninstall
```

Choose one setup path. Use `--fresh` only for an idle printer with no web stack.
The fresh setup requires the rooted official CFS firmware and SSH.
Use `sh helper.sh install --fresh --backup` for one interactive installation with GitHub backup.
It installs the K1 compatibility scripts for sudo, systemctl and supervisorctl.
Both Klipper modules (virtual_pins and gcode_shell_command) and the optional
Prusa_Slicer.cfg are bundled. The PrusaSlicer include is disabled by default.
All installation packages are included in this repository. After cloning,
setup uses only the local checkout. Online updates and cloud backups still
require network access.
Use `--no-restart` for an existing installation or uninstall to defer restarting Klipper and
Moonraker. Restart both before using the profile.

## Windows backup recovery

Use PowerShell 7 on the PC holding the private profile. The script uses Windows
OpenSSH with a verified host key and the existing printer SSH identity.
Adjust -Printer and -Identity if needed. Save the private profile before reset.

```powershell
pwsh -File scripts/windows-setup.ps1 -Action Save
pwsh -File scripts/windows-setup.ps1 -Action Verify
```

To reset and reinstall from Windows, use the following command. The script
compares the local profile with the printer, checks idle status and temperatures
below 50 C, then asks you to type RESET. The factory reset erases settings,
G-code, local backups and the SSH login key. The installer restores the saved .env and supported printer configuration from GitHub.
Enable root SSH on the printer after reboot. The password option allows
OpenSSH to prompt for the printer password after the reset. The host key
must still match the known key. The script waits up to ten minutes for a new
boot ID and never repeats the reset automatically.

```powershell
pwsh -File scripts/windows-setup.ps1 -Action Reset -PasswordLogin
```

The reset preflight downloads the GitHub backup, verifies its supported files
against the live printer, and pins its commit for the same reset session.
After reboot the installer restores printer.cfg, gcode_macro.cfg, box.cfg,
printer_params.cfg, sensorless.cfg, fw_retract.cfg, SSH and backup macros,
Moonraker settings, KAMP settings and saved variables when present.
It rebuilds managed links and skips old service update entries for absent
HelixScreen and Klipper-Backup Git checkouts. It does not import historical
files, scripts, HelixScreen state, databases or print jobs.

If SSH access returns later, resume with Install -PasswordLogin without another reset.
A separate Install uses the latest configured backup branch.
After reset, enable root SSH and verify the printer host key. Run the following
command on the PC to clone the installer if needed and perform a fresh setup
with backup enabled. The plain-text .env stays in %LOCALAPPDATA%/K1-Max-CFS-Mod outside the checkout. Its contents
travel through SSH standard input and are saved in the printer's private .env.
An existing printer profile takes precedence.

```powershell
pwsh -File scripts/windows-setup.ps1 -Action Install
```

## Scope and testing

Fresh setup verifies the bundled Moonraker, Nginx and Fluidd archives.
The local feed supplies Entware, SFTP and optional backup tools.
Fresh setup includes Nginx 1.30.9, Moonraker v0.11.0-41 and Fluidd 1.39.0.
Updating the checkout alone does not replace a running web stack.
The K1 Python 3.8 runtime and 250 MiB free storage are required.
Existing installations are preserved. The service is intended for a trusted local
network. Do not expose the printer to the internet.

Offline checks cover the menu, a fresh configuration, migration, repeated
installation, rollback, unsafe states and optional settings.
Run `python3 -B tests/test_setup.py` on a Linux host. The web packages
were downloaded and extracted in a temporary directory. The profile was
installed on an existing K1 Max with CFS, and the slot dialog and bridge
were verified after a Klipper restart. A factory reset and a first print
have not been performed. The expanded profile was tested offline with
simulated services and Entware. The factory-reset workflow and on-device
calibration, fan control and Timelapse still need live validation.

[Credits and integration details](SOURCES.md) · [GPLv3](LICENSE)
