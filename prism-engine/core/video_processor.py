"""
VideoProcessor — FFmpeg wrapper'ı

Özellikler:
- Audio/Video merging (VP9+Opus, H.264+AAC, vb.)
- Format conversion (MP4, WebM, MKV, etc.)
- Subtitle embedding
- Progress tracking
"""

import asyncio
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import config
from core.process_manager import ProcessManager

logger = logging.getLogger(__name__)


class VideoProcessor:
    """FFmpeg video işleme"""
    
    def __init__(self):
        logger.info('🎥 VideoProcessor başlatılıyor...')
        self.process_manager = ProcessManager()
    
    async def merge_audio_video(
        self,
        video_file: str,
        audio_file: str,
        output_file: str,
        codec_video: str = 'copy',
        codec_audio: str = 'aac',
        bitrate_audio: str = '128k',
    ) -> Dict[str, Any]:
        """
        Video ve sesi birleştir (mux)
        
        Args:
            video_file: Video input (e.g., VP9 WebM)
            audio_file: Audio input (e.g., Opus WebM)
            output_file: Output file path
            codec_video: Video codec ('copy' = no re-encode)
            codec_audio: Audio codec ('copy', 'aac', 'libmp3lame', etc.)
            bitrate_audio: Audio bitrate (e.g., '128k', '192k')
        
        Returns:
            {
                'success': bool,
                'output_file': str or None,
                'error': str or None,
            }
        """
        result = {
            'success': False,
            'output_file': None,
            'error': None,
        }
        
        try:
            # Inputs mevcut mi
            if not Path(video_file).exists():
                result['error'] = f'Video file not found: {video_file}'
                logger.error(result['error'])
                return result
            
            if not Path(audio_file).exists():
                result['error'] = f'Audio file not found: {audio_file}'
                logger.error(result['error'])
                return result
            
            logger.info(f'🔗 Audio/video merge başlıyor: {Path(video_file).name} + {Path(audio_file).name}')
            
            # FFmpeg args
            # -i video_file -i audio_file -c:v copy -c:a aac -b:a 128k -shortest output_file
            ffmpeg_args = [
                '-i', video_file,
                '-i', audio_file,
                '-c:v', codec_video,
                '-c:a', codec_audio,
                '-b:a', bitrate_audio,
                '-shortest',  # End when shortest stream ends
                output_file,
            ]
            
            # FFmpeg çalıştır
            ffmpeg_result = await self.process_manager.run_ffmpeg(
                ffmpeg_args,
                timeout=config.FFMPEG_TIMEOUT,
            )
            
            if ffmpeg_result['success']:
                result['success'] = True
                result['output_file'] = output_file
                logger.info(f'✅ Merge başarılı: {output_file}')
            else:
                result['error'] = ffmpeg_result['error']
                logger.error(f'❌ Merge başarısız: {result["error"]}')
        
        except Exception as e:
            result['error'] = f'Merge error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
    
    async def convert(
        self,
        input_file: str,
        output_format: str,
        output_file: str,
        codec_video: Optional[str] = None,
        codec_audio: Optional[str] = None,
        bitrate_video: Optional[str] = None,
        bitrate_audio: str = '128k',
    ) -> Dict[str, Any]:
        """
        Format dönüştür
        
        Args:
            input_file: Input file path
            output_format: Output format/container (mp4, mkv, webm, etc.)
            output_file: Output file path
            codec_video: Video codec (auto-select by format if None)
            codec_audio: Audio codec (auto-select by format if None)
            bitrate_video: Video bitrate (e.g., '2M', '5M')
            bitrate_audio: Audio bitrate (default: '128k')
        
        Returns:
            {
                'success': bool,
                'output_file': str or None,
                'error': str or None,
            }
        """
        result = {
            'success': False,
            'output_file': None,
            'error': None,
        }
        
        try:
            # Input mevcut mu
            if not Path(input_file).exists():
                result['error'] = f'Input file not found: {input_file}'
                logger.error(result['error'])
                return result
            
            logger.info(f'🔄 Format conversion başlıyor: {output_format} | {Path(input_file).name}')
            
            # Format-specific codec seçimi
            format_codecs = {
                'mp4': {'video': 'libx264', 'audio': 'aac'},
                'mkv': {'video': 'libx264', 'audio': 'aac'},
                'webm': {'video': 'vp9', 'audio': 'libopus'},
                'avi': {'video': 'mpeg4', 'audio': 'libmp3lame'},
                'mov': {'video': 'libx264', 'audio': 'aac'},
            }
            
            selected_format = format_codecs.get(output_format.lower(), {})
            if not codec_video:
                codec_video = selected_format.get('video', 'libx264')
            if not codec_audio:
                codec_audio = selected_format.get('audio', 'aac')
            
            # FFmpeg args
            ffmpeg_args = ['-i', input_file]
            
            if codec_video:
                ffmpeg_args.extend(['-c:v', codec_video])
            
            if bitrate_video:
                ffmpeg_args.extend(['-b:v', bitrate_video])
            
            if codec_audio:
                ffmpeg_args.extend(['-c:a', codec_audio])
            
            ffmpeg_args.extend(['-b:a', bitrate_audio])
            ffmpeg_args.append(output_file)
            
            # FFmpeg çalıştır
            ffmpeg_result = await self.process_manager.run_ffmpeg(
                ffmpeg_args,
                timeout=config.FFMPEG_TIMEOUT * 2,  # Convert daha uzun sürebilir
            )
            
            if ffmpeg_result['success']:
                result['success'] = True
                result['output_file'] = output_file
                logger.info(f'✅ Conversion başarılı: {output_file}')
            else:
                result['error'] = ffmpeg_result['error']
                logger.error(f'❌ Conversion başarısız: {result["error"]}')
        
        except Exception as e:
            result['error'] = f'Convert error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
    
    async def extract_audio(
        self,
        input_file: str,
        output_file: str,
        codec_audio: str = 'libmp3lame',
        bitrate_audio: str = '192k',
    ) -> Dict[str, Any]:
        """
        Video'dan sesi çıkart
        
        Args:
            input_file: Video file
            output_file: Output audio file (usually .mp3 or .m4a)
            codec_audio: Audio codec (libmp3lame for MP3, aac for M4A)
            bitrate_audio: Audio bitrate
        
        Returns:
            {'success': bool, 'output_file': str or None, 'error': str or None}
        """
        result = {
            'success': False,
            'output_file': None,
            'error': None,
        }
        
        try:
            if not Path(input_file).exists():
                result['error'] = f'Input file not found: {input_file}'
                logger.error(result['error'])
                return result
            
            logger.info(f'🎙️  Audio extract başlıyor: {Path(input_file).name}')
            
            # FFmpeg args: extract audio only (-vn = no video)
            ffmpeg_args = [
                '-i', input_file,
                '-vn',  # No video
                '-c:a', codec_audio,
                '-b:a', bitrate_audio,
                output_file,
            ]
            
            ffmpeg_result = await self.process_manager.run_ffmpeg(
                ffmpeg_args,
                timeout=config.FFMPEG_TIMEOUT,
            )
            
            if ffmpeg_result['success']:
                result['success'] = True
                result['output_file'] = output_file
                logger.info(f'✅ Audio extract başarılı: {output_file}')
            else:
                result['error'] = ffmpeg_result['error']
                logger.error(f'❌ Audio extract başarısız: {result["error"]}')
        
        except Exception as e:
            result['error'] = f'Extract audio error: {e}'
            logger.error(result['error'], exc_info=True)
        
        return result
