"""SKALD-110 Part B: one overview of every site (orgs/allsites/tokens, setup,
countries). Who sees what: owners every site of their organisations; admins
only their own sites, a token only when all its sites are theirs; viewers no
tokens, but set-up and countries of their own sites; an install admin every
organisation. Over real HTTP, sessions mode. Addresses are example.com; no
real secret anywhere."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest.mock
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from auth_support import A, B, PW, Server  # noqa: E402

from skald import accounts, allsites_api  # noqa: E402
from skald.accounts import apitokens  # noqa: E402

A2 = "alpha-two.example"
LIM = "limited@example.com"          # admin of A only
VLIM = "vlimited@example.com"        # viewer of A2 only


def days(anchor_day: int, states_and_countries):
    """breakdowns.json days ending on 2026-10-<anchor_day>, newest last."""
    out = []
    for i, (state, by) in enumerate(states_and_countries):
        day = f"2026-10-{anchor_day - len(states_and_countries) + 1 + i:02d}"
        entry = {"day": day, "state": state}
        if by is not None:
            entry["readers_by"] = {"country": by}
        out.append(entry)
    return out


class Case(Server):
    def seed(self):
        super().seed()
        data = self.out / A2 / "data"
        data.mkdir(parents=True)
        (data / "overview.json").write_text(json.dumps({"name": "overview", "site": A2}))
        # A: 3 days to 10 Oct, one withheld; A2: 2 verified days and today's live part.
        self.write(A, days(10, [("ok", {"US": 5, "IN": 2}), ("partial", {"US": 99}),
                                ("ok", {"US": 1, "GB": 4})]), today=None)
        self.write(A2, days(10, [("ok", {"IN": 3}), ("ok", {"IN": 1, "DE": 2})]),
                   today={"day": "2026-10-11", "state": "ok",
                          "readers_by": {"country": {"FR": 7}}})
        db = self.db()
        try:
            accounts.assign_site(db, A2, self.alpha["id"], "cli")
            lim = accounts.create_user(db, LIM, "Limited", PW)
            accounts.add_member(db, self.alpha["id"], lim["id"], "admin", "cli", sites=[A])
            vlim = accounts.create_user(db, VLIM, "Viewer two", PW)
            accounts.add_member(db, self.alpha["id"], vlim["id"], "viewer", "cli", sites=[A2])
            self.uids.update({LIM: lim["id"], VLIM: vlim["id"]})
            make = lambda org, name, sites, scopes=("read",): apitokens.create(  # noqa: E731
                db, org, name, sites, scopes=list(scopes)).split("_")[1]
            a = self.alpha["id"]
            self.t = {"a": make(a, "only A", [A]), "a2": make(a, "only A2", [A2]),
                      "both": make(a, "A and A2", [A, A2], ("read", "mcp")),
                      "org": make(a, "whole org", None, ("mcp", "add_sites")),
                      "b": make(self.beta["id"], "only B", [B], ("ingest",))}
        finally:
            db.close()

    def write(self, site, day_list, today, live_day="2026-10-11"):
        data = self.out / site / "data"
        (data / "app.json").write_text(json.dumps({"anchor": "2026-10-10", "today": "2026-10-11",
                                                   "days": []}))
        (data / "app_today.json").write_text(json.dumps(
            {"live": {"day": live_day, "state": "ok"}}))
        (data / "breakdowns.json").write_text(json.dumps({"days": day_list, "today": today}))

    def page(self, email):
        """A site page the reader can open: the routes are reached through one."""
        return {"bob@example.com": B, VLIM: A2}.get(email, A)

    def session(self, email="owner@example.com"):
        got = self.login(email)
        self.assertEqual(got.status, 200, got.json)
        me = self.call("GET", f"/traffic/{self.page(email)}/me", cookie=got.cookie)
        return got.cookie, me.json["csrf"]

    def get(self, email, part, query=""):
        cookie, _ = self.session(email)
        return self.call("GET", f"/traffic/{self.page(email)}/orgs/allsites/{part}{query}",
                         cookie=cookie)

    def ids(self, rows):
        back = {v: k for k, v in self.t.items()}
        return sorted(back[r["id"]] for r in rows)

    def tokens_of(self, email):
        got = self.get(email, "tokens")
        self.assertEqual(got.status, 200, got.json)
        return {o["name"]: ({s["site"]: self.ids(s["tokens"]) for s in o["sites"]},
                            self.ids(o["whole"])) for o in got.json["orgs"]}, got


class Tokens(Case):
    def test_an_owner_and_an_admin_of_every_site_see_every_site_and_the_whole_orgs(self):
        want = {"Alpha": ({A: ["a", "both"], A2: ["a2", "both"]}, ["org"])}
        for email in ("owner@example.com", "admin@example.com"):
            got, answer = self.tokens_of(email)
            self.assertEqual(got, want, email)
            self.assertNotIn("org_id", answer.raw.decode())
            self.assertNotIn("only B", answer.raw.decode())

    def test_a_limited_admin_sees_only_their_sites_and_tokens_wholly_theirs(self):
        got, answer = self.tokens_of(LIM)
        self.assertEqual(got, {"Alpha": ({A: ["a"]}, [])})
        for name in (A2, "only A2", "A and A2", "whole org"):
            self.assertNotIn(name, answer.raw.decode())

    def test_a_viewer_gets_no_tokens(self):
        for email in ("viewer@example.com", VLIM):
            self.assertEqual(self.get(email, "tokens").status, 403, email)

    def test_another_organisations_owner_sees_only_theirs(self):
        got, _ = self.tokens_of("bob@example.com")
        self.assertEqual(got, {"Beta": ({B: ["b"]}, [])})

    def test_an_install_admin_sees_every_organisation(self):
        db = self.db()
        try:
            accounts.set_install_admin(db, self.uids["viewer@example.com"], True, "cli")
        finally:
            db.close()
        got, _ = self.tokens_of("viewer@example.com")
        self.assertEqual(set(got), {"Alpha", "Beta"})
        self.assertEqual(got["Alpha"][1], ["org"])

    def test_a_revoked_token_is_left_out_and_revoke_keeps_part_as_rule(self):
        db = self.db()
        try:
            apitokens.revoke(db, self.alpha["id"], self.t["a"], "cli")
        finally:
            db.close()
        got, _ = self.tokens_of("owner@example.com")
        self.assertEqual(got["Alpha"][0][A], ["both"])
        cookie, csrf = self.session(LIM)
        refused = self.post(f"/traffic/{A}/orgs/token-revoke",
                            {"org": self.alpha["id"], "id": self.t["both"]}, cookie, csrf)
        self.assertEqual(refused.status, 403)

    def test_who_made_a_token_is_an_email_for_a_member_and_cli_stays(self):
        db = self.db()
        try:
            mine = apitokens.create(db, self.alpha["id"], "made by the owner", [A],
                                    actor=self.uids["owner@example.com"]).split("_")[1]
        finally:
            db.close()
        got = self.get("owner@example.com", "tokens").json
        rows = {t["id"]: t for s in got["orgs"][0]["sites"] for t in s["tokens"]}
        self.assertEqual(rows[mine]["created_by"], "owner@example.com")
        self.assertEqual(rows[self.t["a"]]["created_by"], "cli")

    def test_the_routes_are_reads_only(self):
        cookie, csrf = self.session()
        got = self.post(f"/traffic/{A}/orgs/allsites/tokens", {}, cookie, csrf)
        self.assertEqual(got.status, 405)


class SetUp(Case):
    def test_every_member_gets_the_lines_of_the_sites_they_see(self):
        both = sorted([A, A2])
        for email, sites in (("owner@example.com", both), ("viewer@example.com", both),
                             (LIM, [A]), (VLIM, [A2])):
            got = self.get(email, "setup")
            self.assertEqual(got.status, 200, email)
            (org,) = got.json["orgs"]
            self.assertEqual([s["site"] for s in org["sites"]], sites, email)
            for s in org["sites"]:
                self.assertIn("done", s)
                self.assertIsInstance(s["tools"], list)
                lines = s["lines"]
                self.assertTrue(lines is None or all(
                    set(x) == {"id", "title", "state", "says", "optional"} for x in lines))

    def test_a_viewer_gets_states_not_the_lines_words(self):
        with unittest.mock.patch("skald.setup_items.items", return_value=[
                {"id": "lead", "title": "Lead hook tested", "state": "todo",
                 "says": "Calendly: the last try failed. Bad key.", "optional": True}]):
            seen = {e: self.get(e, "setup").json["orgs"][0]["sites"][0]["lines"][0]["says"]
                    for e in ("owner@example.com", "viewer@example.com")}
        self.assertEqual(seen, {"owner@example.com": "Calendly: the last try failed. Bad key.",
                                "viewer@example.com": ""})

    def test_a_line_never_reads_done_when_the_site_could_not_be_read(self):
        with unittest.mock.patch("skald.setup_items.answers", side_effect=OSError("x")):
            got = self.get("owner@example.com", "setup").json
        for s in got["orgs"][0]["sites"]:
            self.assertEqual((s["done"], s["lines"], s["tools"]), (False, None, None))


class Countries(Case):
    def test_seven_days_sum_only_verified_days_and_name_the_rest(self):
        got = self.get("owner@example.com", "countries", "?range=7d")
        self.assertEqual(got.status, 200)
        sites = {s["site"]: s for s in got.json["orgs"][0]["sites"]}
        a = sites[A]
        self.assertEqual(a["countries"], {"US": 6, "IN": 2, "GB": 4})   # never the partial 99
        self.assertEqual((a["days"], a["verified"], a["withheld"], a["missing"]), (7, 2, 1, 4))
        self.assertEqual(sites[A2]["countries"], {"IN": 4, "DE": 2})

    def test_today_reads_the_live_part_and_no_verified_day_is_none_not_zero(self):
        got = self.get("owner@example.com", "countries", "?range=today").json
        sites = {s["site"]: s for s in got["orgs"][0]["sites"]}
        self.assertEqual(sites[A2]["countries"], {"FR": 7})
        self.assertIsNone(sites[A]["countries"])
        self.assertEqual(sites[A]["missing"], 1)

    def test_a_limited_viewer_sees_only_their_site(self):
        got = self.get(VLIM, "countries", "?range=7d")
        self.assertEqual(got.status, 200)
        self.assertEqual([s["site"] for s in got.json["orgs"][0]["sites"]], [A2])
        self.assertNotIn(A + '"', got.raw.decode().replace(A2, ""))

    def test_a_live_count_that_is_not_todays_is_not_today(self):
        own = json.loads((self.out / A2 / "data" / "breakdowns.json").read_text())
        self.write(A2, own["days"], own["today"], live_day="2026-10-10")   # the live rounds stopped
        row = allsites_api.site_countries(self.out, A2, "today")
        self.assertEqual((row["countries"], row["missing"]), (None, 1))

    def test_a_verified_day_with_no_visitor_is_verified_not_missing(self):
        self.write(A, days(10, [("ok", None)]), today=None)
        row = allsites_api.site_countries(self.out, A, "7d")
        self.assertEqual((row["verified"], row["missing"], row["countries"]), (1, 6, {}))

    def test_countries_first_then_the_all_sites_page_still_answers(self):
        # Review of 16 Dec: a shared file cache handed across_sites our own shorter read.
        self.assertEqual(self.get("owner@example.com", "countries", "?range=7d").status, 200)
        got = self.login("owner@example.com")
        page = self.call("GET", "/traffic/", cookie=got.cookie)
        self.assertEqual(page.status, 200)
        self.assertIn("Where visitors came from", page.raw.decode())

    def test_a_bad_range_is_refused(self):
        self.assertEqual(self.get("owner@example.com", "countries", "?range=5d").status, 400)

    def test_the_sum_matches_each_sites_own_days(self):
        for rng in ("today", "7d", "30d", "90d"):
            row = allsites_api.site_countries(self.out, A2, rng)
            own = json.loads((self.out / A2 / "data" / "breakdowns.json").read_text())
            want: dict = {}
            picked = ([own["today"]] if rng == "today" else own["days"])
            for d in picked:
                for k, v in d["readers_by"]["country"].items():
                    want[k] = want.get(k, 0) + v
            self.assertEqual(row["countries"], want, rng)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Page(unittest.TestCase):
    def test_the_tabs_in_the_page(self):
        js = Path(__file__).resolve().parent / "js" / "allsites-110.mjs"
        done = subprocess.run(["node", str(js)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("allsites-110: all passed", done.stdout)


if __name__ == "__main__":
    unittest.main()


class Picker(Case):
    def setUp(self):
        super().setUp()
        # The live run has installed this code's app (webapp.installed): versioned addresses.
        from skald import webapp
        (self.out / webapp.SHARED).mkdir(parents=True, exist_ok=True)
        (self.out / webapp.SHARED / webapp.VERSION_FILE).write_text(webapp._version() + "\n")

    def picker(self, email):
        got = self.login(email)
        return self.call("GET", "/traffic/", cookie=got.cookie).raw.decode()

    def test_before_the_app_is_installed_the_addresses_carry_no_version(self):
        """SKALD-112: right after an upgrade the files in _app are still the old ones until
        the first live run. A versioned address then would be cached a year with the old
        text (nginx: ?v= is immutable), so the page names plain ones (no-cache) until then."""
        from skald import webapp
        marker = self.out / webapp.SHARED / webapp.VERSION_FILE
        marker.write_text("0ld0ld0ld0ld\n")
        page = self.picker("owner@example.com")
        self.assertIn('src="_app/js/allsites-page.js?v="', page)
        self.assertIn('href="_app/css/allsites.css?v="', page)
        self.assertNotRegex(page, r"_app/[\w/.-]+\?v=\w")
        marker.write_text(webapp._version() + "\n")
        page = self.picker("owner@example.com")
        self.assertIn(f'src="_app/js/allsites-page.js?v={webapp.versions()["js/allsites-page.js"]}"', page)

    def test_all_sites_has_the_tabs_and_reads_through_a_listed_site(self):
        page = self.picker("owner@example.com")
        self.assertIn("<h1>All sites</h1>", page)
        for tab in ("sites", "tokens", "setup", "countries"):
            self.assertIn(f'data-ovw-tab="{tab}"', page)
        self.assertEqual(re.findall(r'data-ovw-tab="(\w+)"', page), ["sites", "countries", "tokens", "setup"])
        self.assertIn('data-tokens="1"', page)
        self.assertIn('src="_app/js/allsites-page.js?v=', page)
        self.assertRegex(page, r'data-page="alpha(-two)?\.example/"')

    def test_the_countries_map_has_its_rules_on_the_page(self):
        """SKALD-112: the world map is Real time's (rt-map.js): the page loads its rules
        (realtime.css) and has the tooltip and the colours app.css gives the dashboard."""
        page = self.picker("owner@example.com")
        self.assertRegex(page, r'<link rel="stylesheet" href="_app/css/realtime\.css\?v=\w+"><link rel="stylesheet" href="_app/css/allsites\.css')
        self.assertIn(".tip{position:fixed;", page)
        for var in ("--g-people:#2a78d6", "--g-people:#3987e5", "--ease:", "--focus:#17212b"):
            self.assertIn(var, page)
        css = (Path(__file__).resolve().parents[1] / "skald/webapp/css/realtime.css").read_text()
        self.assertIn(':root[data-theme="dark"] {', css)       # the map follows the page's theme button
        js = (Path(__file__).resolve().parents[1] / "skald/webapp/js/tabs/rt-map.js").read_text()
        self.assertNotIn('from "./readers.js"', js)              # no dashboard module graph on this page

    def test_the_page_follows_the_dashboards_theme_and_signs_out(self):
        got = self.login("owner@example.com")
        page = self.call("GET", "/traffic/", cookie=got.cookie).raw.decode()
        # The theme picked in the dashboard's menu (localStorage, set on <html> by a
        # plain head script) wins over the system's, both ways.
        self.assertRegex(page, r'(?s)<head>.*<script src="_app/js/picker-theme\.js\?v=\w+"></script>.*</head>')
        self.assertIn(':root:not([data-theme="light"]){color-scheme:dark;', page)
        self.assertIn(':root[data-theme="dark"]{color-scheme:dark;', page)
        js = (Path(__file__).resolve().parents[1] / "skald/webapp/js/picker-theme.js").read_text()
        self.assertIn('localStorage.getItem("ti-theme")', js)
        self.assertIn('localStorage.setItem("ti-theme", t)', js)
        # The theme button beside the reader's menu, shown by the script.
        self.assertIn('<button type="button" id="pk-theme" class="pk-theme" hidden></button><details class="pk-menu">', page)
        # Sign out from the reader's menu: a plain form post to the helper's logout.
        self.assertIn('<form method="post" action="/traffic-auth/logout"><button type="submit">Sign out', page)
        self.assertIn('<span class="vh"> - account menu: Sign out</span></summary>', page)
        self.assertIn(".pk-menu{position:relative;min-width:0;", page)    # a long address is cut, not off screen
        out = self.call("POST", "/traffic-auth/logout", None, {"Sec-Fetch-Site": "same-origin"}, cookie=got.cookie)
        self.assertEqual(out.status, 303)
        self.assertTrue(out.header("Location").endswith("/traffic-auth/login"))
        self.assertNotIn("<h1>All sites</h1>", self.call("GET", "/traffic/", cookie=got.cookie).raw.decode())

    def test_a_viewer_gets_no_tokens_tab(self):
        page = self.picker(VLIM)
        self.assertNotIn('data-ovw-tab="tokens"', page)
        self.assertIn('data-tokens="0"', page)
        self.assertIn('data-page="alpha-two.example/"', page)
        self.assertIn('data-ovw-tab="countries"', page)


class Viewer(Case):
    """One person, admin of one organisation and viewer of another: tokens of the first only."""

    def test_me_says_whether_they_manage_any_organisation(self):
        db = self.db()
        try:
            accounts.add_member(db, self.beta["id"], self.uids["viewer@example.com"], "admin", "cli")
        finally:
            db.close()
        for email, want in (("viewer@example.com", True), (VLIM, False), (LIM, True)):
            cookie, _ = self.session(email)
            me = self.call("GET", f"/traffic/{self.page(email)}/me", cookie=cookie).json
            self.assertEqual(me["manages"], want, email)

    def test_tokens_only_where_staff(self):
        db = self.db()
        try:
            accounts.add_member(db, self.beta["id"], self.uids[LIM], "viewer", "cli")
        finally:
            db.close()
        got, _ = self.tokens_of(LIM)
        self.assertEqual(set(got), {"Alpha"})
        setup = self.get(LIM, "setup").json
        self.assertEqual({o["name"] for o in setup["orgs"]}, {"Alpha", "Beta"})
