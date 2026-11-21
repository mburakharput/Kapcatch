"""Offline thumbnail threat regression tests; PySide6 not required."""
import pathlib
import socket
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'desktop'))
from thumbnail_security import safe_thumbnail_url, validate_thumbnail_target


class ThumbnailNetworkGuardTests(unittest.TestCase):
    def test_forbid_local_literal_and_foreign_redirects(self):
        for url in ('https://127.0.0.1/x.jpg', 'http://i.ytimg.com/x.jpg',
                    'https://i.ytimg.com:444/x.jpg', 'https://i.ytimg.com\\@evil.test/x',
                    'https://user@i.ytimg.com/x', 'https://evil.test/x.jpg'):
            with self.subTest(url=url):
                self.assertFalse(safe_thumbnail_url(url))
        self.assertEqual(safe_thumbnail_url('https://i.ytimg.com/vi/a/default.jpg'),
                         'https://i.ytimg.com/vi/a/default.jpg')

    def test_dns_rebinding_preflight_rejects_private_or_mixed_answers(self):
        with patch('thumbnail_security.socket.getaddrinfo', return_value=[
                (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.215.14', 443)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', 443))]):
            with self.assertRaisesRegex(ValueError, 'özel'):
                validate_thumbnail_target('https://i.ytimg.com/vi/a.jpg')

    def test_dns_resolution_fail_closed(self):
        with patch('thumbnail_security.socket.getaddrinfo', side_effect=socket.gaierror):
            with self.assertRaisesRegex(ValueError, 'çözümlenemedi'):
                validate_thumbnail_target('https://i.ytimg.com/vi/a.jpg')

    def test_public_dns_is_accepted(self):
        with patch('thumbnail_security.socket.getaddrinfo', return_value=[
                (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]):
            validate_thumbnail_target('https://i.ytimg.com/vi/a.jpg')


if __name__ == '__main__':
    unittest.main()
