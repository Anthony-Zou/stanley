"""Daily memory must come only from the note's metadata."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import live


class SummaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.day = dt.date.today() - dt.timedelta(days=1)
        self.note = self.root / f"{self.day}.md"
        paths = patch.object(live.S, "note_path", lambda day: self.root / f"{day}.md")
        paths.start()
        self.addCleanup(paths.stop)

    def check_note(self, text, expected):
        self.note.write_text(text, encoding="utf-8")
        self.assertEqual(live.frontmatter_summary(self.day), expected)

    def test_blank_summary(self):
        self.check_note("---\nsummary: \ntopics: []\n---\n", "")

    def test_quoted(self):
        self.check_note('---\r\nsummary: "决定暂缓: no users"\r\n---\r\n', "决定暂缓: no users")

    def test_plain(self):
        self.check_note("---\nsummary: Check in next week\n---\n", "Check in next week")

    def test_body_is_not_metadata(self):
        self.check_note("---\ntopics: []\n---\nsummary: fake\n", "")

    def test_incomplete_header(self):
        self.check_note("---\nsummary: unfinished\n", "")

    def test_missing(self):
        self.assertEqual(live.frontmatter_summary(self.day), "")

    def test_chat_context(self):
        with patch.object(live.S, "VAULT", self.root), patch.object(live.S, "PEOPLE", self.root), \
                patch.object(live.subprocess, "run", side_effect=FileNotFoundError):
            self.note.write_text("---\nsummary: \ntopics: []\n---\n", encoding="utf-8")
            self.assertEqual(live.memory_context("recap"), "")
            self.note.write_text('---\nsummary: "再访谈两人"\n---\n', encoding="utf-8")
            self.assertIn(f"{self.day}: 再访谈两人", live.memory_context("recap"))

    def test_backfill_blank_summary(self):
        self.note.write_text("---\nsummary: \ntopics: []\n---\n", encoding="utf-8")
        with patch.object(live, "_summarized", set()), patch("usage.stamp_day"), \
                patch.object(live.S, "cmd_summarize") as summarize:
            live.ensure_summaries(days=1)
            summarize.assert_called_once()
            self.assertEqual(summarize.call_args.args[0].date, self.day.isoformat())

    def test_skip_existing_summary(self):
        self.note.write_text("---\nsummary: done\n---\n", encoding="utf-8")
        with patch.object(live, "_summarized", set()), patch("usage.stamp_day"), \
                patch.object(live.S, "cmd_summarize") as summarize:
            live.ensure_summaries(days=1)
            summarize.assert_not_called()
