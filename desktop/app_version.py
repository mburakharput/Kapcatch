"""Installed app version as embedded at build time.

Never infer the current version from the latest online release: comparing
against the actual installed version prevents repeated update prompts.
"""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_VERSION = "0.4.0-rc1"
VERSION_FILE = Path(__file__).resolve().parent / "app-version.json"


def installed_version(path: str | Path = VERSION_FILE) -> str:
    try:
        version = json.loads(Path(path).read_text(encoding="utf-8-sig")).get("version")
        if isinstance(version, str):
            from verified_updates import VERSION_PATTERN
            if VERSION_PATTERN.fullmatch(version):
                return version
    except (OSError, ValueError, AttributeError):
        pass
    return DEFAULT_VERSION
