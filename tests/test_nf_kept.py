"""Who asked for each missing address (SKALD-93, skald/nf_kept.py): every 404 and 410
that is not a scanner probe kept with its address, rule and referrer by privacy mode, the
audit's second count (audit_nf_kept.py), `forget --ip`, the nightly prune, the day's cap,
the schema 12 upgrade, and the helper's people/notfound for owners and admins only."""
from __future__ import annotations

import sqlite3
import sys
import unittest
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import nf_kept  # noqa: E402
from skald.config import load_config  # noqa: E402
from skald.conversions import schema, store  # noqa: E402
from skald.people import api  # noqa: E402

from security_support import ln  # noqa: E402
from support import CHROME, Sandbox  # noqa: E402
from test_people_lookup import FakeHandler  # noqa: E402

SITE = "example.com"
DAY = "2026-10-05"
T = datetime(2026, 10, 5, 8, tzinfo=timezone.utc)
URL = f"/traffic/{SITE}/people/notfound?first={DAY}&last={DAY}"


def day_lines() -> list[str]:
    out = [
        # a person reads the home page, then follows an old link to /contact (404)
        ln(T, "203.0.113.5", "/"),
        ln(T + timedelta(seconds=1), "203.0.113.5", "/assets/site.css", referrer="https://example.com/"),
        ln(T + timedelta(seconds=30), "203.0.113.5", "/contact", status=404, size=150,
           referrer="https://news.example.net/post/1", country="IN"),
        # a crawler asks for /contact and a gone page
        ln(T + timedelta(minutes=5), "198.51.100.20", "/contact", "Scrapy/2.11", 404, 150, country="FI"),
        ln(T + timedelta(minutes=5, seconds=1), "198.51.100.20", "/old-pricing", "Scrapy/2.11", 410, 0,
           country="FI"),
        ln(T + timedelta(minutes=6), "198.51.100.21", "/contact", "Scrapy/2.11", 404, 150, country="FI"),
        # scanner probes: never kept
        ln(T + timedelta(minutes=7), "198.51.100.30", "/.env", "Go-http-client/1.1", 404, 150),
        ln(T + timedelta(minutes=7, seconds=1), "198.51.100.30", "/wp-login.php", "Go-http-client/1.1",
           404, 150),
    ]
    return sorted(out)


def box(extra: str = "") -> Sandbox:
    b = Sandbox(mail=False)
    b.config.write_text(b.config.read_text() + extra)
    b.log(day_lines())
    return b


def kept(b, cols: str = "path, status, grp, rule, ip, user_agent, agent, ref_host, country") -> list:
    with sqlite3.connect(b.root / "conversions.sqlite") as db:
        return db.execute(f"SELECT {cols} FROM nf_rows ORDER BY seq").fetchall()


