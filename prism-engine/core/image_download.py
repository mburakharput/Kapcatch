"""Bounded, verified direct image downloads from known public media CDNs."""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ALLOWED_HOSTS = ('pbs.twimg.com', 'cdninstagram.com', 'fbcdn.net', 'pinimg.com', 'redd.it', 'ytimg.com')
IMAGE_TYPES = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp',
               'image/gif': '.gif', 'image/avif': '.avif'}
MAX_SIZE = 80 * 1024 * 1024


def is_media_image_url(url: str) -> bool:
    if not isinstance(url, str) or len(url) > 4096:
        return False
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ''
        return (parsed.scheme == 'https' and not parsed.username and not parsed.password
                and parsed.port is None and any(host == domain or host.endswith('.' + domain)
                                            for domain in ALLOWED_HOSTS))
    except ValueError:
        return False


class ImageRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        if not is_media_image_url(newurl):
            raise ValueError('Görsel güvenli olmayan adrese yönlendirildi')
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def download_image(url: str, output_dir: str | Path) -> str:
    """Save one image atomically; rejects HTML responses and untrusted redirects."""
    if not is_media_image_url(url):
        raise ValueError('Doğrudan görsel bağlantısı desteklenmiyor')
    folder = Path(output_dir)
    if not folder.is_dir():
        raise ValueError('Kayıt klasörü bulunamadı')
    filename = Path(unquote(urlsplit(url).path)).stem
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', filename).strip(' .')[:80]
    filename = filename if filename and filename.upper() not in ('CON', 'PRN', 'AUX', 'NUL') else 'Kapcatch-Gorsel'
    temporary = None
    reserved = None
    try:
        with tempfile.NamedTemporaryFile(dir=folder, suffix='.part', delete=False) as f:
            temporary = Path(f.name)
            opener = build_opener(ImageRedirects())
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'image/*'})
            with opener.open(req, timeout=25) as response:
                extension = IMAGE_TYPES.get(response.headers.get_content_type())
                if not extension:
                    raise ValueError('Kaynak görsel yerine farklı dosya döndürdü')
                size = 0
                while chunk := response.read(65536):
                    size += len(chunk)
                    if size > MAX_SIZE:
                        raise ValueError('Görsel boyutu güvenlik sınırını aşıyor')
                    f.write(chunk)
                if not size:
                    raise ValueError('Görsel dosyası boş')
        for index in range(10000):
            dest = folder / (filename + (f' ({index})' if index else '') + extension)
            try:
                fd = os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                reserved = dest
                break
            except FileExistsError:
                continue
        if reserved is None:
            raise ValueError('Boş dosya adı bulunamadı')
        os.replace(temporary, reserved)
        result = str(reserved)
        reserved = None
        return result
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
        if reserved:
            reserved.unlink(missing_ok=True)
