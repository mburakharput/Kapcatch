"""Select a checksum-verified standalone yt-dlp sidecar for packaged builds.

An unverified/corrupt sidecar NEVER replaces the bundled extractor.
The app refreshes this choice only when the engine process starts.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import config

MAX_YTDLP_BYTES = 150 * 1024 * 1024


def sidecar_info(state_dir: Path | None = None) -> dict:
    state_dir = Path(state_dir or config.STATE_DIR)
    tools = state_dir / "tools"
    binary = tools / "yt-dlp.exe"
    manifest = tools / "yt-dlp-manifest.json"
    try:
        if binary.is_symlink() or manifest.is_symlink():
            raise ValueError("Symlinks are not trusted")
        if not binary.is_file() or not manifest.is_file():
            raise ValueError("No verified sidecar")
        if manifest.stat().st_size > 8192:
            raise ValueError("Manifest is oversized")
        record = json.loads(manifest.read_text(encoding="utf-8"))
        sha = record.get("sha256")
        size = record.get("size")
        version = record.get("version")
        if (not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{64}", sha)
                or not isinstance(size, int) or isinstance(size, bool)
                or not 2 <= size <= MAX_YTDLP_BYTES
                or not isinstance(version, str)
                or not re.fullmatch(r"\d{4}\.\d{1,2}\.\d{1,2}", version)):
            raise ValueError("Manifest data invalid")
        if binary.stat().st_size != size:
            raise ValueError("Size mismatch")
        digest = hashlib.sha256()
        with binary.open("rb") as stream:
            if stream.read(2) != b"MZ":
                raise ValueError("Not a Windows executable")
            stream.seek(0)
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        if digest.hexdigest() != sha:
            raise ValueError("SHA-256 mismatch")
        return {"available": True, "path": str(binary), "version": version}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {"available": False, "path": None, "version": None}


def command_for_engine(frozen: bool | None = None, executable: str | None = None,
                       state_dir: Path | None = None) -> list[str]:
    is_frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    binary = executable or sys.executable
    if not is_frozen:
        return [binary, "-m", "yt_dlp"]
    verified = sidecar_info(state_dir)
    if verified["available"]:
        return [verified["path"]]
    return [binary, "--yt-dlp-cli"]
