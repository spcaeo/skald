"""A history file held by another process: try the step again, and say who held it (SKALD-94).

Seen live on 8 Dec 2026, after SKALD-76's 30 s wait was in: from 14:17 to 14:24 UTC
another process kept reading history.sqlite for more than 30 s at a time. The morning
run's writes waited their 30 s and gave up at their COMMIT ("with db:"), so one
site crashed in collect and another in audit; nothing tried again, and nothing
said who held the file. Pinned here:

- a step that only counts and stores (check, collect, audit, dashboard) and fails
  only because the file is held is tried again after a pause, up to three tries;
- a step that mails or calls out is never tried again, nor another error;
- the line before each try, and the last one, name the processes holding the file
  (/proc/locks; nothing on a system without it);
- the step that crashed is the one runs.json records;
- the in-page events of the day are tried again the same way;
- once one step has used up its tries, later steps of the process try once;
- a crash line does not name the holders a second time;
- a real lock: a reader holding the file past the writer's wait, then gone.
"""
from __future__ import annotations

import io
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skald import db_wait, events, multisite, run_steps, store  # noqa: E402
from skald.store_extras import note  # noqa: E402

LOCKED = sqlite3.OperationalError("database is locked")


def flaky(fails: int, then=0):
    """A step that fails with a held file `fails` times, then returns `then`."""
    calls = []

    def step():
        calls.append(1)
        if len(calls) <= fails:
            raise sqlite3.OperationalError("database is locked")
        return then
    step.calls = calls
    return step


class Again(unittest.TestCase):

    def setUp(self):
        self.lines: list[str] = []
        self.slept: list[float] = []
        patches = [mock.patch.object(db_wait, "PAUSES", (60.0, 120.0)),
                   mock.patch.object(db_wait, "spent", False),
                   mock.patch.object(db_wait, "sleep", self.slept.append),
                   mock.patch.object(db_wait, "holders", lambda path: "")]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def run_them(self, steps, stopped=None):
        return run_steps.run_steps(steps, self.lines.append, stopped, path=Path("h.sqlite"))

    def test_a_locked_collect_is_tried_again_after_a_pause(self):
        collect, mailed = flaky(1), flaky(0)
        code = self.run_them([("check", flaky(0)), ("collect", collect), ("daily mail", mailed)])
        self.assertEqual(code, 0)
        self.assertEqual((len(collect.calls), len(mailed.calls)), (2, 1))
        self.assertEqual(self.slept, [60.0])
        self.assertIn("collect: database is locked", self.lines[0])
        self.assertIn("trying again in 60 s (try 2 of 3)", self.lines[0])

    def test_each_step_that_only_counts_and_stores_is_tried_again(self):
        for name in ("check", "collect", "audit", "dashboard"):
            step = flaky(2)
            self.assertEqual(self.run_them([(name, step)]), 0, name)
            self.assertEqual(len(step.calls), 3, name)

    def test_a_step_that_mails_or_calls_out_is_never_tried_again(self):
        for name in ("daily mail", "weekly mail", "security mail", "kit tokens", "conversions"):
            step = flaky(1)
            with self.assertRaises(sqlite3.OperationalError, msg=name):
                self.run_them([(name, step)])
            self.assertEqual(len(step.calls), 1, name)
        self.assertEqual(self.slept, [])

    def test_another_error_is_not_tried_again(self):
        def broken():
            raise sqlite3.OperationalError("disk I/O error")
        with self.assertRaises(sqlite3.OperationalError):
            self.run_them([("collect", broken)])
        self.assertEqual(self.slept, [])

    def test_the_third_lock_still_crashes_and_the_crashed_step_is_recorded(self):
        stopped: list[str] = []
        collect = flaky(9)
        with self.assertRaises(sqlite3.OperationalError):
            self.run_them([("check", flaky(0)), ("collect", collect), ("audit", flaky(0))],
                          stopped)
        self.assertEqual(len(collect.calls), 3)
        self.assertEqual(self.slept, [60.0, 120.0])
        self.assertEqual(stopped, ["collect"])
        self.assertIn("collect: database is locked after 3 tries", self.lines[-2])
        self.assertIn("later steps of this run try once, with no pause", self.lines[-1])

    def test_a_crash_of_any_other_kind_is_recorded_too(self):
        stopped: list[str] = []

        def broken():
            raise RuntimeError("disk full")
        with self.assertRaises(RuntimeError):
            self.run_them([("check", flaky(0)), ("dashboard", broken)], stopped)
        self.assertEqual(stopped, ["dashboard"])

    def test_a_stop_is_unchanged(self):
        stopped: list[str] = []
        after = flaky(0)
        code = self.run_them([("check", flaky(0, then=1)), ("collect", flaky(0)),
                              ("events", after)], stopped)
        self.assertEqual((code, stopped, len(after.calls)), (1, ["check"], 1))

    def test_after_one_step_used_up_its_tries_later_steps_try_once(self):
        """A hold that outlasts every pause must not add them again for each site of the
        run: once one step gave up, a later step (the next site's) tries once."""
        first, later = flaky(9), flaky(9)
        with self.assertRaises(sqlite3.OperationalError):
            self.run_them([("collect", first)])
        with self.assertRaises(sqlite3.OperationalError):
            self.run_them([("audit", later)])
        self.assertEqual((len(first.calls), len(later.calls)), (3, 1))
        self.assertEqual(self.slept, [60.0, 120.0])
        self.assertEqual(sum("later steps of this run try once" in line
                             for line in self.lines), 1, self.lines)
        self.assertIn("audit: database is locked; not tried again", self.lines[-1])
        ok = flaky(0)
        self.assertEqual(self.run_them([("dashboard", ok)]), 0)
        self.assertEqual(len(ok.calls), 1)

    def test_a_step_that_got_through_on_a_later_try_keeps_the_pauses(self):
        self.run_them([("collect", flaky(2))])
        later = flaky(1)
        self.assertEqual(self.run_them([("audit", later)]), 0)
        self.assertEqual(len(later.calls), 2)
        self.assertEqual(self.slept, [60.0, 120.0, 60.0])

    def test_the_line_names_who_holds_the_file(self):
        with mock.patch.object(db_wait, "holders",
                               lambda path: "held by pid 11 skald.refresh_server (reading)"):
            self.run_them([("audit", flaky(1))])
        self.assertIn("held by pid 11 skald.refresh_server (reading)", self.lines[0])


