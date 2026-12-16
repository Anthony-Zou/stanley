#!/usr/bin/env python3
"""Stanley server: avatar page <-> whisper <-> Stanley's replies (claude -p, no tools) <-> voice.

  browser mic --POST /api/live or /api/note--> whisper --> vault log
      --> Stanley answers (live/panel) --> TTS --> SSE "speak" --> avatar plays audio, mouth follows it

Nothing here types into a terminal or runs an agent with tools: Stanley listens, writes notes
and talks.
Stdlib only. Run via ./up.sh, or directly: python3 server.py
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import ipaddress
import socket
import json
import os
import queue
import re
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import access_log
import compat
import decisions
import phone_switch
import live as live_mod
import reading as reading_mod
import stanley as S
PANEL_FLAG = S.STATE_DIR / "panel"  # keep PANEL on across server restarts
live_mod.panel_on = PANEL_FLAG.exists() and PANEL_FLAG.read_text().strip() == "1"

ROOT = Path(__file__).resolve().parent
AVATAR = ROOT / "avatar"
# Your own characters: any .vrm here shows up next to the bundled ones (outside the repo, so updates
# never touch it). Dropping a .vrm on this Mac's page saves it here.
CHARACTERS = Path(os.environ.get("STANLEY_CHARACTERS_DIR", str(Path.home() / ".config/stanley/characters")))
VRM_MAX = 200 * 1024 * 1024


def character_files() -> dict[str, Path]:
    """name -> file for every character: the bundled ones, then yours (yours win on a name clash)."""
    out = {f.name: f for f in (AVATAR / "models").glob("*.vrm")}
    try:
        out.update({f.name: f for f in CHARACTERS.glob("*.vrm") if f.is_file()})
    except OSError:
        pass
    return out


def save_character(name: str, data: bytes) -> str:
    """Keep a dropped .vrm in CHARACTERS. VRM files are glTF binaries: they start with b'glTF'."""
    name = re.sub(r"[^A-Za-z0-9 ._()-]", "_", Path(name).name).strip(" .") or "character.vrm"
    if not name.lower().endswith(".vrm"):
        raise ValueError("not a .vrm file")
    if not data.startswith(b"glTF") or len(data) > VRM_MAX:
        raise ValueError("not a VRM model (or larger than 200 MB)")
    CHARACTERS.mkdir(parents=True, exist_ok=True)
    (CHARACTERS / name).write_bytes(data)
    return name
PORT = int(os.environ.get("STANLEY_PORT", "7788"))
# Phone access (docs/phone-tunnel.md): scripts/tunnel.sh forwards https://stanley.<your domain> on your
# own server to this port on 127.0.0.1. It is opened only when a password is set, and every request
# on it needs the login. The local port stays open to this Mac only.
REMOTE_PORT = int(os.environ.get("STANLEY_REMOTE_PORT", "7789"))
_PW_FILE = S.STATE_DIR / "password"
PASSWORD = os.environ.get("STANLEY_PASSWORD", "") or (_PW_FILE.read_text().strip() if _PW_FILE.exists() else "")
SECRET = os.environ.get("STANLEY_SECRET", "") or (PASSWORD and hashlib.sha256(("stanley:" + PASSWORD).encode()).hexdigest())
COOKIE = "stanley_auth"
login_fail: dict[str, list[float]] = {}
WHISPER_PORT = int(os.environ.get("STANLEY_WHISPER_PORT", "8178"))

clients: list[queue.Queue] = []
clients_lock = threading.Lock()
audio_cache: dict[str, bytes] = {}
state = {"state": "idle"}


def broadcast(event: dict) -> None:
    if "state" in event:
        state["state"] = event["state"]
    if event.get("type") == "speak" and state.get("owner"):
        event = {**event, "owner": state["owner"]}  # only the page you're using plays it
    with clients_lock:
        for q in list(clients):
            q.put(event)


def say(line: str, log: bool = True, full: str | None = None) -> None:
    if not line:
        broadcast({"type": "status", "state": "idle"})
        return
    if log:
        entry = line
        if full and full.strip() != line:
            quoted = "\n".join("> " + l for l in full.strip().splitlines())
            entry += "\n\n> [!quote]- full reply\n" + quoted
        S.append_entry(S.CFG["agent"], entry, source="tts")
    try:
        wav = S.tts_wav(line)
    except Exception as e:
        broadcast({"type": "error", "text": f"TTS failed: {e}"})
        broadcast({"type": "said", "text": line, "state": "idle"})
        return
    aid = cache_audio(wav)
    broadcast({"type": "speak", "text": line, "audio": f"/api/audio/{aid}", "state": "speaking"})


def cache_audio(wav: bytes) -> str:
    aid = uuid.uuid4().hex[:12]
    audio_cache[aid] = wav
    while len(audio_cache) > 60:
        audio_cache.pop(next(iter(audio_cache)))
    return aid


# --------------------------------------------------------------- audio -----
def handle_utterance(raw: bytes, ctype: str, live: bool = False, note: bool = False) -> dict:
    when = dt.datetime.now()
    broadcast({"type": "status", "state": "thinking", "text": "transcribing…"})
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / ("in.webm" if "webm" in ctype else "in.audio")
        src.write_bytes(raw)
        wav = Path(td) / "in.wav"
        S.to_wav16k(src, wav)
        secs = S.speech_seconds(wav)
        text = S.transcribe(wav) if secs >= 0.4 else ""
        if not text:
            broadcast({"type": "status", "state": "idle", "text": "(nothing heard)"})
            return {"text": ""}
        logged_at = dt.datetime.now()  # log in arrival order so turns never appear out of order
        if note:
            S.append_thought(text, logged_at)
            spoken_note(text, logged_at)
        else:
            S.append_entry(S.CFG["user"], text, None, logged_at, source="voice")
        S.after_heard(wav, text, when)
    if note:  # notes mode: just capture, no reply
        broadcast({"type": "user", "text": text, "state": "listening", "note": True})
        return {"text": text}
    broadcast({"type": "user", "text": text, "state": "thinking", "live": True})
    live_mod.last_secs = secs
    threading.Thread(target=live_mod.respond, args=(text, broadcast, cache_audio), daemon=True).start()
    return {"text": text}


def import_reading(title: str, source: str) -> None:
    try:
        n = reading_mod.import_text(title, source)
        broadcast({"type": "reading", "reading": S.reading(), "status": reading_mod.status(), "text": f"(Source text imported, {n} characters)"})
    except Exception as e:
        broadcast({"type": "reading", "reading": S.reading(), "status": reading_mod.status(), "error": f"Could not import the source text: {e}"})


def spoken_note(text: str, when) -> None:
    """Notes mode, spoken: pick out your own remarks (not the report read aloud) in the background."""
    title = S.reading().get("title")
    if not title:
        return
    def run():
        n = reading_mod.log_spoken(text, when, title)
        broadcast({"type": "reading", "reading": S.reading(), "status": reading_mod.status(),
                   **({"text": f"(Saved {n} reading notes)"} if n else {})})
    threading.Thread(target=run, daemon=True).start()


def topic_day(raw_path: str):
    import datetime as dt
    q = urllib.parse.parse_qs(raw_path.split("?", 1)[1] if "?" in raw_path else "")
    try:
        return dt.date.fromisoformat(q["date"][0])
    except Exception:
        return dt.date.today()


def topics_view(p: dict) -> dict:
    """The day's topics for the page, with Obsidian links once they are written."""
    if not p:
        return {}
    out = {k: p.get(k) for k in ("date", "topics", "skip", "applied")}
    out["entries"] = {e["n"]: {"time": e["time"], "text": e["text"]} for e in p.get("entries", [])}
    if p.get("index"):
        out["index"] = obsidian_url(Path(p["index"]))
    for t in out["topics"] or []:
        f = reading_mod.spoken_file(t["title"])
        t["obsidian"] = obsidian_url(f) if p.get("applied") and f.exists() else None
        t["report"] = f.read_text(encoding="utf-8").split("\n---\n", 1)[-1].strip() if t["obsidian"] else None
        t["onepager"] = reading_mod.onepager_file(t["title"]).exists()
    return out


