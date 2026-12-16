"""Smoke-test the packaged preview server over loopback in CI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.request


class PreviewHTTP(unittest.TestCase):
    def test_preview(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, USERPROFILE=home, BROWSER="true", NO_PROXY="*")
            proc = subprocess.Popen([sys.executable, "-u", "-c",
                "import runpy, webbrowser; webbrowser.open=lambda *_: False; "
                "runpy.run_path('preview_decisions.py', run_name='__main__')"],
                cwd=Path(__file__).resolve().parents[1], env=env, stdout=subprocess.PIPE, text=True)
            try:
                url = proc.stdout.readline().strip().removeprefix("Stanley preview: ")
                self.assertTrue(url.startswith("http://127.0.0.1:"))
                def fetch(route, data=None):
                    req = urllib.request.Request(url + route,
                        data=None if data is None else json.dumps(data).encode(),
                        headers={"Content-Type":"application/json", "Origin":url.rstrip("/")})
                    with urllib.request.urlopen(req, timeout=5) as result:
                        return result.read()
                self.assertIn(b'id="decisionBtn"', fetch(""))
                self.assertIn(b"decisionBody", fetch("decisions.js"))
                draft = json.loads(fetch("api/decisions/draft", dict(topic="Test", choice="Wait",
                                   state="deferred", reason="Need evidence")))
                self.assertFalse(list(Path(home).rglob("*.md")))
                saved = json.loads(fetch("api/decisions/confirm", dict(draft, confirmed=True)))
                self.assertEqual(saved["version"], 1)
                match = json.loads(fetch("api/decisions/recall", {"query":"Test"}))
                self.assertEqual(match["card"], saved)
                self.assertEqual(json.loads(fetch("api/decisions/list", {}))["items"], [saved])
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)
                proc.stdout.close()
