"""Each stored day's visits in a file of its own beside the page (SKALD-99).

  * app.json carries today's visits only, names each stored day's file and version
    (visitDays), the values the Filters list offers (visitValues) and the lead marks (won);
  * data/journeys/<day>.json holds the day's visits as the app reads them, written only
    when the day was stored again, removed when its visits are gone; a view has its own;
  * visits.json no longer carries a second copy of the stored visits;
  * the MCP's custom funnel and the server funnel read the files;
  * every module that reads the page's visits is known: today's only, or drawn after the
    period's days are fetched (a tab's needs "visits", or data.js needVisits).
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skald import funnels, journey_files  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "skald" / "webapp" / "js"


def run_dashboard(views=()):
    """A sandbox with one collected day (test_views.mixed_day) and the app's files."""
    from support import Sandbox
    from test_views import mixed_day
    box = Sandbox(views=list(views))
    box.config.write_text(box.config.read_text().replace("  app: false\n", "  app: true\n"))
    box.log(mixed_day())
    code, _, err = box.run("--today", "2026-10-07", "collect")
    assert code == 0, err
    code, _, err = box.run("--today", "2026-10-07", "dashboard")
    assert code == 0, err
    return box


class Files(unittest.TestCase):
    def setUp(self):
        from test_views import VIEWS
        self.box = run_dashboard(VIEWS)
        self.site = self.box.root / "www" / "example.com"
        self.data = self.site / "data"

    def tearDown(self):
        self.box.close()

    def app(self, folder=None):
        from skald.dashboard_webapp import read_app     # with app_today.json (SKALD-100)
        return read_app((folder or self.data) / "app.json")

    def test_app_json_names_the_day_files_and_holds_no_stored_visit(self):
        app = self.app()
        self.assertEqual(app["journeys"], [], "a stored day's visits are in data/journeys/")
        self.assertEqual(list(app["visitDays"]), ["2026-10-06"])
        day = json.loads((self.data / "journeys" / "2026-10-06.json").read_text())
        self.assertEqual(day["day"], "2026-10-06")
        self.assertEqual(day["version"], app["visitDays"]["2026-10-06"])
        self.assertEqual(len(day["journeys"]), 5, "the day's five readers, one visit each")
        self.assertTrue(all(j["day"] == "2026-10-06" and "trail" in j for j in day["journeys"]))
        self.assertEqual(app["visitValues"]["device"], sorted({j["device"] for j in day["journeys"] if j["device"]}))
        self.assertIn("won", app)
        self.assertNotIn("journeys", [p.stem for p in self.data.glob("*.json")])
        self.assertNotIn("journeys", app["files"], "the folder is not a data file")

    def test_the_day_matches_what_history_holds(self):
        from skald.dashboard_webapp import journey
        from skald.store import History
        h = History(self.box.db)
        try:
            stored = [journey_files.lean(journey(j, "2026-10-06"))
                      for j in h.journeys("example.com", date(2026, 10, 6), date(2026, 10, 6))]
        finally:
            h.db.close()
        day = json.loads((self.data / "journeys" / "2026-10-06.json").read_text())
        self.assertEqual(day["journeys"], stored)

    def test_each_view_has_its_own(self):
        for slug in ("us-english", "canada-english", "canada-french"):
            app = self.app(self.site / slug / "data")
            self.assertEqual(app["journeys"], [])
            self.assertNotIn("won", app, "a view's visits carry no seq to mark")
            files = sorted((self.site / slug / "data" / "journeys").glob("2026-*.json"))
            if app["visitDays"]:
                self.assertEqual([p.stem for p in files], list(app["visitDays"]))
        fr = json.loads((self.site / "canada-french" / "data" / "journeys" / "2026-10-06.json").read_text())
        self.assertTrue(all(j["trail"][0]["path"].startswith("/ca/fr/") for j in fr["journeys"]))

    def test_an_unchanged_day_is_not_written_again(self):
        path = self.data / "journeys" / "2026-10-06.json"
        before, index = path.stat().st_mtime_ns, (self.data / "journeys" / "index.json").stat().st_mtime_ns
        code, _, err = self.box.run("--today", "2026-10-07", "dashboard")
        self.assertEqual(code, 0, err)
        self.assertEqual(path.stat().st_mtime_ns, before)
        self.assertEqual((self.data / "journeys" / "index.json").stat().st_mtime_ns, index)

    def test_a_day_stored_again_gets_a_new_version(self):
        from support import line
        from test_views import at, mixed_day
        old = self.app()["visitDays"]["2026-10-06"]
        self.box.log(mixed_day() + [line(at(12), "203.0.113.9", "/pricing")])
        self.assertEqual(self.box.run("--today", "2026-10-07", "collect", "--day", "2026-10-06")[0], 0)
        self.assertEqual(self.box.run("--today", "2026-10-07", "dashboard")[0], 0)
        new = self.app()["visitDays"]["2026-10-06"]
        self.assertNotEqual(new, old)
        day = json.loads((self.data / "journeys" / "2026-10-06.json").read_text())
        self.assertEqual((day["version"], len(day["journeys"])), (new, 6))

    def test_a_day_whose_visits_are_gone_loses_its_file(self):
        db = sqlite3.connect(self.box.db)
        with db:
            db.execute("DELETE FROM journeys WHERE day = '2026-10-06'")
        db.close()
        self.assertEqual(self.box.run("--today", "2026-10-07", "dashboard")[0], 0)
        self.assertEqual(self.app()["visitDays"], {})
        left = [p.name for p in (self.data / "journeys").iterdir()]
        self.assertFalse([n for n in left if n.startswith("2026-")], left)

    def test_visits_json_keeps_no_second_copy(self):
        visits = json.loads((self.data / "visits.json").read_text())
        self.assertNotIn("journeys", visits)
        # A field taken out is a version change (DATA-CONTRACT.md): an old reader can tell.
        self.assertEqual(visits["schema_version"], 2)
        self.assertEqual(json.loads((self.data / "hourly.json").read_text())["schema_version"], 1)
        self.assertIn("days", visits)
        self.assertIn("journey_days", visits)

    def test_read_gives_the_days_newest_first(self):
        got = journey_files.read(self.data)
        self.assertEqual(len(got), 5)
        self.assertEqual(journey_files.read(self.data, date(2026, 10, 7)), [])
        self.assertEqual(journey_files.read(self.data, None, date(2026, 10, 5)), [])


