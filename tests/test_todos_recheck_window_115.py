"""SKALD-115: a fix that names addresses is judged on its last whole days, not on every day since the mark.

Insights' "Server errors came back after your fix" listed, as "still failing", every address
that had one 5xx on any whole day since the fix was marked done, weeks before: one short outage
on the site's side kept hundreds of addresses that answer fine on the list for good. Now the
re-check of a server-errors fix counts its last LIMITS["recheck_days"] whole days after
the mark: an address with no 5xx there is fixed. Each address still failing says how many
errors and the last day it had one; the addresses that had errors after the fix but none in
those days are counted apart (`earlier`), and the figures say how many of the errors people got.
The second count (audit_todos) reads the same window, the same last days and the same `earlier`
by its own SQL, and withholds the to-do when they differ.

The old pages, the Markdown copies and the sitemaps (NotFoundWindow) are judged the same way:
the last days decide, each address says the last day it was asked for, and the addresses asked
for only before those days are `earlier`.
"""
from __future__ import annotations

import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import audit_todos, todo_marks, todos  # noqa: E402
from test_todos import ANCHOR, NOW, SITE, Fixture, nf, served  # noqa: E402

MARK = ANCHOR - timedelta(days=12)


def errs(path, n, people=0, bots=0):
    """A day's counts rows: n 5xx on the path, people and bots of them."""
    rows = [("server_error_page", path, n)]
    if people:
        rows.append(("status_people", "5xx", people))
    if bots:
        rows.append(("status_bots", "5xx", bots))
    return rows


