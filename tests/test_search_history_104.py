"""SKALD-104: the Search Console history download (`search-console sync
--backfill-months`) stopped for good when the history file was busy: one
"database is locked" in days.write ended the process, the state kept
"running" (9 of 70 weeks) and the card said "Syncing the history" forever.

Now a busy file is waited for and the week tried again; a download that
still stops is recorded as failed with its reason; the next sync (or "Resume")
fetches only the weeks not stored yet; a download left "running" by a process
that died is taken as stopped. Fake Google on 127.0.0.1 (search_support.py)."""
from __future__ import annotations

import sqlite3
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_search_sync import NEWEST, NOW, Base  # noqa: E402

from skald.search import days, state, sync  # noqa: E402

LOCKED = sqlite3.OperationalError("database is locked")


def flaky(fail_on: set, real=days.write):
    """days.write that raises "database is locked" on the given call numbers."""
    calls = {"n": 0}

    def write(*args, **kw):
        calls["n"] += 1
        if calls["n"] in fail_on:
            raise LOCKED
        return real(*args, **kw)
    return write


class HistoryDownload(Base):
    def asked_ranges(self, since=0):
        return [(c[2]["startDate"], c[2]["endDate"]) for c in self.engines.calls[since:]
                if c[1].endswith("/query") and c[2].get("aggregationType") == "byPage"]

    def test_a_busy_file_is_waited_for_and_the_week_tried_again(self):
        with mock.patch.object(days, "write", flaky({3})):
            code = sync.run(self.job(), "google", backfill_months=3)
        self.assertEqual(code, 0, self.said)
        back = self.state()["backfill"]
        self.assertEqual((back["state"], back["done"], back["of"]), ("done", 14, 14))
        self.assertIn(sync.LOCKED_WAIT, self.sleeps, "waited before trying again")
        got, _ = self.stored()
        self.assertEqual(min(got), "2026-08-01")

    def test_a_file_that_stays_busy_is_recorded_as_failed(self):
        always = set(range(3, 3 + sync.LOCKED_TRIES))
        with mock.patch.object(days, "write", flaky(always)):
            code = sync.run(self.job(), "google", backfill_months=3)
        self.assertEqual(code, 1)
        s = self.state()
        back = s["backfill"]
        self.assertEqual(back["state"], "failed")
        self.assertEqual(back["done"], 2, "two weeks were stored before it stopped")
        self.assertIn("locked", back["error"])
        self.assertIsNotNone(back["finished_at"])
        self.assertIn("locked", s["error"])

    def test_the_next_sync_resumes_with_the_weeks_not_stored(self):
        always = set(range(3, 3 + sync.LOCKED_TRIES))
        with mock.patch.object(days, "write", flaky(always)):
            sync.run(self.job(), "google", backfill_months=3)
        before, _ = self.stored()
        oldest = min(before)
        since = len(self.engines.calls)
        self.assertEqual(sync.run(self.job(NOW + timedelta(hours=6)), "google"), 0, self.said)
        back = self.state()["backfill"]
        self.assertEqual(back["state"], "done", back)
        self.assertEqual(back["done"], back["of"])
        got, _ = self.stored()
        self.assertEqual(min(got), "2026-08-01", "the rest of the history came")
        older = [r for r in self.asked_ranges(since) if r[1] < oldest]
        self.assertTrue(older, "the weeks before the stored ones were asked")
        self.assertFalse([r for r in self.asked_ranges(since)
                          if oldest <= r[0] and r[1] < (NEWEST - timedelta(days=4)).isoformat()],
                         "the weeks already stored were not asked again")

    def test_a_download_left_running_by_a_dead_process_resumes(self):
        # The live state on 11 Dec: "running", 9 of 70, finished_at null, since 15 Nov.
        sync.run(self.job(), "google")                      # 28 recent days stored
        state.update(self.folder, "alpha.example", "google", backfill={
            "state": "running", "months": 3, "done": 4, "of": 14, "started_at": "2026-10-10T00:00:00+00:00",
            "finished_at": None, "error": None})
        self.assertEqual(sync.run(self.job(NOW + timedelta(hours=6)), "google"), 0, self.said)
        back = self.state()["backfill"]
        self.assertEqual(back["state"], "done", back)
        got, _ = self.stored()
        self.assertEqual(min(got), "2026-08-01")

    def test_resume_stops_after_its_tries_until_asked(self):
        always = set(range(1, 1000))
        with mock.patch.object(days, "write", flaky(always)):
            sync.run(self.job(), "google", backfill_months=3)
            for i in range(sync.RESUME_TRIES):
                sync.run(self.job(NOW + timedelta(hours=6 * (i + 1))), "google")
        back = self.state()["backfill"]
        self.assertEqual(back["state"], "failed")
        self.assertEqual(back["tries"], sync.RESUME_TRIES)
        since = len(self.engines.calls)
        # Tries used up: a plain sync leaves the history alone and only fetches recent days.
        self.assertEqual(sync.run(self.job(NOW + timedelta(days=3)), "google"), 0, self.said)
        self.assertEqual(self.state()["backfill"]["state"], "failed")
        self.assertTrue(all(r[0] >= (NEWEST - timedelta(days=sync.FIRST_DAYS)).isoformat()
                            for r in self.asked_ranges(since)))
        # "Resume" on the card asks for it: it runs again whatever the tries.
        self.assertEqual(sync.run(self.job(NOW + timedelta(days=3, hours=1)), "google",
                                  resume=True), 0, self.said)
        self.assertEqual(self.state()["backfill"]["state"], "done")

    def test_a_resume_that_fails_before_its_first_week_still_counts(self):
        """Review of PR #149: `tries` was raised only once the resume reached its first
        state write, after the key, newest() and the plan. A resume that failed in
        google_client (a revoked key) kept the old tries, so every 6-hourly sync resumed
        for ever and the card never offered Resume. Every resume counts now."""
        from skald import connect_check
        always = set(range(3, 3 + sync.LOCKED_TRIES))
        with mock.patch.object(days, "write", flaky(always)):
            sync.run(self.job(), "google", backfill_months=3)
        self.assertEqual(self.state()["backfill"]["state"], "failed")
        revoked = sync.http.Failed(401, "the key was revoked")
        with mock.patch.object(sync, "google_client", side_effect=revoked):
            for i in range(sync.RESUME_TRIES):
                self.assertEqual(sync.run(self.job(NOW + timedelta(hours=6 * (i + 1))),
                                          "google"), 1)
                self.assertEqual(self.state()["backfill"]["tries"], i + 1)
        back = self.state()["backfill"]
        self.assertEqual((back["state"], back["tries"]), ("failed", sync.RESUME_TRIES))
        self.assertIn("revoked", back["error"])
        said = connect_check.search_words({"connected": True, "status": self.state(),
                                           "summary": {"days": 1}})
        self.assertIn("Press Resume", said["fix"] or "", said)
        # A 4th scheduled sync (the key fixed) does not resume by itself.
        since = len(self.engines.calls)
        self.assertEqual(sync.run(self.job(NOW + timedelta(days=2)), "google"), 0, self.said)
        back = self.state()["backfill"]
        self.assertEqual((back["state"], back["tries"]), ("failed", sync.RESUME_TRIES))
        self.assertTrue(all(r[0] >= (NEWEST - timedelta(days=sync.FIRST_DAYS)).isoformat()
                            for r in self.asked_ranges(since)))
        # Resume pressed while another sync holds the lock: kept, not lost.
        with state.lock(self.folder, "alpha.example"):
            self.assertEqual(sync.run(self.job(NOW + timedelta(days=2, hours=1)), "google",
                                      resume=True), 3)
        self.assertTrue(self.state().get("resume_asked"))
        self.assertTrue(any("Resume kept" in str(x) for x in self.said), self.said)
        self.assertEqual(sync.run(self.job(NOW + timedelta(days=2, hours=7)), "google"), 0,
                         self.said)
        self.assertEqual(self.state()["backfill"]["state"], "done")
        self.assertIsNone(self.state().get("resume_asked"))

    def test_a_resume_with_no_recent_data_still_counts(self):
        """The same for a resume that ends early: Search Console has no recent day."""
        always = set(range(3, 3 + sync.LOCKED_TRIES))
        with mock.patch.object(days, "write", flaky(always)):
            sync.run(self.job(), "google", backfill_months=3)
        with mock.patch.object(sync, "newest", return_value=(None, None)):
            self.assertEqual(sync.run(self.job(NOW + timedelta(hours=6)), "google"), 0, self.said)
        self.assertEqual(self.state()["backfill"]["tries"], 1)

    def test_the_history_file_waits_for_a_busy_writer(self):
        self.assertGreaterEqual(sync.BUSY_SECONDS, 30)
        with mock.patch("skald.store.History") as made:
            self.job().history()
        self.assertEqual(made.call_args.kwargs.get("timeout"), sync.BUSY_SECONDS)

    def test_the_command_takes_resume(self):
        import argparse
        p = argparse.ArgumentParser()
        sub = p.add_subparsers(dest="cmd")
        sync.add_command(sub)
        for name in ("search-console", "search"):
            a = p.parse_args([name, "sync", "--resume"])
            self.assertTrue(a.resume)
        ctx = SimpleNamespace(args=SimpleNamespace(action="sync", days=None, backfill_months=None,
                                                   resume=True),
                              config=self.config, site="alpha.example", db_path=str(self.db_path),
                              now=NOW, out=self.said.append, err=self.said.append)
        with mock.patch.object(sync, "run", return_value=0) as ran:
            sync.cmd(ctx, ("google",))
        self.assertTrue(ran.call_args.kwargs.get("resume"))


if __name__ == "__main__":
    unittest.main()
