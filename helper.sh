#!/bin/sh
# K1 Max + official CFS upgrade. BusyBox sh and Python 3.8.
set -eu
cd "$(dirname "$0")"
export PATH="/opt/bin:/opt/sbin:$PATH"
PYTHON=${K1MC_PYTHON:-python3}
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python 3 is required." >&2; exit 1; }

setup() { "$PYTHON" -B scripts/setup.py "$@"; }
bootstrap() { "$PYTHON" -B scripts/bootstrap.py "$@"; }

if [ "$#" -gt 0 ]; then
  case "$1" in
    stack|backup-setup) bootstrap "${1%%-*}" ;;
    *) setup "$@" ;;
  esac
  exit
fi

ask() {
  printf '%s [y/N] ' "$1"
  IFS= read -r answer || exit 0
  case "$answer" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}

install_profile() {
  fresh=${1:-}
  set --
  if [ "$fresh" = fresh ]; then set -- --fresh; fi
  printf '\nIncludes CFS/KAMP, Fluidd bridge, slot panel, temperature recovery and Moonraker updates.\nIncludes Entware, ffmpeg, Timelapse, buzzer, fans, shapers, useful macros, Z-offset and K1 Max screws.\n'
  if ask "Enable SSH startup recovery?"; then set -- "$@" --ssh; fi
  if ask "Use Thumbnail Only in HelixScreen?"; then set -- "$@" --helixscreen; fi
  if ask "Set timezone to Europe/Berlin?"; then set -- "$@" --timezone; fi
  if ask "Enable configured Klipper-Backup? This uploads configuration to GitHub."; then set -- "$@" --backup; fi
  if [ "$fresh" != fresh ] && ask "Skip service restarts?"; then set -- "$@" --no-restart; fi
  printf "Selected: install %s\n" "$*"
  setup check "$@" || return 0
  if ask "Back up the current files and apply the profile?"; then
    setup install "$@" || echo "Installation failed. Review the error above."
  fi
}

while :; do
  printf '\nK1 Max CFS Mod\n'
  printf '  1  Check printer and installation status\n'
  printf '  2  Fresh setup: Moonraker, Nginx, Fluidd and CFS profile\n'
  printf '  3  Install or update the complete CFS profile\n'
  printf '  4  Prepare optional Klipper-Backup\n'
  printf '  5  OrcaSlicer setup\n'
  printf '  6  Restore the pre-installation configuration\n'
  printf '  7  Apply Creality V1 and V2 logos in Fluidd\n'
  printf '  0  Exit\n'
  printf 'Choose an option: '
  IFS= read -r choice || exit 0
  case "$choice" in
    1) setup status || : ;;
    2)
      printf 'Fresh setup only. Requires a rooted K1 Max with CFS, no active job and a trusted local network.\n'
      if ask "Is the printer idle and free of any existing web stack?"; then install_profile fresh; fi ;;
    3) install_profile ;;
    4)
      if ask "Install backup dependencies and create a private .env template?"; then bootstrap backup || :; fi ;;
    5)
      printf 'Copy these files into OrcaSlicer > Printer settings > Machine G-code:\n'
      printf '  Machine start G-code:    %s/orca/machine_start_gcode.txt\n' "$PWD"
      printf '  Change filament G-code:  %s/orca/change_filament_gcode.txt\n' "$PWD" ;;
    6)
      if ask "Restore original files and restart Klipper and Moonraker?"; then setup uninstall || :; fi ;;
    7) setup logos || : ;;
    0|q|Q) exit 0 ;;
    *) echo "Choose a number from 0 to 7." ;;
  esac
done
