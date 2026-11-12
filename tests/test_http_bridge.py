"""Native host file/download/pause/retry consent contracts (offline)."""
from __future__ import annotations
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"native-messaging"))
import native_host

class NativeHttpBridgeTests(unittest.TestCase):
    def test_http_file_requires_user_confirmation(self):
        with patch.object(native_host,"request") as send:
            with self.assertRaisesRegex(ValueError,"onayı"):
                native_host.dispatch({"type":"download","media":{
                    "type":"file","url":"https://example.com/archive.zip",
                    "output_dir":"C:/Downloads","http_connections":8}})
            send.assert_not_called()
    def test_confirmed_http_file_payload(self):
        with patch.object(native_host,"request",return_value={"id":"task_new"}) as send:
            result=native_host.dispatch({
                "type":"download","userConfirmed":True,
                "media":{"type":"file","url":"https://example.com/archive.zip",
                         "file_name":"archive.zip","http_connections":8,
                         "expected_sha256":"a"*64,"output_dir":"C:/Downloads"},
            })
            self.assertEqual(result["id"],"task_new")
            payload=send.call_args.args[2]
            self.assertTrue(payload["user_confirmed"])
            self.assertEqual(payload["media_type"],"file")
            self.assertEqual(payload["http_connections"],8)
            self.assertEqual(payload["expected_sha256"],"a"*64)
    def test_pause_retry_require_confirmation_and_route_correctly(self):
        with patch.object(native_host,"request",return_value={"ok":True}) as send:
            for kind in ("pause","retry"):
                with self.subTest(kind=kind):
                    with self.assertRaisesRegex(ValueError,"onayı"):
                        native_host.dispatch({"type":kind,"taskId":"task_123"})
                    send.assert_not_called()
                    result=native_host.dispatch({"type":kind,"taskId":"task_123",
                                                  "userConfirmed":True})
                    self.assertTrue(result["ok"])
                    send.assert_called_with("POST",f"/api/task/task_123/{kind}",{"user_confirmed":True})
                    send.reset_mock()

    def test_pending_queue_move_requires_user_confirmation(self):
        with patch.object(native_host,"request",return_value={"queue_position":1}) as send:
            with self.assertRaisesRegex(ValueError,"onayı"):
                native_host.dispatch({"type":"move","taskId":"task_123","direction":"up"})
            send.assert_not_called()
            with self.assertRaisesRegex(ValueError,"yönü"):
                native_host.dispatch({"type":"move","taskId":"task_123",
                                      "direction":"sideways","userConfirmed":True})
            send.assert_not_called()
            response=native_host.dispatch({"type":"move","taskId":"task_123",
                                           "direction":"first","userConfirmed":True})
            self.assertEqual(response["queue_position"],1)
            send.assert_called_once_with("POST","/api/task/task_123/move",
                                         {"user_confirmed":True,"direction":"first"})

if __name__=="__main__":
    unittest.main()
