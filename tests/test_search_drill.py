"""The Search drill-down (SKALD-73), Positions' story (SKALD-74) and the
likely-automated searches (SKALD-75), against 28 days written as the sync writes
them (tests/search_drill_data.py, the cases of GitHub #124 and #125 with
example hosts).

Pinned: the automated rule's two kinds and what it leaves alone (a steady
search people click elsewhere, eight words, a burst too small to judge); the
people-only figures; one section-link rule for the Search tab and the page
drawer; the flags over final days only; the position bands; clicks per bucket;
a page's searches, sections, other addresses, "add them together", before and
after each update, first impression and Googlebot's latest fetch; a search's
pages, the page Google preferred and the hand-overs; the search over every
row; the helper's routes; and each second road matching, then catching a
planted error."""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import search_drill_data as SD  # noqa: E402
from skald import (audit_search_auto, audit_search_drill,  # noqa: E402
                          audit_search_reports)
from skald.search import automated, data, drill, page_panel, reports  # noqa: E402
from skald.search import days as sd  # noqa: E402
from skald.store import History  # noqa: E402

TZ = ZoneInfo("America/Toronto")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.tmp.name) / "history.sqlite"
        with History(cls.db_path) as h:
            SD.write(h.db)
            h.db.execute("INSERT INTO page_milestones (site, path, kind, who, at, via) VALUES "
                         "(?, ?, 'googlebot_latest', '', ?, ?)",
                         (SD.SITE, "/project/clickup-review/", "2026-10-27T08:00:00+00:00", "200"))
            h.db.commit()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def history(self):
        return History(self.db_path)

    def stored(self, h, first=SD.FIRST, last=SD.LAST):
        return sd.read(h.db, SD.SITE, "google", first, last)


# ------------------------------------------------------------- SKALD-75: the rule

