"""Platform grouping for the batch preview (presentation only, no network calls)."""
from urllib.parse import urlsplit

# Fixed ordering avoids jumping tabs when analysis results arrive out of order.
PLATFORM_ORDER = ('youtube', 'twitter', 'instagram', 'tiktok', 'facebook',
                  'reddit', 'pinterest', 'snapchat', 'bluesky', 'linkedin',
                  'telegram', 'tumblr', 'vimeo', 'dailymotion', 'twitch',
                  'kick', 'bilibili', 'rumble', 'vk', 'soundcloud', 'other')
LABELS = {
    'all': 'Tümü', 'youtube': 'YouTube', 'twitter': 'X',
    'instagram': 'Instagram', 'tiktok': 'TikTok', 'facebook': 'Facebook',
    'reddit': 'Reddit', 'pinterest': 'Pinterest', 'snapchat': 'Snapchat',
    'bluesky': 'Bluesky', 'linkedin': 'LinkedIn', 'telegram': 'Telegram',
    'tumblr': 'Tumblr', 'vimeo': 'Vimeo', 'dailymotion': 'Dailymotion',
    'twitch': 'Twitch', 'kick': 'Kick', 'bilibili': 'Bilibili',
    'rumble': 'Rumble', 'vk': 'VK', 'soundcloud': 'SoundCloud',
    'other': 'Diğer',
}

HOSTS = {
    'youtube': ('youtube.com', 'youtu.be', 'youtube-nocookie.com'),
    'twitter': ('x.com', 'twitter.com'),
    'instagram': ('instagram.com', 'instagr.am'),
    'tiktok': ('tiktok.com',), 'facebook': ('facebook.com', 'fb.watch'),
    'reddit': ('reddit.com', 'redd.it'),
    'pinterest': ('pinterest.com', 'pin.it'),
    'snapchat': ('snapchat.com',), 'bluesky': ('bsky.app', 'bluesky.social'),
    'linkedin': ('linkedin.com',), 'telegram': ('t.me', 'telegram.me', 'telegram.org'),
    'tumblr': ('tumblr.com',), 'vimeo': ('vimeo.com',),
    'dailymotion': ('dailymotion.com', 'dai.ly'),
    'twitch': ('twitch.tv',), 'kick': ('kick.com',),
    'bilibili': ('bilibili.com', 'b23.tv'), 'rumble': ('rumble.com',),
    'vk': ('vk.com',), 'soundcloud': ('soundcloud.com',),
}


def platform_group(item):
    """Prefer the validated engine platform, falling back to safe hostname parsing."""
    value = str(item.get('platform') or '').lower()
    if value in LABELS and value != 'all':
        return value
    try:
        parsed = urlsplit(str(item.get('url') or ''))
        host = (parsed.hostname or '').lower().rstrip('.')
        if parsed.scheme not in ('https', 'http'):
            return 'other'
    except ValueError:
        return 'other'
    for platform, domains in HOSTS.items():
        if any(host == domain or host.endswith('.' + domain) for domain in domains):
            return platform
    return 'other'


def platform_tab_label(key):
    return LABELS.get(key, LABELS['other'])
