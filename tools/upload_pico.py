#!/usr/bin/env python3
"""Upload Photon to a Raspberry Pi Pico running MicroPython."""

from __future__ import annotations

import argparse
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


PROJECT_ITEMS = (
    "drivers",
    "gui",
    "photon",
    "color_setup.py",
    "battery.py",
    "config.py",
    "main.py",
)
# mpremote copies whole folders, so these never reach the folder it copies from
IGNORED = ("__pycache__", "*.pyc", ".DS_Store")


def build_upload_commands(project_root: Path, port: str) -> list[list[str]]:
    """Copy commands only: nothing on the Pico is deleted, so settings.json stays."""
    connect = ["connect", port]
    return [
        connect + ["fs", "cp", "-r", str(project_root / "drivers"), ":"],
        connect + ["fs", "cp", "-r", str(project_root / "gui"), ":"],
        connect + ["fs", "cp", "-r", str(project_root / "photon"), ":"],
        connect
        + ["fs", "cp", str(project_root / "color_setup.py"), ":color_setup.py"],
        connect + ["fs", "cp", str(project_root / "battery.py"), ":battery.py"],
        connect + ["fs", "cp", str(project_root / "config.py"), ":config.py"],
        connect + ["fs", "cp", str(project_root / "main.py"), ":main.py"],
        # A hard reset: soft-reset would stop in the raw REPL without main.py
        connect + ["reset"],
    ]


def copy_project(project_root: Path, target: Path) -> None:
    """A clean copy of the files for the Pico, without caches."""
    for name in PROJECT_ITEMS:
        source = project_root / name
        if source.is_dir():
            shutil.copytree(source, target / name, ignore=shutil.ignore_patterns(*IGNORED))
        else:
            shutil.copy(source, target / name)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--port",
        default="auto",
        help="serial device such as /dev/cu.usbmodem101 (default: auto)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print commands without contacting the Pico"
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    project_root = Path(__file__).resolve().parent.parent
    missing = [name for name in PROJECT_ITEMS if not (project_root / name).exists()]
    if missing:
        print(f"Missing project files: {', '.join(missing)}", file=sys.stderr)
        return 1

    prefix = [sys.executable, "-m", "mpremote"]
    with tempfile.TemporaryDirectory(prefix="photon-upload-") as folder:
        clean = Path(folder)
        copy_project(project_root, clean)
        for command in build_upload_commands(clean, args.port):
            full_command = prefix + command
            print("+", shlex.join(full_command), flush=True)
            if not args.dry_run:
                subprocess.run(full_command, check=True)

    if not args.dry_run:
        print("Photon uploaded. The Pico was reset and main.py is starting.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        print(
            "Upload failed. Check the USB cable, close serial monitors, and pass --port if auto-detection is ambiguous.",
            file=sys.stderr,
        )
        raise SystemExit(error.returncode) from error
