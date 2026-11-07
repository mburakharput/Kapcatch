import unittest
from unittest.mock import AsyncMock, patch

from core.process_manager import ProcessManager


class XFormatsTests(unittest.IsolatedAsyncioTestCase):
    async def test_platform_aliases_are_available_for_formats(self):
        manager = ProcessManager()
        urls = (
            'https://www.instagram.com/reel/example/',
            'https://vm.tiktok.com/example/',
            'https://fb.watch/example/',
            'https://pin.it/example/',
            'https://clips.twitch.tv/example',
            'https://bsky.app/profile/example.bsky.social/post/example',
            'https://t.me/example/12345',
            'https://soundcloud.com/artist/track',
        )
        extract = AsyncMock(return_value=({'formats': []}, None))
        with patch.object(manager, '_extract_formats', extract):
            for url in urls:
                with self.subTest(url=url):
                    await manager.list_video_formats(url)
                    self.assertEqual(extract.call_args.args[1], url)
            for url in ('https://x.com.example/status/123', 'https://x.com@127.0.0.1/', 'https://x.com:9999/'):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    await manager.list_video_formats(url)
        self.assertEqual(extract.await_count, len(urls))

    async def test_direct_mp4_and_hls_are_grouped_by_resolution(self):
        manager = ProcessManager()
        formats = []
        for height, bitrate in [(270, 256), (360, 832), (720, 2176)]:
            formats.extend([
                {'format_id': f'http-{bitrate}', 'height': height, 'ext': 'mp4', 'protocol': 'https'},
                {'format_id': f'hls-{bitrate}', 'height': height, 'ext': 'mp4',
                 'protocol': 'm3u8_native', 'vcodec': 'avc1', 'acodec': 'none'},
            ])
        formats.append({'format_id': 'hls-audio', 'ext': 'mp4', 'vcodec': 'none'})
        extract = AsyncMock(return_value=({'title': 'Gönderi adı', 'formats': formats}, None))
        with patch.object(manager, '_extract_formats', extract):
            result = await manager.list_video_formats(
                'https://twitter.com/Burakeren_1987/status/2118465127464808833/video/1?s=20')
        self.assertEqual(result['title'], 'Gönderi adı')
        self.assertEqual([row['height'] for row in result['formats']], [720, 360, 270])
        self.assertTrue(all(row['directMp4'] for row in result['formats']))
        args, url = extract.call_args.args
        self.assertEqual(url, 'https://x.com/Burakeren_1987/status/2118465127464808833')
        self.assertIn('--skip-download', args)

    async def test_x_404_retries_metadata_with_syndication(self):
        manager = ProcessManager()
        extract = AsyncMock(side_effect=[(None, 'HTTP Error 404: Not Found'), ({'formats': []}, None)])
        with patch.object(manager, '_extract_formats', extract):
            await manager.list_video_formats('https://x.com/example/status/123')
        self.assertEqual(extract.await_count, 2)
        args, url = extract.call_args.args
        self.assertIn('twitter:api=syndication', args)
        self.assertIn('--skip-download', args)
