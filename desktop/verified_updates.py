"""Verified Kapcatch installer discovery and staging.

No silent updates: staged installers are launched only after a user's explicit
confirmation, and only if the engine reports no active download tasks.

The update source is the official GitHub Releases API. The published asset must
have a SHA-256 digest from GitHub Releases metadata, and downloads are restricted
to GitHub release asset hosts over HTTPS. Never execute unverified bytes.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

API_URL = "https://api.github.com/repos/mburakharput/Kapcatch/releases/latest"
MAX_INSTALLER_BYTES = 500 * 1024 * 1024
ASSET_PATTERN = re.compile(r"^Kapcatch-Setup-(\d+\.\d+\.\d+)\.exe$", re.I)
VERSION_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?$", re.I)


class UpdateError(RuntimeError):
    pass


def parse_version(value: str) -> tuple[int, int, int, int]:
    match = VERSION_PATTERN.fullmatch(value.strip())
    if not match:
        raise UpdateError("Geçersiz uygulama sürümü")
    major, minor, patch, rc = match.groups()
    # Stable version is newer than every release candidate of the same number.
    return int(major), int(minor), int(patch), 0 if rc is None else -1000000 + int(rc)


def safe_release_url(url: str) -> bool:
    if not isinstance(url, str) or len(url) > 2048:
        return False
    try:
        parts = urlsplit(url)
        hostname = parts.hostname or ""
        return (parts.scheme == "https" and not parts.username and not parts.password
                and parts.port is None
                and hostname in {"github.com", "release-assets.githubusercontent.com",
                                 "objects.githubusercontent.com"})
    except ValueError:
        return False


def official_installer_url(url: str) -> bool:
    if not safe_release_url(url):
        return False
    parts = urlsplit(url)
    return (parts.hostname == "github.com" and
            parts.path.startswith("/mburakharput/Kapcatch/releases/download/"))


class CheckedRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe_release_url(newurl):
            raise UpdateError("Güncelleme güvenilmeyen bir sunucuya yönlendirildi")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener():
    return build_opener(CheckedRedirects())


def _json_get_release():
    request = Request(API_URL, headers={
        "User-Agent": "Kapcatch-Desktop-UpdateChecker",
        "Accept": "application/vnd.github+json",
    })
    try:
        with _opener().open(request, timeout=12) as response:
            data = response.read(1024 * 1024 + 1)
            if len(data) > 1024 * 1024:
                raise UpdateError("Sürüm bilgisi boyut sınırını aşıyor")
            return json.loads(data)
    except HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise UpdateError(
                "Güncelleme yayınına erişilemiyor. Depo özel olabilir veya henüz "
                "herkese açık bir sürüm yayımlanmamış olabilir."
            ) from exc
        raise UpdateError(f"Güncelleme sunucusu HTTP {exc.code} yanıtladı") from exc
    except (OSError, ValueError, URLError) as exc:
        raise UpdateError("Güncelleme bilgisine erişilemedi") from exc


def check_update(current_version: str, release_data: dict | None = None) -> dict:
    """Read and validate a public stable release's checksum before displaying it."""
    if not VERSION_PATTERN.fullmatch(current_version):
        raise UpdateError("Mevcut sürüm geçersiz")
    release = release_data if release_data is not None else _json_get_release()
    if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
        raise UpdateError("Kararlı yayın bulunamadı")
    tag = str(release.get("tag_name") or "").removeprefix("v")
    available = parse_version(tag)
    if available <= parse_version(current_version):
        return {"update_available": False, "current": current_version, "latest": tag}
    for asset in release.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        match = ASSET_PATTERN.fullmatch(str(asset.get("name") or ""))
        if not match or match.group(1) != tag:
            continue
        link = str(asset.get("browser_download_url") or "")
        digest = str(asset.get("digest") or "")
        size = asset.get("size")
        if (not official_installer_url(link) or not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest)
                or not isinstance(size, int) or isinstance(size, bool)
                or not 0 < size <= MAX_INSTALLER_BYTES):
            raise UpdateError("Yayın dosyasının SHA-256 veya boyut doğrulaması eksik")
        return {"update_available": True, "current": current_version,
                "latest": tag, "url": link, "sha256": digest.split(":", 1)[1].lower(),
                "size": size, "filename": asset["name"]}
    raise UpdateError("Doğrulanabilir Windows kurulum dosyası bulunamadı")


def verify_staged_installer(path: str | Path, update: dict) -> None:
    """Recheck the staged EXE immediately before Windows starts the installer."""
    file = Path(path)
    if file.name != update.get("filename") or not file.is_file() or file.is_symlink():
        raise UpdateError("Kurulum dosyası bulunamadı veya güvenli değil")
    expected = update.get("sha256")
    size = update.get("size")
    if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise UpdateError("Geçersiz kurulum SHA-256 kaydı")
    if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= MAX_INSTALLER_BYTES:
        raise UpdateError("Geçersiz kurulum boyutu")
    if file.stat().st_size != size:
        raise UpdateError("Kurulum dosyasının boyutu değişmiş")
    digest = hashlib.sha256()
    with file.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise UpdateError("Kurulum dosyası doğrulamadan sonra değişmiş")



