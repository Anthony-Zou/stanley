"""Access log of the phone port: run a throwaway server (scratch vault + state, spare ports, a test
password), hit the phone port like a bot and like you, and check what the log says.

    python3 tests/test_access_log.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL, REMOTE, PW = 7781, 7782, "test-only-password"


def call(port, path, data=None, headers=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers or {})
    opener = urllib.request.build_opener(type("NoRedirect", (urllib.request.HTTPRedirectHandler,),
                                              {"redirect_request": lambda *a, **k: None}))
    try:
        with opener.open(req, timeout=10) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


class AccessLog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        state, vault = Path(cls.tmp.name, "state"), Path(cls.tmp.name, "vault")
        state.mkdir()
        cls.state = state
        env = {**os.environ, "STANLEY_STATE_DIR": str(state), "STANLEY_VAULT_DIR": str(vault),
               "STANLEY_PORT": str(LOCAL), "STANLEY_REMOTE_PORT": str(REMOTE), "STANLEY_PASSWORD": PW,
               "STANLEY_WHISPER_URL": "http://127.0.0.1:9/none", "STANLEY_KOKORO_URL": "http://127.0.0.1:9",
               "STANLEY_TUNNEL_LABEL": "com.stanley.test-no-such-agent"}  # never touch the real tunnel
        cls.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], cwd=ROOT, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                if call(LOCAL, "/healthz")[0] == 200:
                    break
            except OSError:
                time.sleep(0.5)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(10)
        cls.tmp.cleanup()

    def test_log(self):
        status, headers, lesson = call(LOCAL, "/teachback.html")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "text/html")
        self.assertEqual(lesson, (ROOT / "avatar/teachback.html").read_bytes())
        self.assertIn(b'href="/teachback.html"', call(LOCAL, "/")[2])
        bot = {"User-Agent": "zgrab/0.x", "X-Forwarded-For": "6.6.6.6, 203.0.113.9"}
        me = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
                            "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
              "X-Forwarded-For": "198.51.100.7"}
        self.assertEqual(call(REMOTE, "/", headers=bot)[0], 200)                       # login page
        self.assertEqual(call(REMOTE, "/api/state", headers=bot)[0], 401)              # no login
        self.assertEqual(call(REMOTE, "/login", b"password=nope", bot)[0], 401)        # wrong password
        self.assertEqual(call(REMOTE, "/.env", headers=bot)[0], 200)                   # login page again
        code, h, _ = call(REMOTE, "/login", urllib.parse.urlencode({"password": PW}).encode(), me)
        self.assertEqual(code, 303)
        cookie = h["Set-Cookie"].split(";")[0]
        self.assertEqual(call(REMOTE, "/api/state", headers={**me, "Cookie": cookie})[0], 200)
        self.assertEqual(call(REMOTE, "/api/look", headers={**me, "Cookie": cookie})[0], 200)  # quiet: not logged again
        self.assertEqual(call(REMOTE, "/api/nope", headers={**me, "Cookie": cookie})[0], 404)

        self.assertEqual(call(REMOTE, "/api/access", headers={**me, "Cookie": cookie})[0], 404)  # never on the phone
        code, _, body = call(LOCAL, "/api/access")
        self.assertEqual(code, 200)
        a = json.loads(body)
        got = [(r["ip"], r["result"], r["you"]) for r in reversed(a["rows"])]
        self.assertEqual(got, [
            ("203.0.113.9", "login-page", False), ("203.0.113.9", "no-login", False),
            ("203.0.113.9", "wrong-password", False), ("203.0.113.9", "login-page", False),
            ("198.51.100.7", "login-ok", True), ("198.51.100.7", "ok", True),
            ("198.51.100.7", "not-found", True), ("198.51.100.7", "not-found", True)])
        self.assertEqual(a["rows"][-1]["agent"], "bot: zgrab")
        self.assertEqual(a["devices"]["198.51.100.7"]["agent"], "iPhone · Safari")
        self.assertEqual((a["summary"]["logins"], a["summary"]["failed"], a["summary"]["strangers"]), (1, 1, 1))
        log = (self.state / "access.jsonl").read_text()
        self.assertNotIn(PW, log)
        self.assertNotIn("stanley_auth", log)
        self.assertNotIn(b"stanley-l01-v3", call(REMOTE, "/teachback.html", headers=bot)[2])
        for path in ("/teachback.html", "/models/../teachback.html"):
            self.assertEqual(call(REMOTE, path, headers={**me, "Cookie": cookie})[0], 404)
        if os.name != "nt":  # Windows has no mode bits: the file is private through your user folder's ACL
            self.assertEqual((self.state / "access.jsonl").stat().st_mode & 0o077, 0)  # only you can read it

    def test_rocketbox_models(self):
        for sex in ("male", "female"):
            path = f"/models/rocketbox/{sex}-adult-01.vrm"
            code, headers, body = call(LOCAL, path)
            self.assertEqual(code, 200)
            self.assertEqual(headers.get_content_type(), "model/gltf-binary")
            self.assertEqual(body[:4], b"glTF")
            self.assertEqual(body, (ROOT / "avatar" / path[1:]).read_bytes())
            self.assertNotEqual(call(REMOTE, path)[2][:4], b"glTF")

    def test_phone_switch(self):
        page = {"Origin": f"http://127.0.0.1:{LOCAL}", "Content-Type": "application/json"}
        # the phone port has no such thing, not even with a valid-looking request
        self.assertEqual(call(REMOTE, "/api/phone")[0], 401)
        self.assertEqual(call(REMOTE, "/api/phone", b'{"on":false}',
                              {**page, "Origin": f"http://127.0.0.1:{REMOTE}"})[0], 401)
        code, h, _ = call(REMOTE, "/login", urllib.parse.urlencode({"password": PW}).encode(),
                          {"X-Forwarded-For": "198.51.100.8"})
        signed = {"Cookie": h["Set-Cookie"].split(";")[0], "X-Forwarded-For": "198.51.100.8"}
        self.assertEqual(call(REMOTE, "/api/phone", headers=signed)[0], 404)
        self.assertEqual(call(REMOTE, "/api/phone", b'{"on":false}',
                              {**page, **signed, "Origin": f"http://127.0.0.1:{REMOTE}"})[0], 404)
        # on this Mac: state readable; changes only from the page itself (same origin, JSON)
        code, _, body = call(LOCAL, "/api/phone")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body), {"installed": False, "on": False, "connected": False, "since": ""})
        self.assertEqual(call(LOCAL, "/api/phone", b'{"on":false}', {"Content-Type": "application/json"})[0], 403)
        self.assertEqual(call(LOCAL, "/api/phone", b'{"on":false}', {**page, "Origin": "https://evil.example"})[0], 403)
        self.assertEqual(call(LOCAL, "/api/phone", b"on=0", {**page, "Content-Type": "text/plain"})[0], 403)
        self.assertEqual(call(LOCAL, "/api/phone", b'{"on":false}', page)[0], 200)
        self.assertEqual(call(LOCAL, "/api/phone", b'{"on":true}', page)[0], 409)  # not set up: nothing started
        rows = json.loads(call(LOCAL, "/api/access")[2])["rows"]
        self.assertEqual((rows[0]["ip"], rows[0]["result"], rows[0]["you"]), ("this Mac", "phone-off", True))


if __name__ == "__main__":
    unittest.main()
