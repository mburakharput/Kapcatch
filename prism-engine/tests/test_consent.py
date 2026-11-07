import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from core.task_manager import TaskManager, TaskStatus
from api.server import create_app
from folder_policy import validate_folder

class ConsentTests(unittest.IsolatedAsyncioTestCase):
    async def test_restore_never_starts_until_explicit_resume(self):
        with tempfile.TemporaryDirectory() as folder, patch('folder_policy.validate_folder', side_effect=lambda p: p):
            state = Path(folder)/'tasks.json'
            first = TaskManager(1); first.state_file=state
            task=await first.create_task('https://example.org/video','video',output_dir=folder)
            second=TaskManager(1);second.state_file=state
            second.media_engine.download=AsyncMock(return_value={'success':True})
            await second.start()
            await asyncio.sleep(.05)
            self.assertEqual(second.tasks[task.id].status,TaskStatus.AWAITING)
            second.media_engine.download.assert_not_called()
            await second.resume_task(task.id)
            await asyncio.wait_for(second.queue.join(),2)
            second.media_engine.download.assert_awaited_once()
            second.shutdown()
            await asyncio.gather(*second.worker_tasks,return_exceptions=True)

class ApiConsentTests(unittest.TestCase):
    def test_auth_consent_update_and_folder_validation(self):
        with tempfile.TemporaryDirectory() as folder, patch('api.server.get_token',return_value='test-secret'):
            # Isolate consent/queue behavior from the Windows path-resolution API.
            def destination(path):
                if path == folder: return folder
                raise ValueError('Invalid destination')
            self.enterContext(patch('folder_policy.validate_folder', side_effect=destination))
            manager=TaskManager(1);manager.state_file=Path(folder)/'tasks.json'
            client=TestClient(create_app(manager))
            data={'url':'https://example.org/video','media_type':'video','output_dir':folder}
            self.assertEqual(client.post('/api/task',json=data).status_code,401)
            client.headers['X-Prism-Token']='test-secret'
            self.assertEqual(client.post('/api/task',json=data).status_code,409)
            self.assertEqual(len(manager.tasks),0)
            data['user_confirmed']=True
            task=client.post('/api/task',json=data)
            self.assertEqual(task.status_code,200,task.text)
            self.assertEqual(client.post('/api/update/prepare').status_code,409)
            self.assertEqual(client.post('/api/task/'+task.json()['id']+'/cancel').status_code,200)
            self.assertEqual(client.post('/api/update/prepare').status_code,200)
            self.assertEqual(client.post('/api/task',json=data).status_code,409)
            self.assertEqual(client.post('/api/update/abort').status_code,200)
            data['output_dir']='relative/folder'
            self.assertEqual(client.post('/api/task',json=data).status_code,422)

    def test_invalid_folders_rejected(self):
        for path in ('relative', '', '\\\\server\\share', 'C:\\Windows'):
            with self.assertRaises((ValueError,OSError)):
                validate_folder(path)
