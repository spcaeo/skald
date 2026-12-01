"""A page's "updated" marks are its updates, not the sitemap re-dating every page
(SKALD-82, 1 Dec 2026).

Seen live: one page's chart had 8 update marks in a month, 7 of them only the
sitemap's. The site's sitemap plug-in re-dated hundreds of pages on one day
(a theme or cache rebuild), and the first sitemap read counted as an update for
every page. Pinned here, for the page dates' rows (page_dates.view), the sitemap
history alone (lifecycle.sitemap_changes, a site without page dates), the
drawers' before-and-after days (search/drill.update_days) and both audits:

- the first sitemap date Skald saw for a page is its baseline, never a mark;
- a day on which at least redates.BULK_MIN pages and redates.BULK_SHARE of the
  dated pages changed is one "re-dated" site event, and no page is marked for it;
- the page's own date is always a mark; the sitemap joins it on the same day;
- a sitemap-only change on another day is a (lighter) mark with the number of
  other pages changed that day.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import (audit_lastmod, audit_page_dates, lifecycle, redates,  # noqa: E402
                          sitemap, sitemap_dates)
from skald.search import drill  # noqa: E402
from skald.store import History  # noqa: E402

NY = ZoneInfo("America/New_York")
UTC = timezone.utc
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
SITE = "www.example.com"
PAGES = [f"/p{i:02d}/" for i in range(20)]


def _keep(folder: Path, day: str, dates: dict) -> None:
    """One kept sitemap day (its list, days.json entry and the lastmod history)."""
    got = {"paths": sorted(dates), "sources": ["https://example.com/sitemap.xml"],
           "skipped": 0, "truncated": False, "lastmod": {p: [d] for p, d in dates.items()}}
    sitemap.keep(folder, date.fromisoformat(day), got, f"{day}T06:00:00+00:00", UTC)


class Rule(unittest.TestCase):

    def test_the_first_date_is_the_baseline(self):
        marks, bulk = redates.judge({"/a/": [("2026-10-29", "2026-10-29")],
                                     "/b/": [("2026-10-29", "2026-10-29"),
                                             ("2026-11-05", "2026-11-05")]})
        self.assertEqual((marks, bulk), ({"/b/": {"2026-11-05": 0}}, []))

    def test_the_baseline_is_the_first_seen_and_a_date_going_back_is_no_change(self):
        # a date seen later that is older than the first one: the sitemap now says an
        # older date, no update on that old day; a later one is
        marks, _ = redates.judge({"/a/": [("2026-11-10", "2026-11-10T01:00:00Z"),
                                          ("2026-07-22", "2026-11-12T01:00:00Z"),
                                          ("2026-11-15", "2026-11-15T01:00:00Z")]})
        self.assertEqual(marks, {"/a/": {"2026-11-15": 0}})

    def test_another_value_on_the_baseline_day_is_no_change(self):
        marks, _ = redates.judge({"/a/": [("2026-11-10", "2026-11-10T00:00:00Z"),
                                          ("2026-11-10", "2026-11-10T09:00:00Z")]})
        self.assertEqual(marks, {})

    def test_a_cut_history_has_no_baseline(self):
        marks, _ = redates.judge({"/a/": [("2026-11-10", "2026-11-10")]}, cut={"/a/"})
        self.assertEqual(marks, {"/a/": {"2026-11-10": 0}})

    def test_the_bulk_thresholds(self):
        self.assertFalse(redates.is_bulk(redates.BULK_MIN - 1, 20))      # too few pages
        self.assertTrue(redates.is_bulk(redates.BULK_MIN, 20))
        self.assertTrue(redates.is_bulk(50, 1000))                      # 5% of 1,000
        self.assertFalse(redates.is_bulk(49, 1000))
        self.assertTrue(redates.is_bulk(redates.BULK_PAGES, 7000))     # 100 pages, any size
        self.assertFalse(redates.is_bulk(redates.BULK_PAGES - 1, 7000))
        seen = {p: [("2026-10-29", "2026-10-29"), ("2026-11-09", "2026-11-09")]
                for p in PAGES[:12]}
        seen.update({p: [("2026-10-29", "2026-10-29")] for p in PAGES[12:]})
        seen[PAGES[15]].append(("2026-11-20", "2026-11-20"))
        seen[PAGES[16]].append(("2026-11-20", "2026-11-20"))
        marks, bulk = redates.judge(seen)
        self.assertEqual(bulk, [{"day": "2026-11-09", "pages": 12, "dated": 20}])
        self.assertEqual(marks, {PAGES[15]: {"2026-11-20": 1}, PAGES[16]: {"2026-11-20": 1}})


class SitemapHistory(unittest.TestCase):
    """A site without page dates: the marks its sitemap history makes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.config = {"site": {"name": SITE}, "_resolved": {"live_dir": str(self.dir)},
                       "report": {"timezone": "America/New_York"}}
        first = {p: "2026-10-29" for p in PAGES}
        _keep(self.dir, "2026-10-29", first)
        redated = {**first, **{p: "2026-11-09" for p in PAGES[:15]}}
        _keep(self.dir, "2026-11-09", redated)                  # 15 of 20 re-dated at once
        edited = {**redated, PAGES[18]: "2026-11-20", PAGES[19]: "2026-11-20"}
        _keep(self.dir, "2026-11-20", edited)                   # two pages edited

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_the_edits_are_marked(self):
        got = lifecycle.page_dates(self.config, self.dir)
        self.assertEqual(got[PAGES[0]]["lastmod_marks"], [])            # baseline + re-dated
        self.assertEqual(len(got[PAGES[0]]["lastmod_seen"]), 2)        # the raw dates stay
        self.assertEqual(got[PAGES[17]]["lastmod_marks"], [])           # the baseline only
        self.assertEqual(got[PAGES[18]]["lastmod_marks"], [
            {"day": "2026-11-20", "at": "2026-11-20", "sources": ["sitemap"], "others": 1}])
        self.assertEqual(lifecycle.redated(self.config, self.dir),
                         [{"day": "2026-11-09", "pages": 15, "dated": 20}])

    def test_the_drawers_before_and_after_days(self):
        with History(self.dir / "history.sqlite") as h:
            self.assertEqual(drill.update_days(h.db, SITE, PAGES[0], self.config, NY), [])
            self.assertEqual(drill.update_days(h.db, SITE, PAGES[18].rstrip("/"), self.config,
                                               NY), ["2026-11-20"])

    def test_the_chart_and_the_drawers_use_one_rule(self):
        """A page Skald read but whose rows hold no sitemap date keeps the sitemap
        history's marks, in page_index and in the before-and-after days alike; once
        its rows hold the sitemap's dates, those rows decide both."""
        with History(self.dir / "history.sqlite") as h:
            with h.db as db:
                db.execute("INSERT INTO page_checks VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (SITE, PAGES[18], "2026-11-21T09:00:00Z", "not_given", 200, None,
                            None))
            got = lifecycle.page_dates(self.config, self.dir, h, SITE)[PAGES[18]]
            self.assertEqual([c["day"] for c in got["lastmod_marks"]], ["2026-11-20"])
            self.assertEqual(drill.update_days(h.db, SITE, PAGES[18], self.config, NY),
                             ["2026-11-20"])
            self.assertEqual(audit_page_dates.own_pages(h.db, SITE, NY), set())
            with h.db as db:
                db.execute("INSERT INTO page_dates VALUES (?, ?, 'modified', '2026-10-29', "
                           "'sitemap', '2026-10-29T04:00:00Z')", (SITE, PAGES[18]))
            got = lifecycle.page_dates(self.config, self.dir, h, SITE)[PAGES[18]]
            self.assertEqual((got["lastmod_marks"], got["changes"]), ([], []))
            self.assertEqual(drill.update_days(h.db, SITE, PAGES[18], self.config, NY), [])
            self.assertEqual(audit_page_dates.own_pages(h.db, SITE, NY), {PAGES[18]})

    def test_the_audit_agrees_and_catches_a_mark_on_a_redated_day(self):
        shown = lifecycle.page_dates(self.config, self.dir)
        said = lifecycle.redated(self.config, self.dir)
        self.assertEqual(audit_lastmod.recheck(self.config, self.dir, shown,
                                               shown_redates=said), [])
        shown[PAGES[0]]["lastmod_marks"] = [{"day": "2026-11-09", "at": "2026-11-09",
                                             "sources": ["sitemap"], "others": 14}]
        problems = audit_lastmod.recheck(self.config, self.dir, shown, shown_redates=[])
        self.assertEqual(len(problems), 2, problems)
        self.assertTrue(any(f"{PAGES[0]}: lastmod_marks" in p for p in problems), problems)
        self.assertTrue(any("re-dated days" in p for p in problems), problems)
        # a page with page dates' rows shows no sitemap-only marks of its own
        mine = audit_lastmod.expected(json.loads(sitemap_dates.path_of(self.dir).read_text()),
                                      None, {}, {PAGES[18]})
        self.assertEqual(mine[PAGES[18]]["lastmod_marks"], [])

    def test_a_page_past_the_cap_has_no_baseline_left(self):
        folder = self.dir
        kept = json.loads(sitemap_dates.path_of(folder).read_text())
        kept["paths"]["/long/"] = {"now": "2026-11-20", "last": "2026-11-20", "seen": [
            [f"2026-10-{d:02d}", f"2026-10-{d:02d}"] for d in range(1, sitemap_dates.CAP + 1)]}
        marks, _ = audit_lastmod.marks({"/long/": [(d, d) for d, _ in
                                                   kept["paths"]["/long/"]["seen"]]},
                                       {"/long/"})
        self.assertEqual(len(marks["/long/"]), sitemap_dates.CAP)
        sitemap_dates.path_of(folder).write_text(json.dumps(kept))
        got = lifecycle.page_dates(self.config, folder)
        self.assertEqual(len(got["/long/"]["lastmod_marks"]), sitemap_dates.CAP)


