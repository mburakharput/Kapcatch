"""Create a ZIP from explicitly selected social post photos."""
import os
import re
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from folder_policy import validate_folder


def allowed_image(url):
    parsed = urlsplit(url)
    host = parsed.hostname or ''
    domains = ('pbs.twimg.com', 'cdninstagram.com', 'fbcdn.net')
    if (parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port or
            not any(host == domain or host.endswith('.' + domain) for domain in domains)):
        raise ValueError('Arşive yalnızca X ve Instagram gönderi fotoğrafları eklenebilir')
    return url


class ImageRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        allowed_image(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def archive_images(message):
    if message.get('userConfirmed') is not True:
        raise ValueError('ZIP indirme onayı gerekli')
    items = message.get('images')
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise ValueError('1–100 görsel seçin')
    urls = [allowed_image(item['url']) for item in items]
    folder = Path(validate_folder(message.get('outputDir', '')))
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(message.get('title') or 'Kapcatch görseller'))
    title = title.strip(' .')[:100] or 'Kapcatch görseller'
    if re.match(r'^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:.|$)', title, re.I):
        title = '_' + title
    opener = build_opener(ImageRedirect())
    types = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp',
             'image/gif': 'gif', 'image/avif': 'avif'}
    total = 0
    deadline = time.monotonic() + 120
    temporary = None
    target = None
    reserved = False
    try:
        with tempfile.NamedTemporaryFile(dir=folder, suffix='.zip.part', delete=False) as handle:
            temporary = Path(handle.name)
        with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_STORED) as archive:
            for index, url in enumerate(urls, 1):
                if time.monotonic() >= deadline:
                    raise TimeoutError('Görsel arşivi hazırlanırken süre doldu. Daha az görsel seçin.')
                req = Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'image/*'})
                with opener.open(req, timeout=min(20, max(1, deadline - time.monotonic()))) as response:
                    extension = types.get(response.headers.get_content_type())
                    if not extension:
                        raise ValueError(f'{index}. görsel alınamadı. Kaynak fotoğraf yerine farklı bir yanıt verdi.')
                    with archive.open(f'{index:03d} - {title}.{extension}', 'w') as entry:
                        while chunk := response.read(65536):
                            total += len(chunk)
                            if total > 512 * 1024 * 1024 or time.monotonic() >= deadline:
                                raise ValueError('Arşiv sınırına ulaşıldı. Daha az görsel seçin.')
                            entry.write(chunk)
        for index in range(10000):
            target = folder / (title + (f' ({index})' if index else '') + '.zip')
            try:
                descriptor = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(descriptor)
                reserved = True
                break
            except FileExistsError:
                continue
        if not reserved:
            raise ValueError('ZIP için boş dosya adı bulunamadı')
        os.replace(temporary, target)
        reserved = False
        return {'path': str(target), 'size': target.stat().st_size, 'count': len(urls)}
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
        if reserved and target:
            target.unlink(missing_ok=True)
