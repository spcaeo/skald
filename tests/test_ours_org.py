"""An organisation's own internal addresses (SKALD-92), over real HTTP (sessions mode,
auth_support.Server: Alpha owns alpha.example, Beta owns beta.example).

An owner or admin of a site's organisation who is not an install admin adds,
pauses, edits and deletes internal addresses for their organisation. Such an
entry carries the organisation's id and applies to its sites only: the
classifier, the audit's own road and the chart markers leave it out on another
organisation's site. Install-wide entries (none: every site) stay an install
admin's; an organisation's admin sees the ones added on their sites, locked.
Viewers still see nothing. The limit and the duplicate check count per scope.

Addresses are RFC 5737; sites are example names.
"""
from __future__ import annotations

import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from auth_support import A, B, SAME, Server  # noqa: E402

from skald import accounts, audit_visits, helper_sessions, markers, ours_store  # noqa: E402
from skald.classify import Classifier  # noqa: E402

TA, TB = f"/traffic/{A}/", f"/traffic/{B}/"
OFFICE = "198.51.100.7"


def install_admin(case, email):
    db = case.db()
    try:
        accounts.set_install_admin(db, case.uids[email], True, "cli")
    finally:
        db.close()


class OrgEntries(Server):
    def entries(self):
        return ours_store.load(ours_store.path_of(self.config))

    def site_config(self, site):
        """A site's own config, as the runs build it: its name, the shared list
        and change log, and the install's accounts file."""
        return {"site": {"name": site}, "ours": dict(self.config["ours"]),
                "access": {"accounts": str(accounts.path_for(self.config, self.live))}}

    def ips(self, answer):
        return sorted(e["ip"] for e in answer.json["entries"])

    # ------------------------------------------------------------ who may add

    def test_an_owner_and_an_admin_add_for_their_organisation(self):
        for email, ip in (("owner@example.com", OFFICE), ("admin@example.com", "198.51.100.8")):
            cookie, csrf = self.session(email)
            got = self.call("GET", TA + "ours", headers=SAME, cookie=cookie)
            self.assertTrue(got.json["may_change"], email)
            self.assertEqual(got.json["add_scope"], "every site of Alpha")
            got = self.post(TA + "ours/add", {"ip": ip, "label": "Office"}, cookie, csrf)
            self.assertEqual(got.status, 200, got.json)
        alpha = str(self.alpha["id"])
        self.assertEqual([(e["ip"], e["org"], e["site"]) for e in self.entries()],
                         [(OFFICE, alpha, A), ("198.51.100.8", alpha, A)])
        # The change log names the organisation, last (markers scope by it).
        line = Path(self.config["ours"]["change_log"]).read_text().splitlines()[0].split("\t")
        self.assertEqual((line[1], line[6]), ("add", alpha))

    def test_a_viewer_still_cannot_see_or_add(self):
        cookie, csrf = self.session("viewer@example.com")
        self.assertEqual(self.call("GET", TA + "ours", headers=SAME, cookie=cookie).status, 403)
        got = self.post(TA + "ours/add", {"ip": OFFICE, "label": "x"}, cookie, csrf)
        self.assertEqual(got.status, 403)
        # audit, 8 Dec: a viewer was told only an install admin may change it
        self.assertEqual(got.json["error"], "admins only")
        self.assertEqual(self.entries(), [])

    def test_add_mine_is_scoped_too(self):
        cookie, csrf = self.session()
        got = self.post(TA + "ours/add-mine", {"label": "Laptop"}, cookie, csrf,
                        {"X-Real-IP": OFFICE})      # nginx's header; the test server is 127.0.0.1
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(self.entries()[0]["org"], str(self.alpha["id"]))

    # ------------------------------------------------------------ other organisations

    def test_another_organisation_neither_sees_nor_changes_it(self):
        cookie, csrf = self.session()
        self.post(TA + "ours/add", {"ip": OFFICE, "label": "Alpha office"}, cookie, csrf)
        bob, bcsrf = self.session("bob@example.com")
        self.assertEqual(self.ips(self.call("GET", TB + "ours", headers=SAME, cookie=bob)), [])
        for path, body in (("ours/pause", {"ip": OFFICE}), ("ours/remove", {"ip": OFFICE}),
                           ("ours/edit", {"ip": OFFICE, "label": "mine now"}),
                           ("ours/pause", {"ip": "Alpha office"}),         # by label
                           ("ours/pause", {"ip": OFFICE, "scope": str(self.alpha["id"])})):
            got = self.post(TB + path, body, bob, bcsrf)
            self.assertEqual(got.status, 400, path)
            self.assertEqual(got.json["error"], ours_store.NOT_YOURS, path)
        self.assertEqual([e["label"] for e in ours_store.live(self.entries())], ["Alpha office"])
        # Beta may list the same address for itself: another scope.
        got = self.post(TB + "ours/add", {"ip": OFFICE, "label": "Beta office"}, bob, bcsrf)
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(self.ips(self.call("GET", TB + "ours", headers=SAME, cookie=bob)), [OFFICE])

    def test_an_alpha_admin_cannot_use_a_beta_page(self):
        cookie, csrf = self.session()
        got = self.post(TB + "ours/add", {"ip": OFFICE, "label": "x"}, cookie, csrf)
        self.assertEqual(got.status, 403)
        self.assertEqual(self.entries(), [])

    # ------------------------------------------------------------ install-wide entries

    def test_install_wide_entries_are_locked_for_an_organisation_admin(self):
        install_admin(self, "bob@example.com")
        bob, bcsrf = self.session("bob@example.com")
        # An install admin adds for every site (no organisation), here on alpha's page...
        self.assertEqual(self.post(TB + "ours/add", {"ip": "203.0.113.9", "label": "Everywhere"},
                                   bob, bcsrf).status, 200)
        path = ours_store.path_of(self.config)
        data = json.loads(path.read_text())
        data["entries"][0]["site"] = A        # as if added on alpha's page
        path.write_text(json.dumps(data))
        self.assertNotIn("org", self.entries()[0])
        cookie, csrf = self.session()
        got = self.call("GET", TA + "ours", headers=SAME, cookie=cookie)
        row = got.json["entries"][0]
        self.assertEqual((row["ip"], row["editable"], row["scope"]), ("203.0.113.9", False, "install"))
        got = self.post(TA + "ours/pause", {"ip": "203.0.113.9"}, cookie, csrf)
        self.assertEqual(got.status, 400)
        self.assertEqual(got.json["error"], ours_store.NOT_YOURS)
        # Listing it again for the organisation is allowed: refusing would say it is
        # there, and the install-wide entry applies to its sites anyway.
        got = self.post(TA + "ours/add", {"ip": "203.0.113.9", "label": "again"}, cookie, csrf)
        self.assertEqual(got.status, 200, got.json)

    def test_nothing_hidden_shows_through_the_answers(self):
        """An org admin gets the same answer for a config.yml line, an install-wide entry
        added on another organisation's page, and an address listed nowhere (review of
        SKALD-92)."""
        self.config["ours"]["addresses"] = [{"ip": "192.0.2.50", "label": "HQ secret"}]
        install_admin(self, "bob@example.com")
        bob, bcsrf = self.session("bob@example.com")
        self.post(TB + "ours/add", {"ip": "203.0.113.20", "label": "Beta-added"}, bob, bcsrf)
        cookie, csrf = self.session()
        answers = {self.post(TA + "ours/remove", {"ip": key}, cookie, csrf).json["error"]
                   for key in ("192.0.2.50", "HQ secret", "203.0.113.20", "Beta-added",
                               "203.0.113.99", "nothing here")}
        self.assertEqual(answers, {ours_store.NOT_YOURS})
        for ip in ("192.0.2.50", "203.0.113.20"):
            got = self.post(TA + "ours/add", {"ip": ip, "label": "ours too"}, cookie, csrf)
            self.assertEqual(got.status, 200, got.json)

    def test_an_install_admin_sees_every_scope_by_name(self):
        cookie, csrf = self.session()
        self.post(TA + "ours/add", {"ip": OFFICE, "label": "Alpha office"}, cookie, csrf)
        install_admin(self, "bob@example.com")
        bob, bcsrf = self.session("bob@example.com")
        got = self.call("GET", TB + "ours", headers=SAME, cookie=bob)
        self.assertEqual([(e["ip"], e["scope"], e["scope_words"]) for e in got.json["entries"]],
                         [(OFFICE, "org", "Alpha's sites")])
        self.assertEqual(got.json["add_scope"], "every site of the install")
        # It can change the organisation's entry too.
        self.assertEqual(self.post(TB + "ours/pause", {"ip": OFFICE}, bob, bcsrf).status, 200)

    # ------------------------------------------------------------ counting

    def test_it_counts_as_ours_on_the_organisations_sites_only(self):
        cookie, csrf = self.session()
        self.post(TA + "ours/add", {"ip": OFFICE, "label": "Alpha office"}, cookie, csrf)
        later = datetime.now(timezone.utc) + timedelta(hours=1)
        on_a = Classifier.from_config(self.site_config(A))
        on_b = Classifier.from_config(self.site_config(B))
        self.assertEqual(on_a._ours_address(OFFICE, later), "Alpha office")
        self.assertEqual(on_b._ours_address(OFFICE, later), "")
        # The audit's own road agrees, on its own reading of the site's organisation.
        self.assertEqual([x[0] for x in audit_visits.page_added(self.site_config(A))], [OFFICE])
        self.assertEqual(audit_visits.page_added(self.site_config(B)), [])
        # The "our own traffic" box lists the rule on alpha only.
        from skald.config import ours_rules
        self.assertEqual([r["label"] for r in ours_rules(self.site_config(A))], ["Alpha office"])
        self.assertEqual(ours_rules(self.site_config(B)), [])

    def test_without_the_accounts_file_an_org_entry_applies_nowhere(self):
        cookie, csrf = self.session()
        self.post(TA + "ours/add", {"ip": OFFICE, "label": "Alpha office"}, cookie, csrf)
        lost = {**self.site_config(A), "access": {"accounts": str(self.live / "missing.sqlite")}}
        later = datetime.now(timezone.utc) + timedelta(hours=1)
        self.assertEqual(Classifier.from_config(lost)._ours_address(OFFICE, later), "")
        self.assertEqual(audit_visits.page_added(lost), [])

    def test_markers_show_an_organisations_change_on_its_sites_only(self):
        cookie, csrf = self.session()
        self.post(TA + "ours/add", {"ip": OFFICE, "label": "Alpha office"}, cookie, csrf)
        a = [m["label"] for m in markers._ours_changes(self.site_config(A))]
        self.assertEqual(a, ["internal address added: Alpha office"])
        self.assertEqual(markers._ours_changes(self.site_config(B)), [])

    # ------------------------------------------------------------ limit and duplicates

    def test_the_limit_counts_per_organisation(self):
        path = ours_store.path_of(self.config)
        beta = str(self.beta["id"])
        path.write_text(json.dumps({"entries": [
            {"ip": f"192.0.2.{i}", "label": f"b{i}", "added_at": "2026-10-01T00:00:00+00:00",
             "added_from": "page", "org": beta} for i in range(ours_store.LIMIT)]}))
        cookie, csrf = self.session()
        got = self.post(TA + "ours/add", {"ip": OFFICE, "label": "Alpha office"}, cookie, csrf)
        self.assertEqual(got.status, 200, got.json)     # Beta's full list is not Alpha's
        bob, bcsrf = self.session("bob@example.com")
        got = self.post(TB + "ours/add", {"ip": "198.51.100.99", "label": "one more"}, bob, bcsrf)
        self.assertEqual(got.status, 409)

    def test_an_organisation_cannot_list_an_address_twice(self):
        cookie, csrf = self.session()
        self.assertEqual(self.post(TA + "ours/add", {"ip": OFFICE, "label": "a"}, cookie,
                                   csrf).status, 200)
        got = self.post(TA + "ours/add", {"ip": OFFICE, "label": "b"}, cookie, csrf)
        self.assertEqual(got.status, 400)
        self.assertIn("already listed", got.json["error"])

    def test_an_install_admin_changes_each_of_two_same_addresses_by_its_row(self):
        """The same address for every site and for Alpha: the page names the row's scope,
        so each can be paused (review of SKALD-92: both used to be refused)."""
        cookie, csrf = self.session()
        self.post(TA + "ours/add", {"ip": OFFICE, "label": "Alpha office"}, cookie, csrf)
        install_admin(self, "bob@example.com")
        bob, bcsrf = self.session("bob@example.com")
        self.assertEqual(self.post(TB + "ours/add", {"ip": OFFICE, "label": "Everywhere"}, bob,
                                   bcsrf).status, 200)
        got = self.post(TB + "ours/pause", {"ip": OFFICE}, bob, bcsrf)        # no scope: ambiguous
        self.assertEqual(got.status, 400)
        self.assertIn("more than one scope", got.json["error"])
        got = self.post(TB + "ours/pause", {"ip": OFFICE, "scope": "install"}, bob, bcsrf)
        self.assertEqual(got.status, 200, got.json)
        got = self.post(TB + "ours/pause", {"ip": OFFICE, "scope": str(self.alpha["id"])}, bob, bcsrf)
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(sorted((e["label"], bool(ours_store.paused_since(e)))
                                for e in ours_store.live(self.entries())),
                         [("Alpha office", True), ("Everywhere", True)])

    def test_an_admin_limited_to_some_sites_gets_no_organisation_wide_power(self):
        db = self.db()
        try:
            accounts.assign_site(db, "alpha2.example", self.alpha["id"], "cli")
            db.execute("UPDATE members SET sites = ? WHERE user_id = ?",
                       (json.dumps([A]), self.uids["admin@example.com"]))
            db.commit()
        finally:
            db.close()
        owner, ocsrf = self.session()
        self.post(TA + "ours/add", {"ip": OFFICE, "label": "Alpha office"}, owner, ocsrf)
        cookie, csrf = self.session("admin@example.com")
        got = self.call("GET", TA + "ours", headers=SAME, cookie=cookie)
        self.assertFalse(got.json["may_change"])
        self.assertTrue(all(e["editable"] is False for e in got.json["entries"]), got.json)
        # audit, 8 Dec: the reason is theirs (some sites only), not "only an install admin"
        self.assertEqual(got.json["no_change_why"], helper_sessions.LIMITED_WORDS)
        for path, body in (("ours/add", {"ip": "198.51.100.8", "label": "x"}),
                           ("ours/pause", {"ip": OFFICE}), ("ours/remove", {"ip": OFFICE})):
            got = self.post(TA + path, body, cookie, csrf)
            self.assertEqual(got.status, 403, path)
            self.assertEqual(got.json["error"], helper_sessions.LIMITED_WORDS, path)
        self.assertEqual(len(ours_store.live(self.entries())), 1)

    def test_the_file_cannot_grow_without_end(self):
        path = ours_store.path_of(self.config)
        alpha = str(self.alpha["id"])
        path.write_text(json.dumps({"entries": [
            {"ip": "192.0.2.1", "label": "old", "added_at": "2026-10-01T00:00:00+00:00",
             "added_from": "page", "org": alpha, "removed_at": "2026-10-02T00:00:00+00:00"}
            for _ in range(ours_store.HISTORY_LIMIT)]}))
        cookie, csrf = self.session()
        got = self.post(TA + "ours/add", {"ip": OFFICE, "label": "one more"}, cookie, csrf)
        self.assertEqual(got.status, 409)
        self.assertIn("too many times", got.json["error"])

    def test_both_roads_read_a_numeric_org_alike(self):
        """A hand-edited "org": 1 (a number) is Alpha's on the main road and in the audit."""
        path = ours_store.path_of(self.config)
        path.write_text(json.dumps({"entries": [
            {"ip": OFFICE, "label": "typed by hand", "added_at": "2026-10-01T00:00:00+00:00",
             "added_from": "page", "org": int(self.alpha["id"])}]}))
        later = datetime.now(timezone.utc) + timedelta(hours=1)
        for site, want in ((A, "typed by hand"), (B, "")):
            self.assertEqual(Classifier.from_config(self.site_config(site))._ours_address(OFFICE, later),
                             want, site)
            self.assertEqual(bool(audit_visits.page_added(self.site_config(site))), bool(want), site)

    def test_edit_keeps_the_organisation(self):
        cookie, csrf = self.session()
        self.post(TA + "ours/add", {"ip": OFFICE, "label": "Office"}, cookie, csrf)
        got = self.post(TA + "ours/edit", {"ip": OFFICE, "new_ip": "198.51.100.0/24",
                                           "label": "Office range"}, cookie, csrf)
        self.assertEqual(got.status, 200, got.json)
        new = ours_store.live(self.entries())[0]
        self.assertEqual((new["ip"], new["org"]), ("198.51.100.0/24", str(self.alpha["id"])))


if __name__ == "__main__":
    unittest.main()
