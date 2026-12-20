#!/usr/bin/env python3
"""Stanley: a digital twin with a voice and a memory.

v0 = record your voice, transcribe locally (whisper.cpp), and keep each day's
conversation as plain markdown in an Obsidian vault. Stdlib only.

Commands
  stanley listen            record until Enter, transcribe, log as you
  stanley loop              listen repeatedly (Enter to start/stop, Ctrl-C quits)
  stanley transcribe FILE   transcribe an existing audio file and log it
  stanley log [-w WHO] TXT  append text (or stdin) to today's note
  stanley say [-v VOICE] TXT  speak via Ollama phonon and log as Stanley
  stanley summarize [DATE]  Claude Haiku writes summary + [[topic]] links
  stanley practice on|off|status   speaking-practice mode (keeps + analyses audio)
  stanley practice report [DATE]   write the day's speaking feedback (+ LLM coaching)
  stanley today             print today's note path
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import threading
import urllib.request
from pathlib import Path

import adapters
import compat

HOME = Path.home()
REPO = Path(__file__).resolve().parent


def _first(*paths) -> str:
    """First candidate that exists (else the first one, so error messages show a sensible path)."""
    cands = [str(p) for p in paths if p]
    return next((c for c in cands if Path(c).exists()), cands[0] if cands else "")


CFG = {
    "vault_dir": os.environ.get(
        "STANLEY_VAULT_DIR", str(HOME / "Documents/Stanley Vault")
    ),
    # whisper.cpp: Homebrew binaries on PATH (or a source build in ~/Applications/whisper.cpp);
    # models from ./install.sh in .models/whisper
    # On Windows, install.ps1 puts the whisper.cpp release in .tools/whisper.
    "whisper_bin": os.environ.get("STANLEY_WHISPER_BIN") or _first(
        shutil.which("whisper-cli"), REPO / ".tools/whisper" / compat.exe_name("whisper-cli"),
        HOME / "Applications/whisper.cpp/build/bin/whisper-cli"),
    "whisper_model": os.environ.get("STANLEY_WHISPER_MODEL") or _first(
        REPO / ".models/whisper/ggml-large-v3-turbo.bin",
        REPO / ".models/whisper/ggml-large-v3-turbo-q5_0.bin",  # smaller, faster on a CPU (install.ps1)
        HOME / "Applications/whisper.cpp/models/ggml-large-v3-turbo.bin"),
    "vad_model": os.environ.get("STANLEY_VAD_MODEL") or _first(
        REPO / ".models/whisper/ggml-silero-v6.2.0.bin",
        HOME / "Applications/whisper.cpp/models/ggml-silero-v6.2.0.bin"),
    "language": os.environ.get("STANLEY_LANG", "auto"),
    "prompt": os.environ.get(
        "STANLEY_PROMPT",
        "A conversation in English, sometimes mixed with Mandarin. Keywords: Claude, Obsidian, Stanley.",
    ),
    "mic": os.environ.get("STANLEY_MIC", ":0"),
    "user": os.environ.get("STANLEY_USER", "Me"),
    "agent": os.environ.get("STANLEY_AGENT", "Stanley"),
    "ollama": os.environ.get("OLLAMA_HOST_URL", "http://localhost:11434"),
    "tts_model": os.environ.get("STANLEY_TTS_MODEL", "phonon"),
    "tts_voice": os.environ.get("STANLEY_TTS_VOICE", "default"),
    "llm_model": os.environ.get("STANLEY_LLM_MODEL", "claude-haiku-5-5"),  # Claude model via `claude -p`
    # Bring your own AI (adapters.py, docs/PLUGINS.md): claude:<model> | ollama:<model> | openai:<model> |
    # cmd:<name>. STANLEY_BRAIN_<KIND> (LIVE, PANEL, READING, ...) overrides it for one kind of call.
    "brain": os.environ.get("STANLEY_BRAIN", ""),
    "zh_voice": os.environ.get("STANLEY_ZH_VOICE", "Han (Premium)"),
    # Kokoro sidecar (scripts/kokoro_server.py) for natural Chinese; voices are written "kokoro:zm_010"
    "kokoro_url": os.environ.get("STANLEY_KOKORO_URL", "http://127.0.0.1:8179"),
    "keep_audio": os.environ.get("STANLEY_KEEP_AUDIO", "1") == "1",
}

VAULT = Path(CFG["vault_dir"])
DAILY = VAULT / "Daily"
AUDIO = VAULT / "audio"
PEOPLE = VAULT / "People"

# The Stanley Vault Format (docs/spec/): the folder layout, note types and line grammar that
# Stanley writes and that other tools can read or extend.
SPEC_VERSION = "0.1"
HOOKS_DIR = Path(os.environ.get("STANLEY_HOOKS_DIR", str(HOME / ".config/stanley/hooks")))


def emit(event: str, **payload) -> int:
    """Run the plugin hooks for an event (docs/spec/v0.1/plugins.md). Each executable in HOOKS_DIR
    whose name is the event, or starts with "<event>.", gets the payload as JSON on stdin. Hooks run
    in the background; Stanley never waits for them or fails because of them. Returns how many ran.
    The hooks folder is outside the vault on purpose: a synced vault must never be able to run code."""
    try:
        hooks = sorted(h for h in HOOKS_DIR.iterdir()
                       if (h.name == event or h.name.startswith(event + ".")) and compat.is_runnable(h))
    except OSError:
        return 0
    data = json.dumps({"spec": SPEC_VERSION, "event": event, "vault": str(VAULT),
                       "time": dt.datetime.now().isoformat(timespec="seconds"), **payload},
                      ensure_ascii=False, default=str).encode()
    n = 0
    for h in hooks:
        try:
            p = subprocess.Popen(compat.script_argv(h), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, cwd=str(VAULT), start_new_session=True,
                                 env={**os.environ, "STANLEY_EVENT": event, "STANLEY_VAULT_DIR": str(VAULT)})
            threading.Thread(target=p.communicate, args=(data,), kwargs={"timeout": 60}, daemon=True).start()
            n += 1
        except OSError as e:
            print(f"hook {h.name} failed: {e}")
    return n


# ---------------------------------------------------------------- vault ----
def day_str(d: dt.date) -> str:
    return d.isoformat()


def note_path(d: dt.date) -> Path:
    return DAILY / f"{day_str(d)}.md"


def ensure_scaffold() -> None:
    for p in (DAILY, PEOPLE, VAULT / "Reading"):
        p.mkdir(parents=True, exist_ok=True)
    marker = VAULT / ".stanley" / "vault.json"  # which version of the format this vault follows
    if not marker.exists():
        marker.parent.mkdir(exist_ok=True)
        marker.write_text(json.dumps({"format": "stanley-vault", "version": SPEC_VERSION}) + "\n")
    people = {
        CFG["user"]: "The human. Talks to [[Stanley]] by voice.",
        CFG["agent"]: "Your digital twin: listens, takes notes and talks with you. "
        "Every day's conversation lives in `Daily/`.",
    }
    for name, desc in people.items():
        f = PEOPLE / f"{name}.md"
        if not f.exists():
            f.write_text(
                f"---\ntype: person\ntags: [stanley]\n---\n# {name}\n\n{desc}\n",
                encoding="utf-8",
            )
    hub = VAULT / "Stanley Index.md"
    if not hub.exists():
        hub.write_text(
            "---\ntype: index\ntags: [stanley]\n---\n# Stanley Index\n\n"
            "Daily conversations with [[Stanley]] live in `Daily/`.\n\n"
            "```dataview\nTABLE summary, topics FROM #daily AND #stanley SORT date DESC\n```\n\n"
            "(Without the Dataview plugin, browse the `Daily/` folder or the backlinks of [[Stanley]].)\n",
            encoding="utf-8",
        )
    welcome = VAULT / "Welcome to Stanley.md"
    if not welcome.exists():
        welcome.write_text(
            "---\ntype: index\ntags: [stanley]\n---\n# Welcome to Stanley\n\n"
            "This folder is Stanley's memory: plain markdown you own. Stanley writes here, you can edit "
            "anything, and Stanley searches it with qmd.\n\n"
            "| Folder | What goes there |\n|---|---|\n"
            "| `Daily/` | one note per day with everything you and Stanley said |\n"
            "| `Reading/` | one note per report: your takes, spoken notes, the one-pager |\n"
            "| `Personas/` | the panel's characters: edit `persona.md` or add notes they should know |\n"
            "| `Pitch/` | practice feedback cards |\n"
            "| `People/` | you and Stanley |\n"
            "| `Corrections.md` | things you corrected, so they are remembered |\n\n"
            "Start: open Stanley, hold **Space**, and talk. See also [[Stanley Index]].\n",
            encoding="utf-8",
        )


def new_day_note(d: dt.date) -> str:
    prev, nxt = d - dt.timedelta(days=1), d + dt.timedelta(days=1)
    return (
        "---\n"
        f"date: {day_str(d)}\n"
        "type: stanley-daily\n"
        "tags: [stanley, daily]\n"
        f'participants: ["[[{CFG["user"]}]]", "[[{CFG["agent"]}]]"]\n'
        f'prev: "[[{day_str(prev)}]]"\n'
        f'next: "[[{day_str(nxt)}]]"\n'
        "summary: \n"
        "topics: []\n"
        "---\n"
        f"# {day_str(d)} · {d.strftime('%A')}\n\n"
        f"← [[{day_str(prev)}]] | [[{day_str(nxt)}]] →\n\n"
        "## Conversation\n"
    )


EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d -]{8,}\d)(?!\d)")


def redact(text: str) -> str:
    """Keep personal identifiers out of the vault."""
    keep = lambda m: m.group(0) if re.fullmatch(r"\d{4}-\d\d-\d\d(?: \d{2,4})?", m.group(0)) else "[phone]"  # dates aren't phones
    return PHONE.sub(keep, EMAIL.sub("[email]", text))


def append_entry(who: str, text: str, audio_rel: str | None = None,
                 when: dt.datetime | None = None, source: str | None = None) -> Path:
    ensure_scaffold()
    when = when or dt.datetime.now()
    path = note_path(when.date())
    text = redact(text.strip())
    if not text:
        return path
    icon = {"voice": " 🎙", "tts": " 🔊"}.get(source or "", "")
    block = f"\n#### {when.strftime('%H:%M:%S')} · [[{who}]]{icon}\n{text}\n"
    if audio_rel:
        block += f"![[{audio_rel}]]\n"
    with open(path, "a+", encoding="utf-8") as f:
        compat.lock(f)
        f.seek(0)
        if not f.read(1):
            f.write(new_day_note(when.date()))
        f.write(block)
        compat.unlock(f)
    return path


# ---------------------------------------------------------------- audio ----
def record_until_enter(out_wav: Path) -> None:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", *compat.mic_input(CFG["mic"]),
           "-ac", "1", "-ar", "16000", "-y", str(out_wav)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        input("🎙  recording… press Enter to stop ")
    except (KeyboardInterrupt, EOFError):
        pass
    try:
        p.communicate(b"q", timeout=5)
    except subprocess.TimeoutExpired:
        p.kill()


def to_wav16k(src: Path, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(src),
                    "-ac", "1", "-ar", "16000", "-y", str(dst)], check=True)


def whisper_prompt() -> str:
    # whisper tends to drop fillers; a prompt that contains them keeps them verbatim
    p = CFG["prompt"]
    if practice_on():
        p += " Um, uh, like, you know, 嗯, 呃, 那个."  # filler words, kept verbatim
    r = reading()
    if r.get("title"):  # vocabulary from what's being read improves names / jargon
        p += f" Reading: {r['title']}." + (f" {r['keywords']}." if r.get("keywords") else "")
    return p


# --------------------------------------------------------------- reading ----
READING = VAULT / "Reading"
READING_TITLE_CHARS = 120


def reading() -> dict:
    """What the user is reading right now ({title, source, keywords}), set from the page."""
    try:
        return json.loads((STATE_DIR / "reading.json").read_text())
    except Exception:
        return {}


def safe_name(title: str) -> str:
    return re.sub(r'[\\/:*?"<>|#^\[\]]', " ", title).strip()[:READING_TITLE_CHARS] or "Untitled"


def set_reading(title: str, source: str = "", keywords: str = "") -> Path | None:
    STATE_DIR.mkdir(exist_ok=True)
    title = title.strip()
    (STATE_DIR / "reading.json").write_text(json.dumps(
        {"title": title, "source": source.strip(), "keywords": keywords.strip()}, ensure_ascii=False))
    if not title:
        return None
    f = reading_note(title, source)
    emit("reading.started", note=str(f), title=title, source=source.strip())
    return f


def reading_note(title: str, source: str = "") -> Path:
    """Reading/<title>.md, created if missing (without changing what is being read now)."""
    ensure_scaffold()
    READING.mkdir(exist_ok=True)
    f = READING / f"{safe_name(title)}.md"
    if not f.exists():
        src = source.strip()
        link = f"[{src}]({src})" if src.startswith("http") else (f"`{src}`" if src else "")
        f.write_text(
            "---\ntype: reading\ntags: [stanley, reading]\n"
            f'title: "{title.replace(chr(34), chr(39))}"\n'
            f'source: "{src}"\n'
            f"started: {dt.date.today().isoformat()}\n---\n"
            f"# {title}\n\n" + (f"Source: {link}\n\n" if link else "") +
            "## My takes and discussion\n", encoding="utf-8")
    return f


def append_thought(text: str, when: dt.datetime, typed: bool = False) -> Path:
    """Typed notes support distinct questions. Spoken notes are classified later."""
    r = reading()
    if r.get("title"):
        if typed:
            import reading as R
            original = R.imported_lines(r["title"])
            for piece in R.sentences(text):
                if R.normalize(piece) not in original:
                    kind = "My question" if piece.endswith(("?", "？")) else "My take"
                    add_judgment(r["title"], piece, when, kind)
        return append_entry(CFG["user"], f"📖 [[{safe_name(r['title'])}]] · {text}", None, when,
                            source="text" if typed else "voice")
    return append_entry(CFG["user"], f"💭 {text}", None, when, source="text" if typed else "voice")


def add_judgment(title: str, text: str, when: dt.datetime, kind: str = "My take") -> bool:
    """One line in Reading/<title>.md; skipped if the same words are already there."""
    f = reading_note(title)
    text = " ".join(text.split())
    prefix = re.escape(kind + ": ")
    legacy = {"My take": "我的判断：", "My question": "我的问题："}.get(kind)
    if legacy:
        prefix = f"(?:{prefix}|{legacy})"
    pattern = rf"^- \*\*[^*]+\*\* · {prefix}(.+?)(?: \(\[\[[^\]]+\]\]\))?$"
    have = re.findall(pattern, f.read_text(encoding="utf-8"), re.M)
    if not text or any(t.strip().casefold() == text.casefold() for t in have):
        return False
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(f"\n- **{when.strftime('%Y-%m-%d %H:%M')}** · {kind}: {text} ([[{day_str(when.date())}]])\n")
    if kind == "Needs review":
        return True
    emit("take.added", note=str(f), title=title, kind=kind, text=text, at=when.strftime("%Y-%m-%d %H:%M"))
    return True


# things whisper says when it hears silence / breathing / room noise
HALLUCINATIONS = re.compile(
    r"^(是一切的|谢谢(大家|观看|收看)?|请不吝点赞.*|字幕.*|明镜.*|订阅.*|感谢.*观看.*|嗯+|啊+|"
    r"thank(s| you)( (so much|very much))?( for watching)?|you|bye|okay)[\s。.,，!！?？]*$", re.I)


def _clean(text: str) -> str:
    text = " ".join(line.strip() for line in text.splitlines() if line.strip())
    # whisper hallucinations on silence
    if re.fullmatch(r"[\s\.\[\]\(\)a-zA-Z_ ]*(BLANK_AUDIO|silence|Music)[\s\.\]\)]*", text, re.I):
        return ""
    if not re.search(r"[A-Za-z0-9\u3400-\u9fff]", text) or HALLUCINATIONS.match(text.strip()):
        return ""
    # echo of the whisper prompt / looping output (Chinese song-credit lines, "tmux, tmux, tmux")
    if re.match(r"^\s*(作词|作曲|词曲|编曲)", text) or re.search(r"(\b\S+\b)([,，\s]+\1\b){2,}", text):
        return ""
    return text


def speech_seconds(wav: Path) -> float:
    """Rough amount of real voice in a 16 kHz mono wav (energy gate before whisper)."""
    try:
        import wave
        import numpy as np
        with wave.open(str(wav)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
            rate = w.getframerate()
        n = int(rate * 0.03)
        if len(x) < n:
            return 0.0
        rms = np.sqrt((x[: len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1))
        thr = max(np.percentile(rms, 20) * 3, 0.01)
        return float((rms > thr).sum() * 0.03)
    except Exception:
        return 99.0  # can't tell: let whisper decide


def transcribe_server(wav: Path, url: str) -> str:
    """POST to a running whisper-server (model stays loaded, ~10x faster)."""
    boundary = "stanley" + os.urandom(8).hex()
    fields = {"response_format": "verbose_json", "language": CFG["language"],
              "prompt": whisper_prompt(), "temperature": "0.0"}
    body = b""
    for k, v in fields.items():
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.wav\"\r\n"
             "Content-Type: audio/wav\r\n\r\n").encode() + wav.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read())
    segs = d.get("segments")
    if segs is None:
        return _clean(d.get("text", ""))
    # drop low-confidence segments (typical of hallucinated text on noise)
    keep = [s["text"] for s in segs
            if s.get("avg_logprob", 0) > -1.0 and s.get("no_speech_prob", 0) < 0.6 and _clean(s["text"])]
    return _clean(" ".join(t.strip() for t in keep))


def transcribe(wav: Path) -> str:
    url = os.environ.get("STANLEY_WHISPER_URL")
    if url:
        try:
            return transcribe_server(wav, url)
        except Exception as e:  # fall back to the CLI
            print(f"whisper-server failed ({e}); using whisper-cli", file=sys.stderr)
    cmd = [CFG["whisper_bin"], "-m", compat.native_path(CFG["whisper_model"]), "-l", CFG["language"],
           "-np", "-nt", "-f", compat.native_path(wav)]
    if compat.ascii_only(whisper_prompt()).strip():
        cmd += ["--prompt", compat.ascii_only(whisper_prompt())]
    if Path(CFG["vad_model"]).exists():
        cmd += ["--vad", "-vm", compat.native_path(CFG["vad_model"])]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"whisper failed: {r.stderr[-500:]}")
    return _clean(r.stdout)


REC_DIR = Path(os.environ.get("STANLEY_REC_DIR", str(Path(__file__).resolve().parent / "recordings")))
STATE_DIR = Path(os.environ.get("STANLEY_STATE_DIR") or Path(__file__).resolve().parent / ".state")
PRACTICE = VAULT / "Practice"
REC_DAYS = int(os.environ.get("STANLEY_REC_DAYS", "7"))


def practice_on() -> bool:
    if os.environ.get("STANLEY_PRACTICE") in ("0", "1"):
        return os.environ["STANLEY_PRACTICE"] == "1"
    return (STATE_DIR / "practice").exists()


def set_practice(on: bool) -> None:
    STATE_DIR.mkdir(exist_ok=True)
    f = STATE_DIR / "practice"
    f.touch() if on else f.unlink(missing_ok=True)


# ------------------------------------------------------------- reply language ----
# Which language Stanley / the panel / the agent answer in: "auto" (follow what the user spoke),
# "zh" (always Mandarin) or "en" (always English). Speech recognition stays on auto either way,
# so the user can keep speaking whatever mix they like.
LANGS = ("auto", "zh", "en")


def reply_lang() -> str:
    try:
        v = (STATE_DIR / "lang").read_text().strip()
    except OSError:
        return "auto"
    return v if v in LANGS else "auto"


def set_reply_lang(v: str) -> str:
    v = v if v in LANGS else "auto"
    STATE_DIR.mkdir(exist_ok=True)
    (STATE_DIR / "lang").write_text(v)
    return v


def lang_rule(who: str = "you") -> str:
    """Instruction appended to prompts; empty in auto mode (prompts already say 'match the user')."""
    return {
        "zh": (f"LANGUAGE: {who} must reply in natural spoken Mandarin Chinese (Simplified), whatever language "
               f"{CFG['user']} speaks. Keep product names, tickers and technical terms in English only where "
               "Chinese speakers normally say them in English. This overrides any other language rule."),
        "en": (f"LANGUAGE: {who} must reply in English, whatever language {CFG['user']} speaks. "
               "This overrides any other language rule."),
    }.get(reply_lang(), "")


def out_lang() -> str:
    """The language generated text should be in, as words for a prompt."""
    return {"en": "English", "zh": "natural Simplified Chinese (keep English terms Chinese speakers use as-is)"}.get(
        reply_lang(), f"the language {CFG['user']} mostly used (Chinese, English, or the same mix)")


def prune_recordings(days: int = REC_DAYS) -> int:
    """Delete everyday recordings older than N days (practice recordings are kept)."""
    if not REC_DIR.exists():
        return 0
    cutoff = dt.datetime.now().timestamp() - days * 86400
    n = 0
    for f in REC_DIR.rglob("*"):
        if f.is_file() and f.stat().st_mtime < cutoff:
            f.unlink(); n += 1
    for d in sorted(REC_DIR.glob("*"), reverse=True):
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
    return n


def keep_audio(wav: Path, when: dt.datetime) -> Path | None:
    """Save the recording outside the daily note. Normal mode: recordings/ (auto-deleted
    after REC_DAYS). Practice mode: vault Practice/audio/ (kept, analysed)."""
    if not CFG["keep_audio"]:
        return None
    base = PRACTICE / "audio" if practice_on() else REC_DIR
    dst = base / day_str(when.date()) / f"{when.strftime('%H%M%S')}.m4a"
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(wav),
                    "-c:a", "aac", "-b:a", "48k", "-y", str(dst)], check=True)
    prune_recordings()
    return dst


def after_heard(wav: Path, text: str, when: dt.datetime) -> None:
    """Store audio; in practice mode also analyse it and refresh today's feedback note."""
    saved = keep_audio(wav, when)
    if practice_on():
        import practice
        practice.record(wav, text, when, saved)


