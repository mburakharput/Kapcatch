"""Shared fail-closed acceptance gate for Kapcatch's two build routes.

PackPilot may compile the application itself or invoke Kapcatch's scripts.
Both routes must present the SAME staged component layout for --stage:
    Kapcatch.exe, prism-motor.exe, prism-native-host.exe,
    ffmpeg.exe, ffprobe.exe, deno.exe, extension/manifest.json
PackPilot owns signing and publishing; this tool never signs or publishes.

Examples:
  python installer/accept-build.py --mode source
  python installer/accept-build.py --mode stage --stage build-windows
  python installer/accept-build.py --mode signed --manifest release/Kapcatch-manifest.json \
     --signature release/Kapcatch-manifest.json.sig \
     --setup release/Kapcatch-Setup-x64.exe
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_PATTERN = re.compile(r"[0-9a-fA-F]{64}\Z")
VERSION_PATTERN = re.compile(r"\d+\.\d+\.\d+(?:-rc\d+)?\Z")
REQUIRED = {
    "Kapcatch.exe": ("desktop/Kapcatch.exe", "Kapcatch.exe"),
    "prism-motor.exe": ("motor/prism-motor.exe", "prism-motor.exe"),
    "prism-native-host.exe": ("motor/prism-native-host.exe", "prism-native-host.exe"),
    "ffmpeg.exe": ("motor/ffmpeg.exe", "ffmpeg.exe"),
    "ffprobe.exe": ("motor/ffprobe.exe", "ffprobe.exe"),
    "deno.exe": ("motor/deno.exe", "deno.exe"),
    "extension/manifest.json": ("extension/manifest.json",),
}


def _load_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def check_source(root: Path = ROOT, *, require_public_key: bool = False) -> dict:
    """Validate shared PackPilot identity, version and key without creating a key."""
    cfg = _load_json(root / "release-config.json")
    info = _load_json(root / "RELEASE-INFO.json")
    version = cfg.get("version")
    if not isinstance(version, str) or not VERSION_PATTERN.fullmatch(version):
        raise ValueError("Invalid release version")
    if version != info.get("version"):
        raise ValueError("Release version mismatch")
    if cfg.get("asset_prefix") != "Kapcatch" or cfg.get("tag_prefix") != "Kapcatch-v":
        raise ValueError("PackPilot application identity mismatch")
    if not isinstance(cfg.get("repository"), str) or not re.fullmatch(
        r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", cfg["repository"]
    ):
        raise ValueError("Invalid release repository")
    if cfg.get("install_scope") not in ("user", "machine"):
        raise ValueError("Invalid install scope")
    key = cfg.get("signing_public_key")
    if not isinstance(key, str) or (key and not KEY_PATTERN.fullmatch(key)):
        raise ValueError("Invalid Ed25519 public key")
    if require_public_key and not key:
        raise ValueError("PackPilot Ed25519 public key not configured; signed release blocked")
    return cfg


def _digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def check_stage(stage: Path, root: Path = ROOT, *, version: str | None = None) -> dict:
    """Validate either build route's output; no signing or installing."""
    cfg = check_source(root)
    expected = version or cfg["version"]
    if not VERSION_PATTERN.fullmatch(expected):
        raise ValueError("Invalid requested stage version")
    stage = stage.resolve(strict=True)
    if not stage.is_dir():
        raise ValueError("Build stage must be a directory")
    found = {}
    for name, alternatives in REQUIRED.items():
        candidates = [stage / rel for rel in alternatives if (stage / rel).is_file()]
        if len(candidates) != 1:
            raise ValueError(f"Missing or ambiguous required build component: {name}")
        path = candidates[0]
        if path.is_symlink() or not path.resolve().is_relative_to(stage):
            raise ValueError(f"Unsafe build component: {name}")
        if path.stat().st_size == 0:
            raise ValueError(f"Empty build component: {name}")
        found[name] = _digest(path)
    manifest = _load_json(stage / "extension/manifest.json")
    if manifest.get("name") != "Kapcatch":
        raise ValueError("Extension brand mismatch")
    version = str(manifest.get("version", ""))
    if version != expected.split("-")[0]:
        raise ValueError("Extension version mismatch")
    installed_manifest = stage / "motor/kapcatch-component-manifest.json"
    if not installed_manifest.exists():
        installed_manifest = stage / "kapcatch-component-manifest.json"
    if installed_manifest.is_file():
        recorded = _load_json(installed_manifest)
        if recorded.get("version") != expected or recorded.get("files") != found:
            raise ValueError("Installed component hashes/version mismatch")
    return {"version": expected, "sha256": found}


def check_signed(manifest: Path, signature: Path, setup: Path, root: Path = ROOT) -> dict:
    """Independent verification of a PackPilot-signed final installer."""
    trusted = check_source(root, require_public_key=True)
    build_config = root / "dist/release-config.json"
    config_path = root / "release-config.json"
    if build_config.is_file():
        generated = _load_json(build_config)
        # Never accept a substituted key or repository from an untrusted build directory.
        for name in ("repository", "asset_prefix", "tag_prefix", "signing_public_key"):
            if generated.get(name) != trusted.get(name):
                raise ValueError(f"Build metadata trust mismatch: {name}")
        if not isinstance(generated.get("version"), str) or not VERSION_PATTERN.fullmatch(generated["version"]):
            raise ValueError("Invalid built release version")
        config_path = build_config
    sys.path.insert(0, str(root / "installer"))
    from verify_packpilot_release import verify
    return verify(manifest, signature, setup, config_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kapcatch shared dual-build acceptance gate")
    parser.add_argument("--mode", choices=("source", "stage", "signed"), required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--version", type=str)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--signature", type=Path)
    parser.add_argument("--setup", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.mode == "source":
            result = check_source(args.root)
        elif args.mode == "stage":
            if args.stage is None:
                parser.error("--stage is required for stage mode")
            result = check_stage(args.stage, args.root, version=args.version)
        else:
            if not all((args.manifest, args.signature, args.setup)):
                parser.error("--manifest, --signature, --setup required for signed mode")
            result = check_signed(args.manifest, args.signature, args.setup, args.root)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAILED Kapcatch {args.mode} acceptance: {exc}", file=sys.stderr)
        return 1
    print(f"PASS Kapcatch {args.mode} acceptance: {result.get('version', 'verified')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
