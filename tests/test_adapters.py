#!/usr/bin/env python3
"""Bring your own AI, voice and character (adapters.py, docs/PLUGINS.md).

Fake Ollama and OpenAI-compatible servers on localhost, and real `cmd:` adapters in a temporary
adapters folder. No models, network or audio needed.

  python3 tests/test_adapters.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="stanley-adapters-"))
os.environ.update({"STANLEY_ADAPTERS_DIR": str(TMP / "adapters"), "STANLEY_VAULT_DIR": str(TMP / "vault"),
                   "STANLEY_STATE_DIR": str(TMP / "state"), "STANLEY_CHARACTERS_DIR": str(TMP / "characters"),
                   "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
sys.path.insert(0, str(REPO))

seen: list[dict] = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        seen.append({"path": self.path, "body": body, "auth": self.headers.get("Authorization")})
        self.send_response(200)
        self.end_headers()
        if self.path == "/api/chat":  # Ollama: one JSON object per line
            for t in ["Hello ", "from ", "Ollama."]:
                self.wfile.write(json.dumps({"message": {"content": t}, "done": False}).encode() + b"\n")
            self.wfile.write(json.dumps({"done": True, "prompt_eval_count": 7, "eval_count": 3}).encode() + b"\n")
        elif self.path == "/v1/chat/completions":  # OpenAI-compatible: server-sent events
            for t in ["Hello ", "from ", "OpenAI."]:
                self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {"content": t}}]}).encode() + b"\n\n")
            self.wfile.write(b"data: " + json.dumps({"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 2}}).encode() + b"\n\n")
            self.wfile.write(b"data: [DONE]\n\n")
        elif self.path == "/v1/audio/speech":
            self.wfile.write(b"RIFFfake-wav")


srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
os.environ.update({"OLLAMA_HOST_URL": BASE, "STANLEY_OPENAI_BASE": BASE + "/v1", "STANLEY_OPENAI_KEY": "sk-test"})

import adapters  # noqa: E402
import stanley as S  # noqa: E402

AD = Path(os.environ["STANLEY_ADAPTERS_DIR"])
AD.mkdir(parents=True)
(AD / "my-brain").write_text("#!/usr/bin/env python3\nimport json,sys\nr=json.load(sys.stdin)\n"
                             "print('kind=' + r['kind'] + ' sys=' + r['system'][:5] + ' ' + r['prompt'], end='')\n")
(AD / "my-voice").write_text("#!/usr/bin/env python3\nimport json,sys\nr=json.load(sys.stdin)\n"
                             "sys.stdout.write('WAV:' + r['voice'] + ':' + r['lang'] + ':' + r['text'])\n")
(AD / "broken-voice").write_text("#!/bin/sh\nexit 3\n")
for f in AD.iterdir():
    f.chmod(0o755)
S._wav = lambda raw: raw  # no ffmpeg in the test: pass audio through


class Brain(unittest.TestCase):
    def setUp(self):
        seen.clear()
        for k in [k for k in os.environ if k.startswith("STANLEY_BRAIN")]:
            del os.environ[k]
        S.CFG["brain"] = ""

    def test_default_is_claude(self):
        self.assertEqual(S.brain_for("live"), ("claude", S.CFG["llm_model"]))
        S.CFG["brain"] = "claude:claude-sonnet-5-5"
        self.assertEqual(S.brain_for("live"), ("claude", "claude-sonnet-5-5"))

    def test_per_kind_override(self):
        S.CFG["brain"] = "ollama:qwen3:8b"
        os.environ["STANLEY_BRAIN_PANEL"] = "openai:gpt-test"
        self.assertEqual(S.brain_for("live"), ("ollama", "qwen3:8b"))
        self.assertEqual(S.brain_for("panel"), ("openai", "gpt-test"))
        self.assertEqual(S.brain_for("persona-memory"), ("ollama", "qwen3:8b"))

    def test_ollama_stream_and_usage(self):
        S.CFG["brain"] = "ollama:qwen3:8b"
        self.assertEqual("".join(S.llm_stream("hi", "be brief", kind="live")), "Hello from Ollama.")
        self.assertEqual(seen[-1]["body"]["model"], "qwen3:8b")
        self.assertEqual(seen[-1]["body"]["messages"][0], {"role": "system", "content": "be brief"})
        row = json.loads(S.USAGE_LOG.read_text().splitlines()[-1])
        self.assertEqual((row["model"], row["in"], row["out"], row["usd"]), ("ollama:qwen3:8b", 7, 3, 0))

    def test_openai_compatible(self):
        S.CFG["brain"] = "openai:gpt-test"
        self.assertEqual(S.llm("hi", "be brief", kind="reading"), "Hello from OpenAI.")
        self.assertEqual(seen[-1]["auth"], "Bearer sk-test")
        self.assertNotIn("tools", seen[-1]["body"])  # a brain only ever gets text

    def test_cmd_brain(self):
        S.CFG["brain"] = "cmd:my-brain"
        self.assertEqual(S.llm("question?", "SYSTEM", kind="panel"), "kind=panel sys=SYSTE question?")

    def test_cmd_names_only_from_the_adapters_folder(self):
        for bad in ["/bin/sh", "../my-brain", "sub/x", "", "missing"]:
            with self.assertRaises(adapters.AdapterError, msg=bad):
                adapters.resolve_cmd(bad)

    def test_unknown_engine_is_a_claude_model_name(self):
        S.CFG["brain"] = "claude-haiku-5-5"
        self.assertEqual(S.brain_for("x"), ("claude", "claude-haiku-5-5"))


class Voice(unittest.TestCase):
    def setUp(self):
        seen.clear()

    def test_chain_parsing(self):
        self.assertEqual(adapters.voice_chain("kokoro:zf_046|Tingting", True, ["Tingting", "Han"]),
                         [("kokoro", "zf_046"), ("say", "Tingting"), ("say", "Han")])
        self.assertEqual(adapters.voice_chain("Spencer|openai:alloy", False, []),
                         [("phonon", "Spencer"), ("openai", "alloy")])

    def test_cmd_voice_with_its_own_voice_name(self):
        self.assertEqual(S.tts_wav("Hello there.", "cmd:my-voice/alice"), b"WAV:alice:en:Hello there.")

    def test_falls_through_to_the_next_voice(self):
        self.assertEqual(S.tts_wav("Hello.", "cmd:broken-voice|cmd:my-voice"), b"WAV::en:Hello.")

    def test_chinese_line_uses_the_chinese_chain(self):
        self.assertEqual(S.tts_wav("你好", "cmd:my-voice/en-x", "cmd:my-voice/zh-y"), "WAV:zh-y:zh:你好".encode())

    def test_openai_voice(self):
        self.assertEqual(S.tts_wav("Hi.", "openai:alloy"), b"RIFFfake-wav")
        self.assertEqual((seen[-1]["path"], seen[-1]["body"]["voice"]), ("/v1/audio/speech", "alloy"))

    def test_a_card_cannot_name_a_program_by_path(self):
        # /bin/echo would print the text back; instead Stanley skips it and uses the next voice (phonon)
        self.assertEqual(S.tts_wav("Hi.", "cmd:/bin/echo"), b"RIFFfake-wav")


class Characters(unittest.TestCase):
    def test_saved_character_is_listed_and_served(self):
        import server
        name = server.save_character("My Girl.vrm", b"glTF" + b"\0" * 64)
        self.assertIn(name, server.character_files())
        self.assertTrue(server.character_files()[name].is_relative_to(server.CHARACTERS))
        for bad_name, data in [("x.vrm", b"not a model"), ("x.exe", b"glTF..."), ]:
            with self.assertRaises(ValueError):
                server.save_character(bad_name, data)
        self.assertEqual(server.save_character("../../evil.vrm", b"glTF"), "evil.vrm")


if __name__ == "__main__":
    unittest.main()
