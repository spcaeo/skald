"""Microsoft Clarity (skald/yourtools/tool_clarity.py, SKALD-71), with recorded-shape
answers (tests/fixtures/yourtools/clarity.json) through a fake opener: no network.

  * the key: a Data Export token (three parts, dots), shown again only by its last four;
    a wrong shape refused in plain words, never echoing it; a pasted "Bearer " dropped
  * the calls: GET only, Bearer, numOfDays=1, the totals then URL, Device and Channel,
    each tried once (a retry would spend the day's 10 questions)
  * the figures: every number of every block by names.py's one rule (text counts read
    as numbers, a null is no figure, never 0), each page's row its URL, a block's own
    rows by their first text field; the headline is sessions, users, pages per session
  * once a day and 10 questions a day: the scheduler's sync skips a fresh Clarity, a
    named sync asks, the day's questions are counted and refused past 10, a new UTC day
    starts again; every day kept (one per day), a missing day never fetched later
  * the recheck: every figure matches; a changed figure or stored answer withholds it
  * the page drawer's days (clarity_page.py) and their own audit (audit_clarity_pages.py)
  * the route: members read a page's days; the project's heatmaps linked, never a key
  * the site check finds the project's ID in Clarity's snippet
"""
from __future__ import annotations

import io
import json
import sqlite3
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auth_support import A  # noqa: E402
from test_agent_many import Base as Server  # noqa: E402
from skald import audit_clarity_pages, site_detect, yourtools  # noqa: E402
from skald.yourtools import api, clarity_page, conn, recount, store, sync  # noqa: E402
from skald.yourtools.base import BadKey, Unreachable  # noqa: E402
from skald.yourtools.tool_clarity import ADAPTER as CLARITY  # noqa: E402
from skald.yourtools.tool_clarity import label, project_link  # noqa: E402

SITE = "example.com"
TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJwcm9qZWN0IjoiZGVtbyJ9.c2lnbmF0dXJlLWRlbW8tMTIzNA"
NOW = datetime(2026, 11, 30, 2, 10, tzinfo=timezone.utc)
FIXTURE = json.loads((Path(__file__).resolve().parent / "fixtures" / "yourtools" /
                      "clarity.json").read_text())


class Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class FakeClarity:
    def __init__(self, fail=None, answers=None):
        self.fail, self.asked = fail, []
        self.answers = answers or FIXTURE

    def __call__(self, request, timeout=None):
        assert request.get_method() == "GET" and request.data is None
        assert request.get_header("Authorization") == f"Bearer {TOKEN}"
        url = urllib.parse.urlsplit(request.full_url)
        assert (url.netloc, url.path) == ("www.clarity.ms",
                                          "/export-data/api/v1/project-live-insights"), url
        q = dict(urllib.parse.parse_qsl(url.query))
        self.asked.append(q)
        if self.fail:
            raise urllib.error.HTTPError(request.full_url, self.fail, "no", {},
                                         io.BytesIO(b'{"message": "Exceeded daily limit"}'))
        return Reply(json.dumps(self.answers[q.get("dimension1", "totals")]).encode())


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.config = {"site": {"name": SITE}, "history": {"db": str(self.folder / "h.sqlite")}}

    def connect(self, **options):
        return sync.connect(self.config, self.folder, SITE, "clarity",
                            {"project": "abcd1234ef", **options}, "cli", key=TOKEN)

    def run_sync(self, opener, now=NOW, due_only=False):
        out = []
        job = sync.Job(self.config, SITE, self.folder, now, out.append, out.append,
                       opener=opener, sleep=lambda s: None, send=lambda *a: None,
                       due_only=due_only)
        return sync.run(job), out

    def latest(self):
        db = store.reader(self.folder)
        try:
            return {r["report"]: r for r in store.latest(db, SITE, "clarity")}
        finally:
            db.close()

    def answers(self):
        db = sqlite3.connect(self.folder / "yourtools.sqlite")
        try:
            return db.execute("SELECT report, period FROM answers WHERE tool = 'clarity' "
                              "ORDER BY period, report").fetchall()
        finally:
            db.close()


