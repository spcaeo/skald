"""SKALD-116: a short site-wide outage is one line, not every address it hit.

When a site was down for some minutes, every page asked for in those minutes answered 5xx and
Insights' server-errors to-do (and its "Fixes that failed" card) listed each of them as if each
page were broken. The day's log is now also counted by minute (server_error_minute,
server_error_minute_hits), outages.py finds the outages, and the to-do and its re-check show each
as one line with its errors left out of the addresses. A day collected before (no minute rows)
stays listed by address. The second count (audit_todos.outages_of) finds the same outages by its
own SQL and scan, and withholds the to-do when they differ.
"""
from __future__ import annotations

import sqlite3
import sys
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import audit_todos, outages, todo_marks, todos  # noqa: E402
from support import GOOGLEBOT, Sandbox, line, totals_for  # noqa: E402
from test_todos import ANCHOR, NOW, SITE, Fixture, served  # noqa: E402

UTC = timezone.utc
L = todos.LIMITS


def day_rows(minutes: dict[str, tuple[int, dict[str, int]]], people: int = 0) -> list[tuple]:
    """A day's counts rows from {"HH:MM": (requests, {path: 5xx})}: server_error_page, the two
    minute kinds and the groups' 5xx (people of them, the rest bots)."""
    page, rows = Counter(), []
    for hhmm, (req, paths) in minutes.items():
        rows.append((outages.HITS_KIND, hhmm, req))
        for path, n in paths.items():
            rows.append((outages.MINUTE_KIND, f"{hhmm} {path}", n))
            page[path] += n
    total = sum(page.values())
    rows += [("server_error_page", p, n) for p, n in page.items()]
    rows += [("status_people", "5xx", people)] if people else []
    rows += [("status_bots", "5xx", total - people)] if total - people else []
    return rows


def outage_minutes(start: str = "03:02", span: int = 6, per: int = 4, req: int = 30) -> dict:
    """Most requests failing for `span` minutes, each minute on its own `per` addresses."""
    h, m = int(start[:2]), int(start[3:])
    out = {}
    for i in range(span):
        at = h * 60 + m + i
        out[f"{at // 60:02d}:{at % 60:02d}"] = (req, {f"/page-{i}-{k}/": 5 for k in range(per)})
    return out


class Counting(unittest.TestCase):
    """The minute tally beside server_errors, and the rows kept."""

    def test_the_5xx_by_minute_add_up_to_the_5xx_by_address(self):
        t0 = datetime(2026, 10, 20, 10, 0, 5, tzinfo=UTC)
        lines = [line(t0, path="/a", status=500), line(t0, path="/b", status=502),
                 line(t0 + timedelta(seconds=20), path="/b", status=503), line(t0, path="/ok"),
                 line(t0 + timedelta(minutes=65), path="/c", status=500, agent="MyCompanyCrawler/1.0"),
                 line(t0 + timedelta(minutes=70), path="/d", agent=GOOGLEBOT)]
        totals = totals_for(lines)
        self.assertEqual(dict(totals.error_minutes), {("10:00", "/a"): 1, ("10:00", "/b"): 2})
        self.assertEqual(sum(totals.error_minutes.values()), sum(totals.server_errors.values()))
        # Every request but ours, in every minute; only minutes with a 5xx are kept.
        self.assertEqual((totals.minute_hits["10:00"], totals.minute_hits["11:10"]), (4, 1))
        self.assertEqual(outages.count_rows(totals), [
            (outages.MINUTE_KIND, "10:00 /a", 1), (outages.MINUTE_KIND, "10:00 /b", 2),
            (outages.HITS_KIND, "10:00", 4)])

    def test_a_day_without_a_5xx_or_with_too_many_rows_keeps_none(self):
        self.assertEqual(outages.count_rows(totals_for([line(datetime(2026, 10, 20, 9, tzinfo=UTC))])), [])
        many = totals_for([line(datetime(2026, 10, 20, 9, tzinfo=UTC), path="/x", status=500)])
        many.error_minutes = Counter({("09:00", f"/{i}"): 1 for i in range(outages.ROWS_MOST + 1)})
        self.assertEqual(outages.count_rows(many), [])

    def test_collect_keeps_the_minute_rows_in_the_sites_time(self):
        box = Sandbox(tz="America/New_York")
        try:
            day = datetime(2026, 10, 20, 12, tzinfo=UTC)      # 08:00 in New York
            lines = [line(day + timedelta(seconds=i), path=f"/p{i % 3}", status=500 if i % 2 else 200)
                     for i in range(10)]
            box.log(lines)
            code, _, err = box.run("collect", "--day", "2026-10-20")
            self.assertEqual(code, 0, err)
            db = sqlite3.connect(box.db)
            rows = dict(((k, nm), n) for k, nm, n in db.execute(
                "SELECT kind, name, n FROM counts WHERE kind LIKE 'server_error%'"))
            page = sum(n for (k, _), n in rows.items() if k == "server_error_page")
            minute = sum(n for (k, _), n in rows.items() if k == outages.MINUTE_KIND)
            self.assertEqual((page, minute), (5, 5))
            self.assertEqual(rows[(outages.HITS_KIND, "08:00")], 10)
            self.assertTrue(all(nm.startswith("08:00 /p") for (k, nm) in rows if k == outages.MINUTE_KIND))
            # The day audit recounts the log and finds the minute rows add up to its 5xx.
            code, out, err = box.run("audit", "--day", "2026-10-20")
            self.assertEqual(code, 0, out + err)
            db.execute("UPDATE counts SET n = n + 1 WHERE kind = ? AND name LIKE '08:00 /p1%'", (outages.MINUTE_KIND,))
            db.commit()
            code, out, err = box.run("audit", "--day", "2026-10-20")
            self.assertNotEqual(code, 0)
            self.assertIn("by minute", out + err)
            db.close()
        finally:
            box.close()


