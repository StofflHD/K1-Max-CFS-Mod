# Sources

This is an unofficial community project. It is not endorsed by Creality,
Guilouz or the other upstream maintainers.

- [Guilouz Wiki](https://github.com/Guilouz/Creality-Helper-Script-Wiki)
  is the GitHub parent. The fork's main branch contains the
  [K1 Max CFS Mod wiki](https://stofflhd.github.io/K1-Max-CFS-Mod/).
- [Guilouz Creality Helper Script](https://github.com/Guilouz/Creality-Helper-Script/tree/b46787a61b3ce2f04ec04d115a73a46c26814057)
  supplies KAMP adaptive meshing, line purge, smart park, settings,
  virtual pins, G-code shell commands, service scripts and supervisor
  support and the Creality V1/V2 Fluidd logo assets. The original copyright
  notices are retained. The standalone
  menu replaces the multi-model installer. The original K1 Python environment is the basis for the updated runtime. The Moonraker configuration
  is specific to this profile. The K1 Max extensions come from the same
  commit. [Original file digests](files/guilouz.sha256) document the
  inputs before path and configuration edits. The nozzle fan bytecode
  and MIPS ft2font module are unchanged upstream binaries. The local
  backup implementation stores private archives outside the config tree.
- [Entware](https://bin.entware.net/mipselsf-k3.4/) supplies opkg. The bootstrap checks the opkg binary hash and uses 41 verified packages from the bundled MIPS feed. Existing Entware installations are reused.
- [cmtergomes CFS KAMP](https://github.com/cmtergomes/Creality-K1-CFS-KAMP/tree/d11eb78bf0a6fffe4731626af265923ce983414e)
  supplies the adaptive start sequence. The verified original SHA-256 is
  `ea1648384a08fc06c9949e5ab2da9c6798ca40b87baaf24cf24d5c5c2c29d983`.
  The upstream standalone installer expects KAMP to be installed already.
  This integration supplies the required KAMP components itself.
- [StofflHD K1-Max-CFS](https://github.com/StofflHD/K1-Max-CFS/tree/b4d72c888ee2dfa95bcbce457d9ea0c81d80b7c1)
  supplies the modified START_PRINT, empty-slot precheck, AFC bridge,
  temperature recovery, SSH recovery, backup macro and OrcaSlicer examples.
  The merged KAMP file uses the K1-Max-CFS variant with the precheck applied.
  The installer places shared sections in printer.cfg to avoid duplicate
  declarations. It applies the PRINT_PREPARED and END_PRINT changes directly.
- [Fluidd](https://github.com/fluidd-core/fluidd/releases/tag/v1.39.0)
  and [Klipper-Backup](https://github.com/Staubgeborener/klipper-backup)
  are separate projects. Fluidd v1.39.0 and Klipper-Backup at d68748860d4f84bccf4b613079d2f66624e59c3a are bundled.
  [Package hashes](packages/SHA256SUMS) cover all installation assets.

The GPLv3 license applies to the Helper Script components. Third-party
components retain their respective notices and terms.


## K1 runtime updates

- [Moonraker](https://github.com/Arksine/moonraker/tree/c390c46f04149ca5960b5bc40f4576573e1b0e66) v0.11.0-41 includes a K1 Python 3.8 environment with Requests 2.32.4, urllib3 1.26.20, Jinja2 3.1.6 and certifi 2026.11.20. Tornado 6.4.1 has a local backport for [CVE-2025-47287](https://www.tornadoweb.org/en/stable/releases/v6.5.0.html). The multipart parser stops at the first malformed part. This is a targeted fix for the legacy interpreter.
- [Nginx 1.30.9](https://nginx.org/download/nginx-1.30.9.tar.gz) and [FFmpeg 9.0.3](https://ffmpeg.org/releases/ffmpeg-9.0.3.tar.xz) with [x264](https://code.videolan.org/videolan/x264/-/archive/0480cb05/x264-0480cb05.tar.gz) are built for the K1 Max MIPS32r2 hard-float ABI. See [build notes](build/k1/README.md).
