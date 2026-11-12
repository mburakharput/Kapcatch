"""Visual media cards and bounded, optional public thumbnail loading.

Never sends browser cookies, referrers or auth headers. Does not download media.
Only public CDN image thumbnails are eligible. Network loads run off the Qt UI thread.
"""
from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

ALLOWED_THUMB_HOSTS = (
    "pbs.twimg.com", "i.ytimg.com", "img.youtube.com",
    "cdninstagram.com", "fbcdn.net", "pinimg.com", "redd.it",
)
MAX_THUMB_BYTES = 2 * 1024 * 1024
MAX_THUMB_URL = 2048


def safe_thumbnail_url(url: object) -> str:
    if not isinstance(url, str) or len(url) > MAX_THUMB_URL:
        return ""
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        if parts.scheme != "https" or parts.username or parts.password or parts.port:
            return ""
        try:
            ipaddress.ip_address(host)
            return ""
        except ValueError:
            pass
        if not any(host == suffix or host.endswith("." + suffix) for suffix in ALLOWED_THUMB_HOSTS):
            return ""
        return url
    except ValueError:
        return ""


class SafeThumbnailRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe_thumbnail_url(newurl):
            raise ValueError("Önizleme izin verilmeyen adrese yönlendirildi")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_thumbnail(url: str) -> bytes:
    """Retrieve a thumbnail without credentials, bounded by size and content type."""
    if not safe_thumbnail_url(url):
        raise ValueError("Güvenli kapak bağlantısı bulunamadı")
    opener = build_opener(SafeThumbnailRedirect())
    request = Request(url, headers={"Accept": "image/jpeg,image/png,image/webp,image/avif"})
    with opener.open(request, timeout=6) as response:
        if response.headers.get_content_type() not in ("image/jpeg", "image/png", "image/webp"):
            raise ValueError("Kapak görseli desteklenen türde değil")
        length = response.headers.get("Content-Length")
        if length and (not length.isdecimal() or int(length) > MAX_THUMB_BYTES):
            raise ValueError("Kapak görseli fazla büyük")
        payload = response.read(MAX_THUMB_BYTES + 1)
        if not payload or len(payload) > MAX_THUMB_BYTES:
            raise ValueError("Kapak görseli boyut sınırı aşıldı")
        return payload


class MediaCard(QWidget):
    """Compact item widget; selection is still managed by QListWidget."""
    def __init__(self, media: dict):
        super().__init__()
        self.setObjectName("mediaCard")
        self.setMinimumHeight(88)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(14)

        self.preview = QLabel({"video": "▶", "image": "▧", "audio": "♫"}.get(media.get("type"), "◆"))
        self.preview.setObjectName("thumb")
        self.preview.setFixedSize(120, 70)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.preview)

        text = QVBoxLayout()
        text.setSpacing(5)
        title = QLabel(str(media.get("title") or "Medya")[:180])
        title.setObjectName("mediaTitle")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        title.setMaximumHeight(44)
        font = QFont()
        font.setPointSize(10)
        font.setWeight(QFont.Weight.DemiBold)
        title.setFont(font)
        text.addWidget(title)

        kind = {"video": "Video", "image": "Görsel", "audio": "Ses"}.get(media.get("type"), "Medya")
        source = QLabel(f"{kind}  ·  {str(media.get('platform') or '')[:80]}")
        source.setObjectName("mediaMeta")
        source.setTextFormat(Qt.TextFormat.PlainText)
        text.addWidget(source)
        text.addStretch()
        layout.addLayout(text, 1)

    def apply_thumbnail(self, image: bytes):
        pixmap = QPixmap()
        if pixmap.loadFromData(image):
            self.preview.setPixmap(pixmap.scaled(
                120, 70, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))
