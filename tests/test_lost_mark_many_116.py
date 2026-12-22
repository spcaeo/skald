"""SKALD-116: Site > Not found's Lost pages marks the addresses chosen in one go.

The "Fixed?" column and its button on each row gave way to a checkbox on each row and one
Mark fixed before Filter. It posts every address chosen at once to settings/todos:
{"items": ["path:/old/", ...], "state": "fixed"}. Pinned: owners and admins only, CSRF, all or
none (one item that is not a site path and nothing is written), at most todo_api.MANY_MOST
addresses, each mark its own audit row, the same address twice marked once, and a body longer
than one item's (many long addresses) still read.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auth_support import A  # noqa: E402
from ingest_support import TenantServer  # noqa: E402

from skald import todo_api  # noqa: E402


class MarkMany(TenantServer):
    def setUp(self):
        super().setUp()
        self.cookie, self.csrf = self.session("admin@example.com")

    def mark(self, items, state="fixed", cookie=None, csrf=None):
        return self.post(f"/traffic/{A}/settings/todos", {"items": items, "state": state},
                         cookie or self.cookie, csrf if csrf is not None else self.csrf)

    def marks(self):
        return self.call("GET", f"/traffic/{A}/settings/todos", cookie=self.cookie).json["marks"]

    def audit(self):
        db = self.db()
        try:
            return [r["target"] for r in db.execute("SELECT target FROM audit WHERE action = 'todo.marked'")]
        finally:
            db.close()

    def test_an_admin_marks_the_addresses_chosen(self):
        got = self.mark(["path:/old-pricing/", "path:/gone/", "path:/old-pricing/"])
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(got.json["marked"], 2, "the same address twice is marked once")
        self.assertEqual({k: v["state"] for k, v in got.json["marks"].items()},
                         {"path:/old-pricing/": "fixed", "path:/gone/": "fixed"})
        self.assertEqual(self.marks()["path:/gone/"]["state"], "fixed")
        self.assertEqual(sorted(self.audit()), ["path:/gone/", "path:/old-pricing/"], "one audit row each")

    def test_all_or_none(self):
        for items, state in ((["path:/a/", "lost-pages"], "fixed"),       # a to-do is no address
                             (["path:/a/", 7], "fixed"),
                             (["path:/a/"], "done"),                       # an address is marked fixed
                             ([], "fixed"),
                             ("path:/a/", "fixed"),                        # a list, please
                             ([f"path:/p{i}/" for i in range(todo_api.MANY_MOST + 1)], "fixed")):
            got = self.mark(items, state)
            self.assertEqual(got.status, 400, (items if isinstance(items, str) else items[:3], got.json))
        self.assertEqual(self.marks(), {}, "nothing written")
        self.assertEqual(self.audit(), [])

    def test_many_long_addresses_in_one_body(self):
        items = [f"path:/{'a' * 280}/{i}/" for i in range(todo_api.MANY_MOST)]   # ~58 KB of JSON
        got = self.mark(items)
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(got.json["marked"], todo_api.MANY_MOST)

    def test_only_owners_and_admins_and_csrf(self):
        cookie, csrf = self.session("viewer@example.com")
        self.assertEqual(self.mark(["path:/a/"], cookie=cookie, csrf=csrf).status, 403)
        self.assertEqual(self.mark(["path:/a/"], csrf="").status, 403)
        self.assertEqual(self.marks(), {})

    def test_ignored_and_put_back_in_one_go(self):
        self.assertEqual(self.mark(["path:/basket", "path:/typo-page/"], "ignored").status, 200)
        self.assertEqual({k: v["state"] for k, v in self.marks().items()},
                         {"path:/basket": "ignored", "path:/typo-page/": "ignored"})
        got = self.mark(["path:/basket"], "open")                   # put back
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(set(self.marks()), {"path:/typo-page/"})
        self.assertEqual(self.mark(["lost-pages"], "ignored").status, 400, "a to-do is never ignored")

    def test_one_item_still_marks_as_before(self):
        got = self.post(f"/traffic/{A}/settings/todos", {"item": "path:/one/", "state": "fixed"}, self.cookie, self.csrf)
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(self.marks()["path:/one/"]["state"], "fixed")


if __name__ == "__main__":
    unittest.main()
