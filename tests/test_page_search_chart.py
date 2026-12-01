"""The page drawer's Google Search part as the page draws it (SKALD-77,
js/tabs/page-search.js; tests/js/page-search-chart.mjs): the period's days,
"not known" days, the KPIs' "over N of M days", the legend, round ticks, ◆
update marks, the tables' coverage lines, the filter note and the
likely-automated mark for a search written with operators."""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent / "js" / "page-search-chart.mjs"


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestPageSearchChartJs(unittest.TestCase):
    def test_the_drawer_follows_the_period_and_draws_gaps_honestly(self):
        done = subprocess.run(["node", str(JS)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        self.assertIn("page search chart: all passed", done.stdout)


if __name__ == "__main__":
    unittest.main()
