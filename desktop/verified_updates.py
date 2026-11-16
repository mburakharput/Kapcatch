"""PackPilot-compatible Ed25519 verified Kapcatch updates.

Trust anchor: the public key embedded at build time, NEVER downloaded from
GitHub. PackPilot signs the raw manifest JSON bytes, writes an ASCII hex
Ed25519 signature to <prefix>-manifest.json.sig, and publishes both alongside
the matching Setup EXE. An Authenticode signature is optional and separate.

Only official stable application-specific tags are eligible. No download or
installer execution occurs without an explicit user action.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

MAX_INSTALLER_BYTES = 500 * 1024 * 1024
MAX_MANIFEST_BYTES = 64 * 1024
MAX_SIGNATURE_BYTES = 512
MAX_RELEASE_JSON_BYTES = 4 * 1024 * 1024
VERSION_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?$", re.I)
SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
PUBLIC_KEY_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
SIGNATURE_PATTERN = re.compile(r"^[0-9a-fA-F]{128}$")
CHANNEL_FILE = Path(__file__).resolve().parent / "update-channel.json"


class UpdateError(RuntimeError):
    pass


def parse_version(value: str) -> tuple[int, int, int, int]:
    if not isinstance(value, str):
        raise UpdateError("Geçersiz uygulama sürümü")
    match = VERSION_PATTERN.fullmatch(value.strip())
    if not match:
        raise UpdateError("Geçersiz uygulama sürümü")
    major, minor, patch, rc = match.groups()
    return int(major), int(minor), int(patch), 0 if rc is None else -1000000 + int(rc)


def load_channel(path: str | Path = CHANNEL_FILE) -> dict:
    """Read immutable build-bundled trust configuration, fail closed."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise UpdateError("Güncelleme kanalı yapılandırması okunamadı") from exc
    if not isinstance(data, dict):
        raise UpdateError("Güncelleme kanalı geçersiz")
    repository = data.get("repository")
    prefix = data.get("asset_prefix")
    tag_prefix = data.get("tag_prefix")
    public_key = data.get("signing_public_key")
    if (not isinstance(repository, str) or not re.fullmatch(
            r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
        or not isinstance(prefix, str) or
        not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,63}", prefix)
        or not isinstance(tag_prefix, str) or
        not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{1,100}-v", tag_prefix)):
        raise UpdateError("PackPilot yayın kanalı veya uygulama kimliği geçersiz")
    if not isinstance(public_key, str) or not PUBLIC_KEY_PATTERN.fullmatch(public_key):
        raise UpdateError(
            "PackPilot Ed25519 açık anahtarı tanımlı değil. Güvenli güncelleme devre dışı")
    return {"repository": repository, "asset_prefix": prefix,
            "tag_prefix": tag_prefix, "signing_public_key": public_key.lower()}


def safe_release_url(url: str) -> bool:
    if not isinstance(url, str) or len(url) > 2048:
        return False
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https" and not parts.username and
                not parts.password and parts.port is None and
                parts.hostname in {"api.github.com", "github.com", "release-assets.githubusercontent.com",
                                   "objects.githubusercontent.com"})
    except ValueError:
        return False


def official_asset_url(url: str, channel: dict, tag: str, name: str) -> bool:
    if (not safe_release_url(url) or not isinstance(tag, str) or
            not isinstance(name, str) or not isinstance(channel, dict) or
            not isinstance(channel.get("repository"), str)):
        return False
    parts = urlsplit(url)
    expected = f"/{channel['repository']}/releases/download/{quote(tag, safe='')}/{quote(name, safe='')}"
    return parts.hostname == "github.com" and parts.path == expected and not parts.query and not parts.fragment


def official_installer_url(url: str, channel: dict | None = None, tag: str | None = None,
                           name: str | None = None) -> bool:
    # Called by the staging path, which always supplies the verified identity.
    if channel is None or tag is None or name is None:
        return False
    return official_asset_url(url, channel, tag, name)


class CheckedRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe_release_url(newurl):
            raise UpdateError("Güncelleme güvenilmeyen bir sunucuya yönlendirildi")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener():
    return build_opener(CheckedRedirects())


def _read_url(url: str, limit: int, *, transport=None) -> bytes:
    if not safe_release_url(url):
        raise UpdateError("Güvenilmeyen güncelleme bağlantısı")
    try:
        request = Request(url, headers={"User-Agent": "Kapcatch-PackPilot-UpdateChecker"})
        with (transport or _opener()).open(request, timeout=15) as response:
            result = response.read(limit + 1)
        if len(result) > limit:
            raise UpdateError("Güncelleme meta verisi boyut sınırını aşıyor")
        return result
    except HTTPError as exc:
        raise UpdateError(f"GitHub yayın dosyasına erişilemedi: HTTP {exc.code}") from exc
    except (OSError, URLError) as exc:
        raise UpdateError("GitHub yayın dosyasına erişilemedi") from exc


