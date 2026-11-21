"""Verify thumbnail sockets use the vetted IP while TLS validates the CDN name."""
import pathlib
import socket
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'desktop'))
from thumbnail_security import PinnedThumbnailConnection, public_addresses


class PinnedThumbnailSocketTests(unittest.TestCase):
    def test_connect_pins_ip_without_second_resolve(self):
        raw = Mock()
        secured = Mock()
        connection = PinnedThumbnailConnection('i.ytimg.com', timeout=3)
        connection._context = Mock()
        connection._context.wrap_socket.return_value = secured
        answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        with patch('thumbnail_security.socket.getaddrinfo', return_value=answers) as dns, \
             patch('thumbnail_security.socket.create_connection', return_value=raw) as connect:
            connection.connect()
        dns.assert_called_once()
        connect.assert_called_once_with(('8.8.8.8', 443), 3, None)
        connection._context.wrap_socket.assert_called_once_with(raw, server_hostname='i.ytimg.com')
        self.assertIs(connection.sock, secured)

    def test_private_dns_never_opens_socket(self):
        answer = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('10.0.0.1', 443))]
        connection = PinnedThumbnailConnection('i.ytimg.com', timeout=3)
        with patch('thumbnail_security.socket.getaddrinfo', return_value=answer), \
             patch('thumbnail_security.socket.create_connection') as connect:
            with self.assertRaisesRegex(ValueError, 'özel'):
                connection.connect()
            connect.assert_not_called()

    def test_mixed_dns_blocks_all_addresses(self):
        answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443)),
                   (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', 443))]
        with patch('thumbnail_security.socket.getaddrinfo', return_value=answers):
            with self.assertRaises(ValueError):
                public_addresses('https://i.ytimg.com/a.jpg')

    def test_tls_error_closes_socket(self):
        raw = Mock()
        connection = PinnedThumbnailConnection('i.ytimg.com', timeout=3)
        connection._context = Mock()
        connection._context.wrap_socket.side_effect = RuntimeError('tls failed')
        answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        with patch('thumbnail_security.socket.getaddrinfo', return_value=answers), \
             patch('thumbnail_security.socket.create_connection', return_value=raw):
            with self.assertRaisesRegex(RuntimeError, 'tls failed'):
                connection.connect()
        raw.close.assert_called_once()

if __name__ == '__main__':
    unittest.main()
