"""Ephemeral, size-limited browser media snapshots for the desktop UI.

Only metadata is kept. Never stores cookies, auth headers or video payloads.
Downloads must still be created by a separate user-confirmed request.
"""
from __future__ import annotations

import time
from urllib.parse import urlsplit

MAX_ITEMS = 80
MAX_PAGES = 8
MAX_TEXT = 240
MAX_URL = 2048
TTL_SECONDS = 180
ALLOWED_TYPES = frozenset(("video", "audio", "image"))
ALLOWED_SCHEMES = frozenset(("https", "http"))
THUMB_HOSTS = ("pbs.twimg.com", "i.ytimg.com", "img.youtube.com",
               "cdninstagram.com", "fbcdn.net", "pinimg.com", "redd.it")


def _thumbnail(value: object) -> str:
    if not isinstance(value, str) or len(value) > MAX_URL:
        return ""
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or ""
        if (parsed.scheme != "https" or parsed.username or parsed.password
                or parsed.port is not None):
            return ""
        if any(host == d or host.endswith("." + d) for d in THUMB_HOSTS):
            return value
    except ValueError:
        pass
    return ""


def _web_url(value: object) -> str:
    if not isinstance(value, str) or len(value) > MAX_URL:
        return ""
    try:
        result = urlsplit(value)
        if (result.scheme not in ALLOWED_SCHEMES or not result.hostname
                or result.username or result.password):
            return ""
    except ValueError:
        return ""
    return value


def _short(value: object) -> str:
    return value[:MAX_TEXT] if isinstance(value, str) else ""


class MediaSnapshots:
    def __init__(self, clock=None):
        self._pages: dict[str, dict] = {}
        self._clock = clock or time.monotonic

    def update(self, snapshot: dict) -> dict:
        if not isinstance(snapshot, dict):
            raise ValueError("Geçersiz medya paketi")
        page_url = _web_url(snapshot.get("pageUrl"))
        if not page_url:
            raise ValueError("Geçersiz sayfa bağlantısı")
        items = snapshot.get("items")
        if not isinstance(items, list) or len(items) > MAX_ITEMS:
            raise ValueError("Medya sayısı sınırı aşıldı")
        clean = []
        seen = set()
        for item in items:
            if not isinstance(item, dict) or item.get("type") not in ALLOWED_TYPES:
                continue
            source = _web_url(item.get("pageUrl")) or page_url
            url = _web_url(item.get("url")) or source
            key = (_short(item.get("id")) or url, item["type"])
            if key in seen:
                continue
            seen.add(key)
            clean.append({
                "id": key[0], "type": item["type"],
                "url": url, "pageUrl": source,
                "title": _short(item.get("label")) or _short(item.get("filename"))
                         or _short(snapshot.get("pageTitle")) or "Medya",
                "platform": urlsplit(source).hostname or "",
                "thumbnailUrl": _thumbnail(item.get("thumbnailUrl")),
                "downloadable": item.get("downloadable") is not False,
            })
        now = self._clock()
        self._prune(now)
        if page_url not in self._pages and len(self._pages) >= MAX_PAGES:
            oldest = min(self._pages, key=lambda p: self._pages[p]["updated"])
            del self._pages[oldest]
        self._pages[page_url] = {"updated": now, "items": clean}
        return {"ok": True, "count": len(clean)}

    def list_items(self) -> dict:
        self._prune(self._clock())
        items = []
        seen = set()
        for snapshot in sorted(self._pages.values(), key=lambda s: s["updated"], reverse=True):
            for item in snapshot["items"]:
                # A post may be visible in multiple open tabs. Present it once.
                key = (item["type"], item["id"])
                if key in seen:
                    continue
                seen.add(key)
                items.append(item)
                if len(items) >= MAX_ITEMS:
                    break
            if len(items) >= MAX_ITEMS:
                break
        return {"items": items, "pages": len(self._pages)}

    def _prune(self, now: float) -> None:
        for key, value in list(self._pages.items()):
            if now - value["updated"] > TTL_SECONDS:
                del self._pages[key]
