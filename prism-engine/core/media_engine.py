"""
MediaEngine — Media indirme orkestrayonu

Özellikler:
- URL tip tanıma (YouTube, Instagram, TikTok, vb.)
- Format seçimi ve download
- Audio/video merge workflow
- Cache management
"""

import asyncio
import logging
import uuid
import re
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import config
from core.process_manager import ProcessManager
from core.video_processor import VideoProcessor
from core.x_post import canonical_x_post
from core.image_download import download_image, is_media_image_url
from core.platforms import platform_for_url

logger = logging.getLogger(__name__)


class MediaEngine:
    """Media indirme orchestrator"""
    
    def __init__(self):
        logger.info('📺 MediaEngine başlatılıyor...')
        self.process_manager = ProcessManager()
        self.video_processor = VideoProcessor()
    
    def detect_platform(self, url: str) -> str:
        return platform_for_url(url)
    
    async def download(
        self,
        url: str,
        media_type: str,
        format_spec: Optional[str] = None,
        output_dir: Optional[str] = None,
        page_url: Optional[str] = None,
        output_format: str = 'mp4',
        max_height: Optional[int] = None,
        audio_bitrate: Optional[int] = None,
        progress_callback=None,
    ) -> Dict[str, Any]:
        """
        Media download orchestration
        
        Args:
            url: Media URL
            media_type: 'video', 'audio', 'image', 'carousel'
            format_spec: yt-dlp format (e.g., '22', 'best[ext=mp4]', 'bestvideo+bestaudio')
            output_dir: Custom output directory
        
        Returns:
            {
                'success': bool,
                'output_file': str or None,
                'file_count': int (for carousel),
                'platform': str,
                'error': str or None,
            }
        """
        result = {
            'success': False,
            'output_file': None,
            'file_count': 0,
            'platform': None,
            'error': None,
        }
        
        try:
            # Use a real supported platform page URL rather than ephemeral CDN/blob URL.
            # Never use page URL for generic downloads or unrelated domains.
            platform = self.detect_platform(page_url) if page_url else 'generic'
            if page_url and platform != 'generic' and not (media_type == 'image' and is_media_image_url(url)):
                parsed = urlparse(page_url)
                if parsed.scheme in ('http', 'https') and parsed.hostname and (
                    platform != 'twitter' or canonical_x_post(page_url)
                ):
                    url = page_url
            post_url = canonical_x_post(url)
            url = post_url or url
            platform = self.detect_platform(url)
            result['platform'] = platform
            logger.info(f'📍 Platform: {platform} | Type: {media_type}')
            
            # Output dizini — güvenlik kontrolü
            output_dir = output_dir or str(config.DOWNLOAD_DIR)
            output_path = Path(output_dir).resolve()
            
            # Sistem dizinlerine yazmayı engelle
            system_dirs = [
                Path('C:\\Windows'),
                Path('C:\\Program Files'),
                Path('C:\\Program Files (x86)'),
                Path('C:\\System Volume Information'),
            ]
            
            for sys_dir in system_dirs:
                try:
                    if output_path.is_relative_to(sys_dir):
                        result['error'] = f'Güvenlik: Yazma izni reddedildi: {output_path}'
                        logger.error(result['error'])
                        return result
                except (ValueError, NotImplementedError):
                    # is_relative_to Python 3.12+ — fallback
                    if str(output_path).lower().startswith(str(sys_dir).lower()):
                        result['error'] = f'Güvenlik: Yazma izni reddedildi: {output_path}'
                        logger.error(result['error'])
                        return result
            
            output_path.mkdir(parents=True, exist_ok=True)
            
            if output_format not in ('mp4','mkv','webm','mp3','m4a'):
                raise ValueError('Desteklenmeyen çıktı biçimi')
            if max_height is not None and (type(max_height) is not int or not 144 <= max_height <= 4320):
                raise ValueError('Geçersiz çözünürlük')
            if audio_bitrate is not None and audio_bitrate not in (128,192,256,320):
                raise ValueError('Geçersiz ses bit hızı')
            # Selected CDN image: save exactly one verified file. HTML/redirects and
            # private hosts are rejected; output is atomic, never overwritten.
            if media_type == 'image' and is_media_image_url(url):
                image_file = await asyncio.to_thread(download_image, url, output_path)
                return {'success': True, 'output_file': image_file, 'file_count': 1,
                        'platform': platform, 'error': None}

            # A single verified yt-dlp pipeline for formats and audio conversion
            # across supported platforms. Preserve gallery-dl for image carousels.
            if media_type != 'image' and media_type != 'carousel':
                download_path = output_path
                if output_format in ('mp3','m4a'):
                    download_path = output_path / '.klipivo-work' / uuid.uuid4().hex
                    download_path.mkdir(parents=True)
                    # No video fallback: audio-only formats are mandatory for MP3/M4A.
                    fmt = 'bestaudio'
                    # Always encode explicitly: yt-dlp may copy an existing M4A
                    # stream and otherwise ignore the requested target bitrate.
                    extra = []
                else:
                    # An explicit format ID is strict: never replace it with
                    # "best" or an unannounced lower resolution.
                    if format_spec:
                        if not isinstance(format_spec, str) or not re.fullmatch(
                            r'[a-zA-Z0-9_.-]{1,80}(?:\+ba)?', format_spec
                        ):
                            raise ValueError('Seçilen video formatı geçersiz')
                        fmt = format_spec
                    else:
                        fmt = (f'bv*[height={max_height}]+ba/b[height={max_height}]'
                               if max_height else 'bv*+ba/b')
                        if post_url and output_format == 'mp4' and max_height:
                            fmt = f'b[ext=mp4][protocol^=http][height={max_height}]/{fmt}'
                    extra = ['--merge-output-format',output_format, '--recode-video',output_format]
                response = await self.process_manager.run_yt_dlp(
                    url, fmt, str(download_path / '%(title)s.%(ext)s'),
                    extra_args=extra, progress_callback=progress_callback)
                if post_url and not response['success'] and 'HTTP Error 404' in (response.get('error') or ''):
                    response = await self.process_manager.run_yt_dlp(
                        url, fmt, str(download_path / '%(title)s.%(ext)s'),
                        extra_args=[*extra, '--extractor-args', 'twitter:api=syndication'],
                        progress_callback=progress_callback)
                if response['success'] and output_format in ('mp3', 'm4a'):
                    source = Path(response['output_file'])
                    target = output_path / (source.stem + '.' + output_format)
                    if progress_callback:
                        progress_callback({'phase':'processing','message':'Ses dönüştürülüyor',
                                           'progress':None,'speed':None,'eta':None})
                    encoded = await self.process_manager.run_ffmpeg([
                        '-i', str(source), '-vn', '-c:a',
                        'libmp3lame' if output_format == 'mp3' else 'aac',
                        '-b:a', f'{audio_bitrate or 192}k', str(target)])
                    response['success'] = encoded['success'] and target.is_file()
                    response['output_file'] = str(target) if response['success'] else None
                    response['error'] = encoded.get('error') if not response['success'] else None
                    if response['success']:
                        source.unlink(missing_ok=True)
                return {'success':response['success'], 'output_file':response['output_file'],
                        'file_count':1 if response['success'] else 0,
                        'platform':platform, 'error':response['error']}
            # Platform-specific logic
            if platform == 'youtube':
                return await self._download_youtube(
                    url, media_type, format_spec, output_dir
                )
            elif platform == 'instagram':
                return await self._download_instagram(url, media_type, output_dir)
            elif platform == 'tiktok':
                return await self._download_tiktok(url, media_type, output_dir)
            elif platform in ['pinterest', 'twitter', 'reddit', 'vimeo', 'dailymotion']:
                # gallery-dl supports these
                return await self._download_gallery_dl(url, media_type, output_dir)
            else:
                # Generic yt-dlp
                return await self._download_generic(url, media_type, format_spec, output_dir)
        
        except Exception as e:
            result['error'] = f'MediaEngine error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
    
    async def _download_youtube(
        self,
        url: str,
        media_type: str,
        format_spec: Optional[str],
        output_dir: str,
    ) -> Dict[str, Any]:
        """YouTube-specific download"""
        result = {
            'success': False,
            'output_file': None,
            'file_count': 0,
            'platform': 'youtube',
            'error': None,
        }
        
        try:
            # Default format
            if not format_spec:
                if media_type == 'audio':
                    format_spec = 'best[ext=m4a]/best'
                elif media_type == 'video':
                    format_spec = 'bv*+ba/b'
                else:
                    format_spec = 'best'
            
            # Output template
            output_template = str(Path(output_dir) / '%(title)s.%(ext)s')
            
            logger.info(f'▶️  YouTube download: format={format_spec}')
            
            # yt-dlp çalıştır
            yt_dlp_result = await self.process_manager.run_yt_dlp(
                url,
                format_spec,
                output_template,
                extra_args=['--merge-output-format', 'mp4'] if media_type == 'video' else [],
            )
            
            if yt_dlp_result['success']:
                result['success'] = True
                result['output_file'] = yt_dlp_result.get('output_file')
                logger.info(f'✅ YouTube download başarılı: {result["output_file"]}')
            else:
                result['error'] = yt_dlp_result['error']
                logger.error(f'❌ YouTube download başarısız: {result["error"]}')
        
        except Exception as e:
            result['error'] = f'YouTube download error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
    
    async def _download_instagram(
        self,
        url: str,
        media_type: str,
        output_dir: str,
    ) -> Dict[str, Any]:
        """Instagram-specific download (carousel support)"""
        result = {
            'success': False,
            'output_file': None,
            'file_count': 0,
            'platform': 'instagram',
            'error': None,
        }
        
        try:
            logger.info(f'▶️  Instagram download (carousel support)')
            
            # gallery-dl çalıştır
            gallery_dl_result = await self.process_manager.run_gallery_dl(
                url,
                output_dir,
                extra_args=['--skip', 'abort'],
            )
            
            if gallery_dl_result['success']:
                result['success'] = True
                result['file_count'] = gallery_dl_result.get('file_count', 0)
                result['output_file'] = output_dir
                logger.info(f'✅ Instagram download başarılı: {result["file_count"]} files')
            else:
                result['error'] = gallery_dl_result['error']
                logger.error(f'❌ Instagram download başarısız: {result["error"]}')
        
        except Exception as e:
            result['error'] = f'Instagram download error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
    
    async def _download_tiktok(
        self,
        url: str,
        media_type: str,
        output_dir: str,
    ) -> Dict[str, Any]:
        """TikTok-specific download"""
        result = {
            'success': False,
            'output_file': None,
            'file_count': 0,
            'platform': 'tiktok',
            'error': None,
        }
        
        try:
            logger.info(f'▶️  TikTok download')
            
            # yt-dlp çalıştır (TikTok support)
            output_template = str(Path(output_dir) / '%(title)s.%(ext)s')
            
            yt_dlp_result = await self.process_manager.run_yt_dlp(
                url,
                'best[ext=mp4]/best',
                output_template,
                extra_args=['-x', '--audio-format', 'mp3'] if media_type == 'audio' else [],
            )
            
            if yt_dlp_result['success']:
                result['success'] = True
                result['output_file'] = yt_dlp_result.get('output_file')
                logger.info(f'✅ TikTok download başarılı: {result["output_file"]}')
            else:
                result['error'] = yt_dlp_result['error']
                logger.error(f'❌ TikTok download başarısız: {result["error"]}')
        
        except Exception as e:
            result['error'] = f'TikTok download error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
    
    async def _download_gallery_dl(
        self,
        url: str,
        media_type: str,
        output_dir: str,
    ) -> Dict[str, Any]:
        """gallery-dl fallback (Pinterest, Twitter, Reddit, vb.)"""
        result = {
            'success': False,
            'output_file': None,
            'file_count': 0,
            'platform': 'generic',
            'error': None,
        }
        
        try:
            logger.info(f'▶️  gallery-dl download')
            
            gallery_dl_result = await self.process_manager.run_gallery_dl(
                url,
                output_dir,
            )
            
            if gallery_dl_result['success']:
                result['success'] = True
                result['file_count'] = gallery_dl_result.get('file_count', 0)
                result['output_file'] = output_dir
                logger.info(f'✅ gallery-dl başarılı: {result["file_count"]} files')
            else:
                result['error'] = gallery_dl_result['error']
                logger.error(f'❌ gallery-dl başarısız: {result["error"]}')
        
        except Exception as e:
            result['error'] = f'gallery-dl error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
    
    async def _download_generic(
        self,
        url: str,
        media_type: str,
        format_spec: Optional[str],
        output_dir: str,
    ) -> Dict[str, Any]:
        """Generic yt-dlp download"""
        result = {
            'success': False,
            'output_file': None,
            'file_count': 0,
            'platform': 'generic',
            'error': None,
        }
        
        try:
            format_spec = format_spec or 'best'
            output_template = str(Path(output_dir) / '%(title)s.%(ext)s')
            
            logger.info(f'▶️  Generic download: {format_spec}')
            
            yt_dlp_result = await self.process_manager.run_yt_dlp(
                url,
                format_spec,
                output_template,
            )
            
            if yt_dlp_result['success']:
                result['success'] = True
                result['output_file'] = yt_dlp_result.get('output_file')
                logger.info(f'✅ Generic download başarılı: {result["output_file"]}')
            else:
                result['error'] = yt_dlp_result['error']
                logger.error(f'❌ Generic download başarısız: {result["error"]}')
        
        except Exception as e:
            result['error'] = f'Generic download error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
