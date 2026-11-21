"""Offline preview/queue contract tests; no real media or network access."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from core.batch_media import split_urls, normalize_url, inspect_batch, inspect_playlist
from core.task_manager import TaskManager
from api.server import create_app


class DummyProcess:
    async def list_video_formats(self, url):
        if 'bad' in url:
            raise RuntimeError('Kaynak erişilemiyor')
        return {'title': 'Örnek video', 'duration': 120, 'thumbnail': 'https://i.ytimg.com/a.jpg',
                'formats': [{'height': 720}]}

    yt_dlp_command = ['yt-dlp']

    async def _extract_formats(self, cmd, url):
        return ({'entries': [{'id': 'dQw4w9WgXcQ', 'title': 'Örnek'},
                             {'url': 'http://127.0.0.1/admin', 'title': 'Red'}]}, None)


class BatchParsingTests(unittest.TestCase):
    def test_split_and_limit(self):
        self.assertEqual(split_urls('https://x.com/a, https://x.com/b\nhttps://x.com/c'),
                         ['https://x.com/a', 'https://x.com/b', 'https://x.com/c'])
        with self.assertRaises(ValueError):
            split_urls('https://x.com/a '*31)

    def test_ssrf_and_tracking(self):
        for value in ('http://youtube.com/watch?v=1', 'https://127.0.0.1/a',
                      'https://youtube.com:8080/a', 'https://u:p@youtube.com/a',
                      'file:///etc/passwd', 'https://example.com/foo'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_url(value, resolve_dns=False)
        result = normalize_url('https://www.youtube.com/watch?v=123&utm_source=x', resolve_dns=False)
        self.assertEqual(result, 'https://www.youtube.com/watch?v=123')

    def test_isolation_dedupe_and_playlist(self):
        urls = ('https://www.youtube.com/watch?v=a&utm_source=t '\
                'https://www.youtube.com/watch?v=a '\
                'https://www.youtube.com/watch?v=bad '\
                'https://127.0.0.1/private')
        data = asyncio.run(inspect_batch(urls, DummyProcess(), resolve_dns=False))
        self.assertEqual(data['unique_count'], 2)
        self.assertEqual(len(data['items']), 2)
        self.assertEqual(len(data['errors']), 1)
        self.assertEqual(sum('error' in i for i in data['items']), 1)
        listing = asyncio.run(inspect_playlist('https://youtube.com/playlist?list=foo',
                                               DummyProcess(), resolve_dns=False))
        self.assertEqual(len(listing['entries']), 1)
        self.assertEqual(listing['entries'][0]['url'], 'https://www.youtube.com/watch?v=dQw4w9WgXcQ')


class BatchApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.enterContext(patch('api.server.get_token', return_value='key'))
        self.enterContext(patch('folder_policy.validate_folder', return_value=self.tmp.name))
        self.enterContext(patch('api.server.normalize_url', side_effect=lambda url, **kw: url))
        self.manager = TaskManager(workers=1)
        self.manager.state_file = Path(self.tmp.name) / 'tasks.json'
        self.manager.workers_file = Path(self.tmp.name) / 'workers.json'
        self.client = TestClient(create_app(self.manager))
        self.client.headers['X-Prism-Token'] = 'key'

    def test_preview_no_task_and_confirmation(self):
        async def fake_inspect(*args, **kwargs):
            return {'items': [{'url':'https://youtube.com/watch?v=abc'}], 'errors': []}
        with patch('api.server.inspect_batch', side_effect=fake_inspect):
            preview = self.client.post('/api/batch/analyze', json={'text':'https://youtube.com/watch?v=abc'})
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertFalse(self.manager.tasks)
        payload = {'items': [{'url': 'https://youtube.com/watch?v=abc', 'output_dir': self.tmp.name}]}
        self.assertEqual(self.client.post('/api/batch/enqueue', json=payload).status_code, 409)
        self.assertFalse(self.manager.tasks)
        payload['user_confirmed'] = True
        result = self.client.post('/api/batch/enqueue', json=payload)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(len(result.json()['accepted']), 1)
        repeat = self.client.post('/api/batch/enqueue', json=payload).json()
        self.assertEqual(len(repeat['accepted']), 0)
        self.assertEqual(len(repeat['skipped']), 1)
        self.assertEqual(len(self.manager.tasks), 1)

    def test_ten_previews_five_selected_one_confirmation(self):
        async def fake_inspect(*args, **kwargs):
            return {'items': [{'url': f'https://youtube.com/watch?v={i}', 'title': str(i)}
                              for i in range(10)], 'errors': []}
        with patch('api.server.inspect_batch', side_effect=fake_inspect):
            preview = self.client.post('/api/batch/analyze', json={
                'text': ' '.join(f'https://youtube.com/watch?v={i}' for i in range(10))})
        self.assertEqual(len(preview.json()['items']), 10)
        self.assertFalse(self.manager.tasks)
        items = [{'url': item['url'], 'output_dir': self.tmp.name}
                 for item in preview.json()['items'][:5]]
        result = self.client.post('/api/batch/enqueue', json={
            'user_confirmed': True, 'items': items})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(len(result.json()['accepted']), 5)
        self.assertEqual(len(self.manager.tasks), 5)
        self.assertEqual(len({task.id for task in self.manager.tasks.values()}), 5)

    def test_auth_and_partial_invalid(self):
        self.client.headers.clear()
        self.assertEqual(self.client.post('/api/batch/analyze', json={'text':'x'}).status_code, 401)
        self.client.headers['X-Prism-Token'] = 'key'
        payload = {'user_confirmed':True,'items':[
            {'url':'https://youtube.com/watch?v=ok', 'output_dir':self.tmp.name},
            {'url':'https://youtube.com/watch?v=bad', 'output_format':'exe'}]}
        data = self.client.post('/api/batch/enqueue', json=payload).json()
        self.assertEqual(len(data['accepted']),1)
        self.assertEqual(len(data['skipped']),1)


if __name__ == '__main__':
    unittest.main()
