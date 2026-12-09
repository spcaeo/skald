"""Who asked for each missing address: the requests behind Site > Not found (SKALD-93).

History's day kind `not_found` (extras.py) holds counts only: per path, status,
who asked and where from. The requests themselves, one row each, are kept here,
in conversions.sqlite, tables `nf_rows` and `nf_days` (conversions/schema.py,
schema 12), under the same rules as the visits (people/visits.py) and
Security's rows (security_kept.py):

    what       every 404 and 410 of the site's hosts that is not a scanner
               probe - exactly extras.py's not_found rows with probe false: the
               time, path (its first 100 characters, as not_found keys it),
               status, who asked (the not_found group), the rule that put it
               there in words (requests_feed.rule_of), the address, user agent,
               browser or bot name, referrer host and path, and country. At
               most MAX_ROWS a day; past that, the day says how many it left
               out (`dropped`)
    written    the daily run, for each stored day (state "whole"), and every
               live run, for today so far (state "today", replaced each time)
    when       only while the site keeps addresses (privacy.keep_ips) and the
               day is inside privacy.keep_days
    shortened  with privacy.keep_ips "short" (policy.shorten)
    forgotten  an address on the forgotten list is "(removed)", without its
               user agent and referrer
    pruned     with the kept visits (people/visits.prune_kept): older than
               keep_days, every row of a site that stopped keeping addresses,
               full ones shortened; a keep_everything site loses nothing
    deleted    `skald forget --ip` deletes the address's rows

Who may read them: owners and admins only, through the helper's
`people/notfound` (people/api.py), each read written to the audit log. The
second count is audit_nf_kept.py: each whole day's rows against the audit's own
recount of the raw 404 and 410 lines, by path, status, who asked and address.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta, timezone
from pathlib import Path

from .classify import CRAWLER_SESSION, LINK_CHECKER, NOT_RENDERED, TOO_FAST
from .conversions import store
from .people import policy

REMOVED = "(removed)"
MAX_ROWS = 20_000          # a day's rows kept; past that counted in `dropped`
LIST_MAX = 5_000           # rows one people/notfound answer carries, newest first
PATH_KEY = 100             # extras.py keys not_found by the path's first 100 characters
# Bot verdicts that describe a behaviour, not a name: never shown as the bot's name.
WORDS = (CRAWLER_SESSION, NOT_RENDERED, TOO_FAST, LINK_CHECKER)
COLUMNS = ("seq", "at", "path", "status", "grp", "rule", "ip", "user_agent", "agent",
           "ref_host", "ref_path", "country")


class Collector:
    """extras.Extras hands it each 404 and 410 with its not_found group. The
    whole site's tally only (None for a view); memory only, kept by record()."""

    def __init__(self) -> None:
        self.kept: list[tuple] = []
        self.dropped = 0

    def add(self, hit, verdict, group: str) -> None:
        if verdict.probe:
            return
        if len(self.kept) >= MAX_ROWS:
            self.dropped += 1
            return
        from .requests_feed import _agent, _referrer, kind_of, rule_of
        when = hit.when if hit.when.tzinfo else hit.when.replace(tzinfo=timezone.utc)
        ref_host, ref_path = _referrer(hit.referrer)
        label = _agent(hit, verdict) or ""
        # A named bot in a browser-like agent ("Mozilla/5.0 (compatible; X/1.0)") reads
        # "Other" as a browser: its name, as the rule says it, instead.
        if label == "Other" and group == "bots":
            from .aggregate import _short_agent
            label = verdict.engine if verdict.engine and verdict.engine not in WORDS \
                else _short_agent(hit.user_agent)
        self.kept.append((when, hit.path[:PATH_KEY], int(hit.status), group,
                          rule_of(hit, verdict, kind_of(hit)), hit.address or "",
                          hit.user_agent or "", label, ref_host, ref_path,
                          (hit.country or "").upper()[:2]))