class Automated(Base):
    def test_the_two_kinds_and_what_is_left_alone(self):
        with self.history() as h:
            stored, _ = self.stored(h)
        got = automated.for_window(stored, SD.LAST.isoformat())
        self.assertEqual((got["first"], got["last"], got["days"]), ("2026-07-31", "2026-10-28", 28))
        marked = got["queries"]
        self.assertEqual(sorted(marked), sorted(["monday vs asana", SD.LONG]))
        why, clicks, shown, pos, expect, busy = marked["monday vs asana"]
        self.assertEqual((why, clicks, shown, pos), ("burst", 1, 152500, 6.0))
        self.assertEqual(expect, 228.8)            # 152,500 x 0.15%
        self.assertGreater(busy, 0.9)              # its three busiest days
        self.assertEqual(marked[SD.LONG][:3], ["long", 0, 30])
        self.assertNotIn("steady brand", marked)   # few clicks, but every day the same

    def test_judge_edges(self):
        steady = [100] * 28
        # floor expects under FLOOR_CLICKS: not judged
        self.assertIsNone(automated.judge("x", 0, 300, 8.0, [100, 100, 100], 28))
        # bursty and few clicks: marked; one click more than half the floor: not
        self.assertEqual(automated.judge("x", 0, 10000, 2.0, [9000] + [40] * 25, 28)[0], "burst")
        self.assertIsNone(automated.judge("x", 15, 10000, 2.0, [9000] + [40] * 25, 28))
        self.assertIsNone(automated.judge("x", 0, 2800, 2.0, steady, 28))
        # past page two: no floor
        self.assertIsNone(automated.judge("x", 0, 10 ** 6, 21.0, [10 ** 6], 28))
        long = "one two three four five six seven eight nine"
        self.assertEqual(automated.judge(long, 0, 20, 4.0, [20], 28)[0], "long")
        self.assertIsNone(automated.judge(long, 1, 500, 4.0, [500], 28))
        self.assertIsNone(automated.judge(long, 0, 19, 4.0, [19], 28))
        self.assertIsNone(automated.judge(long.rsplit(" ", 1)[0], 0, 500, 4.0, [500], 28))
        self.assertEqual([automated.floor_of(p) for p in (1.0, 3.0, 3.01, 6.0, 10.0, 20.0, 20.1)],
                         [0.003, 0.003, 0.0015, 0.0015, 0.0006, 0.00015, None])
        self.assertEqual((automated.busy_days(28), automated.busy_days(90)), (3, 9))

    def test_search_operators(self):
        """SKALD-77: a search written with operators is marked whatever its figures;
        "site: x" (a space) and ordinary colons are words."""
        for q in ('-site:facebook.com -site:fb.me ("monday.com" or "mondaydotcom")',
                  "site:alpha.example/en-us/", "inurl:pricing crm", "FILETYPE:pdf report",
                  '("clickup" or "click up") review', "(site:alpha.example", "+inurl:blog",
                  "crm before:2025-11-25 after:2025-01-01"):
            self.assertTrue(automated.operator(q), q)
            self.assertEqual(automated.judge(q, 0, 3, 5.7, [3], 28)[0], "operator", q)
            self.assertTrue(audit_search_auto._uses_operator(q), q)
        for q in ("site visit checklist", "before: after photos", "10:30 meeting",
                  "ratio 2:1", "kitchen before and after: ideas", "site::x", '"clickup" review',
                  "foo-site:bar", "a+site:b", '"a" or "b', "clear cache:chrome", "before:after"):
            self.assertFalse(automated.operator(q), q)
            self.assertFalse(audit_search_auto._uses_operator(q), q)
        self.assertEqual(automated.why({}, "site:alpha.example"), "operator")
        self.assertEqual(automated.why({"x": ["burst"]}, "x"), "burst")
        self.assertIsNone(automated.why(None, "x"))
        self.assertIn("site", automated.rules()["operators"])

    def test_people_only_figures(self):
        with self.history() as h:
            got = reports.for_site(h.db, SD.SITE)
        p = got["28"]["people"]
        self.assertEqual((p["marked"], p["marked_clicks"], p["marked_impressions"]),
                         (2, 1, 152530))
        self.assertEqual(p["people_impressions"], p["impressions"] - 152530)
        self.assertEqual(p["people_clicks"], p["clicks"] - 1)
        self.assertAlmostEqual(p["people_ctr"], p["people_clicks"] / p["people_impressions"], 6)
        self.assertEqual(p["folded_days"], 0)
        seven = got["7"]["people"]
        self.assertEqual(seven["marked"], 1)       # the long search is from the first days

    def test_marks_reach_the_rows(self):
        with self.history() as h:
            got = reports.for_site(h.db, SD.SITE)["28"]
        rows = {r["key"]: r for r in got["positions"]["query"]["rows"]}
        self.assertEqual((rows["monday vs asana"]["auto"], rows[SD.LONG]["auto"],
                          rows["steady brand"]["auto"]), ("burst", "long", None))
        self.assertNotIn("auto", got["positions"]["page"]["rows"][0])

    def test_search_json_carries_the_marks(self):
        class P:
            key = SD.SITE
            config = {}
            tz = TZ
        with self.history() as h:
            P.history = h
            part = data.engine_part(P, SD.SITE, "google", "sc-domain:alpha.example", None)
        self.assertEqual(sorted(part["automated"]["queries"]), sorted(["monday vs asana", SD.LONG]))
        self.assertIn("people", part["periods"]["28"])

    def test_the_second_road_agrees_then_catches_a_change(self):
        with self.history() as h:
            self.assertEqual(audit_search_auto.check(h.db, SD.SITE), [])
            real = automated.judge
            with mock.patch.object(automated, "judge",
                                   lambda q, *a: real(q, *a) or (["burst", 1, 1] if q == "steady brand" else None)):
                found = audit_search_auto.check(h.db, SD.SITE)
            self.assertTrue(any("search marks" in f for f in found), found)
            real_people = automated.people

            def off(*a):
                got = real_people(*a)
                got["people_clicks"] += 1
                return got
            with mock.patch.object(automated, "people", off):
                found = audit_search_auto.check(h.db, SD.SITE)
            self.assertTrue(any("search people" in f for f in found), found)


