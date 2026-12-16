"""Exercise the CLI in a disposable repository, including failure paths."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipIf(sys.platform == "win32", "Developer worktree scripts use POSIX shell")
class Loop(unittest.TestCase):
    def test_cycle(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def run(*args, cwd=root, ok=True):
                result = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, ok, result.stderr + result.stdout)
                return result.stdout
            def dev(*args, **kwargs):
                return run(sys.executable, "stanley-dev", *args, **kwargs)
            shutil.copy(Path(__file__).resolve().parents[1] / "stanley-dev", root)
            run("git", "init")
            run("git", "config", "user.name", "Tester")
            run("git", "config", "user.email", "test@example.invalid")
            (root / ".gitignore").write_text(".stanley-dev/\n")
            (root / "scripts").mkdir()
            (root / "scripts/check.sh").write_text('test "$1" = all\n')
            run("git", "add", ".")
            run("git", "commit", "-m", "baseline")
            dev("add", "../Z", "codex", "bad", ok=False)
            dev("add", "S02", "codex", "fixture")
            dev("add", "S02", "codex", "duplicate", ok=False)
            dev("assign", "S02", "anthony")
            work = Path(dev("start", "S02").strip())
            dev("run", "S02", ok=False)
            self.assertIn("failed", dev("status"))
            dev("review", "S02", ok=False)
            (work / "file").write_text("new")
            dev("test", "S02", ok=False)
            run("git", "add", "file", cwd=work)
            run("git", "commit", "-m", "change", cwd=work)
            dev("run", "S02", "--suite", "full")
            dev("review", "S02")
            self.assertIn("full-pass", dev("status"))
            events = [json.loads(line) for line in dev("history", "S02").splitlines() if line]
            self.assertEqual(events[-1]["action"], "review-prepared")
            log = root / ".stanley-dev" / events[-1]["evidence"]
            log.write_text("tampered")
            dev("review", "S02", ok=False)
            self.assertFalse((root / "file").exists())
            (work / "file").write_text("changed")
            self.assertIn("changed", dev("status"))
            dev("review", "S02", ok=False)
