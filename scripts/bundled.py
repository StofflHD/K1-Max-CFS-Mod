"""Verify installer payloads from this checkout before use."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "packages"


def package(name):
    path = ROOT / name
    checksums = dict(line.split("  ", 1)[::-1] for line in (ROOT / "SHA256SUMS").read_text().splitlines())
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    if checksum.hexdigest() != checksums.get(name):
        raise ValueError("Checksum mismatch: " + name)
    return path
