"""Read-only installed-component diagnostics.

This checks local installation consistency, not publisher authenticity.
Publisher trust for updates is enforced separately by verified_updates.py.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

COMPONENTS = (
    "Kapcatch.exe", "prism-motor.exe", "prism-native-host.exe",
    "ffmpeg.exe", "ffprobe.exe", "deno.exe", "extension/manifest.json",
)
MAX_FILE_BYTES = 700 * 1024 * 1024
HASH_PATTERN = re.compile(r"^[a-f0-9]{64}$")


def installation_report(root: Path, *, require_manifest=True) -> dict:
    root = Path(root)
    record = root / "kapcatch-component-manifest.json"
    issues = []
    if not record.is_file():
        if require_manifest:
            issues.append("Bileşen manifest dosyası eksik")
        manifest = {}
    else:
        try:
            if record.stat().st_size > 32 * 1024:
                raise ValueError("manifest too large")
            manifest = json.loads(record.read_text(encoding="utf-8-sig"))
            if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
                raise ValueError("invalid manifest")
        except (OSError, ValueError):
            issues.append("Bileşen manifest dosyası geçersiz")
            manifest = {}
    hashes = manifest.get("files") or {}
    for relative in COMPONENTS:
        location = root / Path(relative)
        if not location.is_file():
            issues.append(f"Eksik bileşen: {relative}")
            continue
        if location.is_symlink():
            issues.append(f"Güvenli olmayan bileşen bağlantısı: {relative}")
            continue
        try:
            size = location.stat().st_size
            if size <= 0 or size > MAX_FILE_BYTES:
                issues.append(f"Beklenmeyen bileşen boyutu: {relative}")
                continue
            expected = hashes.get(relative)
            if not isinstance(expected, str) or not HASH_PATTERN.fullmatch(expected):
                if require_manifest:
                    issues.append(f"Bütünlük kaydı bulunamadı: {relative}")
                continue
            sha = hashlib.sha256()
            with location.open("rb") as stream:
                while chunk := stream.read(1024 * 1024):
                    sha.update(chunk)
            if sha.hexdigest() != expected:
                issues.append(f"Kurulum dosyası manifestle eşleşmiyor: {relative}")
        except OSError as exc:
            issues.append(f"Okunamayan bileşen: {relative} ({type(exc).__name__})")
    return {"ok": not issues, "issues": issues, "version": str(manifest.get("version") or "")}
