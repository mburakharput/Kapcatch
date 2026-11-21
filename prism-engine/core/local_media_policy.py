"""Fail-closed network policy for Kapcatch-owned local FFmpeg conversions.

This is a protocol restriction, not a Windows process sandbox. yt-dlp may
spawn its own FFmpeg instance; an OS egress policy remains necessary.
"""
from __future__ import annotations

import re
from typing import Sequence

# Keep pipe for progress and ordinary stdio, file for local disk media.
SAFE_PROTOCOLS = 'file,pipe'
_NETWORK_SCHEME = re.compile(r'(?i)(?:^|[|,\s])(?:https?|rtmps?|rtsp|srt|tcp|udp|ftp|tls|crypto|concat|subfile|data):')
_FORBIDDEN_SWITCHES = frozenset({'-protocol_whitelist', '-protocol_blacklist',
                                 '-filter_complex_script', '-i_protocol_opts',
                                 '-safe', '-fprotocol_whitelist'})


def local_ffmpeg_args(args: Sequence[str]) -> list[str]:
    """Add FFmpeg protocol restrictions and reject bypass/URL arguments."""
    if not args or not all(isinstance(arg, str) for arg in args):
        raise ValueError('FFmpeg arguments must be nonempty strings')
    for arg in args:
        if not arg or '\x00' in arg or '\n' in arg or '\r' in arg:
            raise ValueError('Invalid FFmpeg argument')
        key = arg.split('=', 1)[0].lower()
        if key in _FORBIDDEN_SWITCHES or key.startswith(('-protocol_whitelist:', '-protocol_blacklist:')):
            raise ValueError('Overriding the FFmpeg protocol guard is forbidden')
        if _NETWORK_SCHEME.search(arg) or arg.lower().startswith(('http:', 'https:', 'rtsp:', 'rtmp:',
                                                                    'ftp:', 'tcp:', 'udp:', 'concat:',
                                                                    'subfile:', 'data:', 'crypto:')):
            raise ValueError('FFmpeg network or nested protocol is forbidden')
    # Global protocol options are passed before the first input. For FFmpeg
    # nested demuxers the whitelist remains in effect when they open sub-files.
    return ['-protocol_whitelist', SAFE_PROTOCOLS, *args]
