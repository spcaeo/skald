"""How long a process waits for the history file when another holds it (SKALD-76),
when it tries again, and who held it (SKALD-94).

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

On 8 Dec 2026 (SKALD-94) 30 s was not enough: from 14:17 to 14:24 UTC another
process kept reading the file for more than 30 s at a time, and two sites' writes
gave up at their COMMIT. A longer wait would hold PENDING longer and refuse more
readers, so a step that only counts and stores is tried again instead, after a
pause in which it holds nothing (`again`, run_steps.AGAIN_WHEN_LOCKED). And each
time, the log says which processes held the file (`holders`, from Linux's
/proc/locks), so the next time names the reader instead of leaving a guess.
"""
from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path
from typing import Callable

# The jobs that write a whole day: they run once, unattended, and a short wait
# costs nothing, while giving up loses the day's later steps.
BATCH_COMMANDS = frozenset({"run-daily", "close-day", "collect", "backfill"})
BATCH_SECONDS = 30.0
DEFAULT_SECONDS = 5.0                     # sqlite3.connect's own default
# The pauses between the tries of a step that found the file held: three tries in
# all, about four and a half minutes with the waits. The 8 Dec readers were gone
# within about two minutes of each give-up.
PAUSES = (60.0, 120.0)
# Once one step of this process has used up all its tries, every later step tries
# once, with no pause: a hold that outlasts the pauses would otherwise add them
# again for each site of the run (23 sites: well over an hour).
spent = False
sleep = time.sleep                        # tests replace it
LOCKS = Path("/proc/locks")


def seconds(command: str | None) -> float:
    """The busy timeout for a process running `command` (cli's subcommand)."""
    return BATCH_SECONDS if command in BATCH_COMMANDS else DEFAULT_SECONDS


def busy(why: BaseException) -> bool:
    """A file another process holds ("database is locked"), not a broken one
    (disk full, read-only, a missing table): those are never tried again."""
    if not isinstance(why, sqlite3.OperationalError):
        return False
    code = getattr(why, "sqlite_errorcode", None)
    if code is not None:
        return code & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
    return "locked" in str(why) or "busy" in str(why)


def again(run: Callable[[], int], name: str, err: Callable[[str], None],
          path=None) -> int:
    """run(), and when it fails only because the file is held, the same again after
    each of PAUSES. Each try's own writes are one transaction that the failed commit
    rolled back (sqlite3's `with db:`), so a new try starts clean. The last failure
    is raised, as before. After one step has used up its tries (`spent`), a later
    step tries once. The raised error says whether its line named the holders
    (`holders_named`), so a crash line does not name them again."""
    global spent
    pauses = () if spent else tuple(PAUSES)
    for n, pause in enumerate((*pauses, None), start=1):
        try:
            return run()
        except sqlite3.OperationalError as why:
            if not busy(why):
                raise
            who = holders(path)
            said = f"; {who}" if who else ""
            if pause is None:
                if spent:
                    err(f"{name}: {why}{said}; not tried again: an earlier step used up "
                        "its tries")
                else:
                    err(f"{name}: {why} after {n} tries{said}")
                    spent = True
                    err("The history file stayed held through every try: later steps of "
                        "this run try once, with no pause.")
                why.holders_named = bool(who)
                raise
            err(f"{name}: {why}{said}; trying again in {pause:.0f} s (try {n + 1} of "
                f"{len(pauses) + 1})")
            sleep(pause)
    raise AssertionError("unreachable")


# ------------------------------------------------------------ who holds it
# SQLite's locks on a Unix file are POSIX byte-range locks at 1 GiB (os_unix.c):
# PENDING is one byte, RESERVED the next, SHARED a read lock on the 510 after it,
# EXCLUSIVE a write lock on those same 510. A reader on its way in holds a read
# lock on the PENDING byte for a moment; a writer's PENDING is a write lock.
PENDING = 0x40000000
RESERVED = PENDING + 1
SHARED_FIRST = PENDING + 2
SHARED_LAST = SHARED_FIRST + 510 - 1


def _locks(kind: str, start: int, end: int) -> list[str]:
    """The SQLite locks one /proc/locks range stands for. Linux merges a process's
    touching locks of the same kind into one line, so a writer in its last commit
    (PENDING, RESERVED and EXCLUSIVE, all write locks) is one range from PENDING to
    the end of the shared bytes: every lock byte the range covers counts, not only
    its start. A range that starts elsewhere is not SQLite's."""
    if not PENDING <= start <= SHARED_LAST:
        return []
    out = []
    if start == PENDING:
        out.append("PENDING" if kind == "WRITE" else "SHARED")
    if start <= RESERVED <= end:
        out.append("RESERVED")
    if end >= SHARED_FIRST:
        out.append("EXCLUSIVE" if kind == "WRITE" else "SHARED")
    return out


def _what(locks: set[str]) -> str:
    """What a process with these locks is doing. A writer also holds SHARED, and
    keeps PENDING once it has EXCLUSIVE: only the step it is at is said."""
    if "EXCLUSIVE" in locks:
        return "writing"
    if "RESERVED" in locks:
        return "writing, waiting for readers" if "PENDING" in locks else "writing"
    return "waiting for readers" if "PENDING" in locks else "reading"


def holders(path) -> str:
    """Who holds SQLite locks on `path` now, in one line ("held by pid 11
    skald.refresh_server (reading)"), or "" when that cannot be known (no such
    file, a system without /proc/locks, nothing held)."""
    if path is None:
        return ""
    try:
        st = os.stat(path)
        text = LOCKS.read_text()
        key = f"{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}:{st.st_ino}"
        return holders_of(text, key, _command, os.getpid())
    except Exception:                   # noqa: BLE001 - a clue only: never hide the error itself
        return ""


def holders_of(text: str, key: str, command: Callable[[int], str | None], me: int) -> str:
    """holders() from /proc/locks' text, for the file `key` (major:minor:inode)."""
    held: dict[int, set[str]] = {}
    for line in text.splitlines():
        parts = line.split()
        if "->" in parts or "POSIX" not in parts:
            continue                    # a process waiting for a lock, or a flock
        at = parts.index("POSIX")
        try:
            kind, pid, file = parts[at + 2], int(parts[at + 3]), parts[at + 4]
            start = int(parts[at + 5])
            end = (SHARED_LAST if parts[at + 6] == "EOF" else int(parts[at + 6]))
        except (IndexError, ValueError):
            continue
        if file == key:
            held.setdefault(pid, set()).update(_locks(kind, start, end))
    held = {pid: locks for pid, locks in held.items() if locks}
    if not held:
        return ""
    words = []
    for pid in sorted(held):
        who = "this process" if pid == me else f"pid {pid} {_short(command(pid))}"
        words.append(f"{who} ({_what(held[pid])})")
    return "held by " + "; ".join(words)


def _command(pid: int) -> str | None:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(
            "utf-8", "replace").strip()
    except OSError:
        return None


def _short(cmd: str | None) -> str:
    """A process's command line in a few words: no interpreter, no paths, no
    option values (an origin, a port, the config file)."""
    if not cmd:
        return "?"
    words, skip = [], False
    for word in cmd.split()[1:]:
        if skip:
            skip = False
        elif word in ("--config", "--port", "--origin"):
            skip = True
        elif word != "-m":
            words.append(os.path.basename(word))
    return " ".join(words)[:60] or "?"