class Rule(unittest.TestCase):
    """outages.find, and the second count's own scan on the same rows."""

    def find(self, minutes):
        got = outages.find({m: [req, Counter(p)] for m, (req, p) in minutes.items()}, L)
        return [{k: v for k, v in o.items() if k != "by_path"} for o in got]

    def test_most_requests_failing_for_some_minutes_is_one_outage(self):
        mins = outage_minutes("03:02", span=6)
        mins["03:10"] = (100, {"/edge/": 12})        # 12% failing, two minutes after: same run
        self.assertEqual(self.find(mins), [{"from": "03:02", "to": "03:10", "minutes": 9,
                                            "errors": 132, "paths": 25}])

    def test_a_scanner_failing_on_many_addresses_while_the_site_works_is_no_outage(self):
        self.assertEqual(self.find({"10:57": (1393, {f"/.env.{i}": 1 for i in range(31)})}), [])

    def test_one_address_failing_all_day_is_no_outage(self):
        self.assertEqual(self.find({f"{h:02d}:00": (3, {"/broken/": 3}) for h in range(24)}), [])

    def test_failing_minutes_far_apart_are_two_runs(self):
        mins = {**outage_minutes("01:00", span=2, per=5), **outage_minutes("01:20", span=2, per=5)}
        self.assertEqual([(o["from"], o["to"]) for o in self.find(mins)], [("01:00", "01:01"), ("01:20", "01:21")])

    def test_one_crawler_in_a_quiet_minute_is_no_outage(self):
        # Every request of the minute failed, but they were one crawler's few broken pages.
        self.assertEqual(self.find({"03:00": (5, {f"/broken-{i}/": 1 for i in range(5)})}), [])
        self.assertEqual(self.find({"03:00": (3, {"/a/": 1, "/b/": 1, "/c/": 1}), "03:02": (2, {"/d/": 1, "/e/": 1})}), [])
        # Enough errors but too few addresses: one broken page, asked for again and again.
        self.assertEqual(self.find({"03:00": (40, {"/a/": 30, "/b/": 9})}), [])

    def test_a_run_that_never_reaches_the_peak_is_no_outage(self):
        mins = {f"02:{i:02d}": (100, {f"/slow-{i}-{k}/": 5 for k in range(4)}) for i in range(10)}   # 20%
        self.assertEqual(self.find(mins), [])


