"""The compare legend on day charts (SKALD-91; tests/js/compare-legend.mjs): Overview's chart
names each dashed line ("Visitors, previous period", "Pages read, previous period") in its own
colour, and its help names the compared dates; compare off adds no entry."""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent / "js" / "compare-legend.mjs"


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestCompareLegendJs(unittest.TestCase):
    def test_each_dashed_line_has_its_own_legend_entry(self):
        done = subprocess.run(["node", str(JS)], capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        self.assertIn("compare legend: all passed", done.stdout)


if __name__ == "__main__":
    unittest.main()