class Lean(unittest.TestCase):
    def test_empty_optional_fields_go_answers_stay(self):
        j = {"utm": {}, "paid": "", "ref_param": "", "ref_host": "", "ref_page": "", "search_terms": "",
             "city": None, "returning": False, "days_seen_30d": 1, "first_touch": {"by": "none"},
             "seq": 0, "seen": 1, "in_app": 0, "campaign": "", "trail": [], "flags": []}
        got = journey_files.lean(j)
        for k in ("utm", "paid", "ref_param", "ref_host", "ref_page", "search_terms", "city"):
            self.assertNotIn(k, got)
        for k in ("returning", "days_seen_30d", "first_touch", "seq", "seen", "in_app", "campaign", "trail", "flags"):
            self.assertIn(k, got, f"{k} is an answer or a field every visit has")
        kept = journey_files.lean({"utm": {"source": "x"}, "ref_host": "example.com"})
        self.assertEqual(kept, {"utm": {"source": "x"}, "ref_host": "example.com"})


class Versions(unittest.TestCase):
    def test_a_version_changes_with_the_count_and_the_store_time(self):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE journeys (site TEXT, day TEXT, seq INTEGER, data TEXT)")
        db.execute("CREATE TABLE days (site TEXT, day TEXT, collected_at TEXT, lines_read INT, parsed INT, hits INT)")
        db.execute("INSERT INTO days VALUES ('s', '2026-10-06', '2026-10-07T05:00:00', 10, 10, 8)")
        db.execute("INSERT INTO journeys VALUES ('s', '2026-10-06', 0, '{}')")
        db.execute("INSERT INTO days VALUES ('s', '2026-10-05', '2026-10-06T05:00:00', 5, 5, 5)")   # no visits: no file
        span = (date(2026, 10, 1), date(2026, 10, 6))
        one = journey_files.versions(db, "s", *span)
        self.assertEqual(list(one), ["2026-10-06"])
        db.execute("INSERT INTO journeys VALUES ('s', '2026-10-06', 1, '{}')")
        two = journey_files.versions(db, "s", *span)
        db.execute("UPDATE days SET collected_at = '2026-10-07T06:00:00' WHERE day = '2026-10-06'")
        three = journey_files.versions(db, "s", *span)
        db.execute("UPDATE days SET hits = 9 WHERE day = '2026-10-06'")    # the same second, recounted
        four = journey_files.versions(db, "s", *span)
        self.assertEqual(len({one["2026-10-06"], two["2026-10-06"], three["2026-10-06"], four["2026-10-06"]}), 4)
        self.assertEqual(journey_files.versions(db, "other", *span), {})


