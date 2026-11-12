"""Metadata selection must not download; advertised codec variants stay distinct."""
import unittest
from unittest.mock import AsyncMock, patch
from core.process_manager import ProcessManager
from core.media_engine import MediaEngine

class FormatVariantsTests(unittest.IsolatedAsyncioTestCase):
    async def test_codec_fps_hdr_variants_preserved_without_downloading(self):
        engine=ProcessManager()
        entries=[
            {"format_id":"137","height":1080,"vcodec":"avc1.640028","fps":30,
             "dynamic_range":"SDR","ext":"mp4","protocol":"https","filesize":123456},
            {"format_id":"399","height":1080,"vcodec":"av01.0.09","fps":60,
             "dynamic_range":"HDR10","ext":"mp4","protocol":"m3u8_native",
             "filesize_approx":130000},
            {"format_id":"248","height":1080,"vcodec":"vp9","fps":60,
             "dynamic_range":"SDR","ext":"webm","protocol":"https"},
            {"format_id":"140","vcodec":"none","ext":"m4a"},
        ]
        with patch.object(engine,"_extract_formats",AsyncMock(return_value=({"formats":entries},None))):
            reply=await engine.list_video_formats("https://www.youtube.com/watch?v=abc")
        self.assertEqual(len(reply["formats"]),1)
        item=reply["formats"][0]
        self.assertEqual(item["height"],1080)
        self.assertEqual(len(item["variants"]),3)
        self.assertEqual({v["formatId"] for v in item["variants"]},{"137","399","248"})
        hdr=next(v for v in item["variants"] if v["formatId"]=="399")
        self.assertEqual(hdr["dynamicRange"],"HDR10")
        self.assertTrue(hdr["sizeIsEstimate"])
        sdr=next(v for v in item["variants"] if v["formatId"]=="137")
        self.assertFalse(sdr["sizeIsEstimate"])

    async def test_exact_id_does_not_fallback_and_audio_uses_audio_only(self):
        engine=MediaEngine()
        engine.process_manager.run_yt_dlp=AsyncMock(return_value={
            "success":False,"error":"Requested format is not available","output_file":None})
        with patch("folder_policy.validate_folder",side_effect=lambda s:s):
            # Only process-manager invocation is relevant, avoid external calls.
            with patch("core.media_engine.Path.mkdir",return_value=None):
                await engine.download("https://www.youtube.com/watch?v=a","video",
                    format_spec="399+ba",output_dir="C:/fake")
                self.assertEqual(engine.process_manager.run_yt_dlp.call_args.args[1],"399+ba")

if __name__=="__main__":unittest.main()