def _json_get_releases(channel: dict) -> list[dict]:
    """Shared PackPilot repository can host many applications.

    Never use /releases/latest: it would select whichever other app was
    published most recently.
    """
    releases: list[dict] = []
    for page in range(1, 6):
        url = (f"https://api.github.com/repos/{channel['repository']}/releases"
               f"?per_page=100&page={page}")
        raw = _read_url(url, MAX_RELEASE_JSON_BYTES)
        try:
            batch = json.loads(raw)
        except (ValueError, UnicodeError) as exc:
            raise UpdateError("GitHub sürüm listesi geçersiz") from exc
        if not isinstance(batch, list):
            raise UpdateError("GitHub sürüm listesi geçersiz")
        releases.extend(batch)
        if len(batch) < 100:
            break
    return releases


def _asset(release: dict, name: str, channel: dict, tag: str) -> dict:
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise UpdateError("GitHub yayın dosyaları listesi geçersiz")
    matches = [asset for asset in assets
               if isinstance(asset, dict) and asset.get("name") == name]
    if len(matches) != 1:
        raise UpdateError(f"PackPilot yayın dosyası eksik veya yinelenmiş: {name}")
    candidate = matches[0]
    link = candidate.get("browser_download_url")
    if not official_asset_url(link, channel, tag, name):
        raise UpdateError("PackPilot yayın dosyası beklenmeyen depodan geliyor")
    return candidate


def _verify_manifest(raw: bytes, signature_ascii: bytes, channel: dict) -> dict:
    if not raw or len(raw) > MAX_MANIFEST_BYTES or len(signature_ascii) > MAX_SIGNATURE_BYTES:
        raise UpdateError("PackPilot imzalı manifest boyutu geçersiz")
    try:
        signature_hex = signature_ascii.decode("ascii").strip()
        if not SIGNATURE_PATTERN.fullmatch(signature_hex):
            raise ValueError("invalid hex signature")
        key = Ed25519PublicKey.from_public_bytes(
            bytes.fromhex(channel["signing_public_key"]))
        key.verify(bytes.fromhex(signature_hex), raw)
        manifest = json.loads(raw)
    except (ValueError, InvalidSignature, UnicodeError, TypeError) as exc:
        raise UpdateError("PackPilot Ed25519 manifest imzası geçersiz") from exc
    if not isinstance(manifest, dict):
        raise UpdateError("PackPilot manifest biçimi geçersiz")
    return manifest


def _valid_setup_name(name: str, prefix: str | None = None) -> bool:
    """Accept a single safe Windows .exe basename, never a path or URL.

    The signed release manifest chooses the exact filename; neither the
    application prefix nor the release version determines that filename.
    """
    if not isinstance(name, str) or not 5 <= len(name) <= 180:
        return False
    if ".." in name or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\\.exe", name, re.I):
        return False
    stem = name[:-4].split(".", 1)[0].upper()
    # Windows device names are not usable as regular files even with .exe.
    if stem in {"CON", "PRN", "AUX", "NUL"} or re.fullmatch(r"(COM|LPT)[1-9]", stem):
        return False
    return True

def check_update(current_version: str, release_data: list[dict] | dict | None = None,
                 *, channel: dict | None = None, transport=None) -> dict:
    """Only return a newer release after its PackPilot signature is verified."""
    parse_version(current_version)
    cfg = load_channel() if channel is None else channel
    # Validation of the key also matters for injected test configurations.
    if not PUBLIC_KEY_PATTERN.fullmatch(str(cfg.get("signing_public_key", ""))):
        raise UpdateError("PackPilot Ed25519 açık anahtarı tanımlı değil")
    releases = release_data if release_data is not None else _json_get_releases(cfg)
    if isinstance(releases, dict):
        releases = [releases]
    if not isinstance(releases, list):
        raise UpdateError("GitHub sürüm listesi geçersiz")
    candidates = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
            continue
        tag = release.get("tag_name")
        if not isinstance(tag, str) or not tag.startswith(cfg["tag_prefix"]):
            continue
        version = tag[len(cfg["tag_prefix"]):]
        if not VERSION_PATTERN.fullmatch(version) or "-rc" in version.lower():
            continue
        if parse_version(version) > parse_version(current_version):
            candidates.append((parse_version(version), version, tag, release))
    if not candidates:
        return {"update_available": False, "current": current_version,
                "latest": current_version}
    _, version, tag, release = max(candidates, key=lambda item: item[0])
    prefix = cfg["asset_prefix"]
    manifest_name = f"{prefix}-manifest.json"
    signature_name = manifest_name + ".sig"
    manifest_asset = _asset(release, manifest_name, cfg, tag)
    signature_asset = _asset(release, signature_name, cfg, tag)
    raw = _read_url(manifest_asset["browser_download_url"],
                    MAX_MANIFEST_BYTES, transport=transport)
    signature = _read_url(signature_asset["browser_download_url"],
                          MAX_SIGNATURE_BYTES, transport=transport)
    manifest = _verify_manifest(raw, signature, cfg)
    if (manifest.get("app") != prefix or manifest.get("version") != version or
            manifest.get("tag") != tag):
        raise UpdateError("PackPilot imzalı manifest uygulama/sürüm eşleşmesi başarısız")
    filename = manifest.get("name")
    if not _valid_setup_name(filename):
        raise UpdateError("PackPilot kurulum dosyası adı geçersiz")
    size = manifest.get("size")
    digest = manifest.get("sha256")
    if (not isinstance(size, int) or isinstance(size, bool)
            or not 0 < size <= MAX_INSTALLER_BYTES
            or not isinstance(digest, str) or not SHA256_PATTERN.fullmatch(digest)):
        raise UpdateError("PackPilot kurulum boyutu veya SHA-256 geçersiz")
    exe_asset = _asset(release, filename, cfg, tag)
    if exe_asset.get("size") != size:
        raise UpdateError("PackPilot kurulum dosyası boyutu manifest ile eşleşmiyor")
    github_digest = exe_asset.get("digest")
    if github_digest and github_digest.lower() != "sha256:" + digest.lower():
        raise UpdateError("GitHub ve PackPilot SHA-256 kayıtları uyuşmuyor")
    return {"update_available": True, "current": current_version,
            "latest": version, "tag": tag, "url": exe_asset["browser_download_url"],
            "sha256": digest.lower(), "size": size, "filename": filename,
            "repository": cfg["repository"], "asset_prefix": prefix,
            "tag_prefix": cfg["tag_prefix"], "signature_verified": True}


