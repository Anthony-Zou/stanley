"""Run the offline exercise tests where Node is available, including macOS CI."""
import shutil
import subprocess
import unittest
from pathlib import Path


class TeachBack(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "requires Node")
    def test_exercise(self):
        subprocess.run(["node", str(Path(__file__).with_name("teachback.cjs"))],
                       check=True, timeout=30)