class ServerFunnel(unittest.TestCase):
    def test_a_step_is_read_in_either_shape(self):
        stored = {"trail": [["/", "page"], ["/pricing", "page"]]}
        app = {"trail": [{"path": "/", "page": True}, {"path": "/pricing", "page": True, "at": 30}]}
        steps = [{"kind": "path", "match": "equals", "paths": ["/"]},
                 {"kind": "path", "match": "equals", "paths": ["/pricing"]}]
        self.assertEqual(funnels._pages(stored), ["/", "/pricing"])
        self.assertEqual(funnels._pages(app), ["/", "/pricing"])
        self.assertEqual(funnels.reached(stored, steps), 2)
        self.assertEqual(funnels.reached(app, steps), 2)
        self.assertEqual(funnels.reached({"trail": [{"path": "/pricing", "page": True}]}, steps), 0)


class Format(unittest.TestCase):
    def test_a_visit_s_shape_is_pinned_to_format(self):
        """A day's file is written again only when its version changes, and a browser keeps
        it for a year: when this shape changes, bump journey_files.FORMAT (every day is then
        written again) and set the new hash here."""
        import hashlib
        from skald.dashboard_webapp import journey
        sample = {"start": "2026-10-06T09:00", "country": "US", "device": "Mobile", "browser": "Safari",
                  "os": "iOS", "source": "AI assistant", "via": "ChatGPT", "campaign": "", "seq": 3,
                  "trail": [["/", "page"], ["/app", "app"], ["/pricing", "page"]], "at": [0, 5, 40],
                  "pages": 2, "seen": 3, "in_app": 1, "seconds": 40, "exit": "/pricing",
                  "not_found": 0, "posted": 1, "forms": ["contact"], "utm": {}, "paid": "",
                  "ref_param": "", "ref_host": "chatgpt.com", "ref_page": "", "search_terms": "",
                  "returning": False, "days_seen_30d": 1, "first_touch": {"by": "none"}}
        shaped = journey_files.lean(journey(sample, "2026-10-06"))
        got = hashlib.sha1(json.dumps(shaped, sort_keys=True).encode()).hexdigest()[:12]
        self.assertEqual((journey_files.FORMAT, got), (1, "72d82f3ed4ae"),
                         f"a visit's shape changed: bump journey_files.FORMAT, then pin {got}")


class WonMap(unittest.TestCase):
    def test_marks_outside_the_window_are_left_out(self):
        from skald.people import lead_visits
        marks = {"2026-10-04.3": "lead", "2026-10-05.1": "customer", "2026-10-07.2": "lead"}
        orig = lead_visits._marks
        lead_visits._marks = lambda *a: dict(marks)
        try:
            got = lead_visits.won_map({}, Path("."), "example.com", date(2026, 10, 5), date(2026, 10, 6))
        finally:
            lead_visits._marks = orig
        self.assertEqual(got, {"2026-10-05.1": "customer"})


# Each module that reads the page's visits (m.journeys), and why it may: it reads today's
# only (app.json's), or it is drawn after the period's stored days are fetched.
READERS = {
    "data.js": "the model: joinVisits builds m.journeys; options() reads what is there plus visitValues",
    "flow.js": "keptFor: a day whose visits are not all here is short, never 0 (callers fetch first)",
    "narrow.js": "today's visits only",
    "drillview.js": "the drawer: fetches the period's days (needVisits) and draws again",
    "filterpanel.js": "the Filters dialog: fetches the period's days before it opens",
    "tabs/tr-visitors.js": "Traffic › Visitors: needs visits",
    "tabs/funnels.js": "Leads & sales › Funnels: needs visits",
    "tabs/vis-cards.js": "Traffic › Visitors' cards: needs visits",
    "tabs/visitor.js": "a visit's drawer (vis=): fetches its day first",
    "tabs/realtime.js": "today's visits only",
    "tabs/ov-rightnow.js": "today's visits only (Right now)",
    "tabs/live.js": "today's visits only (a module no tab imports now)",
}
READS = re.compile(r"\bm\??\.journeys\b|\(m\?\.journeys|model\.journeys")


