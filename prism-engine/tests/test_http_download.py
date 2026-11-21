"""Loopback HTTP server integration tests. No Internet or browser needed."""
from __future__ import annotations
import hashlib
import json
import re
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.http_download import (DownloadCancelled, download_file, _segments)

DATA=(bytes(range(256))*12288)  # 3 MiB; triggers multiple ranged parts

class Handler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    ranges=True
    etag='"test-v1"'
    received=[]
    def log_message(self,*a): pass
    def do_GET(self):
        rng=self.headers.get("Range")
        self.__class__.received.append(rng)
        if self.__class__.ranges and rng:
            m=re.fullmatch(r"bytes=(\d+)-(\d+)",rng)
            if not m:
                self.send_error(416);return
            start,end=map(int,m.groups())
            if end>=len(DATA):
                self.send_error(416);return
            payload=DATA[start:end+1]
            self.send_response(206)
            self.send_header("Content-Range",f"bytes {start}-{end}/{len(DATA)}")
        else:
            payload=DATA
            self.send_response(200)
        self.send_header("ETag",self.__class__.etag)
        self.send_header("Accept-Ranges","bytes" if self.__class__.ranges else "none")
        self.send_header("Content-Type","application/octet-stream")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

class HttpDownloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.worker=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.worker.start()
        cls.url=f"http://127.0.0.1:{cls.server.server_port}/payload.bin"
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join(timeout=3)
    def setUp(self):
        Handler.ranges=True
        Handler.etag='"test-v1"'
        Handler.received=[]
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.target=Path(self.temp.name)/"payload.bin"
    def transfer(self,**kwargs):
        return download_file(self.url,self.target,user_confirmed=True,
            allow_private=True,**kwargs)
    def test_parallel_range_sha256_and_exact_bytes(self):
        wanted=hashlib.sha256(DATA).hexdigest()
        outcome=self.transfer(connections=8,expected_sha256=wanted)
        self.assertTrue(outcome["success"])
        self.assertEqual(outcome["sha256"],wanted)
        self.assertEqual(self.target.read_bytes(),DATA)
        # The 3-MiB source must yield multiple validated range requests.
        self.assertGreaterEqual(sum(h is not None for h in Handler.received),3)
    def test_server_without_range_falls_back_to_single_connection(self):
        Handler.ranges=False
        outcome=self.transfer(connections=8)
        self.assertEqual(outcome["bytes_received"],len(DATA))
        self.assertEqual(self.target.read_bytes(),DATA)
        self.assertIn(None,Handler.received)
    def test_explicit_user_consent_and_file_integrity(self):
        with self.assertRaisesRegex(ValueError,"onayı"):
            download_file(self.url,self.target,allow_private=True)
        with self.assertRaisesRegex(ValueError,"SHA-256"):
            self.transfer(connections=2,expected_sha256="0"*64)
        self.assertFalse(self.target.exists())
        self.assertTrue(self.target.with_name(self.target.name+".kapcatch.part").exists())
    def test_recovery_skips_validated_completed_range(self):
        sections=_segments(len(DATA),3)
        partial=self.target.with_name(self.target.name+".kapcatch.part")
        state=self.target.with_name(self.target.name+".kapcatch.resume.json")
        with partial.open("wb") as f:
            f.write(DATA[:sections[0][1]+1])
            f.truncate(len(DATA))
        state.write_text(json.dumps({
            "url":self.url,"size":len(DATA),"etag":Handler.etag,
            "last_modified":None,"segments":[list(x) for x in sections],
            "completed":[0],
            "segment_sha256":{"0":hashlib.sha256(DATA[:sections[0][1]+1]).hexdigest()},
        }),encoding="utf-8")
        result=self.transfer(connections=3)
        self.assertEqual(result["resumed_bytes"],sections[0][1]+1)
        self.assertEqual(self.target.read_bytes(),DATA)
        self.assertNotIn(f"bytes={sections[0][0]}-{sections[0][1]}",Handler.received)
    def test_corrupt_completed_range_is_refetched_even_with_same_etag(self):
        sections=_segments(len(DATA),3)
        partial=self.target.with_name(self.target.name+".kapcatch.part")
        state=self.target.with_name(self.target.name+".kapcatch.resume.json")
        segment=DATA[:sections[0][1]+1]
        with partial.open("wb") as f:
            f.write(b"Q"*len(segment))
            f.truncate(len(DATA))
        state.write_text(json.dumps({
            "url":self.url,"size":len(DATA),"etag":Handler.etag,
            "last_modified":None,"segments":[list(x) for x in sections],
            "completed":[0],
            "segment_sha256":{"0":hashlib.sha256(segment).hexdigest()},
        }),encoding="utf-8")
        outcome=self.transfer(connections=3)
        self.assertEqual(outcome["resumed_bytes"],0)
        self.assertEqual(self.target.read_bytes(),DATA)
        self.assertIn(f"bytes={sections[0][0]}-{sections[0][1]}",Handler.received)

    def test_unverified_legacy_checkpoint_is_not_trusted(self):
        sections=_segments(len(DATA),3)
        partial=self.target.with_name(self.target.name+".kapcatch.part")
        state=self.target.with_name(self.target.name+".kapcatch.resume.json")
        with partial.open("wb") as f:
            f.write(b"Q"*(sections[0][1]+1))
            f.truncate(len(DATA))
        state.write_text(json.dumps({
            "url":self.url,"size":len(DATA),"etag":Handler.etag,
            "last_modified":None,"segments":[list(x) for x in sections],
            "completed":[0],
        }),encoding="utf-8")
        outcome=self.transfer(connections=3)
        self.assertEqual(outcome["resumed_bytes"],0)
        self.assertEqual(self.target.read_bytes(),DATA)

    def test_weak_etag_is_not_trusted_for_byte_resume(self):
        Handler.etag='W/"unstable-v1"'
        sections=_segments(len(DATA),3)
        partial=self.target.with_name(self.target.name+".kapcatch.part")
        state=self.target.with_name(self.target.name+".kapcatch.resume.json")
        with partial.open("wb") as f:
            f.write(DATA[:sections[0][1]+1])
            f.truncate(len(DATA))
        state.write_text(json.dumps({
            "url":self.url,"size":len(DATA),"etag":Handler.etag,
            "last_modified":None,"segments":[list(x) for x in sections],
            "completed":[0],
            "segment_sha256":{"0":hashlib.sha256(DATA[:sections[0][1]+1]).hexdigest()},
        }),encoding="utf-8")
        result=self.transfer(connections=3)
        self.assertEqual(result["resumed_bytes"],0)
        self.assertEqual(self.target.read_bytes(),DATA)

    def test_changed_etag_restarts_range_instead_of_reusing(self):
        sections=_segments(len(DATA),3)
        partial=self.target.with_name(self.target.name+".kapcatch.part")
        state=self.target.with_name(self.target.name+".kapcatch.resume.json")
        partial.write_bytes(b"x"*len(DATA))
        state.write_text(json.dumps({
            "url":self.url,"size":len(DATA),"etag":'"obsolete"',
            "last_modified":None,"segments":[list(x) for x in sections],
            "completed":[0],
        }),encoding="utf-8")
        result=self.transfer(connections=3)
        self.assertEqual(result["resumed_bytes"],0)
        self.assertEqual(self.target.read_bytes(),DATA)
    def test_symlinked_partial_or_checkpoint_is_rejected(self):
        from unittest.mock import patch
        for suffix in (".kapcatch.part", ".kapcatch.resume.json"):
            with self.subTest(suffix=suffix):
                sidecar=self.target.with_name(self.target.name+suffix)
                other=Path(self.temp.name)/("outside"+suffix)
                other.write_bytes(b"must be preserved")
                try:
                    sidecar.symlink_to(other)
                except (OSError, NotImplementedError):
                    self.skipTest("OS does not permit creating file symlinks")
                with patch('core.http_download.validate_public_url',return_value=self.url):
                    with self.assertRaisesRegex(ValueError,"sembolik bağlantı"):
                        self.transfer(connections=1)
                self.assertEqual(other.read_bytes(),b"must be preserved")
                sidecar.unlink()

    def test_private_network_rejected_by_default(self):
        # Loopback must be rejected regardless of the ephemeral local test port.
        with self.assertRaisesRegex(ValueError,"özel|yerel|Yerel|Özel"):
            download_file(self.url,self.target,user_confirmed=True)

    def test_public_host_nonstandard_port_still_rejected(self):
        from unittest.mock import patch
        from core.http_download import validate_public_url
        with patch("core.http_download.socket.getaddrinfo") as dns:
            with self.assertRaisesRegex(ValueError, "Standart olmayan ağ portu"):
                validate_public_url("https://example.com:65530/archive.zip")
            dns.assert_not_called()

    def test_private_ip_does_not_require_dns_resolution(self):
        from unittest.mock import patch
        from core.http_download import validate_public_url
        with patch("core.http_download.socket.getaddrinfo") as dns:
            for url in ("http://127.0.0.1:49200/file",
                        "https://10.0.0.2:8443/file",
                        "https://192.168.1.9/file"):
                with self.subTest(url=url), self.assertRaisesRegex(ValueError, "Özel/yerel"):
                    validate_public_url(url)
            dns.assert_not_called()

if __name__=="__main__":unittest.main()
