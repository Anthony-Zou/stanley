"""How much Stanley's Claude calls cost.

Source: .state/usage.jsonl, every `claude -p` call Stanley makes (live chat, panel, summaries,
practice, persona memory), with tokens and the API-equivalent cost from the CLI.
On a Claude subscription these calls use the plan's quota and nothing extra is billed; the dollar
figures are what the same tokens would cost on the API.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from pathlib import Path

import compat
import stanley as S

# $ per million tokens: (input, output). Cache write = 1.25x input (5 min) / 2x (1 h), read = 0.1x.
PRICES = {
    "haiku-5-5": (0.10, 0.50), "haiku-4-5": (1.0, 5.0),
    "sonnet-5": (2.0, 10.0), "sonnet-4": (3.0, 15.0),
    "opus-5": (4.0, 20.0), "opus-4": (5.0, 25.0),
}
_plan: str | None = None


def plan() -> str:
    """'pro' / 'max' / 'api' … how the claude CLI is signed in (cached)."""
    global _plan
    if _plan is None:
        try:
            st = json.loads(subprocess.run([*compat.tool("claude"), "auth", "status"], capture_output=True, text=True, timeout=15).stdout)
            _plan = st.get("subscriptionType") or ("api" if st.get("authMethod") != "claude.ai" else "subscription")
        except Exception:
            _plan = "unknown"
    return _plan


def _price(model: str) -> tuple[float, float]:
    for k, v in PRICES.items():
        if k in model:
            return v
    return PRICES["haiku-4-5"]


def stanley_rows():
    if not S.USAGE_LOG.exists():
        return
    for line in S.USAGE_LOG.read_text(encoding="utf-8").splitlines():
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def _tok(r: dict) -> int:
    return r["in"] + r["out"] + r["cache_w"] + r["cache_r"]


def summary() -> dict:
    today = dt.date.today()
    month0 = today.replace(day=1)
    out = {"plan": plan(), "today": {"usd": 0.0, "tokens": 0, "calls": 0, "by": {}},
           "month": {"usd": 0.0, "tokens": 0, "calls": 0, "by": {}}, "days": {}}
    rows = [r for r in stanley_rows() if r["ts"][:10] >= month0.isoformat()]
    for r in rows:
        day = r["ts"][:10]
        buckets = [out["month"]] + ([out["today"]] if day == today.isoformat() else [])
        for b in buckets:
            b["usd"] += r["usd"]; b["tokens"] += _tok(r); b["calls"] += 1
            k = b["by"].setdefault(r["kind"], {"usd": 0.0, "tokens": 0, "calls": 0})
            k["usd"] += r["usd"]; k["tokens"] += _tok(r); k["calls"] += 1
        d = out["days"].setdefault(day, {"usd": 0.0, "tokens": 0})
        d["usd"] += r["usd"]; d["tokens"] += _tok(r)
    return out


def day_total(d: dt.date) -> dict:
    key = d.isoformat()
    rows = [r for r in stanley_rows() if r["ts"][:10] == key]
    by: dict = {}
    for r in rows:
        by[r["kind"]] = by.get(r["kind"], 0.0) + r["usd"]
    return {"usd": sum(r["usd"] for r in rows), "tokens": sum(_tok(r) for r in rows), "by": by}


def stamp_day(d: dt.date) -> bool:
    """Write the day's cost into its Daily note frontmatter (past days only, once)."""
    f = S.note_path(d)
    if d >= dt.date.today() or not f.exists():
        return False
    text = f.read_text(encoding="utf-8")
    if re.search(r"^cost_usd:", text, re.M) or not text.startswith("---\n"):
        return False
    t = day_total(d)
    if not t["tokens"]:
        return False
    by = ", ".join(f"{k} {v:.3f}" for k, v in sorted(t["by"].items(), key=lambda x: -x[1]))
    line = f"cost_usd: {t['usd']:.4f}  # API-equivalent, {t['tokens']} tokens ({by})\n"
    end = text.index("\n---\n", 4) + 1
    f.write_text(text[:end] + line + text[end:], encoding="utf-8")
    return True
