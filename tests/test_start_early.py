"""The page asks for everything at once and draws what has come (SKALD-101).

In node, on a real dashboard run's files (tests/js/start-early.mjs): a first visit asks
for app.json first and notes its file list; the next one asks for those files beside
app.json, and app.json still decides (a file no longer listed is dropped, a new one asked
for, a slim copy no longer listed replaced by the file); the page start is back once
app.json and overview.json are in, the rest coming on their own, and a read of one still
on its way is noted, never taken for "none"; a missing file and a failed one; an Overview
panel drawn when its own file comes, the Summary before it.
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent


class StartEarly(unittest.TestCase):
    def test_in_node_on_a_real_run(self):
        from support import Sandbox
        from test_views import VIEWS, mixed_day
        box = Sandbox(views=VIEWS)
        try:
            box.config.write_text(box.config.read_text().replace("  app: false\n", "  app: true\n"))
            box.log(mixed_day())
            self.assertEqual(box.run("--today", "2026-10-07", "collect")[0], 0)
            code, _, err = box.run("--today", "2026-10-07", "dashboard")
            self.assertEqual(code, 0, err)
            site = box.root / "www" / "example.com"
            done = subprocess.run(["node", str(ROOT / "tests" / "js" / "start-early.mjs"), str(site)],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("start-early: all passed", done.stdout)
        finally:
            box.close()


if __name__ == "__main__":
    unittest.main()
