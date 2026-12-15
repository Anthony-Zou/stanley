"""Live chat mode: hands-free, short spoken turns with a local LLM, interruptible.

Each user turn: wav -> whisper -> local LLM (streamed) -> sentence-by-sentence TTS ->
SSE "speak" events (live=True) that the page queues. A new user turn or a barge-in bumps
the generation id, which stops the old reply mid-stream.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import threading
import time
import urllib.request

import compat
import stanley as S
import retrieval

MAX_HISTORY = 24
SYSTEM = (
    "You are Stanley, talking with {user} out loud in a live voice conversation, like a real person "
    "across the table. Rules: reply in 1-3 short spoken sentences (under 45 words). Be natural and "
    "direct; have your own opinions, ask a question back sometimes, disagree when you actually do. "
    "No lists, no markdown, no emoji. Match the user's language: if they speak Chinese or mix "
    "Chinese and English, reply in the same mix. Speech transcripts may contain small errors; "
    "guess what they meant. When you were cut off ([interrupted]) and the user asks you to go on, "
    "continue the same thought from exactly where you stopped, without starting over. You keep a memory: earlier turns of today's (or yesterday's) talk are "
    "in the chat history, and notes are below; continue naturally from them. If you were interrupted, don't repeat yourself, respond to the new point."
)

_lock = threading.Lock()
gen_id = 0
history: list[dict] = []
_spoken: list[str] = []  # sentences of the reply currently being spoken
_spoken_by: dict[str, str] = {}  # sentence -> persona name (panel mode)
panel_on = False
last_round: list[tuple[str, str]] = []  # (label, line) of the last finished panel round
last_secs: float | None = None  # seconds of voice in the utterance being answered (practice mode)


def _bump() -> int:
    global gen_id
    with _lock:
        gen_id += 1
        return gen_id


def interrupt(played: list[str] | None = None) -> None:
    """User barged in. `played` = sentences the page actually played (the rest were never heard)."""
    global _spoken
    _bump()
    if played is not None:
        with _lock:
            _spoken = [t for t in _spoken if t in played] or played[:1]
    _close_reply(interrupted=True)


def _close_reply(interrupted: bool) -> None:
    global _spoken
    with _lock:
        lines, _spoken = _spoken, []
        by = dict(_spoken_by); _spoken_by.clear()
    if any(t in by for t in lines):  # panel: log each persona's turn separately
        groups: list[list] = []
        for t in lines:
            if groups and groups[-1][0] == by.get(t):
                groups[-1][1].append(t)
            else:
                groups.append([by.get(t), [t]])
        for i, (name, ts) in enumerate(groups):
            said = " ".join(ts)
            cut = interrupted and i == len(groups) - 1
            history.append({"role": "assistant", "name": name, "content": said + (" [interrupted]" if cut else "")})
            S.append_entry(f"Personas/{name}/persona|{name}", said + (" — *(interrupted)*" if cut else ""), source="tts")
        return
    said = " ".join(lines).strip()
    if not said:
        return
    history.append({"role": "assistant", "content": said + (" [interrupted by user]" if interrupted else "")})
    S.append_entry(S.CFG["agent"], said + (" — *(interrupted)*" if interrupted else ""), source="tts")


def _stream(messages: list[dict], cancelled):
    """Claude Haiku (via claude -p). History goes in as a transcript; the CLI call is stateless."""
    system = messages[0]["content"]
    convo = "\n".join((S.CFG["user"] if m["role"] == "user" else S.CFG["agent"]) + ": " + m["content"]
                      for m in messages[1:-1])
    prompt = (f"Conversation so far:\n{convo}\n\n" if convo else "") + \
        f"{S.CFG['user']} just said: {messages[-1]['content']}\n\nReply as Stanley, spoken words only."
    yield from S.llm_stream(prompt, system, cancelled, kind="live")


SENT_END = re.compile(r"(.+?[.!?。！？…]+)(\s+|$)", re.S)


# ------------------------------------------------------------------ memory ----
ENTRY = re.compile(r"^#### (\d\d:\d\d:\d\d) · \[\[([^\]]+)\]\][^\n]*\n(.*?)(?=^#### |\Z)", re.M | re.S)


def day_turns(d: dt.date) -> list[dict]:
    """Conversation turns from a Daily note, as chat messages."""
    f = S.note_path(d)
    if not f.exists():
        return []
    out = []
    for _, who, body in ENTRY.findall(f.read_text(encoding="utf-8")):
        body = re.sub(r"\n> .*", "", "\n" + body).strip()        # drop folded full replies
        body = re.sub(r"!\[\[[^\]]*\]\]", "", body)             # audio embeds
        body = body.replace("— *(interrupted)*", "[interrupted]").strip()
        if body:
            out.append({"role": "assistant" if who == S.CFG["agent"] else "user", "content": body})
    return out


def seed_history() -> None:
    """After a restart / new session: continue from today's (or yesterday's) conversation."""
    today = dt.date.today()
    turns = day_turns(today)
    if len(turns) < 6:
        turns = day_turns(today - dt.timedelta(days=1)) + turns
    history[:] = turns[-MAX_HISTORY:]


def frontmatter_summary(d: dt.date) -> str:
    f = S.note_path(d)
    if not f.exists():
        return ""
    # Stanley writes a single-line scalar. Never treat body text as memory.
    lines = f.read_text(encoding="utf-8-sig").splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    summary = ""
    for line in lines[1:]:
        if line.rstrip() == "---":
            return summary
        if line.startswith("summary:"):
            summary = line[len("summary:"):].strip()
            if len(summary) >= 2 and summary[0] == summary[-1] and summary[0] in ("'", '"'):
                summary = summary[1:-1].strip()
    return ""


_summarized: set = set()


def ensure_summaries(days: int = 7) -> None:
    """Summarize recent days that have a conversation but no summary yet (background)."""
    import argparse
    import usage
    for i in range(1, days + 1):
        try:  # yesterday's cost into its Daily note
            usage.stamp_day(dt.date.today() - dt.timedelta(days=i))
        except Exception:
            pass
    for i in range(1, days + 1):
        d = dt.date.today() - dt.timedelta(days=i)
        if d in _summarized or not S.note_path(d).exists() or frontmatter_summary(d):
            continue
        _summarized.add(d)
        try:
            S.cmd_summarize(argparse.Namespace(date=d.isoformat()))
        except Exception:
            pass


def memory_context(query: str) -> str:
    parts = []
    prof = S.PEOPLE / f"{S.CFG['user']}.md"
    if prof.exists():
        body = prof.read_text(encoding="utf-8").split("---", 2)[-1].strip()
        parts.append(f"About {S.CFG['user']}:\n" + body[:1200])
    recent = []
    for i in range(1, 8):
        d = dt.date.today() - dt.timedelta(days=i)
        s = frontmatter_summary(d)
        if s:
            recent.append(f"- {d.isoformat()}: {s}")
    if recent:
        parts.append("Recent days:\n" + "\n".join(recent))
    corr = S.VAULT / "Corrections.md"
    if corr.exists():
        parts.append("Corrections the user made before (always respect these):\n"
                     + corr.read_text(encoding="utf-8")[-1500:])
    status, notes = retrieval.search(S.VAULT, query)
    if status not in ("hit", "empty"):
        print(f"Memory search: {status}; title fallback only", flush=True)
    if notes:
        label = "Relevant vault excerpts" if status == "hit" else "Matching filenames only (contents unknown)"
        parts.append(label + ":\n" + "\n".join(notes))
    return "\n\n".join(parts)


_last_index = 0.0


def refresh_index() -> None:
    global _last_index
    if time.time() - _last_index > 60:
        _last_index = time.time()
        try:
            retrieval.refresh(S.VAULT)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"Memory refresh failed: {type(error).__name__}", flush=True)


def respond(text: str, broadcast, cache_audio) -> None:
    """Run one user turn. Called in a worker thread."""
    my = _bump()
    _close_reply(interrupted=True)  # anything still being said was cut off by this turn
    import pitch
    if pitch.active():  # practice: the role answers, nothing goes into the chat history
        return _pitch_round(text, my, broadcast, cache_audio)
    if not history:
        seed_history()
        if history and history[-1]["role"] == "user" and history[-1]["content"] == text:
            history.pop()  # the current turn was already logged; it's added below
        threading.Thread(target=ensure_summaries, daemon=True).start()
    history.append({"role": "user", "content": text})
    del history[:-MAX_HISTORY]
    system = SYSTEM.format(user=S.CFG["user"])
    mem = memory_context(text)
    if mem:
        system += "\n\nWhat you remember (use it naturally, don't recite it):\n" + mem
    if S.lang_rule():
        system += "\n\n" + S.lang_rule("You")
    if panel_on:
        return _panel_round(text, my, mem, broadcast, cache_audio)
    msgs = [{"role": "system", "content": system}] + history
    broadcast({"type": "status", "state": "thinking"})
    buf = ""

    def emit(sentence: str) -> bool:
        sentence = sentence.strip()
        if not sentence or my != gen_id:
            return my == gen_id
        try:
            wav = S.tts_wav(sentence)
        except Exception as e:
            broadcast({"type": "error", "text": f"TTS failed: {e}"})
            return False
        if my != gen_id:
            return False
        aid = cache_audio(wav)
        with _lock:
            _spoken.append(sentence)
        broadcast({"type": "speak", "live": True, "gen": my, "text": sentence,
                   "audio": f"/api/audio/{aid}", "state": "speaking"})
        return True

    try:
        for tok in _stream(msgs, lambda: my != gen_id):
            if my != gen_id:
                return
            buf += tok
            while True:
                m = SENT_END.match(buf)
                if not m or len(m.group(1)) < 4:
                    break
                buf = buf[m.end():]
                if not emit(m.group(1)):
                    return
        if buf.strip():
            emit(buf)
    except Exception as e:
        broadcast({"type": "error", "text": f"live model failed: {e}", "state": "idle"})
        return
    if my == gen_id:
        _close_reply(interrupted=False)
        broadcast({"type": "live-done", "gen": my})
        threading.Thread(target=refresh_index, daemon=True).start()


_mem_checked = None


def _panel_round(text, my, mem, broadcast, cache_audio) -> None:
    import panel
    global _mem_checked
    if _mem_checked != dt.date.today():  # once a day: distill earlier days into persona memory
        _mem_checked = dt.date.today()
        threading.Thread(target=panel.ensure_memories, daemon=True).start()
    said: list[tuple[str, str]] = []
    try:
        for p, line in panel.run_round(text, history[:-1], mem, lambda: my != gen_id):
            if my != gen_id:
                return
            wav = S.tts_wav(line, p["voice_en"], p["voice_zh"])
            if my != gen_id:
                return
            aid = cache_audio(wav)
            with _lock:
                _spoken.append(line); _spoken_by[line] = p["name"]
            said.append((p["label"], line))
            broadcast({"type": "speak", "live": True, "gen": my, "text": line, "speaker": p["name"],
                       "label": p["label"], "audio": f"/api/audio/{aid}", "state": "speaking"})
    except Exception as e:
        broadcast({"type": "error", "text": f"panel failed: {e}", "state": "idle"})
        return
    if my == gen_id:
        global last_round
        last_round = said
        _close_reply(interrupted=False)
        broadcast({"type": "live-done", "gen": my})


def speak_as(role: dict, line: str, my: int, broadcast, cache_audio) -> bool:
    """Say a line as a practice role, sentence by sentence. False if interrupted."""
    for sent in [m.group(1).strip() for m in SENT_END.finditer(line.strip() + " ")] or [line]:
        if my != gen_id:
            return False
        wav = S.tts_wav(sent, role["voice_en"], role["voice_zh"])
        if my != gen_id:
            return False
        broadcast({"type": "speak", "live": True, "gen": my, "text": sent, "speaker": "pitch:" + role["label"],
                   "label": role["label"], "audio": f"/api/audio/{cache_audio(wav)}", "state": "speaking"})
    return True


def _pitch_round(text, my, broadcast, cache_audio) -> None:
    import pitch
    broadcast({"type": "status", "state": "thinking"})
    try:
        role, line = pitch.turn(text, last_secs)
    except Exception as e:
        broadcast({"type": "error", "text": f"Practice error: {e}", "state": "idle"})
        return
    if my != gen_id:
        return
    S.append_entry(f"Practice · {role['label']}", line, source="tts")
    if speak_as(role, line, my, broadcast, cache_audio):
        broadcast({"type": "live-done", "gen": my})


def reset() -> None:
    _bump()
    history.clear()
