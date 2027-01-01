# Moonraker updates

The installer registers one Git repository in `moonraker.conf`. It keeps
other update entries and enables object processing for KAMP.

```ini
[update_manager K1-Max-CFS-Mod]
type: git_repo
channel: dev
path: /usr/data/K1-Max-CFS-Mod
origin: https://github.com/StofflHD/K1-Max-CFS-Mod.git
primary_branch: k1-cfs
is_system_service: False
```

## Update the printer

1. Finish the print. Check that the printer is idle and the checkout is clean.
2. In Fluidd, open **Settings → Software Updates** and refresh the list.
3. Select **K1-Max-CFS-Mod** and apply the update. The development channel
   follows the `k1-cfs` branch. Review changes before installing them.
4. Reopen the SSH menu and choose **3**. Review the preflight and apply
   any configuration changes.
5. If the installer reports **Already up to date**, restart Klipper manually
   to reload the linked code. Check **Ready** and `CFS_AFC_STATUS`.

Moonraker updates the Git checkout. The profile links KAMP files and
the bridge to that checkout. A Git update does not restart the printer
or reapply changes to `printer.cfg` and `gcode_macro.cfg`. The update
manager entry is deliberately configured without a managed service.

The documentation uses `main`, and the website uses `gh-pages`.
Neither branch belongs on the printer. Keep the installation on
`k1-cfs` and retain the original directory name.

## Check the checkout

These commands only read repository status.

```sh
cd /usr/data/K1-Max-CFS-Mod
git status --short --branch
git remote get-url origin
git log -1 --oneline
```

If files are modified, save and review them before updating. See the
[troubleshooting guide](troubleshooting.md#missing-update-entry).
