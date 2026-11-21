"""Regression tests for partial analysis timeouts and cross-alias de-duplication."""
import asyncio
import unittest
from unittest.mock import patch

from core import batch_media


class SlowAndFast:
    def __init__(self):
        self.cancelled = False
        self.started = asyncio.Event()

    async def list_video_formats(self, url):
        if 'slow' in url:
            self.started.set()
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                self.cancelled = True
                raise
        return {'title': 'Tamam', 'formats': []}


class BatchResilienceTests(unittest.IsolatedAsyncioTestCase):
    async def test_global_timeout_preserves_success_and_cancels_pending(self):
        pm = SlowAndFast()
        with patch.object(batch_media, 'MAX_BATCH_SECONDS', 0.08):
            data = await batch_media.inspect_batch(
                'https://youtube.com/watch?v=fast https://youtube.com/watch?v=slow',
                pm, resolve_dns=False)
        self.assertEqual(data['items'][0]['title'], 'Tamam')
        self.assertIn('zaman sınırını', data['items'][1]['error'])
        self.assertTrue(pm.cancelled)

    async def test_all_invalid_returns_errors_without_workers(self):
        data = await batch_media.inspect_batch('http://127.0.0.1/file', object(), resolve_dns=False)
        self.assertEqual(data['items'], [])
        self.assertEqual(len(data['errors']), 1)

    async def test_external_cancel_releases_workers(self):
        pm = SlowAndFast()
        job = asyncio.create_task(batch_media.inspect_batch(
            'https://youtube.com/watch?v=slow', pm, resolve_dns=False))
        # Wait until the extractor is actually running. URL validation is
        # dispatched through asyncio.to_thread and can exceed 30 ms on Windows.
        await asyncio.wait_for(pm.started.wait(), timeout=3)
        job.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await job
        self.assertTrue(pm.cancelled)


class AliasTests(unittest.TestCase):
    def test_youtube_watch_and_short_are_same_when_unambiguous(self):
        urls, errors = batch_media.unique_urls([
            'https://youtu.be/dQw4w9WgXcQ',
            'https://m.youtube.com/watch?v=dQw4w9WgXcQ&utm_source=abc',
            'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
        ], resolve_dns=False)
        self.assertFalse(errors)
        self.assertEqual(urls, ['https://www.youtube.com/watch?v=dQw4w9WgXcQ'])

    def test_playlist_parameters_are_never_removed_as_duplicate_content(self):
        one = batch_media.normalize_url('https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=LIST1', resolve_dns=False)
        two = batch_media.normalize_url('https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=LIST2', resolve_dns=False)
        self.assertNotEqual(one, two)


if __name__ == '__main__':
    unittest.main()