def verify_staged_installer(path: str | Path, update: dict) -> None:
    """Recheck file metadata and signed hash immediately before launching."""
    file = Path(path)
    if (not update.get("signature_verified") or
            not _valid_setup_name(update.get("filename")) or
            file.name != update.get("filename") or not file.is_file()
            or file.is_symlink()):
        raise UpdateError("Kurulum dosyası veya imzalı PackPilot kaydı güvenli değil")
    expected = update.get("sha256")
    size = update.get("size")
    if not isinstance(expected, str) or not SHA256_PATTERN.fullmatch(expected):
        raise UpdateError("Geçersiz kurulum SHA-256 kaydı")
    if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= MAX_INSTALLER_BYTES:
        raise UpdateError("Geçersiz kurulum boyutu")
    if file.stat().st_size != size:
        raise UpdateError("Kurulum dosyasının boyutu değişmiş")
    hasher = hashlib.sha256()
    with file.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            hasher.update(chunk)
    if hasher.hexdigest() != expected.lower():
        raise UpdateError("Kurulum dosyası imzalı manifest doğrulamasından sonra değişmiş")


def stage_installer(update: dict, directory: str | Path, opener=None) -> Path:
    """Atomically stage only the Setup linked to a verified Ed25519 manifest."""
    cfg = {"repository": update.get("repository"),
           "asset_prefix": update.get("asset_prefix"),
           "tag_prefix": update.get("tag_prefix")}
    if (not update.get("signature_verified") or
            not official_installer_url(update.get("url"), cfg,
                                       update.get("tag"), update.get("filename")) or
            not _valid_setup_name(update.get("filename"))):
        raise UpdateError("İmzalı PackPilot kurulum bağlantısı geçersiz")
    digest = update.get("sha256")
    expected_size = update.get("size")
    if (not isinstance(digest, str) or not SHA256_PATTERN.fullmatch(digest) or
            not isinstance(expected_size, int) or isinstance(expected_size, bool) or
            not 0 < expected_size <= MAX_INSTALLER_BYTES):
        raise UpdateError("İmzalı PackPilot kurulum doğrulama bilgisi eksik")
    destination = Path(directory)
    destination.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        request = Request(update["url"], headers={"User-Agent": "Kapcatch-PackPilot-Updater"})
        with (opener or _opener()).open(request, timeout=30) as response:
            length = response.headers.get("Content-Length")
            if length and (not length.isdecimal() or int(length) != expected_size):
                raise UpdateError("Kurulum dosyasının boyutu uyuşmuyor")
            size = 0
            hasher = hashlib.sha256()
            with tempfile.NamedTemporaryFile(prefix=".kapcatch-update-", suffix=".part",
                                             dir=destination, delete=False) as output:
                temporary = Path(output.name)
                while chunk := response.read(128 * 1024):
                    size += len(chunk)
                    if size > expected_size:
                        raise UpdateError("Kurulum dosyası beklenen boyutu aştı")
                    output.write(chunk)
                    hasher.update(chunk)
        if size != expected_size or hasher.hexdigest() != digest.lower():
            raise UpdateError("PackPilot imzalı SHA-256 doğrulaması başarısız")
        final = destination / update["filename"]
        if final.is_symlink():
            raise UpdateError("Güncelleme dosyası sembolik bağlantıya yazılamaz")
        os.replace(temporary, final)
        temporary = None
        return final
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
