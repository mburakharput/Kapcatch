"""Offline SSRF proxy policy and yt-dlp integration checks."""
import asyncio
import socket
import unittest
from unittest.mock import patch, AsyncMock

from core.ssrf_proxy import (GuardedProxy, ProxyPolicyError, check_host,
                             connect_pinned, configured_command, guarded_yt_dlp_command, parse_destination)
from core.process_manager import ProcessManager


class GuardPolicyTests(unittest.TestCase):
    def test_rejects_local_private_reserved_and_ambiguous_hosts(self):
        for host in ('localhost', 'sub.localhost', '127.0.0.1', '10.0.0.1',
                     '192.168.1.1', '169.254.169.254', '::1', 'fc00::1',
                     'fe80::1', '0.0.0.0', '2130706433', '127.1', '0x7f000001'):
            with self.subTest(host=host), self.assertRaises(ProxyPolicyError):
                check_host(host, 443)

    def test_public_hosts_only_standard_ports(self):
        self.assertEqual(check_host('example.com', 443), 'example.com')
        self.assertEqual(check_host('8.8.8.8', 443), '8.8.8.8')
        with self.assertRaises(ProxyPolicyError):
            check_host('example.com', 8000)

    def test_http_authority_and_connect_policy(self):
        self.assertEqual(parse_destination('CONNECT', 'example.org:443', {})[:2],
                         ('example.org', 443))
        self.assertEqual(parse_destination('GET', 'http://example.org/x?a=1',
                                           {'host': 'example.org'})[2], '/x?a=1')
        for method, target, headers in (
            ('CONNECT', '127.0.0.1:443', {}),
            ('CONNECT', 'example.org:8080', {}),
            ('GET', 'http://169.254.169.254/latest', {'host': '169.254.169.254'}),
            ('GET', 'http://example.org/', {'host': 'localhost'}),
            ('GET', 'file:///etc/passwd', {'host': 'example.org'}),
        ):
            with self.subTest(target=target), self.assertRaises(ProxyPolicyError):
                parse_destination(method, target, headers)

    def test_yt_dlp_forces_native_downloader(self):
        args = guarded_yt_dlp_command(['yt-dlp', '--ignore-config', '--proxy', '',
                                      '--format', 'best'], 'http://127.0.0.1:1234')
        self.assertEqual(args[-2:], ['--downloader', 'native'])
        self.assertEqual(args.count('--proxy'), 1)

    def test_yt_dlp_rejects_external_commands_and_downloaders(self):
        for hostile in ('--exec', '--exec=cmd', '--downloader', '--downloader=ffmpeg',
                        '--external-downloader', '--downloader-args', '--plugin-dirs',
                        '--config-locations', '--batch-file'):
            with self.subTest(hostile=hostile), self.assertRaises(ProxyPolicyError):
                guarded_yt_dlp_command(['yt-dlp', hostile], 'http://127.0.0.1:1234')

    def test_proxy_args_cannot_be_overridden(self):
        args = configured_command(['yt-dlp', '--proxy', '', '--proxy=http://bad',
                                   '--no-playlist'], 'http://127.0.0.1:1234')
        self.assertEqual(args.count('--proxy'), 1)
        self.assertEqual(args[-1], 'http://127.0.0.1:1234')
        self.assertNotIn('http://bad', args)


class GuardProxyAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_rebind_to_private_is_blocked_before_socket(self):
        loop = asyncio.get_running_loop()
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('192.168.1.3', 443))]
        with patch.object(loop, 'getaddrinfo', new=AsyncMock(return_value=records)), \
             patch('core.ssrf_proxy.asyncio.open_connection', new=AsyncMock()) as connection:
            with self.assertRaises(ProxyPolicyError):
                await connect_pinned('safe.example', 443)
            connection.assert_not_awaited()

    async def test_public_ip_is_pinned_not_resolved_again(self):
        loop = asyncio.get_running_loop()
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        with patch.object(loop, 'getaddrinfo', new=AsyncMock(return_value=records)), \
             patch('core.ssrf_proxy.asyncio.open_connection', new=AsyncMock(return_value=('r','w'))) as connection:
            self.assertEqual(await connect_pinned('safe.example', 443), ('r','w'))
            self.assertEqual(connection.await_args.kwargs['host'], '8.8.8.8')

    async def test_local_proxy_rejects_private_connect_without_outbound(self):
        async with GuardedProxy() as proxy:
            reader, writer = await asyncio.open_connection('127.0.0.1',
                int(proxy.url.rsplit(':', 1)[-1]))
            writer.write(b'CONNECT 127.0.0.1:443 HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n')
            await writer.drain()
            response = await asyncio.wait_for(reader.read(256), timeout=2)
            self.assertIn(b'403 Forbidden', response)
            writer.close()
            await writer.wait_closed()

    async def test_metadata_and_download_commands_set_guard_proxy(self):
        manager = ProcessManager()
        seen = []
        class FakeProc:
            returncode = 1
            async def communicate(self): return b'', b'simulated failure'
        async def fake_spawn(*args, **kwargs):
            seen.append(list(args))
            return FakeProc()
        with patch('core.process_manager.asyncio.create_subprocess_exec', side_effect=fake_spawn):
            await manager._extract_formats(['yt-dlp', '--proxy', ''], 'https://example.org')
            await manager.run_yt_dlp('https://example.org', 'best', 'output',
                                     extra_args=['--proxy', 'http://unsafe.invalid'])
        self.assertEqual(len(seen), 2)
        for cmd in seen:
            self.assertEqual(cmd.count('--proxy'), 1)
            self.assertTrue(cmd[cmd.index('--proxy') + 1].startswith('http://127.0.0.1:'))
            self.assertNotIn('http://unsafe.invalid', cmd)
            self.assertIn('--downloader', cmd)
            self.assertEqual(cmd[cmd.index('--downloader') + 1], 'native')



class ChildProcessCoverageTests(unittest.TestCase):
    def test_ffmpeg_is_explicitly_local_only(self):
        from core.local_media_policy import local_ffmpeg_args
        self.assertEqual(local_ffmpeg_args(['-i', 'video.mp4', 'out.mp4'])[:2],
                         ['-protocol_whitelist', 'file,pipe'])
        for hostile in (
            ['-i', 'http://127.0.0.1/private', 'out.mp4'],
            ['-i', 'concat:http://example.org/a|http://example.org/b', 'out.mp4'],
            ['-protocol_whitelist', 'file,http,tcp', '-i', 'video.mp4', 'out.mp4'],
            ['-protocol_whitelist=file,http', '-i', 'video.mp4', 'out.mp4'],
            ['-i', 'video.mp4', 'udp://127.0.0.1:9000'],
        ):
            with self.subTest(hostile=hostile), self.assertRaises(ValueError):
                local_ffmpeg_args(hostile)


class ChildProcessCoverageAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_gallery_dl_uses_guard_and_cannot_override_proxy(self):
        manager = ProcessManager()
        seen = []
        class FakeProc:
            returncode = 1
            async def communicate(self): return b'', b'expected offline failure'
        async def fake_spawn(*args, **kwargs):
            seen.append(list(args))
            return FakeProc()
        with patch('core.process_manager.asyncio.create_subprocess_exec', side_effect=fake_spawn):
            await manager.run_gallery_dl('https://example.org/post', '/tmp/kapcatch-gallery-guard-test',
                                         extra_args=['--proxy=http://unsafe.invalid'])
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].count('--proxy'), 1)
        self.assertTrue(seen[0][seen[0].index('--proxy') + 1].startswith('http://127.0.0.1:'))
        self.assertNotIn('--proxy=http://unsafe.invalid', seen[0])

    async def test_ffmpeg_network_input_fails_before_process_start(self):
        manager = ProcessManager()
        with patch('core.process_manager.asyncio.create_subprocess_exec', new=AsyncMock()) as spawn:
            result = await manager.run_ffmpeg(['-i', 'http://169.254.169.254/latest', 'out.mp4'])
            self.assertFalse(result['success'])
            spawn.assert_not_awaited()

    async def test_ffmpeg_local_invocation_has_restricted_protocols(self):
        manager = ProcessManager()
        captured = []
        class FakeProc:
            returncode = 1
            async def communicate(self): return b'', b'expected offline failure'
        async def fake_spawn(*args, **kwargs):
            captured.append(list(args))
            return FakeProc()
        with patch('core.process_manager.asyncio.create_subprocess_exec', side_effect=fake_spawn):
            await manager.run_ffmpeg(['-i', 'video.mp4', 'out.mp4'])
        self.assertEqual(len(captured), 1)
        self.assertIn('-protocol_whitelist', captured[0])
        self.assertEqual(captured[0][captured[0].index('-protocol_whitelist') + 1], 'file,pipe')


if __name__ == '__main__':
    unittest.main()
