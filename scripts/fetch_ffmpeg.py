#!/usr/bin/env python3
"""Fetch a static FFmpeg build into vendor/ffmpeg/ for local development.

The shipped desktop installer bundles FFmpeg as a sidecar instead of running
this script; this exists so a developer can get a working media engine without
installing anything system-wide. No package manager, no root, no cost.

Usage:  python3 scripts/fetch_ffmpeg.py
        python3 scripts/fetch_ffmpeg.py --check
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import stat
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "vendor" / "ffmpeg"

BUILDS = {
    ("linux", "x86_64"): (
        "https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz",
        "tar.xz",
    ),
    ("linux", "aarch64"): (
        "https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-arm64-static.tar.xz",
        "tar.xz",
    ),
    ("darwin", "x86_64"): ("https://evermeet.cx/ffmpeg/getrelease/ffmpeg/zip", "zip"),
    ("darwin", "arm64"): ("https://evermeet.cx/ffmpeg/getrelease/ffmpeg/zip", "zip"),
    ("windows", "amd64"): (
        "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
        "zip",
    ),
}
PROBE_BUILDS = {"darwin": "https://evermeet.cx/ffmpeg/getrelease/ffprobe/zip"}


def exe(name: str) -> str:
    return f"{name}.exe" if os.name == "nt" else name


def existing() -> list[Path]:
    found = []
    for name in ("ffmpeg", "ffprobe"):
        candidate = DEST / exe(name)
        if candidate.exists():
            found.append(candidate)
    return found


def unpack(archive: Path, kind: str, workdir: Path) -> None:
    if kind == "tar.xz":
        with tarfile.open(archive) as tar:
            for member in tar.getmembers():
                base = os.path.basename(member.name)
                if base in ("ffmpeg", "ffprobe") and member.isfile():
                    member.name = base
                    tar.extract(member, workdir, filter="data")
    else:
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                base = os.path.basename(info.filename)
                if base in ("ffmpeg.exe", "ffprobe.exe", "ffmpeg", "ffprobe"):
                    info.filename = base
                    zf.extract(info, workdir)


def fetch(url: str, kind: str) -> bool:
    print(f"Downloading {url}")
    DEST.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        archive = tmpdir / "ffmpeg-archive"
        try:
            with urllib.request.urlopen(url, timeout=120) as response, archive.open("wb") as fh:
                shutil.copyfileobj(response, fh)
            unpack(archive, kind, tmpdir)
        except Exception as err:  # noqa: BLE001 - report and let the caller continue
            print(f"  failed: {err}")
            return False
        moved = 0
        for name in ("ffmpeg", "ffprobe"):
            source = tmpdir / exe(name)
            if not source.exists():
                source = tmpdir / name
            if source.exists():
                target = DEST / exe(name)
                shutil.move(str(source), target)
                target.chmod(target.stat().st_mode | stat.S_IEXEC)
                print(f"  installed {target.relative_to(ROOT)}")
                moved += 1
    return moved > 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="only report what is present")
    args = parser.parse_args()

    if args.check:
        for path in existing():
            print(path)
        return 0 if existing() else 1

    machine = platform.machine().lower()
    system = platform.system().lower()
    key = (system, {"x86_64": "amd64"}.get(machine, machine) if system == "windows" else machine)
    if key not in BUILDS:
        print(f"No static build known for {system}/{machine}.")
        print("Install FFmpeg with your package manager and set ACD_FFMPEG to its path.")
        return 1

    url, kind = BUILDS[key]
    ok = fetch(url, kind)
    if system == "darwin" and "ffprobe" in PROBE_BUILDS:
        fetch(PROBE_BUILDS["darwin"], "zip")

    for path in existing():
        print(f"present: {path}")
    if not ok:
        print("FFmpeg could not be fetched. Rendering will report it as unavailable.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