def rows(site: str, day: str, kept: list, hidden=None, keep=str) -> list[tuple]:
    out = []
    for seq, (when, path, status, group, rule, address, agent, label, ref_host, ref_path,
              country) in enumerate(kept, 1):
        ip = str(address or "")
        gone = not ip or (hidden is not None and hidden(ip))
        out.append((site, day, seq, store.stamp(when), path, int(status), group, rule[:120],
                    REMOVED if gone else keep(ip)[:64],
                    None if gone else (agent[:400] or None), label[:80] or None,
                    None if gone else (ref_host or None), None if gone else (ref_path or None),
                    country or None))
    return out


def write(db, site: str, day: str, kept: list, dropped: int, state: str, hidden=None,
          keep=str, now=None) -> int:
    got = rows(site, day, kept, hidden, keep)
    with store.tx(db):
        db.execute("DELETE FROM nf_rows WHERE site = ? AND day = ?", (site, day))
        db.executemany("INSERT INTO nf_rows (site, day, " + ", ".join(COLUMNS) + ") VALUES ("
                       + ", ".join("?" * (len(COLUMNS) + 2)) + ")", got)
        db.execute("INSERT INTO nf_days (site, day, state, rows, dropped, written_at) "
                   "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(site, day) DO UPDATE SET "
                   "state = excluded.state, rows = excluded.rows, "
                   "dropped = excluded.dropped, written_at = excluded.written_at",
                   (site, day, state, len(got), int(dropped), store.stamp(now)))
    return len(got)


def record(config: dict, folder, site: str, day: date, totals, state: str = "whole",
           today: date | None = None, hidden=None) -> int | None:
    """Keep the day's not-found requests when the site keeps addresses; None when
    it does not, the day is past keep_days, or they were not collected (a view)."""
    keep = policy.kept_ip(config, folder) if folder is not None else None
    got = getattr(totals, "nf_kept", None)
    if keep is None or got is None:
        return None
    today = today or date.today()
    if day < today - timedelta(days=policy.keep_days(config)):
        return None
    if hidden is None:
        from .privacy import forgotten
        hidden = forgotten(Path(folder))
    db = store.connect(store.path_for(config, folder))
    try:
        return write(db, site, day.isoformat(), got.kept, got.dropped, state, hidden, keep)
    finally:
        db.close()


def keep_day(ctx, day: date, totals) -> None:
    """run-daily / collect / backfill: a stored day's rows (whole). Never stops the run."""
    try:
        record(ctx.config, Path(ctx.db_path).parent, ctx.site, day, totals, "whole",
               ctx.now.date())
    except (OSError, sqlite3.Error, RuntimeError) as why:
        ctx.err(f"{day}: not-found requests not kept: {type(why).__name__}: {why}")


def keep_live(config: dict, db_path, site: str, day: date, totals) -> None:
    """Every live run: today's rows so far (state "today"). Never raises."""
    import sys
    if db_path is None:
        return
    try:
        record(config, Path(db_path).parent, site, day, totals, "today", day)
    except (OSError, sqlite3.Error, RuntimeError) as why:
        print(f"live: not-found requests not kept: {type(why).__name__}: {why}",
              file=sys.stderr)


def prune(db, today: date, keep: int, own: dict | None = None, off: tuple = (),
          short: tuple = (), spare=None) -> int:
    """Rows older than `keep` days (a site in `own` by its own), every row of a
    site in `off`; the full addresses of a site in `short` shortened. A site
    `spare` names (keep_everything) loses and changes nothing."""
    gone = 0
    own = own or {}
    spare = spare or (lambda site: False)
    off = tuple(s for s in off if not spare(s))
    short = tuple(s for s in short if not spare(s))
    with store.tx(db):
        for site in short:
            for (ip,) in db.execute("SELECT DISTINCT ip FROM nf_rows WHERE site = ?",
                                    (site,)).fetchall():
                cut = policy.shorten(ip)
                if cut != ip:
                    db.execute("UPDATE nf_rows SET ip = ? WHERE site = ? AND ip = ?",
                               (cut, site, ip))
        for site in off:
            gone += db.execute("DELETE FROM nf_rows WHERE site = ?", (site,)).rowcount
            db.execute("DELETE FROM nf_days WHERE site = ?", (site,))
        for (site,) in db.execute("SELECT DISTINCT site FROM nf_days").fetchall():
            if spare(site):
                continue
            edge = (today - timedelta(days=int(own.get(site, keep)))).isoformat()
            gone += db.execute("DELETE FROM nf_rows WHERE site = ? AND day < ?",
                               (site, edge)).rowcount
            db.execute("DELETE FROM nf_days WHERE site = ? AND day < ?", (site, edge))
    return gone


