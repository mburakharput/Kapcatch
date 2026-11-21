"""Offline regression checks for bounded DNS and conservative URL identity."""
import asyncio
import unittest
from unittest.mock import patch

from core import batch_media
from core.process_manager import ProcessManager


class DnsGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_slow_dns_cannot_start_metadata_or_enqueue(self):
        class NeverInspect:
            async def list_video_formats(self, url):
                raise AssertionError('yt-dlp must not be invoked after DNS timeout')

        def slow_validation(*args, **kwargs):
            import time
            time.sleep(0.08)
            return ['https://www.youtube.com/watch?v=dQw4w9WgXcQ'], []

        with patch.object(batch_media, 'MAX_DNS_SECONDS', 0.01), \
                patch.object(batch_media, 'unique_urls', side_effect=slow_validation):
            result = await batch_media.inspect_batch(
                'https://www.youtube.com/watch?v=dQw4w9WgXcQ', NeverInspect())
        self.assertEqual(result['items'], [])
        self.assertEqual(result['unique_count'], 0)
        self.assertIn('zaman aşımına', result['errors'][0]['error'])

    async def test_metadata_process_disables_environment_proxy(self):
        manager = ProcessManager()
        with patch.object(manager, '_extract_formats', return_value=({'formats': []}, None)) as extractor:
            await manager.list_video_formats('https://www.youtube.com/watch?v=dQw4w9WgXcQ')
        command = extractor.call_args.args[0]
        self.assertEqual(command[command.index('--proxy') + 1], '')


class IdentityTests(unittest.TestCase):
    def test_short_youtube_tracking_dedupes_without_discarding_identity_parameters(self):
        video = 'dQw4w9WgXcQ'
        urls, errors = batch_media.unique_urls([
            f'https://youtu.be/{video}?utm_source=ref',
            f'https://www.youtube.com/watch?v={video}',
        ], resolve_dns=False)
        self.assertFalse(errors)
        self.assertEqual(urls, [f'https://www.youtube.com/watch?v={video}'])
        different = batch_media.normalize_url(
            f'https://youtu.be/{video}?list=PLAYLIST', resolve_dns=False)
        self.assertNotEqual(different, urls[0])


if __name__ == '__main__':
    unittest.main()
