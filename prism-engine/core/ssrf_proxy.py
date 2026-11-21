"""Per-job loopback HTTP proxy with public-IP-only outbound connections.

This guards connections *that traverse the proxy*. It is NOT an OS sandbox:
network clients that ignore yt-dlp's --proxy option, external tools (including
FFmpeg), or a compromised extractor may still create direct sockets. Never
market this module as complete SSRF isolation without an OS-level deny rule.
"""
from __future__ import annotations

import asyncio
import ipaddress
import logging
from urllib.parse import urlsplit

LOG = logging.getLogger(__name__)
HEADER_LIMIT = 16 * 1024
CONNECT_TIMEOUT = 8
DNS_TIMEOUT = 5
ALLOWED_PORTS = {80, 443}


class ProxyPolicyError(ValueError):
    """A requested connection does not meet the public-network policy."""


def check_host(host: str, port: int) -> str:
    if not isinstance(host, str) or not host or len(host) > 253:
        raise ProxyPolicyError('Invalid destination host')
    if port not in ALLOWED_PORTS:
        raise ProxyPolicyError('Only ports 80 and 443 are permitted')
    host = host.rstrip('.').lower()
    if (not host or '%' in host or '@' in host or '\\' in host or
            any(ord(c) <= 32 or ord(c) == 127 for c in host) or
            host in ('localhost', 'localhost.localdomain') or host.endswith('.localhost')):
        raise ProxyPolicyError('Local/invalid destinations are blocked')
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        # Reject numeric-looking noncanonical hosts (IPv4 octal/hex/mixed).
        if all(c.isdigit() or c == '.' for c in host) or host.startswith(('0x', '0X')):
            raise ProxyPolicyError('Ambiguous numeric host is blocked')
    else:
        if not addr.is_global:
            raise ProxyPolicyError('Private, reserved or local IP is blocked')
    return host


def parse_destination(method: str, target: str, headers: dict[str, str]):
    if method == 'CONNECT':
        # The CONNECT authority must be host:443 (or [IPv6]:443).
        if '/' in target or '?' in target or '#' in target or '@' in target:
            raise ProxyPolicyError('Invalid CONNECT authority')
        parsed = urlsplit('https://' + target)
        if parsed.path or parsed.username is not None or parsed.password is not None:
            raise ProxyPolicyError('Invalid CONNECT authority')
        try:
            host, port = parsed.hostname, parsed.port
        except ValueError as exc:
            raise ProxyPolicyError('Invalid CONNECT port') from exc
        if port != 443:
            raise ProxyPolicyError('CONNECT is limited to HTTPS port 443')
        return check_host(host, port), port, None
    if method not in ('GET', 'HEAD', 'POST', 'PUT', 'DELETE', 'OPTIONS', 'PATCH'):
        raise ProxyPolicyError('Unsupported proxy method')
    parsed = urlsplit(target)
    if parsed.scheme != 'http' or parsed.username is not None or parsed.password is not None:
        raise ProxyPolicyError('Only absolute HTTP URLs are accepted')
    try:
        port = parsed.port or 80
    except ValueError as exc:
        raise ProxyPolicyError('Invalid HTTP port') from exc
    if port != 80 or not parsed.hostname or parsed.fragment:
        raise ProxyPolicyError('Invalid HTTP destination')
    host = check_host(parsed.hostname, port)
    # An absolute URI's authority must agree with Host to prevent confusion.
    host_header = headers.get('host', '').lower().rstrip('.')
    if host_header not in (host, host + ':80', '[' + host + ']'):
        raise ProxyPolicyError('HTTP Host mismatch')
    return host, port, (parsed.path or '/') + ('?' + parsed.query if parsed.query else '')


async def resolve_public(host: str, port: int):
    check_host(host, port)
    try:
        records = await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(
            host, port, type=__import__('socket').SOCK_STREAM), timeout=DNS_TIMEOUT)
    except (OSError, asyncio.TimeoutError) as exc:
        raise ProxyPolicyError('DNS lookup failed') from exc
    if not records:
        raise ProxyPolicyError('DNS returned no addresses')
    addresses = []
    for family, kind, proto, _, sockaddr in records:
        try:
            addr = ipaddress.ip_address(sockaddr[0].split('%')[0])
        except ValueError as exc:
            raise ProxyPolicyError('DNS returned an invalid IP') from exc
        if not addr.is_global:
            raise ProxyPolicyError('DNS returned a private, local or reserved IP')
        addresses.append((family, proto, str(addr)))
    return addresses


async def connect_pinned(host: str, port: int):
    """Never perform a second, unvalidated hostname resolution on connect."""
    last_error = None
    for family, proto, addr in await resolve_public(host, port):
        try:
            return await asyncio.wait_for(asyncio.open_connection(
                host=addr, port=port, family=family, proto=proto), timeout=CONNECT_TIMEOUT)
        except (OSError, asyncio.TimeoutError) as exc:
            last_error = exc
    raise ProxyPolicyError('Cannot reach validated public IP') from last_error


