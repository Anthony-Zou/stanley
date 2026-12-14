"""How much Stanley's Claude calls cost.

Two sources:
  - .state/usage.jsonl   every `claude -p` call Stanley makes (LIVE, PANEL, summaries, practice,
                         persona memory), with tokens and the API-equivalent cost from the CLI.
  - the tmux agent       the Claude Code session in tmux; estimated from its transcripts
                         (~/.claude/projects/<project>/*.jsonl), Haiku messages only, so other
                         Claude sessions in the same folder are not counted.
On a Claude subscription these calls use the plan's quota and nothing extra is billed; the dollar
figures are what the same tokens would cost on the API.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from pathlib import Path

import stanley as S

# $ per million tokens: (input, output). Cache write = 1.25x input (5 min) / 2x (1 h), read = 0.1x.
PRICES = {
    "haiku-5-5": (0.10, 0.50), "haiku-4-5": (1.0, 5.0),
    "sonnet-5": (2.0, 10.0), "sonnet-4": (3.0, 15.0),
    "opus-5": (4.0, 20.0), "opus-4": (5.0, 25.0),
}
AGENT_PROJECTS = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(Path(__file__).resolve().parent))
_plan: str | None = None


def plan() -> str:
    """'pro' / 'max' / 'api' … how the claude CLI is signed in (cached)."""
    global _plan
    if _plan is None:
        try:
            st = json.loads(subprocess.run(["claude", "auth", "status"], capture_output=True, text=True, timeout=15).stdout)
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


def agent_rows(since: dt.date):
    """Usage of the tmux Claude Code agent (Haiku messages in this project's transcripts)."""
    if not AGENT_PROJECTS.exists():
        return
    cutoff = dt.datetime.combine(since, dt.time()).timestamp()
    seen = set()
    for f in AGENT_PROJECTS.glob("*.jsonl"):
        if f.stat().st_mtime < cutoff:
            continue
        for line in f.open(encoding="utf-8", errors="ignore"):
            if '"usage"' not in line or "haiku" not in line:
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            m = e.get("message") or {}
            model, u, mid = m.get("model", ""), m.get("usage") or {}, m.get("id")
            if "haiku" not in model or not u or mid in seen:
                continue
            seen.add(mid)
            ts = (e.get("timestamp") or "")[:19]
            try:
                when = dt.datetime.fromisoformat(ts).replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None)
            except ValueError:
                continue
            if when.date() < since:
                continue
            pin, pout = _price(model)
            cc = u.get("cache_creation") or {}
            w1h = cc.get("ephemeral_1h_input_tokens", 0)
            w5m = u.get("cache_creation_input_tokens", 0) - w1h
            usd = (u.get("input_tokens", 0) * pin + u.get("output_tokens", 0) * pout + w5m * pin * 1.25
                   + w1h * pin * 2 + u.get("cache_read_input_tokens", 0) * pin * 0.1) / 1e6
            yield {"ts": when.isoformat(timespec="seconds"), "kind": "agent", "model": model,
                   "in": u.get("input_tokens", 0), "out": u.get("output_tokens", 0),
                   "cache_w": u.get("cache_creation_input_tokens", 0),
                   "cache_r": u.get("cache_read_input_tokens", 0), "usd": round(usd, 6)}


def _tok(r: dict) -> int:
    return r["in"] + r["out"] + r["cache_w"] + r["cache_r"]


def summary() -> dict:
    today = dt.date.today()
    month0 = today.replace(day=1)
    out = {"plan": plan(), "today": {"usd": 0.0, "tokens": 0, "calls": 0, "by": {}},
           "month": {"usd": 0.0, "tokens": 0, "calls": 0, "by": {}}, "days": {}}
    rows = [r for r in stanley_rows() if r["ts"][:10] >= month0.isoformat()] + list(agent_rows(month0))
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
    rows = [r for r in stanley_rows() if r["ts"][:10] == key] + [r for r in agent_rows(d) if r["ts"][:10] == key]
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
