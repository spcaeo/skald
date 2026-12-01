"""A locked history file no longer stops a site's morning run (SKALD-76, 1 Dec 2026).

Seen live on 30 Nov 2026: history.sqlite had grown to 1.4 GB and the live run,
reports and the dashboard helper read it while run-daily wrote. The journeys
prune at the start of a site's collect gave up after Python's 5 s busy timeout
with "database is locked"; nothing caught it, so two sites lost their whole
morning run, and a third its events and retention recount. Pinned here:

- the jobs that store a day (run-daily, close-day, collect, backfill) open the
  history with a 30 s wait; every other command keeps 5 s;
- a prune that finds the file locked is skipped with one line, and the day is
  still stored;
- the ingest helper logs the error's message, not only its type.
"""
from __future__ import annotations

import io
import sqlite3
import sys
import unittest
from contextlib import redirect_stderr
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import cli, db_wait, ingest, prune, store  # noqa: E402

from support import Sandbox, day_lines  # noqa: E402

DAY = date(2026, 10, 5)
TODAY = "2026-10-06"


class Wait(unittest.TestCase):

    def test_batch_jobs_wait_longer(self):
        for command in ("run-daily", "close-day", "collect", "backfill"):
            self.assertEqual(db_wait.seconds(command), 30.0, command)
        for command in ("live", "dashboard", "mail", "search", None):
            self.assertEqual(db_wait.seconds(command), 5.0, command)

    def test_the_context_opens_the_history_with_its_commands_wait(self):
        box = Sandbox()
        self.addCleanup(box.close)
        for argv, want in ((["collect"], 30.0), (["run-daily"], 30.0),
                           (["close-day"], 30.0), (["backfill", "--days", "1"], 30.0),
                           (["live"], 5.0)):
            ctx = cli.Context(cli.parser().parse_args(["--config", str(box.config), *argv]))
            with mock.patch.object(cli, "History") as opened:
                ctx.history()
            self.assertEqual(opened.call_args.kwargs.get("timeout"), want, argv)

    def test_history_passes_the_wait_to_sqlite(self):
        with mock.patch.object(store.sqlite3, "connect", wraps=sqlite3.connect) as connect:
            store.History(":memory:", timeout=12.5).close()
        self.assertEqual(connect.call_args.kwargs.get("timeout"), 12.5)


class LockedPrune(unittest.TestCase):

    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.close)

    def ctx(self, *argv: str) -> cli.Context:
        return cli.Context(cli.parser().parse_args(["--config", str(self.box.config), *argv]))

    def test_a_locked_file_skips_the_prune_and_says_so(self):
        """A real lock: another connection holds the file while the prune runs."""
        ctx = self.ctx("--today", TODAY, "collect")
        said = []
        ctx.err = said.append
        history = store.History(self.box.db, timeout=0.1)
        self.addCleanup(history.close)
        other = sqlite3.connect(self.box.db, timeout=0.1)
        self.addCleanup(other.close)
        other.execute("BEGIN EXCLUSIVE")
        try:
            prune.prune_kept(ctx, history)          # must not raise
        finally:
            other.rollback()
        locked = [s for s in said if s.startswith("prune journeys: OperationalError")]
        self.assertEqual(len(locked), 1, said)
        self.assertIn("database is locked", locked[0])
        self.assertIn("skipped, the next run prunes", locked[0])
        # The file is usable again at once: nothing half-done is left open.
        history.db.execute("SELECT COUNT(*) FROM days").fetchone()
        self.assertFalse(history.db.in_transaction)

    def test_the_day_is_still_stored_when_the_prune_fails(self):
        self.box.log(day_lines(DAY, 3))
        locked = sqlite3.OperationalError("database is locked")
        with mock.patch.object(store.History, "prune_journeys", side_effect=locked):
            code, _, err = self.box.run("--today", TODAY, "collect", "--day", DAY.isoformat())
        self.assertEqual(code, 0, err)
        self.assertIn("prune journeys: OperationalError: database is locked", err)
        with sqlite3.connect(self.box.db) as db:
            row = db.execute("SELECT verified FROM days WHERE site = ? AND day = ?",
                             ("example.com", DAY.isoformat())).fetchone()
        self.assertEqual(row, (1,), "the day is stored and verified")

    def test_a_broken_file_is_not_taken_for_a_busy_one(self):
        """Disk full, read-only or a missing table still stop the run and mail."""
        ctx = self.ctx("--today", TODAY, "collect")
        history = store.History(self.box.db)
        self.addCleanup(history.close)
        for words in ("no such table: journeys", "attempt to write a readonly database",
                      "database or disk is full"):
            with mock.patch.object(store.History, "prune_journeys",
                                   side_effect=sqlite3.OperationalError(words)):
                with self.assertRaises(sqlite3.OperationalError, msg=words):
                    prune.prune_kept(ctx, history)

    def test_a_real_missing_table_is_not_skipped(self):
        """sqlite's own error code decides, not only the words."""
        db = sqlite3.connect(":memory:")
        try:
            db.execute("DELETE FROM nowhere")
        except sqlite3.OperationalError as why:
            self.assertFalse(prune._busy(why))
        finally:
            db.close()

    def test_the_leads_audit_reads_with_the_days_wait(self):
        from skald import leads
        self.box.log(day_lines(DAY, 3))
        self.assertEqual(self.box.run("--today", TODAY, "collect", "--day", DAY.isoformat())[0], 0)
        for argv, want in ((["run-daily"], 30.0), (["leads"], 5.0)):
            ctx = self.ctx("--today", TODAY, *argv)
            with mock.patch.object(store.History, "reader", wraps=store.History.reader) as read:
                with leads.fetch_history(ctx):
                    pass
            self.assertEqual(read.call_args.kwargs.get("timeout"), want, argv)

    def test_another_error_still_stops_the_run(self):
        """Only a busy or locked file is skipped: a broken prune is not hidden."""
        ctx = self.ctx("--today", TODAY, "collect")
        history = store.History(self.box.db)
        self.addCleanup(history.close)
        with mock.patch.object(store.History, "prune_journeys", side_effect=ValueError("bug")):
            with self.assertRaises(ValueError):
                prune.prune_kept(ctx, history)


class IngestMessage(unittest.TestCase):

    def test_the_failure_line_has_the_message(self):
        err = io.StringIO()
        why = OSError(24, "Too many open files")
        with mock.patch.object(ingest, "_handle", side_effect=why), \
                mock.patch.object(ingest, "no") as answered, redirect_stderr(err):
            ingest.handle(mock.MagicMock(), {}, "/tmp/none")
        self.assertEqual(err.getvalue(),
                         "ingest: failed (OSError: [Errno 24] Too many open files)\n")
        self.assertEqual(answered.call_args.args[1:], (500, "failed"))

    def test_a_long_or_multiline_message_stays_one_short_line(self):
        err = io.StringIO()
        with mock.patch.object(ingest, "_handle",
                               side_effect=sqlite3.OperationalError("x\n" * 300)), \
                mock.patch.object(ingest, "no"), redirect_stderr(err):
            ingest.handle(mock.MagicMock(), {}, "/tmp/none")
        line = err.getvalue()
        self.assertEqual(line.count("\n"), 1)
        self.assertLess(len(line), 260)
        self.assertTrue(line.startswith("ingest: failed (OperationalError: x x x"))


if __name__ == "__main__":
    unittest.main()