class Readers(unittest.TestCase):
    def test_every_reader_is_known(self):
        found = {str(p.relative_to(JS)) for p in JS.rglob("*.js") if READS.search(p.read_text(encoding="utf-8"))}
        self.assertEqual(found, set(READERS), "a module reads the page's visits: fetch the period's "
                         "days first (a tab's needs \"visits\", or needVisits), then list it here")

    def test_the_tabs_name_visits(self):
        self.assertIn('needs: ["visits"]', (JS / "tabs" / "s-traffic.js").read_text())
        self.assertIn('needs: ["pages", "visits"]', (JS / "tabs" / "s-sales.js").read_text())
        self.assertIn("has(model, want, s)", (JS / "main.js").read_text())
        self.assertIn("tabFiles(t, next, { panels: true })), next)", (JS / "report.js").read_text())


class DayFile(unittest.TestCase):
    def test_only_a_plain_day_names_a_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / journey_files.FOLDER
            folder.mkdir()
            for name in ("2026-12-07", "2026-W49-1", "20261207", "2026-12-7"):
                (folder / f"{name}.json").write_text("{}")
            self.assertEqual(journey_files.day_file(tmp, "2026-12-07"), folder / "2026-12-07.json")
            # date.fromisoformat takes these too (Python 3.11+); the API never serves them.
            for asked in ("2026-W49-1", "20261207", "2026-12-7", "2026-13-01", "../app", "", None,
                          "2026-12-07\n", "\u0662026-12-07"):
                self.assertIsNone(journey_files.day_file(tmp, asked), asked)


class Api(unittest.TestCase):
    """api/v1/journeys (and the token API's): the stored days, and one day's file."""

    def test_the_days_and_one_day(self):
        from auth_support import A, Server
        T = f"/traffic/{A}/"
        holder = {}

        class Case(Server):
            def runTest(self):
                data = self.out / A / "data"
                (data / "visits.json").write_text(json.dumps({"days": [], "journey_days": 7}))
                (data / "journeys").mkdir()
                (data / "journeys" / "index.json").write_text(json.dumps(
                    {"format": journey_files.FORMAT, "days": {"2026-10-06": {"v": "0123456789ab", "n": 1, "values": {}}}}))
                (data / "journeys" / "2026-10-06.json").write_text(json.dumps(
                    {"schema_version": 1, "day": "2026-10-06", "version": "0123456789ab", "journeys": [{"seq": 0}]}))
                cookie = self.login().cookie
                holder["list"] = self.call("GET", T + "api/v1/journeys", cookie=cookie)
                holder["day"] = self.call("GET", T + "api/v1/journeys?day=2026-10-06", cookie=cookie)
                holder["none"] = self.call("GET", T + "api/v1/journeys?day=2026-10-07", cookie=cookie)
                holder["bad"] = self.call("GET", T + "api/v1/journeys?day=../app", cookie=cookie)
                holder["names"] = self.call("GET", T + "api/v1/", cookie=cookie)

        case = Case()
        result = unittest.TestResult()
        case.run(result)
        self.assertFalse(result.errors or result.failures, result.errors + result.failures)
        self.assertEqual(holder["list"].status, 200)
        self.assertEqual(holder["list"].json["days"], {"2026-10-06": {"version": "0123456789ab", "visits": 1}})
        self.assertEqual((holder["day"].status, holder["day"].json["journeys"]), (200, [{"seq": 0}]))
        self.assertEqual(holder["none"].status, 404)
        self.assertEqual(holder["bad"].status, 404)
        self.assertIn("journeys", holder["names"].json["files"])


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class InNode(unittest.TestCase):
    def test_the_page_fetches_the_days_of_the_period(self):
        box = run_dashboard()
        try:
            done = subprocess.run(["node", str(ROOT / "tests" / "js" / "journey-days.mjs"),
                                   str(box.root / "www" / "example.com")],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
            self.assertIn("journey-days: all passed", done.stdout)
        finally:
            box.close()


class Mcp(unittest.TestCase):
    def test_the_custom_funnel_reads_the_day_files(self):
        """The MCP's funnel over the files (journey_files.read), not visits.json."""
        box = run_dashboard()
        try:
            from skald.mcp.data import Context
            from skald.mcp import tools_more
            ctx = Context(box.root / "www", default_site="example.com")
            visits = ctx.load("example.com", None, "visits")
            self.assertNotIn("journeys", visits)
            text, got = tools_more._custom(ctx, "example.com", None, {"steps": [
                {"label": "Canada", "kind": "path", "match": "contains", "paths": ["/ca"]},
                {"label": "Pricing", "kind": "path", "match": "contains", "paths": ["/ca/pricing"]}]})
            result = got["funnel"]["result"]
            self.assertEqual(result["visits"], 5, text)
            self.assertEqual([s["n"] for s in result["steps"]], [3, 1], text)
        finally:
            box.close()


if __name__ == "__main__":
    unittest.main()
