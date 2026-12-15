"""SKALD-95: one form sent, seen by the page's script tag and by the site's server
(or a booking tool), is one lead.

The tag's finished row and another tool's finished row of the same visitor ID and
action within conversions.PAIR_SECONDS are one lead: the other tool's row (with the
name and email) counts, the tag's is one of its steps. Without a visitor ID, further
apart, or for another action, they stay two. Every road agrees: the main road
(store.repeat_finishes, conversions_data, the Leads list), the second counts
(audit_conversions_figures.once through check_file, audit_client_reports) and the
store's check against the spools (findings), which still sees both rows.
Addresses are RFC 5737; hosts example.com.
"""
from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stderr
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversions_support import SECRET, FakeHandler  # noqa: E402
from test_conversions_beacon import DAY, T, VID, Server, body  # noqa: E402

from skald import audit_client_reports, audit_conversions, conversions_data  # noqa: E402
from skald.conversions import (BEACON_TOOL, PAIR_SECONDS, secrets_store,  # noqa: E402
                                      store)
from skald.conversions.adapters import adapter  # noqa: E402
from skald.conversions.hooks import Receiver  # noqa: E402
from skald.people import leadlist  # noqa: E402

UTC = timezone.utc
SITE = "example.com"
TODAY = DAY + timedelta(days=1)
NOW = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)


def iso(t: int) -> str:
    return datetime.fromtimestamp(t, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Paired(Server):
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

    def hook(self, at: int, action="contact", vid=VID, ref="L-1"):
        """The site's server sends the lead `at` (its own time)."""
        payload = {"external_ref": ref, "action": action, "stage": "completed",
                   "at": iso(at), **({"vid": vid} if vid else {})}
        raw = json.dumps(payload).encode()
        path = f"/traffic-hooks/{SITE}/lead"
        headers = {"Host": "www.example.com", "X-Forwarded-Proto": "https",
                   **adapter("lead").sign(raw, SECRET, self.now, "POST",
                                          "https://www.example.com" + path)}
        status, answer = self.rx.http(FakeHandler(path, raw, headers))
        self.assertEqual((status, answer["recorded"]), (200, 1), answer)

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

    def check(self, leads: dict, listed: int):
        """Every road gives `leads`; the Leads list has `listed` rows."""
        got = self.blob()
        self.assertEqual(got["withheld"], {}, "the second counts agree")
        self.assertEqual(audit_conversions.findings(self.config, self.folder, SITE, UTC, DAY,
                                                    DAY, today=TODAY, refresh=False), {},
                         "store and spools agree: both rows are stored")
        self.assertEqual(self.leads(got), leads)
        self.assertEqual(audit_client_reports.recount_leads(self.db_path, SITE, UTC, DAY, DAY),
                         leads)
        rows = leadlist.rows(self.config, self.folder, SITE, DAY, DAY, False)["rows"]
        self.assertEqual(len(rows), listed)
        return rows

    def test_one_form_two_roads_is_one_lead(self):
        self.tag_form()
        self.now = T + 1
        self.hook(T + 1)
        rows = self.check({"contact": 1}, 1)
        self.assertEqual(rows[0]["tool"], "lead")
        self.assertEqual([(s["tool"], s["stage"]) for s in rows[0]["steps"]],
                         [(BEACON_TOOL, "started"), (BEACON_TOOL, "completed"),
                          ("lead", "completed")], "the page's steps are the lead's")
        db = store.connect(self.db_path)
        try:
            tag = db.execute("SELECT id FROM conversions WHERE tool = ? AND stage = 'completed'",
                             (BEACON_TOOL,)).fetchone()[0]
            self.assertIn(tag, store.repeat_finishes(db, SITE))
            self.assertNotIn(tag, store.repeat_finishes(db, SITE, paired=False))
            self.assertEqual(store.abandoned(db, SITE, iso(T - 3600), iso(T + 3600),
                                             now=iso(T + 2 * 86400)), [],
                             "the server's lead finishes the page's start")
        finally:
            db.close()

    def test_the_server_first_is_one_lead_too(self):
        self.now = T - 2
        self.hook(T - 2)
        self.tag_form()
        self.check({"contact": 1}, 1)

    def test_at_the_edge_of_the_window(self):
        self.tag_form()
        self.now = T + PAIR_SECONDS
        self.hook(T + PAIR_SECONDS)
        self.check({"contact": 1}, 1)

    def test_further_apart_is_two(self):
        self.tag_form()
        self.now = T + PAIR_SECONDS + 1
        self.hook(T + PAIR_SECONDS + 1)
        rows = self.check({"contact": 2}, 2)
        server = next(r for r in rows if r["tool"] == "lead")
        self.assertEqual([(s["tool"], s["stage"]) for s in server["steps"]],
                         [(BEACON_TOOL, "started"), ("lead", "completed")],
                         "a finish of its own is never a step of another lead")

    def test_without_a_visitor_id_is_two(self):
        self.tag_form()
        self.now = T + 1
        self.hook(T + 1, vid=None)
        self.check({"contact": 2}, 2)

    def test_another_visitor_is_two(self):
        self.tag_form()
        self.now = T + 1
        self.hook(T + 1, vid="skv_" + "Z" * 22)
        self.check({"contact": 2}, 2)

    def test_a_form_then_a_booking_is_two(self):
        """A demo request form sent, then a meeting booked: two actions, two leads."""
        self.now = T
        self.assertEqual(self.post(body(e="calendly_booked", p="/demo/")), 204)
        self.now = T + 1
        self.hook(T + 1, action="contact")
        self.check({"contact": 1, "demo": 1}, 2)

    def test_the_reports_audit_keeps_the_shared_names(self):
        self.assertEqual(audit_client_reports.BEACON, BEACON_TOOL)
        self.assertEqual(audit_client_reports.PAIR, PAIR_SECONDS)


if __name__ == "__main__":
    unittest.main()
