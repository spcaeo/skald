"""SKALD-106: set-up is finished only once a real lead arrived. GET integrations
answers `leads` ({first}: the first real lead's time, or None), read from the
conversions store by store.first_lead: a finished lead action (contact, signup,
waitlist, trial, demo), never a test, never a form only started."""
from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from auth_support import A  # noqa: E402
import test_yourtools_routes as routes  # noqa: E402

from skald.conversions import store  # noqa: E402

T0 = datetime(2026, 10, 20, 11, 59, 53, tzinfo=timezone.utc)


def row(ref, site=A, action="contact", stage="completed", at=T0, **kw) -> dict:
    out = {"site": site, "action": action, "stage": stage, "at": store.stamp(at),
           "external_ref": ref, "tool": "lead", "received_at": store.stamp(at)}
    out.update(kw)
    return out


class FirstLead(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = store.connect(Path(self.tmp.name) / "conversions.sqlite")
        self.addCleanup(self.db.close)

    def test_only_a_real_finished_lead_counts(self):
        self.assertIsNone(store.first_lead(self.db, A))
        store.record_conversion(self.db, row("S-1", stage="started"))
        store.record_conversion(self.db, row("T-1", test=True))
        store.record_conversion(self.db, row("P-1", action="purchase", stage="paid"))
        store.record_conversion(self.db, row("O-1", site="other.example"))
        self.assertIsNone(store.first_lead(self.db, A), "started, test, a sale, another site")
        store.record_conversion(self.db, row("C-1"))
        self.assertEqual(store.first_lead(self.db, A), store.stamp(T0))


    def test_a_marketing_form_is_not_the_first_lead(self):
        """PR #149 review: a site whose only finished rows are marketing forms (a
        newsletter sign-up) has 0 on Leads, so its set-up is not finished either. The
        first real lead is the first row the Leads figure counts (SKALD-97)."""
        later = T0.replace(hour=13)
        store.record_conversion(self.db, row("N-1", label="newsletter"))
        self.assertEqual(store.first_lead(self.db, A), store.stamp(T0), "no labels set")
        self.assertIsNone(store.first_lead(self.db, A, frozenset({"newsletter"})))
        store.record_conversion(self.db, row("C-1", at=later))
        self.assertEqual(store.first_lead(self.db, A, frozenset({"newsletter"})),
                         store.stamp(later))

class Answer(routes.Tools):
    def get(self, path):
        return self.call("GET", f"/traffic/{A}/{path}", cookie=self.cookie)

    def test_integrations_answers_leads(self):
        got = self.get("integrations")
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(got.json["leads"], {"first": None})


if __name__ == "__main__":
    unittest.main()