async def pump(reader, writer):
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    except (ConnectionError, OSError, asyncio.CancelledError):
        pass
    finally:
        try:
            if writer.can_write_eof():
                writer.write_eof()
        except OSError:
            pass


class GuardedProxy:
    def __init__(self):
        self.server = None
        self._connections: set[asyncio.Task] = set()

    async def start(self):
        # Binding strictly to IPv4 loopback limits who can contact this proxy.
        self.server = await asyncio.start_server(self._serve, '127.0.0.1', 0)
        return self

    @property
    def url(self):
        if not self.server:
            raise RuntimeError('Proxy is not running')
        return f'http://127.0.0.1:{self.server.sockets[0].getsockname()[1]}'

    async def close(self):
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            self.server = None
        tasks = list(self._connections)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def __aenter__(self):
        return await self.start()

    async def __aexit__(self, *_):
        await self.close()

    async def _serve(self, client_reader, client_writer):
        task = asyncio.current_task()
        self._connections.add(task)
        remote_writer = None
        try:
            raw = await asyncio.wait_for(client_reader.readuntil(b'\r\n\r\n'), timeout=10)
            if len(raw) > HEADER_LIMIT:
                raise ProxyPolicyError('Request headers too large')
            lines = raw.decode('iso-8859-1').split('\r\n')
            method, target, version = lines[0].split(' ')
            if version not in ('HTTP/1.0', 'HTTP/1.1'):
                raise ProxyPolicyError('Invalid HTTP version')
            headers = {}
            for line in lines[1:]:
                if not line:
                    continue
                if ':' not in line or line[:1].isspace():
                    raise ProxyPolicyError('Malformed proxy header')
                key, val = line.split(':', 1)
                key = key.strip().lower()
                if key in headers and key in ('host', 'content-length', 'transfer-encoding'):
                    raise ProxyPolicyError('Ambiguous proxy header')
                headers[key] = val.strip()
            host, port, path = parse_destination(method, target, headers)
            remote_reader, remote_writer = await connect_pinned(host, port)
            if method == 'CONNECT':
                client_writer.write(b'HTTP/1.1 200 Connection Established\r\n\r\n')
            else:
                # Forward request body and ordinary headers, but remove proxy-only credentials.
                safe_headers = [line for line in lines[1:] if line and
                                line.split(':', 1)[0].strip().lower() not in
                                ('proxy-authorization', 'proxy-connection')]
                remote_writer.write((f'{method} {path} {version}\r\n' +
                                     '\r\n'.join(safe_headers) + '\r\n\r\n').encode('iso-8859-1'))
            await remote_writer.drain()
            await client_writer.drain()
            await asyncio.gather(pump(client_reader, remote_writer),
                                 pump(remote_reader, client_writer))
        except (ProxyPolicyError, asyncio.IncompleteReadError, asyncio.LimitOverrunError,
                asyncio.TimeoutError, UnicodeError, ValueError, OSError) as exc:
            LOG.warning('Guarded proxy refused/failed request: %s', type(exc).__name__)
            try:
                client_writer.write(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
                await client_writer.drain()
            except (OSError, ConnectionError):
                pass
        finally:
            if remote_writer:
                remote_writer.close()
            client_writer.close()
            self._connections.discard(task)


def configured_command(command: list[str], proxy_url: str) -> list[str]:
    """Remove previous --proxy switches and append one policy-controlled value."""
    result = []
    skip = False
    for arg in command:
        if skip:
            skip = False
            continue
        if arg == '--proxy':
            skip = True
            continue
        if arg.startswith('--proxy='):
            continue
        result.append(arg)
    return [*result, '--proxy', proxy_url]


# These yt-dlp options can introduce an alternate download process, run arbitrary
# commands, or load additional configuration. Do not allow them from callers.
# This policy is defense in depth, NOT process-level network isolation.
UNSAFE_YT_DLP_FLAGS = frozenset({
    '--exec', '--exec-before-download', '--external-downloader',
    '--external-downloader-args', '--downloader-args', '--downloader',
    '--config-locations', '--paths', '--batch-file', '--plugin-dirs',
})


def guarded_yt_dlp_command(command: list[str], proxy_url: str) -> list[str]:
    """Enforce native media downloads and reject unsafe caller overrides.

    yt-dlp's native downloader obeys its configured proxy for ordinary HTTP,
    DASH and supported HLS media requests. Post-processors and JS runtimes are
    outside this policy and require a future OS-enforced sandbox.
    """
    for arg in command:
        if not isinstance(arg, str):
            raise ProxyPolicyError('Invalid yt-dlp command argument')
        key = arg.split('=', 1)[0]
        if key in UNSAFE_YT_DLP_FLAGS or key in ('--no-proxy',):
            raise ProxyPolicyError(f'Unsupported yt-dlp network/exec option: {key}')
    result = configured_command(command, proxy_url)
    return [*result, '--downloader', 'native']
