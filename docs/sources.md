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
| [Fluidd v1.38.2](https://github.com/fluidd-core/fluidd/releases/tag/v1.38.2) | Web interface for the optional fresh setup. |
| [Klipper-Backup](https://github.com/Staubgeborener/klipper-backup) | Optional GitHub backup program. |

The [original Guilouz Wiki](https://github.com/Guilouz/Creality-Helper-Script-Wiki)
is the parent of this fork. Its general firmware guides, other printer
models and unrelated extensions are outside the scope of this mod.

See the [integration notes](https://github.com/StofflHD/K1-Max-CFS-Mod/blob/k1-cfs/SOURCES.md)
and [license](https://github.com/StofflHD/K1-Max-CFS-Mod/blob/k1-cfs/LICENSE)
for upstream details.

## What was tested

The [installer version reviewed for this guide](https://github.com/StofflHD/K1-Max-CFS-Mod/commit/8e0c3c07d248d22073cdcd2d456506d859decc14)
passed seven offline tests under Debian and BusyBox. The tests cover the
menu, new and existing configurations, repeated installation, restoration,
blocked states, local changes and optional settings. A separate offline
restore returned nine archived configuration files byte for byte.

The web packages were downloaded, checked against their pinned digests
and extracted into a temporary directory. These tests did not start
services on a printer. Actual web stack startup, Moonraker updates and
printing remain unverified.

To rerun the tests on a Linux host from the installer checkout:

```sh
python3 -B tests/test_setup.py
```
