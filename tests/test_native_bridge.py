import io
import json
import struct
import sys
import unittest
from urllib.error import HTTPError
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native-messaging'))
import native_host
class NativeHostTests(unittest.TestCase):
    def test_no_download_without_confirmation(self):
        with patch.object(native_host,'request') as call:
            with self.assertRaises(ValueError):
                native_host.dispatch({'type':'download','media':{'url':'https://example.org/video','type':'video'}})
            call.assert_not_called()
    def test_formats_only_metadata_route(self):
        with patch.object(native_host,'request',return_value={'formats':[]}) as call:
            native_host.dispatch({'type':'formats','pageUrl':'https://x.com/u/status/123'})
            self.assertEqual(call.call_args.args[:2],('POST','/api/formats'))
    def test_missing_format_route_reports_old_motor_without_restarting_it(self):
        with patch.object(native_host, 'TOKEN') as token, patch.object(native_host, 'urlopen') as open_url, \
                patch.object(native_host.subprocess, 'Popen') as launch:
            token.read_text.return_value = 'test-token'
            open_url.side_effect = HTTPError(native_host.BASE, 404, 'Not Found', {}, None)
            with self.assertRaisesRegex(RuntimeError, 'biçim sorgusu bulunamadı'):
                native_host.dispatch({'type': 'formats', 'pageUrl': 'https://x.com/u/status/123'})
            launch.assert_not_called()
    def test_bridge_info_and_health_capabilities(self):
        info = native_host.dispatch({'type':'bridge_info'})
        self.assertGreaterEqual(info['bridge_protocol_version'], 2)
        self.assertTrue(info['supports_formats'])
        with patch.object(native_host, 'request', return_value={'status':'ok'}):
            health = native_host.dispatch({'type':'health'})
        self.assertEqual(health['bridge_protocol_version'], info['bridge_protocol_version'])
    def test_resume_requires_confirmation(self):
        with patch.object(native_host,'request') as call:
            with self.assertRaises(ValueError):
                native_host.dispatch({'type':'resume','taskId':'task_123'})
            call.assert_not_called()
    def test_passive_media_snapshot_does_not_start_download(self):
        snapshot = {"pageUrl": "https://x.com/home", "items": []}
        with patch.object(native_host, "request", return_value={"ok": True}) as request:
            native_host.dispatch({"type": "media_snapshot", "snapshot": snapshot})
            request.assert_called_once_with("POST", "/api/media/snapshot", snapshot)
        info = native_host.dispatch({"type": "bridge_info"})
        self.assertTrue(info["supports_media_snapshots"])
        self.assertEqual(info["bridge_protocol_version"], 7)

    def test_video_tool_never_runs_without_confirmation(self):
        from unittest.mock import patch
        with patch("video_tools.process_video") as process:
            with self.assertRaises(ValueError):
                native_host.dispatch({"type":"video_tool","operation":"gif","start":0,
                                      "end":2,"fps":12,"width":480})
            process.assert_not_called()

    def test_completed_download_can_be_edited_without_arbitrary_path_input(self):
        with patch.object(native_host,"request",return_value={
            "id":"task_123","status":"completed","media_type":"video",
            "output_file":"C:/Downloads/clip.mp4"
        }) as request, patch("video_tools.process_video",return_value={"ok":True}) as process:
            result=native_host.dispatch({"type":"video_tool","taskId":"task_123",
              "operation":"gif","userConfirmed":True,"start":0,"end":2,"fps":12,"width":480})
            self.assertEqual(result,{"ok":True})
            request.assert_called_once_with("GET","/api/task/task_123")
            self.assertTrue(callable(process.call_args.kwargs["choose_file"]))
            self.assertEqual(process.call_args.kwargs["choose_file"](), Path("C:/Downloads/clip.mp4"))

    def test_bad_task_identifier_rejected(self):
        with patch.object(native_host,"request") as request:
            with self.assertRaises(ValueError):
                native_host.dispatch({"type":"video_tool","taskId":"../bad",
                  "operation":"gif","userConfirmed":True,"start":0,"end":2,
                  "fps":12,"width":480})
            request.assert_not_called()

    def test_social_source_rejects_missing_confirmation_before_os_access(self):
        with patch("social_video_tools.process_social_video") as editor:
            with self.assertRaisesRegex(ValueError, "onayı"):
                native_host.dispatch({"type":"video_tool", "sourceMode":"social",
                    "pageUrl":"https://youtube.com/watch?v=test",
                    "operation":"gif", "start":0, "end":3, "fps":12, "width":480})
            editor.assert_not_called()

    def test_dispatch_rejects_unknown(self):
        with self.assertRaises(ValueError):
            native_host.dispatch({'type':'arbitrary'})
    def test_rejects_invalid_url(self):
        with self.assertRaises(ValueError):
            native_host.dispatch({'type':'download','media':{'url':'file:///secret','type':'video'}})
    def test_protocol_frame(self):
        msg=json.dumps({'type':'health'}).encode()
        src=io.BytesIO(struct.pack('<I',len(msg))+msg)
        dst=io.BytesIO()
        class I: buffer=src
        class O: buffer=dst
        with patch.object(sys,'stdin',I()),patch.object(sys,'stdout',O()),patch.object(native_host,'dispatch',return_value={'status':'ok'}):
            native_host.run()
        data=dst.getvalue()
        self.assertEqual(json.loads(data[4:])['data']['status'],'ok')
        self.assertEqual(struct.unpack('<I',data[:4])[0],len(data)-4)
if __name__=='__main__':unittest.main()

