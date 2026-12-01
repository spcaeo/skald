"""Index status and section links (SKALD-72, GitHub #123).

Search Console's page rows include Google's jump links into a page's sections
("page#section"). URL Inspection always answers "URL is unknown to Google" for
such an address, and the answer was filed under the page's own path, so an
indexed page read "unknown to Google". Pinned here:

- candidates() asks about the page itself, once, whatever section links Search
  Console listed (their impressions count for the page), and a section link's
  old answer never counts as the page having been asked;
- reading (latest, counts, so the MCP and the page drawers) leaves out every
  stored answer about an address with a "#": they stay in the table (sites that
  keep everything), unread;
- the audit's second road counts the same way by its own SQL, and finds a
  reading that lets a section link's answer back in.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skald import audit_search_pages  # noqa: E402
from skald.search import days as sd, inspect  # noqa: E402
from skald.store import History  # noqa: E402

SITE = "example.com"
PROP = "sc-domain:example.com"
NOW = datetime(2026, 10, 18, 15, 0, tzinfo=timezone.utc)
DAY = date(2026, 10, 15)
PAGE = "https://www.example.com/review/"
OTHER = "https://www.example.com/pricing/"


def answer(url, verdict, coverage, when):
    return inspect.row_of(SITE, url, PROP, {"inspectionResult": {"indexStatusResult": {
        "verdict": verdict, "coverageState": coverage}}}, when)


def indexed(url, when):
    return answer(url, "PASS", "Submitted and indexed", when)


def unknown(url, when):
    return answer(url, "NEUTRAL", "URL is unknown to Google", when)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db_path = Path(tmp.name) / "history.sqlite"
        History(self.db_path).close()
        rows = [[PAGE, 3, 100, 4.0], [PAGE + "#pros-and-cons", 0, 500, 6.0],
                [PAGE + "#pricing", 0, 40, 9.0], [OTHER, 1, 200, 5.0]]
        with History(self.db_path) as h:
            sd.write(h.db, SITE, "google",
                     {DAY: {"total": sd.fold([], {"clicks": 4, "impressions": 840,
                                                  "position": 5.0}, 0),
                            "page": sd.fold(rows, None, sd.TOP["page"])}},
                     {DAY: True}, PROP, NOW)

    def keep(self, rows, now=NOW):
        with History(self.db_path) as h:
            inspect.write(h.db, rows, now)

    def candidates(self, now=NOW):
        with History(self.db_path) as h:
            return inspect.candidates(h.db, SITE, {}, now)


class Asking(Base):
    def test_a_page_is_asked_once_whatever_its_section_links(self):
        got = self.candidates()
        self.assertEqual(got, [PAGE, OTHER])      # 640 impressions with its sections, then 200
        self.assertFalse(any("#" in u for u in got))

    def test_a_section_links_old_answer_is_not_the_page_asked(self):
        self.keep([unknown(PAGE + "#pros-and-cons", NOW - timedelta(hours=2)),
                   indexed(OTHER, NOW - timedelta(hours=2))])
        self.assertEqual(self.candidates(), [PAGE])      # OTHER is fresh; PAGE never asked

    def test_the_page_asked_today_is_not_asked_again(self):
        self.keep([indexed(PAGE, NOW - timedelta(hours=2))])
        self.assertEqual(self.candidates(), [OTHER])


class Reading(Base):
    def test_a_newer_section_link_never_hides_the_pages_own_answer(self):
        self.keep([indexed(PAGE, NOW - timedelta(days=3)),
                   unknown(PAGE + "#pros-and-cons", NOW - timedelta(days=1)),
                   unknown(PAGE + "#pricing", NOW)])
        with History(self.db_path) as h:
            got = inspect.latest(h.db, SITE, "/review/")
            counted = inspect.counts(h.db, SITE)
            kept = h.db.execute("SELECT COUNT(*) FROM search_inspect").fetchone()[0]
        self.assertEqual(got["status"], "indexed")
        self.assertEqual(got["url"], PAGE)
        self.assertIsNone(got["before"])
        self.assertEqual(counted["pages"], 1)
        self.assertEqual(counted["by_status"], {"indexed": 1})
        self.assertEqual(counted["not_indexed"], [])
        self.assertEqual(kept, 3)                         # nothing deleted

    def test_only_section_links_asked_reads_as_never_asked(self):
        self.keep([unknown(PAGE + "#pricing", NOW)])
        with History(self.db_path) as h:
            self.assertIsNone(inspect.latest(h.db, SITE, "/review/"))
            self.assertIsNone(inspect.counts(h.db, SITE))

    def test_the_pages_own_change_is_still_named(self):
        self.keep([answer(PAGE, "NEUTRAL", "Crawled - currently not indexed",
                          NOW - timedelta(days=3)),
                   unknown(PAGE + "#pricing", NOW - timedelta(days=2)),
                   indexed(PAGE, NOW - timedelta(days=1))])
        with History(self.db_path) as h:
            got = inspect.latest(h.db, SITE, "/review/")
        self.assertEqual(got["status"], "indexed")
        self.assertEqual(got["before"]["status"], "crawled_not_indexed")


class SameRun(Base):
    def test_two_addresses_answered_in_one_run_read_the_same_every_time(self):
        http = "http://www.example.com/review/"
        self.keep([answer(http, "NEUTRAL", "Page with redirect", NOW), indexed(PAGE, NOW)])
        with History(self.db_path) as h:
            got = inspect.latest(h.db, SITE, "/review/")
            problems, _ = audit_search_pages.check(h.db, SITE)
        self.assertEqual((got["url"], got["status"]), (PAGE, "indexed"))   # https first
        self.assertEqual(problems, [])


class Audit(Base):
    def setUp(self):
        super().setUp()
        self.keep([indexed(PAGE, NOW - timedelta(days=3)),
                   unknown(PAGE + "#pros-and-cons", NOW - timedelta(days=1)),
                   unknown(PAGE + "#pricing", NOW),
                   answer(OTHER, "NEUTRAL", "Discovered - currently not indexed", NOW)])

    def check(self):
        with History(self.db_path) as h:
            return audit_search_pages.check(h.db, SITE)

    def test_the_second_road_agrees(self):
        problems, checked = self.check()
        self.assertEqual(problems, [])
        self.assertGreater(checked, 0)

    def test_counts_that_take_section_links_back_in_are_found(self):
        def with_sections(db, site):
            rows = db.execute("SELECT status FROM search_inspect WHERE site = ?",
                              (site,)).fetchall()
            by: dict = {}
            for (s,) in rows:
                by[s] = by.get(s, 0) + 1
            return {"pages": len(rows), "by_status": by}
        with mock.patch.object(inspect, "counts", with_sections):
            problems, _ = self.check()
        self.assertTrue(any(" index:" in p for p in problems), problems)

    def test_a_pages_status_read_from_a_section_link_is_found(self):
        real = inspect.latest

        def from_sections(db, site, path):
            got = real(db, site, path)
            if got and path == "/review/":
                got = {**got, "status": "unknown_to_google"}
            return got
        with mock.patch.object(inspect, "latest", from_sections):
            problems, _ = self.check()
        self.assertTrue(any("/review/ index" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