class Kept(unittest.TestCase):
    def collect(self, extra: str = ""):
        self.box = box(extra)
        code, _, err = self.box.run("--today", "2026-10-06", "collect")
        self.assertEqual(code, 0, err)

    def tearDown(self):
        self.box.close()

    def test_each_request_with_who_and_why_and_audited(self):
        self.collect()
        rows = kept(self.box)
        self.assertEqual(len(rows), 4, "the two probes are left out")
        self.assertNotIn("/.env", {r[0] for r in rows})
        person = [r for r in rows if r[4] == "203.0.113.5"]
        self.assertEqual(len(person), 1)
        path, status, grp, rule, ip, ua, agent, ref, cc = person[0]
        self.assertEqual((path, status, grp, rule, ref, cc),
                         ("/contact", 404, "people", "people: not found", "news.example.net", "IN"))
        self.assertEqual(ua, CHROME)
        self.assertEqual(agent, "Chrome")
        bots = [r for r in rows if r[2] == "bots"]
        self.assertEqual(sorted((r[0], r[1]) for r in bots),
                         [("/contact", 404), ("/contact", 404), ("/old-pricing", 410)])
        self.assertTrue(all(r[3].startswith("bot: ") for r in bots))
        with sqlite3.connect(self.box.root / "conversions.sqlite") as db:
            self.assertEqual(db.execute("SELECT state, rows, dropped FROM nf_days").fetchall(),
                             [("whole", 4, 0)])
        code, _, err = self.box.run("--today", "2026-10-06", "audit")
        self.assertEqual(code, 0, err)

    def test_the_audit_catches_a_swapped_address_and_a_lost_row(self):
        self.collect()
        with sqlite3.connect(self.box.root / "conversions.sqlite") as db:
            db.execute("UPDATE nf_rows SET ip = '198.51.100.99' WHERE ip = '203.0.113.5'")
        code, _, err = self.box.run("--today", "2026-10-06", "audit")
        self.assertEqual(code, 1)
        self.assertIn("kept rows whose address differs from the recount", err)
        self.assertNotIn("198.51.100.99", err)
        self.assertNotIn("203.0.113.5", err)
        with sqlite3.connect(self.box.root / "conversions.sqlite") as db:
            db.execute("UPDATE nf_rows SET ip = '203.0.113.5' WHERE ip = '198.51.100.99'")
            db.execute("DELETE FROM nf_rows WHERE path = '/old-pricing'")
            db.execute("UPDATE nf_days SET rows = 3")
        code, _, err = self.box.run("--today", "2026-10-06", "audit")
        self.assertEqual(code, 1)
        self.assertIn("requests kept for /old-pricing (bots, 410)", err)

    def test_short_keeps_networks_only_and_is_audited(self):
        self.collect("privacy:\n  keep_ips: short\n")
        ips = {r[4] for r in kept(self.box)}
        self.assertEqual(ips, {"203.0.113.0", "198.51.100.0"})
        self.assertEqual(self.box.run("--today", "2026-10-06", "audit")[0], 0)

    def test_off_keeps_nothing_and_the_day_still_counts(self):
        self.collect("privacy:\n  keep_ips: off\n")
        path = self.box.root / "conversions.sqlite"
        if path.exists():
            with sqlite3.connect(path) as db:
                have = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
                if "nf_rows" in have:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM nf_rows").fetchone()[0], 0)
        self.assertEqual(self.box.run("--today", "2026-10-06", "audit")[0], 0)

    def test_forget_deletes_an_address_and_a_forgotten_one_is_removed(self):
        self.collect()
        code, _, err = self.box.run("forget", "--ip", "198.51.100.20")
        self.assertEqual(code, 0, err)
        ips = [r[4] for r in kept(self.box)]
        self.assertNotIn("198.51.100.20", ips)
        self.assertIn("198.51.100.21", ips)
        # Collected again while on the forgotten list: "(removed)", no agent or referrer.
        code, _, err = self.box.run("--today", "2026-10-06", "collect", "--day", DAY)
        self.assertEqual(code, 0, err)
        gone = [r for r in kept(self.box) if r[4] == nf_kept.REMOVED]
        self.assertEqual(len(gone), 2)
        self.assertTrue(all(r[5] is None and r[7] is None for r in gone))
        self.assertEqual(self.box.run("--today", "2026-10-06", "audit")[0], 0)


