"""Regression: rich-link browser copy must keep href, not the link title."""
import os
import sys
import pathlib
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'desktop'))

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtWidgets import QApplication
from url_paste import BatchUrlTextEdit, clipboard_urls


class PasteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_html_link_title_is_replaced_by_href(self):
        clip = QMimeData()
        clip.setText('Galatasaray sakatlıklar sonrası Samsun maçına nasıl çıkar?')
        clip.setHtml('<a href="https://www.youtube.com/watch?v=dQw4w9WgXcQ">Galatasaray sakatlıklar sonrası Samsun maçına nasıl çıkar?</a>')
        widget = BatchUrlTextEdit()
        widget.insertFromMimeData(clip)
        self.assertEqual(widget.toPlainText(), 'https://www.youtube.com/watch?v=dQw4w9WgXcQ\n')

    def test_plain_urls_are_not_changed(self):
        clip = QMimeData()
        source = 'https://youtu.be/dQw4w9WgXcQ\nhttps://www.youtube.com/watch?v=9bZkp7q19f0'
        clip.setText(source)
        widget = BatchUrlTextEdit()
        widget.insertFromMimeData(clip)
        self.assertEqual(widget.toPlainText(), source + '\n')

    def test_second_paste_starts_on_new_line_and_keeps_cursor_ready(self):
        widget = BatchUrlTextEdit()
        first = QMimeData()
        first.setText('https://youtu.be/dQw4w9WgXcQ')
        second = QMimeData()
        second.setText('https://x.com/user/status/123')
        widget.insertFromMimeData(first)
        widget.insertFromMimeData(second)
        self.assertEqual(widget.toPlainText(),
            'https://youtu.be/dQw4w9WgXcQ\nhttps://x.com/user/status/123\n')
        self.assertEqual(widget.textCursor().positionInBlock(), 0)

    def test_uri_list_takes_precedence_over_visible_title(self):
        clip = QMimeData()
        clip.setText('A video title')
        clip.setUrls([QUrl('https://www.youtube.com/watch?v=dQw4w9WgXcQ')])
        self.assertEqual(clipboard_urls(clip), 'https://www.youtube.com/watch?v=dQw4w9WgXcQ')

    def test_plain_title_is_not_turned_into_fake_urls(self):
        clip = QMimeData()
        clip.setText('Galatasaray sakatlıklar sonrası maç')
        widget = BatchUrlTextEdit()
        widget.insertFromMimeData(clip)
        self.assertEqual(widget.toPlainText(), 'Galatasaray sakatlıklar sonrası maç')
        self.assertIsNone(clipboard_urls(clip))

    def test_multiple_rich_links_are_preserved_once(self):
        clip = QMimeData()
        clip.setText('Birinci video İkinci video')
        clip.setHtml('<a href="https://youtu.be/dQw4w9WgXcQ">Birinci</a> <a href="https://youtu.be/9bZkp7q19f0">İkinci</a>')
        self.assertEqual(clipboard_urls(clip), 'https://youtu.be/dQw4w9WgXcQ\nhttps://youtu.be/9bZkp7q19f0')


if __name__ == '__main__':
    unittest.main()
