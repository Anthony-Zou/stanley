#!/usr/bin/env python3
"""compat.py: what differs between macOS, Windows and Linux. The Windows-only parts run on Windows
(the GitHub Actions job in .github/workflows/windows.yml); elsewhere they are skipped.

  python3 tests/test_compat.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import unittest
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import compat  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="stanley-compat-"))
WIN = unittest.skipUnless(compat.IS_WIN, "Windows only")


class Lock(unittest.TestCase):
    def test_unlock_publishes_buffer_before_close(self):
        path = TMP / "flush.md"
        with path.open("a+", encoding="utf-8") as writer:
            compat.lock(writer)
            writer.write("# header\n")
            compat.unlock(writer)
            # A second handle must see the header before the first writer closes.
            self.assertEqual(path.read_text(encoding="utf-8"), "# header\n")

    def test_many_writers_one_file(self):
        """append_entry's lock: 8 threads x 25 appends, each a check-then-write, never interleave."""
        f = TMP / "note.md"

        def writer(n):
            for i in range(25):
                with open(f, "a+", encoding="utf-8") as fh:
                    compat.lock(fh)
                    fh.seek(0)
                    if not fh.read(1):
                        fh.write("# header\n")
                    fh.write(f"writer {n} line {i} 中文\n")
                    compat.unlock(fh)
        ts = [threading.Thread(target=writer, args=(n,)) for n in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        lines = f.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines.count("# header"), 1)
        self.assertEqual(len(lines), 1 + 8 * 25)


class Scripts(unittest.TestCase):
    def test_python_shebang_script_runs(self):
        p = TMP / "my-hook"
        p.write_text("#!/usr/bin/env python3\nimport sys\nsys.stdout.write(sys.stdin.read().upper())\n")
        p.chmod(0o755)
        self.assertTrue(compat.is_runnable(p))
        import subprocess
        r = subprocess.run(compat.script_argv(p), input=b"hi", capture_output=True, timeout=30)
        self.assertEqual(r.stdout, b"HI")

    def test_notes_are_not_runnable_on_windows(self):
        p = TMP / "README.md"
        p.write_text("x")
        self.assertFalse(compat.is_runnable(p))

    def test_tool_unknown_name(self):
        self.assertEqual(compat.tool("surely-not-a-real-tool-xyz")[-1], "surely-not-a-real-tool-xyz")

    def test_venv_python(self):
        self.assertEqual(compat.venv_python(Path("v")).name, "python.exe" if compat.IS_WIN else "python")


@WIN
class WindowsOnly(unittest.TestCase):
    def test_npm_shim_runs_node_directly(self):
        """An npm .cmd shim is turned into `node script`, so what you said never passes through cmd.exe."""
        if not shutil.which("node"):
            self.skipTest("no node")
        d = TMP / "npmbin"
        (d / "node_modules" / "fake" / "bin").mkdir(parents=True)
        (d / "node_modules" / "fake" / "bin" / "fake").write_text(
            "#!/usr/bin/env node\nprocess.stdout.write(JSON.stringify(process.argv.slice(2)))\n")
        (d / "faketool.cmd").write_text(
            '@ECHO off\r\nSETLOCAL\r\nCALL :find_dp0\r\n'
            'endLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%_prog%"  '
            '"%dp0%\\node_modules\\fake\\bin\\fake" %*\r\n')
        old = os.environ["PATH"]
        os.environ["PATH"] = str(d) + os.pathsep + old
        try:
            argv = compat.tool("faketool")
            self.assertTrue(argv[0].lower().endswith("node.exe"), argv)
            import subprocess
            nasty = 'a & echo pwned > x.txt | "b" %PATH% ^c'
            r = subprocess.run(argv + [nasty], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.stdout, '["%s"]' % nasty.replace('"', '\\"'))
        finally:
            os.environ["PATH"] = old

    def test_sapi_voice_to_wav(self):
        voices = compat.sapi_voices()
        self.assertTrue(voices, "no Windows voices installed")
        out = TMP / "s.wav"
        compat.sapi_wav("Hello from Stanley.", compat.sapi_pick("", False) or "", out)
        with wave.open(str(out)) as w:
            self.assertGreater(w.getnframes() / w.getframerate(), 0.5)

    def test_sapi_pick(self):
        name = compat.sapi_voices()[0][0]
        self.assertEqual(compat.sapi_pick(name.lower(), False), name)
        self.assertEqual(compat.sapi_pick("", True), "")           # last resort: default voice
        self.assertIsNotNone(compat.sapi_pick("NoSuchVoice", False))  # English: default voice

    def test_native_path(self):
        d = TMP / "张三"
        d.mkdir(exist_ok=True)
        f = d / "m.bin"
        f.write_bytes(b"x")
        short = compat.native_path(f)
        self.assertTrue(Path(short).exists())


if __name__ == "__main__":
    unittest.main()
