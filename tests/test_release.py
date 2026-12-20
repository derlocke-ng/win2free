import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/notepad-plus-plus"
spec = importlib.util.spec_from_file_location("check_release", EXAMPLE / "check_release.py")
checker = importlib.util.module_from_spec(spec)
with patch.object(sys, "path", [str(EXAMPLE), *sys.path]):
    spec.loader.exec_module(checker)


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        asset = "npp.8.9.9.1.portable.x64.zip"
        self.data = {"tag_name": "v8.9.9.1", "assets": [
            {"name": asset, "digest": "sha256:" + checker.SHA256["8.9.9.1"]},
            {"name": asset + ".sig"}]}

    def test_new_release_needs_review(self):
        self.assertTrue(checker.assess(self.data, "8.9.9")["review_required"])
        self.assertFalse(checker.assess(self.data, "8.9.9.1")["review_required"])

    def test_replaced_asset_or_missing_signature(self):
        self.data["assets"][0]["digest"] = "sha256:" + "a" * 64
        with self.assertRaisesRegex(ValueError, "pinned"):
            checker.assess(self.data, "8.9.9.1")
        self.data["assets"].pop()
        with self.assertRaisesRegex(ValueError, "signature"):
            checker.assess(self.data, "8.9.9.1")
