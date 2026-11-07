"""Canonical addresses for X posts, including legacy Twitter links."""
import re
from urllib.parse import urlsplit


def canonical_x_post(url: str) -> str | None:
    parsed = urlsplit(url)
    if parsed.scheme not in ('https', 'http') or parsed.hostname not in (
        'x.com', 'www.x.com', 'mobile.x.com', 'twitter.com', 'www.twitter.com', 'mobile.twitter.com'
    ) or parsed.username is not None or parsed.port is not None:
        return None
    match = re.fullmatch(r'/([\w]+|i/web)/status/(\d+)(?:/.*)?', parsed.path, re.ASCII)
    if match:
        return f'https://x.com/{match[1]}/status/{match[2]}'
    return None
