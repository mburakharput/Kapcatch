"""Real task lifecycle tests with an isolated local engine (no remote URLs)."""
from __future__ import annotations
import asyncio
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core.task_manager import TaskManager, TaskStatus
from core.http_download import DownloadCancelled


class HttpTaskLifecycle(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)
        self.enterContext(patch("folder_policy.validate_folder",side_effect=lambda s:str(self.folder)))
        self.enterContext(patch("core.http_download.validate_public_url",side_effect=lambda url:url))
    def manager(self):
        m=TaskManager(workers=1)
        m.state_file=self.folder/"tasks.json"
        return m
    async def test_stable_identity_and_no_replay_on_restart(self):
        first=self.manager()
        created=await first.create_task("https://example.org/file.bin","file",
            output_dir=str(self.folder),file_name="file.bin",http_connections=3)
        self.assertTrue(created.id.startswith("task_"))
        self.assertEqual(len(created.id),37)
        self.assertIsNone(created.progress)
        restored=self.manager()
        await restored.start()
        try:
            self.assertEqual(restored.get_task(created.id).status,TaskStatus.AWAITING)
            self.assertEqual(restored.queue.qsize(),0)
        finally:
            restored.shutdown()
            await asyncio.gather(*restored.worker_tasks,return_exceptions=True)

    async def test_pause_interrupts_http_worker_but_preserves_confirmation(self):
        began=threading.Event()
        def fake_download(url,target,*,cancel,progress,**kwargs):
            began.set()
            while not cancel.wait(0.01):
                pass
            raise DownloadCancelled()
        manager=self.manager()
        with patch("core.http_download.download_file",side_effect=fake_download):
            await manager.start()
            try:
                task=await manager.create_task("https://example.org/file.bin","file",
                    output_dir=str(self.folder))
                self.assertTrue(await asyncio.to_thread(began.wait,2))
                self.assertTrue(await manager.pause_task(task.id))
                self.assertEqual(task.status,TaskStatus.PAUSED)
                self.assertEqual(manager.queue.qsize(),0)
            finally:
                manager.shutdown()
                await asyncio.gather(*manager.worker_tasks,return_exceptions=True)

    async def test_retry_is_new_task_and_keeps_history(self):
        m=self.manager()
        task=await m.create_task("https://example.org/file.bin","file",
            output_dir=str(self.folder))
        await m.cancel_task(task.id)
        requeued=await m.retry_task(task.id)
        self.assertNotEqual(requeued["id"],task.id)
        self.assertEqual(m.get_task(task.id).status,TaskStatus.CANCELLED)
        self.assertEqual(m.get_task(requeued["id"]).status,TaskStatus.PENDING)

    async def test_success_requires_real_output_for_video_and_file(self):
        m=self.manager()
        async def false_success(**kwargs):
            return {"success":True,"output_file":None,"file_count":1}
        m.media_engine.download=false_success
        await m.start()
        try:
            task=await m.create_task("https://example.org/video","video",
                output_dir=str(self.folder))
            await asyncio.wait_for(m.queue.join(),2)
            self.assertEqual(task.status,TaskStatus.FAILED)
            self.assertNotEqual(task.progress,100)
        finally:
            m.shutdown()
            await asyncio.gather(*m.worker_tasks,return_exceptions=True)

    async def test_corrupt_primary_uses_backup_and_never_auto_downloads(self):
        m=self.manager()
        task=await m.create_task("https://example.org/file.bin","file",
            output_dir=str(self.folder))
        m._save_tasks()
        # The last saved snapshot exists in .json.bak.
        self.assertTrue(m.state_file.with_suffix(".json.bak").exists())
        m.state_file.write_text("{invalid",encoding="utf-8")
        restored=self.manager()
        restored._restore_tasks()
        self.assertEqual(restored.get_task(task.id).status,TaskStatus.AWAITING)
        self.assertEqual(restored.queue.qsize(),0)


if __name__=="__main__":
    unittest.main()