class Operators(unittest.TestCase):
    """SKALD-77: the "operator" mark on stored days: one before the 90-day window
    (marked by its text, 0 figures in the window), one only a page's query_page rows
    name (the page drawer marks it), and the second road agreeing."""
    OLD_Q = "site:beta.example/en-us/"
    QP_Q = '-site:facebook.com -site:x.com ("beta" or "betadotcom")'
    PAGE = "https://www.beta.example/guide/"

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.tmp.name) / "history.sqlite"
        last, old = date(2026, 11, 28), date(2026, 8, 1)       # 120 days apart
        qp = sd.QP_SEP

        def blob(rows, kind):
            return sd.fold(rows, None, sd.TOP[kind])
        days = {
            old: {"total": sd.fold([], {"clicks": 0, "impressions": 12, "position": 3.0}, 0),
                  "query": blob([[cls.OLD_Q, 0, 12, 3.0]], "query")},
            last: {"total": sd.fold([], {"clicks": 1, "impressions": 53, "position": 6.0}, 0),
                   "query": blob([["beta guide", 1, 50, 6.0]], "query"),
                   "page": blob([[cls.PAGE, 1, 53, 6.0]], "page"),
                   "query_page": blob([[f"beta guide{qp}{cls.PAGE}", 1, 50, 6.0],
                                       [f"{cls.QP_Q}{qp}{cls.PAGE}", 0, 3, 5.7]], "query_page")}}
        with History(cls.db_path) as h:
            sd.write(h.db, "beta.example", "google", days, {old: True, last: True},
                     "sc-domain:beta.example", SD.NOW)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_marked_wherever_listed(self):
        with History(self.db_path) as h:
            got = reports.for_site(h.db, "beta.example")
            stored, _ = sd.read(h.db, "beta.example", "google", date(2025, 7, 1), date(2026, 11, 28))
            marks = automated.for_window(stored, "2026-11-28")["queries"]
            self.assertEqual(marks[self.OLD_Q], ["operator", None, None, None, None, None])
            self.assertNotIn(self.QP_Q, marks)       # no query row: its text marks it where listed
            rows = {r["key"]: r for r in got["480"]["positions"]["query"]["rows"]}
            self.assertEqual((rows[self.OLD_Q]["auto"], rows["beta guide"]["auto"]), ("operator", None))
            p = got["480"]["people"]
            self.assertEqual((p["marked"], p["marked_impressions"], p["people_impressions"]),
                             (1, 12, 53))
            drawer = page_panel.answer(h.db, "beta.example", "/guide/", 28, tz=TZ)
            self.assertEqual(drawer["auto"], {self.QP_Q: "operator"})
            one = drill.query_answer(h.db, "beta.example", self.QP_Q, 28)
            self.assertEqual(one["auto"][0], "operator")
            self.assertEqual(audit_search_auto.check(h.db, "beta.example"), [])

    def test_the_second_road_catches_a_missing_operator_mark(self):
        real = automated.operator
        with History(self.db_path) as h, \
                mock.patch.object(automated, "operator", lambda q: False if q == self.OLD_Q else real(q)):
            drill._MARKS.clear()
            found = audit_search_auto.check(h.db, "beta.example")
        drill._MARKS.clear()
        self.assertTrue(any("search marks" in f for f in found), found)


# --------------------------------------------- SKALD-73/74: one page, one row; flags