def heard(wav: Path, when: dt.datetime) -> str:
    text = transcribe(wav)
    if not text:
        print("(nothing heard)")
        return ""
    path = append_entry(CFG["user"], text, None, when, source="voice")
    after_heard(wav, text, when)
    print(f"📝 {text}\n   → {path}")
    return text


# ------------------------------------------------------------- commands ----
def cmd_listen(_a) -> str:
    when = dt.datetime.now()
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "in.wav"
        record_until_enter(wav)
        if not wav.exists() or wav.stat().st_size < 8000:
            print("(too short)")
            return ""
        return heard(wav, when)


def cmd_loop(a) -> None:
    print("Stanley loop. Enter = start recording, Enter again = stop. Ctrl-C to quit.")
    try:
        while True:
            input("\n⏎  start ")
            cmd_listen(a)
    except (KeyboardInterrupt, EOFError):
        print("\nbye")


def cmd_transcribe(a) -> None:
    src = Path(a.file).expanduser()
    when = dt.datetime.fromtimestamp(src.stat().st_mtime) if a.mtime else dt.datetime.now()
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "in.wav"
        to_wav16k(src, wav)
        heard(wav, when)


def read_text(parts: list[str]) -> str:
    return " ".join(parts) if parts else sys.stdin.read()


def cmd_log(a) -> None:
    path = append_entry(a.who or CFG["user"], read_text(a.text))
    print(path)


CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")


def voice_pref() -> dict:
    """Current avatar's voices ({"en": phonon voice, "zh": macOS say voice}), set by the page."""
    try:
        return json.loads((STATE_DIR / "voice.json").read_text())
    except Exception:
        return {}


def set_voice_pref(en: str | None, zh: str | None) -> None:
    STATE_DIR.mkdir(exist_ok=True)
    (STATE_DIR / "voice.json").write_text(json.dumps({"en": en, "zh": zh}))


_say_voices: set[str] | None = None


def say_voices() -> set[str]:
    """Voice names macOS `say` has installed (cached; restart picks up newly downloaded voices).
    On Windows: the installed Windows voices (SAPI), which stand in for `say` there."""
    global _say_voices
    if _say_voices is None and compat.IS_WIN:
        _say_voices = {name for name, _ in compat.sapi_voices()}
    if _say_voices is None:
        try:
            out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
            _say_voices = {m.group(1) for m in re.finditer(r"^(.+?)\s+[a-z]{2,3}_[A-Za-z0-9]+\s+#", out, re.M)}
        except Exception:
            _say_voices = set()
    return _say_voices


_kokoro_seen = (0.0, False)


def kokoro_up() -> bool:
    """Is the Kokoro sidecar answering? (checked at most every 20 s)"""
    global _kokoro_seen
    t, ok = _kokoro_seen
    if time.time() - t > 20:
        try:
            urllib.request.urlopen(CFG["kokoro_url"] + "/", timeout=1).read()
            ok = True
        except Exception:
            ok = False
        _kokoro_seen = (time.time(), ok)
    return ok


