"""SKALD-103: work a live round did again and again, done once, with the same answers.

- bot_verify: the address lists are parsed once per process and version of each file
  (they were parsed 18 at a time for every count, draw and Bots file);
- robots_match.decide and robots' crawler counts: cached answers are the plain ones;
- page_trends.changed: the per-day index gives the rows of the loop it replaced;
- lost_pages.kind_of and Classifier._ours_address: remembered answers are the plain ones;
- export_kept: a page's CSV exports are made again only when history has changed.
"""
from __future__ import annotations

import json
import random
import sqlite3
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from support import Sandbox, day_lines  # noqa: E402

from skald import bot_verify, dashboard, export, export_kept, lost_pages  # noqa: E402
from skald import page_trends, robots, robots_match  # noqa: E402
from skald.classify import Classifier  # noqa: E402
from skald.files import write_atomic  # noqa: E402
from skald.store import History  # noqa: E402

NOW = datetime(2026, 10, 6, 12, tzinfo=timezone.utc)


def store(folder: Path, name: str, networks: list[str], fetched: datetime = NOW) -> None:
    write_atomic(folder / f"{name}.json", json.dumps(
        {"source": "test", "fetched": fetched.isoformat(timespec="seconds"),
         "networks": networks, "error": None}) + "\n")


class VerifierLists(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name)
        for name in bot_verify.VENDORS["google"][0]:
            store(self.folder, name, ["192.0.2.0/28"])
        store(self.folder, "hosting", ["198.51.100.0/24"])
        bot_verify._PARSED.clear()
        self.addCleanup(bot_verify._PARSED.clear)

    def test_parsed_once_and_shared(self):
        with mock.patch.object(bot_verify, "NetSet", side_effect=bot_verify.NetSet) as made:
            first = bot_verify.Verifier(self.folder, NOW)
            second = bot_verify.Verifier(self.folder, NOW)
            bot_verify.Verifier(self.folder, NOW).lists_summary()
        self.assertEqual(made.call_count, 5)            # four Google lists and hosting, once
        self.assertIs(first.sets["google-common"], second.sets["google-common"])
        self.assertIs(first.hosting_set, second.hosting_set)
        self.assertEqual(first.status("Googlebot", "192.0.2.5"), "verified")
        self.assertTrue(second.hosting("198.51.100.7"))

    def test_a_list_fetched_again_is_read_again(self):
        old = bot_verify.Verifier(self.folder, NOW)
        self.assertEqual(old.status("Googlebot", "192.0.2.5"), "verified")
        for name in bot_verify.VENDORS["google"][0]:
            store(self.folder, name, ["203.0.113.0/28"])       # verify-bots wrote it anew
        new = bot_verify.Verifier(self.folder, NOW)
        self.assertEqual(new.status("Googlebot", "203.0.113.5"), "verified")
        self.assertEqual(new.status("Googlebot", "192.0.2.5"), "unverified")
        self.assertEqual(old.status("Googlebot", "192.0.2.5"), "verified")   # its own answer kept
        (self.folder / "hosting.json").unlink()
        self.assertIsNone(bot_verify.Verifier(self.folder, NOW).hosting_set)

    def test_freshness_is_each_verifiers_own(self):
        # The parsed list is shared; whether it is fresh is worked out from each one's `now`.
        early = bot_verify.Verifier(self.folder, NOW)
        late = bot_verify.Verifier(self.folder, NOW + bot_verify.MAX_LIST_AGE + timedelta(days=1))
        self.assertIn("google-common", early.fresh)
        self.assertNotIn("google-common", late.fresh)

    def test_dns_answers_read_again_when_written(self):
        path = self.folder / bot_verify.DNS_FILE
        write_atomic(path, json.dumps({"checked_at": "x", "answers": {
            "yandex|192.0.2.80": {"result": "verified"}}}))
        self.assertEqual(bot_verify.Verifier(self.folder, NOW).status("YandexBot", "192.0.2.80"),
                         "verified")
        write_atomic(path, json.dumps({"checked_at": "y", "answers": {
            "yandex|192.0.2.80": {"result": "spoofed"}}}))
        v = bot_verify.Verifier(self.folder, NOW)
        self.assertEqual(v.status("YandexBot", "192.0.2.80"), "spoofed")
        self.assertEqual(v.dns_summary(), {"addresses": 1, "checked_at": "y"})

    def test_summary_matches_the_files(self):
        got = bot_verify.Verifier(self.folder, NOW).lists_summary()
        self.assertEqual(got["google-common"]["networks"], 1)
        self.assertTrue(got["google-common"]["ok"])
        self.assertEqual(got["bing"], {"fetched": None, "networks": 0, "ok": False, "error": None})


