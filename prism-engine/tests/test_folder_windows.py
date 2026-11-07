"""Real Windows folder integration: run outside restricted runners if access is denied."""
import tempfile
import unittest
from folder_policy import validate_folder

class WindowsFolderTests(unittest.TestCase):
    def test_real_writable_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(validate_folder(folder))
