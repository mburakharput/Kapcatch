import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.process_manager import ProcessManager


class FakeProcess:
    returncode = 0
    def __init__(self, output): self.output = output
    async def communicate(self): return (self.output.encode(), b'')
    def kill(self): pass


class CommandTests(unittest.IsolatedAsyncioTestCase):
    async def test_progress_counts_separate_streams_without_double_counting(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'result.mp4'
            target.write_bytes(b'media')
            process = FakeProcess('')
            process.stdout, process.stderr = asyncio.StreamReader(), asyncio.StreamReader()
            process.stdout.feed_data((
                'PRISM_PROGRESS:50%|1MiB/s|00:01|avc1|none|137|50|100\n'
                'PRISM_PROGRESS:100%|1MiB/s|00:00|avc1|none|137|100|100\n'
                'PRISM_PROGRESS:50%|1MiB/s|00:01|none|aac|140|10|20\n'
                f'PRISM_OUTPUT:{json.dumps(str(target))}\n'
            ).encode())
            process.stdout.feed_eof()
            process.stderr.feed_eof()

            async def wait():
                return 0

            process.wait = wait
            snapshots = []
            with patch('core.process_manager.asyncio.create_subprocess_exec', return_value=process):
                result = await ProcessManager().run_yt_dlp(
                    'https://example.org/video', 'bv+ba', 'out', progress_callback=snapshots.append)
            self.assertTrue(result['success'], result['error'])
            self.assertEqual([snapshot['bytes_received'] for snapshot in snapshots], [50, 100, 110])
            self.assertEqual(snapshots[-1]['total_bytes'], 120)

    async def test_many_progress_events_keep_bounded_diagnostics(self):
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)/'complete.mp4'
            output.write_bytes(b'valid')
            process=FakeProcess('')
            process.stdout,process.stderr=asyncio.StreamReader(),asyncio.StreamReader()
            events=('PRISM_PROGRESS:1%|1MiB/s|00:10|avc1|none|137|1|100\\n'*2500)
            process.stdout.feed_data((events+
                'PRISM_OUTPUT:'+json.dumps(str(output))+'\\n').encode())
            process.stdout.feed_eof()
            process.stderr.feed_eof()
            async def wait():
                return 0
            process.wait=wait
            with patch('core.process_manager.asyncio.create_subprocess_exec',
                       return_value=process):
                result=await ProcessManager().run_yt_dlp(
                    'https://example.org/video','best','out')
            self.assertTrue(result['success'],result.get('error'))
            self.assertLess(len(result['stdout'].splitlines()),2100)

    async def test_download_is_not_simulated_and_reports_real_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'Şampiyonlar Ligi – Çorum.mp4'
            target.write_bytes(b'valid mock output')
            captured = []
            async def fake_exec(*cmd, **kwargs):
                captured.extend(cmd)
                return FakeProcess('PRISM_OUTPUT:' + json.dumps(str(target), ensure_ascii=False) + '\n')
            with patch('core.process_manager.asyncio.create_subprocess_exec', side_effect=fake_exec):
                result = await ProcessManager().run_yt_dlp('https://example.org/video', 'bv*+ba/b', str(Path(folder) / '%(title)s.%(ext)s'))
            self.assertTrue(result['success'], result['error'])
            self.assertEqual(result['output_file'], str(target.resolve()))
            self.assertIn('--no-simulate', captured)
            self.assertNotIn('--dump-json', captured)
            self.assertEqual(captured[captured.index('--concurrent-fragments') + 1], '8')
            self.assertNotIn('--limit-rate', captured)
            self.assertEqual(captured[captured.index('--encoding') + 1], 'utf-8')
            self.assertEqual(captured[:3], [sys.executable, '-m', 'yt_dlp'])

    async def test_missing_file_is_not_reported_as_success(self):
        async def fake_exec(*cmd, **kwargs): return FakeProcess('PRISM_OUTPUT:"/no/such/finished_file.mp4"\n')
        with patch('core.process_manager.asyncio.create_subprocess_exec', side_effect=fake_exec):
            result = await ProcessManager().run_yt_dlp('https://example.org/video', 'best', 'out')
        self.assertFalse(result['success'])
        self.assertIn('dogrulanamadi', result['error'])

if __name__ == '__main__': unittest.main()
