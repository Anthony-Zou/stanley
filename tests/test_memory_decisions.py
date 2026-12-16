"""Exercise the real request handler without a listener or the user's vault."""
import io
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import decisions as D
import server


class Decisions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.payload = dict(topic="银行连接器", choice="先搁置", state="deferred",
                            reason="还没访谈", revisit="两次访谈后", quote="再等等")
        self.vault = patch.object(server.S, "VAULT", self.root)
        self.vault.start()
        self.addCleanup(self.vault.stop)

    def request(self, route, data, expected=200, origin="http://localhost:7788", remote=False):
        handler = object.__new__(server.H)
        handler.client_address = ("127.0.0.1", 4000)
        handler.remote = remote
        handler.path = "/api/decisions/" + route
        raw = json.dumps(data).encode()
        handler.rfile = io.BytesIO(raw)
        handler.headers = {"Host": "localhost:7788", "Origin": origin, "Content-Type": "application/json",
                           "Content-Length": str(len(raw))}
        captured = []
        handler._json = lambda obj, code=200: captured.append((code, obj))
        with patch.object(server, "PASSWORD", ""):
            handler.do_POST()
        self.assertEqual(captured[0][0], expected, captured)
        return captured[0][1]

    def test_preview_cancel_and_explicit_confirm(self):
        draft = self.request("draft", self.payload)
        self.assertEqual(self.request("list", {})["items"], [])
        self.assertEqual(list(self.root.iterdir()), [])
        self.request("confirm", draft, 400)
        self.assertFalse((self.root / "Decisions").exists())
        first = self.request("confirm", dict(draft, confirmed=True))
        self.assertEqual(first["version"], 1)
        self.assertEqual(first, self.request("confirm", dict(draft, confirmed=True)))
        self.assertEqual(len(list(self.root.rglob("*.md"))), 1)
        self.assertEqual(self.request("list", {})["items"], [first])
        self.assertEqual(self.request("history", {"id": first["id"]})["items"], [first])

    def test_stale_and_history(self):
        first = D.confirm(self.root, D.draft(self.root, self.payload))
        revision = dict(self.payload, id=first["id"], version=1, reason="有客户愿意试用",
                        choice="做原型", state="chosen")
        a = D.draft(self.root, revision)
        b = D.draft(self.root, dict(revision, choice="再调查"))
        second = D.confirm(self.root, a)
        self.request("confirm", dict(b, confirmed=True), 409)
        self.assertEqual(D.history(self.root, first["id"]), [first, second])
        self.assertEqual(D.current(self.root), [second])
        self.assertEqual(second["version"], 2)
        self.assertEqual(len(list(self.root.rglob("*.md"))), 1)

    def test_no_write_on_tampered_preview(self):
        preview = D.draft(self.root, self.payload)
        preview["card"]["choice"] = "改判"
        self.request("confirm", dict(preview, confirmed=True), 400)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_validation(self):
        for change in ({"topic": "  "}, {"state": "draft"}, {"version": True},
                       {"id": "../X"}, {"reason": None}, {"choice": "a\n## forged"}):
            self.request("draft", dict(self.payload, **change), 400)
        self.request("draft", self.payload, 403, origin="https://example.org")
        self.request("list", {}, 404, remote=True)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_concurrent_retry(self):
        draft = D.draft(self.root, self.payload)
        with ThreadPoolExecutor(max_workers=4) as pool:
            result = list(pool.map(lambda _: D.confirm(self.root, draft), range(4)))
        self.assertEqual(D.history(self.root, result[0]["id"]), [result[0]])
        self.assertTrue(all(item == result[0] for item in result))

    def test_manual_edit_is_preserved(self):
        first = D.confirm(self.root, D.draft(self.root, self.payload))
        edit = D.draft(self.root, dict(self.payload, id=first["id"], version=1))
        path, = self.root.rglob("*.md")
        path.write_text(path.read_text() + "Additional notes\n")
        self.request("confirm", dict(edit, confirmed=True), 409)
        self.assertTrue(path.read_text().endswith("Additional notes\n"))

    def test_expired_preview(self):
        draft = D.draft(self.root, self.payload)
        with patch.object(D.time, "time", return_value=draft["card"]["expires"]):
            self.request("confirm", dict(draft, confirmed=True), 409)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_atomic_write_failure(self):
        first = D.confirm(self.root, D.draft(self.root, self.payload))
        edit = D.draft(self.root, dict(self.payload, id=first["id"], version=1))
        with patch.object(D.os, "replace", side_effect=OSError("disk full")):
            self.request("confirm", dict(edit, confirmed=True), 500)
        self.assertEqual(D.history(self.root, first["id"]), [first])
        self.assertEqual(len([f for f in (self.root / "Decisions").iterdir() if f.name != ".stanley-decisions.lock"]), 1)

    def test_recall_after_restart_and_topic_change(self):
        first = D.confirm(self.root, D.draft(self.root, self.payload))
        edit = dict(self.payload, id=first["id"], version=1, topic="Bank Connector",
                    choice="Start the pilot", reason="Two interviews", state="chosen")
        latest = D.confirm(self.root, D.draft(self.root, edit))
        with patch.object(D, "KEY", b"another-process"):
            for query in ("上次为什么搁置银行连接器？", "What did we decide about BANK connector?", "connector"):
                result = self.request("recall", {"query": query})
                self.assertEqual(result["status"], "found")
                self.assertEqual(result["card"], latest)
                self.assertEqual(result["source"], f"Decisions/Decision-{first['id']}.md")
        self.assertEqual(len(D.history(self.root, first["id"])), 2)

    def test_recall_never_guesses(self):
        D.draft(self.root, self.payload)
        self.assertEqual(self.request("recall", {"query":"银行连接器"})["status"], "missing")
        for topic in ("银行连接器", "银行连接器定价"):
            D.confirm(self.root, D.draft(self.root, dict(self.payload, topic=topic)))
        result = self.request("recall", {"query":"银行连接器"})
        self.assertEqual(result["status"], "choose")
        self.assertEqual(len(result["options"]), 2)
        self.assertNotIn("reason", result["options"][0])
        selected = self.request("recall", {"query":"银行连接器","id":result["options"][0]["id"]})
        self.assertEqual(selected["card"]["topic"], result["options"][0]["topic"])
        self.assertEqual(self.request("recall", {"query":"昨天讨论的咖啡店"})["status"], "missing")
        self.request("recall", {"query":" "}, 400)
        self.request("recall", {"query":"银行"}, 404, remote=True)

    def test_recall_excludes_corrupt_and_removed_notes(self):
        a = D.confirm(self.root, D.draft(self.root, self.payload))
        b = D.confirm(self.root, D.draft(self.root, dict(self.payload, topic="Office lease")))
        D._path(self.root, a["id"]).write_text("user edits")
        result = self.request("recall", {"query":"Office lease"})
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["card"], b)
        D._path(self.root, b["id"]).unlink()
        self.assertEqual(self.request("recall", {"query":"Office lease"})["status"], "missing")

    def test_review_date_roundtrip_and_legacy_history(self):
        first = D.confirm(self.root, D.draft(self.root, self.payload))
        self.assertNotIn("review_on", first)
        path = D._path(self.root, first["id"])
        before = path.read_bytes()
        proposal = dict(self.payload, id=first["id"], version=1, review_on="2028-02-29")
        draft = self.request("draft", proposal)
        self.assertEqual(path.read_bytes(), before)
        second = self.request("confirm", dict(draft, confirmed=True))
        self.assertEqual(second["review_on"], "2028-02-29")
        self.assertIn("- Review on: 2028-02-29", path.read_text())
        self.assertEqual(D.history(self.root, first["id"]), [first, second])
        self.assertEqual(self.request("list", {})["changed"], [])
        third = D.confirm(self.root, D.draft(self.root, dict(proposal, version=2,
                          state="chosen", choice="试用", review_on="")))
        self.assertNotIn("review_on", third)
        self.assertEqual(self.request("list", {})["changed"], [first["id"]])

    def test_invalid_dates_and_closed_review(self):
        for date in ("2027-02-29", "20271212", "next week", 123, None):
            self.request("draft", dict(self.payload, review_on=date), 400)
        self.request("draft", dict(self.payload, state="closed", review_on="2027-01-02"), 400)
        self.assertEqual(list(self.root.iterdir()), [])
