"""Offline subprocess checks. Only locally generated test audio is processed."""
import asyncio
import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import AsyncMock, patch
from core.media_engine import MediaEngine
from core.process_manager import ProcessManager, stop_process

class ProcessingTests(unittest.IsolatedAsyncioTestCase):
    async def test_metadata_command_cannot_download(self):
        class Process:
            returncode=0
            async def communicate(self):
                return json.dumps({'formats':[{'height':720,'vcodec':'avc1'},{'height':1080,'vcodec':'avc1'},{'height':720,'vcodec':'vp9'}]}).encode(),b''
        with patch('asyncio.create_subprocess_exec',new=AsyncMock(return_value=Process())) as spawn:
            response=await ProcessManager().list_video_formats('https://www.youtube.com/watch?v=test')
            command=spawn.call_args.args
            self.assertIn('--skip-download',command)
            self.assertIn('--ignore-config',command)
            self.assertNotIn('--no-simulate',command)
            self.assertEqual([f['height'] for f in response['formats']],[1080,720])

    async def test_real_subprocess_cancellation(self):
        process=await asyncio.create_subprocess_exec(sys.executable,'-c','import time;time.sleep(30)')
        await stop_process(process)
        self.assertIsNotNone(process.returncode)

    async def test_real_mp3_and_m4a_encoding(self):
        for output_format in ('mp3','m4a'):
            with self.subTest(output_format=output_format), tempfile.TemporaryDirectory() as folder:
                source=Path(folder)/'test.wav'
                with wave.open(str(source),'wb') as audio:
                    audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(44100)
                    audio.writeframes(b'\x00\x01'*44100)
                engine=MediaEngine()
                engine.process_manager.run_yt_dlp=AsyncMock(return_value={'success':True,'output_file':str(source),'error':None})
                phases=[]
                result=await engine.download('https://example.org/audio','audio',output_dir=folder,
                    output_format=output_format,audio_bitrate=128,progress_callback=phases.append)
                self.assertTrue(result['success'],result)
                self.assertTrue(Path(result['output_file']).is_file())
                self.assertEqual(Path(result['output_file']).suffix,'.'+output_format)
                self.assertTrue(any(p['phase']=='processing' for p in phases))
