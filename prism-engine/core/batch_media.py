"""Bounded metadata-only multi-URL/playlist analysis using the existing yt-dlp process.

No queue or download is created by this module. Input URLs must be supported
public web platform pages; no arbitrary generic URL extraction is permitted.
"""
import asyncio
import ipaddress
import re
import socket
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from core.platforms import platform_for_url
from core.x_post import canonical_x_post

MAX_URLS = 30
MAX_PLAYLIST = 50
MAX_INPUT = 16000
MAX_URL_LENGTH = 2048
MAX_BATCH_SECONDS = 185
MAX_DNS_SECONDS = 12  # validation must not hold the API request indefinitely
TRACKING = {'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content',
            'utm_id', 'fbclid', 'gclid'}
# Query sanitization is deliberately conservative: only remove known tracking
# fields on hosts with known query semantics. Unknown hosts retain all fields.
SAFE_TRACKING_PLATFORMS = {'youtube', 'vimeo'}
YOUTUBE_ID = re.compile(r'[A-Za-z0-9_-]{11}\Z')


def split_urls(value: str) -> list[str]:
    if not isinstance(value, str) or len(value) > MAX_INPUT:
        raise ValueError('Bağlantı metni çok uzun')
    items = [v for v in re.split(r'[\s,]+', value.strip()) if v]
    if len(items) > MAX_URLS:
        raise ValueError(f'En fazla {MAX_URLS} bağlantı analiz edilebilir')
    return items


def normalize_url(url: str, *, resolve_dns: bool = True) -> str:
    if not isinstance(url, str) or len(url) > MAX_URL_LENGTH or re.search(r'[\x00-\x20\x7f\\]', url):
        raise ValueError('Geçersiz bağlantı')
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or '').lower().rstrip('.')
        if (parsed.scheme != 'https' or not host or parsed.username is not None
                or parsed.password is not None or parsed.port is not None
                or parsed.fragment and len(parsed.fragment) > 1024):
            raise ValueError('Yalnızca desteklenen güvenli HTTPS medya bağlantıları kabul edilir')
        platform = platform_for_url(url)
        if platform == 'generic':
            raise ValueError('Desteklenmeyen medya platformu')
        if resolve_dns:
            addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            if not addresses:
                raise ValueError('Kaynak adresi çözümlenemedi')
            if any(not ipaddress.ip_address(item[4][0].split('%')[0]).is_global for item in addresses):
                raise ValueError('Özel veya yerel ağ adresine erişim engellendi')
        # Do not rewrite content-defining parameters or reorder them.
        query = parsed.query
        if platform in SAFE_TRACKING_PLATFORMS:
            query = urlencode([(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
                               if k.lower() not in TRACKING], doseq=True)
        clean = urlunsplit(('https', parsed.netloc.lower(), parsed.path or '/', query, ''))
        # A video ID is stable across YouTube's short and watch URL variants.
        # Only rewrite these well-defined paths; keep playlists/shorts/live and
        # unrelated query parameters intact to avoid changing content identity.
        if platform == 'youtube' and host in ('youtu.be', 'www.youtu.be'):
            video_id = parsed.path.strip('/')
            if YOUTUBE_ID.fullmatch(video_id) and not query:
                return 'https://www.youtube.com/watch?v=' + video_id
        if platform == 'youtube' and host in ('youtube.com', 'www.youtube.com', 'm.youtube.com'):
            params = parse_qsl(query, keep_blank_values=True)
            ids = [v for k, v in params if k == 'v']
            if parsed.path == '/watch' and len(ids) == 1 and YOUTUBE_ID.fullmatch(ids[0]) \
                    and all(k == 'v' for k, _ in params):
                return 'https://www.youtube.com/watch?v=' + ids[0]
        return canonical_x_post(clean) or clean
    except (ValueError, UnicodeError, socket.gaierror, OverflowError) as exc:
        raise ValueError(str(exc) or 'Geçersiz bağlantı') from exc


def unique_urls(items: list[str], *, resolve_dns: bool = True) -> tuple[list[str], list[dict]]:
    result, errors, seen = [], [], set()
    for original in items:
        try:
            url = normalize_url(original, resolve_dns=resolve_dns)
            if url not in seen:
                seen.add(url)
                result.append(url)
        except ValueError as exc:
            errors.append({'url': original[:250], 'error': str(exc)[:250]})
    return result, errors


async def inspect_batch(text: str, process_manager, *, playlist: bool = False,
                        resolve_dns: bool = True) -> dict:
    inputs = split_urls(text)
    # DNS resolution uses blocking system APIs; keep it away from FastAPI's event loop.
    try:
        urls, errors = await asyncio.wait_for(
            asyncio.to_thread(unique_urls, inputs, resolve_dns=resolve_dns),
            timeout=MAX_DNS_SECONDS)
    except asyncio.TimeoutError:
        # DNS is a blocking OS operation; the underlying thread may finish later,
        # but its result is discarded and no extractor or download is started.
        return {'items': [], 'errors': [
            {'url': item[:250], 'error': 'Adres doğrulaması zaman aşımına uğradı'}
            for item in inputs], 'input_count': len(inputs), 'unique_count': 0}
    semaphore = asyncio.Semaphore(3)

    async def one(url):
        async with semaphore:
            try:
                if playlist:
                    return await inspect_playlist(url, process_manager, resolve_dns=resolve_dns)
                data = await asyncio.wait_for(process_manager.list_video_formats(url), timeout=48)
                return {'url': url, 'platform': platform_for_url(url),
                        'title': str(data.get('title') or 'Başlıksız medya')[:240],
                        'duration': data.get('duration'), 'thumbnail': data.get('thumbnail'),
                        'formats': data.get('formats') or [], 'playlist': False}
            except (ValueError, RuntimeError, asyncio.TimeoutError, OSError) as exc:
                return {'url': url, 'error': str(exc)[:250] or 'Analiz zaman aşımına uğradı'}

    # Keep successful previews when other sources exceed the total deadline.
    # Cancelling pending workers also cancels their yt-dlp children via
    # ProcessManager; no incomplete analysis is ever enqueued for download.
    jobs = [asyncio.create_task(one(url)) for url in urls]
    if not jobs:
        return {'items': [], 'errors': errors, 'input_count': len(inputs), 'unique_count': 0}
    try:
        done, pending = await asyncio.wait(jobs, timeout=MAX_BATCH_SECONDS)
        for job in pending:
            job.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        results = []
        for url, job in zip(urls, jobs):
            if job.cancelled():
                results.append({'url': url, 'error': 'Analiz zaman sınırını aştı'})
            elif job.exception() is not None:
                results.append({'url': url, 'error': 'Kaynak analizi tamamlanamadı'})
            else:
                results.append(job.result())
    except asyncio.CancelledError:
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)
        raise
    if playlist:
        expanded, seen = [], set()
        for result in results:
            if result.get('entries'):
                for entry in result['entries']:
                    if entry['url'] not in seen:
                        seen.add(entry['url'])
                        expanded.append(entry)
            else:
                expanded.append(result)
        results = expanded[:MAX_PLAYLIST]
    return {'items': results, 'errors': errors, 'input_count': len(inputs),
            'unique_count': len(urls)}