def forget_ip(db, ip: str, dry_run: bool = False, short_sites: tuple = ()) -> int:
    """Delete every kept row of `ip` (and, on a site that shortens, of its
    shortened form). Rows deleted (or found)."""
    where, args = "ip = ?", [ip]
    cut = policy.shorten(ip)
    if short_sites and cut != ip:
        where += f" OR (ip = ? AND site IN ({','.join('?' * len(short_sites))}))"
        args += [cut, *short_sites]
    try:
        n = db.execute(f"SELECT COUNT(*) FROM nf_rows WHERE {where}", args).fetchone()[0]
    except sqlite3.OperationalError:
        return 0
    if n and not dry_run:
        with store.tx(db):
            db.execute(f"DELETE FROM nf_rows WHERE {where}", args)
    return int(n)


def listing(config: dict, folder, site: str, first: date, last: date,
            path: str | None = None) -> dict:
    """people/notfound: who asked for the period's missing addresses (one when
    `path` is given), newest first, at most LIST_MAX rows, for an owner or admin.
    {ok, mode, keep_days, rows, total, days: [{day, state, rows, dropped}], kept_from}."""
    mode = policy.ip_mode(config, folder)
    out = {"ok": True, "mode": mode, "keep_days": policy.keep_days(config), "path": path,
           "rows": [], "total": 0, "days": [], "kept_from": None}
    if mode == policy.OFF:
        return out
    db_path = store.path_for(config, folder) if folder is not None else None
    if db_path is None or not Path(db_path).is_file():
        return out
    span_args = (site, first.isoformat(), last.isoformat())
    where, args = "site = ? AND day >= ? AND day <= ?", list(span_args)
    if path is not None:
        where += " AND path = ?"
        args.append(path[:PATH_KEY])
    db = sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True)
    try:
        try:
            total = db.execute(f"SELECT COUNT(*) FROM nf_rows WHERE {where}", args).fetchone()[0]
            got = db.execute(f"SELECT day, {', '.join(COLUMNS)} FROM nf_rows WHERE {where} "
                             "ORDER BY at DESC, day DESC, seq DESC LIMIT ?",
                             [*args, LIST_MAX]).fetchall()
            days = db.execute("SELECT day, state, rows, dropped FROM nf_days WHERE site = ? "
                              "AND day >= ? AND day <= ? ORDER BY day", span_args).fetchall()
            low = db.execute("SELECT MIN(day) FROM nf_days WHERE site = ?", (site,)).fetchone()
        except sqlite3.OperationalError:
            return out
    finally:
        db.close()
    from . import dimensions as dim
    from .countries import NAMES
    listed = []
    for r in got:
        row = dict(zip(("day", *COLUMNS), r))
        row["group"] = row.pop("grp")
        _, system, device = dim.agent_labels(row["user_agent"] or "")
        row["os"], row["device"] = (system, device) if row["user_agent"] else ("", "")
        row["country_name"] = NAMES.get(row["country"] or "", "")
        listed.append(row)
    out.update(rows=listed, total=int(total), kept_from=low[0] if low else None,
               days=[{"day": d, "state": st, "rows": n, "dropped": dr} for d, st, n, dr in days])
    return out


def prune_kept(ctx) -> int | None:
    """The nightly prune (people/visits.prune_kept), with the visits' own plan."""
    from .settings_store import prune_plan
    folder = Path(ctx.db_path).parent
    path = store.path_for(ctx.config, folder)
    if path is None or not Path(path).is_file():
        return None
    keep, own = prune_plan(ctx.config, "privacy.keep_days", policy.keep_days(ctx.config))
    mode = policy.ip_mode(ctx.config, folder)
    from .keep_everything import of
    db = store.connect(path)
    try:
        return prune(db, ctx.now.date(), keep, own,
                     (ctx.site,) if mode == policy.OFF else (),
                     (ctx.site,) if mode == policy.SHORT else (), of(ctx))
    finally:
        db.close()
