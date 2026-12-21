"""SKALD-113, the UI sweep of 17 Dec: text columns squeezed on a window under ~1,400 px.

- tests/js/ui-widths-113.mjs in node: a path cell wraps after "/" (a <wbr>), the row's name
  is td.row-name, a long figure's header takes two lines with its least width, Login and
  form hammering says each address once with its user agents, the scanners' user agent is
  one line and its search hint fits.
- The CSS: a path is never narrower than 28 characters and never broken letter by letter;
  the row's name has a least width; short labels and change words stay on one line; Data
  quality's Why takes no width on a period of good days.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "skald" / "webapp"
JS = ROOT / "tests" / "js" / "ui-widths-113.mjs"


def css(name: str) -> str:
    return (APP / name).read_text(encoding="utf-8")


def rule(text: str, selector: str) -> str:
    """The body of the first rule whose selector list is exactly `selector`."""
    m = re.search(r"(?:^|\})\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", text, re.M)
    assert m, selector
    return m.group(1)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Node(unittest.TestCase):
    def test_js_fixes(self):
        done = subprocess.run(["node", str(JS)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("ui-widths-113: all passed", done.stdout)


class Css(unittest.TestCase):
    def test_path_has_a_least_width_and_is_never_cut_letter_by_letter(self):
        body = rule(css("app.css"), "td.path")
        self.assertIn("min-width: min(28ch, 44vw)", body)
        self.assertIn("word-break: normal", body)
        self.assertIn("overflow-wrap: anywhere", body)
        self.assertNotIn("break-all", body)
        # An email or a host keeps its own, smaller least width.
        self.assertIn("min-width: 15ch", rule(css("app.css"), "td.path.nm"))

    def test_row_name_short_labels_and_two_line_headers(self):
        app = css("app.css")
        self.assertIn("min-width: min(14ch, 40vw)", rule(app, "td.row-name"))
        self.assertIn("white-space: nowrap", rule(app, ":is(td, th).one-line"))
        hd = rule(app, "th.hd-2")
        self.assertIn("white-space: normal", hd)
        self.assertIn("vertical-align: bottom", rule(app, "thead tr:has(> th.hd-2) > th"))
        self.assertIn("align-items: flex-end", rule(app, "th.hd-2 button"))
        cut = rule(app, ".cell-cut")
        for want in ("white-space: nowrap", "text-overflow: ellipsis", "overflow: hidden", "max-width: 26ch"):
            self.assertIn(want, cut)
        self.assertIn("min-width: min(16ch, 40vw)", rule(app, "td.words"))

    def test_change_words_stay_on_one_line(self):
        self.assertIn("white-space: nowrap", rule(css("css/overview.css"), ".t-c.t-cmp .t-w"))
        self.assertIn("white-space: nowrap", rule(css("css/overview.css"), ".wc-c"))

    def test_quality_headers(self):
        layout = css("css/layout.css")
        self.assertIn("min-width: 0", rule(layout, ".scroll:has(th.q-why) :is(th, td).q-why.q-none"))
        self.assertIn("min-width: 15ch", rule(layout, ".scroll:has(th.q-why) th.q-wide"))
        q = (APP / "js/tabs/quality.js").read_text(encoding="utf-8")
        # The long header is short on screen, whole in its tooltip and in the CSV.
        self.assertIn('label: "Moved to bots", csvLabel: "Browser-like requests moved to bots"', q)
        # The help names this one in full (docs/help/connections.md): its words stay.
        self.assertIn('label: "Refused at the log endpoint", cls: "q-wide"', q)
        self.assertIn("Refused at the log endpoint", (ROOT / "docs/help/connections.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