class Key(unittest.TestCase):
    def test_found_by_its_file_name(self):
        self.assertIs(yourtools.get("clarity"), CLARITY)
        self.assertEqual(CLARITY.name, "Microsoft Clarity")
        self.assertFalse(CLARITY.latest_only, "every day is kept: Clarity cannot give it again")

    def test_who_is_the_last_four_only(self):
        self.assertEqual(CLARITY.check_key(TOKEN)["who"], "a Clarity token ending ...IzNA")
        self.assertEqual(CLARITY.check_key("Bearer " + TOKEN)["who"],
                         "a Clarity token ending ...IzNA")

    def test_wrong_shape_refused_without_echo(self):
        for bad in ("short", "not.a.jwt", "has space.in it.1234567890", "x" * 5000):
            with self.assertRaises(BadKey) as got:
                CLARITY.check_key(bad)
            self.assertNotIn(bad, str(got.exception))

    def test_the_project_is_optional_and_checked(self):
        self.assertEqual(CLARITY.clean_options({}), {})
        self.assertEqual(CLARITY.clean_options({"project": "abcd1234ef"}),
                         {"project": "abcd1234ef"})
        with self.assertRaises(ValueError):
            CLARITY.clean_options({"project": "ABC/123"})

    def test_links_need_the_project(self):
        self.assertEqual(project_link("abcd1234ef", "heatmaps"),
                         "https://clarity.microsoft.com/projects/view/abcd1234ef/heatmaps")
        self.assertIsNone(project_link(None, "heatmaps"))
        self.assertIsNone(project_link("../evil", "heatmaps"))

    def test_the_site_check_finds_the_project(self):
        html = ('<script>(function(c,l,a,r,i,t,y){t.src="https://www.clarity.ms/tag/"+i;})'
                '(window, document, "clarity", "script", "abcd1234ef");</script>')
        tags = site_detect.tags_of(html)
        self.assertEqual(tags.get("clarity"), ["abcd1234ef"])
        self.assertEqual(CLARITY.suggest({"tags": tags}), {"project": "abcd1234ef"})
        self.assertEqual(site_detect.tags_of('<script src="https://www.clarity.ms/tag/zz99yy88xx">'
                                             '</script>').get("clarity"), ["zz99yy88xx"])

    def test_notes_say_whose_counts_and_where_heatmaps_are(self):
        words = " ".join(CLARITY.notes)
        self.assertIn("never added to Skald's", words)
        self.assertIn("never 0", words)
        self.assertIn("Heatmaps and recordings stay in Clarity", words)


class Calls(unittest.TestCase):
    def test_four_documented_get_calls_for_the_last_24_hours(self):
        fake = FakeClarity()
        got = CLARITY.fetch(TOKEN, {"project": "abcd1234ef"}, NOW, opener=fake,
                            sleep=lambda s: None)
        self.assertEqual([a.report for a in got], ["totals", "pages", "devices", "channels"])
        self.assertEqual(fake.asked, [{"numOfDays": "1"},
                                      {"numOfDays": "1", "dimension1": "URL"},
                                      {"numOfDays": "1", "dimension1": "Device"},
                                      {"numOfDays": "1", "dimension1": "Channel"}])
        self.assertEqual({a.period for a in got}, {"2026-11-30"})
        self.assertEqual((got[0].start, got[0].end), ("2026-11-29 02:10 UTC",
                                                      "2026-11-30 02:10 UTC"))
        self.assertIn("24 hours", got[0].note)
        self.assertEqual(got[0].body, {"metrics": FIXTURE["totals"]})
        self.assertNotIn(TOKEN, json.dumps([a.request for a in got]))
        self.assertFalse(any(a.flags["top_rows"] for a in got))

    def test_a_refusal_is_tried_once_in_plain_words_never_the_token(self):
        for code, words in ((401, "missing, wrong or expired"), (429, "10 questions a day")):
            fake = FakeClarity(fail=code)
            with self.assertRaises(Unreachable) as got:
                CLARITY.fetch(TOKEN, {}, NOW, opener=fake, sleep=lambda s: None)
            self.assertIn(words, str(got.exception))
            self.assertNotIn(TOKEN, str(got.exception))
            self.assertEqual(len(fake.asked), 1, "never retried: it spends the day's questions")

    def test_an_answer_not_in_the_documented_shape(self):
        fake = FakeClarity(answers={**FIXTURE, "totals": {"error": "changed"}})
        with self.assertRaises(Unreachable) as got:
            CLARITY.fetch(TOKEN, {}, NOW, opener=fake, sleep=lambda s: None)
        self.assertIn("shape", str(got.exception))

    def test_a_full_answer_is_flagged_top_rows(self):
        rows = [{"totalSessionCount": "1", "URL": f"https://example.com/p{i}"} for i in range(1000)]
        fake = FakeClarity(answers={**FIXTURE, "URL": [{"metricName": "Traffic",
                                                        "information": rows}]})
        got = CLARITY.fetch(TOKEN, {}, NOW, opener=fake, sleep=lambda s: None)
        self.assertTrue(got[1].flags["top_rows"])