class Reports(Base):
    def test_section_links_are_the_page_s_rows(self):
        with self.history() as h:
            got = reports.for_site(h.db, SD.SITE)["28"]
            stored, finals = self.stored(h)
        pages = {r["key"]: r for r in got["positions"]["page"]["rows"]}
        self.assertIn(SD.REVIEW, pages)
        self.assertFalse(any("#" in k for k in pages))
        self.assertEqual(pages[SD.REVIEW]["impressions"], 28 * (60 + 20 + 10 + 30 + 0) + 3 * 10)
        table = data.period(stored, finals, SD.LAST.isoformat(), 28)["page"]
        row = next(r for r in table["rows"] if r[0] == SD.REVIEW)
        self.assertEqual(row[2], pages[SD.REVIEW]["impressions"])
        self.assertFalse(any("#" in r[0] for r in table["rows"]))
        self.assertEqual([s[:3] for s in table["sections"][SD.REVIEW]],
                         [["what-is", 0, 560], ["pricing", 0, 280]])
        self.assertEqual(reports.page_key(SD.REVIEW + "#x"), SD.REVIEW)
        self.assertEqual(reports.qp_key(f"c# tips{SD.QP}{SD.REVIEW}#x"), f"c# tips{SD.QP}{SD.REVIEW}")

    def test_flags_judge_final_days_only(self):
        with self.history() as h:
            got = reports.for_site(h.db, SD.SITE)
        rows = {r["key"]: r for r in got["28"]["positions"]["query"]["rows"]}
        self.assertEqual(rows["falling query"]["trend"],
                         {"from": 2.0, "to": 10.0, "change": -8.0, "flag": "drop"})
        self.assertEqual(rows["small move"]["trend"]["flag"], None)       # 3 of 40
        self.assertEqual(rows["small move"]["trend"]["change"], -3.0)
        # 7 days: 5 final points, under 2 x 3: no judgement
        seven = {r["key"]: r for r in got["7"]["positions"]["query"]["rows"]}
        self.assertIsNone(seven["falling query"]["trend"])
        buckets = [{"provisional": False}] * 6 + [{"provisional": True}]
        self.assertEqual(reports.trend([1, 1, 1, 9, 9, 9, 50], buckets)["to"], 9.0)
        self.assertEqual(reports.trend([30, 30, 30, 26, 26, 26], buckets[:6])["flag"], None)
        self.assertEqual(reports.trend([30, 30, 30, 20, 20, 20], buckets[:6])["flag"], "climb")

    def test_bands_and_clicks_per_bucket(self):
        with self.history() as h:
            got = reports.for_site(h.db, SD.SITE)["28"]["positions"]
        first = got["bands"]["all"][0]
        # day 1: clickup review 3.3 (top 3)... counted by band
        self.assertEqual(sum(first), 7)              # 7 searches on the first day
        self.assertEqual(sum(got["bands"]["people"][0]), 5)
        self.assertEqual(len(got["bands"]["all"]), 28)
        rows = {r["key"]: r for r in got["query"]["rows"]}
        self.assertEqual(rows["monday vs asana"]["clicked"][20], 1)
        self.assertEqual(rows["falling query"]["clicked"], [1] * 28)
        self.assertEqual([reports.band_of(p) for p in (1, 3.0, 3.01, 10, 20, 20.5)],
                         [0, 0, 1, 1, 2, 3])

    def test_the_second_road_agrees_then_catches_a_change(self):
        with self.history() as h:
            self.assertEqual(audit_search_reports.check(h.db, SD.SITE), [])
            real = reports.trend
            with mock.patch.object(reports, "trend", lambda p, b: real(p, b) and {**real(p, b), "flag": "climb"}):
                found = audit_search_reports.check(h.db, SD.SITE)
            self.assertTrue(any("trend" in f for f in found), found)
            real_bands = reports.bands

            def off(*a):
                got = real_bands(*a)
                got["all"][0][0] += 1
                return got
            with mock.patch.object(reports, "bands", off):
                found = audit_search_reports.check(h.db, SD.SITE)
            self.assertTrue(any("bands" in f for f in found), found)
            real_page = reports.page_key
            with mock.patch.dict(reports.FOLD, {"page": lambda k: str(k)}):
                found = audit_search_reports.check(h.db, SD.SITE)
            self.assertTrue(any("positions page" in f for f in found), found)
            self.assertIs(reports.page_key, real_page)


# ------------------------------------------------------------- SKALD-73: drawers

