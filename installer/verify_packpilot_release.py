"""PackPilot offline release acceptance gate: independent Ed25519 + SHA256.

Usage:
  python installer/verify_packpilot_release.py --manifest X-manifest.json \
      --signature X-manifest.json.sig --setup X-Setup-x64.exe \
      --config release-config.json

Does not sign, download, publish or execute the installer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def verify(manifest_path: Path, signature_path: Path, installer: Path,
           config_path: Path) -> dict:
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    public_hex = config.get("signing_public_key", "")
    if not isinstance(public_hex, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", public_hex):
        raise ValueError("PackPilot açık anahtar tanımlı değil; yayın engellendi")
    raw = manifest_path.read_bytes()
    if len(raw) > 65536 or not raw:
        raise ValueError("Manifest uzunluğu geçersiz")
    signature_hex = signature_path.read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{128}", signature_hex):
        raise ValueError("Ed25519 imza biçimi geçersiz")
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_hex)).verify(
            bytes.fromhex(signature_hex), raw)
    except InvalidSignature as exc:
        raise ValueError("PackPilot Ed25519 imzası doğrulanamadı") from exc
    manifest = json.loads(raw.decode("utf-8"))
    if (manifest.get("app") != config.get("asset_prefix")
        or manifest.get("version") != config.get("version")
        or manifest.get("tag") != str(config.get("tag_prefix")) + str(config.get("version"))
        or manifest.get("name") != installer.name):
        raise ValueError("PackPilot uygulama/sürüm/dosya kimliği uyuşmuyor")
    if manifest.get("size") != installer.stat().st_size:
        raise ValueError("Setup boyutu imzalı manifest ile uyuşmuyor")
    digest = manifest.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
        raise ValueError("Manifest SHA-256 geçersiz")
    actual = hashlib.sha256()
    with installer.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            actual.update(block)
    if actual.hexdigest() != digest.lower():
        raise ValueError("Setup SHA-256 imzalı manifest ile uyuşmuyor")
    return {"app": manifest["app"], "version": manifest["version"],
            "sha256": actual.hexdigest(), "filename": installer.name}


def main() -> int:
    parser = argparse.ArgumentParser(description="PackPilot Ed25519/SHA256 release gate")
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--signature", required=True, type=Path)
    parser.add_argument("--setup", required=True, type=Path)
    parser.add_argument("--config", type=Path, default=Path("release-config.json"))
    args = parser.parse_args()
    try:
        outcome = verify(args.manifest, args.signature, args.setup, args.config)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print("PackPilot release FAILED:", exc)
        return 1
    print("PackPilot Ed25519/SHA256 verified:", outcome["filename"], outcome["version"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
