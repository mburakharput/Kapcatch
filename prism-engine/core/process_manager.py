"""
ProcessManager — Alt process yönetimi (yt-dlp, gallery-dl, FFmpeg)

Özellikler:
- yt-dlp: format seçimi, best qualitiy, metadata extraction
- gallery-dl: Instagram carousel, TikTok, Pinterest, vb.
- FFmpeg: audio/video merge, format conversion
- Error handling: stderr parsing, exit code checks
- Logging: stdout/stderr streaming
"""

import asyncio
from collections import deque
import os

async def stop_process(proc):
    if proc.returncode is not None:
        return
    if os.name == 'nt' and isinstance(getattr(proc, 'pid', None), int):
        killer = await asyncio.create_subprocess_exec('taskkill.exe', '/PID', str(proc.pid), '/T', '/F',
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW)
        await killer.wait()
    if proc.returncode is None:
        try: proc.kill()
        except ProcessLookupError: pass
    await proc.wait()

import json
import logging
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import config
from core.x_post import canonical_x_post
from core.platforms import platform_for_url
from core.yt_dlp_sidecar import command_for_engine
from core.safe_logging import redact_diagnostics
from core.ssrf_proxy import GuardedProxy, configured_command, guarded_yt_dlp_command

logger = logging.getLogger(__name__)


class ProcessError(Exception):
    """Process yönetimi hatası"""
    pass


