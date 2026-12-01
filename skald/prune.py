"""The daily prune (run at the start of each day's collect, cli.collect_day).

Deletes what is kept only for a while: the windows in Settings > Privacy,
else config.yml; totals are kept for good. A site that keeps
everything (keep_everything.py: the install says so, or hosted, an
organisation with no plan or an Enterprise plan) keeps every row: each step
below spares it.
"""
from __future__ import annotations

import sqlite3
from datetime import timedelta

from .config import setting


def _busy(why: sqlite3.OperationalError) -> bool:
    """A file another process holds ("database is locked"), not a broken one
    (disk full, read-only, a missing table): those still stop the run."""
    code = getattr(why, "sqlite_errorcode", None)
    if code is not None:
        return code & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
    return "locked" in str(why) or "busy" in str(why)


def _step(ctx, history, name: str, run) -> None:
    """One prune; a locked or busy file skips it and the collect goes on
    (SKALD-76: on 30 Nov 2026 a locked history file failed the journeys prune
    and stopped two sites' whole morning run). The next run prunes."""
    try:
        run()
    except sqlite3.OperationalError as why:
        if not _busy(why):
            raise
        # Each prune is one transaction of its own (`with db:`), so this only
        # makes sure nothing is left open; it guards no earlier write.
        if history is not None:
            try:
                history.db.rollback()
            except sqlite3.Error:
                pass
        ctx.err(f"prune {name}: {type(why).__name__}: {why}; skipped, the next run prunes")


def prune_kept(ctx, history) -> None:
    from . import keep_everything
    from .settings_store import DETAIL_KINDS, prune_plan
    from .store_visits import journey_days
    from .visitors import repeat_days
    spare = keep_everything.of(ctx)
    today = ctx.now.date()
    # Anonymous journeys are kept report.journey_days days; totals for good.
    # A site whose window was changed in Settings keeps its own (settings_store).
    keep, own = prune_plan(ctx.config, "report.journey_days", journey_days(ctx.config))
    _step(ctx, history, "journeys", lambda: history.prune_journeys(
        today - timedelta(days=keep),
        {s: today - timedelta(days=n) for s, n in own.items()}, spare))
    keep2, own2 = prune_plan(ctx.config, "visitors.repeat_days", repeat_days(ctx.config))
    _step(ctx, history, "visitors",
          lambda: history.prune_visitors(today, keep2, own2, spare))
    # The per-page and per-visit detail behind compare and page history is
    # kept report.retention_days (400); totals and milestones for good.
    keep3, own3 = prune_plan(ctx.config, "report.retention_days",
                             int(setting(ctx.config, "report", "retention_days", 400)))
    _step(ctx, history, "page detail",
          lambda: history.prune_extras(today, keep3, DETAIL_KINDS, own3, spare))
    # The AI user fetches behind "likely sent by an AI assistant" (no person
    # in them) are kept as long as the leads look back (ai_likely.py).
    from .ai_likely import FETCH_DAYS
    _step(ctx, history, "AI fetches",
          lambda: history.prune_extras(today, FETCH_DAYS, ("ai_fetches",), spare=spare))
    from .people.visits import prune_kept as prune_people   # privacy.keep_days
    _step(ctx, None, "people", lambda: prune_people(ctx))
    # The conversions file's own keeping times (conversions.retention_days,
    # journeys.vid_days, deliveries 90 days, the spool): before 2.5.3 only by
    # hand (`conversions prune`), so nothing was ever pruned.
    from .cli_conversions import cmd_prune as prune_conversions
    try:
        prune_conversions(ctx, quiet=True)
    except Exception as why:          # noqa: BLE001 - a prune never stops the run
        ctx.err(f"conversions prune: {type(why).__name__}: {why}")