class Figures(unittest.TestCase):
    def setUp(self):
        self.got = {a.report: a for a in CLARITY.fetch(TOKEN, {}, NOW, opener=FakeClarity(),
                                                       sleep=lambda s: None)}

    def figs(self, report):
        return CLARITY.figures(self.got[report])

    def test_totals_read_as_numbers_a_null_is_no_figure(self):
        tot = {f.name: f for f in self.figs("totals") if f.dim is None}
        self.assertEqual(tot["Traffic.totalSessionCount"].value, 9554)
        self.assertEqual(tot["Traffic.PagesPerSessionPercentage"].value, 1.0931)
        self.assertEqual(tot["RageClickCount.subTotal"].value, 301)
        self.assertEqual(tot["Traffic.totalSessionCount"].src,
                         "/metrics/0/information/0/totalSessionCount")
        self.assertNotIn("ScriptErrorCount.subTotal", tot, "null: unknown, never 0")
        self.assertEqual(tot["Traffic.totalSessionCount"].label, "Sessions")
        self.assertEqual(label("RageClickCount.sessionsWithMetricPercentage"),
                         "Rage clicks: sessions with metric percentage")

    def test_a_blocks_own_rows_by_its_text_field(self):
        pop = [(f.dim, f.value, f.rank) for f in self.figs("totals")
               if f.name == "PopularPages.visitsCount"]
        self.assertEqual(pop, [("https://example.com/", 3100, 0),
                               ("https://example.com/pricing/", 1200, 1)])

    def test_each_page_is_its_url_row(self):
        figs = self.figs("pages")
        rows = {(f.name, f.dim): f.value for f in figs}
        self.assertEqual(rows[("Traffic.totalSessionCount", "https://example.com/pricing/")], 1150)
        self.assertEqual(rows[("RageClickCount.subTotal", "https://example.com/")], 40)
        one = next(f for f in figs if f.dim == "https://example.com/pricing/")
        self.assertEqual(one.dim_src, "/metrics/0/information/1/URL")
        self.assertNotIn("Traffic.URL", {f.name for f in figs})

    def test_an_empty_row_name_is_none(self):
        self.assertIn("(none)", {f.dim for f in self.figs("channels")})

    def test_the_headline(self):
        head = CLARITY.headline(self.figs("totals"))
        self.assertEqual([f.label for f in head], ["Sessions", "Distinct users",
                                                   "Pages per session"])


class Sync(Base):
    def test_kept_day_by_day_and_rechecked(self):
        self.connect()
        self.assertEqual(self.run_sync(FakeClarity())[0], 0)
        self.assertEqual(self.run_sync(FakeClarity(), NOW + timedelta(days=1))[0], 0)
        self.assertEqual([p for r, p in self.answers() if r == "pages"],
                         ["2026-11-30", "2026-12-01"])
        part = conn.load(self.folder, SITE)["clarity"]
        self.assertTrue(part["audit"]["ok"], part["audit"])
        self.assertGreater(part["audit"]["pages_checked"], 0)
        self.assertEqual(self.latest()["totals"]["period"], "2026-12-01")

    def test_the_same_day_asked_again_replaces_it(self):
        self.connect()
        self.run_sync(FakeClarity())
        self.run_sync(FakeClarity(), NOW + timedelta(hours=8))
        self.assertEqual(len(self.answers()), 4)
        self.assertEqual(self.latest()["totals"]["end"], "2026-11-30 10:10 UTC")

    def test_the_scheduler_asks_once_a_day_a_named_sync_asks_anyway(self):
        self.connect()
        fake = FakeClarity()
        self.run_sync(fake, due_only=True)
        self.assertEqual(len(fake.asked), 4)
        conn.update(self.folder, SITE, "clarity", last_ok=conn.now_text(NOW))  # the sync's clock
        code, out = self.run_sync(fake, NOW + timedelta(hours=6), due_only=True)
        self.assertEqual((code, len(fake.asked)), (0, 4))
        self.assertIn("at most once in 24 h", out[-1])
        self.run_sync(fake, NOW + timedelta(hours=23, minutes=5), due_only=True)
        self.assertEqual(len(fake.asked), 8, "a daily timer a little early still asks")

    def test_ten_questions_a_day(self):
        self.connect()
        fake = FakeClarity()
        self.run_sync(fake)
        self.run_sync(fake, NOW + timedelta(hours=1))
        code, out = self.run_sync(fake, NOW + timedelta(hours=2))
        self.assertEqual((code, len(fake.asked)), (0, 8), "a third sync would pass 10")
        self.assertIn("8 of its 10 questions", out[-1])
        self.run_sync(fake, datetime(2026, 12, 1, 0, 5, tzinfo=timezone.utc))
        self.assertEqual(len(fake.asked), 12, "a new UTC day starts again")

    def test_a_failed_question_counts_too(self):
        self.connect()
        self.assertEqual(self.run_sync(FakeClarity(fail=429))[0], 1)
        part = conn.load(self.folder, SITE)["clarity"]
        self.assertEqual((part["calls_day"], part["calls_used"]), ("2026-11-30", 4))
        self.assertIn("10 questions a day", part["error"])

    def test_a_changed_figure_or_answer_is_found(self):
        self.connect()
        self.run_sync(FakeClarity())
        db = sqlite3.connect(self.folder / "yourtools.sqlite")
        with db:
            db.execute("UPDATE figures SET value = 9999 WHERE name = 'Traffic.totalSessionCount'"
                       " AND dim IS NULL")
        db.close()
        problems = sync.recheck(self.folder, SITE, "clarity")["clarity"]["problems"]
        self.assertTrue(any("9999" in p for p in problems), problems)
        db = sqlite3.connect(self.folder / "yourtools.sqlite")
        with db:
            db.execute("UPDATE figures SET value = 9554 WHERE value = 9999")
            db.execute("UPDATE answers SET body = replace(body, '9554', '9555') "
                       "WHERE report = 'totals'")
        db.close()
        problems = recount.check(self.folder, SITE, "clarity")["clarity"]["problems"]
        self.assertTrue(any("changed since it came" in p for p in problems), problems)

    def test_a_figure_shown_that_the_answer_does_not_hold(self):
        self.connect()
        self.run_sync(FakeClarity())
        db = sqlite3.connect(self.folder / "yourtools.sqlite")
        with db:
            aid = db.execute("SELECT id FROM answers WHERE report = 'totals'").fetchone()[0]
            db.execute("INSERT INTO figures (answer_id, name, value) VALUES (?, ?, ?)",
                       (aid, "ScriptErrorCount.subTotal", 0))
        db.close()
        problems = recount.check(self.folder, SITE, "clarity")["clarity"]["problems"]
        self.assertTrue(any("ScriptErrorCount.subTotal" in p for p in problems), problems)