class Store(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(schema.SCHEMA)

    def put(self, site: str, day: str, ip: str = "203.0.113.57", n: int = 1, state: str = "whole"):
        when = datetime.fromisoformat(f"{day}T08:00:00+00:00")
        items = [(when, "/a", 404, "people", "people: not found", ip, CHROME, "Chrome", "", "",
                  "US")] * n
        return nf_kept.write(self.db, site, day, items, 0, state)

    def count(self, site: str) -> int:
        return self.db.execute("SELECT COUNT(*) FROM nf_rows WHERE site = ?", (site,)).fetchone()[0]

    def test_prune_by_days_off_short_and_keep_everything(self):
        today = date(2026, 12, 8)
        self.put("a.example", "2026-10-01")
        self.put("a.example", "2026-12-07")
        self.put("b.example", "2026-12-07")
        self.put("c.example", "2026-12-07")
        self.put("d.example", "2026-01-01")
        gone = nf_kept.prune(self.db, today, 30, off=("b.example",), short=("c.example",),
                             spare=lambda s: s == "d.example")
        self.assertEqual(gone, 2)
        self.assertEqual(self.count("a.example"), 1)
        self.assertEqual(self.count("b.example"), 0)
        self.assertEqual(self.db.execute("SELECT ip FROM nf_rows WHERE site = 'c.example'").fetchone()[0],
                         "203.0.113.0")
        self.assertEqual(self.count("d.example"), 1, "keep_everything loses nothing")

    def test_rewritten_each_run_and_forget_with_the_shortened_form(self):
        self.put("a.example", "2026-12-08", n=3, state="today")
        self.put("a.example", "2026-12-08", n=2, state="today")
        self.assertEqual(self.count("a.example"), 2, "today's rows are replaced, never added to")
        self.put("s.example", "2026-12-08", ip="203.0.113.0")
        self.assertEqual(nf_kept.forget_ip(self.db, "203.0.113.57", dry_run=True,
                                           short_sites=("s.example",)), 3)
        nf_kept.forget_ip(self.db, "203.0.113.57", short_sites=("s.example",))
        self.assertEqual(self.count("a.example") + self.count("s.example"), 0)

    def test_the_days_cap(self):
        class Hit:
            when, path, status, referrer, address = T, "/a", "404", "", "203.0.113.5"
            user_agent, country, method, url, host, is_page = CHROME, "US", "GET", "/a", SITE, False

        class Verdict:
            probe, group, tier, engine, claim = False, None, None, "", ""

        c = nf_kept.Collector()
        with mock.patch.object(nf_kept, "MAX_ROWS", 2), \
                mock.patch("skald.requests_feed.rule_of", return_value="people: not found"), \
                mock.patch("skald.requests_feed._agent", return_value="Chrome"):
            for _ in range(5):
                c.add(Hit(), Verdict(), "people")
        self.assertEqual((len(c.kept), c.dropped), (2, 3))
        nf_kept.write(self.db, SITE, DAY, c.kept, c.dropped, "whole")
        self.assertEqual(self.db.execute("SELECT rows, dropped FROM nf_days").fetchone(), (2, 3))

    def test_a_schema_11_file_is_upgraded(self):
        with self.subTest("the upgrade's statements build the tables"):
            db = sqlite3.connect(":memory:")
            for sql in schema.UPGRADES[12]:
                db.execute(sql)
            names = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
            self.assertTrue({"nf_rows", "nf_days"} <= names)
        self.assertEqual(schema.SCHEMA_VERSION, 12)
        self.assertIn("nf_rows", store.SCHEMA)


class Route(unittest.TestCase):
    def setUp(self):
        self.box = box()
        self.assertEqual(self.box.run("--today", "2026-10-06", "collect")[0], 0)
        self.config = load_config(self.box.config)
        self.config["_resolved"] = {"history_db": str(self.box.db)}

    def tearDown(self):
        self.box.close()

    def ask(self, path, role="admin", headers=None):
        h = FakeHandler(path, role)
        h.headers = {"Sec-Fetch-Site": "same-origin"} if headers is None else headers
        self.assertTrue(api.is_people(path.split("?")[0]))
        api.handle(h, self.config, self.box.root, self.box.db, self.box.config)
        return h.sent

    def test_owners_and_admins_only_one_address_and_an_audit_row(self):
        code, body = self.ask(URL + "&path=%2Fcontact", "viewer")
        self.assertEqual(code, 403)
        self.assertNotIn("rows", body)
        code, _ = self.ask(URL + "&path=%2Fcontact", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(code, 403, "only the page itself")
        code, body = self.ask(URL + "&path=%2Fcontact", "owner")
        self.assertEqual(code, 200)
        self.assertEqual((body["mode"], body["total"], body["kept_from"]), ("full", 3, DAY))
        self.assertEqual({r["path"] for r in body["rows"]}, {"/contact"})
        self.assertEqual(Counter(r["group"] for r in body["rows"]), Counter(people=1, bots=2))
        self.assertEqual([r["at"] for r in body["rows"]], sorted((r["at"] for r in body["rows"]),
                                                                 reverse=True), "newest first")
        person = next(r for r in body["rows"] if r["group"] == "people")
        self.assertEqual((person["ip"], person["os"], person["country_name"]),
                         ("203.0.113.5", "macOS", "India"))
        log = (self.box.root / "privacy.log").read_text()
        self.assertIn(f"not-found requests viewed {DAY}..{DAY} one address rows=3", log)
        self.assertNotIn("203.0.113.", log)
        self.assertNotIn("/contact", log)
        code, body = self.ask(URL)
        self.assertEqual((code, body["total"]), (200, 4), "every address without path")

    def test_off_says_so_and_bad_asks_are_refused(self):
        self.config["privacy"] = {"keep_ips": "off"}
        code, body = self.ask(URL + "&path=%2Fcontact")
        self.assertEqual((code, body["mode"], body["rows"]), (200, "off", []))
        self.config["privacy"] = {}
        code, _ = self.ask(f"/traffic/{SITE}/people/notfound?first=2026-10-05&last=2026-10-01")
        self.assertEqual(code, 400)
        code, _ = self.ask(URL + "&path=contact")
        self.assertEqual(code, 400, "an address starts with /")


if __name__ == "__main__":
    unittest.main()
