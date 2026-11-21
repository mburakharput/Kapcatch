"""Prevent signed media URLs, cookies or credentials leaking into logs."""
from __future__ import annotations

import logging
import re
from urllib.parse import urlsplit

_LINK = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_TOKEN = re.compile(r"(?i)\b(authorization|cookie|x-prism-token)\s*[:=]\s*[^,\s;]+")


def redact_diagnostics(value: object) -> str:
    text = str(value)
    def hide(match):
        raw = match.group(0)
        try:
            parsed = urlsplit(raw)
            # Never expose query strings, signed CDN paths or userinfo.
            if parsed.hostname:
                return f"{parsed.scheme}://{parsed.hostname}/[adres-gizlendi]"
        except ValueError:
            pass
        return "[adres-gizlendi]"
    return _TOKEN.sub(r"\1=[gizlendi]", _LINK.sub(hide, text))


class SafeFormatter(logging.Formatter):
    def format(self, record):
        return redact_diagnostics(super().format(record))
