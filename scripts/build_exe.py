#!/usr/bin/env python
"""Build a standalone Windows executable into ``dist/`` using PyInstaller.

Usage:
    pip install -r requirements.txt -r requirements-dev.txt
    python scripts/build_exe.py

Produces ``dist/media-organizer.exe`` (one-file). It reads
``~/.config/vorg.yaml`` by default (copy ``config.example.yaml`` there first).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller is not installed. Run:\n"
              "    pip install -r requirements-dev.txt")
        return 1

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--name", "media-organizer",
        "--paths", str(ROOT / "src"),
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
        "--collect-submodules", "curl_cffi",
        str(ROOT / "src" / "media_organizer" / "__main__.py"),
    ]
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
