"""Private, local backup commands for Useful Macros. Never delete the active tree."""
import os
from pathlib import Path
import sys
import tarfile
import tempfile

import setup


def backup(directory, archive):
    if not directory.is_dir():
        raise ValueError("Missing source directory: " + directory.name)
    with tempfile.TemporaryDirectory(dir=str(archive.parent)) as tmp:
        target = Path(tmp) / "backup.tar.gz"
        with tarfile.open(target, "w:gz", dereference=False) as out:
            out.add(directory, arcname=directory.name, filter=lambda item: (
                None if ".git" in Path(item.name).parts else item))
        os.replace(str(target), str(archive))
    print("Saved", archive)


def restore(directory, archive):
    if not archive.is_file():
        raise ValueError("No local backup available.")
    with tempfile.TemporaryDirectory(dir=str(directory.parent)) as tmp:
        with tarfile.open(archive, "r:gz") as src:
            members = src.getmembers()
            links = {Path(m.name) for m in members if m.issym()}
            for entry in members:
                parts = Path(entry.name).parts
                if not parts or parts[0] != directory.name or ".." in parts or any(
                        parent in links for parent in Path(entry.name).parents):
                    raise ValueError("Unexpected archive path.")
                if not (entry.isfile() or entry.isdir() or entry.issym()):
                    raise ValueError("Unsupported archive member.")
                if entry.issym() and (not entry.linkname.startswith(("/usr/data/", "/usr/share/klipper/"))
                                      or ".." in Path(entry.linkname).parts):
                    raise ValueError("Unexpected configuration link.")
            src.extractall(tmp)
        stage = Path(tmp) / directory.name
        if not stage.is_dir() or stage.is_symlink():
            raise ValueError("Missing backup directory.")
        # Keep a reversible copy; the operator must restart services afterwards.
        previous = Path(tempfile.mkdtemp(prefix="before-restore-", dir=str(setup.BACKUPS))) / directory.name
        directory.rename(previous)
        try:
            stage.rename(directory)
        except BaseException:
            previous.rename(directory)
            raise
        print("Previous files retained in", previous)


def main(action):
    if action not in ("-backup_klipper", "-restore_klipper", "-backup_moonraker",
                      "-restore_moonraker", "-reload_camera"):
        raise ValueError("Unknown backup action.")
    setup.idle()
    if action == "-reload_camera":
        if not setup.TEST:
            import subprocess
            subprocess.run(["/usr/bin/auto_uvc.sh"], env=dict(os.environ, ACTION="reload"), check=True)
        return
    database = action.endswith("moonraker")
    name = "database" if database else "config"
    folder = setup.DATA / "printer_data" / name
    dest = setup.BACKUPS / "local"
    dest.mkdir(parents=True, mode=0o700, exist_ok=True)
    dest.chmod(0o700)
    archive = dest / ("backup_" + name + ".tar.gz")
    # Moonraker must not write to the database while it is being copied or replaced.
    if database:
        setup.service("S56moonraker_service", "stop")
    try:
        if action.startswith("-backup"):
            backup(folder, archive)
        else:
            restore(folder, archive)
    finally:
        if database:
            setup.service("S56moonraker_service", "start")
    if action.startswith("-restore"):
        print("Restart Moonraker and Klipper before using restored files.")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except (OSError, ValueError, IndexError, tarfile.TarError) as error:
        sys.exit("ERROR: " + str(error))
