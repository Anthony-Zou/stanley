import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import retrieval as R


class Retrieval(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "Reading").mkdir()
        (self.root / "Reading/Stanley.md").write_text("sample", encoding="utf8")

    def test_errors_and_fallback(self):
        for error, expected in [(FileNotFoundError(), "missing"),
                                (subprocess.TimeoutExpired("qmd", 1), "timeout"),
                                (subprocess.CalledProcessError(1, "qmd"), "error")]:
            with self.subTest(expected=expected), patch.object(R, "call", side_effect=error):
                status, lines = R.search(self.root, "Stanley")
                self.assertEqual(status, expected)
                self.assertEqual(lines, ["- Reading/Stanley.md (title only)"])

    def test_wrong_root(self):
        with patch.object(R, "call", return_value="  Path: /outside") as call:
            self.assertEqual(R.search(self.root, "unrelated"), ("wrong-root", []))
            self.assertEqual(call.call_count, 1)

    def lookup(self, data):
        with patch.object(R, "call", side_effect=["Path: " + str(self.root), data]):
            return R.search(self.root, "keyword")

    def test_invalid(self):
        for value in ["", "no", "{}", "[null]"]:
            self.assertEqual(self.lookup(value), ("invalid", []))

    def test_no_results(self):
        self.assertEqual(self.lookup("[]"), ("empty", []))

    def test_scope(self):
        (self.root / "outside.md").symlink_to(self.root.parent / "absent.md")
        paths = ["qmd://other/Reading/Stanley.md", "qmd://vault/../secret.md",
                 "qmd://vault/outside.md", "qmd://vault/deleted.md"]
        data = [{"file": path, "snippet": "private"} for path in paths]
        data.append({"file": "qmd://vault/Reading/Stanley.md?index=stanley-demo", "snippet": "public"})
        self.assertEqual(self.lookup(json.dumps(data)), ("hit", ["- Reading/Stanley.md: public"]))

    def test_fallback_chinese(self):
        (self.root / "Reading/复盘.md").write_text("sample")
        with patch.object(R, "call", side_effect=FileNotFoundError):
            self.assertEqual(R.search(self.root, "下次复盘是什么时候")[1],
                             ["- Reading/复盘.md (title only)"])

    def test_raw_decision_history_not_used_as_chat_evidence(self):
        folder = self.root / "Decisions"
        folder.mkdir()
        (folder / "Choice.md").write_text("old proposal")
        data = [{"file": "qmd://vault/Decisions/Choice.md", "snippet": "old proposal"}]
        self.assertEqual(self.lookup(json.dumps(data)), ("empty", []))
        self.assertEqual(R.titles(self.root, "Choice"), [])
