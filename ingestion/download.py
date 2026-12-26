"""Download the raw files into data/raw and verify each one by SHA-256.

Run:  python ingestion/download.py
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SOURCES = Path(__file__).with_name("sources.yml")


def sha256(path: Path) -> str:
    """Return the SHA-256 of a file, read in 1 MB blocks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(name: str, spec: dict) -> str:
    """Download one file unless a verified copy already exists."""
    target = RAW / name
    if target.exists() and sha256(target) == spec["sha256"]:
        return "already verified"
    partial = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(spec["url"], headers={"User-Agent": "portfolio-pipeline"})
    with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as handle:
        while block := response.read(1 << 20):
            handle.write(block)
    found = sha256(partial)
    if found != spec["sha256"]:
        partial.unlink()
        raise ValueError(f"{name}: expected SHA-256 {spec['sha256']}, got {found}")
    partial.replace(target)
    return "downloaded and verified"


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, spec in yaml.safe_load(SOURCES.read_text(encoding="utf-8")).items():
        print(f"{name}: {fetch(name, spec)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
