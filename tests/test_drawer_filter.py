"""The drawer and Traffic's shared filter (SKALD-81; tests/js/drawer-filter.mjs): the
drawer's headline equals the row it was opened from, with the filter off and on; the
parts that can't be split say so; a value in a folded or cut list is not known, never 0;
Yesterday not counted yet shows the main view's words, and its filter chip "-"."""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent / "js" / "drawer-filter.mjs"


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestDrawerFilterJs(unittest.TestCase):
    def test_headline_equals_the_row_and_unknown_is_never_zero(self):
        done = subprocess.run(["node", str(JS)], capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        self.assertIn("drawer filter: all passed", done.stdout)


if __name__ == "__main__":
    unittest.main()