class PageDrawer(Base):
    def answer(self, path="/project/clickup-review/", **k):
        with self.history() as h:
            return page_panel.answer(h.db, SD.SITE, path, tz=TZ, **k)

    def test_searches_sections_and_other_addresses(self):
        got = self.answer(per=28)
        self.assertEqual((got["first"], got["last"], got["length"]), ("2026-10-01", "2026-10-28", 28))
        self.assertEqual(got["queries_count"], 3)
        self.assertEqual(got["named_clicks"], 28 * 3)
        self.assertEqual([q["query"] for q in got["queries"]], ["clickup review", "clickup pricing", SD.LONG])
        self.assertEqual([(s["section"], s["impressions"]) for s in got["sections"]],
                         [("what-is", 560), ("pricing", 280)])
        others = {o["path"]: o for o in got["others"]}
        self.assertEqual((others["/en-us/project/clickup-review/"]["relation"],
                          others["/blog/clickup-review/"]["relation"], others["/pricing/"]["relation"]),
                         ("language", "same_name", "other"))
        self.assertEqual((others["/en-us/project/clickup-review/"]["shared"],
                          others["/en-us/project/clickup-review/"]["impressions"]), (1, 224))
        self.assertEqual(others["/pricing/"]["impressions"], 560)      # "clickup pricing" only
        t = got["together"]
        self.assertEqual((t["addresses"], t["impressions"]),
                         (3, got["totals"]["impressions"] + 224 + 168))
        self.assertEqual((got["first_shown"], got["history_first"]), ("2026-10-01", "2026-10-01"))
        self.assertEqual(got["googlebot"], {"at": "2026-10-27T08:00:00+00:00", "status": 200})
        self.assertEqual(got["auto"], {SD.LONG: "long"})

    def test_the_page_s_search_lines(self):
        got = self.answer(per=28)
        lines = got["lines"]
        self.assertEqual((lines["size"], len(lines["buckets"])), (1, 28))
        self.assertEqual([r["key"] for r in lines["rows"]], ["clickup review", "clickup pricing", SD.LONG])
        self.assertEqual(lines["rows"][0]["points"][0], round((60 * 3 + 20 * 4 + 10 * 5) / 90, 2))
        self.assertNotIn("lines", self.answer(days=28))
        self.assertEqual(self.answer(per=480)["length"], 480)
        self.assertEqual(self.answer(per=12, days=900)["length"], 480)  # not a period: days

    def test_before_and_after_each_update(self):
        with mock.patch.object(drill, "update_days", lambda *a: ["2026-10-10", "2026-10-25", "2026-11-30"]):
            got = self.answer(per=28)
        e = got["edits"]
        self.assertEqual([x["day"] for x in e], ["2026-10-10", "2026-10-25"])
        b, a = e[0]["before"], e[0]["after"]
        self.assertEqual((b["first"], b["last"], b["stored"], b["known"], b["impressions"]),
                         ("2026-10-03", "2026-10-09", 7, 7, 7 * 120 + 10))   # + the long search on 3 Oct
        self.assertEqual((a["first"], a["last"], a["known"], a["provisional"]),
                         ("2026-10-11", "2026-10-17", 7, 0))
        late = e[1]["after"]
        self.assertEqual((late["stored"], late["known"], late["provisional"]), (3, 3, 2))
        self.assertFalse(e[0]["overlap"])
        early = drill.edits({}, {}, ["2026-10-05", "2026-10-08"], "2026-10-01", "2026-10-28")
        self.assertTrue(early[0]["overlap"])
        self.assertIsNone(early[0]["before"]["clicks"])

    def test_relations(self):
        for a, b, want in (("/x/review/", "/en-us/x/review/", "language"),
                           ("/fr/x/", "/x/", "language"), ("/x/review/", "/blog/review/", "same_name"),
                           ("/x/review/", "/pricing/", "other"), ("/", "/en/", "language")):
            self.assertEqual(drill.relation(a, b), want, (a, b))
            self.assertEqual(audit_search_drill._relation(a, b), want, (a, b))