ROBOTS = """User-agent: *
Disallow: /private/
Allow: /private/open/
Disallow: /*.pdf$
Disallow: /search?q=*
User-agent: GPTBot
Disallow: /
Allow: /blog/
Disallow: /%7Euser/
Allow: /caf%C3%A9/
"""


class RobotsAnswers(unittest.TestCase):
    PATHS = ["/", "/private/x", "/private/open/y", "/a.pdf", "/a.pdf?x", "/search?q=1", "/blog/",
             "/blog/p", "/~user/", "/%7euser/a", "/café/", "/caf%c3%a9/", "/x y", "", "/private"]

    def test_decide_is_the_uncached_rule(self):
        found = robots_match.groups(ROBOTS)
        for token in ("gptbot", "googlebot", "claudebot"):
            rules = robots_match.rules_for(found, token)["rules"]
            for path in self.PATHS * 2:                   # the second time from the cache
                self.assertEqual(robots_match.decide(rules, path), plain_decide(rules, path),
                                 (token, path))

    def test_crawler_counts_with_and_without_the_memo(self):
        rp = robots._parser(ROBOTS)
        paths = {p or "/": 3 for p in self.PATHS}
        seen = {}
        for token in ("GPTBot", "Googlebot"):
            plain = robots._disallowed(rp, token, paths)
            self.assertEqual(robots._disallowed(rp, token, paths, seen), plain)
            self.assertEqual(robots._disallowed(rp, token, paths, seen), plain)
        self.assertEqual(len(seen), 2 * len(paths))


def plain_decide(rules, path):
    """decide() as it was before SKALD-103: every pattern cleaned at every call."""
    target = robots_match.clean(path or "/")
    best, size = None, -1
    for kind, pattern in rules:
        p = robots_match.clean(pattern)
        if not p or not robots_match.matches(p, target):
            continue
        if len(p) > size or (len(p) == size and kind == "allow" and best[0] == "disallow"):
            best, size = [kind, pattern], len(p)
    return (best is None or best[0] == "allow"), best


def changed_before(dates, days, anchor):
    """page_trends.changed's loop as it was before SKALD-103 (rows only)."""
    since = (anchor - timedelta(days=page_trends.CHANGED_DAYS - 1)).isoformat()
    key, other = page_trends.key, page_trends.OTHER
    rows = []
    for path, d in sorted(dates.items()):
        when = d.get("updated")
        if not when or when < since:
            continue
        k = key(path)
        visits = search = 0
        counted, missed, short, first_search = [], 0, False, None
        google, google_last, crawled = False, None, False
        for e in days:
            if e["day"] < when:
                continue
            if not e["ok"] or e["landings"] is None:
                missed += 1
            else:
                counted.append(e["day"])
                pages = e["landings"].get("pages") or {}
                row = [0, 0, 0, 0, 0]
                for p, r in pages.items():
                    if p != other and key(p) == k:
                        row = [a + int(b) for a, b in zip(row, r)]
                if int(e["landings"].get("folded") or 0) and not any(
                        p != other and key(p) == k for p in pages):
                    short = True
                visits += row[0]
                search += row[3]
                if row[3] and first_search is None:
                    first_search = e["day"]
            if e["ok"] and e["crawl"] is not None:
                crawled = True
                g = ((e["crawl"].get("crawlers") or {}).get("Google") or {}).get("paths") or {}
                if any(p != other and key(p) == k and int(r[0]) for p, r in g.items()):
                    google, google_last = True, e["day"]
        rows.append({"path": path, "changed": when, "source": d.get("updated_source"),
                     "visits": visits if counted else None,
                     "search": search if counted else None, "first_search": first_search,
                     "counted_from": counted[0] if counted else None,
                     "unmeasured": missed, "at_least": short,
                     "google": google if crawled else None, "google_last": google_last})
    rows.sort(key=lambda r: (r["changed"], r["path"]), reverse=True)
    return rows


class PageTrendsIndex(unittest.TestCase):
    def test_same_rows_as_the_loop_it_replaced(self):
        rng = random.Random(103)
        anchor = date(2026, 10, 30)
        stems = [f"/p{i}" for i in range(25)]

        def variants(stem):
            return [stem, stem + "/", stem + "?utm=x", stem + "/#top"]

        for _ in range(40):
            days = []
            for n in range(35):
                d = (anchor - timedelta(days=34 - n)).isoformat()
                ok = rng.random() > 0.15
                pages = {rng.choice(variants(rng.choice(stems))): [rng.randint(0, 4) for _ in range(5)]
                         for _ in range(rng.randint(0, 12))}
                if rng.random() < 0.3:
                    pages[page_trends.OTHER] = [7, 7, 7, 7, 7]
                landings = None if rng.random() < 0.1 else {
                    "pages": pages, "folded": rng.choice([0, 0, 3])}
                crawl = None if rng.random() < 0.4 else {"crawlers": {"Google": {"paths": {
                    rng.choice(variants(rng.choice(stems))): [rng.randint(0, 2)] + [0] * 13
                    for _ in range(rng.randint(0, 5))}}}}
                days.append({"day": d, "ok": ok, "landings": landings, "crawl": crawl})
            dates = {rng.choice(variants(s)): {
                "updated": (anchor - timedelta(days=rng.randint(0, 45))).isoformat(),
                "updated_source": "sitemap"} for s in rng.sample(stems, 12)}
            got = page_trends.changed(dates, days, anchor)
            self.assertEqual(got["pages"], changed_before(dates, days, anchor))


