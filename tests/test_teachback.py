"""Run the offline exercise tests where Node is available, including macOS CI."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TeachBack(unittest.TestCase):
    def test_english_interface(self):
        avatar = Path(__file__).resolve().parents[1] / "avatar"
        page = (avatar / "teachback.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="en">', page[:100])
        for name in ("index.html", "teachback.html"):
            self.assertNotRegex((avatar / name).read_text(encoding="utf-8"),
                                r"[\u3400-\u9fff\uf900-\ufaff]")

    @unittest.skipUnless(shutil.which("node"), "requires Node")
    def test_exercise(self):
        subprocess.run(["node", str(Path(__file__).with_name("teachback.cjs"))],
                       check=True, timeout=30)

    def test_offline_trial(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trial.html"
            cmd = [sys.executable, str(root / "scripts/export_teachback.py"), str(path)]
            subprocess.run(cmd, check=True)
            trial = path.read_text(encoding="utf-8")
            self.assertIn("location.protocol !== 'file:'", trial)
            self.assertIn("window.top!==window", trial)
            self.assertNotIn("localhost:7788", trial)
            self.assertIn("default-src 'none'", trial)
            path.write_text("existing", encoding="utf-8")
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(path.read_text(encoding="utf-8"), "existing")
