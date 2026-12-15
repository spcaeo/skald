"""run-daily's step runner: each step while the one before returned 0, and the
steps of their own (AFTER_A_STOP) even after a stop (#3). A step that only counts
and stores is tried again when another process holds the history file (SKALD-94)."""
from __future__ import annotations

from typing import Callable

from . import db_wait

# Steps that do not rest on the day's log figures and never stop the run: they still run
# after a step stopped it (#3: a withheld log day skipped "events", so one site's 4 Nov
# in-page events were never stored). The mails, the dashboard (a failed day draws nothing;
# the live run draws it every few minutes) and anything counting the log day do not.
AFTER_A_STOP = ("events", "favicons", "logo", "updates", "stack", "kit tokens", "pagespeed")

# Steps tried again after a pause when they fail only because another process holds
# the history file (db_wait.again; SKALD-94: on 8 Dec 2026 a reader held it past the
# 30 s wait, and collect and audit crashed two sites' mornings). Each only reads the
# log and the history and writes the history (or the dashboard's files), each write
# one transaction, so a second try counts and stores the same. Never a step that
# mails or calls another service: a second try could send twice.
AGAIN_WHEN_LOCKED = ("check", "collect", "audit", "dashboard")


def run_steps(steps: list[tuple[str, Callable[[], int]]], err=print,
              stopped: list | None = None, path=None) -> int:
    """Run each step while the previous one returned 0. The first failure
    stops the rest, but for AFTER_A_STOP's steps; its name goes into `stopped`
    when one is given, and its code is the run's. A step that raises puts its
    name there too (runs.json's last_step), then the error goes on up. `path`
    is the history file, to name who holds it when a step finds it held."""
    code = 0
    for name, step in steps:
        if code and name not in AFTER_A_STOP:
            continue
        try:
            got = (db_wait.again(step, name, err, path) if name in AGAIN_WHEN_LOCKED
                   else step())
        except BaseException:
            if stopped is not None:
                stopped.append(name)
            raise
        if code:
            continue                    # a step of its own after a stop: the stop's code stays
        code = got
        if code:
            err(f"run-daily stopped at '{name}' (exit {code}); later steps skipped "
                f"but {', '.join(n for n, _ in steps if n in AFTER_A_STOP) or 'none'}")
            if stopped is not None:
                stopped.append(name)
    return code