def zh_voice_chain(spec: str | None) -> list[str]:
    """'kokoro:zm_010|Han (Premium)|Tingting' -> the usable voices in order: Kokoro ones while its
    sidecar is up, then macOS voices that are installed (`say -v Tingting` matches
    'Tingting (Chinese (China mainland))' too). Always ends with a voice that exists."""
    have, out = say_voices(), []
    for v in [x.strip() for x in (spec or "").split("|") if x.strip()] + [CFG["zh_voice"], "Tingting"]:
        if v.startswith("kokoro:"):
            if kokoro_up():
                out.append(v)
        elif not have or v in have or any(h.startswith(v + " (") for h in have):
            out.append(v)
    return out or ["Tingting"]


def pick_zh_voice(spec: str | None) -> str:
    return zh_voice_chain(spec)[0]


def kokoro_wav(text: str, voice: str, speed: float = 1.0) -> bytes:
    body = json.dumps({"text": text, "voice": voice, "speed": speed}).encode()
    req = urllib.request.Request(CFG["kokoro_url"] + "/tts", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def say_wav(text: str, voice: str | None = None) -> bytes:
    """macOS `say` for Chinese lines (phonon has no Chinese voice). Kept for callers; tts_wav is the way."""
    with tempfile.TemporaryDirectory() as td:
        aiff = Path(td) / "s.aiff"
        chain = zh_voice_chain(voice or voice_pref().get("zh"))
        for v in chain:
            if v.startswith("kokoro:"):
                try:
                    return kokoro_wav(text, v[7:])
                except Exception as e:
                    print(f"kokoro failed ({e}); falling back to macOS voice", file=sys.stderr)
                    global _kokoro_seen
                    _kokoro_seen = (time.time(), False)
                continue
            break
        else:
            v = "Tingting"
        if compat.IS_WIN:
            return _say_only_wav(text, v)
        subprocess.run(["say", "-v", v, "-o", str(aiff), " " + text], check=True)  # never read as an option
        p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(aiff),
                            "-ac", "1", "-ar", "24000", "-f", "wav", "pipe:1"],
                           capture_output=True, check=True)
        return p.stdout


