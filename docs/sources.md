# Sources and testing

This is an unofficial community project for the Creality K1 Max with the
official CFS upgrade. The installer and the documentation are maintained
separately so the printer checkout stays small.

## Included work

| Source | Contribution |
| --- | --- |
| [Guilouz Helper Script](https://github.com/Guilouz/Creality-Helper-Script/tree/b46787a61b3ce2f04ec04d115a73a46c26814057) | KAMP components, virtual pins, G-code shell support and the K1 web stack. |
| [cmtergomes CFS KAMP](https://github.com/cmtergomes/Creality-K1-CFS-KAMP/tree/d11eb78bf0a6fffe4731626af265923ce983414e) | Adaptive print start with the Creality CFS loading sequence. |
| [StofflHD K1-Max-CFS](https://github.com/StofflHD/K1-Max-CFS/tree/b4d72c888ee2dfa95bcbce457d9ea0c81d80b7c1) | Empty-slot check, Fluidd bridge, first-tool handling, temperature restoration, SSH recovery, backup macro and OrcaSlicer examples. |
| [Fluidd v1.39.0](https://github.com/fluidd-core/fluidd/releases/tag/v1.39.0) | Web interface for the optional fresh setup. |
| [Klipper-Backup](https://github.com/Staubgeborener/klipper-backup) | Optional GitHub backup program. |

The [original Guilouz Wiki](https://github.com/Guilouz/Creality-Helper-Script-Wiki)
is the parent of this fork. Its general firmware guides, other printer
models and unrelated extensions are outside the scope of this mod.

See the [integration notes](https://github.com/StofflHD/K1-Max-CFS-Mod/blob/k1-cfs/SOURCES.md)
and [license](https://github.com/StofflHD/K1-Max-CFS-Mod/blob/k1-cfs/LICENSE)
for upstream details.

## What was tested

The [tested installer](https://github.com/StofflHD/K1-Max-CFS-Mod/commit/85bc72cb0ee910e00e1704fbe4267aedda392652)
passed twelve offline tests covering the menu, fresh preflight, migration,
repeated installation, restore, blocked states and optional settings.
The pinned web packages were verified and extracted in a temporary directory.

On an existing K1 Max with CFS, the installer backed up and verified ten
managed files. The original SSH and backup macros were preserved.
The Moonraker init script's restart returned an error, and a separate
start restored the service. Klipper rejected the slot dialog's Jinja
`do` tag. The [corrected macro](https://github.com/StofflHD/K1-Max-CFS-Mod/commit/d44ebefdc18e16d9d4fcedc499975e5954e47637)
compiled with the printer's Jinja environment. After restarting Klipper,
the printer reported Ready and the slot dialog opened and closed.

Moonraker refreshed and upgraded the checkout from `d44ebef` to
`5ec0285`. The current and remote commit matched, the checkout was clean,
and the bridge reported T1A through T1D. Reapplying the profile required
no changes. No factory reset, fresh service installation or print was
performed. The fresh setup and automatic restart path still require
a clean-device test.

The expanded profile includes all eight K1 Max extension configurations,
Entware, ffmpeg and both Creality logos. The printer's Jinja environment
compiled 58 macro templates. Moonraker updated the checkout to `85bc72c`.
The installer verified the existing extensions and both Fluidd logos.
On the K1 Max, option 3 migrated 13 Guilouz links. Klipper reported Ready,
all four CFS slots were available and the timelapse settings responded.
Moonraker updated the installer to e893dfb and loaded the three persistent
Fluidd files. Its release extractor preserved them in a temporary test.
The fresh setup removal and restoration were tested offline.

The K1 Max passed HTTP and WebSocket checks for all four CFS slots with Nginx 1.30.9 and Moonraker v0.11.0-41. FFmpeg 9.0.3 encoded and decoded a two-frame MP4. Fluidd 1.39.0 served both original logos. See the [runtime notes](https://github.com/StofflHD/K1-Max-CFS-Mod/blob/k1-cfs/SOURCES.md).

To rerun the tests on a Linux host from the installer checkout:

```sh
python3 -B tests/test_setup.py
```
