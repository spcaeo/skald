"""A tool's known failure does not make every tools sync exit 1 (SKALD-84).

Seen on the live install from 28 Nov to 1 Dec 2026: the scheduler's `tools sync` (every 6
hours) ended with exit 1 on every run. Two site connections were refused by the tool itself
for one and two weeks: Web Analytics switched off in a project, and a property the robot
could not read. A new, real failure would have looked the same. Pinned here:

  * the scheduler's sync exits 1 for a failure until the same words have come back for
    KNOWN_AFTER_DAYS (3) days; then 0, with a STILL FAILING line, still asked every time
  * a different refusal, a good answer, or connecting the tool again starts afresh
  * a sync asked for one tool by hand still exits 1
  * a file from before the change (no same_error_since) waits the full 3 days
  * the mail is unchanged: one per run of failures
  * `tools status` says "known since"

Test data: example.com names; the fake tool (yourtools_support.Fake), no network.
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yourtools_support as ys  # noqa: E402

from skald.yourtools import conn, sync  # noqa: E402

SITE = "example.com"
NOW = datetime(2026, 11, 15, 14, 40, tzinfo=timezone.utc)
REFUSED = "Fake Tool said: Web Analytics is not enabled for this project."


class Known(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.config = {"site": {"name": SITE}, "history": {"db": str(self.folder / "h.sqlite")},
                       "mail": {"host": "smtp.example.com", "from": "skald@example.com",
                                "to": ["owner@example.com"], "security": "none"}}
        self.fake = ys.install()
        self.addCleanup(ys.remove)
        self.mails = []
        sync.connect(self.config, self.folder, SITE, "fake", {"account": "acme"}, "cli",
                     key=ys.KEY)

    def sync(self, now, scheduler=True, tools=None):
        out = []
        job = sync.Job(self.config, SITE, self.folder, now, out.append, out.append,
                       send=lambda msg, cfg: self.mails.append(msg), due_only=scheduler,
                       known_not_counted=scheduler)
        return sync.run(job, tools), " ".join(out)

    def part(self):
        return conn.load(self.folder, SITE)["fake"]

    def test_the_same_refusal_for_three_days_is_known(self):
        self.fake.fail = REFUSED
        codes = [self.sync(NOW + timedelta(hours=6 * i))[0] for i in range(12)]   # 0 h .. 66 h
        self.assertEqual(codes, [1] * 12, "under three days: still counted")
        code, out = self.sync(NOW + timedelta(days=3))
        self.assertEqual(code, 0)
        self.assertIn("Fake Tool example.com: STILL FAILING since 2026-11-15 with the same refusal "
                      "(known; not counted in the exit code): " + REFUSED, out)
        self.assertNotIn("FAILED", out)
        self.assertEqual(self.sync(NOW + timedelta(days=9))[0], 0, "still known a week on")
        self.assertEqual(len(self.fake.asked), 14, "asked every time, never paused")
        part = self.part()
        self.assertIs(part["ok"], False)
        self.assertEqual(conn.status(part, True, NOW + timedelta(days=9))["words"],
                         "Not answering", "the page still shows it failing")
        self.assertEqual(len(self.mails), 1, "one mail per run of failures, as before")

    def test_a_different_refusal_starts_afresh(self):
        self.fake.fail = REFUSED
        self.sync(NOW)
        self.assertEqual(self.sync(NOW + timedelta(days=3))[0], 0)
        began = self.part()["error_since"]
        self.fake.fail = "Fake Tool refused the token: it may have been deleted."
        code, out = self.sync(NOW + timedelta(days=4))
        self.assertEqual(code, 1, "a new refusal is news")
        self.assertIn("FAILED: Fake Tool refused the token", out)
        self.assertEqual(self.part()["error_since"], began, "the run of failures goes on")
        self.assertEqual(self.part()["same_error_since"][:10], "2026-11-19", "these words")
        self.assertEqual(self.sync(NOW + timedelta(days=6, hours=23))[0], 1)
        self.assertEqual(self.sync(NOW + timedelta(days=7))[0], 0)

    def test_a_good_answer_starts_afresh(self):
        self.fake.fail = REFUSED
        self.sync(NOW)
        self.assertEqual(self.sync(NOW + timedelta(days=3))[0], 0)
        self.fake.fail = None
        self.assertEqual(self.sync(NOW + timedelta(days=3, hours=6))[0], 0)
        self.assertIsNone(self.part()["same_error_since"])
        self.fake.fail = REFUSED
        self.assertEqual(self.sync(NOW + timedelta(days=4))[0], 1, "failing again is news")
        self.assertEqual(len(self.mails), 2, "and mailed again, as before")

    def test_connecting_again_starts_afresh(self):
        self.fake.fail = REFUSED
        self.sync(NOW)
        self.assertEqual(self.sync(NOW + timedelta(days=3))[0], 0)
        sync.connect(self.config, self.folder, SITE, "fake", {"account": "acme"}, "cli",
                     key=ys.KEY, replace=True)
        self.assertEqual(self.sync(NOW + timedelta(days=3, hours=6))[0], 1,
                         "a refusal after a new connection counts")

    def test_one_tool_asked_by_hand_still_exits_1(self):
        self.fake.fail = REFUSED
        self.sync(NOW)
        code, out = self.sync(NOW + timedelta(days=5), scheduler=False, tools=["fake"])
        self.assertEqual(code, 1)
        self.assertIn("FAILED: " + REFUSED, out)

    def test_a_file_from_before_waits_three_days(self):
        # The live state on 1 Dec: failing since 15 Nov, no same_error_since yet.
        conn.update(self.folder, SITE, "fake", ok=False, error=REFUSED,
                    error_since="2026-11-15T14:40:00+00:00", last_try="2026-12-01T08:10:00+00:00",
                    error_mailed="2026-11-17T08:10:00+00:00")
        self.fake.fail = REFUSED
        later = datetime(2026, 12, 2, 8, 10, tzinfo=timezone.utc)
        self.assertEqual(self.sync(later)[0], 1, "no time for these words yet: counted")
        self.assertEqual(self.part()["same_error_since"], "2026-12-02T08:10:00+00:00")
        self.assertEqual(self.sync(later + timedelta(days=3))[0], 0)
        self.assertEqual(self.mails, [], "already mailed on 17 Nov: no new mail")

    def test_known_since(self):
        self.assertIsNone(sync.known_since(None, NOW))
        self.assertIsNone(sync.known_since({"ok": True, "same_error_since": "2026-11-01"}, NOW))
        self.assertIsNone(sync.known_since({"ok": False, "on": True}, NOW), "no time: not known")
        self.assertIsNone(sync.known_since({"ok": False, "same_error_since": "not a time"}, NOW))
        old = {"ok": False, "on": True, "same_error_since": "2026-11-12T14:40:00+00:00"}
        got = sync.known_since(old, NOW)
        self.assertEqual(got, datetime(2026, 11, 12, 14, 40, tzinfo=timezone.utc))
        self.assertIsNone(sync.known_since({**old, "same_error_since": "2026-11-12T14:41:00+00:00"},
                                           NOW))
        self.assertIsNone(sync.known_since({**old, "on": False}, NOW), "paused: never asked")

    def test_a_failure_on_skalds_side_never_becomes_known(self):
        # No answer at all (code 0), and an answer Skald cannot read: always counted.
        with mock.patch.object(self.fake, "fetch",
                               side_effect=sync.Unreachable("Could not reach Fake Tool: timed out.", 0)):
            codes = [self.sync(NOW + timedelta(days=d))[0] for d in (0, 3, 9)]
        self.assertEqual(codes, [1, 1, 1])
        self.assertIsNone(self.part()["same_error_since"])
        self.fake.body = {"total": {"visits": "many"}, "rows": []}
        codes = [self.sync(NOW + timedelta(days=d))[0] for d in (10, 13, 20)]
        self.assertEqual(codes, [1, 1, 1], "Skald's own bug keeps asking for attention")

    def test_a_long_refusal_still_matches_itself(self):
        self.fake.fail = "Fake Tool said: " + "x" * 900
        self.sync(NOW)
        self.assertEqual(self.sync(NOW + timedelta(days=3))[0], 0, "cut to 600 both times")

    def test_sync_now_keeps_the_count(self):
        self.fake.fail = REFUSED
        self.sync(NOW)
        self.assertEqual(self.sync(NOW + timedelta(days=1), scheduler=False, tools=["fake"])[0], 1)
        self.assertEqual(self.part()["same_error_since"], "2026-11-15T14:40:00+00:00")
        self.assertEqual(self.sync(NOW + timedelta(days=3))[0], 0)

    def test_a_new_failure_beside_a_known_one_exits_1(self):
        class Other(ys.Fake):
            id, name = "other", "Other Tool"
        other = Other()
        from skald import yourtools
        yourtools.register(other)
        self.addCleanup(yourtools.unregister, "other")
        sync.connect(self.config, self.folder, SITE, "other", {"account": "acme"}, "cli",
                     key=ys.OTHER)
        self.fake.fail = REFUSED
        self.sync(NOW)
        self.assertEqual(self.sync(NOW + timedelta(days=3))[0], 0, "only the known one fails")
        other.fail = "Other Tool refused the token: it may have been deleted."
        code, out = self.sync(NOW + timedelta(days=3, hours=6))
        self.assertEqual(code, 1, "something newly broke")
        self.assertIn("Fake Tool example.com: STILL FAILING", out)
        self.assertIn("Other Tool example.com: FAILED", out)

    def test_status_says_known(self):
        from skald import cli
        self.fake.fail = REFUSED
        self.sync(datetime.now(timezone.utc) - timedelta(days=4))
        cfg = self.folder / "config.yml"
        cfg.write_text(json.dumps(self.config))
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("")), redirect_stdout(out):
            code = cli.main(["--config", str(cfg), "tools", "status"])
        self.assertEqual(code, 0)
        self.assertIn("(the same refusal; not counted in the scheduler's exit code)", out.getvalue())
        self.assertIn("; known since ", out.getvalue())
        sync.pause(self.folder, SITE, "fake")
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("")), redirect_stdout(out):
            cli.main(["--config", str(cfg), "tools", "status"])
        self.assertNotIn("known since", out.getvalue(), "paused: not asked, so not known")


if __name__ == "__main__":
    unittest.main()