def _wav(raw: bytes) -> bytes:
    """Any audio a voice returns -> a WAV the browser plays (header fixed via ffmpeg)."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
                        "-ac", "1", "-ar", "24000", "-f", "wav", "pipe:1"], input=raw, capture_output=True, check=True)
    return p.stdout


def phonon_wav(text: str, voice: str) -> bytes:
    body = json.dumps({"model": CFG["tts_model"], "input": text[:4000], "voice": voice or CFG["tts_voice"]}).encode()
    req = urllib.request.Request(f"{CFG['ollama']}/v1/audio/speech", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return _wav(r.read())


def _say_ok(v: str, zh: bool = False) -> bool:
    if compat.IS_WIN:
        return compat.sapi_pick(v, zh) is not None
    if not shutil.which("say"):
        return False
    have = say_voices()
    return not have or v in have or any(h.startswith(v + " (") for h in have)


def _say_only_wav(text: str, voice: str) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        if compat.IS_WIN:  # Windows' own voices; a macOS name like Tingting means "a Chinese voice"
            wav = Path(td) / "s.wav"
            compat.sapi_wav(text, compat.sapi_pick(voice, bool(CJK.search(text))) or "", wav)
            return _wav(wav.read_bytes())
        aiff = Path(td) / "s.aiff"
        subprocess.run(["say", "-v", voice, "-o", str(aiff), " " + text], check=True)  # never read as an option
        return _wav(aiff.read_bytes())


def voice_chain(text: str, voice: str | None = None, zh_voice: str | None = None) -> list[tuple[str, str]]:
    """The voices to try for this line, in order. Lines with Chinese use the Chinese chain
    (phonon is EN/EU only); everything else the English one. See adapters.py for the engines."""
    en_default = adapters.voice_chain(CFG["tts_voice"], False, [])  # STANLEY_TTS_VOICE may be a chain too
    if compat.IS_WIN:
        en_default.append(("say", ""))  # Windows' default voice, when Ollama isn't running
    if CJK.search(text):
        chain = adapters.voice_chain(zh_voice or voice_pref().get("zh"), True, [CFG["zh_voice"], "Tingting"])
        return chain + [v for v in en_default if v not in chain]  # last resort, when nothing Chinese works
    chain = adapters.voice_chain(voice or voice_pref().get("en"), False, [])
    return chain + [v for v in en_default if v not in chain]


def tts_wav(text: str, voice: str | None = None, zh_voice: str | None = None) -> bytes:
    """Speak one line with the first voice in its chain that works (kokoro / say / phonon / openai / cmd)."""
    global _kokoro_seen
    errors = []
    lang = "zh" if CJK.search(text) else "en"
    for engine, arg in voice_chain(text, voice, zh_voice):
        try:
            if engine == "kokoro":
                if not kokoro_up():
                    continue
                return kokoro_wav(text, arg)
            if engine == "say":
                if not _say_ok(arg, lang == "zh"):
                    continue
                return _say_only_wav(text, arg)
            if engine == "phonon":
                return phonon_wav(text, arg)
            if engine == "openai":
                return _wav(adapters.openai_tts(text, arg))
            if engine == "cmd":
                name, _, v = arg.partition("/")
                return _wav(adapters.cmd_tts(name, text, v, lang))
        except Exception as e:
            if engine == "kokoro":
                _kokoro_seen = (time.time(), False)
            errors.append(f"{engine}:{arg}: {e}")
            print(f"voice {engine}:{arg} failed ({e}); trying the next one", file=sys.stderr)
    raise RuntimeError("no voice worked: " + ("; ".join(errors) or "none available"))


def speak(text: str, voice: str) -> None:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(tts_wav(text, voice))
    compat.play_wav(Path(f.name))
    Path(f.name).unlink(missing_ok=True)



def cmd_say(a) -> None:
    text = read_text(a.text).strip()
    if not text:
        return
    append_entry(CFG["agent"], text, source="tts")
    if not a.quiet:
        speak(text, a.voice)


def cmd_summarize(a) -> None:
    d = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
    path = note_path(d)
    if not path.exists():
        sys.exit(f"no note for {d}")
    content = path.read_text(encoding="utf-8")
    body = content.split("## Conversation", 1)[-1]
    prompt = (
        "You summarize a day's conversation log. Reply with JSON only: "
        '{"summary": "<1-2 sentences, same language mix as the log>", '
        '"topics": ["<3-8 short noun-phrase topics, Title Case, usable as note names>"]}\n\n'
        + body[-12000:]
    )
    raw = llm(prompt, "You output only valid JSON, nothing else.", kind="summary")
    out = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
    summary = str(out.get("summary", "")).replace("\n", " ").replace('"', "'").strip()
    topics = [re.sub(r"[\[\]|#^:/\\]", "", str(t)).strip() for t in out.get("topics", [])]
    topics = [t for t in topics if t]
    links = ", ".join(f'"[[{t}]]"' for t in topics)
    content = re.sub(r"^summary:.*$", f'summary: "{summary}"', content, count=1, flags=re.M)
    content = re.sub(r"^topics:.*$", f"topics: [{links}]", content, count=1, flags=re.M)
    section = "\n## Summary\n" + summary + "\n\nTopics: " + " · ".join(f"[[{t}]]" for t in topics) + "\n"
    content = re.sub(r"\n## Summary\n.*?(?=\n## |\Z)", "", content, flags=re.S)
    content = content.replace("\n## Conversation", section + "\n## Conversation", 1)
    path.write_text(content, encoding="utf-8")
    print(f"{summary}\n{topics}\n→ {path}")


# ------------------------------------------------------------ claude ----
def _claude_cmd(system: str, prompt: str, stream: bool, model: str = "") -> list[str]:
    # No tools at all (no shell, no files, no MCP, no settings/hooks from disk): Stanley only talks.
    cmd = [*compat.tool("claude"), "-p", "--model", model or CFG["llm_model"], "--system-prompt", system, "--tools", "",
           "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--no-session-persistence",
           "--setting-sources", "", "--permission-mode", "default"]
    if stream:
        cmd += ["--output-format", "stream-json", "--include-partial-messages", "--verbose"]
    return cmd + ["\n" + prompt]  # leading newline: what you said is never read as a CLI option


# ------------------------------------------------------------------ usage / cost ----
# Every Claude call made by Stanley is logged to .state/usage.jsonl with tokens and the
# API-equivalent cost the CLI reports (total_cost_usd). On a Claude subscription nothing
# extra is billed; the number shows what the same calls would cost on the API.
USAGE_LOG = Path(__file__).resolve().parent / ".state" / "usage.jsonl"
_usage_lock = threading.Lock()


def record_usage(kind: str, result: dict) -> None:
    u = result.get("usage") or {}
    row = {"ts": dt.datetime.now().isoformat(timespec="seconds"), "kind": kind,
           "model": ",".join((result.get("modelUsage") or {}).keys()) or CFG["llm_model"],
           "in": u.get("input_tokens", 0), "out": u.get("output_tokens", 0),
           "cache_w": u.get("cache_creation_input_tokens", 0), "cache_r": u.get("cache_read_input_tokens", 0),
           "usd": round(float(result.get("total_cost_usd") or 0), 6)}
    with _usage_lock:
        USAGE_LOG.parent.mkdir(exist_ok=True)
        with open(USAGE_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")


def brain_for(kind: str = "other") -> tuple[str, str]:
    """Which AI answers this kind of call: STANLEY_BRAIN_<KIND>, else STANLEY_BRAIN, else Claude."""
    spec = os.environ.get("STANLEY_BRAIN_" + re.sub(r"[^A-Z0-9]", "_", kind.upper()), "") or CFG["brain"]
    engine, arg = adapters.parse(spec, adapters.BRAIN_ENGINES, "claude")
    if engine == "claude":
        arg = arg or CFG["llm_model"]
    return engine, arg


def _record_other(kind: str, engine: str, arg: str, usage: dict) -> None:
    record_usage(kind, {"usage": {"input_tokens": usage.get("in", 0), "output_tokens": usage.get("out", 0)},
                        "modelUsage": {f"{engine}:{arg}": {}}, "total_cost_usd": 0})


def llm(prompt: str, system: str = "You are a concise assistant.", kind: str = "other") -> str:
    """One-shot text completion with the configured brain (Claude Haiku through the CLI by default)."""
    engine, arg = brain_for(kind)
    if engine != "claude":
        usage: dict = {}
        out = "".join(adapters.brain_stream(engine, arg, system, prompt, kind=kind,
                                            ollama_host=CFG["ollama"], usage=usage))
        _record_other(kind, engine, arg, usage)
        return out.strip()
    cmd = _claude_cmd(system, prompt, False, arg)
    cmd[-1:-1] = ["--output-format", "json"]
    # stdin closed: `claude -p` appends whatever it can read from stdin to the prompt
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd=tempfile.gettempdir(),
                       stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-300:] or "claude failed")
    try:
        d = json.loads(r.stdout)
    except json.JSONDecodeError:
        return r.stdout.strip()
    record_usage(kind, d)
    return str(d.get("result", "")).strip()


def llm_stream(prompt: str, system: str, cancelled=lambda: False, kind: str = "chat"):
    """Yield text deltas from the configured brain as they arrive; stops if cancelled()."""
    engine, arg = brain_for(kind)
    if engine != "claude":
        usage: dict = {}
        yield from adapters.brain_stream(engine, arg, system, prompt, kind=kind, ollama_host=CFG["ollama"],
                                         usage=usage, cancelled=cancelled)
        _record_other(kind, engine, arg, usage)
        return
    p = subprocess.Popen(_claude_cmd(system, prompt, True, arg), stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, text=True, cwd=tempfile.gettempdir())
    try:
        for line in p.stdout:
            if cancelled():
                return
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("type") == "result":
                record_usage(kind, e)
                continue
            ev = e.get("event", {}) if e.get("type") == "stream_event" else {}
            if ev.get("type") == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                yield ev["delta"]["text"]
    finally:
        if p.poll() is None:
            p.kill()


def cmd_practice(a) -> None:
    if a.action in ("on", "off"):
        set_practice(a.action == "on")
    if a.action == "report":
        import practice
        d = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
        print(practice.write_report(d, coach=True))
        return
    print("practice mode:", "on" if practice_on() else "off")


def main() -> None:
    ap = argparse.ArgumentParser(prog="stanley", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("listen").set_defaults(fn=cmd_listen)
    sp.add_parser("loop").set_defaults(fn=cmd_loop)
    t = sp.add_parser("transcribe"); t.add_argument("file")
    t.add_argument("--mtime", action="store_true", help="timestamp entry with file mtime")
    t.set_defaults(fn=cmd_transcribe)
    l = sp.add_parser("log"); l.add_argument("-w", "--who"); l.add_argument("text", nargs="*")
    l.set_defaults(fn=cmd_log)
    s = sp.add_parser("say"); s.add_argument("-v", "--voice"); s.add_argument("-q", "--quiet", action="store_true")
    s.add_argument("text", nargs="*"); s.set_defaults(fn=cmd_say)
    m = sp.add_parser("summarize"); m.add_argument("date", nargs="?"); m.set_defaults(fn=cmd_summarize)
    pr = sp.add_parser("practice", help="on | off | status | report [DATE]")
    pr.add_argument("action", choices=["on", "off", "status", "report"])
    pr.add_argument("date", nargs="?")
    pr.set_defaults(fn=cmd_practice)
    sp.add_parser("today").set_defaults(fn=lambda a: print(note_path(dt.date.today())))
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    compat.ensure_utf8()
    main()
