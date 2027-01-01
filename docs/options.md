# Optional settings

Choose these settings under option **3**. Press Enter to skip an option.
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

1. Choose **4** to prepare Klipper-Backup. Entware and `opkg` are required.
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