def obsidian_url(f: Path) -> str:
    vault = S.VAULT.parent
    rel = f.relative_to(vault).with_suffix("")
    return "obsidian://open?vault=" + urllib.parse.quote(vault.name) + "&file=" + urllib.parse.quote(str(rel))


def start_kokoro() -> subprocess.Popen | None:
    """Kokoro Chinese TTS sidecar, if scripts/get-kokoro.sh was run. Reuses one already running."""
    py = compat.venv_python(Path(__file__).resolve().parent / ".venv-kokoro")
    if S.kokoro_up() or not py.exists():
        return None
    log = open(tempfile.gettempdir() + "/stanley-kokoro.log", "w")
    p = subprocess.Popen([str(py), str(Path(__file__).resolve().parent / "scripts" / "kokoro_server.py")],
                         stdout=log, stderr=log)

    def wait():  # in the background: the server is usable (with macOS voices) while it loads
        for _ in range(120):
            if p.poll() is not None:
                print("kokoro did not start; see stanley-kokoro.log")
                return
            S._kokoro_seen = (0.0, False)
            if S.kokoro_up():
                print("kokoro ready (Chinese voices)")
                return
            time.sleep(0.5)
    threading.Thread(target=wait, daemon=True).start()
    return p


def start_whisper_server() -> subprocess.Popen | None:
    binp = Path(S.CFG["whisper_bin"]).with_name(compat.exe_name("whisper-server"))
    if not binp.exists():
        return None
    cmd = [str(binp), "-m", compat.native_path(S.CFG["whisper_model"]), "--host", "127.0.0.1",
           "--port", str(WHISPER_PORT), "-l", S.CFG["language"],
           "-bs", "5", "-bo", "5"]  # beam search: a bit slower, more accurate
    if Path(S.CFG["vad_model"]).exists():  # silero VAD: skip non-speech before decoding
        cmd += ["--vad", "-vm", compat.native_path(S.CFG["vad_model"])]
    log = open(tempfile.gettempdir() + "/stanley-whisper.log", "w")
    p = subprocess.Popen(cmd, stdout=log, stderr=log)
    url = f"http://127.0.0.1:{WHISPER_PORT}/inference"
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{WHISPER_PORT}/", timeout=1)
            os.environ["STANLEY_WHISPER_URL"] = url
            print(f"whisper-server ready on :{WHISPER_PORT}")
            return p
        except Exception:
            if p.poll() is not None:
                break
            time.sleep(0.5)
    print("whisper-server did not start; using whisper-cli")
    return p


