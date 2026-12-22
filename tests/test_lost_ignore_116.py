"""SKALD-116: an address on Site > Not found's Lost pages can be marked "ignored".

People, search engines and AI also ask for addresses that never were pages and never will be
(a typo, a made-up address). Marked ignored, such an address leaves Lost pages, its totals and the
lost-pages to-do (and that to-do's re-check), and is listed apart in lost_pages.json `ignored`,
each with its asks and the day it was ignored. "open" puts it back. The second count
(audit_todos.ignored_of) reads the same marks by its own SQL and withholds a list that does not
split the same way. The marks table from before takes "ignored" once rebuilt, every row kept.
"""
from __future__ import annotations

import sqlite3
import sys
import unittest
from unittest import mock
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import audit_todos, lost_pages, todo_marks, todos  # noqa: E402
from test_todos import ANCHOR, NOW, SITE, Fixture, nf, served  # noqa: E402

DAY = (ANCHOR - timedelta(days=1)).isoformat()


class Ignored(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.f.sitemap(["/", "/pricing/", "/guides/"])
        d1, d2 = ANCHOR - timedelta(days=1), ANCHOR
        self.f.day(d1, [nf("/old-pricing/", 3), nf("/old-pricing/", 4, "search_engines"),
                        nf("/guides/old/", 2, "ai_training"), nf("/basket", 5), nf("/basket", 1, "search_engines")],
                   {"/": served(views=10)})
        self.f.day(d2, [nf("/old-pricing/", 1, "ai_asked"), nf("/basket", 2)], {"/": served(views=8)})

    def tearDown(self):
        self.f.close()

    def mark(self, path, state="ignored", day=DAY):
        db = self.f.accounts()
        todo_marks.mark(db, SITE, f"path:{path}", state, day)
        db.close()

    def test_an_ignored_address_leaves_the_list_and_its_totals(self):
        self.mark("/basket")
        p = self.f.page()
        body = lost_pages.build(p)
        self.assertEqual(body["withheld"], [])
        self.assertEqual([r["path"] for r in body["lost"]], ["/old-pricing/", "/guides/old/"])
        self.assertEqual([(r["path"], r["people"], r["search"], r["ai"], r["ignored"]) for r in body["ignored"]],
                         [("/basket", 7, 1, 0, DAY)])
        self.assertEqual((body["totals"]["paths"], body["totals"]["people"], body["totals"]["search"]), (2, 3, 4))

    def test_the_second_count_reads_the_marks_itself(self):
        self.mark("/basket")
        p = self.f.page()
        body = lost_pages.build(p)
        found = lost_pages.Found(p)
        args = (p.history.db, SITE, found.first, found.last)
        self.assertEqual(audit_todos.check_lost(*args, body, found, config=p.config), [])
        # Blind to the marks, it finds /basket lost and not ignored: withheld.
        with mock.patch.object(audit_todos, "ignored_of", lambda *a: {}):
            self.assertTrue(audit_todos.check_lost(*args, body, found, config=p.config))
        # An ignored row whose asks differ, or one moved to the list unmarked: withheld.
        bad = {**body, "ignored": [{**body["ignored"][0], "people": 6}]}
        late = {**body, "ignored": [{**body["ignored"][0], "ignored": ANCHOR.isoformat()}]}
        self.assertTrue(any("ignored" in w for w in audit_todos.check_lost(*args, late, found, config=p.config)), "its day too")
        self.assertTrue(any("ignored" in w for w in audit_todos.check_lost(*args, bad, found, config=p.config)))
        moved = {**body, "lost": body["lost"] + body["ignored"], "ignored": []}
        self.assertTrue(audit_todos.check_lost(*args, moved, found, config=p.config))

    def test_put_back_it_is_lost_again(self):
        self.mark("/basket")
        self.mark("/basket", "open")
        body = lost_pages.build(self.f.page())
        self.assertIn("/basket", [r["path"] for r in body["lost"]])
        self.assertEqual(body["ignored"], [])

    def test_the_lost_pages_todo_leaves_it_out(self):
        self.mark("/basket")
        body = todos.build(self.f.page(NOW))
        self.assertEqual(body["withheld"], [])
        t = {x["id"]: x for x in body["todos"]}["lost-pages"]
        self.assertEqual(t["figures"], {"paths": 2, "people": 3, "search": 4, "ai": 3})
        self.assertNotIn("/basket", [r["path"] for r in t["rows"]])

    def test_every_address_ignored_no_todo(self):
        for path in ("/basket", "/old-pricing/", "/guides/old/"):
            self.mark(path)
        body = todos.build(self.f.page(NOW))
        self.assertEqual(body["withheld"], [])
        self.assertNotIn("lost-pages", [x["id"] for x in body["todos"]])

    def test_the_recheck_of_a_done_todo_leaves_it_out(self):
        db = self.f.accounts()
        todo_marks.mark(db, SITE, "lost-pages", "done", DAY)
        todo_marks.mark(db, SITE, "path:/basket", "ignored", DAY)
        db.close()
        body = todos.build(self.f.page(NOW))
        self.assertEqual(body["withheld"], [])
        r = {x["id"]: x for x in body["todos"]}["lost-pages"]["recheck"]
        # After the mark: /old-pricing/'s 1 ask (AI); /basket's 2 people never count.
        self.assertEqual(r["figures"], {"asked": 1})
        self.assertEqual([x[0] for x in r["still"]], ["/old-pricing/"])


    def test_a_mark_made_while_the_list_is_built_is_read_by_neither_road(self):
        p = self.f.page()
        with mock.patch.object(todo_marks, "stamp_now", lambda: "2026-10-25T09:00:00Z"):
            found = lost_pages.Found(p)
        db = self.f.accounts()
        todo_marks.mark(db, SITE, "path:/basket", "ignored", DAY, now=__import__("datetime").datetime(2026, 10, 25, 9, 0, 5, tzinfo=__import__("datetime").timezone.utc))
        db.close()
        self.assertNotIn("/basket", found.ignored)
        lost = found.lost()
        body = {"lost": lost, "ignored": found.lost(ignored=True), "markdown": found.markdown(),
                "totals": lost_pages.totals(lost, found.markdown())}
        self.assertEqual(audit_todos.check_lost(p.history.db, SITE, found.first, found.last, body, found,
                                                config=p.config, until=found.marks_until), [])


class FixedOffTheList(unittest.TestCase):
    """SKALD-116: an address marked fixed leaves Lost pages, its totals and the to-do (After
    the fix lists it), and comes back with its mark only when people, a search engine or AI got a
    404 there on a day after the mark."""

    def setUp(self):
        self.f = Fixture()
        self.f.sitemap(["/", "/pricing/", "/guides/"])
        d1, d2 = ANCHOR - timedelta(days=1), ANCHOR
        self.f.day(d1, [nf("/old-pricing/", 3), nf("/guides/old/", 2, "ai_training"), nf("/basket", 5),
                        nf("/bots-after/", 2)], {"/": served(views=10)})
        self.f.day(d2, [nf("/basket", 2), nf("/bots-after/", 4, "bots")], {"/": served(views=8)})

    def tearDown(self):
        self.f.close()

    def build(self, marks):
        db = self.f.accounts()
        for path, day in marks.items():
            todo_marks.mark(db, SITE, f"path:{path}", "fixed", day)
        db.close()
        p = self.f.page()
        return p, lost_pages.build(p)

    def test_fixed_and_quiet_since_leaves_asked_again_comes_back(self):
        p, body = self.build({"/basket": DAY, "/guides/old/": DAY, "/bots-after/": DAY,
                              "/old-pricing/": ANCHOR.isoformat()})
        self.assertEqual(body["withheld"], [])
        # /basket: people got a 404 the day after its mark: back, with the mark. /guides/old/: nothing
        # after. /bots-after/: only bots after. /old-pricing/: marked on the last day, nothing after.
        self.assertEqual([(r["path"], r["marked"]) for r in body["lost"]], [("/basket", DAY)])
        self.assertEqual(body["totals"]["paths"], 1)
        self.assertEqual({r["path"] for r in body["fixed"]}, {"/basket", "/guides/old/", "/bots-after/", "/old-pricing/"},
                         "every one on After the fix")

    def test_the_todo_and_the_second_count_the_same(self):
        p, _ = self.build({"/guides/old/": DAY})
        body = todos.build(self.f.page(NOW))
        self.assertEqual(body["withheld"], [])
        t = {x["id"]: x for x in body["todos"]}["lost-pages"]
        self.assertEqual(sorted(r["path"] for r in t["rows"]), ["/basket", "/bots-after/", "/old-pricing/"])
        lost = lost_pages.build(p)
        found = lost_pages.Found(p)
        real = audit_todos.ignored_of
        blind = lambda config, live_dir, key, until=None, state="ignored": {} if state == "fixed" else real(config, live_dir, key, until, state)
        with mock.patch.object(audit_todos, "ignored_of", blind):
            why = audit_todos.check_lost(p.history.db, SITE, found.first, found.last, lost, found, config=p.config)
        self.assertTrue(why, "blind to the fixed marks, the second count finds them lost: withheld")


class Marks(unittest.TestCase):
    def test_a_path_is_ignored_a_todo_never(self):
        db = sqlite3.connect(":memory:")
        todo_marks.mark(db, SITE, "path:/basket", "ignored", DAY)
        self.assertEqual(todo_marks.current(db, SITE)["path:/basket"]["state"], "ignored")
        with self.assertRaises(ValueError):
            todo_marks.mark(db, SITE, "lost-pages", "ignored", DAY)

    def test_a_table_from_before_takes_ignored_and_keeps_every_row(self):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE todo_marks (site TEXT NOT NULL, item TEXT NOT NULL, state TEXT NOT NULL CHECK "
                   "(state IN ('done', 'notnow', 'fixed', 'changed', 'open')), day TEXT NOT NULL, at TEXT NOT NULL, "
                   "by_user INTEGER, kind TEXT, note TEXT)")
        db.executemany("INSERT INTO todo_marks VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [
            (SITE, "path:/a/", "fixed", DAY, "2026-10-23T09:00:00Z", 1, None, None),
            (SITE, "page:/b/", "changed", DAY, "2026-10-23T09:00:00Z", 1, "content", "new intro"),
            (SITE, "path:/a/", "open", DAY, "2026-10-23T09:00:00Z", 1, None, None)])
        todo_marks.mark(db, SITE, "path:/c/", "ignored", DAY)
        rows = db.execute("SELECT item, state, kind, note FROM todo_marks ORDER BY rowid").fetchall()
        self.assertEqual(rows, [("path:/a/", "fixed", None, None), ("page:/b/", "changed", "content", "new intro"),
                                ("path:/a/", "open", None, None), ("path:/c/", "ignored", None, None)])
        self.assertNotIn("path:/a/", todo_marks.current(db, SITE), "the newest row still decides")

    def test_the_rebuild_is_one_transaction(self):
        db = sqlite3.connect(":memory:", isolation_level=None)       # as the accounts file is opened
        db.execute("CREATE TABLE todo_marks (site TEXT NOT NULL, item TEXT NOT NULL, state TEXT NOT NULL CHECK "
                   "(state IN ('done', 'notnow', 'fixed', 'changed', 'open')), day TEXT NOT NULL, at TEXT NOT NULL, "
                   "by_user INTEGER, kind TEXT, note TEXT)")
        db.execute("INSERT INTO todo_marks VALUES (?, 'lost-pages', 'done', ?, '2026-10-23T09:00:00Z', 1, NULL, NULL)", (SITE, DAY))
        real = todo_marks.TABLE
        try:
            todo_marks.TABLE = "CREATE TABLE todo_marks (this is not sql"          # the rebuild fails half way
            with self.assertRaises(sqlite3.Error):
                todo_marks.mark(db, SITE, "path:/c/", "ignored", DAY)
        finally:
            todo_marks.TABLE = real
        # Rolled back: the old table, its row, nothing left half moved.
        self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall(), [("todo_marks",)])
        self.assertEqual(todo_marks.current(db, SITE)["lost-pages"]["state"], "done")
        todo_marks.mark(db, SITE, "path:/c/", "ignored", DAY)
        self.assertEqual(todo_marks.current(db, SITE)["path:/c/"]["state"], "ignored")


if __name__ == "__main__":
    unittest.main()
