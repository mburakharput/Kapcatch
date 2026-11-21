"""Offline tests for explicitly approved social-media GIF/MP4/frame extraction."""
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "native-messaging"))
import social_video_tools as social

def payload(kind="gif"):
    return {
        "userConfirmed":True,"sourceMode":"social",
        "operation":kind,"pageUrl":"https://www.youtube.com/watch?v=abc",
        "start":12,"end":15,"fps":12,"width":480,
    }

class SocialVideoToolsTests(unittest.TestCase):
    def test_only_trusted_public_social_media_page_urls(self):
        valid=[
            "https://www.youtube.com/watch?v=abc",
            "https://x.com/user/status/123",
            "https://www.instagram.com/reel/abc/",
            "https://www.tiktok.com/@u/video/123",
            "https://www.reddit.com/r/videos/comments/x",
        ]
        for url in valid:
            with self.subTest(url=url):
                self.assertEqual(social.validate_social_url(url),url)
        for bad in (
            "file:///etc/passwd", "http://x.com/status/1",
            "https://x.com.evil.example/video",
            "https://127.0.0.1/private",
            "https://user:pass@youtube.com/watch?v=a",
            "https://youtube.com:8443/watch?v=a",
            "https://cdn.example.org/clip.mp4",
            "blob:https://youtube.com/example",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                social.validate_social_url(bad)

    def test_section_command_uses_only_requested_range(self):
        with tempfile.TemporaryDirectory() as root:
            command=social.section_command(
                "https://x.com/u/status/123",12,15,pathlib.Path(root),
                executable=["yt-dlp"],ffmpeg=pathlib.Path("ffmpeg.exe"))
        self.assertIn("--download-sections",command)
        self.assertIn("*12.000-15.000",command)
        self.assertIn("--no-playlist",command)
        self.assertIn("--max-filesize",command)
        self.assertEqual(command[-1],"https://x.com/u/status/123")
        self.assertEqual(command[-2],"--")
        self.assertNotIn("--cookies-from-browser",command)
        self.assertNotIn("--yes-playlist",command)

    def test_downloads_temporary_section_and_edits_without_second_seek(self):
        with tempfile.TemporaryDirectory() as root:
            folder=pathlib.Path(root)
            binary=folder/"ffmpeg.exe"
            binary.write_bytes(b"mock")
            calls=[]
            def download(command,**kwargs):
                temporary=pathlib.Path(command[command.index("--paths")+1])
                (temporary/"kapcatch-source.mp4").write_bytes(b"video")
                calls.append(command)
                return Mock(returncode=0,stderr=b"")
            def edit(message,**kwargs):
                self.assertEqual(message["start"],0.0)
                self.assertEqual(message["end"],3.0)
                self.assertEqual(kwargs["output_dir"],folder)
                self.assertTrue(kwargs["choose_file"]().exists())
                return {"ok":True,"path":str(folder/"result.gif")}
            response=social.process_social_video(
                payload(),output_dir=folder,downloader=download,
                editor=edit,executable=["yt-dlp"],ffmpeg=binary)
            self.assertTrue(response["ok"])
            self.assertEqual(len(calls),1)
            self.assertFalse((folder/"kapcatch-source.mp4").exists())

    def test_rejects_no_explicit_consent_before_download(self):
        with tempfile.TemporaryDirectory() as root:
            binary=pathlib.Path(root)/"ffmpeg.exe"
            binary.write_bytes(b"mock")
            value=payload()
            value["userConfirmed"]=False
            with self.assertRaisesRegex(ValueError,"onayı"):
                social.process_social_video(
                    value,output_dir=pathlib.Path(root),
                    downloader=lambda *args,**kwargs:self.fail("download attempted"),
                    ffmpeg=binary)
if __name__=="__main__":
    unittest.main()