class ErrorsWindow(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.f.sitemap(["/"])
        # Before the fix: the errors that raised the to-do.
        self.f.day(MARK - timedelta(days=1), counts=errs("/old/", 9, people=4, bots=5),
                   pages={"/": served(views=5)})
        # Every whole day after the mark has figures; /old/ fails once, 10 days before today.
        for i in range(1, 13):
            self.f.day(MARK + timedelta(days=i), pages={"/": served(views=5)})
        self.f.day(MARK + timedelta(days=2), counts=errs("/old/", 10, bots=10), pages={"/": served(views=5)})
        db = self.f.accounts()
        todo_marks.mark(db, SITE, "server-errors", "done", MARK.isoformat())
        db.close()

    def tearDown(self):
        self.f.close()

    def build(self):
        p = self.f.page(NOW)
        body = todos.build(p)
        return p, body, {t["id"]: t for t in body["todos"]}

    def test_errors_only_before_the_last_days_are_fixed(self):
        p, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        t = got["server-errors"]
        r = t["recheck"]
        days = todos.LIMITS["recheck_days"]
        self.assertEqual(days, 7)
        first = (ANCHOR - timedelta(days=days - 1)).isoformat()
        self.assertEqual((r["days"], r["first"], r["last"]), (days, first, ANCHOR.isoformat()))
        self.assertEqual(r["since_days"], 12)
        self.assertEqual((r["verdict"], r["figures"]), ("fixed", {"errors": 0, "people": 0}))
        self.assertEqual((r["still"], r["still_total"], r["earlier"]), ([], 0, 1))
        self.assertEqual(r["words"], "Fixed: 0 server errors in the last 7 days (your fix: 12 Oct).")
        self.assertEqual(t["status"], "passed")

    def test_an_address_failing_in_the_last_days_names_its_count_and_last_day(self):
        self.f.day(ANCHOR - timedelta(days=1), counts=errs("/recent/", 4, people=3, bots=1),
                   pages={"/": served(views=5)})
        self.f.day(ANCHOR, counts=errs("/recent/", 2, people=2) + [("server_error_page", "/blip/", 1)],
                   pages={"/": served(views=5)})
        self.f.day(ANCHOR - timedelta(days=5), counts=[("server_error_page", "/blip/", 1)],
                   pages={"/": served(views=5)})
        p, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        t = got["server-errors"]
        r = t["recheck"]
        self.assertEqual(r["still"], [["/recent/", 6, ANCHOR.isoformat()], ["/blip/", 2, ANCHOR.isoformat()]])
        self.assertEqual((r["still_total"], r["earlier"]), (2, 1))          # /old/: before the 7 days
        self.assertEqual((r["verdict"], r["figures"]), ("not_yet", {"errors": 8, "people": 5}))
        self.assertEqual(r["words"], "Not yet: 8 server errors in the last 7 days (your fix: 12 Oct).")
        self.assertEqual(t["status"], "failed")

    def test_a_folded_tail_is_never_named_as_an_address(self):
        self.f.day(ANCHOR, counts=errs("(all others)", 30, bots=30) + errs("/recent/", 2, people=2),
                   pages={"/": served(views=5)})
        _, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        r = got["server-errors"]["recheck"]
        # The tail's errors count; it is no address to send to a developer.
        self.assertEqual(r["figures"]["errors"], 32)
        self.assertEqual([x[0] for x in r["still"]], ["/recent/"])
        self.assertEqual((r["still_total"], r["other"]), (1, 30))

    def test_fewer_days_than_the_window_since_the_mark_use_them_all(self):
        db = self.f.accounts()        # put back, then marked done again 3 days before today
        todo_marks.mark(db, SITE, "server-errors", "open", (ANCHOR - timedelta(days=4)).isoformat())
        todo_marks.mark(db, SITE, "server-errors", "done", (ANCHOR - timedelta(days=3)).isoformat())
        db.close()
        self.f.day(ANCHOR - timedelta(days=1), counts=errs("/recent/", 1, people=1), pages={"/": served(views=5)})
        _, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        r = got["server-errors"]["recheck"]
        self.assertEqual((r["days"], r["since_days"], r["earlier"]), (3, 3, 0))
        self.assertEqual(r["words"], "Not yet: 1 server error since 21 Oct.")

    def test_the_second_count_withholds_a_window_last_day_or_earlier_it_does_not_find(self):
        self.f.day(ANCHOR, counts=errs("/recent/", 2, people=2), pages={"/": served(views=5)})
        for change in ("first", "last_day", "earlier", "people", "other", "since_days"):
            p, body, _ = self.build()
            t = next(x for x in body["todos"] if x["id"] == "server-errors")
            r = t["recheck"]
            if change == "first":           # the window moved back to the mark: every day since
                r["first"] = (MARK + timedelta(days=1)).isoformat()
            elif change == "last_day":
                r["still"][0][2] = (ANCHOR - timedelta(days=1)).isoformat()
            elif change == "earlier":
                r["earlier"] = 0
            elif change == "other":
                r["other"] = 5
            elif change == "since_days":
                r["since_days"] += 1
            else:
                r["figures"]["people"] += 1
            held = audit_todos.check_todos(p.history.db, SITE, body["todos"], p.live_dir, p.anchor.isoformat())
            self.assertEqual(list(held), ["server-errors"], change)


class ErrorsWindowOldMark(unittest.TestCase):
    """A mark older than the page's days (data_files.DAYS): the main count sees only those days,
    and so does the second count; an error before them is neither still failing nor earlier."""

    def test_a_mark_older_than_the_page_is_judged_on_the_same_days_by_both_counts(self):
        from skald.data_files import DAYS
        f = Fixture()
        try:
            f.sitemap(["/"])
            mark = ANCHOR - timedelta(days=DAYS + 20)
            for i in range(0, DAYS + 21):
                f.day(mark + timedelta(days=i), pages={"/": served(views=5)})
            f.day(mark + timedelta(days=5), counts=errs("/ancient/", 3, bots=3), pages={"/": served(views=5)})
            f.day(ANCHOR, counts=errs("/recent/", 2, people=2), pages={"/": served(views=5)})
            db = f.accounts()
            todo_marks.mark(db, SITE, "server-errors", "done", mark.isoformat())
            db.close()
            body = todos.build(f.page(NOW))
            self.assertEqual(body["withheld"], [])
            r = next(t for t in body["todos"] if t["id"] == "server-errors")["recheck"]
            self.assertEqual((r["since_days"], r["earlier"], r["still_total"]), (DAYS, 0, 1))
        finally:
            f.close()


class NotFoundWindow(unittest.TestCase):
    """Old pages, .md copies and sitemaps: one ask weeks after the fix no longer fails it."""

    def setUp(self):
        self.f = Fixture()
        self.f.sitemap(["/", "/pricing/", "/guides/", "/guides/setup/"])
        page = {"/": served(views=5), "/guides/setup/": served(views=3)}
        # Before the fix: what raised the three to-dos.
        self.f.day(MARK - timedelta(days=1), [nf("/old-a/", 6), nf("/old-b/", 5), nf("/guides/setup.md", 6, "ai_asked"),
                                              nf("/sitemap_index.xml", 4, "search_engines")], dict(page))
        for i in range(1, 13):
            self.f.day(MARK + timedelta(days=i), [], dict(page))
        # Long before the last 7 days: each asked once more; then only /old-b/ and the sitemap lately.
        self.f.day(MARK + timedelta(days=2), [nf("/old-a/", 1), nf("/guides/setup.md", 2, "ai_asked"),
                                              nf("/sitemap_index.xml", 1, "search_engines")], dict(page))
        self.f.day(ANCHOR - timedelta(days=1), [nf("/old-b/", 2)], dict(page))
        self.f.day(ANCHOR, [nf("/sitemap_index.xml", 3, "ai_asked"), nf("/old-b/", 1, "bots")], dict(page))
        db = self.f.accounts()
        for item in ("lost-pages", "ai-markdown", "sitemap"):
            todo_marks.mark(db, SITE, item, "done", MARK.isoformat())
        db.close()

    def tearDown(self):
        self.f.close()

    def build(self):
        p = self.f.page(NOW)
        body = todos.build(p)
        return p, body, {t["id"]: t for t in body["todos"]}

    def test_the_last_days_decide_each_kind(self):
        _, body, got = self.build()
        self.assertEqual(body["withheld"], [])
        lost, md, sm = (got[k]["recheck"] for k in ("lost-pages", "ai-markdown", "sitemap"))
        for r in (lost, md, sm):
            self.assertEqual((r["days"], r["since_days"]), (7, 12))
        # /old-a/ was asked for once, 10 days ago: earlier, not still failing. A bot's ask is no ask.
        self.assertEqual((lost["still"], lost["still_total"], lost["earlier"]),
                         ([["/old-b/", 2, (ANCHOR - timedelta(days=1)).isoformat()]], 1, 1))
        self.assertEqual((lost["verdict"], lost["figures"]), ("not_yet", {"asked": 2}))
        self.assertEqual(lost["words"], "Not yet: 2 not-found answers in the last 7 days (your fix: 12 Oct).")
        # The .md copy: asked for only before the last 7 days: fixed.
        self.assertEqual((md["verdict"], md["still"], md["earlier"]), ("fixed", [], 1))
        self.assertEqual(md["words"], "Fixed: 0 not-found answers for .md in the last 7 days (your fix: 12 Oct).")
        self.assertEqual(got["ai-markdown"]["status"], "passed")
        # The sitemap: asked for today by AI: still missing, its last day today.
        self.assertEqual((sm["still"], sm["earlier"]), ([["/sitemap_index.xml", 3, ANCHOR.isoformat()]], 0))

    def test_the_second_count_withholds_a_last_day_or_earlier_it_does_not_find(self):
        for change in ("last_day", "earlier", "since_days"):
            p, body, _ = self.build()
            t = next(x for x in body["todos"] if x["id"] == "lost-pages")
            r = t["recheck"]
            if change == "last_day":
                r["still"][0][2] = ANCHOR.isoformat()
            elif change == "earlier":
                r["earlier"] = 0
            else:
                r["since_days"] -= 1
            held = audit_todos.check_todos(p.history.db, SITE, body["todos"], p.live_dir, p.anchor.isoformat())
            self.assertEqual(list(held), ["lost-pages"], change)


if __name__ == "__main__":
    unittest.main()