class PageDatesRows(unittest.TestCase):
    """A site with page dates: the marks its rows make, and audit_page_dates' recount."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.config = {"site": {"name": SITE, "page_dates": True},
                       "report": {"timezone": "America/New_York"},
                       "_resolved": {"live_dir": str(self.dir)}}
        self.history = History(self.dir / "history.sqlite")
        rows = []
        for p in PAGES:                                       # the first read: the baseline
            rows.append((p, "modified", "2026-10-29", "sitemap", "2026-10-29T04:00:00Z"))
        for p in PAGES[:14]:                                  # 9 Nov: 14 of 20 re-dated
            rows.append((p, "modified", "2026-11-09T15:00:00Z", "sitemap",
                         "2026-11-09T18:00:00Z"))
        rows += [                                             # page 0's real edit, on 9 Nov
            (PAGES[0], "modified", "2026-11-09T14:00:00Z", "jsonld", "2026-11-09T19:00:00Z"),
            # page 19: the sitemap alone says it changed, with page 18
            (PAGES[19], "modified", "2026-11-20", "sitemap", "2026-11-20T09:00:00Z"),
            (PAGES[18], "modified", "2026-11-20", "sitemap", "2026-11-20T09:00:00Z"),
            # page 17: its own date only, on its first sitemap day
            (PAGES[17], "modified", "2026-10-29T08:00:00Z", "meta", "2026-10-30T09:00:00Z")]
        with self.history.db as db:
            db.executemany("INSERT INTO page_dates VALUES (?, ?, ?, ?, ?, ?)",
                           [(SITE, *r) for r in rows])
            db.executemany("INSERT INTO page_checks VALUES (?, ?, ?, ?, ?, ?, ?)", [
                (SITE, PAGES[0], "2026-11-09T19:00:00Z", "dated", 200, None, None),
                (SITE, PAGES[17], "2026-10-30T09:00:00Z", "dated", 200, None, None)])

    def tearDown(self):
        self.history.db.close()
        self.tmp.cleanup()

    def test_the_marks(self):
        got = lifecycle.page_dates(self.config, self.dir, self.history, SITE)
        # the page's own edit stands on the re-dated day, the sitemap agreeing
        self.assertEqual(got[PAGES[0]]["changes"], [
            {"day": "2026-11-09", "at": "2026-11-09T15:00:00Z", "sources": ["jsonld", "sitemap"]}])
        self.assertEqual(got[PAGES[1]]["changes"], [])                # baseline + re-dated
        self.assertEqual(got[PAGES[19]]["changes"], [
            {"day": "2026-11-20", "at": "2026-11-20", "sources": ["sitemap"], "others": 1}])
        self.assertEqual(got[PAGES[17]]["changes"], [
            {"day": "2026-10-29", "at": "2026-10-29T08:00:00Z", "sources": ["meta", "sitemap"]}])
        # pages with rows show no marks from the sitemap history beside them
        self.assertTrue(all(v["lastmod_marks"] == [] for v in got.values()))
        self.assertEqual(lifecycle.redated(self.config, self.dir, self.history, SITE),
                         [{"day": "2026-11-09", "pages": 14, "dated": 20}])
        self.assertEqual(drill.update_days(self.history.db, SITE, PAGES[1], self.config, NY), [])
        self.assertEqual(drill.update_days(self.history.db, SITE, PAGES[0], self.config, NY),
                         ["2026-11-09"])

    def test_the_audit_agrees_and_catches_a_redated_mark(self):
        shown = lifecycle.page_dates(self.config, self.dir, self.history, SITE)
        said = lifecycle.redated(self.config, self.dir, self.history, SITE)
        self.assertEqual(audit_page_dates.recheck(self.history.db, SITE, NY, shown, NOW,
                                                  shown_redates=said), [])
        shown[PAGES[1]]["changes"] = [{"day": "2026-11-09", "at": "2026-11-09T15:00:00Z",
                                       "sources": ["sitemap"], "others": 13}]
        problems = audit_page_dates.recheck(self.history.db, SITE, NY, shown, NOW,
                                            shown_redates=[])
        self.assertEqual(len(problems), 2, problems)
        self.assertTrue(any(f"{PAGES[1]}: changes" in p for p in problems), problems)
        self.assertTrue(any("re-dated days" in p for p in problems), problems)

    def test_the_page_index_says_the_redated_days(self):
        from types import SimpleNamespace
        p = SimpleNamespace(config=self.config, history=self.history, tz=NY, live_dir=self.dir,
                            today=date(2026, 11, 30), anchor=date(2026, 11, 29))
        got = lifecycle._build(p, SITE)
        self.assertEqual(got["meta"]["redates"], [{"day": "2026-11-09", "pages": 14, "dated": 20}])


if __name__ == "__main__":
    unittest.main()
