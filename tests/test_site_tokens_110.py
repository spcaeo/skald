"""SKALD-110 Part A: a site's AI assistants and Tokens & links list only the
tokens for that site, the organisation-wide ones apart; a member limited to
some sites never sees, nor revokes, a token for a site they cannot see; the
same on Settings > Organisations (keys). Over real HTTP, sessions mode.
Addresses are example.com; no real secret anywhere."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from auth_support import A, PW, Server  # noqa: E402

from skald import accounts  # noqa: E402
from skald.accounts import apitokens  # noqa: E402

A2 = "alpha-two.example"
LIM = "limited@example.com"


class Case(Server):
    def seed(self):
        super().seed()
        data = self.out / A2 / "data"
        data.mkdir(parents=True)
        (data / "overview.json").write_text(json.dumps({"name": "overview", "site": A2}))
        db = self.db()
        try:
            accounts.assign_site(db, A2, self.alpha["id"], "cli")
            user = accounts.create_user(db, LIM, "Limited", PW)
            accounts.add_member(db, self.alpha["id"], user["id"], "admin", "cli", sites=[A])
            self.uids[LIM] = user["id"]
            make = lambda name, sites, scopes=("read",): apitokens.create(  # noqa: E731
                db, self.alpha["id"], name, sites, scopes=list(scopes)).split("_")[1]
            self.t = {"a": make("only A", [A]), "a2": make("only A2", [A2]),
                      "both": make("A and A2", [A, A2], ("read", "mcp")),
                      "org": make("whole org", None, ("mcp", "add_sites"))}
        finally:
            db.close()

    def tokens(self, email, site=A):
        cookie, _ = self.session(email)
        return self.call("GET", f"/traffic/{site}/tokens", cookie=cookie)

    def revoke(self, email, key, site=A):
        cookie, csrf = self.session(email)
        return self.post(f"/traffic/{site}/tokens/revoke", {"id": self.t[key]}, cookie, csrf)

    def ids(self, rows):
        back = {v: k for k, v in self.t.items()}
        return sorted(back[r["id"]] for r in rows)


class SitePage(Case):
    def test_an_owner_sees_this_sites_tokens_and_the_whole_orgs_apart(self):
        got = self.tokens("owner@example.com").json
        self.assertEqual(self.ids(got["tokens"]), ["a", "both"])
        self.assertEqual(self.ids(got["org_tokens"]), ["org"])
        self.assertEqual(got["elsewhere"], 1)
        self.assertNotIn("org_id", got["tokens"][0])
        got = self.tokens("owner@example.com", A2).json
        self.assertEqual(self.ids(got["tokens"]), ["a2", "both"])  # a token for two: on both

    def test_a_limited_admin_sees_only_tokens_wholly_within_their_sites(self):
        got = self.tokens(LIM)
        self.assertEqual(got.status, 200)
        self.assertEqual(self.ids(got.json["tokens"]), ["a"])
        self.assertEqual(got.json["org_tokens"], [])
        self.assertEqual(got.json["elsewhere"], 0)
        for name in ("only A2", "A and A2", "whole org", A2):
            self.assertNotIn(name, got.raw.decode())

    def test_a_limited_admin_cannot_revoke_what_they_cannot_see(self):
        for key in ("a2", "both", "org"):
            got = self.revoke(LIM, key)
            self.assertEqual(got.status, 403, key)
        db = self.db()
        try:
            live = {t["id"] for t in apitokens.listing(db, self.alpha["id"])
                    if not t["revoked_at"]}
        finally:
            db.close()
        self.assertEqual(live, set(self.t.values()))
        self.assertEqual(self.revoke(LIM, "a").status, 200)

    def test_an_owner_revokes_any_and_a_viewer_nothing(self):
        self.assertEqual(self.tokens("viewer@example.com").status, 403)
        self.assertEqual(self.revoke("viewer@example.com", "a").status, 403)
        self.assertEqual(self.revoke("owner@example.com", "a2").status, 200)
        self.assertEqual(self.revoke("admin@example.com", "org").status, 200)

    def test_a_new_tokens_answer_still_carries_its_entry(self):
        cookie, csrf = self.session(LIM)
        got = self.post(f"/traffic/{A}/tokens/create", {"name": "Mine", "sites": [A]},
                        cookie, csrf)
        self.assertEqual((got.status, got.json["name"], got.json["sites"]), (200, "Mine", [A]))


class MoreCases(Case):
    def install_admin(self, email):
        db = self.db()
        try:
            accounts.set_install_admin(db, self.uids[email], True, "cli")
        finally:
            db.close()

    def test_an_install_admin_sees_and_revokes_all_even_when_a_limited_member(self):
        self.install_admin(LIM)
        got = self.tokens(LIM).json
        self.assertEqual((self.ids(got["tokens"]), self.ids(got["org_tokens"]), got["elsewhere"]),
                         (["a", "both"], ["org"], 1))
        self.assertEqual(self.revoke(LIM, "a2").status, 200)

    def test_a_limited_admins_count_of_the_others_and_a_full_token_id(self):
        db = self.db()
        try:
            accounts.users.set_site_access(db, self.alpha["id"], self.uids[LIM], [A, A2], "cli")
            full = apitokens.create(db, self.alpha["id"], "full id", [A2], scopes=["read"])
        finally:
            db.close()
        got = self.tokens(LIM).json
        self.assertEqual((self.ids(got["tokens"]), got["org_tokens"], got["elsewhere"]),
                         (["a", "both"], [], 2))           # only A2 and "full id" elsewhere
        db = self.db()
        try:
            accounts.users.set_site_access(db, self.alpha["id"], self.uids[LIM], [A], "cli")
        finally:
            db.close()
        cookie, csrf = self.session(LIM)
        got = self.post(f"/traffic/{A}/tokens/revoke", {"id": full}, cookie, csrf)
        self.assertEqual(got.status, 403)                  # the whole token given: same rule
        # Another id: the same in capitals, or (an id of digits only, 2% of them) one more letter.
        other = self.t["a2"].upper() if self.t["a2"].upper() != self.t["a2"] else self.t["a2"] + "z"
        self.assertEqual(self.post(f"/traffic/{A}/tokens/revoke", {"id": other},
                                   cookie, csrf).status, 404)
        self.assertEqual(self.revoke("owner@example.com", "a2").status, 200)
        self.assertEqual(self.revoke(LIM, "a2").status, 403)   # revoked: still not theirs

    def test_a_token_whose_only_site_left_is_counted_nowhere(self):
        db = self.db()
        try:
            db.execute("UPDATE tokens SET sites = ? WHERE id = ?",
                       (json.dumps(["gone.example"]), self.t["a2"]))
            db.commit()
        finally:
            db.close()
        got = self.tokens("owner@example.com").json
        self.assertEqual(got["elsewhere"], 0)

    def test_the_audit_log_hides_other_sites_tokens_from_a_limited_admin(self):
        for email, path in (("owner@example.com", "audit"), (LIM, "audit")):
            cookie, _ = self.session(email)
            got = self.call("GET", f"/traffic/{A}/{path}", cookie=cookie)
            names = [e["detail"] for e in got.json["entries"] if e["action"] == "token.create"]
            if email == LIM:
                self.assertEqual(len(names), 1, names)
                self.assertNotIn("only A2", got.raw.decode())
                self.assertNotIn("whole org", got.raw.decode())
            else:
                self.assertEqual(len(names), 4)
        cookie, _ = self.session(LIM)
        got = self.call("GET", f"/traffic/{A}/orgs/auditlog?org={self.alpha['id']}",
                        cookie=cookie)
        self.assertNotIn("only A2", got.raw.decode())


class Arrived(Case):
    def test_the_test_button_answers_only_for_a_token_the_reader_sees(self):
        for email, key, code in ((LIM, "a2", 400), (LIM, "a", 200),
                                 ("owner@example.com", "a2", 200)):
            cookie, csrf = self.session(email)
            got = self.post(f"/traffic/{A}/sites/arrived",
                            {"site": A, "what": f"token:{self.t[key]}"}, cookie, csrf)
            self.assertEqual(got.status, code, (email, key))


class OrgPage(Case):
    def show(self, email):
        cookie, _ = self.session(email)
        return self.call("GET", f"/traffic/{A}/orgs/show?org={self.alpha['id']}",
                         cookie=cookie).json

    def test_keys_are_only_those_the_reader_may_see(self):
        self.assertEqual(self.ids(self.show("owner@example.com")["keys"]),
                         ["a", "a2", "both", "org"])
        self.assertEqual(self.ids(self.show(LIM)["keys"]), ["a"])

    def test_a_limited_admin_cannot_revoke_another_sites_key(self):
        cookie, csrf = self.session(LIM)
        for key, code in (("a2", 403), ("org", 403), ("a", 200)):
            got = self.post(f"/traffic/{A}/orgs/token-revoke",
                            {"org": self.alpha["id"], "id": self.t[key]}, cookie, csrf)
            self.assertEqual(got.status, code, key)


class Rule(unittest.TestCase):
    def test_seen_by(self):
        site = {"sites": ["a.example"]}
        two = {"sites": ["a.example", "b.example"]}
        org = {"sites": None}
        for entry in (site, two, org):
            self.assertTrue(apitokens.seen_by(entry, None))       # every site: all of them
        self.assertTrue(apitokens.seen_by(site, {"a.example"}))
        self.assertFalse(apitokens.seen_by(two, {"a.example"}))
        self.assertFalse(apitokens.seen_by(org, {"a.example", "b.example"}))
        self.assertFalse(apitokens.seen_by(site, set()))
        self.assertTrue(apitokens.covers(two, "b.example"))
        self.assertFalse(apitokens.covers(org, "a.example"))     # the org's own section


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Page(unittest.TestCase):
    def test_the_page_groups_this_sites_the_orgs_and_the_others(self):
        js = Path(__file__).resolve().parent / "js" / "site-tokens-110.mjs"
        done = subprocess.run(["node", str(js)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("site-tokens-110: all passed", done.stdout)


if __name__ == "__main__":
    unittest.main()