# Publisher certificate pins are embedded in each trusted desktop build.
# Blank pins intentionally prevent automatic installer execution.
SIGNER_PIN_FILE = Path(__file__).resolve().parent / 'trusted-update-signers.json'


def verify_publisher_signature(path: str | Path, *, pin_file: str | Path = SIGNER_PIN_FILE,
                               runner=None) -> str:
    """Require Windows Authenticode Valid and an embedded publisher pin."""
    if sys.platform != 'win32':
        raise UpdateError("Windows dijital imza doğrulaması yalnızca Windows üzerinde yapılabilir")
    try:
        config = json.loads(Path(pin_file).read_text(encoding='utf-8-sig'))
        pins = config.get('sha1Thumbprints')
        if not isinstance(pins, list) or not pins or any(
            not isinstance(pin, str) or not re.fullmatch(r'[0-9A-Fa-f]{40}', pin)
            for pin in pins
        ):
            raise UpdateError("Güvenilir yayıncı sertifikası tanımlı değil. Güncelleme engellendi")
        trusted = {pin.upper() for pin in pins}
    except (OSError, json.JSONDecodeError, TypeError, AttributeError) as exc:
        raise UpdateError("Güvenilir yayıncı sertifikası yapılandırması okunamadı") from exc
    # Escape as a PowerShell single-quoted string; do not use shell=True.
    literal_path = str(Path(path).resolve()).replace("'", "''")
    script = (
        "$ErrorActionPreference='Stop'; "
        "$signature=Get-AuthenticodeSignature -LiteralPath '" + literal_path + "'; "
        "$thumb=if($signature.SignerCertificate){$signature.SignerCertificate.Thumbprint}else{''}; "
        "[pscustomobject]@{status=[string]$signature.Status;thumbprint=$thumb}"
        " | ConvertTo-Json -Compress"
    )
    run = runner or subprocess.run
    try:
        result = run(['powershell.exe', '-NoProfile', '-NonInteractive',
                      '-Command', script],
                     capture_output=True, text=True, timeout=20, check=False)
        if result.returncode != 0:
            raise UpdateError("Windows dijital imza kontrolü başlatılamadı")
        output = json.loads(result.stdout.strip())
        thumb = str(output.get('thumbprint') or '').upper()
        if output.get('status') != 'Valid':
            raise UpdateError("Kurulum dosyasının Windows dijital imzası geçersiz veya eksik")
        if thumb not in trusted:
            raise UpdateError("Kurulum dosyası güvenilen Kapcatch yayıncısıyla imzalanmamış")
        return thumb
    except (OSError, subprocess.TimeoutExpired, ValueError, AttributeError) as exc:
        raise UpdateError("Windows dijital imza doğrulaması tamamlanamadı") from exc


def stage_installer(update: dict, directory: str | Path, opener=None) -> Path:
    """Atomically stage a hash-verified official installer without executing it."""
    if not update.get("update_available") or not official_installer_url(update.get("url")):
        raise UpdateError("Güncelleme bağlantısı geçersiz")
    expected_hash = update.get("sha256")
    expected_size = update.get("size")
    if (not isinstance(expected_hash, str)
            or not re.fullmatch(r"[a-f0-9]{64}", expected_hash)
            or not isinstance(expected_size, int) or isinstance(expected_size, bool)
            or expected_size <= 0 or expected_size > MAX_INSTALLER_BYTES):
        raise UpdateError("Dosya doğrulama bilgileri eksik")
    filename = str(update.get("filename") or "")
    if not ASSET_PATTERN.fullmatch(filename):
        raise UpdateError("Güncelleme dosya adı geçersiz")
    destination = Path(directory)
    destination.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        opener = opener or _opener()
        request = Request(update["url"], headers={"User-Agent": "Kapcatch-Desktop-Updater"})
        with opener.open(request, timeout=30) as response:
            length = response.headers.get("Content-Length")
            if length and (not length.isdecimal() or int(length) != expected_size):
                raise UpdateError("Kurulum dosyasının boyutu uyuşmuyor")
            hasher = hashlib.sha256()
            size = 0
            with tempfile.NamedTemporaryFile(prefix=".kapcatch-update-", suffix=".part",
                                             dir=destination, delete=False) as output:
                temporary = Path(output.name)
                while chunk := response.read(128 * 1024):
                    size += len(chunk)
                    if size > expected_size:
                        raise UpdateError("İndirilen veri beklenen boyutu aştı")
                    output.write(chunk)
                    hasher.update(chunk)
        if size != expected_size or hasher.hexdigest() != expected_hash:
            raise UpdateError("SHA-256 bütünlük kontrolü başarısız")
        final = destination / filename
        os.replace(temporary, final)
        temporary = None
        return final
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
