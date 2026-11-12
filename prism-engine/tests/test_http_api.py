"""Authenticated HTTP task API and explicit user intent regression tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from core.task_manager import TaskManager
from api.server import create_app

class HttpApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=self.temp.name
        self.enterContext(patch("api.server.get_token",return_value="test-token"))
        self.enterContext(patch("folder_policy.validate_folder",return_value=self.folder))
        self.enterContext(patch("core.http_download.validate_public_url",side_effect=lambda u:u))
        self.manager=TaskManager(workers=1)
        self.manager.state_file=Path(self.folder)/"tasks.json"
        self.client=TestClient(create_app(self.manager))
    def test_auth_confirmation_pause_resume_and_retry(self):
        data={"media_type":"file","url":"https://example.com/archive.zip",
              "output_dir":self.folder,"http_connections":3}
        unauth=self.client.post("/api/task",json=data)
        self.assertEqual(unauth.status_code,401)
        self.client.headers["X-Prism-Token"]="test-token"
        self.assertEqual(self.client.post("/api/task",json=data).status_code,409)
        self.assertEqual(len(self.manager.tasks),0)
        data["user_confirmed"]=True
        created=self.client.post("/api/task",json=data)
        self.assertEqual(created.status_code,200,created.text)
        task_id=created.json()["id"]
        self.assertIsNone(created.json()["progress"])
        self.assertEqual(self.client.post(f"/api/task/{task_id}/pause",json={}).status_code,409)
        self.assertEqual(self.client.post(f"/api/task/{task_id}/pause",
                       json={"user_confirmed":True}).status_code,200)
        self.assertEqual(self.manager.get_task(task_id).status.value,"paused")
        self.assertEqual(self.client.post(f"/api/task/{task_id}/resume",json={}).status_code,409)
        self.assertEqual(self.client.post(f"/api/task/{task_id}/resume",
                       json={"user_confirmed":True}).status_code,200)
        self.assertEqual(self.client.post(f"/api/task/{task_id}/retry",json={
                            "user_confirmed":True}).status_code,409)
        self.assertEqual(self.client.post(f"/api/task/{task_id}/cancel").status_code,200)
        self.assertEqual(self.client.post(f"/api/task/{task_id}/retry",json={}).status_code,409)
        retried=self.client.post(f"/api/task/{task_id}/retry",json={"user_confirmed":True})
        self.assertEqual(retried.status_code,200,retried.text)
        self.assertNotEqual(retried.json()["id"],task_id)
    def test_bad_connection_count_rejected(self):
        self.client.headers["X-Prism-Token"]="test-token"
        for count in (0,9,-1):
            with self.subTest(count=count):
                result=self.client.post("/api/task",json={
                    "user_confirmed":True,"media_type":"file",
                    "url":"https://example.com/file.bin",
                    "http_connections":count,"output_dir":self.folder})
                self.assertEqual(result.status_code,422)
        self.assertEqual(len(self.manager.tasks),0)
    def test_unsupported_pause_is_explicitly_rejected(self):
        self.client.headers["X-Prism-Token"]="test-token"
        task=self.client.post("/api/task",json={
            "user_confirmed":True,"media_type":"video",
            "url":"https://www.youtube.com/watch?v=a",
            "output_dir":self.folder}).json()
        result=self.client.post(f"/api/task/{task['id']}/pause",
                                json={"user_confirmed":True})
        self.assertEqual(result.status_code,409)
        self.assertIn("desteklemiyor",result.text)

if __name__=="__main__":
    unittest.main()
