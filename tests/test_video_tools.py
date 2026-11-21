"""Offline unit and real FFmpeg smoke checks for Kapcatch video tools."""
from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "native-messaging"))
import video_tools


def request(kind="gif", **overrides):
    return {"operation":kind, "userConfirmed":True, "start":0.5,
            "end":1.5, "fps":12, "width":320, **overrides}


class VideoToolTests(unittest.TestCase):
    def test_rejects_unconfirmed_and_invalid_ranges(self):
        for bad in (request(userConfirmed=False), request(end=40),
                    request(start=-1), request(fps=100),
                    request(width=800), request(kind="unknown")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                video_tools.validate_edit_request(bad)

    def test_frame_does_not_need_end(self):
        result = video_tools.validate_edit_request(request("frame",end=None))
        self.assertEqual(result[0], "frame")
        self.assertIsNone(result[2])

    def test_only_user_selected_local_video(self):
        with tempfile.TemporaryDirectory() as root:
            source = pathlib.Path(root)/"test.mp4"
            source.write_bytes(b"VIDEO")
            fake_ffmpeg = pathlib.Path(root)/"ffmpeg.exe"
            fake_ffmpeg.write_bytes(b"MZ")
            def simulated_run(command, **kwargs):
                pathlib.Path(command[-1]).write_bytes(b"RESULT")
                return Mock(returncode=0, stderr=b"")
            output = video_tools.process_video(
                request(), choose_file=lambda:source, runner=simulated_run,
                binary=fake_ffmpeg)
            self.assertTrue(pathlib.Path(output["path"]).is_file())
            self.assertEqual(source.read_bytes(), b"VIDEO")
            self.assertNotEqual(pathlib.Path(output["path"]),source)

    def test_local_dialog_cancel_does_not_run(self):
        result=video_tools.process_video(request("frame"),choose_file=lambda:None)
        self.assertTrue(result["cancelled"])

    def test_command_injection_is_not_shell_based(self):
        ffmpeg=pathlib.Path("ffmpeg.exe")
        args=video_tools.build_ffmpeg_command(ffmpeg,pathlib.Path("test.mp4"),
            pathlib.Path("clip.mp4"),"clip",0.0,1.5,12,480)
        self.assertEqual(args[0],"ffmpeg.exe")
        self.assertIn("-n",args)
        self.assertNotIn("-y",args)
        self.assertEqual(args[-1],"clip.mp4")

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg must be installed for real conversion smoke test")
    def test_real_ffmpeg_frame_gif_and_mp4(self):
        with tempfile.TemporaryDirectory() as root:
            folder=pathlib.Path(root)
            source=folder/"sample.mp4"
            ffmpeg=shutil.which("ffmpeg")
            result=subprocess.run([
                ffmpeg,"-hide_banner","-loglevel","error","-f","lavfi",
                "-i","testsrc2=size=160x90:rate=12","-t","2",
                "-c:v","mpeg4","-q:v","4",str(source)
            ],capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr.decode(errors="replace"))
            for op in ("frame","gif","clip"):
                with self.subTest(op=op):
                    done=video_tools.process_video(
                        request(op,start=0.1,end=1.1),
                        choose_file=lambda:source,binary=pathlib.Path(ffmpeg))
                    output=pathlib.Path(done["path"])
                    self.assertTrue(output.exists())
                    self.assertGreater(output.stat().st_size,0)


if __name__ == "__main__":
    unittest.main()
