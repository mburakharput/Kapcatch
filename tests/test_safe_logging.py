"""Ensure signed URLs, cookies and tokens never appear in recorded errors."""
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"prism-engine"))
from core.safe_logging import redact_diagnostics

class SafeLoggingTests(unittest.TestCase):
    def test_signed_media_query_hidden(self):
        raw="ERROR opening https://cdn.example.org/protected/secret.mp4?token=ABC123&sig=DEF"
        safe=redact_diagnostics(raw)
        self.assertIn("ERROR opening",safe)
        self.assertIn("cdn.example.org",safe)
        for secret in ("ABC123","secret.mp4","DEF","token="):
            self.assertNotIn(secret,safe)
    def test_auth_headers_hidden(self):
        result=redact_diagnostics("Authorization: BearerABC Cookie=supersecret X-Prism-Token: key123")
        for secret in ("BearerABC","supersecret","key123"):
            self.assertNotIn(secret,result)

if __name__=="__main__":unittest.main()
