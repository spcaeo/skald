"""SKALD-109, the UI/UX sweep of 15 Dec: the fixes held in place.

- tests/js/ui-sweep-109.mjs in node: a long tool report's first 50 rows and Show all, a
  Clarity address on another host, Events' days left out said once, "only partly
  measured", the loading outline.
- The CSS: a tool table's row name wraps (app.css's th nowrap no longer wins), the page
  drawer's Clarity address is cut with an ellipsis, every Settings page has one width,
  the sidebar menu shows a shadow where more rows are, the Events figures sit under their
  names.
- No owner-facing text names an internal setting (config.yml, retention.keep_everything,
  pagespeed.enabled outside the admin's fold).
"""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "skald" / "webapp"
JS = ROOT / "tests" / "js" / "ui-sweep-109.mjs"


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
        self.assertIn("ui-sweep-109: all passed", done.stdout)


class Css(unittest.TestCase):
    def test_tool_table_names_wrap(self):
        body = rule(css("css/overview.css"), ".yt-tbl .yt-dim")
        self.assertIn("white-space: normal", body)
        self.assertIn("overflow-wrap: anywhere", body)
        self.assertIn("max-width: 360px", body)
        # the global rule it has to beat is still there, so the override is needed
        self.assertIn("white-space: nowrap", rule(css("app.css"), "th"))

    def test_clarity_days_address_is_cut_not_spilled(self):
        body = rule(css("css/overview.css"), ".dd-clarity-days td.yt-dim")
        for want in ("overflow: hidden", "text-overflow: ellipsis", "max-width"):
            self.assertIn(want, body)

    def test_one_width_for_settings(self):
        settings = css("css/settings.css")
        self.assertNotIn("max-width: 880px", settings)
        self.assertIn("max-width: 1280px", rule(settings, ".set-body"))

    def test_menu_shows_there_is_more(self):
        nav = css("nav.css")
        self.assertRegex(nav, r"\.rail \.nav \{\s*background:[^}]*no-repeat local[^}]*no-repeat scroll")

    def test_events_figures_under_their_names(self):
        self.assertIn("align-content: start", rule(css("screens.css"), ".ev-t"))

    def test_loading_outline_has_no_colour_of_its_own(self):
        ui = css("css/ui.css")
        block = ui[ui.index("/* skeleton.js"):]
        self.assertNotRegex(block, r"#[0-9a-fA-F]{3,8}\b|rgb\(")


class Words(unittest.TestCase):
    def test_no_setting_names_for_owners(self):
        speed = (APP / "js/tabs/speed.js").read_text(encoding="utf-8")
        lead = speed[speed.index("Page speed is not set up yet"):speed.index("For your Skald admin")]
        self.assertNotIn("pagespeed.", lead)
        self.assertNotIn("PSI_API_KEY", lead)
        for name in ("js/tabs/set-parts.js", "js/tabs/prefs.js"):
            text = (APP / name).read_text(encoding="utf-8")
            self.assertIn('config: "set by your Skald admin"', text, name)
        doctor = (ROOT / "skald" / "doctor.py").read_text(encoding="utf-8")
        self.assertNotIn("(retention.keep_everything)", doctor)
        from skald.settings_store import LOCK_WORDS
        self.assertNotIn("config.yml", LOCK_WORDS)
        self.assertNotIn("settings.locked", LOCK_WORDS)

    def test_keep_everything_line_as_drawn(self):
        """The doctor line and Settings › Privacy's rule, drawn for an internal organisation
        on an install that keeps everything: no setting name in either."""
        import tempfile
        from skald import doctor
        from skald.keep_everything import Keeper
        with tempfile.TemporaryDirectory() as tmp:
            config = {"retention": {"keep_everything": True}, "sites": {"example.com": {}}}
            keeper = Keeper(config, tmp)
            self.assertIsNotNone(keeper.why("example.com"))
            words = keeper.rule("example.com")["words"]
            self.assertIn("keeps everything", words)
            self.assertNotIn("retention.", words)
            line = doctor.keep_everything(config, "example.com", tmp)
            self.assertIsNotNone(line)
            said = " ".join(str(v) for v in line.values())
            self.assertIn("your Skald admin", said)
            self.assertNotIn("retention.keep_everything", said)


if __name__ == "__main__":
    unittest.main()