class Remembered(unittest.TestCase):
    def test_kind_of(self):
        for path in ["/", "/a", "/a/", "/a.html", "/a.md", "/sitemap.xml", "/x/sitemap_1.xml.gz",
                     "/api/x", "/traffic-beacon", "/app.js", "/A.PNG?x", "//evil", "", None, 3]:
            first = lost_pages.kind_of(path)
            self.assertEqual(lost_pages.kind_of(path), first)
        self.assertEqual(lost_pages.kind_of("/a.html"), "page")
        self.assertIsNone(lost_pages.kind_of("/app.js"))
        self.assertIsNone(lost_pages.kind_of(None))

    def test_a_dated_range_is_never_remembered(self):
        # An entry added on the page applies from when it was added, until it was removed:
        # an address inside it is "ours" at one time and not at another, so never remembered.
        c = Classifier(file_addresses=[{"ip": "192.0.2.8/30", "label": "office",
                                        "added_at": "2026-10-06T10:00:00Z",
                                        "removed_at": "2026-10-06T14:00:00Z"}])
        before, during = NOW - timedelta(hours=3), NOW
        self.assertEqual(c._ours_address("192.0.2.9", before), "")
        self.assertEqual(c._ours_address("192.0.2.9", during), "office")
        self.assertEqual(c._ours_address("192.0.2.9", before), "")
        self.assertNotIn("192.0.2.9", c._outside_ours)

    def test_ours_address_outside_and_inside(self):
        c = Classifier(our_addresses=["192.0.2.0/30"])
        self.assertEqual(c._ours_address("203.0.113.9"), "")
        self.assertIn("203.0.113.9", c._outside_ours)
        self.assertEqual(c._ours_address("203.0.113.9", NOW), "")      # the remembered answer
        self.assertNotEqual(c._ours_address("192.0.2.1"), "")
        self.assertNotIn("192.0.2.1", c._outside_ours)                  # inside: never remembered
        self.assertEqual(c._ours_address("not an address"), "")


