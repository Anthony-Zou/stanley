#!/usr/bin/env python3
"""The code writes what the spec says (docs/spec/v0.1/).

Runs the real reading loop (read aloud → panel → Sort my day → one-pager → practice → persona memory)
against a temporary vault with a fake LLM, then checks the vault with tools/check_vault.py and checks that
every plugin hook event fired with a valid payload. No models, network or audio needed.

  python3 tests/test_vault_format.py                      # run the test
  python3 tests/test_vault_format.py --write-example DIR  # (re)generate the example vault in the spec
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REPORT = """Agentic Payments in Southeast Asia, 2026 (an example report written for the Stanley spec)

1. Summary
AI agents are starting to make purchases on behalf of consumers. Card networks and wallets are adding
"agent tokens": payment credentials that are bound to one agent, one merchant and a spending limit.

2. What changes for merchants
Merchants must decide whether to accept agent-initiated checkouts. Early pilots show lower cart
abandonment but new disputes: the consumer says "my agent bought the wrong thing".

3. What changes for banks
Issuers need to show the consumer which agent spent what, and let them revoke an agent in one tap.
"""

EVENTS = ["reading.started", "source.imported", "take.added", "panel.logged", "spoken-notes.written",
          "onepager.written", "day-summary.written", "practice.card"]


def build(vault: Path, hooks: Path | None = None) -> None:
    """Run the loop in a child process, so STANLEY_VAULT_DIR is read fresh."""
    with tempfile.TemporaryDirectory() as state:  # never touch the real .state of a running Stanley
        env = {**os.environ, "STANLEY_VAULT_DIR": str(vault), "STANLEY_USER": "Me", "STANLEY_STATE_DIR": state,
               "STANLEY_HOOKS_DIR": str(hooks or Path(state) / "no-hooks")}
        subprocess.run([sys.executable, __file__, "--child"], env=env, check=True, cwd=REPO)


def child() -> None:
    sys.path.insert(0, str(REPO))
    import stanley as S, reading as R, topics as T, panel as P, pitch as PI
    rep = Path(tempfile.mkdtemp()) / "report.txt"
    rep.write_text(REPORT, encoding="utf-8")

    def fake(prompt, system="", kind="other"):
        if kind == "classify":
            import re
            n = len(re.findall(r"^\d+\. ", prompt, re.M))
            labs = {1: "SOURCE", 2: "SOURCE", 3: "TAKE", 4: "SOURCE", 5: "QUESTION", 6: "OTHER"}
            return "\n".join(f"{i}|{labs.get(i, 'SOURCE')}" for i in range(1, n + 1))
        if kind == "topics" and "Output JSON only" in prompt:
            return json.dumps({"topics": [{"title": "Agentic Payments in SEA", "kind": "reading", "items": [1, 2], "summary": "Read the report on AI agents paying for things."}], "skip": []})
        if kind == "topics":
            return ("### Summary\n- AI agents start to buy on behalf of consumers.\n- Networks add agent tokens bound to one agent, merchant and limit.\n"
                    "### Report contents\n#### 1. Summary\n- Agent tokens: credentials bound to an agent, a merchant and a spending limit.\n"
                    "#### 2. What changes for merchants\n- Lower cart abandonment, but new disputes about wrong purchases.\n"
                    "### To verify\n- Which networks already issue agent tokens in SEA?\n")
        if kind == "reading":
            return ("## What is changing in this industry\n- Payments move from people to agents acting for people; credentials become \"bound to one agent\".\n"
                    "## What it means for our customers or business\n- \"Disputes will be the hard part, not checkout\": merchants need evidence of what the agent was told. (Panel · Capital)\n"
                    "## One small idea to try\n- Draft a one-page dispute flow for agent purchases; first step: list the five most common wrong-purchase cases.\n"
                    "## Still to verify\n- Pilot numbers on cart abandonment (to verify)\n")
        if kind == "persona-memory":
            return json.dumps({"Wealthy": {"views": ["Agent tokens favour the networks that issue them first."], "predictions": ["A large wallet launches agent tokens in SEA within 12 months."], "feedback": ["The reader agreed, but asked for evidence."]}})
        if kind == "pitch":
            return ("## What worked\n- You opened with the conclusion.\n## Change one thing next time\n- Say the cost before the benefit: \"It costs two weeks of one engineer.\"\n")
        raise RuntimeError(kind)

    S.llm = fake
    R.S.llm = T.S.llm = P.S.llm = PI.S.llm = fake
    S.ensure_scaffold(); P.ensure_defaults()
    title = "Agentic Payments in SEA"
    S.set_reading(title, "https://example.com/agentic-payments-2026.pdf", "agent token, issuer")
    R.import_text(title, str(rep))
    now = (dt.datetime.now() - dt.timedelta(minutes=15)).replace(second=0, microsecond=0)
    # read aloud + a take + a question, as voice lines in the Daily note
    S.append_thought("AI agents are starting to make purchases on behalf of consumers. Card networks are adding agent tokens. "
                     "I think disputes will be the hard part, not checkout. Merchants must decide whether to accept agent checkouts. "
                     "Who carries the liability when the agent buys the wrong thing? Okay, next section.", now)
    S.append_thought("Issuers need to show which agent spent what, and let the consumer revoke an agent in one tap.", now + dt.timedelta(minutes=2))
    S.append_thought("For our team, an agent-spend view in the banking app is a small thing we could prototype.", now + dt.timedelta(minutes=3), typed=True)
    R.log_panel([("Policy", "Regulators will ask who is liable before they ask how it works."),
                 ("Capital", "I think disputes will be the hard part, not checkout.")])
    prop = T.propose(now.date())
    T.apply(now.date(), prop["topics"])
    R.finish()
    # a practice presentation of the findings
    PI.session = {"scenario": "boss", "title": title, "turns": [
        {"who": "me", "text": "In short: agents will pay for things, and disputes are the gap. I want two weeks to prototype an agent-spend view.", "secs": 38.0},
        {"who": "role", "text": "What does it cost and what's the risk?", "secs": None},
        {"who": "me", "text": "One engineer for two weeks; the risk is low because it reads data we already have.", "secs": 12.0}]}
    PI.finish()
    # persona memory from yesterday's panel talk
    y = now - dt.timedelta(days=1)
    S.append_entry(S.CFG["user"], "What do you make of agent tokens?", None, y)
    S.append_entry("Wealthy", "Agent tokens favour whoever issues them first.", None, y + dt.timedelta(seconds=5))
    P.distill_day(y.date(), P.load(include_inactive=True))
    time.sleep(1)
    shutil.rmtree(rep.parent, ignore_errors=True)


class VaultFormat(unittest.TestCase):
    def test_loop_writes_a_conforming_vault(self):
        sys.path.insert(0, str(REPO / "tools"))
        import check_vault
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            hooks, log = tmp / "hooks", tmp / "events"
            hooks.mkdir(); log.mkdir()
            for e in EVENTS:  # one hook per event; each run writes its payload to its own file
                h = hooks / e
                h.write_text(f"#!/bin/sh\ncat > \"{log}/{e}.$$.json\"\n")
                h.chmod(0o755)
            build(tmp / "vault", hooks)
            note = (tmp / "vault/Reading/Agentic Payments in SEA.md").read_text(encoding="utf-8")
            take = "I think disputes will be the hard part, not checkout."
            self.assertIn(f"· Panel · Capital: {take}", note)
            self.assertEqual(note.count(f"· My take: {take}"), 1)
            r = check_vault.check(tmp / "vault")
            self.assertEqual(r["errors"], [], "\n".join(r["errors"]))
            self.assertEqual(r["warnings"], [], "\n".join(r["warnings"]))
            for t in ("reading", "reading-source", "reading-spoken", "one-pager", "persona", "persona-memory",
                      "pitch-practice", "stanley-daily", "stanley-day-index"):
                self.assertIn(t, r["types"])
            time.sleep(0.5)  # hooks run in the background
            schema = json.loads((REPO / "docs/spec/v0.1/schemas/hook-event.schema.json").read_text())
            seen = set()
            for f in log.glob("*.json"):
                payload = json.loads(f.read_text())
                self.assertEqual(check_vault.validate(payload, schema), [], f.name)
                seen.add(payload["event"])
            self.assertEqual(seen, set(EVENTS))

    def test_duplicate_judgments_by_kind(self):
        from unittest.mock import patch
        sys.path.insert(0, str(REPO))
        import stanley as S

        when = dt.datetime(2026, 12, 14, 8, 21)
        with tempfile.TemporaryDirectory() as tmp:
            note = Path(tmp) / "Report.md"
            note.write_text("- **2026-12-14 08:20** · 我的判断：Start small.\n"
                            "- **2026-12-14 08:21** · My question: Try a pilot? ([[2026-12-14]])\n", encoding="utf-8")
            with patch.object(S, "reading_note", return_value=note), patch.object(S, "emit") as emit:
                self.assertFalse(S.add_judgment("Report", "START small!", when))
                self.assertTrue(S.add_judgment("Report", "Try a pilot.", when))
                self.assertFalse(S.add_judgment("Report", "Try a pilot!", when))
                self.assertFalse(S.add_judgment("Report", "Try a pilot?", when, "My question"))
                self.assertEqual(emit.call_count, 1)

    def test_multiline_duplicate_judgments(self):
        from unittest.mock import patch
        sys.path.insert(0, str(REPO))
        import reading as R, stanley as S

        when = dt.datetime(2026, 12, 14, 8, 21)
        multiline_take = "I think we should start small\nthen expand."
        multiline_question = "Should we start small\nthen expand?"
        with tempfile.TemporaryDirectory() as tmp:
            note = Path(tmp) / "Report.md"
            note.write_text(
                "- **2026-12-14 08:20** · Panel · Capital: Ship the pilot first\nthen measure.\n"
                "- **2026-12-14 08:20** · My take: Existing note. ([[2026-12-14]])\n\n"
                "Separate free text about pricing.\n",
                encoding="utf-8",
            )
            with patch.object(S, "reading_note", return_value=note), patch.object(S, "emit") as emit:
                self.assertTrue(S.add_judgment("Report", multiline_take, when))
                self.assertFalse(S.add_judgment("Report", multiline_take, when))
                self.assertFalse(S.add_judgment("Report", "I think we should start small then expand.", when))
                self.assertFalse(S.add_judgment("Report", "then expand.", when))

                self.assertTrue(S.add_judgment("Report", multiline_question, when, "My question"))
                self.assertFalse(S.add_judgment("Report", multiline_question, when, "My question"))
                self.assertFalse(S.add_judgment("Report", "Should we start small then expand?", when, "My question"))
                self.assertFalse(S.add_judgment("Report", "then expand?", when, "My question"))

                self.assertTrue(S.add_judgment("Report", "Ship the pilot first\nthen measure.", when))
                self.assertTrue(S.add_judgment("Report", "First point.\n\nSecond point.", when))
                self.assertFalse(S.add_judgment("Report", "First point.\n\nSecond point.", when))
                self.assertTrue(S.add_judgment("Report", "Two points:\n- **Speed** matters", when))
                self.assertFalse(S.add_judgment("Report", "Two points:\n- **Speed** matters", when))
                self.assertTrue(S.add_judgment("Report", "Separate free text about pricing.", when))
                self.assertEqual(emit.call_count, 6)
            self.assertIn(multiline_take, R.judgments(note.read_text(encoding="utf-8")))


if __name__ == "__main__":
    if "--child" in sys.argv:
        child()
    elif "--write-example" in sys.argv:
        dst = Path(sys.argv[sys.argv.index("--write-example") + 1])
        shutil.rmtree(dst, ignore_errors=True)
        build(dst)
        print("example vault written to", dst)
    else:
        unittest.main()
