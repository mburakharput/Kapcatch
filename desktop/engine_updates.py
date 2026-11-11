"""Manually initiated, verified yt-dlp sidecar updates.

No silent background network requests or downloads. Updates are staged in the
user profile; a bundled yt-dlp remains available as fallback. Restart the
engine to activate a newly verified sidecar.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.request import Request
from verified_updates import UpdateError, _opener, safe_release_url

YT_DLP_API = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
YT_DLP_MAX_BYTES = 150 * 1024 * 1024
DATE_VERSION = re.compile(r"^\d{4}\.\d{1,2}\.\d{1,2}$")


def check_yt_dlp_release(release_data=None):
    if release_data is None:
        req = Request(YT_DLP_API, headers={"User-Agent": "Kapcatch-YtDlp-Update",
                                          "Accept": "application/vnd.github+json"})
        with _opener().open(req, timeout=12) as response:
            body = response.read(1024 * 1024 + 1)
            if len(body) > 1024 * 1024:
                raise UpdateError("yt-dlp sürüm yanıtı çok büyük")
            release_data = json.loads(body)
    if not isinstance(release_data, dict) or release_data.get("draft") or release_data.get("prerelease"):
        raise UpdateError("Kararlı yt-dlp sürümü bulunamadı")
    version = str(release_data.get("tag_name") or "")
    if not DATE_VERSION.fullmatch(version):
        raise UpdateError("Geçersiz yt-dlp sürümü")
    for asset in release_data.get("assets") or []:
        if not isinstance(asset, dict) or asset.get("name") != "yt-dlp.exe":
            continue
        uri = asset.get("browser_download_url")
        digest = str(asset.get("digest") or "")
        size = asset.get("size")
        if (not isinstance(uri, str)
                or not uri.startswith("https://github.com/yt-dlp/yt-dlp/releases/download/")
                or not safe_release_url(uri)
                or not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest)
                or not isinstance(size, int) or isinstance(size, bool)
                or not 2 <= size <= YT_DLP_MAX_BYTES):
            raise UpdateError("yt-dlp yayımında güvenilir SHA-256 veya boyut bulunamadı")
        return {"version": version, "url": uri, "size": size,
                "sha256": digest.split(":", 1)[1].lower()}
    raise UpdateError("Doğrulanabilir yt-dlp.exe dosyası yayımlanmamış")


def install_yt_dlp_sidecar(release: dict, state_dir: str | Path, opener=None):
    """Atomically stage the binary. A manifest mismatch automatically falls back."""
    url = release.get("url")
    digest = release.get("sha256")
    size = release.get("size")
    version = release.get("version")
    if (not isinstance(url, str) or
        not url.startswith("https://github.com/yt-dlp/yt-dlp/releases/download/")
        or not safe_release_url(url)
        or not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest)
        or not isinstance(size, int) or isinstance(size, bool)
        or not 2 <= size <= YT_DLP_MAX_BYTES
        or not isinstance(version, str) or not DATE_VERSION.fullmatch(version)):
        raise UpdateError("yt-dlp güvenlik metadatası geçersiz")
    target = Path(state_dir) / "tools"
    target.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        request = Request(url, headers={"User-Agent": "Kapcatch-YtDlp-Update"})
        with (opener or _opener()).open(request, timeout=30) as response:
            length = response.headers.get("Content-Length")
            if length and (not length.isdecimal() or int(length) != size):
                raise UpdateError("yt-dlp boyutu uyuşmuyor")
            with tempfile.NamedTemporaryFile(dir=target, prefix=".yt-dlp-", suffix=".part",
                                             delete=False) as output:
                temporary = Path(output.name)
                sha = hashlib.sha256()
                total = 0
                first = True
                while chunk := response.read(128 * 1024):
                    if first and not chunk.startswith(b"MZ"):
                        raise UpdateError("İndirilen dosya Windows çalıştırılabilir dosyası değil")
                    first = False
                    total += len(chunk)
                    if total > size:
                        raise UpdateError("yt-dlp veri boyutu sınırı aşıldı")
                    sha.update(chunk)
                    output.write(chunk)
        if total != size or sha.hexdigest() != digest:
            raise UpdateError("yt-dlp SHA-256 doğrulaması başarısız")
        os.replace(temporary, target / "yt-dlp.exe")
        temporary = None
        manifest = {"version": version, "size": size, "sha256": digest}
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target,
                                         prefix=".yt-dlp-manifest-", suffix=".part",
                                         delete=False) as f:
            temporary = Path(f.name)
            json.dump(manifest, f, ensure_ascii=False)
        os.replace(temporary, target / "yt-dlp-manifest.json")
        temporary = None
        return {"version": version, "path": str(target / "yt-dlp.exe")}
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def remove_yt_dlp_sidecar(state_dir: str | Path):
    """Return to bundled yt-dlp on next engine start."""
    tools = Path(state_dir) / "tools"
    (tools / "yt-dlp-manifest.json").unlink(missing_ok=True)
    (tools / "yt-dlp.exe").unlink(missing_ok=True)
