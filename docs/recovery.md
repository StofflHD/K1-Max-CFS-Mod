# Backup and recovery

## Local recovery copies

The profile installer saves the files it is about to change under
`/usr/data/K1-Max-CFS-Mod-backup/`. It records the original file contents
or symlink targets and permissions. Later installs preserve the original
baseline for each managed file. Keep the directory private and retain
`installed.json` with the backup folders.

These copies cover the changed files. For a full printer backup, keep
a separate copy of the complete configuration and any external targets.

## Restore the previous profile

1. Finish the print and keep the printer idle.
2. Open the menu and choose **6**. Confirm the restore.
3. The installer checks the managed files for changes and verifies saved
   file checksums. If a managed file has changed, it stops so you can
   review the differences.
4. The restore replaces the managed files with their previous versions,
   including the original links. Newly added files are removed. It restores
   the previous Moonraker configuration and normally restarts both services.
5. Confirm **Ready** and check the previous print-start configuration
   before using it again.

The web stack, Entware and Klipper-Backup program remain on the printer.
Restoring a profile does not roll Git
back to an earlier commit. If the previous setup included its own CFS
macros or backup schedule, those settings can become active again.

!!! warning "Keep the checkout"
    Do not delete the repository while its links are active. A missing
    link target can prevent Klipper from loading the configuration.

For an interrupted install, save the current files and the recovery
directory before making further changes. Keep SSH available. The installer
can roll back a file-write error, but a service failure after the files
were written requires checking the logs and the saved installation state.

## Useful Macros backups

The `KLIPPER_BACKUP_CONFIG` and `MOONRAKER_BACKUP_DATABASE` prompts
save private archives under `/usr/data/K1-Max-CFS-Mod-backup/local/`.
Database backup and restore stop and start Moonraker. Keep SSH available.
The restore commands retain the previous directory under a separate
`before-restore-` folder. Restart the services and check the active
settings before printing. These archives are separate from the profile
baseline and the optional GitHub backup.
