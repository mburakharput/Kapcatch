"""Explicit platform catalogue: display names and fixed official home pages.

Only known URLs are passed to the operating system browser; arbitrary media URLs
never reach this feature. A listed platform is not a guarantee that every post,
format or private item can be downloaded.
"""

PLATFORM_GROUPS = (
    ("Sosyal medya", (
        ("Instagram", "instagram", "https://www.instagram.com/"),
        ("X (Twitter)", "twitter", "https://x.com/"),
        ("TikTok", "tiktok", "https://www.tiktok.com/"),
        ("Facebook", "facebook", "https://www.facebook.com/"),
        ("Reddit", "reddit", "https://www.reddit.com/"),
        ("Pinterest", "pinterest", "https://www.pinterest.com/"),
        ("Snapchat", "snapchat", "https://www.snapchat.com/"),
        ("Bluesky", "bluesky", "https://bsky.app/"),
        ("LinkedIn", "linkedin", "https://www.linkedin.com/"),
        ("Telegram", "telegram", "https://t.me/"),
        ("Tumblr", "tumblr", "https://www.tumblr.com/"),
    )),
    ("Video ve canlı yayın", (
        ("YouTube", "youtube", "https://www.youtube.com/"),
        ("Vimeo", "vimeo", "https://vimeo.com/"),
        ("Dailymotion", "dailymotion", "https://www.dailymotion.com/"),
        ("Twitch", "twitch", "https://www.twitch.tv/"),
        ("Kick", "kick", "https://kick.com/"),
        ("Bilibili", "bilibili", "https://www.bilibili.com/"),
        ("Rumble", "rumble", "https://rumble.com/"),
        ("VK", "vk", "https://vk.com/"),
    )),
    ("Ses", (("SoundCloud", "soundcloud", "https://soundcloud.com/"),)),
)
PLATFORM_HOMES = {key: url for _, group in PLATFORM_GROUPS for _, key, url in group}


def official_platform_url(key: str) -> str:
    """Refuse arbitrary URLs and unknown keys, even when supplied by UI code."""
    return PLATFORM_HOMES[key]
