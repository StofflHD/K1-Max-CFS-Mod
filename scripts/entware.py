"""First-time Entware setup for the K1 MIPS platform. Reuse an existing installation."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from bundled import package

CONFIG = """src k1 file://{feed}
dest root /
lists_dir ext /opt/var/opkg-lists
arch all 100
arch mipsel-3x 150
arch mipsel-3.4 160
"""


def install_packages(api, *names):
    feed = package("entware/Packages").parent
    for line in (feed / "Packages").read_text().splitlines():
        if line.startswith("Filename: "):
            package("entware/" + line.split(": ", 1)[1])
    binary = str(api.ROOT / "opt/bin/opkg")
    with tempfile.TemporaryDirectory(dir=str(api.DATA)) as temp:
        config = Path(temp) / "opkg.conf"
        config.write_text(CONFIG.format(feed=feed).replace("/opt/var/opkg-lists", temp))
        command = [binary, "-f", str(config)]
        subprocess.run(command + ["update"], check=True, timeout=180)
        subprocess.run(command + ["install", *names], check=True, timeout=600)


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
    data = package("opkg").read_bytes()
    with tempfile.TemporaryDirectory(dir=str(api.DATA)) as temp:
        stage = Path(temp) / "opt"
        for name in ("bin", "etc", "lib/opkg", "tmp", "var/lock", "var/opkg-lists"):
            (stage / name).mkdir(parents=True, exist_ok=True)
        api.write(stage / "bin/opkg", data, 0o755)
        api.write(stage / "etc/opkg.conf", CONFIG.format(feed=api.REPO / "packages/entware").encode())
        stage.rename(api.DATA / "opt")
    if opt.exists():
        opt.rmdir()
    opt.symlink_to(api.DATA / "opt", target_is_directory=True)
    install_packages(api, "entware-opt", "openssh-sftp-server", "ffmpeg")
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
        install_packages(api, "ffmpeg")
    api.require((api.ROOT / "opt/bin/ffmpeg").is_file(), "Entware ffmpeg is required for rendering.")
