"""PySide6 smoke tests. Runs offscreen; no motor, browser or download is started."""
import os
import sys
import pathlib
import unittest
from unittest.mock import patch
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))

from PySide6.QtWidgets import QApplication, QListWidgetItem
from PySide6.QtCore import Qt
from kapcatch_qt import Kapcatch


class DesktopSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        with patch.object(Kapcatch, "start_motor"), patch.object(Kapcatch, "refresh"):
            self.window = Kapcatch()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()

    def test_navigation_and_controls(self):
        self.assertEqual(self.window.stack.count(), 6)
        self.assertFalse(self.window.download_btn.isEnabled())
        for index in range(6):
            self.window.show_page(index)
            self.assertEqual(self.window.stack.currentIndex(), index)

    def test_dark_theme_text_contrast_and_source_mode_guidance(self):
        import kapcatch_qt
        self.assertIn("QLabel { color:#edf3ff; }", kapcatch_qt.STYLE)
        self.assertIn("QLabel { color:#152238; }", kapcatch_qt.LIGHT_STYLE)
        self.assertIn("prism-extension/dist", str(kapcatch_qt.EXTENSION).replace(chr(92), "/"))
        self.assertIn("Native Messaging", self.window.media_connection_hint.text())

    def test_all_pages_fit_smaller_windows_with_scroll(self):
        from PySide6.QtWidgets import QScrollArea
        for width,height in ((800,600),(1024,768),(1280,850),(1920,1080)):
            with self.subTest(size=(width,height)):
                self.window.resize(width,height)
                self.window.show()
                self.app.processEvents()
                self.assertEqual(self.window.width(),width)
                self.assertEqual(self.window.height(),height)
                for index in range(6):
                    self.window.show_page(index)
                    self.app.processEvents()
                    current=self.window.stack.currentWidget()
                    self.assertIsInstance(current,QScrollArea)
                    self.assertTrue(current.viewport().width()>0)
                    self.assertTrue(current.viewport().height()>0)
                self.assertEqual(self.window.sidebar.width(),
                                 188 if width<960 else 238)

    def test_pending_queue_buttons_call_consent_endpoint(self):
        from PySide6.QtWidgets import QListWidgetItem
        entry=QListWidgetItem('pending')
        entry.setData(Qt.ItemDataRole.UserRole,{
            'id':'task_queued','status':'pending',
        })
        self.window.active_list.addItem(entry)
        self.window.active_list.setCurrentItem(entry)
        with patch.object(self.window,'work') as worker, patch('kapcatch_qt.api') as client:
            self.window.move_pending('up')
            worker.call_args.args[0]()
            path,payload=client.call_args.args
            self.assertEqual(path,'/api/task/task_queued/move')
            self.assertEqual(payload['direction'],'up')
            self.assertTrue(payload['user_confirmed'])

    def test_concurrency_control_uses_explicit_request(self):
        self.window.workers_choice.setValue(6)
        with patch.object(self.window,'work') as worker, patch('kapcatch_qt.api') as client:
            self.window.save_worker_count()
            worker.call_args.args[0]()
            path,payload=client.call_args.args
            self.assertEqual(path,'/api/settings/concurrency')
            self.assertEqual(payload['workers'],6)
            self.assertTrue(payload['user_confirmed'])

    def test_atomic_desktop_settings_recovers_browser_ids_from_backup(self):
        import kapcatch_qt
        import json
        with tempfile.TemporaryDirectory() as folder:
            path=pathlib.Path(folder)/'desktop.json'
            with patch.object(kapcatch_qt,'SETTINGS',path):
                kapcatch_qt.settings_save({'chrome_id':'a'*32,'theme':'dark'})
                kapcatch_qt.settings_save({'chrome_id':'a'*32,
                                           'edge_id':'b'*32,'theme':'light'})
                self.assertEqual(kapcatch_qt.settings_read()['edge_id'],'b'*32)
                path.write_text('{corrupted',encoding='utf-8')
                restored=kapcatch_qt.settings_read()
                self.assertEqual(restored['chrome_id'],'a'*32)
                self.assertEqual(restored['theme'],'dark')

    def test_sidebar_brand_icon_is_left_of_name(self):
        from PySide6.QtWidgets import QLabel
        widget = self.window.findChild(QLabel, "brandIcon")
        self.assertIsNotNone(widget)
        self.assertEqual(widget.width(), 40)
        self.assertEqual(widget.height(), 40)
        self.assertFalse(widget.pixmap().isNull())
        self.assertEqual(self.window.findChild(QLabel, "brand").text(), "Kapcatch")
        self.assertEqual(
            self.window.findChild(QLabel, "brandSubtitle").text(),
            "MEDYA İNDİRME MERKEZİ",
        )

    def test_soft_dropdowns_are_consistent_across_pages_and_themes(self):
        from kapcatch_qt import SoftComboBox, STYLE, LIGHT_STYLE
        combos = (self.window.quality, self.window.format, self.window.bitrate,
                  self.window.media_filter, self.window.theme_choice)
        self.assertTrue(all(isinstance(combo, SoftComboBox) for combo in combos))
        self.assertEqual(len(self.window.findChildren(SoftComboBox)), len(combos))
        self.assertIn("QComboBox::down-arrow { image:none;", STYLE)
        self.assertIn("QComboBox::down-arrow { image:none;", LIGHT_STYLE)
        self.window.set_theme(0)
        self.assertTrue(all(not combo.property("lightTheme") for combo in combos))
        self.window.set_theme(1)
        self.assertTrue(all(combo.property("lightTheme") for combo in combos))

    def test_media_view_filters_without_downloading(self):
        self.window.media = [
            {"id": "one", "title": "Video", "type": "video", "platform": "x.com"},
            {"id": "two", "title": "Fotoğraf", "type": "image", "platform": "instagram.com"},
        ]
        self.window.draw_media()
        self.assertEqual(self.window.media_list.count(), 2)
        self.window.media_filter.setCurrentIndex(2)
        self.assertEqual(self.window.media_list.count(), 1)
        self.assertEqual(self.window.media_list.item(0).data(256)["id"], "two")

    def test_audio_bitrate_selection_is_explicit(self):
        self.window.format.setCurrentText("mp3")
        self.assertTrue(self.window.bitrate.isVisible() or not self.window.isVisible())
        self.window.url.setText("https://x.com/user/status/123")
        self.window.format_url = "https://x.com/user/status/123"
        self.window.update_download_state()
        self.assertTrue(self.window.download_btn.isEnabled())
        self.window.bitrate.setCurrentIndex(3)
        with patch.object(self.window, "work") as work, patch("kapcatch_qt.Path.is_dir", return_value=True):
            self.window.download()
            payload = work.call_args.args[0]
            with patch("kapcatch_qt.api") as client:
                payload()
                self.assertEqual(client.call_args.args[1]["audio_bitrate"], 320)

    def test_image_selection_requires_explicit_download_button(self):
        item = {"id": "image-1", "type": "image", "title": "Görsel",
                "url": "https://pbs.twimg.com/media/image.jpg",
                "pageUrl": "https://x.com/user/status/123", "downloadable": True}
        self.window.media = [item]
        self.window.draw_media()
        self.window.media_list.setCurrentRow(0)
        with patch.object(self.window, "work") as work:
            self.window.use_media()
            self.assertTrue(self.window.download_btn.isEnabled())
            work.assert_not_called()

    def test_failed_retry_creates_new_confirmed_task(self):
        with tempfile.TemporaryDirectory() as directory:
            entry = QListWidgetItem("failed")
            entry.setData(Qt.ItemDataRole.UserRole, {
                "id": "task_failed", "status": "failed", "url": "https://x.com/u/status/123",
                "media_type": "video", "output_dir": directory, "output_format": "mp4",
                "max_height": 720,
            })
            self.window.history_list.addItem(entry)
            self.window.history_list.setCurrentItem(entry)
            with patch.object(self.window, "work") as work, patch("kapcatch_qt.api") as api:
                self.window.retry_task()
                work.call_args.args[0]()
                route, payload = api.call_args.args
                self.assertEqual(route, "/api/task")
                self.assertTrue(payload["user_confirmed"])
                self.assertEqual(payload["max_height"], 720)

    def test_interrupted_resume_uses_resume_api(self):
        entry = QListWidgetItem("awaiting")
        entry.setData(Qt.ItemDataRole.UserRole, {
            "id": "task_waiting", "status": "awaiting_confirmation"
        })
        self.window.active_list.addItem(entry)
        self.window.active_list.setCurrentItem(entry)
        with patch.object(self.window, "work") as work, patch("kapcatch_qt.api") as api:
            self.window.resume_interrupted()
            work.call_args.args[0]()
            self.assertEqual(api.call_args.args[0], "/api/task/task_waiting/resume")
            self.assertTrue(api.call_args.args[1]["user_confirmed"])



if __name__ == "__main__":
    unittest.main()
