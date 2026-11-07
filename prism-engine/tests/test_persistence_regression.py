"""Offline regression tests; no network calls or Windows executables."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from core.task_manager import TaskManager, TaskStatus
from core.media_engine import MediaEngine


class PersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'tasks.json'
        # Persistence tests isolate the OS folder policy; test it separately on Windows.
        self.enterContext(patch('folder_policy.validate_folder', side_effect=lambda p: p))

    def manager(self):
        manager = TaskManager(workers=1)
        manager.state_file = self.path
        return manager

    async def test_pending_task_restored_with_id(self):
        m = self.manager()
        task = await m.create_task('https://example.com/media.mp4', 'video', output_dir=self.temp.name)
        replacement = self.manager()
        await replacement.start()
        try:
            self.assertIsNotNone(replacement.get_task(task.id))
            self.assertEqual(replacement.get_task(task.id).url, task.url)
        finally:
            replacement.shutdown()
            await asyncio.gather(*replacement.worker_tasks, return_exceptions=True)

    async def test_terminal_task_not_requeued(self):
        m = self.manager()
        task = await m.create_task('https://example.com/media.mp4', 'video', output_dir=self.temp.name)
        await m.cancel_task(task.id)
        replacement = self.manager()
        replacement._restore_tasks()
        self.assertEqual(replacement.get_task(task.id).status, TaskStatus.CANCELLED)
        self.assertEqual(replacement.queue.qsize(), 0)

    async def test_cancel_running_job(self):
        m = self.manager()
        began = asyncio.Event()
        async def long_download(**kwargs):
            began.set()
            await asyncio.sleep(60)
        m.media_engine.download = AsyncMock(side_effect=long_download)
        await m.start()
        try:
            task = await m.create_task('https://example.com/media.mp4', 'video', output_dir=self.temp.name)
            await asyncio.wait_for(began.wait(), 2)
            self.assertTrue(await m.cancel_task(task.id))
            await asyncio.wait_for(m.queue.join(), 2)
            self.assertEqual(m.get_task(task.id).status, TaskStatus.CANCELLED)
        finally:
            m.shutdown()
            await asyncio.gather(*m.worker_tasks, return_exceptions=True)

    async def test_page_url_used_for_supported_site_only(self):
        engine = MediaEngine()
        engine.process_manager.run_yt_dlp = AsyncMock(return_value={'success':True, 'output_file':'mock.mp4', 'error':None})
        with tempfile.TemporaryDirectory() as tmp:
            await engine.download('https://video-cdn.example.test/blob', 'video', output_dir=tmp,
                                  page_url='https://www.youtube.com/watch?v=example')
            self.assertEqual(engine.process_manager.run_yt_dlp.await_args.args[0], 'https://www.youtube.com/watch?v=example')
            self.assertEqual(engine.detect_platform('https://notyoutube.com/video'), 'generic')


if __name__ == '__main__':
    unittest.main()

