"""P0 config regression gate; synthetic fixtures only.

Run: python3 -m unittest discover -s tests -p test_config_regressions.py
This gate is expected to fail on d1360d8 until strict validation is fixed.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from config import load


class StrictConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.filename = Path(self.tmp.name) / "config.json"
        self.base = {
            "storage_roots": ["/example-storage"],
            "protected_roots": ["/data"],
            "agent_home": "/example-home",
            "registry_dir": "/example-registry",
        }

    def parse(self, raw):
        self.filename.write_text(raw, encoding="utf-8")
        return load(self.filename)

    def test_valid_audit(self):
        self.assertEqual(self.parse(json.dumps(self.base)).missing_days, 7)

    def test_explicit_apply_rejected(self):
        with self.assertRaises(ValueError):
            self.parse(json.dumps(self.base | {"mode": "apply"}))

    def test_double_slash_root_rejected(self):
        for key, value in (
            ("storage_roots", ["//"]),
            ("agent_home", "//"),
            ("registry_dir", "//"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.parse(json.dumps(self.base | {key: value}))

    def test_duplicate_keys_rejected(self):
        prefix = json.dumps(self.base)[:-1]
        for suffix in (
            ',"mode":"apply","mode":"audit"}',
            ',"storage_roots":["/other-storage"]}',
        ):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                self.parse(prefix + suffix)


if __name__ == "__main__":
    unittest.main()
