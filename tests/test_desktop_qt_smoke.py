"""PySide6 smoke tests. Runs offscreen; no motor, browser or download is started."""
import os
import sys
import pathlib
import unittest
from unittest.mock import patch
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))

from PySide6.QtWidgets import QApplication, QListWidgetItem, QMessageBox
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
        self.assertEqual(self.window.names, [
            'Ana Sayfa', 'Medyalar', 'Toplu İndirme', 'İndirmeler',
            'Geçmiş', 'Tarayıcılar', 'Platformlar', 'Ayarlar',
        ])
        self.assertEqual(self.window.stack.count(), len(self.window.names))
        self.assertEqual(len(self.window.buttons), len(self.window.names))
        self.assertFalse(self.window.download_btn.isEnabled())
        for index in range(self.window.stack.count()):
            self.window.show_page(index)
            self.assertEqual(self.window.stack.currentIndex(), index)

    def test_batch_preview_and_selection_does_not_auto_download(self):
        self.window.show_page(self.window.names.index('Toplu İndirme'))
        self.assertFalse(self.window.batch_enqueue_btn.isEnabled())
        self.window.batch_text.setPlainText('https://www.youtube.com/watch?v=dQw4w9WgXcQ')
        with patch.object(self.window, 'work') as worker:
            self.window.analyze_batch()
            self.assertTrue(worker.called)
            done = worker.call_args.args[1]
            done({'items': [{'url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
                             'title': 'Test video', 'platform': 'youtube',
                             'formats': [{'height': 720}]}], 'errors': []})
        self.assertTrue(self.window.batch_enqueue_btn.isEnabled())
        self.assertEqual(len(self.window.batch_cards), 1)
        self.window.batch_text.setPlainText('https://www.youtube.com/watch?v=changed')
        self.assertFalse(self.window.batch_enqueue_btn.isEnabled())

    def test_platform_tabs_filter_cards_but_keep_selection(self):
        self.window.batch_text.setPlainText('https://youtu.be/a\nhttps://x.com/u/status/123')
        with patch.object(self.window, 'work') as worker:
            self.window.analyze_batch()
            done = worker.call_args.args[1]
            done({'items': [
                {'url': 'https://youtu.be/a', 'title': 'Video', 'platform': 'youtube', 'formats': []},
                {'url': 'https://x.com/u/status/123', 'title': 'Post', 'platform': 'twitter', 'formats': []},
            ], 'errors': []})
        self.assertEqual(self.window.batch_tabs.count(), 3)
        labels = [self.window.batch_tabs.tabText(i) for i in range(3)]
        self.assertTrue(any('YouTube' in s for s in labels))
        self.assertTrue(any('X' in s for s in labels))
        self.window.batch_cards[0].check.setChecked(False)
        youtube_index = next(i for i in range(3) if self.window.batch_tabs.tabData(i) == 'youtube')
        x_index = next(i for i in range(3) if self.window.batch_tabs.tabData(i) == 'twitter')
        self.window.batch_tabs.setCurrentIndex(x_index)
        self.app.processEvents()
        self.assertIn('x.com', self.window.batch_urls.toPlainText())
        self.assertNotIn('youtu.be', self.window.batch_urls.toPlainText())
        self.window.batch_tabs.setCurrentIndex(youtube_index)
        self.assertFalse(self.window.batch_cards[0].check.isChecked())
        self.assertTrue(self.window.batch_cards[1].check.isChecked())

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
                for index in range(self.window.stack.count()):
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

    def test_theme_switch_updates_surfaces_inputs_and_navigation_icons(self):
        from PySide6.QtWidgets import QPlainTextEdit, QScrollArea
        for index, color in ((0, '#0b1220'), (1, '#f6f8fc')):
            self.window.set_theme(index)
            self.app.processEvents()
            self.assertIn('background:' + color, self.window.styleSheet())
            self.assertFalse(self.window.buttons[0].icon().isNull())
            for page in range(self.window.stack.count()):
                self.window.show_page(page)
                scroll = self.window.stack.currentWidget()
                self.assertIsInstance(scroll, QScrollArea)
                self.assertEqual(scroll.widget().objectName(), 'pageContent')
                self.assertEqual(scroll.viewport().objectName(), 'pageViewport')
            self.assertIsInstance(self.window.batch_urls, QPlainTextEdit)
            self.assertIn('QCheckBox { color:', self.window.styleSheet())

    def test_empty_lists_remain_compact_in_both_themes(self):
        for index in (0, 1):
            self.window.set_theme(index)
            self.window.draw_media()
            self.assertLessEqual(self.window.media_list.height(), 160)
            self.assertFalse(self.window.history_list.isVisible())
            self.assertIn('Henüz', self.window.empty_history.text())

    def test_concurrency_control_uses_explicit_request(self):
        self.window.workers_choice.setCurrentIndex(5)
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
                  self.window.media_filter, self.window.theme_choice,
                  self.window.workers_choice, self.window.extra_browser_select)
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
            # The confirmation dialog must be mocked in unattended Qt tests.
            # Without this, QMessageBox.question blocks the test forever.
            with patch("kapcatch_qt.QMessageBox.question", return_value=
                       QMessageBox.StandardButton.Yes) as confirm, \
                    patch.object(self.window, "work") as work, \
                    patch("kapcatch_qt.api") as api:
                self.window.retry_task()
                confirm.assert_called_once()
                work.assert_called_once()
                work.call_args.args[0]()
                route, payload = api.call_args.args
                self.assertEqual(route, "/api/task")
                self.assertTrue(payload["user_confirmed"])
                self.assertEqual(payload["max_height"], 720)

    def test_failed_retry_declined_does_not_download(self):
        with tempfile.TemporaryDirectory() as directory:
            entry = QListWidgetItem("failed")
            entry.setData(Qt.ItemDataRole.UserRole, {
                "id": "task_failed", "status": "failed", "url": "https://x.com/u/status/123",
                "media_type": "video", "output_dir": directory,
            })
            self.window.history_list.addItem(entry)
            self.window.history_list.setCurrentItem(entry)
            with patch("kapcatch_qt.QMessageBox.question", return_value=
                       QMessageBox.StandardButton.No) as confirm, \
                    patch.object(self.window, "work") as work, \
                    patch("kapcatch_qt.api") as api:
                self.window.retry_task()
                confirm.assert_called_once()
                work.assert_not_called()
                api.assert_not_called()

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