async def inspect_playlist(url: str, process_manager, *, resolve_dns: bool = True) -> dict:
    cmd = [*process_manager.yt_dlp_command, '--ignore-config', '--flat-playlist',
           '--skip-download', '--dump-single-json', '--playlist-end', str(MAX_PLAYLIST),
           '--no-warnings', '--socket-timeout', '10', '--proxy', '']
    try:
        info, error = await asyncio.wait_for(process_manager._extract_formats(cmd, url), timeout=35)
    except asyncio.TimeoutError:
        raise RuntimeError('Oynatma listesi sorgusu zaman aşımına uğradı') from None
    if error or not isinstance(info, dict):
        raise RuntimeError((error or 'Liste okunamadı')[-250:])
    entries = info.get('entries')
    if not isinstance(entries, list):
        # Explicit fallback to the existing single-URL metadata path.
        data = await asyncio.wait_for(process_manager.list_video_formats(url), timeout=48)
        return {'url': url, 'title': data.get('title') or 'Medya', 'platform': platform_for_url(url),
                'duration': data.get('duration'), 'thumbnail': data.get('thumbnail'),
                'formats': data.get('formats') or [], 'playlist': False}
    output = []
    for entry in entries[:MAX_PLAYLIST]:
        if not isinstance(entry, dict):
            continue
        candidate = entry.get('webpage_url') or entry.get('url')
        if (not isinstance(candidate, str) or not candidate.startswith('https://')):
            # Only the well-defined YouTube video ID is safe to reconstruct.
            if (platform_for_url(url) == 'youtube' and isinstance(entry.get('id'), str)
                    and re.fullmatch(r'[A-Za-z0-9_-]{11}', entry['id'])):
                candidate = 'https://www.youtube.com/watch?v=' + entry['id']
            else:
                continue
        try:
            candidate = normalize_url(candidate, resolve_dns=resolve_dns)
        except ValueError:
            continue
        output.append({'url': candidate, 'title': str(entry.get('title') or 'Medya')[:240],
                       'platform': platform_for_url(candidate), 'duration': entry.get('duration'),
                       'thumbnail': entry.get('thumbnail'), 'formats': [], 'playlist': True})
    if not output:
        raise ValueError('Listede güvenli, desteklenen bağlantı bulunamadı')
    return {'url': url, 'entries': output}
