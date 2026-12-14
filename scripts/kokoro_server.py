"""Kokoro-82M v1.1-zh TTS sidecar for Stanley's Chinese voices.

Runs in its own venv (.venv-kokoro, see scripts/get-kokoro.sh) so its dependencies stay out of
the main Python, and keeps the model loaded between lines.

  POST /tts  {"text": "...", "voice": "zm_010", "speed": 1.0}  ->  audio/wav (24 kHz mono)
  GET  /     {"ok": true, "voices": N}

Chinese goes through misaki's zh G2P; English words inside a Chinese line are phonemized with
espeak (bundled with kokoro-onnx), so mixed lines like "Claude Code fixed the bug" inside Chinese read naturally.
"""
from __future__ import annotations

import io
import json
import os
import sys
import threading
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro
from misaki import zh

ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = Path(os.environ.get("STANLEY_KOKORO_DIR", ROOT / ".models" / "kokoro"))
PORT = int(os.environ.get("STANLEY_KOKORO_PORT", "8179"))

kokoro = Kokoro(str(MODEL_DIR / "kokoro-v1.1-zh.onnx"), str(MODEL_DIR / "voices-v1.1-zh.bin"),
                vocab_config=str(MODEL_DIR / "config.json"))
g2p = zh.ZHG2P(version="1.1", en_callable=lambda s: kokoro.tokenizer.phonemize(s, "en-us"))
VOICES = set(kokoro.get_voices())
lock = threading.Lock()  # one synthesis at a time: it already uses all cores


def synth(text: str, voice: str, speed: float) -> bytes:
    if voice not in VOICES:
        voice = "zf_001"
    with lock:
        ph, _ = g2p(text)
        audio, sr = kokoro.create(ph, voice=voice, speed=speed, is_phonemes=True)
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm)
    return buf.getvalue()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(200, json.dumps({"ok": True, "voices": len(VOICES)}).encode(), "application/json")

    def do_POST(self):
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            wav = synth(str(d.get("text", ""))[:2000], str(d.get("voice", "zf_001")), float(d.get("speed", 1.0)))
            self._send(200, wav, "audio/wav")
        except Exception as e:
            self._send(500, json.dumps({"error": str(e)[:300]}).encode(), "application/json")


if __name__ == "__main__":
    synth("\u4f60\u597d\u3002", "zf_001", 1.0)  # warm up so the first real line isn't slow
    print(f"kokoro ready on :{PORT} ({len(VOICES)} voices)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