class QueryDrawer(Base):
    def test_pages_preferred_and_hand_overs(self):
        with self.history() as h:
            got = drill.query_answer(h.db, SD.SITE, "monday vs asana", "28")
        self.assertEqual(got["auto"][0], "burst")
        self.assertEqual([p["path"] for p in got["pages"]],
                         ["/compare/monday-vs-asana/", "/blog/monday-vs-asana/"])
        self.assertEqual(got["pages"][1]["impressions"], 1400)
        self.assertAlmostEqual(sum(p["share"] for p in got["pages"]), 1.0, 3)
        self.assertEqual(got["handovers"], [{"first": "2026-10-15", "from": "/blog/monday-vs-asana/",
                                             "to": "/compare/monday-vs-asana/"}])
        self.assertEqual(got["preferred"][0]["path"], "/blog/monday-vs-asana/")
        self.assertEqual(got["row"]["key"], "monday vs asana")
        self.assertEqual(len(got["page_lines"]), 2)

    def test_a_search_s_sections_and_refusals(self):
        with self.history() as h:
            got = drill.query_answer(h.db, SD.SITE, "clickup review", 28)
            self.assertEqual(got["pages"][0]["path"], "/project/clickup-review/")
            self.assertEqual([s["section"] for s in got["pages"][0]["sections"]], ["what-is", "pricing"])
            self.assertFalse(drill.query_answer(h.db, SD.SITE, "", 28)["ok"])
            self.assertFalse(drill.query_answer(h.db, SD.SITE, "x", 12)["ok"])
            self.assertEqual(drill.query_answer(h.db, "other.example", "x", 28)["connected"], False)


class FindAll(Base):
    def test_every_row_not_only_the_tracked(self):
        with self.history() as h:
            got = drill.find(h.db, SD.SITE, "query", "CLICKUP", 28)
            self.assertEqual((got["matched"], got["keys"]), (3, 7))
            self.assertEqual([r["key"] for r in got["rows"]], ["clickup review", "clickup pricing", SD.LONG])
            self.assertEqual(got["rows"][2]["auto"], "long")
            pages = drill.find(h.db, SD.SITE, "page", "review", 28)
            self.assertEqual([r["key"] for r in pages["rows"]], [SD.REVIEW, SD.LANG, SD.OLD])
            self.assertFalse(drill.find(h.db, SD.SITE, "country", "x", 28)["ok"])
            self.assertFalse(drill.find(h.db, SD.SITE, "query", " ", 28)["ok"])


