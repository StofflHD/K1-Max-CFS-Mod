# Extensions and optional settings

## Included extensions

Options **2** and **3** install the complete K1 Max profile. The installer
reuses existing Entware installations. Fresh setups use the bundled MIPS feed.
Timelapse uses the bundled FFmpeg 9.0.3 renderer for JPEG frames and H.264 MP4.
The installer preserves custom renderer paths and the general-purpose Entware binary.

| Component | What the profile adds |
| --- | --- |
| Buzzer Support | `BEEP` and the sound file for the firmware's audio player. |
| Nozzle Cleaning Fan Control | The K1 PR-Touch fan module and its speed setting. |
| Fans Control Macros | Chamber and board fan definitions, plus `M106`, `M141` and `M191`. Stock duplicate definitions are commented out. |
| Improved Shapers Calibrations | Calibration and graph commands, K1 scripts and the matching matplotlib font module. |
| Useful Macros | Local backups, camera reload, bed leveling, PID and warmup commands. |
| Save Z-Offset | Persistent offset storage. Existing `Helper-Script/variables.cfg` is retained. |
| Screws Tilt Adjust | K1 Max screw coordinates and `SCREWS_CALIBRATION`. |
| Moonraker Timelapse | The component, Klipper macros, ffmpeg and the local snapshot endpoint. Existing Timelapse settings are retained. |
| Creality Web Interface | Fresh setup backs up and removes the stock web server and Monitor. Existing profile setup leaves them alone. |

Calibration, leveling, PID and warmup commands can move the printer or heat
components. Installation does not run them. Run them only when needed and
supervise the printer.

## Creality Dynamic Logos for Fluidd

The profile adds **Creality V1** and **Creality V2** to Fluidd's theme list.
It preserves the other presets and the existing selection. Choose the logo
in Fluidd's theme settings. Refresh the browser if the list has not updated.

Moonraker retains the two SVGs and the entire config.json across Fluidd updates. New default settings in that file require manual merging. For repairs, choose **7** or run `sh helper.sh logos` from the
checkout to restore the presets and SVG files. This does not restart Klipper.

## Optional settings

Choose these settings under option **2** or **3**. Press Enter to skip an option.
Skipping an option does not remove a setting that is already active.

## SSH startup recovery

The `--ssh` option adds the `ssh_rescue.cfg` macro. Thirty seconds after
Klipper becomes ready it checks for Dropbear and can restart the SSH
service if it is missing. This requires the G-code shell command module.
Keep another recovery path available if SSH is unreliable.

## HelixScreen

The `--helixscreen` option sets `display.gcode_render_mode` to `3`
(Thumbnail Only) in `helixscreen/settings.json`. This avoids rendering
the full G-code preview on the printer. The installer stops and restarts
HelixScreen when the setting changes. It requires an existing settings
file and service.

## Timezone

The `--timezone` option points `/etc/localtime` to Europe/Berlin.
Select it only if that timezone is appropriate. The corresponding zone
data must be present. Restart the printer to apply the change fully.

## Klipper-Backup

This option can upload printer configuration files to GitHub. It is
separate from the [local recovery copies](recovery.md).

1. Choose **4** to prepare Klipper-Backup. The installer can set up Entware.
   The installer checks for an existing Git directory inside the config
   folder and stops if it finds one.
2. Review `/usr/data/klipper-backup/.env` locally. Set your own username,
   private repository and token. Review the backup paths and exclusions.
   Keep the token out of configuration files and support requests.
3. Choose **3** and enable the configured backup. The installer rejects
   placeholder credentials. It does not test the credentials against GitHub.
4. The `KLIPPER_BACKUP` macro runs on demand and is scheduled 120 seconds
   after Klipper starts. It skips active or paused jobs.

An existing `[include klipper_backup.cfg]` is retained. Verify the destination
before restarting Klipper if an earlier setup already enabled uploads.
