"""First-time Entware setup for the K1 MIPS platform. Reuse an existing installation."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request

BASE = "https://bin.entware.net/mipselsf-k3.4"
OPKG_SHA256 = "6c2b6b9d434a4aa7c9afd4f088425e8eddfb8ff0f613d977cfceaf69ddba0035"
CONFIG = """src/gz entware https://bin.entware.net/mipselsf-k3.4
dest root /
lists_dir ext /opt/var/opkg-lists
arch all 100
arch mipsel-3x 150
arch mipsel-3.4 160
"""


def check(api):
    opt = api.ROOT / "opt"
    binary = opt / "bin/opkg"
    if binary.is_file():
        return True
    api.require(not opt.is_symlink() and (not opt.exists() or
                (opt.is_dir() and not any(opt.iterdir()))), "Existing /opt installation needs review.")
    api.require(not (api.DATA / "opt").exists(), "Existing Entware directory needs review.")
    api.require(not (api.ROOT / "etc/init.d/S50unslung").exists() and
                not (api.ROOT / "etc/profile.d/entware.sh").exists(), "Existing Entware startup files need review.")
    if not api.TEST:
        api.require(os.uname().machine == "mips" and sys.version_info[:2] == (3, 8),
                    "Entware requires the K1 MIPS firmware.")
    return False


def prepare(api):
    if check(api):
        return
    api.require(not api.TEST, "Entware installation disabled in test mode.")
    opt = api.ROOT / "opt"
    with urllib.request.urlopen(BASE + "/installer/opkg", timeout=45) as response:
        data = response.read(2 * 1024 * 1024)
    api.require(hashlib.sha256(data).hexdigest() == OPKG_SHA256, "Entware bootstrap checksum mismatch.")
    with tempfile.TemporaryDirectory(dir=str(api.DATA)) as temp:
        stage = Path(temp) / "opt"
        for name in ("bin", "etc", "lib/opkg", "tmp", "var/lock", "var/opkg-lists"):
            (stage / name).mkdir(parents=True, exist_ok=True)
        api.write(stage / "bin/opkg", data, 0o755)
        api.write(stage / "etc/opkg.conf", CONFIG.encode())
        stage.rename(api.DATA / "opt")
    if opt.exists():
        opt.rmdir()
    opt.symlink_to(api.DATA / "opt", target_is_directory=True)
    binary = str(opt / "bin/opkg")
    subprocess.run([binary, "update"], check=True, timeout=180)
    subprocess.run([binary, "install", "entware-opt", "openssh-sftp-server", "ffmpeg"],
                   check=True, timeout=600)
    api.require((opt / "etc/init.d/rc.unslung").is_file(), "Missing Entware startup script.")
    api.require((opt / "bin/ffmpeg").is_file(), "Missing ffmpeg after Entware installation.")
    api.write(api.ROOT / "etc/profile.d/entware.sh", b'export PATH="/opt/bin:/opt/sbin:$PATH"\n')
    api.write(api.ROOT / "etc/init.d/S50unslung", b'#!/bin/sh\nexec /opt/etc/init.d/rc.unslung "$1"\n', 0o755)
    sftp = api.ROOT / "usr/libexec/sftp-server"
    if not sftp.exists() and not sftp.is_symlink() and (opt / "libexec/sftp-server").is_file():
        api.write(sftp, Path("/opt/libexec/sftp-server"))
    print("Entware and ffmpeg installed.")


def ensure_ffmpeg(api):
    prepare(api)
    if not (api.ROOT / "opt/bin/ffmpeg").is_file():
        api.require(not api.TEST, "ffmpeg installation disabled in test mode.")
        binary = str(api.ROOT / "opt/bin/opkg")
        subprocess.run([binary, "update"], check=True, timeout=180)
        subprocess.run([binary, "install", "ffmpeg"], check=True, timeout=600)
    api.require((api.ROOT / "opt/bin/ffmpeg").is_file(), "Entware ffmpeg is required for rendering.")