class TodoAndRecheck(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.f.sitemap(["/"])

    def tearDown(self):
        self.f.close()

    def build(self):
        p = self.f.page(NOW)
        body = todos.build(p)
        return p, body, {t["id"]: t for t in body["todos"]}

    def test_the_todo_shows_the_outage_as_one_line_and_lists_the_rest(self):
        mins = outage_minutes("03:02", span=6)
        mins["15:00"] = (200, {"/broken/": 4, "/page-0-0/": 1})      # failing on their own
        self.f.day(ANCHOR, counts=day_rows(mins, people=3), pages={"/": served(views=5)})
        _, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        t = got["server-errors"]
        self.assertEqual(t["outages"], [{"day": ANCHOR.isoformat(), "from": "03:02", "to": "03:07",
                                         "minutes": 6, "errors": 120, "paths": 24}])
        self.assertEqual(t["figures"], {"errors": 125, "paths": 2, "people": 3, "outages": 1, "outage_errors": 120})
        self.assertEqual(t["rows"], [{"path": "/broken/", "errors": 4}, {"path": "/page-0-0/", "errors": 1}])
        self.assertIn("120 of them were in one short outage, the whole site failing for some minutes.", t["proof"])

    def test_a_day_collected_before_the_minute_rows_stays_listed_by_address(self):
        rows = [r for r in day_rows(outage_minutes()) if r[0] not in (outages.MINUTE_KIND, outages.HITS_KIND)]
        self.f.day(ANCHOR, counts=rows, pages={"/": served(views=5)})
        _, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        t = got["server-errors"]
        self.assertEqual((t["outages"], t["figures"]["paths"], t["figures"]["outages"]), ([], 24, 0))

    def test_an_outage_address_folded_into_the_tail_comes_off_the_tail(self):
        rows = day_rows(outage_minutes("03:02", span=2, per=5))
        # server_error_page names only two of the eight addresses; the rest are its folded tail.
        page = [r for r in rows if r[0] == "server_error_page"]
        kept = page[:2] + [("server_error_page", "(all others)", sum(r[2] for r in page[2:]) + 7)]
        other = [r for r in rows if r[0] != "server_error_page"]
        self.f.day(ANCHOR, counts=other + kept, pages={"/": served(views=5)})
        _, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        t = got["server-errors"]
        self.assertEqual((t["outages"][0]["errors"], t["figures"]["errors"]), (50, 57))
        self.assertEqual(t["rows"], [{"path": "(all others)", "errors": 7}])

    def test_a_fix_with_only_an_outage_after_it_says_so(self):
        self.f.day(ANCHOR - timedelta(days=4), counts=day_rows({"09:00": (20, {"/old/": 6})}, people=2),
                   pages={"/": served(views=5)})
        for i in range(1, 4):
            self.f.day(ANCHOR - timedelta(days=3) + timedelta(days=i), pages={"/": served(views=5)})
        self.f.day(ANCHOR - timedelta(days=1), counts=day_rows(outage_minutes("04:49", span=8)),
                   pages={"/": served(views=5)})
        db = self.f.accounts()
        todo_marks.mark(db, SITE, "server-errors", "done", (ANCHOR - timedelta(days=3)).isoformat())
        db.close()
        _, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        r = got["server-errors"]["recheck"]
        self.assertEqual(r["outages"], [{"day": (ANCHOR - timedelta(days=1)).isoformat(), "from": "04:49",
                                         "to": "04:56", "minutes": 8, "errors": 160, "paths": 32}])
        self.assertEqual((r["still"], r["still_total"], r["other"], r["earlier"]), ([], 0, 0, 0))
        self.assertEqual((r["verdict"], r["figures"]), ("not_yet", {"errors": 160, "people": 0}))
        self.assertEqual(r["words"], "Not yet: 160 server errors since 21 Oct. All of them were in one short "
                                     "outage, the whole site failing for some minutes.")

    def test_the_second_count_withholds_an_outage_it_does_not_find(self):
        self.f.day(ANCHOR, counts=day_rows(outage_minutes()), pages={"/": served(views=5)})
        p, body, got = self.build()
        t = dict(got["server-errors"])
        self.assertEqual(audit_todos.check_todos(p.history.db, p.key, [t], p.live_dir, p.anchor.isoformat()), {})
        t["outages"] = [{**t["outages"][0], "to": "03:09"}]
        held = audit_todos.check_todos(p.history.db, p.key, [t], p.live_dir, p.anchor.isoformat())
        self.assertIn("the outages", held["server-errors"])

    def test_both_roads_find_the_same_outages_on_odd_days(self):
        mins = {**outage_minutes("00:00", span=3), **outage_minutes("23:58", span=2, per=5),
                "12:00": (5, {"/a/": 3, "/b/": 2}), "12:01": (9, {"/c/": 1}), "12:03": (4, {"/d/": 2, "/e/": 1})}
        self.f.day(ANCHOR, counts=day_rows(mins), pages={"/": served(views=5)})
        p, _, _ = self.build()
        mine = audit_todos.outages_of(p.history.db, p.key, [ANCHOR.isoformat()])[0]
        main = outages.errors_split(p.history, p.key, [ANCHOR.isoformat()], L, todos.GROUPS)["outages"]
        self.assertEqual(mine, main)
        # 12:00-12:03: five addresses, nine errors: under the floor, listed by address.
        self.assertEqual([(o["from"], o["to"]) for o in main], [("00:00", "00:02"), ("23:58", "23:59")])


if __name__ == "__main__":
    unittest.main()
