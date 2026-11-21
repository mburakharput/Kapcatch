"""Qt-free, pinned public-network HTTPS transport for optional thumbnails.

Only known public CDN names are allowed. Resolve and vet *all* DNS answers
immediately before opening a socket to one of the vetted IPs; use the original
hostname for TLS SNI and certificate validation. Redirects are separately
validated by the caller. This prevents DNS rebinding between preflight and
socket connect. It does not sandbox the independent yt-dlp process.
"""
import http.client
import ipaddress
import socket
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler

ALLOWED_THUMB_HOSTS = (
    'pbs.twimg.com', 'i.ytimg.com', 'img.youtube.com',
    'cdninstagram.com', 'fbcdn.net', 'pinimg.com', 'redd.it',
)
MAX_THUMB_URL = 2048


def safe_thumbnail_url(url: object) -> str:
    if not isinstance(url, str) or len(url) > MAX_THUMB_URL or not url:
        return ''
    if any(ord(char) < 33 or ord(char) == 127 or char == '\\' for char in url):
        return ''
    try:
        parts = urlsplit(url)
        host = (parts.hostname or '').lower().rstrip('.')
        if (parts.scheme != 'https' or not host or parts.username is not None
                or parts.password is not None or parts.port is not None):
            return ''
        try:
            ipaddress.ip_address(host)
            return ''
        except ValueError:
            pass
        if not any(host == suffix or host.endswith('.' + suffix)
                   for suffix in ALLOWED_THUMB_HOSTS):
            return ''
        return url
    except (ValueError, UnicodeError):
        return ''


def public_addresses(url: str) -> list[str]:
    """Fail closed if *any* resolved address is non-global or DNS fails."""
    if not safe_thumbnail_url(url):
        raise ValueError('Kapak adresi desteklenmiyor')
    host = urlsplit(url).hostname
    try:
        answers = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        if not answers:
            raise ValueError('Kapak adresi çözümlenemedi')
        addresses = []
        for answer in answers:
            address = answer[4][0].split('%')[0]
            if not ipaddress.ip_address(address).is_global:
                raise ValueError('Kapak yerel veya özel bir ağ adresine yönleniyor')
            if address not in addresses:
                addresses.append(address)
        return addresses
    except (socket.gaierror, OverflowError, OSError) as exc:
        raise ValueError('Kapak adresi çözümlenemedi') from exc


def validate_thumbnail_target(url: str) -> None:
    public_addresses(url)


class PinnedThumbnailConnection(http.client.HTTPSConnection):
    """Connect to a previously vetted IP, preserving hostname TLS checks."""

    def connect(self):
        # DNS is resolved once here, never again by socket.create_connection.
        url = f'https://{self.host}/'
        addresses = public_addresses(url)
        last_error = None
        for address in addresses:
            try:
                self.sock = socket.create_connection(
                    (address, 443), self.timeout, self.source_address)
                break
            except OSError as exc:
                last_error = exc
        else:
            raise OSError('Güvenli kapak bağlantısı kurulamadı') from last_error
        try:
            # TLS still verifies the original CDN hostname (not the IP).
            self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)
        except BaseException:
            self.sock.close()
            raise


class PinnedThumbnailHTTPSHandler(HTTPSHandler):
    def https_open(self, req):
        return self.do_open(PinnedThumbnailConnection, req)
