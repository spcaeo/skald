"""A live round's speed (SKALD-80): the "live time" line each site's run writes,
each site counting up to the start of its own turn, search.json's engine part
kept between runs while the stored days are the same, and the conversions
page recount giving the same counts with its form times worked out once.

Example data only: example.com and alpha.example, RFC 5737 addresses."""
from __future__ import annotations

import json
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_conversions_form_page as form_page  # noqa: E402
import test_search_reports as search_reports  # noqa: E402
from support import CHROME, Sandbox, line  # noqa: E402

from skald import audit_conversions_page, live_steps, multisite  # noqa: E402
from skald.search import data, days, part_cache  # noqa: E402


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


class TheLine(unittest.TestCase):
    def test_steps_and_their_parts(self):
        clock = Clock()
        steps = live_steps.Steps(clock)
        with steps.step("snapshot"):
            clock.t += 8.46
        with steps.step("after"):
            with steps.part("after", "alerts"):
                clock.t += 0.2
            with steps.part("after", "markers"):
                clock.t += 0.01             # under SHOWN: left out of the line
        with steps.step("redraw"):
            clock.t += 5.3
        steps.parts["redraw"] = {"insights": 1.2, "todos": 0.6, "overview": 0.4, "tiny": 0.3}
        self.assertEqual(steps.line("shop.example"),
                         "live time shop.example: 14.0 s; snapshot 8.5, after 0.2 "
                         "(alerts 0.2), redraw 5.3 (insights 1.2, todos 0.6, overview 0.4)")

    def test_a_live_run_writes_its_line(self):
        box = Sandbox(mail=False)
        self.addCleanup(box.close)
        t = datetime(2026, 10, 6, 14, 0, tzinfo=timezone.utc)
        box.log([line(t + timedelta(seconds=k), "203.0.113.7", "/", agent=CHROME)
                 for k in range(3)])
        code, out, err = box.run("--today", "2026-10-06", "live")
        self.assertEqual(code, 0, err)
        timed = [x for x in out.splitlines() if x.startswith("live time ")]
        self.assertEqual(len(timed), 1, out)
        self.assertRegex(timed[0], r"^live time example\.com: \d+\.\d s; snapshot \d+\.\d, "
                                   r"save \d+\.\d, after \d+\.\d.*, redraw \d+\.\d")

    def test_files_are_timed_only_while_asked(self):
        live_steps.file_took("overview", 1.0)           # no collector: nothing kept
        with live_steps.files_timed() as files:
            live_steps.file_took("overview", 0.5)
            live_steps.file_took("overview", 0.25)
        self.assertEqual(files, {"overview": 0.75})
        live_steps.file_took("overview", 1.0)
        self.assertEqual(files, {"overview": 0.75})


class OwnTurn(unittest.TestCase):
    """Each site's live run counts up to the start of its own turn (run_each)."""

    def contexts(self, command, today=None):
        tz = ZoneInfo("America/New_York")
        old = datetime(2026, 11, 30, 23, 56, tzinfo=tz)
        seen = []

        def run(c):
            seen.append(c.now)
            return 0
        args = SimpleNamespace(command=command, today=today, run=run)
        return [SimpleNamespace(site=f"s{k}.example", args=args, tz=tz, now=old)
                for k in range(2)], seen, old

    def test_live_takes_the_clock_at_each_turn(self):
        found, seen, old = self.contexts("live")
        before = datetime.now(timezone.utc)
        self.assertEqual(multisite.run_each(found), [0, 0])
        self.assertTrue(all(n > old and n >= before for n in seen), seen)
        self.assertEqual(str(seen[0].tzinfo), "America/New_York")

    def test_a_replay_and_other_commands_keep_theirs(self):
        found, seen, old = self.contexts("live", today="2026-11-30")
        multisite.run_each(found)
        self.assertEqual(seen, [old, old])
        found, seen, old = self.contexts("run-daily")
        multisite.run_each(found)
        self.assertEqual(seen, [old, old])


SITE = search_reports.SITE


class SearchPartKept(search_reports.Base):
    """search.json's engine part is kept in the site's folder and used again
    while the stored days are the same (search/part_cache.py)."""

    def page(self, h, live_dir):
        return SimpleNamespace(history=h, live_dir=live_dir)

    def part(self, live_dir):
        with self.history() as h:
            return data.engine_part(self.page(h, live_dir), SITE, "google",
                                    "sc-domain:alpha.example", None)

    def test_kept_and_used_again_with_the_same_bytes(self):
        fresh = json.dumps(self.part(None))
        self.assertFalse((self.folder / part_cache.NAME).exists(), "no folder: nothing kept")
        first = json.dumps(self.part(self.folder))
        self.assertEqual(first, fresh)
        self.assertTrue((self.folder / part_cache.NAME).exists())
        with mock.patch.object(data, "_worked_out", side_effect=AssertionError("worked out")):
            again = json.dumps(self.part(self.folder))
        self.assertEqual(again, fresh, "the kept part gives the very same file")

    def test_a_sync_that_stores_a_day_makes_it_again(self):
        self.part(self.folder)
        t = {"clicks": 5, "impressions": 50, "position": 3.0}
        with self.history() as h:
            days.write(h.db, SITE, "google", {date(2026, 10, 17): {
                "total": days.fold([["(all)", 5, 50, 3.0]], t, 1)}}, {},
                "sc-domain:alpha.example", now=datetime(2026, 10, 19, 9, 0, tzinfo=timezone.utc))
        got = self.part(self.folder)
        self.assertEqual(got["days"][-1]["day"], "2026-10-17")
        self.assertEqual(json.dumps(got), json.dumps(self.part(None)))

    def test_a_deleted_day_or_new_code_makes_it_again(self):
        self.part(self.folder)
        with self.history() as h, h.db:
            h.db.execute("DELETE FROM search_days WHERE day = '2026-10-05'")
        self.assertEqual(json.dumps(self.part(self.folder)), json.dumps(self.part(None)))
        kept = json.loads((self.folder / part_cache.NAME).read_text())
        kept["google"]["key"][0] = "older code"
        kept["google"]["part"] = {"days": [], "periods": {}}
        (self.folder / part_cache.NAME).write_text(json.dumps(kept))
        self.assertEqual(json.dumps(self.part(self.folder)), json.dumps(self.part(None)))

    def test_a_broken_file_is_no_error(self):
        (self.folder / part_cache.NAME).write_text("{not json")
        self.assertEqual(json.dumps(self.part(self.folder)), json.dumps(self.part(None)))
        self.assertIsInstance(json.loads((self.folder / part_cache.NAME).read_text()), dict)


class FormTimesOnce(unittest.TestCase):
    """The recount's form times are worked out once (MATERIALIZED): the same counts.
    The rows are test_conversions_form_page's (its setUp), not its tests."""
    setUp = form_page.FormPage.setUp
    conv = form_page.FormPage.conv
    visit = form_page.FormPage.visit

    def test_the_same_counts_either_way(self):
        hinted = audit_conversions_page.recount(self.path, form_page.SITE, form_page.UTC,
                                                     form_page.DAY, form_page.DAY)
        self.assertTrue(hinted)
        with mock.patch.object(audit_conversions_page, "MATERIALIZED", ""):
            plain = audit_conversions_page.recount(self.path, form_page.SITE, form_page.UTC,
                                                     form_page.DAY, form_page.DAY)
        self.assertEqual(hinted, plain)
        import sqlite3
        self.assertEqual(audit_conversions_page.MATERIALIZED != "",
                         sqlite3.sqlite_version_info >= (3, 35, 0))


if __name__ == "__main__":
    unittest.main()
