"""Synthetic two-stage reflection against the local ledger."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import decisions as ledger


class ReflectionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.form = dict(topic="Pilot", choice="Extend trial", reason="More visits",
                         quote="Visits rose.", state="chosen")
        first = ledger.confirm(self.root, ledger.draft(self.root, self.form))
        self.key = first["id"]
        self.path = self.root / "Decisions" / f"Decision-{self.key}.md"

    def update(self):
        form = dict(self.form, id=self.key, version=1, reason="Sales fell", state="closed")
        ledger.confirm(self.root, ledger.draft(self.root, form))

    def test_preview_does_not_reveal_later_changes(self):
        before = ledger.begin_review(self.root, self.key)
        self.update()
        self.assertEqual(before, ledger.begin_review(self.root, self.key))
        self.assertEqual(before["original"]["quote"], "Visits rose.")
        self.assertNotIn("receipt", repr(before))
        self.assertNotIn("Sales fell", repr(before))

    def test_reflection_is_read_only_and_separate(self):
        self.update()
        saved = self.path.read_bytes()
        preview = ledger.begin_review(self.root, self.key)
        result = ledger.finish_review(self.root, self.key, preview, "Conversion", "Seasonality")
        self.assertEqual(result["original"]["reason"], "More visits")
        self.assertEqual(result["reflection"]["alternative"], "Seasonality")
        self.assertEqual(result["later_revisions"][0]["reason"], "Sales fell")
        self.assertNotIn("receipt", repr(result))
        self.assertEqual(saved, self.path.read_bytes())

    def test_incomplete_answers_do_not_open_the_ledger(self):
        with patch.object(ledger, "history") as read:
            for pair in [(" ", "Valid"), ("Valid", None), ("Valid", "x" * 1201)]:
                with self.assertRaises(ValueError):
                    ledger.finish_review(self.root, self.key, {}, *pair)
            read.assert_not_called()

    def test_modified_preview_or_wrong_decision_is_rejected(self):
        preview = ledger.begin_review(self.root, self.key)
        other = ledger.confirm(self.root, ledger.draft(self.root, self.form))
        with self.assertRaises(ledger.Conflict):
            ledger.finish_review(self.root, other["id"], preview, "A", "B")
        preview["original"]["reason"] = "Rewritten"
        with self.assertRaises(ledger.Conflict):
            ledger.finish_review(self.root, self.key, preview, "A", "B")

    def test_no_later_revision_does_not_imply_an_outcome(self):
        preview = ledger.begin_review(self.root, self.key)
        result = ledger.finish_review(self.root, self.key, preview, "A", "B")
        self.assertEqual(result["later_revisions"], [])
        with self.assertRaises(ValueError):
            ledger.begin_review(self.root, "0" * 32)
