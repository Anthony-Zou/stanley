"""Access log for the phone port (docs/phone-tunnel.md): who reached Stanley from outside, and what happened.

One JSON line per request in .state/access.jsonl (only you can read it): time, client address, a short
device/browser label, method + path, result. Never passwords, cookies or request bodies.
Results: ok · login-page · login-ok · wrong-password · locked · no-login · blocked-origin · not-found · error,
and phone-on / phone-off when you switch phone access from the Mac.
Routine requests of a signed-in device (page, polling, audio) are kept at most once per 10 minutes
per address, so the log stays readable; everything else is always kept.
Addresses that have signed in successfully are remembered in .state/access-devices.json and shown
as "you" (your devices); anything else is a stranger, most likely a bot.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import threading
import time

import stanley as S

LOG = S.STATE_DIR / "access.jsonl"
DEVICES = S.STATE_DIR / "access-devices.json"
KEEP_LINES, KEEP_DAYS, QUIET_SECS = 5000, 30, 600
_lock = threading.Lock()
_last_ok: dict[str, float] = {}
_writes = 0


def short_agent(ua: str) -> str:
    """'iPhone · Safari', 'Mac · Chrome', 'curl', 'bot: Googlebot' ... from a User-Agent header."""
    ua = ua or ""
    if not ua:
        return "(none)"
    m = re.search(r"([A-Za-z]*(?:bot|crawler|spider|scan)[A-Za-z]*)", ua, re.I)
    if m or re.match(r"(curl|wget|python|go-http|zgrab|masscan|nmap|libwww|okhttp|java)", ua, re.I):
        return "bot: " + (m.group(1) if m else ua.split("/")[0])[:30]
    dev = next((d for k, d in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"),
                               ("Macintosh", "Mac"), ("Windows", "Windows"), ("Linux", "Linux")) if k in ua), "?")
    br = next((b for k, b in (("Edg/", "Edge"), ("CriOS", "Chrome"), ("FxiOS", "Firefox"), ("Firefox", "Firefox"),
                              ("Chrome/", "Chrome"), ("Safari/", "Safari")) if k in ua), "?")
    return f"{dev} · {br}"


def _devices() -> dict:
    try:
        return json.loads(DEVICES.read_text())
    except (OSError, ValueError):
        return {}


def _write_private(path, text: str, mode: str = "w") -> None:
    S.STATE_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | (os.O_APPEND if mode == "a" else os.O_TRUNC), 0o600)
    with os.fdopen(fd, mode) as f:
        f.write(text)


def _trim() -> None:
    try:
        lines = LOG.read_text().splitlines()
    except OSError:
        return
    cutoff = dt.datetime.now().astimezone() - dt.timedelta(days=KEEP_DAYS)

    def fresh(line: str) -> bool:
        try:
            return dt.datetime.fromisoformat(json.loads(line)["time"]) >= cutoff
        except (ValueError, KeyError, TypeError):
            return False
    kept = [l for l in lines[-KEEP_LINES:] if fresh(l)]
    if len(kept) != len(lines):
        _write_private(LOG, "".join(l + "\n" for l in kept))


def record(ip: str, ua: str, method: str, path: str, result: str) -> None:
    global _writes
    now = time.time()
    with _lock:
        if result == "ok":
            if now - _last_ok.get(ip, 0) < QUIET_SECS:
                return
            _last_ok[ip] = now
        agent = short_agent(ua)
        if result == "login-ok":
            d = _devices()
            seen = d.get(ip, {})
            d[ip] = {"agent": agent, "first": seen.get("first") or dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                     "last": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
            _write_private(DEVICES, json.dumps(d, indent=1))
        row = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "ip": ip, "agent": agent,
               "req": f"{method} {path[:120]}", "result": result}
        _write_private(LOG, json.dumps(row, ensure_ascii=False) + "\n", "a")
        _writes += 1
        if _writes % 200 == 1:
            _trim()


THIS_MAC = "this Mac"  # phone-on / phone-off rows from the switch on this Mac's page


def recent(limit: int = 200) -> dict:
    """Newest first, each marked you/stranger, plus today's summary."""
    try:
        lines = LOG.read_text().splitlines()
    except OSError:
        lines = []
    rows = []
    for l in lines:
        try:
            rows.append(json.loads(l))
        except ValueError:
            continue
    devices = _devices()
    mine = set(devices) | {THIS_MAC}
    today = dt.date.today().isoformat()
    t = [r for r in rows if r["time"][:10] == today]
    summary = {"logins": sum(r["result"] == "login-ok" for r in t),
               "failed": sum(r["result"] in ("wrong-password", "locked") for r in t),
               "strangers": len({r["ip"] for r in t if r["ip"] not in mine}),
               "addresses": len({r["ip"] for r in t})}
    out = [{**r, "you": r["ip"] in mine} for r in reversed(rows[-limit:])]
    return {"summary": summary, "rows": out, "devices": devices}