# As Linux writes them: one process's touching locks of the same kind are merged into
# one line. pid 42 is a writer waiting for readers: PENDING and RESERVED (both write
# locks) in one line, beside its SHARED read lock.
LOCKS = """\
1: POSIX  ADVISORY  READ 11 08:01:1020367 1073741826 1073742335
2: POSIX  ADVISORY  WRITE 42 08:01:1020367 1073741824 1073741825
3: POSIX  ADVISORY  READ 42 08:01:1020367 1073741826 1073742335
4: POSIX  ADVISORY  READ 77 08:01:999 1073741826 1073742335
5: -> POSIX  ADVISORY  READ 15 08:01:1020367 1073741826 1073742335
6: FLOCK  ADVISORY  WRITE 9 08:01:1020367 0 EOF
"""
# pid 42 in its final commit: PENDING, RESERVED and EXCLUSIVE, all write locks, in one
# line. pid 11 on its way in: a read lock on the PENDING byte while it takes SHARED.
# pid 9 holds a lock that is not SQLite's (the whole file).
COMMITTING = """\
1: POSIX  ADVISORY  WRITE 42 08:01:1020367 1073741824 1073742335
2: POSIX  ADVISORY  READ 11 08:01:1020367 1073741824 1073741824
3: POSIX  ADVISORY  WRITE 9 08:01:1020367 0 EOF
"""
COMMANDS = {
    11: "/usr/local/bin/python3 -m skald.refresh_server --config /var/lib/skald/config.yml "
        "--port 8765 --origin https://app.example.com",
    42: "/usr/local/bin/python3 /opt/skald/bin/skald --config /var/lib/skald/config.yml run-daily",
}


