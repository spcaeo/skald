"""Site > Not found's "Who asked" drawer (SKALD-93): js/tabs/nf-who.js (tests/js/nf-who.mjs)."""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent / "js" / "nf-who.mjs"


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestNfWhoJs(unittest.TestCase):
    def test_button_for_owners_summary_notes_and_empty_states(self):
        done = subprocess.run(["node", str(JS)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("nf who: all passed", done.stdout)


if __name__ == "__main__":
    unittest.main()
