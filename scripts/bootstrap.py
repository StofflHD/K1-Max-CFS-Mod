"""Optional first-time setup for a stock, rooted K1 Max. Never replace an existing stack."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile

from setup import CFG, DATA, ROOT, REPO, TEST, require, service, write, check_git

BASE = "https://raw.githubusercontent.com/Guilouz/Creality-Helper-Script/b46787a61b3ce2f04ec04d115a73a46c26814057/files/moonraker/"
PACKAGES = {
    "moonraker.tar.gz": (BASE + "moonraker.tar.gz", "ca22e35a2773b3159b5023ace15e9abe305f1e5d01a01eef8fa1b6a3f9ce918a"),
    "nginx.tar.gz": (BASE + "nginx.tar.gz", "586d69ee2b61bf0a6b65e77bcd91bbee28e2b457019a7bcac65898f6f8d7f9f1"),
    "fluidd.zip": ("https://github.com/fluidd-core/fluidd/releases/download/v1.38.2/fluidd.zip",
                   "fe57a4a7cd22f6bd9d39922f0f8a5e26475d823bd1e5f0763186391587f49d2d"),
}


def download(directory, name):
    url, digest = PACKAGES[name]
    target = directory / name
    with urllib.request.urlopen(url, timeout=60) as response, target.open("wb") as stream:
        shutil.copyfileobj(response, stream)
    with target.open("rb") as stream:
        checksum = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    require(checksum.hexdigest() == digest, "Checksum mismatch: " + name)
    return target


def extract(path, directory):
    if path.name == "fluidd.zip":
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                require(not name.startswith("/") and ".." not in name.split("/"), "Invalid ZIP path.")
            archive.extractall(directory / "fluidd")
        require((directory / "fluidd/index.html").is_file(), "Missing Fluidd index.")
        return
    root = path.name.split(".")[0]
    with tarfile.open(path) as archive:
        for entry in archive:
            require(entry.name.split("/")[0] == root and ".." not in entry.name.split("/"),
                    "Invalid archive path.")
            if entry.issym():
                require(entry.linkname == "python3" or
                        (entry.linkname.startswith("/usr/lib/python3.8/") and ".." not in entry.linkname),
                        "Unexpected link in runtime.")
            else:
                require(entry.isfile() or entry.isdir(), "Unexpected runtime entry.")
        archive.extractall(directory)


def check_stack():
    check_git()
    require((CFG / "box.cfg").is_file() and (CFG / "printer.cfg").is_file(),
            "Official CFS firmware required.")
    require((ROOT / "usr/lib/python3.8").is_dir(), "K1 Python 3.8 runtime required.")
    destinations = {
        CFG / "moonraker.conf": REPO / "files/moonraker/moonraker.conf",
        DATA / "printer_data/moonraker.asvc": REPO / "files/moonraker/moonraker.asvc",
        **{ROOT / "usr/bin" / name: REPO / "files/fixes" / name
           for name in ("sudo", "systemctl", "supervisorctl")},
    }
    for name in ("S50nginx", "S56moonraker_service"):
        destinations[ROOT / "etc/init.d" / name] = REPO / "files/services" / name
    directories = [DATA / name for name in ("moonraker", "nginx", "fluidd")]
    for path in list(destinations) + directories:
        require(not path.exists() and not path.is_symlink(),
                "Already present: %s. Use the existing installation." % path)
    require(shutil.disk_usage(str(DATA)).free >= 250 * 1024**2, "At least 250 MiB free storage required.")
    return destinations, directories


def install_stack():
    require(not TEST, "Live bootstrap is disabled in test mode.")
    destinations, directories = check_stack()
    with tempfile.TemporaryDirectory(dir=str(DATA)) as temp:
        staging = Path(temp)
        for name in PACKAGES:
            print("Downloading and verifying", name, flush=True)
            extract(download(staging, name), staging)
        for directory in directories:
            require((staging / directory.name).is_dir(), "Incomplete runtime.")
        for directory in directories:
            (staging / directory.name).rename(directory)
        for path, source in destinations.items():
            write(path, source.read_bytes(), 0o755 if path.name in
                  ("S50nginx", "S56moonraker_service", "supervisorctl", "sudo", "systemctl") else 0o644)
    service("S50nginx", "start")
    service("S56moonraker_service", "start")
    print("Stack installed. Check Fluidd on port 4408 and Klipper Ready before continuing.")


def backup_setup():
    require(not TEST, "GitHub backup setup is disabled in test mode.")
    check_git()
    from setup import idle
    idle()
    folder = DATA / "klipper-backup"
    require(not (CFG / ".git").exists(), "Existing config Git directory. Review before enabling backup.")
    import entware
    import setup
    entware.prepare(setup)
    require(shutil.which("opkg"), "Entware is required for the optional backup.")
    subprocess.run(["opkg", "update"], check=True)
    subprocess.run(["opkg", "install", "bash", "rsync", "jq", "curl", "coreutils-readlink"], check=True)
    if not folder.exists():
        subprocess.run(["git", "clone", "--depth", "1",
                        "https://github.com/Staubgeborener/klipper-backup.git", str(folder)], check=True)
    env = folder / ".env"
    if not env.exists():
        write(env, (REPO / "scripts/klipper-backup.env.example").read_bytes(), 0o600)
    print("Configure the private .env file locally, then enable backup in the install menu.")


if __name__ == "__main__":
    import sys
    try:
        require(len(sys.argv) == 2 and sys.argv[1] in ("stack", "backup"), "Choose stack or backup.")
        require(os.geteuid() == 0, "Run as root.")
        (install_stack if sys.argv[1] == "stack" else backup_setup)()
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError, zipfile.BadZipFile) as error:
        sys.exit("ERROR: " + str(error))
