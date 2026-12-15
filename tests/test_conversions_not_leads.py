"""SKALD-97: a lead is a real lead. Two kinds of finished rows stay stored and
listed on Leads & sales › Leads, and are never counted as leads:

  marketing   a row whose label the site lists in `conversions.marketing_labels`
              (Settings › Leads & tools › Marketing forms: a guide download, a
              newsletter sign-up);
  tag_only    a script-tag finish no other tool confirmed (not paired, SKALD-95)
              while another tool did send that action in the TAG_ONLY_DAYS before
              it: the site's own server reports its forms, so a form only the
              page saw is not confirmed.

And the list holds two more kinds of row, never counted:

  dropped     a form started (the tag's `started`) with no finish of a lead action
              from the same visitor ID within DROP_OFF_SECONDS;
  outside     (a flag) a booking no page of the site saw: booked outside the site.

Every road agrees: the main road (store.repeat_finishes, conversions_data, the
Leads list) and the second counts (audit_conversions_figures.once through
check_file, audit_client_reports.recount_leads).
Addresses are RFC 5737; hosts example.com.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import io  # noqa: E402
from contextlib import redirect_stderr  # noqa: E402

from test_conversions_beacon import DAY, T, VID, VID2, Server, body  # noqa: E402
from test_conversions_paired import NOW, SITE, TODAY, UTC, iso  # noqa: E402
from conversions_support import SECRET, FakeHandler  # noqa: E402
from skald import conversions_data  # noqa: E402
from skald.conversions import secrets_store  # noqa: E402
from skald.conversions.hooks import Receiver  # noqa: E402

from skald import audit_client_reports, audit_conversions  # noqa: E402
from skald.conversions import (BEACON_TOOL, DROP_OFF_SECONDS,  # noqa: E402
                                      TAG_ONLY_DAYS, not_leads, store)
from skald.conversions.adapters import adapter  # noqa: E402
from skald.people import leadlist  # noqa: E402

DAY_S = 86400


class Labels(unittest.TestCase):
    def test_the_setting_read_as_labels(self):
        self.assertEqual(not_leads.labels({}), frozenset())
        got = not_leads.labels({"conversions": {"marketing_labels": [
            " Deliver ", "invoice-lead", "", None, 3, "not a label!"]}})
        self.assertEqual(got, frozenset({"deliver", "invoice-lead"}))
        self.assertEqual(not_leads.labels({"conversions": {"marketing_labels": "deliver"}}),
                         frozenset({"deliver"}), "one label as text")


class Setting(unittest.TestCase):
    """Settings › Leads & tools › Marketing forms saves conversions.marketing_labels."""

    def test_saved_as_labels(self):
        from skald import settings_store
        key = settings_store.SCHEMA["conversions.marketing_labels"]
        self.assertEqual(key.config, ("conversions", "marketing_labels"))
        self.assertEqual(not_leads.clean("Deliver\ninvoice-lead, deliver"),
                         ["deliver", "invoice-lead"])
        self.assertEqual(not_leads.clean([]), [])
        for bad in (["not a label!"], "x" * 41, 7, ["ok"] * 0 + [None]):
            with self.assertRaises(ValueError):
                not_leads.clean(bad)
        with self.assertRaises(ValueError):
            not_leads.clean([f"l{i}" for i in range(not_leads.MAX_LABELS + 1)])


class NotLeads(Server):
    """test_conversions_paired.Paired's set-up, without its tests."""

    def setUp(self):
        super().setUp()
        quiet = redirect_stderr(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        self.config["hooks"] = {"per_minute": 600, "burst": 100}
        self.config["conversions"]["identity"] = "anonymous"
        path = secrets_store.path_for(self.config, self.folder)
        secrets_store.put(path, secrets_store.key(SITE, "lead"), SECRET)
        self.rx = Receiver(self.config, self.folder, clock=lambda: self.now)

    def tag_form(self):
        """The page: the form opened a minute before T, sent at T."""
        self.now = T - 60
        self.assertEqual(self.post(body(e="form_start", p="/contact/")), 204)
        self.now = T
        self.assertEqual(self.post(body(e="form_submit", p="/contact/")), 204)

    def blob(self):
        return conversions_data.blob(self.config, self.folder, SITE, UTC, TODAY, NOW)

    def leads(self, got) -> dict:
        day = next(d for d in got["days"] if d["day"] == DAY.isoformat())
        return {a: n for a, per in (day.get("stages") or {}).items()
                if a in got["lead_actions"]
                for s, n in per.items() if s in got["finished"] and n}

    def hook(self, at: int, action="contact", vid=VID, ref="L-1", label=None):
        payload = {"external_ref": ref, "action": action, "stage": "completed",
                   "at": iso(at), **({"vid": vid} if vid else {}),
                   **({"label": label} if label else {})}
        import json
        raw = json.dumps(payload).encode()
        path = f"/traffic-hooks/{SITE}/lead"
        headers = {"Host": "www.example.com", "X-Forwarded-Proto": "https",
                   **adapter("lead").sign(raw, SECRET, self.now, "POST",
                                          "https://www.example.com" + path)}
        status, answer = self.rx.http(FakeHandler(path, raw, headers))
        self.assertEqual((status, answer["recorded"]), (200, 1), answer)

    def marketing(self, *labels):
        self.config["conversions"]["marketing_labels"] = list(labels)

    def check(self, leads: dict, listed: int):
        """Every road gives `leads`; the Leads list has `listed` rows."""
        got = self.blob()
        self.assertEqual(got["withheld"], {}, "the second counts agree")
        self.assertEqual(audit_conversions.findings(self.config, self.folder, SITE, UTC, DAY,
                                                    DAY, today=self.today(), refresh=False), {},
                         "store and spools agree: every row is stored")
        self.assertEqual(self.leads(got), leads)
        self.assertEqual(audit_client_reports.recount_leads(
            self.db_path, SITE, UTC, DAY, DAY,
            marketing=not_leads.labels(self.config)), leads)
        rows = leadlist.rows(self.config, self.folder, SITE, DAY, DAY, False)["rows"]
        self.assertEqual(len(rows), listed, rows)
        return rows

    def today(self):
        return TODAY

    # ---------------------------------------------------------- marketing

    def test_a_marketing_label_is_listed_never_counted(self):
        self.marketing("deliver")
        self.now = T
        self.hook(T, vid=None, ref="L-1", label="deliver")
        self.hook(T + 10, vid=None, ref="L-2", label="demo_call")
        rows = self.check({"contact": 1}, 2)
        by = {r["label"]: r for r in rows}
        self.assertEqual(by["deliver"]["left_out"], "marketing")
        self.assertIsNone(by["demo_call"]["left_out"])

    def test_a_row_with_no_label_counts_with_the_setting_on(self):
        """a client site's copy, 11 Dec: the SQL left out every booking (no label):
        NULL IN (...) is not false."""
        self.marketing("deliver")
        self.now = T
        self.hook(T, action="demo", vid=None, ref="B-1")
        self.hook(T + 10, vid=None, ref="L-2", label="deliver")
        self.check({"demo": 1}, 2)

    def test_a_label_saved_from_the_page_reaches_the_list(self):
        """Local check, 11 Dec: saved on Settings › Leads & tools (an accounts.sqlite row,
        not config.yml), the figure left the row out but the list still showed it."""
        from skald import settings_store
        from skald.accounts import db as accounts
        db = accounts.connect(self.folder / "accounts.sqlite")
        try:
            settings_store.put(db, f"site:{SITE}", "conversions.marketing_labels", ["deliver"],
                               "owner@example.com")
        finally:
            db.close()
        self.now = T
        self.hook(T, vid=None, ref="L-1", label="deliver")
        rows = leadlist.rows(self.config, self.folder, SITE, DAY, DAY, False)["rows"]
        self.assertEqual([r["left_out"] for r in rows], ["marketing"])

    def test_without_the_setting_every_label_counts(self):
        self.now = T
        self.hook(T, vid=None, ref="L-1", label="deliver")
        rows = self.check({"contact": 1}, 1)
        self.assertIsNone(rows[0]["left_out"])

    # ----------------------------------------------------------- tag only

    def test_a_tag_form_no_server_confirmed_is_tag_only(self):
        """The server reported a form 3 days before; this one only the page saw."""
        self.now = T - 3 * DAY_S
        self.hook(T - 3 * DAY_S, vid=VID2, ref="L-old")
        self.tag_form()
        rows = self.check({}, 1)
        self.assertEqual((rows[0]["tool"], rows[0]["left_out"]), (BEACON_TOOL, "tag_only"))

    def test_at_the_edge_of_the_days_it_is_still_tag_only(self):
        self.now = T - TAG_ONLY_DAYS * DAY_S
        self.hook(T - TAG_ONLY_DAYS * DAY_S, vid=VID2, ref="L-old")
        self.tag_form()
        self.check({}, 1)

    def test_a_server_silent_longer_than_the_days_leaves_it_a_lead(self):
        self.now = T - TAG_ONLY_DAYS * DAY_S - 1
        self.hook(T - TAG_ONLY_DAYS * DAY_S - 1, vid=VID2, ref="L-old")
        self.tag_form()
        rows = self.check({"contact": 1}, 1)
        self.assertIsNone(rows[0]["left_out"])

    def test_a_site_with_no_server_counts_the_tag(self):
        self.tag_form()
        rows = self.check({"contact": 1}, 1)
        self.assertIsNone(rows[0]["left_out"])

    def test_another_action_from_the_server_does_not_count(self):
        self.now = T - DAY_S
        self.hook(T - DAY_S, action="signup", vid=VID2, ref="S-1")
        self.tag_form()
        self.check({"contact": 1}, 1)

    def test_a_paired_tag_form_stays_a_step(self):
        self.now = T - DAY_S
        self.hook(T - DAY_S, vid=VID2, ref="L-old")
        self.tag_form()
        self.now = T + 1
        self.hook(T + 1, ref="L-new")
        rows = self.check({"contact": 1}, 1)
        self.assertEqual((rows[0]["tool"], rows[0]["left_out"]), ("lead", None))

    def test_the_reasons(self):
        self.marketing("deliver")
        self.now = T - DAY_S
        self.hook(T - DAY_S, vid=VID2, ref="L-old", label="deliver")
        self.hook(T - DAY_S + 10, vid=None, ref="L-plain")
        self.tag_form()
        db = store.connect(self.db_path)
        try:
            got = not_leads.left_out(db, SITE, frozenset({"deliver"}))
            kinds = sorted(got.values())
            self.assertEqual(kinds, ["marketing", "tag_only"])
            self.assertTrue(set(got) <= store.repeat_finishes(db, SITE, marketing={"deliver"}))
            self.assertFalse(set(got) & store.repeat_finishes(db, SITE, paired=False))
        finally:
            db.close()

    def test_a_paired_tag_form_of_a_test_lead_stays_a_step(self):
        """PR #150 review: marking the server's lead as test marks its own tool and ref;
        the page's twin of the same send then counted as a lead of its own."""
        self.tag_form()
        self.now = T + 1
        self.hook(T + 1, ref="L-new")
        db = store.connect(self.db_path)
        try:
            lead = db.execute("SELECT id FROM conversions WHERE tool = 'lead'").fetchone()[0]
            store.mark_test(db, SITE, [lead])
        finally:
            db.close()
        rows = self.check({}, 1)
        self.assertEqual((rows[0]["tool"], rows[0]["left_out"]), ("lead", "test"))
        self.assertIn(BEACON_TOOL, {s["tool"] for s in rows[0]["steps"]},
                      "the page's steps stay the test lead's steps")

    # ------------------------------------------------- dropped and outside

    def test_a_form_started_and_not_sent_is_listed_as_dropped(self):
        self.now = T
        self.assertEqual(self.post(body(e="form_start", p="/contact/")), 204)
        rows = self.check({}, 1)
        self.assertEqual((rows[0]["stage"], rows[0]["left_out"]), ("started", "dropped"))
        self.assertIn("page", rows[0], "the page it was started on, when a page view says")

    def test_clarity_tag_only_for_owners_and_admins(self):
        self.now = T
        self.assertEqual(self.post(body(e="form_start", p="/contact/")), 204)
        open_rows = leadlist.rows(self.config, self.folder, SITE, DAY, DAY, False)["rows"]
        self.assertIsNone(open_rows[0]["clarity_vid"])
        mine = leadlist.rows(self.config, self.folder, SITE, DAY, DAY, False, private=True)["rows"]
        self.assertEqual(mine[0]["clarity_vid"], VID)

    def test_a_form_sent_in_time_is_no_drop(self):
        self.tag_form()
        self.check({"contact": 1}, 1)

    def test_a_server_lead_in_time_is_no_drop(self):
        self.now = T
        self.assertEqual(self.post(body(e="form_start", p="/contact/")), 204)
        self.now = T + DROP_OFF_SECONDS
        self.hook(T + DROP_OFF_SECONDS)
        rows = self.check({"contact": 1}, 1)
        self.assertEqual(rows[0]["tool"], "lead")

    def test_a_send_after_the_window_leaves_the_drop(self):
        self.now = T
        self.assertEqual(self.post(body(e="form_start", p="/contact/")), 204)
        self.now = T + DROP_OFF_SECONDS + 1
        self.hook(T + DROP_OFF_SECONDS + 1)
        rows = self.check({"contact": 1}, 2)
        self.assertEqual(sorted(str(r["left_out"]) for r in rows), ["None", "dropped"])

    def test_started_forms_are_capped_like_the_leads(self):
        """PR #150 review: the script tag is public, so fake starts can pile up. The
        started rows stop at LIMIT, the newest kept, and the answer says so."""
        from unittest import mock
        self.now = T
        self.assertEqual(self.post(body(e="form_start", p="/contact/")), 204)
        self.now = T + 10
        self.assertEqual(self.post(body(e="form_start", p="/contact/", v=VID2)), 204)
        got = leadlist.rows(self.config, self.folder, SITE, DAY, DAY, False, private=True)
        self.assertEqual((len(got["rows"]), got["truncated"]), (2, False))
        with mock.patch.object(leadlist, "LIMIT", 1):
            got = leadlist.rows(self.config, self.folder, SITE, DAY, DAY, False, private=True)
        self.assertEqual((len(got["rows"]), got["truncated"]), (1, True))
        self.assertEqual(got["rows"][0]["clarity_vid"], VID2, "the newest kept")

    def test_each_started_form_has_its_own_pages(self):
        self.now = T - 120
        self.assertEqual(self.post(body(e="page_view", p="/pricing/", id=None)), 204)
        self.assertEqual(self.post(body(e="page_view", p="/about/", id=None, v=VID2)), 204)
        self.now = T
        self.assertEqual(self.post(body(e="form_start", p="/contact/")), 204)
        self.assertEqual(self.post(body(e="form_start", p="/contact/", v=VID2)), 204)
        rows = leadlist.rows(self.config, self.folder, SITE, DAY, DAY, False, private=True)["rows"]
        got = {r["clarity_vid"]: (r["page"], [j["path"] for j in r["journey"]]) for r in rows}
        self.assertEqual(got, {VID: ("/pricing/", ["/pricing/"]),
                               VID2: ("/about/", ["/about/"])})

    def test_a_booking_no_page_saw_is_outside(self):
        self.now = T
        self.hook(T, action="demo", vid=None, ref="B-1")
        rows = self.check({"demo": 1}, 1)
        self.assertTrue(rows[0]["outside"])

    def test_a_booking_the_page_saw_is_not_outside(self):
        self.now = T - 5
        self.assertEqual(self.post(body(e="calendly_booked", p="/demo/")), 204)
        self.now = T
        self.hook(T, action="demo", ref="B-1")
        rows = self.check({"demo": 1}, 1)
        self.assertFalse(rows[0]["outside"])


@unittest.skipUnless(__import__("shutil").which("node"), "node is not installed")
class Page(unittest.TestCase):
    def test_the_kinds_on_the_leads_page(self):
        import subprocess
        script = Path(__file__).resolve().parent / "js" / "leads-kinds.mjs"
        got = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
        self.assertIn("leads-kinds: all passed", got.stdout, got.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