class Holders(unittest.TestCase):

    def test_names_each_process_and_what_it_holds(self):
        got = db_wait.holders_of(LOCKS, "08:01:1020367", COMMANDS.get, me=0)
        self.assertEqual(got, "held by pid 11 skald.refresh_server (reading); "
                              "pid 42 skald run-daily (writing, waiting for readers)")

    def test_a_merged_line_counts_every_lock_byte_it_covers(self):
        """A range is read by both its ends, not its start alone: the merged commit line
        starts at PENDING but is a writer that has the file (EXCLUSIVE)."""
        got = db_wait.holders_of(COMMITTING, "08:01:1020367", COMMANDS.get, me=0)
        self.assertEqual(got, "held by pid 11 skald.refresh_server (reading); "
                              "pid 42 skald run-daily (writing)")

    def test_this_process_is_called_so(self):
        got = db_wait.holders_of(LOCKS, "08:01:1020367", COMMANDS.get, me=11)
        self.assertTrue(got.startswith("held by this process (reading); pid 42"), got)

    def test_another_file_and_a_waiter_are_left_out(self):
        got = db_wait.holders_of(LOCKS, "08:01:999", COMMANDS.get, me=0)
        self.assertEqual(got, "held by pid 77 ? (reading)")
        self.assertEqual(db_wait.holders_of(LOCKS, "08:01:5", COMMANDS.get, me=0), "")

    def test_nothing_on_a_system_without_proc_locks(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "h.sqlite"
            sqlite3.connect(path).close()
            with mock.patch.object(db_wait, "LOCKS", Path(d) / "no-such-file"):
                self.assertEqual(db_wait.holders(path), "")
        self.assertEqual(db_wait.holders(None), "")
        self.assertEqual(db_wait.holders(Path("/no/such/file")), "")

    def test_a_clue_that_breaks_never_hides_the_error_itself(self):
        self.assertEqual(db_wait.holders(object()), "")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "h.sqlite"
            sqlite3.connect(path).close()
            with mock.patch.object(db_wait, "holders_of", side_effect=ValueError("odd line")):
                self.assertEqual(db_wait.holders(path), "")


class Events(unittest.TestCase):

    def test_the_days_events_are_tried_again_when_the_file_is_held(self):
        ctx = mock.MagicMock()
        ctx.history.return_value.__enter__.return_value = object()
        got = {"day": "2026-12-07", "state": "ok", "events": 3, "ours": 0,
               "anomalies": [], "problems": []}
        collect = mock.Mock(side_effect=[LOCKED, got])
        lines: list[str] = []
        ctx.err.side_effect = lines.append
        with mock.patch.object(events, "enabled", return_value=True), \
                mock.patch.object(events.beacon, "spool_dir"), \
                mock.patch.object(events.beacon, "prune"), \
                mock.patch("skald.keep_everything.of"), \
                mock.patch.object(events, "collect", collect), \
                mock.patch.object(events, "audit", return_value={"state": "ok"}), \
                mock.patch.object(events, "_first", return_value=True), \
                mock.patch.object(events, "_say") as said, \
                mock.patch.object(db_wait, "sleep"), \
                mock.patch.object(db_wait, "spent", False), \
                mock.patch.object(db_wait, "holders", lambda path: ""):
            self.assertEqual(events.daily(ctx, date(2026, 12, 7)), 0)
        self.assertEqual(collect.call_count, 2)
        said.assert_called_once()
        self.assertIn("events: database is locked", lines[0])


class CrashLine(unittest.TestCase):

    def test_a_site_that_crashes_on_a_held_file_names_the_holders(self):
        ctx = mock.MagicMock()
        ctx.site, ctx.args.command = "www.example.com", "live"
        ctx.args.today = "2026-12-08"
        ctx.args.run.side_effect = LOCKED
        err = io.StringIO()
        with redirect_stderr(err), \
                mock.patch.object(db_wait, "holders", lambda path: "held by pid 42 skald run-daily "
                                  "(writing, waiting for readers)"):
            self.assertEqual(multisite.run_each([ctx]), [2])
        self.assertIn("www.example.com: live crashed; the other sites go on", err.getvalue())
        self.assertIn("www.example.com: held by pid 42 skald run-daily", err.getvalue())

    def test_the_holders_are_named_once(self):
        """The give-up line already names them: the crash line does not again."""
        ctx = mock.MagicMock()
        ctx.site, ctx.args.command = "www.example.com", "run-daily"
        ctx.args.run.side_effect = lambda c: run_steps.run_steps(
            [("collect", flaky(9))], lambda line: sys.stderr.write(line + "\n"))
        err = io.StringIO()
        with redirect_stderr(err), \
                mock.patch.object(db_wait, "PAUSES", ()), \
                mock.patch.object(db_wait, "spent", False), \
                mock.patch.object(db_wait, "holders", lambda path: "held by pid 42 skald "
                                  "live (reading)"):
            self.assertEqual(multisite.run_each([ctx]), [2])
        self.assertEqual(err.getvalue().count("held by pid 42"), 1, err.getvalue())


READER = """
import sqlite3, sys, time
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
cur = db.execute("SELECT site FROM day_extras")
cur.fetchone()
print("ready", flush=True)
time.sleep(float(sys.argv[2]))
"""


class RealLock(unittest.TestCase):
    """The 8 Dec case with a real file: a reader holds it past the writer's wait."""

    def test_the_audit_note_waits_out_a_long_reader(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "history.sqlite"
            with store.History(path) as h:
                # Several rows: a reader half-way through a result keeps its lock (one
                # row is read to the end at once, and the lock goes with it).
                for n in range(1, 7):
                    note(h.db, "example.com", date(2026, 12, n), "audit", {"state": "ok"})
            lines: list[str] = []

            def audit() -> int:
                with store.History(path, timeout=0.3) as h:
                    note(h.db, "example.com", date(2026, 12, 7), "audit", {"state": "ok"})
                return 0
            with subprocess.Popen([sys.executable, "-c", READER, str(path), "1.5"],
                                  stdout=subprocess.PIPE, text=True) as reader:
                self.assertEqual(reader.stdout.readline().strip(), "ready")
                with mock.patch.object(db_wait, "PAUSES", (2.0,)), \
                        mock.patch.object(db_wait, "spent", False):
                    code = run_steps.run_steps([("audit", audit)], lines.append, path=path)
            self.assertEqual(code, 0)
            self.assertEqual(len(lines), 1, lines)
            self.assertIn("audit: database is locked", lines[0])
            self.assertIn("trying again in 2 s (try 2 of 2)", lines[0])
            with store.History(path) as h:
                days = [r[0] for r in h.db.execute(
                    "SELECT day FROM day_extras WHERE kind = 'audit' ORDER BY day")]
            self.assertEqual(days[-1], "2026-12-07")
            self.assertEqual(len(days), 7)


if __name__ == "__main__":
    unittest.main()
