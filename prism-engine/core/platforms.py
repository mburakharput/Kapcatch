"""Host aliases shared by metadata lookup and the download engine."""
from urllib.parse import urlsplit


PLATFORM_HOSTS = {
    'youtube': ('youtube.com', 'youtu.be', 'youtube-nocookie.com'),
    'twitter': ('x.com', 'twitter.com'),
    'instagram': ('instagram.com', 'instagr.am'),
    'tiktok': ('tiktok.com',),
    'facebook': ('facebook.com', 'fb.watch'),
    'reddit': ('reddit.com', 'redd.it'),
    'pinterest': ('pinterest.com', 'pin.it'),
    'vimeo': ('vimeo.com',),
    'dailymotion': ('dailymotion.com', 'dai.ly'),
    'twitch': ('twitch.tv',),
    'kick': ('kick.com',),
    'bluesky': ('bsky.app',),
    'snapchat': ('snapchat.com',),
    'linkedin': ('linkedin.com',),
    'telegram': ('t.me', 'telegram.me'),
    'tumblr': ('tumblr.com',),
    'soundcloud': ('soundcloud.com',),
    'bilibili': ('bilibili.com', 'bilibili.tv', 'b23.tv'),
    'rumble': ('rumble.com',),
    'vk': ('vk.com', 'vkvideo.ru'),
}


def platform_for_url(url: str) -> str:
    parsed = urlsplit(url)
    host = (parsed.hostname or '').rstrip('.')
    if parsed.scheme not in ('http', 'https') or parsed.username is not None or parsed.port is not None:
        return 'generic'
    for platform, domains in PLATFORM_HOSTS.items():
        if any(host == domain or host.endswith('.' + domain) for domain in domains):
            return platform
    return 'generic'