class Page(Base):
    def setUp(self):
        super().setUp()
        self.connect()
        self.run_sync(FakeClarity())
        self.run_sync(FakeClarity(), NOW + timedelta(days=2))   # 1 Dec not asked

    def page(self, path, **kw):
        return clarity_page.answer(self.folder, SITE, path, now=NOW + timedelta(days=2), **kw)

    def test_days_asked_and_not_each_address(self):
        got = self.page("/pricing/")
        self.assertEqual((got["first"], got["last"]), ("2026-11-30", "2026-12-02"))
        self.assertEqual([(d["day"], d["asked"]) for d in got["days"]],
                         [("2026-12-02", True), ("2026-12-01", False), ("2026-11-30", True)])
        self.assertNotIn("rows", got["days"][1], "not asked: no figures, never 0")
        rows = got["days"][0]["rows"]
        self.assertEqual([r["address"] for r in rows],
                         ["https://example.com/pricing/",
                          "https://example.com/pricing/?utm_source=news"])
        first = {f["name"]: f["value"] for f in rows[0]["figures"]}
        self.assertEqual((first["Traffic.totalSessionCount"], first["RageClickCount.subTotal"]),
                         (1150, 12))
        self.assertEqual(got["links"]["heatmaps"],
                         "https://clarity.microsoft.com/projects/view/abcd1234ef/heatmaps")

    def test_the_closing_slash_and_a_page_clarity_did_not_list(self):
        self.assertEqual(self.page("/pricing")["address"], "/pricing/")
        got = self.page("/about/")
        self.assertEqual(got["address"], "/about/")
        self.assertTrue(all(d["not_listed"] for d in got["days"] if d["asked"]))

    def test_not_connected_and_withheld(self):
        self.assertEqual(clarity_page.answer(self.folder, "other.example", "/")["connected"],
                         False)
        conn.update(self.folder, SITE, "clarity", audit={"ok": False})
        got = self.page("/pricing/")
        self.assertIn("Withheld", got["withheld"])
        self.assertNotIn("days", got)

    def test_a_bad_path(self):
        self.assertFalse(self.page("pricing")["ok"])

    def test_the_audit_agrees_and_finds_a_changed_reading(self):
        now = NOW + timedelta(days=2)
        problems, checked = audit_clarity_pages.check(self.folder, SITE, now)
        self.assertEqual(problems, [])
        self.assertEqual(checked, 2)                 # "/" and "/pricing/" (and its ?utm_ form)
        real = clarity_page.read

        def drops_a_day(*a, **kw):
            got = real(*a, **kw)
            got["days"] = [{**d, "asked": False} if d["day"] == "2026-11-30" else d
                           for d in got["days"]]
            return got
        with mock.patch.object(clarity_page, "read", drops_a_day):
            problems, _ = audit_clarity_pages.check(self.folder, SITE, now)
        self.assertTrue(any("says not asked" in p for p in problems), problems)

        def no_fallback(folder, site, path, days, now=None, hosts=None):
            return real(folder, site, path.rstrip("/") + "x", days, now, hosts)
        with mock.patch.object(clarity_page, "read", no_fallback):
            problems, _ = audit_clarity_pages.check(self.folder, SITE, now)
        self.assertTrue(any("its rows are under" in p for p in problems), problems)

    def test_the_audit_finds_a_row_shown_wrong(self):
        db = sqlite3.connect(self.folder / "yourtools.sqlite")
        with db:
            db.execute("UPDATE figures SET dim = 'https://example.com/' WHERE dim = "
                       "'https://example.com/pricing/?utm_source=news'")
        db.close()
        problems, _ = audit_clarity_pages.check(self.folder, SITE, NOW + timedelta(days=2))
        self.assertTrue(any("rows differ" in p for p in problems), problems)


