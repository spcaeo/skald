"""After the site's midnight, before its first count of the new day (SKALD-80):
js/day-over.js's words in the heading, Leads' period and its live note
(tests/js/day-over.mjs)."""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent / "js" / "day-over.mjs"


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestDayOverJs(unittest.TestCase):
    def test_yesterday_is_never_today(self):
        done = subprocess.run(["node", str(JS)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("day-over: all passed", done.stdout)


if __name__ == "__main__":
    unittest.main()
