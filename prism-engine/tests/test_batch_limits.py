"""Offline hostile metadata and failure isolation tests; no internet required."""
import asyncio
import unittest
from unittest.mock import patch

from core.process_manager import ProcessManager
from core.batch_media import inspect_batch, MAX_BATCH_SECONDS


class FakeMetadataProcess:
    def __init__(self, stdout=b'{}', stderr=b'', returncode=None):
        self.stdout = asyncio.StreamReader()
        self.stderr = asyncio.StreamReader()
        self.stdout.feed_data(stdout)
        self.stdout.feed_eof()
        self.stderr.feed_data(stderr)
        self.stderr.feed_eof()
        self.returncode = returncode
        self.killed = False

    async def wait(self):
        if self.returncode is None:
            self.returncode = 0
        return self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9


class MetadataLimitsTests(unittest.IsolatedAsyncioTestCase):
    async def test_oversized_stdout_stops_child(self):
        proc = FakeMetadataProcess(stdout=b'x' * (8 * 1024 * 1024 + 1))
        with patch('core.process_manager.asyncio.create_subprocess_exec', return_value=proc):
            with self.assertRaisesRegex(ValueError, 'boyut sınırını'):
                await ProcessManager()._extract_formats(['yt-dlp', '--skip-download'], 'https://youtube.com/watch?v=test')
        self.assertTrue(proc.killed)

    async def test_oversized_stderr_stops_child(self):
        proc = FakeMetadataProcess(stderr=b'x' * (64 * 1024 + 1))
        with patch('core.process_manager.asyncio.create_subprocess_exec', return_value=proc):
            with self.assertRaisesRegex(ValueError, 'boyut sınırını'):
                await ProcessManager()._extract_formats(['yt-dlp'], 'https://youtube.com/watch?v=test')
        self.assertTrue(proc.killed)

    async def test_invalid_json_fails_without_creating_task(self):
        proc = FakeMetadataProcess(stdout=b'<html>error</html>')
        with patch('core.process_manager.asyncio.create_subprocess_exec', return_value=proc):
            with self.assertRaisesRegex(ValueError, 'geçersiz analiz'):
                await ProcessManager()._extract_formats(['yt-dlp'], 'https://youtube.com/watch?v=test')

    async def test_cancellation_stops_subprocess(self):
        proc = FakeMetadataProcess()
        proc.stdout = asyncio.StreamReader()  # no EOF: keep extraction blocked
        spawned = asyncio.Event()
        async def fake_spawn(*args, **kwargs):
            spawned.set()
            return proc
        with patch('core.process_manager.asyncio.create_subprocess_exec', side_effect=fake_spawn):
            pending = asyncio.create_task(ProcessManager()._extract_formats(['yt-dlp'], 'https://youtube.com/watch?v=test'))
            await asyncio.wait_for(spawned.wait(), timeout=2)
            pending.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await pending
        self.assertTrue(proc.killed)

    async def test_batch_validation_dns_runs_off_event_loop(self):
        from core import batch_media
        original = batch_media.unique_urls
        def fake_unique(*args, **kwargs):
            return [], [{'url': 'invalid', 'error': 'blocked'}]
        with patch.object(batch_media, 'unique_urls', side_effect=fake_unique) as called:
            result = await inspect_batch('invalid', object())
        self.assertEqual(result['errors'][0]['error'], 'blocked')
        called.assert_called_once()


if __name__ == '__main__':
    unittest.main()