# ---------------------------------------------------------------- auth -----
LOGIN_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Stanley</title>
<style>body{font:16px -apple-system,system-ui,sans-serif;background:#111;color:#eee;display:grid;place-items:center;height:100vh;margin:0}
form{display:flex;flex-direction:column;gap:12px;width:min(320px,86vw)}input,button{font:inherit;padding:12px;border-radius:10px;border:1px solid #444;background:#1c1c1c;color:#eee}
button{background:#e8e3d9;color:#111;border:0}p{color:#e66;min-height:1em;margin:0}</style></head>
<body><form method="post" action="/login"><h2>Stanley</h2><input type="password" name="password" placeholder="Password" autofocus
autocomplete="current-password" autocapitalize="off" autocorrect="off" spellcheck="false">
<button>Sign in</button><p>%s</p></form></body></html>"""


def auth_token() -> str:
    return hmac.new(SECRET.encode(), b"stanley-session-v1", hashlib.sha256).hexdigest()


def client_ip(h: BaseHTTPRequestHandler) -> str:
    # The proxy appends the address it saw as the LAST X-Forwarded-For entry; earlier entries are
    # whatever the caller sent, so they are not used (a caller could make up a new one per guess).
    return (h.headers.get("X-Forwarded-For") or h.client_address[0]).split(",")[-1].strip()


def too_many_fails(ip: str) -> bool:
    """8 wrong passwords from one address, or 30 from everyone, in 15 min: logins wait out the window."""
    now = time.time()
    for k in list(login_fail):
        login_fail[k] = [t for t in login_fail[k] if now - t < 900]
    return len(login_fail.get(ip, [])) >= 8 or sum(len(v) for v in login_fail.values()) >= 30


# What the phone port (the tunnel) may reach. Everything else answers 404 there; reading sources
# from the phone must be public web links, never a file on this Mac.
REMOTE_GET = {"/", "/index.html", "/avatars.js", "/api/events", "/api/lang", "/api/topics", "/api/pitch",
              "/api/usage", "/api/personas", "/api/models", "/api/look", "/api/state", "/api/ui"}
REMOTE_POST = {"/api/live", "/api/note", "/api/personas", "/api/panel", "/api/reading", "/api/reading/upload",
               "/api/reading/discuss", "/api/topics/propose", "/api/topics/apply", "/api/pitch/start",
               "/api/pitch/end", "/api/reading/finish", "/api/live/interrupt", "/api/text", "/api/look",
               "/api/voice", "/api/say", "/api/lang", "/api/practice", "/api/state"}


def remote_path_ok(method: str, path: str) -> bool:
    if method == "POST":
        return path in REMOTE_POST
    return path in REMOTE_GET or path.startswith("/api/audio/") or path.startswith("/models/")


def public_url(url: str) -> bool:
    """http(s) URL whose host is on the internet (not this Mac or the home network)."""
    try:
        u = urllib.parse.urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            return False
        return all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(u.hostname, None))
    except (OSError, ValueError):
        return False


# ---------------------------------------------------------------- http -----
class H(BaseHTTPRequestHandler):
    remote = False  # True on the phone-tunnel port

    def _authed(self) -> bool:
        if not PASSWORD:
            return True
        if not self.remote and self.client_address[0] in ("127.0.0.1", "::1"):
            return True
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE and hmac.compare_digest(v, auth_token()):
                return True
        return False

    def send_response(self, code, message=None):
        if self.remote:  # every answer on the phone port goes into the access log (.state/access.jsonl)
            try:
                self._log_access(code)
            except Exception:
                pass
        super().send_response(code, message)

    def _log_access(self, code: int) -> None:
        path, method = self.path.split("?", 1)[0], self.command
        if method == "POST" and path == "/login" and code in (303, 401):
            result = "login-ok" if code == 303 else "wrong-password"
        else:
            result = {401: "no-login", 403: "blocked-origin", 404: "not-found", 429: "locked"}.get(code)
            result = result or ("error" if code >= 500 else "login-page" if getattr(self, "_login_shown", False) else "ok")
        access_log.record(client_ip(self), self.headers.get("User-Agent", ""), method, path, result)

    def _login_page(self, msg: str = "", code: int = 200):
        self._login_shown = True
        b = (LOGIN_PAGE % msg).encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _do_login(self):
        ip = client_ip(self)
        if too_many_fails(ip):
            return self._login_page("Too many tries. Try again in 15 minutes.", 429)
        form = urllib.parse.parse_qs(self._body().decode("utf-8", "ignore"))
        if hmac.compare_digest(form.get("password", [""])[0].strip().encode(), PASSWORD.encode()):
            login_fail.pop(ip, None)
            self.send_response(303)
            self.send_header("Set-Cookie", f"{COOKIE}={auth_token()}; Path=/; Max-Age=2592000; HttpOnly; Secure; SameSite=Strict")
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        login_fail.setdefault(ip, []).append(time.time())
        time.sleep(1)
        return self._login_page("Wrong password.", 401)

    def _remote_denied(self, method: str, path: str) -> bool:
        """On the phone port: only the allowlist, and POSTs only from the page itself. True = refused (sent)."""
        if not self.remote:
            return False
        origin = self.headers.get("Origin")
        if method == "POST" and origin and urllib.parse.urlparse(origin).netloc != self.headers.get("Host", ""):
            self._json({"error": "forbidden"}, 403)
            return True
        if not remote_path_ok(method, path):
            self._json({"error": "not found"}, 404)
            return True
        return False

    def _decision(self, action):
        host = self.headers.get("Host", "")
        if (self.remote or self.client_address[0] not in ("127.0.0.1", "::1")
                or host.split(":")[0] not in ("localhost", "127.0.0.1")
                or self.headers.get("Origin") != "http://" + host
                or self.headers.get("Content-Type", "").split(";")[0] != "application/json"):
            return self._json({"error": "Local page only"}, 403)
        try:
            if not 0 < int(self.headers.get("Content-Length", "0")) <= 65536:
                return self._json({"error": "Invalid request size"}, 400)
            data = json.loads(self._body())
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object")
            if action == "list":
                entries, skipped = decisions.scan(S.VAULT)
                changed = [versions[-1]["id"] for versions in entries
                           if any((a["state"], a["choice"]) != (b["state"], b["choice"])
                                  for a, b in zip(versions, versions[1:]))]
                return self._json({"items": [versions[-1] for versions in entries],
                                   "skipped": skipped, "changed": changed})
            if action == "recall":
                return self._json(decisions.recall(S.VAULT, data.get("query"), data.get("id")))
            if action == "history":
                return self._json({"items": decisions.history(S.VAULT, data.get("id"))})
            if action == "draft":
                return self._json(decisions.draft(S.VAULT, data))
            if action == "confirm":
                if data.get("confirmed") is not True:
                    raise ValueError("Confirmation required")
                return self._json(decisions.confirm(S.VAULT, data))
            return self._json({"error": "Unknown action"}, 404)
        except decisions.Conflict as e:
            return self._json({"error": str(e)}, 409)
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except OSError:
            return self._json({"error": "Cannot access decision files"}, 500)

    def _phone_switch(self):
        """Only from Stanley's own page on this Mac: same origin, JSON (so another site can't post it)."""
        host = self.headers.get("Host", "")
        origin = urllib.parse.urlparse(self.headers.get("Origin", "")).netloc
        local = host.split(":")[0] in ("localhost", "127.0.0.1") and self.client_address[0] in ("127.0.0.1", "::1")
        if not local or origin != host or "application/json" not in self.headers.get("Content-Type", ""):
            return self._json({"error": "forbidden"}, 403)
        on = bool(json.loads(self._body() or b"{}").get("on"))
        try:
            st = phone_switch.set_on(on)
        except RuntimeError as e:
            return self._json({"error": str(e)}, 409)
        access_log.record(access_log.THIS_MAC, self.headers.get("User-Agent", ""), "POST", "/api/phone",
                          "phone-on" if on else "phone-off")
        return self._json(st)

    def _gate(self, path: str) -> bool:
        """True when the request may go on; otherwise the login page (or a 401 for /api/) was sent."""
        if self._authed():
            return True
        if path.startswith("/api/"):
            self._json({"error": "login required"}, 401)
        else:
            self._login_page()
        return False

    def log_message(self, fmt, *args):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _body(self) -> bytes:
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/healthz":
            return self._json({"ok": True})
        if not self._gate(path):
            return
        if self._remote_denied("GET", path):
            return
        if path == "/api/events":
            return self._sse()
        if path.startswith("/api/audio/"):
            wav = audio_cache.get(path.rsplit("/", 1)[-1])
            if not wav:
                return self._json({"error": "gone"}, 404)
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(wav)))
            self.end_headers()
            self.wfile.write(wav)
            return
        if path == "/api/lang":
            return self._json({"lang": S.reply_lang()})
        if path == "/api/topics":
            import topics
            return self._json(topics_view(topics.load(topic_day(self.path))))
        if path == "/api/pitch":
            import pitch
            return self._json(pitch.public())
        if path == "/api/usage":
            import usage
            return self._json(usage.summary())
        if path == "/api/personas":
            import panel
            return self._json({"on": live_mod.panel_on, "personas": panel.public(), "all": panel.roster()})
        if path == "/api/models":
            return self._json(sorted(character_files()))
        if path == "/api/backends" and not self.remote:  # which AI and voices answer; this Mac only
            import adapters
            return self._json({"brain": ":".join(S.brain_for("live")), "panel": ":".join(S.brain_for("panel")),
                               "adapters": adapters.list_adapters(), "characters_dir": str(CHARACTERS),
                               "adapters_dir": str(adapters.ADAPTERS_DIR)})
        if path == "/api/access" and not self.remote:  # the phone port's access log; this Mac only
            return self._json(access_log.recent())
        if path == "/api/phone" and not self.remote:  # phone access on/off state; this Mac only
            return self._json(phone_switch.status())
        if path == "/api/ui":  # personal interface choices (.state/ui.json), see docs/GUIDE.md
            f = S.STATE_DIR / "ui.json"
            try:
                return self._json(json.loads(f.read_text()) if f.exists() else {})
            except ValueError:
                return self._json({})
        if path == "/api/look":  # the character picked last, on any device (the phone shows the Mac's)
            f = S.STATE_DIR / "look"
            return self._json({"look": f.read_text().strip() if f.exists() else ""})
        if path == "/api/state":
            return self._json({**state,
                               "practice": S.practice_on(),
                               "reading": S.reading(), "reading_status": reading_mod.status()})
        f = (AVATAR / (path.lstrip("/") or "index.html")).resolve()
        if path.startswith("/models/") and not f.is_file():  # one of your own characters
            f = character_files().get(urllib.parse.unquote(path[len("/models/"):]), f)
            if f.is_file() and f.suffix == ".vrm":
                f = f.resolve()
                if f.is_relative_to(CHARACTERS.resolve()) or f.is_relative_to(AVATAR.resolve()):
                    return self._file(f)
        # A remote static request must still match the allowlist after path resolution.
        if self.remote and path.startswith("/models/"):
            if not f.is_relative_to((AVATAR / "models").resolve()) or f.suffix.lower() != ".vrm":
                return self._json({"error": "not found"}, 404)
        if not f.is_relative_to(AVATAR.resolve()) or not f.is_file():
            return self._json({"error": "not found"}, 404)
        return self._file(f)

    def _file(self, f: Path):
        ctype = {".html": "text/html", ".js": "text/javascript", ".css": "text/css",
                 ".vrm": "model/gltf-binary"}.get(f.suffix, "application/octet-stream")
        b = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/login" and PASSWORD:
            if self.remote and self._remote_denied("POST", "/api/look"):  # origin check only
                return
            return self._do_login()
        if not self._gate(path):
            return
        if self._remote_denied("POST", path):
            return
        if path == "/api/models" and not self.remote:  # keep a dropped .vrm; this Mac's own page only
            if int(self.headers.get("Content-Length") or 0) > VRM_MAX:
                return self._json({"error": "larger than 200 MB"}, 413)
            try:
                name = save_character(urllib.parse.unquote(self.headers.get("X-Filename", "")), self._body())
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"name": name, "look": "vrm:" + name})
        if path.startswith("/api/decisions/"):
            return self._decision(path.removeprefix("/api/decisions/"))
        if path == "/api/phone" and not self.remote:  # turn phone access on/off; this Mac's own page only
            return self._phone_switch()
        if self.headers.get("X-Stanley-Client"):  # the avatar page that last acted owns the sound
            state["owner"] = self.headers["X-Stanley-Client"]
        try:
            if path == "/api/live":
                return self._json(handle_utterance(self._body(), self.headers.get("Content-Type", ""), live=True))
            if path == "/api/personas":  # pick who sits at the table
                import panel
                data = json.loads(self._body() or b"{}")
                panel.set_active(str(data.get("name", "")), bool(data.get("active")))
                return self._json({"on": live_mod.panel_on, "personas": panel.public(), "all": panel.roster()})
            if path == "/api/panel":
                data = json.loads(self._body() or b"{}")
                live_mod.panel_on = bool(data.get("on"))
                PANEL_FLAG.parent.mkdir(exist_ok=True); PANEL_FLAG.write_text("1" if live_mod.panel_on else "0")
                import panel
                return self._json({"on": live_mod.panel_on, "personas": panel.public()})
            if path == "/api/note":
                return self._json(handle_utterance(self._body(), self.headers.get("Content-Type", ""), note=True))
            if path == "/api/reading":
                data = json.loads(self._body() or b"{}")
                old = S.reading()
                src = str(data.get("source", "")).strip()
                if self.remote and src and not public_url(src) and src != str(S.reading().get("source", "")):
                    # from the phone: a web link only (no file on this Mac, nothing on the home network)
                    return self._json({"error": "From the phone, use a web link"}, 403)
                f = S.set_reading(data.get("title", ""), data.get("source", ""), data.get("keywords", ""))
                r = S.reading()
                if data.get("fresh") and r.get("title"):  # "New report": mark where it starts, for "Sort my day"
                    S.append_entry(S.CFG["agent"], f"📖 Started reading “{r['title']}”", None, source="text")
                if r.get("title") and r.get("source") and (r != old or not reading_mod.status().get("chars")):
                    threading.Thread(target=import_reading, args=(r["title"], r["source"]), daemon=True).start()
                return self._json({"reading": r, "status": reading_mod.status(), "note": str(f) if f else None})
            if path == "/api/reading/upload":  # a PDF / document dropped on the page
                name = urllib.parse.unquote(self.headers.get("X-Filename", "report.pdf"))
                r = S.reading()
                title = r.get("title") or Path(name).stem
                src = reading_mod.save_upload(title, name, self._body())
                S.set_reading(title, str(src), r.get("keywords", ""))
                threading.Thread(target=import_reading, args=(title, str(src)), daemon=True).start()
                return self._json({"reading": S.reading(), "status": reading_mod.status()})
            if path == "/api/reading/discuss":  # "Ask the panel": the panel builds on your latest judgments
                text = reading_mod.discuss_prompt()
                live_mod.panel_on = True
                def run():
                    live_mod.respond(text, broadcast, cache_audio)
                    reading_mod.log_panel(live_mod.last_round)
                    broadcast({"type": "reading", "reading": S.reading(), "status": reading_mod.status()})
                threading.Thread(target=run, daemon=True).start()
                return self._json({"ok": True})
            if path == "/api/topics/propose":  # "Sort my day": split the day into topics (nothing written yet)
                import topics
                return self._json(topics_view(topics.propose(topic_day(self.path))))
            if path == "/api/topics/apply":  # write the topic notes + the day's index
                import topics
                data = json.loads(self._body() or b"{}")
                day = topic_day(self.path)
                def run():
                    try:
                        broadcast({"type": "topics", **topics_view(topics.apply(day, data.get("topics", []))), "state": "idle"})
                    except Exception as e:
                        broadcast({"type": "error", "text": f"Sorting did not finish: {e}", "state": "idle"})
                broadcast({"type": "status", "state": "thinking", "text": "(Sorting by topic…)"})
                threading.Thread(target=run, daemon=True).start()
                return self._json({"ok": True})
            if path == "/api/pitch/start":  # Practice: a role opens, you pitch
                import pitch
                data = json.loads(self._body() or b"{}")
                live_mod.panel_on = False
                role, line = pitch.start(str(data.get("scenario", "boss")))
                my = live_mod._bump()
                def run():
                    S.append_entry(f"Practice · {role['label']}", line, source="tts")
                    if live_mod.speak_as(role, line, my, broadcast, cache_audio):
                        broadcast({"type": "live-done", "gen": my})
                threading.Thread(target=run, daemon=True).start()
                return self._json(pitch.public())
            if path == "/api/pitch/end":  # "End and review"
                import pitch
                data = json.loads(self._body() or b"{}")
                live_mod._bump()
                if data.get("cancel"):
                    pitch.cancel()
                    return self._json(pitch.public())
                def run():
                    try:
                        f, text, stats = pitch.finish()
                        broadcast({"type": "onepager", "kind": "coach", "title": "Practice feedback", "path": f,
                                   "obsidian": obsidian_url(Path(f)), "text": text, "state": "idle"})
                    except Exception as e:
                        broadcast({"type": "error", "text": f"Could not write the review: {e}", "state": "idle"})
                broadcast({"type": "status", "state": "thinking", "text": "(Writing the review…)"})
                threading.Thread(target=run, daemon=True).start()
                return self._json({"ok": True})
            if path == "/api/reading/finish":  # "Done reading": write the one-pager
                def run():
                    try:
                        f, text = reading_mod.finish()
                        broadcast({"type": "onepager", "title": S.reading().get("title"), "path": str(f),
                                   "obsidian": obsidian_url(f), "text": text, "state": "idle"})
                    except Exception as e:
                        broadcast({"type": "error", "text": f"Could not write the one-pager: {e}", "state": "idle"})
                broadcast({"type": "status", "state": "thinking", "text": "(Writing the one-pager…)"})
                threading.Thread(target=run, daemon=True).start()
                return self._json({"ok": True})
            if path == "/api/live/interrupt":
                data = json.loads(self._body() or b"{}")
                live_mod.interrupt(data.get("played"))
                return self._json({"ok": True})
            data = json.loads(self._body() or b"{}")
            if path == "/api/text":  # typed into the avatar page; "to" follows the page's mode
                text, to = data.get("text", "").strip(), data.get("to", "live")
                if not text:
                    return self._json({"sent": False})
                if to == "note":
                    S.append_thought(text, dt.datetime.now(), typed=True)
                    broadcast({"type": "user", "text": text, "state": "listening", "note": True})
                    return self._json({"sent": True})
                S.append_entry(S.CFG["user"], text)
                broadcast({"type": "user", "text": text, "state": "thinking", "live": True})
                threading.Thread(target=live_mod.respond, args=(text, broadcast, cache_audio), daemon=True).start()
                return self._json({"sent": True})
            if path == "/api/look":
                S.STATE_DIR.mkdir(parents=True, exist_ok=True)
                (S.STATE_DIR / "look").write_text(str(data.get("look", ""))[:200])
                return self._json({"ok": True})
            if path == "/api/voice":
                S.set_voice_pref(data.get("en"), data.get("zh"))
                return self._json({"ok": True})
            if path == "/api/say":
                threading.Thread(target=say, args=(data.get("text", ""), data.get("log", True)), daemon=True).start()
                return self._json({"ok": True})
            if path == "/api/lang":
                v = S.set_reply_lang(str(data.get("lang", "auto")))
                broadcast({"type": "lang", "lang": v})
                return self._json({"lang": v})
            if path == "/api/practice":
                S.set_practice(bool(data.get("on")))
                broadcast({"type": "practice", "on": S.practice_on()})
                return self._json({"practice": S.practice_on()})
            if path == "/api/state":
                broadcast({"type": "status", "state": data.get("state", "idle")})
                return self._json({"ok": True})
        except Exception as e:
            broadcast({"type": "error", "text": str(e)[:300], "state": "idle"})
            return self._json({"error": str(e)}, 500)
        self._json({"error": "not found"}, 404)

    def _sse(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        q: queue.Queue = queue.Queue()
        with clients_lock:
            clients.append(q)
        try:
            self.wfile.write(f"data: {json.dumps({'type': 'hello', **state})}\n\n".encode())
            self.wfile.flush()
            while True:
                try:
                    ev = q.get(timeout=15)
                    self.wfile.write(f"data: {json.dumps(ev, ensure_ascii=False)}\n\n".encode())
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        finally:
            with clients_lock:
                clients.remove(q)


def main() -> None:
    S.ensure_scaffold()
    ws = None if os.environ.get("STANLEY_WHISPER_URL") else start_whisper_server()
    ko = start_kokoro()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    if PASSWORD and REMOTE_PORT and REMOTE_PORT != PORT:
        class Remote(H):
            remote = True
        rsrv = ThreadingHTTPServer(("127.0.0.1", REMOTE_PORT), Remote)
        threading.Thread(target=rsrv.serve_forever, daemon=True).start()
        print(f"phone tunnel port 127.0.0.1:{REMOTE_PORT} (login required)")
    print(f"Stanley → http://localhost:{PORT}{'  (password on)' if PASSWORD else ''}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for p in (ws, ko):
            if p:
                p.terminate()


if __name__ == "__main__":
    compat.ensure_utf8()
    main()
