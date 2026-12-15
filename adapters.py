"""Plug-and-play backends: bring your own AI (the Brain) and your own voice (the Mouth).

A backend is named by a short spec string, "<engine>:<arg>":

  Brain (who writes the replies; it only ever gets text, never tools)
    claude:<model>       Claude through the Claude Code CLI (the default, e.g. claude:claude-haiku-5-5)
    ollama:<model>       a local model through Ollama (e.g. ollama:qwen3:8b)
    openai:<model>       any OpenAI-compatible chat endpoint (OpenAI, LM Studio, vLLM, OpenRouter, ...)
    cmd:<name>           your own program in ~/.config/stanley/adapters/ (see docs/PLUGINS.md)

  Voice (who speaks the replies). A voice setting is a chain "a|b|c": the first one that works wins.
    phonon:<voice>       Ollama phonon (a bare name in an English chain means this)
    kokoro:<voice>       the Kokoro sidecar (scripts/get-kokoro.sh)
    say:<voice>          macOS `say` (a bare name in a Chinese chain means this)
    openai:<voice>       any OpenAI-compatible /audio/speech endpoint
    cmd:<name>           your own program in ~/.config/stanley/adapters/

Where a backend lives (a URL, an API key, a program) is set only by you, in the environment or .env.
Persona cards and the page name engines and voices but can never point Stanley at a new URL or a
program outside the adapters folder: a persona pack or a vault shared with you must not be able to
send your words somewhere else or run code on your machine.

Stdlib only; this module does not import stanley.py.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path

import compat

ADAPTERS_DIR = Path(os.environ.get("STANLEY_ADAPTERS_DIR",
                                   str(Path.home() / ".config/stanley/adapters")))
OPENAI_BASE = os.environ.get("STANLEY_OPENAI_BASE", "https://api.openai.com/v1").rstrip("/")
OPENAI_TTS_BASE = os.environ.get("STANLEY_OPENAI_TTS_BASE", OPENAI_BASE).rstrip("/")
OPENAI_TTS_MODEL = os.environ.get("STANLEY_OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
CMD_TIMEOUT = 300

BRAIN_ENGINES = ("claude", "ollama", "openai", "cmd")
VOICE_ENGINES = ("phonon", "kokoro", "say", "openai", "cmd")
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


class AdapterError(RuntimeError):
    pass


def parse(spec: str, engines: tuple[str, ...], bare: str) -> tuple[str, str]:
    """'ollama:qwen3:8b' -> ('ollama', 'qwen3:8b'); a spec with no known engine -> (bare, spec)."""
    spec = (spec or "").strip()
    head, sep, rest = spec.partition(":")
    if sep and head in engines:
        return head, rest.strip()
    return bare, spec


def openai_key() -> str:
    return os.environ.get("STANLEY_OPENAI_KEY") or os.environ.get("OPENAI_API_KEY") or ""


def _headers() -> dict:
    h = {"Content-Type": "application/json"}
    if openai_key():
        h["Authorization"] = "Bearer " + openai_key()
    return h


def resolve_cmd(name: str) -> Path:
    """A `cmd:` backend is a program by bare name in ADAPTERS_DIR, and nothing else: no paths."""
    if not _NAME.match(name or ""):
        raise AdapterError(f"cmd adapter name {name!r}: use a bare file name from {ADAPTERS_DIR}")
    p = ADAPTERS_DIR / name
    if not compat.is_runnable(p):
        raise AdapterError(f"no executable adapter {p}")
    return p


def _json_lines(resp):
    for raw in resp:
        line = raw.decode("utf-8", "replace").strip()
        if line:
            yield line


# ------------------------------------------------------------------ brain ----
# Every brain gets exactly the same two strings, system and prompt, and returns text. None of them
# is given tools. `usage` is a dict the caller logs (tokens when the backend reports them).

def ollama_stream(host: str, model: str, system: str, prompt: str, usage: dict, cancelled=lambda: False):
    body = json.dumps({"model": model, "stream": True, "messages": [
        {"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(host.rstrip("/") + "/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=CMD_TIMEOUT) as r:
        for line in _json_lines(r):
            if cancelled():
                return
            d = json.loads(line)
            if d.get("error"):
                raise AdapterError("ollama: " + str(d["error"]))
            t = (d.get("message") or {}).get("content") or ""
            if t:
                yield t
            if d.get("done"):
                usage.update({"in": d.get("prompt_eval_count", 0), "out": d.get("eval_count", 0)})


def openai_stream(model: str, system: str, prompt: str, usage: dict, cancelled=lambda: False):
    body = json.dumps({"model": model, "stream": True, "stream_options": {"include_usage": True},
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(OPENAI_BASE + "/chat/completions", data=body, headers=_headers())
    with urllib.request.urlopen(req, timeout=CMD_TIMEOUT) as r:
        for line in _json_lines(r):
            if cancelled():
                return
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                return
            d = json.loads(data)
            if d.get("usage"):
                u = d["usage"]
                usage.update({"in": u.get("prompt_tokens", 0), "out": u.get("completion_tokens", 0)})
            for ch in d.get("choices") or []:
                t = (ch.get("delta") or {}).get("content") or ""
                if t:
                    yield t


def cmd_stream(name: str, system: str, prompt: str, kind: str, cancelled=lambda: False):
    """Your own brain: JSON {"system","prompt","kind"} on stdin, the reply as text on stdout
    (streamed: whatever it prints is spoken as soon as a sentence is complete)."""
    p = subprocess.Popen(compat.script_argv(resolve_cmd(name)), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, cwd=str(ADAPTERS_DIR), start_new_session=True,
                         env={**os.environ, "STANLEY_ADAPTER": "brain"})
    try:
        p.stdin.write(json.dumps({"system": system, "prompt": prompt, "kind": kind},
                                 ensure_ascii=False).encode())
        p.stdin.close()
        while True:
            if cancelled():
                return
            chunk = p.stdout.read1(4096) if hasattr(p.stdout, "read1") else p.stdout.read(4096)
            if not chunk:
                break
            yield chunk.decode("utf-8", "replace")
        if p.wait(timeout=CMD_TIMEOUT) != 0:
            raise AdapterError(f"adapter {name} exited {p.returncode}: "
                               + p.stderr.read().decode("utf-8", "replace")[-300:])
    finally:
        if p.poll() is None:
            p.kill()
        p.stdout.close()
        p.stderr.close()


def brain_stream(engine: str, arg: str, system: str, prompt: str, *, kind: str, ollama_host: str,
                 usage: dict, cancelled=lambda: False):
    if engine == "ollama":
        return ollama_stream(ollama_host, arg, system, prompt, usage, cancelled)
    if engine == "openai":
        return openai_stream(arg, system, prompt, usage, cancelled)
    if engine == "cmd":
        return cmd_stream(arg, system, prompt, kind, cancelled)
    raise AdapterError(f"unknown brain engine {engine!r} (use one of {', '.join(BRAIN_ENGINES)})")


# ------------------------------------------------------------------ voice ----

def openai_tts(text: str, voice: str) -> bytes:
    body = json.dumps({"model": OPENAI_TTS_MODEL, "voice": voice or "alloy", "input": text[:4000],
                       "response_format": "wav"}).encode()
    req = urllib.request.Request(OPENAI_TTS_BASE + "/audio/speech", data=body, headers=_headers())
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def cmd_tts(name: str, text: str, voice: str, lang: str) -> bytes:
    """Your own voice: JSON {"text","voice","lang"} on stdin, WAV bytes on stdout."""
    r = subprocess.run(compat.script_argv(resolve_cmd(name)), input=json.dumps(
        {"text": text, "voice": voice, "lang": lang}, ensure_ascii=False).encode(),
        capture_output=True, timeout=120, cwd=str(ADAPTERS_DIR),
        env={**os.environ, "STANLEY_ADAPTER": "voice"})
    if r.returncode != 0 or not r.stdout:
        raise AdapterError(f"adapter {name} exited {r.returncode}: "
                           + r.stderr.decode("utf-8", "replace")[-300:])
    return r.stdout


def voice_chain(spec: str | None, zh: bool, defaults: list[str]) -> list[tuple[str, str]]:
    """'kokoro:zf_046|Tingting' -> [('kokoro','zf_046'), ('say','Tingting'), ...defaults], deduplicated.
    A cmd voice may carry its own voice name after a '/': 'cmd:my-tts/alice'."""
    bare = "say" if zh else "phonon"
    out: list[tuple[str, str]] = []
    for s in [x.strip() for x in (spec or "").split("|") if x.strip()] + defaults:
        e = parse(s, VOICE_ENGINES, bare)
        if e not in out:
            out.append(e)
    return out


def list_adapters() -> list[str]:
    try:
        return sorted(p.name for p in ADAPTERS_DIR.iterdir()
                      if compat.is_runnable(p) and _NAME.match(p.name))
    except OSError:
        return []