class View(Base):
    def test_overview_card_and_admin_counts(self):
        self.connect()
        self.run_sync(FakeClarity())
        got = api.view(self.config, self.folder, SITE, admin=True, now=NOW)
        tool = next(t for t in got["tools"] if t["id"] == "clarity")
        self.assertEqual(tool["state"], "answering")
        self.assertEqual([(f["label"], f["value"]) for f in tool["headline"]],
                         [("Sessions", 9554), ("Distinct users", 7120),
                          ("Pages per session", 1.0931)])
        self.assertEqual(tool["calls"], {"most": 10, "per_sync": 4, "used": 4})
        self.assertEqual(tool["reports"]["pages"]["title"], "Pages")
        self.assertNotIn(TOKEN, json.dumps(got))
        member = api.view(self.config, self.folder, SITE, admin=False, now=NOW)
        self.assertNotIn("calls", member["tools"][0])

    def test_sync_now_respects_the_days_questions(self):
        self.connect()
        conn.update(self.folder, SITE, "clarity", calls_day=NOW.date().isoformat(),
                    calls_used=8)
        part = conn.load(self.folder, SITE)["clarity"]
        left, used = sync.budget(CLARITY, part, NOW)
        self.assertEqual((left, used), (False, 8))
        self.assertTrue(sync.budget(CLARITY, part, NOW + timedelta(days=1))[0])


class Route(Server):
    def test_members_read_a_pages_days_never_a_key(self):
        sync.connect(self.config, self.live, A, "clarity", {"project": "abcd1234ef"}, "cli",
                     key=TOKEN)
        # The site's own rows are on its own host (SKALD-111: other hosts are left out).
        mine = json.loads(json.dumps(FIXTURE).replace("https://example.com", f"https://{A}"))
        job = sync.Job(self.config, A, self.live, datetime.now(timezone.utc), lambda *a: None,
                       lambda *a: None, opener=FakeClarity(answers=mine), sleep=lambda s: None,
                       send=lambda *a: None)
        self.assertEqual(sync.run(job), 0)
        viewer, _ = self.session("viewer@example.com")
        base = f"/traffic/{A}/integrations/yourtools/page"
        got = self.call("GET", f"{base}?tool=clarity&path=%2Fpricing%2F", cookie=viewer)
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual((got.json["name"], got.json["counted_from"]),
                         ("Microsoft Clarity", "Counted from: Microsoft Clarity"))
        today = got.json["days"][0]
        self.assertTrue(today["asked"])
        self.assertEqual(today["rows"][0]["address"], f"https://{A}/pricing/")
        self.assertTrue(got.json["links"]["heatmaps"].endswith("/abcd1234ef/heatmaps"))
        self.assertNotIn("IzNA", json.dumps(got.json))
        self.assertEqual(self.call("GET", f"{base}?tool=ga4&path=%2F", cookie=viewer).status, 400)
        self.assertEqual(self.call("GET", f"{base}?tool=clarity&path=x", cookie=viewer).status,
                         400)
        self.assertEqual(self.call("GET", f"{base}?tool=clarity&path=%2F",
                                   cookie=self.cookie).status, 200)
        self.assertEqual(self.call("GET", f"{base}?tool=clarity&path=%2F",
                                   cookie="skald_session=nope").status, 401)


if __name__ == "__main__":
    unittest.main()