class ProcessManager:
    """Windows alt process yönetimi"""
    
    def __init__(self):
        logger.info('⚙️  ProcessManager başlatılıyor...')
        
        # Toollar kontrol et
        # Always use the yt-dlp version belonging to this Kapcatch build.
        # In development, use the current Python interpreter. In a PyInstaller
        # build, invoke our own frozen executable's yt-dlp CLI entry point.
        self.yt_dlp_command = command_for_engine()
        self.yt_dlp_path = self.yt_dlp_command[0]
        self.gallery_dl_command = ([sys.executable, '--gallery-dl-cli'] if getattr(sys, 'frozen', False)
                                   else [sys.executable, '-m', 'gallery_dl'])
        self.ffmpeg_path = shutil.which('ffmpeg') or 'ffmpeg'
        
        logger.debug('yt-dlp command: %s', self.yt_dlp_command)
        logger.debug('gallery-dl command: %s', self.gallery_dl_command)
        logger.debug(f'ffmpeg: {self.ffmpeg_path}')
    
    async def list_video_formats(self, url: str) -> dict:
        """Read actual source formats, without downloading media."""
        from urllib.parse import urlparse
        post_url = canonical_x_post(url)
        url = post_url or url
        if urlparse(url).scheme != 'https' or platform_for_url(url) == 'generic':
            raise ValueError('Format analizi yalnızca desteklenen HTTPS platformlarında yapılabilir')
        cmd = [*self.yt_dlp_command, '--ignore-config', '--no-playlist', '--skip-download',
               '--dump-single-json', '--encoding', 'utf-8', '--no-warnings',
               '--proxy', '']
        try:
            info, error = await asyncio.wait_for(self._extract_formats(cmd, url), timeout=45)
            if post_url and error and '404' in error:
                info, error = await asyncio.wait_for(
                    self._extract_formats([*cmd, '--extractor-args', 'twitter:api=syndication'], url),
                    timeout=10)
        except asyncio.TimeoutError as exc:
            raise RuntimeError('Kaynak biçim sorgusuna zamanında yanıt vermedi.') from exc
        if error:
            raise RuntimeError(error[-500:])
        entries = info.get('entries')
        if isinstance(entries, list):
            info = next((entry for entry in entries if entry and entry.get('formats')), info)
        # Keep the existing grouped-by-height contract while exposing all
        # real codec/FPS/HDR variants without inventing unavailable formats.
        formats = {}
        for f in info.get('formats', []):
            height = f.get('height')
            if not isinstance(height, int) or not 144 <= height <= 4320 or f.get('vcodec') == 'none':
                continue
            direct_mp4 = f.get('ext') == 'mp4' and f.get('protocol') in ('https', 'http')
            bitrate = f.get('filesize') if isinstance(f.get('filesize'), int) else None
            estimated = f.get('filesize_approx') if isinstance(f.get('filesize_approx'), int) else None
            variant = {
                'formatId': str(f.get('format_id') or '')[:80],
                'codec': str(f.get('vcodec') or 'bilinmiyor')[:80],
                'fps': f.get('fps') if isinstance(f.get('fps'), (int, float)) else None,
                'dynamicRange': str(f.get('dynamic_range') or 'SDR')[:25],
                'extension': str(f.get('ext') or '')[:16],
                'sizeBytes': bitrate if bitrate and bitrate > 0 else estimated,
                'sizeIsEstimate': not bool(bitrate and bitrate > 0),
                'hasAudio': f.get('acodec') not in ('none', None),
                'directMp4': direct_mp4,
            }
            record = formats.setdefault(height, {
                'height': height, 'fps': f.get('fps'), 'directMp4': False,
                'approximateSize': None, 'variants': [],
            })
            if variant['formatId'] and not any(v['formatId'] == variant['formatId'] for v in record['variants']):
                record['variants'].append(variant)
            if direct_mp4 and not record['directMp4']:
                record.update(fps=f.get('fps'), directMp4=True)
            if not record['approximateSize'] and variant['sizeBytes']:
                record['approximateSize'] = variant['sizeBytes']
        for entry in formats.values():
            entry['variants'].sort(key=lambda v: (not v['directMp4'], -(v['fps'] or 0)))
        return {'title':info.get('title'), 'duration': info.get('duration'), 'thumbnail': info.get('thumbnail'), 'formats':sorted(formats.values(),key=lambda x:-x['height'])}

    async def _extract_formats(self, command, url):
        async with GuardedProxy() as guard:
            return await self._extract_formats_guarded(guarded_yt_dlp_command(command, guard.url), url)

    async def _extract_formats_guarded(self, command, url):
        """Collect bounded yt-dlp metadata; stop the child on overflow/cancel.

        Metadata is untrusted: playlist and format dumps must never allocate
        unlimited memory while the UI is waiting for a preview.
        """
        max_stdout = 8 * 1024 * 1024
        max_stderr = 64 * 1024
        proc = await asyncio.create_subprocess_exec(
            *command, '--', url, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))

        async def bounded_read(stream, maximum):
            buffer = bytearray()
            while True:
                chunk = await stream.read(min(65536, maximum + 1 - len(buffer)))
                if not chunk:
                    return bytes(buffer)
                buffer.extend(chunk)
                if len(buffer) > maximum:
                    raise ValueError('Medya bilgisi güvenli boyut sınırını aştı')

        try:
            # Legacy offline process mocks implement communicate() only.
            if not hasattr(proc, 'stdout') or not hasattr(proc, 'stderr'):
                stdout, stderr = await proc.communicate()
                if len(stdout) > max_stdout or len(stderr) > max_stderr:
                    raise ValueError('Medya bilgisi güvenli boyut sınırını aştı')
            else:
                stdout, stderr = await asyncio.gather(
                    bounded_read(proc.stdout, max_stdout),
                    bounded_read(proc.stderr, max_stderr))
                await proc.wait()
        except BaseException:
            await stop_process(proc)
            raise
        if proc.returncode:
            return None, stderr.decode('utf-8', 'replace').strip()[-500:] or 'Format analizi başarısız'
        try:
            info = json.loads(stdout.decode('utf-8'))
        except (ValueError, UnicodeError) as exc:
            raise ValueError('Medya kaynağından geçersiz analiz verisi alındı') from exc
        if not isinstance(info, dict):
            raise ValueError('Medya kaynağından geçersiz analiz verisi alındı')
        return info, None

    async def run_yt_dlp(
        self,
        url: str,
        format_spec: str,
        output_template: str,
        extra_args: Optional[List[str]] = None,
        progress_callback=None,
    ) -> Dict[str, Any]:
        """
        yt-dlp process çalıştır
        
        Args:
            url: Download URL
            format_spec: Format specifier (e.g., "best[ext=mp4]", "22", "best")
            output_template: %(title)s.%(ext)s style template
            extra_args: Additional yt-dlp arguments
        
        Returns:
            {
                'success': bool,
                'output_file': str or None,
                'info': dict (metadata),
                'error': str or None,
                'stdout': str,
                'stderr': str,
            }
        """
        guard = GuardedProxy()
        result = {
            'success': False,
            'output_file': None,
            'info': {},
            'error': None,
            'stdout': '',
            'stderr': '',
        }
        
        try:
            # --dump-json implies simulate in yt-dlp and does not belong in a
            # real download command. Print the actual post-processed file path.
            # Keep the source interpreter or packaged executable consistent.
            cmd = [
                *self.yt_dlp_command,
                '--ignore-config',
                '--no-playlist',
                '--progress',
                '--no-quiet',
                '--no-simulate',
                '--format', format_spec,
                '--output', output_template,
                '--encoding', 'utf-8',
                '--print', 'after_move:PRISM_OUTPUT:%(filepath)j',
                '--newline',
                '--progress-template', 'download:PRISM_PROGRESS:%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s|%(info.vcodec)s|%(info.acodec)s|%(info.format_id)s|%(progress.downloaded_bytes)s|%(progress.total_bytes)s',
                '--socket-timeout', str(config.YT_DLP_SOCKET_TIMEOUT),
                '--retries', str(config.YT_DLP_RETRIES),
                '--concurrent-fragments', str(config.YT_DLP_CONCURRENT_FRAGMENTS),
            ]
            # yt-dlp picks up Deno by default if available; do not disable
            # JS warnings, they help identify missing runtime dependencies.
            if shutil.which('deno') is None:
                logger.warning('Deno bulunamadi; YouTube indirmeleri eksik kalabilir.')
            cmd.append(url)

            # Extra arguments
            if extra_args:
                cmd.extend(extra_args)
            
            from urllib.parse import urlsplit
            logger.info('▶️ yt-dlp başlatılıyor: host=%s | format=%s',
                        urlsplit(url).hostname, format_spec)
            
            # Guard applies to extractor and media requests, including redirects.
            # This remains a proxy mitigation, not an OS-enforced sandbox.
            await guard.start()
            cmd = guarded_yt_dlp_command(cmd, guard.url)
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            
            # Stream real yt-dlp progress while keeping the complete diagnostics.
            # Long-running downloads can emit thousands of progress updates.
            # Keep bounded diagnostics; the final after_move path is printed last.
            output_lines, error_lines = deque(maxlen=2000), deque(maxlen=2000)
            stream_sizes: dict[str, tuple[int, int | None]] = {}
            def report_line(line: str):
                if not progress_callback:
                    return
                if line.startswith('PRISM_PROGRESS:'):
                    values = line[len('PRISM_PROGRESS:'):].split('|')
                    try:
                        pct = float(values[0].strip().replace('%','').replace(',','.'))
                    except (ValueError, IndexError):
                        pct = None
                    phase = 'audio' if len(values)>3 and values[3].strip()=='none' else 'video'
                    sizes = {}
                    if len(values) >= 8 and values[6].isdigit():
                        total = int(values[7]) if values[7].isdigit() else None
                        stream_sizes[values[5]] = (int(values[6]), total)
                        sizes['bytes_received'] = sum(received for received, _ in stream_sizes.values())
                        sizes['total_bytes'] = (
                            sum(max(received, total) for received, total in stream_sizes.values())
                            if all(total is not None for _, total in stream_sizes.values()) else None
                        )
                    progress_callback({'phase':phase,'progress':pct, **sizes,
                                       'speed':values[1].strip() if len(values)>1 else None,
                                       'eta':values[2].strip() if len(values)>2 else None})
                elif '[Merger]' in line or '[ExtractAudio]' in line or '[VideoConvertor]' in line:
                    progress_callback({'phase':'processing','message':'Birleştiriliyor / dönüştürülüyor',
                                       'progress':None,'speed':None,'eta':None})
            async def read_stream(stream, lines):
                while True:
                    raw = await stream.readline()
                    if not raw: break
                    line = raw.decode('utf-8', errors='replace').strip()
                    lines.append(line)
                    report_line(line)
            if getattr(proc, 'stdout', None) is None or getattr(proc, 'stderr', None) is None:
                # Also supports lightweight subprocess mocks in offline tests.
                stdout_data, stderr_data = await asyncio.wait_for(proc.communicate(), timeout=config.TASK_TIMEOUT)
                result['stdout'] = stdout_data.decode('utf-8','replace')
                result['stderr'] = stderr_data.decode('utf-8','replace')
            else:
                streams = asyncio.gather(read_stream(proc.stdout, output_lines), read_stream(proc.stderr, error_lines))
                try:
                    await asyncio.wait_for(streams, timeout=config.TASK_TIMEOUT)
                    await proc.wait()
                except (asyncio.CancelledError, asyncio.TimeoutError):
                    await stop_process(proc)
                    await proc.wait()
                    streams.cancel()
                    raise
                result['stdout'] = '\n'.join(output_lines)
                result['stderr'] = '\n'.join(error_lines)

            if proc.returncode == 0:
                # Only trust yt-dlp's explicit post-move output, never progress or log lines.
                candidates = []
                for line in result['stdout'].splitlines():
                    if not line.startswith('PRISM_OUTPUT:'):
                        continue
                    try:
                        filename = json.loads(line.removeprefix('PRISM_OUTPUT:'))
                        if isinstance(filename, str) and Path(filename).is_file():
                            candidates.append(Path(filename))
                    except (ValueError, OSError):
                        continue
                if candidates:
                    result['output_file'] = str(candidates[-1].resolve())
                    result['success'] = True
                    logger.info('yt-dlp dosyasi: %s', result['output_file'])
                else:
                    result['error'] = 'yt-dlp tamamlandi ancak son dosya yolu dogrulanamadi'
                    logger.error('%s (stdout: %s)', result['error'], result['stdout'][-500:])
            else:
                # Preserve complete diagnostics in the motor log; present a
                # concise last ERROR line to the extension. Do not hide warnings.
                detail = result['stderr'] or result['stdout']
                error_lines = [line.strip() for line in detail.splitlines() if 'ERROR:' in line]
                summary = error_lines[-1] if error_lines else (detail.strip().splitlines()[-1] if detail.strip() else 'ayrinti yok')
                result['error'] = f'yt-dlp exit code {proc.returncode}: {redact_diagnostics(summary)[:600]}'
                logger.error('yt-dlp failed (%s): %s', proc.returncode, redact_diagnostics(detail[-8000:]))

        except FileNotFoundError:
            result['error'] = 'yt-dlp not found. Install: pip install yt-dlp'
            logger.error(result['error'])
        except Exception as e:
            result['error'] = f'yt-dlp error: {e}'
            logger.error(redact_diagnostics(result['error']), exc_info=True)
        
        finally:
            await guard.close()
        return result
    
    async def run_gallery_dl(
        self,
        url: str,
        output_dir: str,
        extra_args: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        gallery-dl process çalıştır
        
        Args:
            url: Download URL (Instagram, TikTok, Pinterest, etc.)
            output_dir: Output directory
            extra_args: Additional gallery-dl arguments
        
        Returns:
            {
                'success': bool,
                'output_dir': str,
                'file_count': int,
                'error': str or None,
                'stdout': str,
                'stderr': str,
            }
        """
        guard = GuardedProxy()
        result = {
            'success': False,
            'output_dir': output_dir,
            'file_count': 0,
            'error': None,
            'stdout': '',
            'stderr': '',
        }
        
        try:
            # Output dizini oluştur
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            
            # Temel komut
            cmd = [
                *self.gallery_dl_command,
                url,
                '--directory', output_dir,
                '--quiet',
                '--skip', 'abort',  # Hata durumunda devam et
            ]
            
            # Extra arguments
            if extra_args:
                cmd.extend(extra_args)
            
            from urllib.parse import urlsplit
            logger.info('▶️ gallery-dl başlatılıyor: host=%s', urlsplit(url).hostname)
            
            # All gallery-dl HTTP requests are routed through the same checked proxy.
            # A proxy does not prevent a non-cooperating child from opening raw sockets.
            await guard.start()
            cmd = configured_command(cmd, guard.url)
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            # Timeout ile çalıştır
            try:
                stdout_data, stderr_data = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=config.TASK_TIMEOUT,
                )
            except asyncio.CancelledError:
                if proc.returncode is None:
                    await stop_process(proc)
                await proc.communicate()
                raise
            except asyncio.TimeoutError:
                await stop_process(proc)
                await proc.communicate()
                result['error'] = f'gallery-dl timeout after {config.TASK_TIMEOUT}s'
                logger.error(result['error'])
                return result
            
            result['stdout'] = stdout_data.decode('utf-8', errors='replace')
            result['stderr'] = stderr_data.decode('utf-8', errors='replace')
            
            if proc.returncode == 0:
                # Başarılı — indirilmiş dosyaları say
                output_path = Path(output_dir)
                result['file_count'] = len(list(output_path.rglob('*')))
                result['success'] = True
                logger.info(f'✅ gallery-dl başarılı: {result["file_count"]} files')
            else:
                result['error'] = f'gallery-dl exit code {proc.returncode}'
                if result['stderr']:
                    result['error'] += f': {result["stderr"][:200]}'
                logger.error(result['error'])
        
        except FileNotFoundError:
            result['error'] = 'gallery-dl not found. Install: pip install gallery-dl'
            logger.error(result['error'])
        except Exception as e:
            result['error'] = f'gallery-dl error: {e}'
            logger.error(result['error'], exc_info=True)
        
        finally:
            await guard.close()

        return result
    
    async def run_ffmpeg(
        self,
        args: List[str],
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        FFmpeg process çalıştır
        
        Args:
            args: FFmpeg arguments (without 'ffmpeg' command itself)
                 e.g., ['-i', 'input.mp4', '-c:v', 'libx264', 'output.mp4']
            timeout: Timeout in seconds (default: config.FFMPEG_TIMEOUT)
        
        Returns:
            {
                'success': bool,
                'error': str or None,
                'stdout': str,
                'stderr': str,
            }
        """
        result = {
            'success': False,
            'error': None,
            'stdout': '',
            'stderr': '',
        }
        
        timeout = timeout or config.FFMPEG_TIMEOUT
        
        try:
            # Temel komut
            # Local editing is intentionally offline. Disallow FFmpeg network
            # protocols even if a playlist/container or future caller references
            # remote media. (yt-dlp's own postprocessor is a separate process.)
            from core.local_media_policy import local_ffmpeg_args
            cmd = [
                self.ffmpeg_path,
                '-loglevel', config.FFMPEG_LOG_LEVEL,
                '-progress', 'pipe:1',  # Progress reporting
                '-n',  # Never overwrite an existing user file
                *local_ffmpeg_args(args),
            ]
            
            logger.info(f'▶️  FFmpeg başlatılıyor: {" ".join(args[:3])}...')
            
            # Process çalıştır
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            # Timeout ile çalıştır
            try:
                stdout_data, stderr_data = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=timeout,
                )
            except asyncio.CancelledError:
                if proc.returncode is None:
                    await stop_process(proc)
                await proc.communicate()
                raise
            except asyncio.TimeoutError:
                await stop_process(proc)
                await proc.communicate()
                result['error'] = f'FFmpeg timeout after {timeout}s'
                logger.error(result['error'])
                return result
            
            result['stdout'] = stdout_data.decode('utf-8', errors='replace')
            result['stderr'] = stderr_data.decode('utf-8', errors='replace')
            
            if proc.returncode == 0:
                result['success'] = True
                logger.info(f'✅ FFmpeg başarılı')
            else:
                result['error'] = f'FFmpeg exit code {proc.returncode}'
                # FFmpeg stderr'de detay var
                if result['stderr']:
                    # Son 200 char
                    result['error'] += f': {result["stderr"][-200:]}'
                logger.error(result['error'])
        
        except FileNotFoundError:
            result['error'] = 'FFmpeg not found. Install from https://ffmpeg.org/download.html'
            logger.error(result['error'])
        except Exception as e:
            result['error'] = f'FFmpeg error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
