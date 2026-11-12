"""Offline regression tests; no network calls or Windows executables."""
import asyncio
import json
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
        manager.workers_file = Path(self.temp.name) / 'worker-preferences.json'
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

    async def test_corrupt_record_does_not_hide_other_history(self):
        manager=self.manager()
        first=await manager.create_task(
            'https://example.com/a.mp4','video',output_dir=self.temp.name)
        second=await manager.create_task(
            'https://example.com/b.mp4','video',output_dir=self.temp.name)
        snapshot=json.loads(self.path.read_text(encoding='utf-8'))
        snapshot.insert(1,{'id':'task_'+'a'*32,
                           'url':'https://example.com/bad',
                           'media_type':'video',
                           'status':'corrupt-status',
                           'created_at':'invalid-date'})
        self.path.write_text(json.dumps(snapshot),encoding='utf-8')
        restored=self.manager()
        restored._restore_tasks()
        self.assertEqual(len(restored.tasks),2)
        self.assertEqual(restored.get_task(first.id).status,TaskStatus.AWAITING)
        self.assertEqual(restored.get_task(second.id).status,TaskStatus.AWAITING)
        self.assertEqual(restored.queue.qsize(),0)

    async def test_corrupted_primary_snapshot_uses_backup(self):
        manager=self.manager()
        task=await manager.create_task(
            'https://example.com/a.mp4','video',output_dir=self.temp.name)
        # Every subsequent save creates a durable previous-generation backup.
        manager._save_tasks()
        self.path.write_text('{"broken":',encoding='utf-8')
        restored=self.manager()
        restored._restore_tasks()
        self.assertIn(task.id,restored.tasks)
        self.assertEqual(restored.get_task(task.id).status,TaskStatus.AWAITING)

    async def test_pending_queue_reorder_is_explicit_and_stable(self):
        manager=self.manager()
        a=await manager.create_task('https://example.com/a.mp4',
                                    'video',output_dir=self.temp.name)
        b=await manager.create_task('https://example.com/b.mp4',
                                    'video',output_dir=self.temp.name)
        c=await manager.create_task('https://example.com/c.mp4',
                                    'video',output_dir=self.temp.name)
        self.assertEqual([x.id for x in manager.queue._queue],[a.id,b.id,c.id])
        result=await manager.move_pending_task(c.id,'first')
        self.assertEqual(result['queue_position'],1)
        self.assertEqual([x.id for x in manager.queue._queue],[c.id,a.id,b.id])
        await manager.move_pending_task(a.id,'down')
        self.assertEqual([x.id for x in manager.queue._queue],[c.id,b.id,a.id])
        self.assertEqual(manager.queue.qsize(),3)
        tasks=await manager.list_tasks()
        self.assertEqual([t['id'] for t in tasks],[c.id,b.id,a.id])
        self.assertEqual([t['queue_position'] for t in tasks],[1,2,3])
        self.assertEqual(a.status,TaskStatus.PENDING)
        with self.assertRaisesRegex(ValueError,'yönü'):
            await manager.move_pending_task(a.id,'invalid')

    async def test_worker_count_requires_idle_and_persists(self):
        manager=self.manager()
        self.assertEqual((await manager.set_worker_count(6))['workers'],6)
        saved=json.loads(manager.workers_file.read_text(encoding='utf-8'))
        self.assertEqual(saved['workers'],6)
        task=await manager.create_task('https://example.com/a.mp4',
                                       'video',output_dir=self.temp.name)
        with self.assertRaisesRegex(ValueError,'Aktif veya bekleyen'):
            await manager.set_worker_count(2)
        self.assertEqual(manager.workers_count,6)
        await manager.cancel_task(task.id)
        self.assertEqual((await manager.set_worker_count(2))['workers'],2)
        with self.assertRaisesRegex(ValueError,'1–8'):
            await manager.set_worker_count(12)

    async def test_canceled_queue_items_do_not_inflate_pending_position(self):
        manager=self.manager()
        first=await manager.create_task('https://example.com/a.mp4',
                                        'video',output_dir=self.temp.name)
        next_task=await manager.create_task('https://example.com/b.mp4',
                                           'video',output_dir=self.temp.name)
        await manager.cancel_task(first.id)
        remaining=await manager.list_tasks(status='pending')
        self.assertEqual(len(remaining),1)
        self.assertEqual(remaining[0]['id'],next_task.id)
        self.assertEqual(remaining[0]['queue_position'],1)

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