class DrillAudit(Base):
    def test_the_second_road_agrees_then_catches_a_change(self):
        with self.history() as h, mock.patch.object(drill, "update_days",
                                                    lambda *a: ["2026-10-10"]):
            self.assertEqual(audit_search_drill.check(h.db, SD.SITE, {}, TZ), [])
            real = drill.others

            def off(*a, **k):
                got = real(*a, **k)
                for r in got:
                    r["impressions"] += 1
                return got
            with mock.patch.object(drill, "others", off):
                found = audit_search_drill.check(h.db, SD.SITE, {}, TZ)
            self.assertTrue(any("other addresses" in f for f in found), found)
            real_side = drill.side
            with mock.patch.object(drill, "side", lambda *a: {**real_side(*a), "known": 0}):
                found = audit_search_drill.check(h.db, SD.SITE, {}, TZ)
            self.assertTrue(any("update 2026-10-10" in f for f in found), found)
            real_q = drill.query_answer

            def swap(*a):
                got = real_q(*a)
                if got.get("preferred"):
                    got["preferred"][0] = {"path": "/nowhere/"}
                return got
            with mock.patch.object(drill, "query_answer", swap):
                found = audit_search_drill.check(h.db, SD.SITE, {}, TZ)
            self.assertTrue(any("preferred" in f for f in found), found)

    def plant(self, target, name, change):
        real = getattr(target, name)

        def off(*a, **k):
            got = real(*a, **k)
            change(got)
            return got
        with self.history() as h, mock.patch.object(drill, "update_days", lambda *a: []), \
                mock.patch.object(target, name, off):
            return audit_search_drill.check(h.db, SD.SITE, {}, TZ)

    def test_each_new_figure_is_recounted(self):
        def lines(x):
            if x.get("lines", {}).get("rows"):
                x["lines"]["rows"][0]["points"][3] = 1.0
        self.assertTrue(any(" line " in f for f in self.plant(drill, "page_extra", lines)))

        def together(x):
            if x.get("together"):
                x["together"]["impressions"] += 3
        self.assertTrue(any("together" in f for f in self.plant(drill, "page_extra", together)))

        def first(x):
            x["first_shown"] = "2026-10-02"
        self.assertTrue(any("first shown" in f for f in self.plant(drill, "page_extra", first)))

        def handover(x):
            if x.get("handovers"):
                x["handovers"][0]["first"] = "2026-10-16"
        self.assertTrue(any("hand-overs" in f for f in self.plant(drill, "query_answer", handover)))

        def secs(x):
            for r in x.get("pages") or []:
                for sec in r["sections"]:
                    sec["impressions"] += 1
        self.assertTrue(any("section links differ" in f for f in self.plant(drill, "query_answer", secs)))

        def found(x):
            x["matched"] += 1
        self.assertTrue(any("find" in f for f in self.plant(drill, "find", found)))

        def table(x):
            for v in (x.get("page") or {}).get("sections", {}).values():
                v[0][2] += 1
        self.assertTrue(any("search table" in f for f in self.plant(data, "period", table)))

    def test_an_address_with_no_path(self):
        self.assertEqual(audit_search_drill._split("https://example.com#top"), ("/", "top"))
        self.assertEqual(audit_search_drill._split("https://example.com?a=1#x"), ("/", "x"))
        self.assertEqual(audit_search_drill._split("https://example.com"), ("/", ""))
        from skald.search.props import path_of
        self.assertEqual(path_of("https://example.com#top"), "/")


class Routes(Base):
    def test_the_helper_answers_the_drawers(self):
        from skald.refresh_server import make_handler

        class Runner:
            def refresh(self, force=False, site=None):
                return "ran"
        handler = make_handler(Runner(), set(), {}, Path(self.tmp.name), Path(self.tmp.name),
                               self.db_path)

        def get(path):
            raw = f"GET {path} HTTP/1.1\r\nHost: x\r\n\r\n".encode()
            out = io.BytesIO()

            class Sock:
                def makefile(self, *a, **k):
                    return io.BytesIO(raw)

                def sendall(self, data):
                    out.write(data)
            handler(Sock(), ("127.0.0.1", 1), None)
            head, _, body = out.getvalue().partition(b"\r\n\r\n")
            return int(head.split()[1]), json.loads(body)
        base = f"/traffic/{SD.SITE}/api/"
        code, got = get(base + "search-query?q=monday+vs+asana&per=28")
        self.assertEqual((code, got["pages_count"], got["auto"][0]), (200, 2, "burst"))
        code, got = get(base + "search-find?kind=query&q=clickup&per=28")
        self.assertEqual((code, got["matched"]), (200, 3))
        code, got = get(base + "page-search?path=/project/clickup-review/&per=28")
        self.assertEqual((code, got["queries_count"], len(got["lines"]["rows"])), (200, 3, 3))
        self.assertEqual(get(base + "search-find?kind=nope&q=x")[0], 404)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Page(unittest.TestCase):
    def test_the_page_draws_the_drill_down(self):
        root = Path(__file__).resolve().parent
        got = subprocess.run(["node", str(root / "js" / "search-drill.mjs")], capture_output=True,
                             text=True, timeout=120)
        self.assertEqual(got.returncode, 0, got.stderr[-3000:])
        self.assertIn("search drill: all passed", got.stdout)


if __name__ == "__main__":
    unittest.main()
