"""Create per-build version resources without editing tracked source files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

VERSION = re.compile(r"(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)(?:-rc(?P<rc>[1-9]\d*))?\Z", re.I)


def validate_version(value: str) -> tuple[int, int, int, int]:
    match = VERSION.fullmatch(value or "")
    if not match:
        raise ValueError("Invalid -Version; use MAJOR.MINOR.PATCH or MAJOR.MINOR.PATCH-rcN")
    parts = (int(match["major"]), int(match["minor"]), int(match["patch"]),
             int(match["rc"] or 0))
    if any(number > 65535 for number in parts):
        raise ValueError("Windows version fields must be <= 65535")
    return parts


def write_resources(version: str, directory: Path) -> None:
    numbers = validate_version(version)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "app-version.json").write_text(
        json.dumps({"version": version}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    windows = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers},
                    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,
                    subtype=0x0, date=(0,0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Kapcatch'),
      StringStruct('FileDescription', 'Kapcatch'),
      StringStruct('FileVersion', {version}),
      StringStruct('ProductName', 'Kapcatch'),
      StringStruct('ProductVersion', {version})
    ])]),
    VarFileInfo([VarStruct('Translation', [1033,1200])])
  ]
)
""".format(numbers=repr(numbers), version=repr(version))
    (directory / "windows-version.txt").write_text(windows, encoding="utf-8")
    (directory / "build-info.json").write_text(
        json.dumps({"version": version, "windows_version": list(numbers)},
                   indent=2) + "\n", encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_resources(args.version, args.output)


if __name__ == "__main__":
    main()