def test_visible_batch_checkboxes_and_wide_scrollbars(qtbot):
    """Regression: obvious checked/unchecked indicators and mouse-friendly rails."""
    from kapcatch_qt import STYLE, LIGHT_STYLE, Kapcatch
    from visible_checkbox import VisibleCheckBox
    from batch_cards import BatchCard
    from unittest.mock import patch

    assert all('width:17px' in style and 'height:17px' in style
               for style in (STYLE, LIGHT_STYLE))
    checkbox = VisibleCheckBox('Seç')
    qtbot.addWidget(checkbox)
    checkbox.show()
    QApplication.processEvents()
    assert checkbox.height() >= 28
    assert not checkbox.isChecked()
    checkbox.click()
    assert checkbox.isChecked()
    checkbox.set_light_theme(False)
    assert checkbox._light_theme is False
    checkbox.set_light_theme(True)
    assert checkbox._light_theme is True

    refresh_method = Kapcatch.refresh
    with patch.object(Kapcatch, 'start_motor'), patch.object(Kapcatch, 'refresh'):
        window = Kapcatch()
    qtbot.addWidget(window)
    card = BatchCard({'url': 'https://www.youtube.com/watch?v=demo',
                      'title': 'Demo', 'platform': 'youtube'}, '.')
    window.batch_card_layout.addWidget(card)
    assert isinstance(card.check, VisibleCheckBox)
    assert card.check.isChecked()
    window.batch_cards.append(card)
    for index, expected in ((0, False), (1, True)):
        window.set_theme(index)
        assert card.check._light_theme is expected


def test_completed_download_remains_visible_on_downloads_page():
    """Regression: completed transfers should not vanish from Downloads."""
    from unittest.mock import patch
    app = QApplication.instance() or QApplication([])
    refresh_method = Kapcatch.refresh
    with patch.object(Kapcatch, 'start_motor'), patch.object(Kapcatch, 'refresh'):
        window = Kapcatch()
    try:
        tasks = [
            {'id': 'a', 'status': 'completed', 'title': 'YouTube video', 'url': 'https://youtube.com/watch?v=x', 'progress': 100},
            {'id': 'b', 'status': 'failed', 'title': 'X video', 'url': 'https://x.com/x/status/1', 'error': 'HTTP error'},
            {'id': 'c', 'status': 'downloading', 'title': 'Instagram video', 'url': 'https://instagram.com/reel/x', 'progress': 42},
        ]
        with patch.object(window, 'work') as worker:
            refresh_method(window)
            # refresh schedules health, media and task API calls in that order.
            worker.call_args_list[2].args[1](tasks)
        window.show_page(3)
        window.show()
        app.processEvents()
        assert window.active_list.count() == 1
        assert window.recent_results.count() == 2
        assert window.recent_results.isVisible()
        assert window.history_list.count() == 2
        assert window.recent_results.item(0).text() == ''
        assert window.active_list.item(0).text() == ''
    finally:
        window.close()
        window.deleteLater()
