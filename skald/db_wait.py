"""How long a process waits for the history file when another holds it (SKALD-76).

history.sqlite stays in rollback-journal mode (docs/PERFORMANCE.md), so a writer
needs the file to itself and a reader waits while one writes. SQLite's busy
timeout is how long a connection waits before it gives up with "database is
locked". Python's default is 5 s.

On 30 Nov 2026 the morning run lost three sites to that 5 s: the file had grown
to 1.4 GB, the live run, reports and the dashboard helper read it at the same
time, and the run's prune and events step gave up. The batch jobs that store a
day now wait up to BATCH_SECONDS (the mails and leads audit they send and run
too). Everything else (the dashboard helper, live, the search sync) keeps the
default, so a page never hangs half a minute. The price: in rollback-journal
mode a writer waiting to commit holds SQLite's PENDING lock, so while a day's
job waits, a new reader (a dashboard page) can be refused after its 5 s and
needs a reload. A page can be reloaded; a morning run cannot.
"""
from __future__ import annotations

# The jobs that write a whole day: they run once, unattended, and a short wait
# costs nothing, while giving up loses the day's later steps.
BATCH_COMMANDS = frozenset({"run-daily", "close-day", "collect", "backfill"})
BATCH_SECONDS = 30.0
DEFAULT_SECONDS = 5.0                     # sqlite3.connect's own default


def seconds(command: str | None) -> float:
    """The busy timeout for a process running `command` (cli's subcommand)."""
    return BATCH_SECONDS if command in BATCH_COMMANDS else DEFAULT_SECONDS
