"""Explicit social-video GIF/clip/frame extraction using bounded yt-dlp sections.

No browser cookies or local arbitrary URLs are accepted. Source clips are
temporary and removed after FFmpeg creates the requested user-owned output.
"""
from __future__ import annotations

import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from video_tools import MAX_DURATION, process_video, validate_edit_request

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
HOSTS = {
    "youtube.com", "youtu.be", "x.com", "twitter.com", "instagram.com",
    "tiktok.com", "facebook.com", "fb.watch", "vimeo.com",
    "reddit.com", "redd.it", "pinterest.com", "pin.it",
}

def validate_social_url(value: object) -> str:
    if not isinstance(value, str) or not 10 <= len(value) <= 2048:
        raise ValueError("Geçerli video sayfası bağlantısı gerekli")
    try:
        url = urlsplit(value)
        host = (url.hostname or "").lower().rstrip(".")
        # Only the site's permanent page URL; not blob:, file:, local IPs or CDNs.
        if (url.scheme != "https" or url.username or url.password or url.port
                or not host or not any(host == site or host.endswith("." + site)
                                        for site in HOSTS)):
            raise ValueError("Bu video sayfası henüz desteklenmiyor")
        return value
    except ValueError as exc:
        raise ValueError("Güvenli bir sosyal medya video bağlantısı seçin") from exc


def ytdlp_command() -> list[str]:
    packaged = ROOT / "prism-motor.exe"
    if packaged.is_file():
        return [str(packaged), "--yt-dlp-cli"]
    if getattr(sys, "frozen", False):
        # A packaged native host is not Python; invoking it as
        # "native-host.exe -m yt_dlp" silently fails.
        raise RuntimeError("Video çıkarma motoru eksik: prism-motor.exe bulunamadı. "
                           "Native Host v7 ve motorun birlikte kurulduğunu doğrulayın.")
    return [sys.executable, "-m", "yt_dlp"]


def section_command(url: str, start: float, end: float | None,
                    temp: Path, *, executable=None, ffmpeg=None) -> list[str]:
    # yt-dlp's download-sections uses FFmpeg to fetch precisely the requested
    # timeline when a format supports it; no full-video fallback.
    finish = end if end is not None else start + 0.5
    interval = f"*{start:.3f}-{finish:.3f}"
    cmd = list(executable or ytdlp_command())
    cmd += [
        "--ignore-config", "--no-playlist", "--no-warnings",
        "--no-part", "--no-overwrites", "--no-simulate",
        "--no-write-info-json", "--no-write-thumbnail",
        "--no-write-subs", "--no-write-auto-subs",
        "--max-filesize", "256M", "--socket-timeout", "15",
        "--retries", "2", "--fragment-retries", "2",
        "--download-sections", interval,
        "--force-keyframes-at-cuts",
        "--format", "bv*+ba/b", "--merge-output-format", "mp4",
        "--paths", str(temp), "--output", "kapcatch-source.%(ext)s",
    ]
    if ffmpeg:
        cmd.extend(["--ffmpeg-location", str(ffmpeg)])
    return cmd + ["--", url]


def process_social_video(message: dict, *, output_dir: Path,
                         downloader=None, editor=None, executable=None,
                         ffmpeg=None):
    operation, start, end, fps, width = validate_edit_request(message)
    url = validate_social_url(message.get("pageUrl"))
    destination = Path(output_dir)
    if not destination.is_dir() or destination.is_symlink():
        raise ValueError("İndirilenler klasörü kullanılamıyor")
    ffmpeg_path = Path(ffmpeg) if ffmpeg else ROOT / "ffmpeg.exe"
    if not ffmpeg_path.is_file():
        ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise RuntimeError("FFmpeg bulunamadı. Kapcatch kurulumunu kontrol edin.")
    with tempfile.TemporaryDirectory(prefix="kapcatch-video-") as workspace:
        scratch = Path(workspace)
        cmd = section_command(url, start, end, scratch,
                              executable=executable, ffmpeg=ffmpeg_path)
        try:
            outcome = (downloader or subprocess.run)(
                cmd, capture_output=True, timeout=240, check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Video bölümünü alma süresi aşıldı") from exc
        if outcome.returncode != 0:
            detail = (outcome.stderr or b"").decode("utf-8", errors="replace")[-350:]
            raise RuntimeError("Video bölümü alınamadı (site kısıtlaması veya bağlantı): " + detail)
        sources = [p for p in scratch.iterdir()
                   if p.is_file() and p.suffix.lower() in (".mp4", ".webm", ".mkv")]
        if len(sources) != 1:
            raise RuntimeError("Video bölümü çözülemedi. Başka video bağlantısı deneyin.")
        source = sources[0]
        if source.stat().st_size > 256 * 1024 * 1024:
            raise RuntimeError("Video bölümü güvenli boyut sınırını aşıyor")
        # The downloaded clip starts near the chosen A point; do not seek to
        # the original full-video timestamp a second time.
        local = dict(message)
        local["start"] = 0.0
        if operation != "frame":
            local["end"] = end - start
        return (editor or process_video)(
            local, choose_file=lambda: source, output_dir=destination,
            binary=ffmpeg_path,
        )