class ExportsKept(unittest.TestCase):
    """dashboard.write_exports with the site's state folder (export_kept.py)."""

    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.close)
        self.box.log(day_lines(date(2026, 10, 4), 3) + day_lines(date(2026, 10, 5), 4))
        for today in ("2026-10-05", "2026-10-06"):
            self.assertEqual(self.box.run("--today", today, "collect")[0], 0)
        self.page = self.box.root / "out" / "example.com"
        self.state = self.box.root / "state"
        self.state.mkdir()
        self.anchor = date(2026, 10, 5)

    def write(self, state="default", page=None, key="example.com"):
        state = self.state if state == "default" else state
        calls = []
        real = export.rows_from_history

        def counted(*args, **kw):
            calls.append(args[2])
            return real(*args, **kw)
        with History(self.box.db) as h, mock.patch.object(export, "rows_from_history", counted):
            written = dashboard.write_exports(page or self.page, h, key, self.anchor, None,
                                              None, state)
        return calls, written

    def files(self):
        return {p.name: p.read_bytes() for p in (self.page / "exports").glob("*.csv")}

    def test_made_once_then_kept_until_history_changes(self):
        calls, written = self.write()
        self.assertEqual(len(calls), len(dashboard.EXPORTS))
        made = self.files()
        self.assertEqual(set(made), set(dashboard.EXPORTS))
        self.assertTrue((self.state / export_kept.NAME).is_file())
        calls, again = self.write()
        self.assertEqual(calls, [])                                  # nothing made again
        self.assertEqual(sorted(again), sorted(written))             # the same paths named
        self.assertEqual(self.files(), made)
        # Any write to the history: a day withheld after a recount (no collected_at change).
        with sqlite3.connect(self.box.db) as db:
            db.execute("UPDATE days SET verified = 0 WHERE day = '2026-10-04'")
        calls, _ = self.write()
        self.assertEqual(len(calls), len(dashboard.EXPORTS))
        self.assertNotEqual(self.files()["daily.csv"], made["daily.csv"])
        self.assertEqual(self.write()[0], [])

    def test_made_again_when_the_day_or_a_file_or_the_code_changes(self):
        self.write()
        (self.page / "exports" / "daily.csv").unlink()
        self.assertEqual(len(self.write()[0]), len(dashboard.EXPORTS))
        self.anchor = date(2026, 10, 6)
        self.assertEqual(len(self.write()[0]), len(dashboard.EXPORTS))
        with mock.patch.object(export_kept, "code", lambda: "another release"):
            self.assertEqual(len(self.write()[0]), len(dashboard.EXPORTS))
        self.assertEqual(len(self.write()[0]), len(dashboard.EXPORTS))   # back: made again

    def test_two_folders_sharing_one_state_folder(self):
        # A draw into another folder (`dashboard --out`) with the same state: the real page's
        # exports are not taken as made from the newer history (review of SKALD-103).
        other = self.box.root / "other" / "example.com"
        self.write()
        with sqlite3.connect(self.box.db) as db:
            db.execute("UPDATE days SET verified = 0 WHERE day = '2026-10-04'")
        self.assertEqual(len(self.write(page=other)[0]), len(dashboard.EXPORTS))
        self.assertEqual(len(self.write()[0]), len(dashboard.EXPORTS))
        self.assertEqual((self.page / "exports" / "daily.csv").read_bytes(),
                         (other / "exports" / "daily.csv").read_bytes())
        self.assertEqual(self.write()[0], [])
        self.assertEqual(self.write(page=other)[0], [])

    def test_a_file_replaced_is_made_again(self):
        self.write()
        daily = self.page / "exports" / "daily.csv"
        daily.write_text(daily.read_text() + "a line from an older release\n")
        self.assertEqual(len(self.write()[0]), len(dashboard.EXPORTS))
        self.assertNotIn("older release", daily.read_text())

    def test_a_view_has_its_own(self):
        view = self.page / "blog"
        self.write()
        self.assertEqual(len(self.write(page=view, key="example.com::blog")[0]), len(dashboard.EXPORTS))
        self.assertEqual(self.write(page=view, key="example.com::blog")[0], [])
        self.assertEqual(self.write()[0], [])

    def test_the_mark_leaves_sqlite_s_locks_alone(self):
        # Opening and closing a file of the database would drop every lock this process holds
        # on it (SQLite's "How To Corrupt", 2.2): another process could then write beside it.
        import subprocess
        try_write = ("import sqlite3, sys\n"
                     "db = sqlite3.connect(sys.argv[1], timeout=0, isolation_level=None)\n"
                     "try:\n    db.execute('BEGIN IMMEDIATE'); print('wrote')\n"
                     "except sqlite3.OperationalError as e:\n    print(e)\n")
        holder = sqlite3.connect(self.box.db, isolation_level=None)
        self.addCleanup(holder.close)
        holder.execute("BEGIN IMMEDIATE")                       # this process: the write lock
        for _ in range(3):
            self.assertIsNotNone(export_kept.history_mark(self.box.db))
        got = subprocess.run([sys.executable, "-c", try_write, str(self.box.db)],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        self.assertEqual(got, "database is locked")
        holder.execute("ROLLBACK")

    def test_always_made_without_a_state_folder_or_in_wal_mode(self):
        self.write(state=None)
        self.assertEqual(len(self.write(state=None)[0]), len(dashboard.EXPORTS))
        with sqlite3.connect(self.box.db) as db:
            db.execute("PRAGMA journal_mode=WAL")
        self.assertIsNone(export_kept.history_mark(self.box.db))
        self.write()
        self.assertEqual(len(self.write()[0]), len(dashboard.EXPORTS))

    def test_the_mark(self):
        self.assertIsNone(export_kept.history_mark(":memory:"))
        self.assertIsNone(export_kept.history_mark(None))
        self.assertIsNone(export_kept.history_mark(self.box.root / "missing.sqlite"))
        first = export_kept.history_mark(self.box.db)
        self.assertEqual(export_kept.history_mark(self.box.db), first)
        with sqlite3.connect(self.box.db) as db:
            db.execute("UPDATE days SET problems = problems WHERE day = '2026-10-04'")
        self.assertEqual(export_kept.history_mark(self.box.db), first)    # nothing written
        with sqlite3.connect(self.box.db) as db:
            db.execute("UPDATE days SET problems = '[]' WHERE day = '2026-10-04'")
        self.assertNotEqual(export_kept.history_mark(self.box.db)[0], first[0])

    def test_a_broken_state_file_is_no_error(self):
        (self.state / export_kept.NAME).write_text("not json")
        self.assertEqual(len(self.write()[0]), len(dashboard.EXPORTS))
        self.assertEqual(self.write()[0], [])


if __name__ == "__main__":
    unittest.main()
