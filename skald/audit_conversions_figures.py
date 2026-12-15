"""The second count of conversions.json's figures (conversions_data.py), by
SQL GROUP BY over conversions.sqlite opened read-only.

conversions_data.py counts in Python from plain SELECTs; this module
counts the same figures again in SQL: local days as UTC bounds in a VALUES
table, buckets by SQL CASE over strftime('%s'), abandonment by NOT EXISTS,
assisted sources and pages by joins. It shares only the name lists in
conversions/__init__.py (the finished stages, the labels for what was not
recorded, the bucket names) and the file's location. Called by
audit_conversions.check_file; a day or block it disagrees with is withheld.
A lead's label (2.18) is counted by its own GROUP BY over the column: the
labelled rows by stage, and the abandoned starts among them.

likely_ai (inferred, ai_likely.py): each finished row's first touch is
picked in SQL (the row's own, else the visitor ID's earliest journeys row),
its minute by strftime('%s') of a well-formed UTC stamp, and it is matched
against the history's stored AI user fetches read by audit_leads' own SQL,
by this module's own window rule.
"""
from __future__ import annotations

import math
import sqlite3
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from .audit_leads import _attribution, _bare, _fetches
from .classify import AI_LIKELY_MANY
from .config import site_name
from .conversions import (BEACON_TOOL, FINISHED, LABEL, LEAD_ACTIONS, MARKETING_SETTING,
                          PAIR_SECONDS, TAG_ONLY_DAYS, UNKNOWN)
from .hidden_names import HIDDEN
from .payment_names import RETURNED

COLUMNS = ("source_type", "first_source", "campaign", "landing", "country", "device", "tool")
STAMP = "%Y-%m-%dT%H:%M:%SZ"
DAY = 86400
TOP = 50


def _utc(d: date, tz) -> str:
    return datetime.combine(d, time(0), tzinfo=tz).astimezone(timezone.utc).strftime(STAMP)


def _bounds(tz, first: date, last: date) -> tuple[str, list]:
    rows, args = [], []
    d = first
    while d <= last:
        rows.append("(?, ?, ?)")
        args += [d.isoformat(), _utc(d, tz), _utc(d + timedelta(days=1), tz)]
        d += timedelta(days=1)
    return f"WITH b(day, lo, hi) AS (VALUES {', '.join(rows)}) ", args


def _open(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)


def _fin() -> str:
    return "(" + ", ".join(f"'{s}'" for s in FINISHED) + ")"


def marketing_of(config: dict | None) -> tuple:
    """The site's marketing labels (SKALD-97), read by this road from the setting
    itself: each a label (conversions.LABEL) once trimmed and lower-cased."""
    raw = (config or {}).get(MARKETING_SETTING[0]) or {}
    raw = raw.get(MARKETING_SETTING[1]) if isinstance(raw, dict) else None
    raw = [raw] if isinstance(raw, str) else raw if isinstance(raw, (list, tuple)) else []
    return tuple(sorted({x.strip().lower() for x in raw if isinstance(x, str)
                         and LABEL.match(x.strip().lower())}))


def once(c: str = "c", marketing=()) -> str:
    """An SQL condition on the row `c`: not a lead's repeat finish (2.26). A
    finished row of a lead action is left out when the same site, tool, ref
    and action has a finished, unmarked row before it (earlier `at`, or the
    same `at` and a stage named before its own). And (SKALD-95) a script-tag
    finish is left out when another tool's finished, unmarked row of the same
    visitor ID and action (marked test or not: the tag's row is a step of that
    lead) is within PAIR_SECONDS of it, by the seconds SQLite reads from both
    times. By NOT EXISTS, this road's own rule; the main road
    groups the rows in Python (store.repeat_finishes).

    SKALD-97 (conversions.MARKETING, TAG_ONLY): also a finished row of a lead
    action whose label is one of `marketing` (marketing_of), and a script-tag
    finish when another tool's finished, unmarked row of the same action came
    from TAG_ONLY_DAYS before it to its own second."""
    acts = "(" + ", ".join(f"'{a}'" for a in LEAD_ACTIONS) + ")"
    secs = lambda t: f"CAST(strftime('%s', {t}) AS INTEGER)"     # noqa: E731
    labels = ", ".join("'" + m.replace("'", "") + "'" for m in marketing if LABEL.match(m))
    # COALESCE: a row with no label is never one (NULL IN (...) is not false).
    sold = (f"AND NOT ({c}.action IN {acts} AND {c}.stage IN {_fin()} AND "
            f"COALESCE({c}.label, '') IN ({labels})) " if labels else "")
    unconfirmed = (f"AND NOT ({c}.tool = '{BEACON_TOOL}' AND {c}.action IN {acts} AND "
                   f"{c}.stage IN {_fin()} AND EXISTS (SELECT 1 FROM conversions w WHERE "
                   f"w.site = {c}.site AND w.tool <> '{BEACON_TOOL}' AND w.action = "
                   f"{c}.action AND w.test = 0 AND w.stage IN {_fin()} AND {secs('w.at')} "
                   f"BETWEEN {secs(c + '.at')} - {int(TAG_ONLY_DAYS) * 86400} AND "
                   f"{secs(c + '.at')})) ")
    return (f"NOT ({c}.action IN {acts} AND {c}.stage IN {_fin()} AND EXISTS (SELECT 1 FROM "
            f"conversions p WHERE p.site = {c}.site AND p.tool = {c}.tool AND p.external_ref = "
            f"{c}.external_ref AND p.action = {c}.action AND p.test = 0 AND p.stage IN {_fin()} "
            f"AND (p.at < {c}.at OR (p.at = {c}.at AND p.stage < {c}.stage)))) "
            f"AND NOT ({c}.tool = '{BEACON_TOOL}' AND {c}.vid IS NOT NULL AND {c}.action IN "
            f"{acts} AND {c}.stage IN {_fin()} AND EXISTS (SELECT 1 FROM conversions q WHERE "
            f"q.site = {c}.site AND q.tool <> '{BEACON_TOOL}' AND q.vid = {c}.vid AND "
            f"q.action = {c}.action AND q.stage IN {_fin()} AND "
            f"ABS({secs('q.at')} - {secs(c + '.at')}) <= {int(PAIR_SECONDS)})) "
            + sold + unconfirmed)


VISITS = ("CASE WHEN c.visits_before IS NULL OR typeof(c.visits_before) <> 'integer' "
          "OR c.visits_before < 0 THEN 'unknown' WHEN c.visits_before <= 2 "
          "THEN CAST(c.visits_before AS TEXT) WHEN c.visits_before <= 5 THEN '3-5' "
          "WHEN c.visits_before <= 10 THEN '6-10' ELSE '11+' END")
GAP = ("(CAST(strftime('%s', c.at) AS INTEGER) - "
       "CAST(strftime('%s', c.first_touch_at) AS INTEGER))")
CONVERT = (f"CASE WHEN c.first_touch_at IS NULL OR strftime('%s', c.first_touch_at) IS NULL "
           f"THEN 'unknown' WHEN {GAP} < 0 THEN 'clock_error' WHEN {GAP} < 3600 THEN '<1h' "
           f"WHEN {GAP} < {DAY} THEN '<1d' WHEN {GAP} < {8 * DAY} THEN '1-7d' "
           f"WHEN {GAP} < {31 * DAY} THEN '8-30d' WHEN {GAP} < {91 * DAY} THEN '31-90d' "
           f"ELSE '>90d' END")


# The row's own first touch, unless Skald filled it from the journeys (2.45): then theirs.
FIRST = ("CASE WHEN c.first_source IS NOT NULL AND instr(',' || COALESCE(c.filled, '') || ',', "
         "',first_source,') = 0 THEN {own} WHEN c.vid IS NOT NULL THEN "
         "(SELECT j.{col} FROM journeys j WHERE j.site = c.site AND j.vid = c.vid AND "
         "j.at <= c.at ORDER BY j.at, j.rowid LIMIT 1) END")
WELL_FORMED = "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'"


def _likely_rows(db, head: str, args: list, site: str, marketing=()):
    """(day, action, source, minute, page, n) per finished row's first touch."""
    pick = {name: FIRST.format(own=own, col=col) for name, own, col in (
        ("src", "c.first_source", "source_type"), ("tat", "c.first_touch_at", "at"),
        ("page", "c.landing", "path"))}
    sql = (head.rstrip() + f", t AS (SELECT b.day AS day, c.action AS action, {pick['src']} AS "
           f"src, {pick['tat']} AS tat, {pick['page']} AS page FROM conversions c JOIN b ON "
           f"c.at >= b.lo AND c.at < b.hi WHERE c.site = ? AND c.test = 0 "
           f"AND c.stage IN {_fin()} AND {once('c', marketing)}) "
           f"SELECT day, action, src, CASE WHEN tat GLOB {WELL_FORMED} THEN "
           f"CAST(strftime('%s', tat) AS INTEGER) / 60 END, page, COUNT(*) FROM t "
           f"GROUP BY 1, 2, 3, 4, 5")
    return db.execute(sql, [*args, site]).fetchall()


def _likely(src, stamp, page, fetched, window: int, tz) -> str:
    if src is None:
        return UNKNOWN
    if src not in ("Direct or unknown", HIDDEN):
        return "(none)"
    if fetched is None or stamp is None or not page:
        return UNKNOWN
    days, pages = fetched
    if any(datetime.fromtimestamp(m * 60, tz).date().isoformat() not in days
           for m in (stamp - window, stamp)):
        return UNKNOWN
    who = {w for m, w in pages.get(_bare(page), ()) if m <= stamp <= m + window}
    return (who.pop() if len(who) == 1 else AI_LIKELY_MANY) if who else "(none)"


def recount(path: Path, site: str, tz, first: date, last: date, now: str,
            hours: float, history=None, config: dict | None = None) -> dict[str, Counter]:
    """{day: Counter} keyed ("stages", action, stage), ("abandoned", action),
    ("by", column, action, label), ("visits", action, bucket), ("ttc",
    action, bucket), ("likely", action, label), ("labels", action, lead
    label, stage), ("labels_abandoned", action, lead label) and, when the
    site has journeys, ("assisted", action, source)."""
    head, args = _bounds(tz, first, last)
    # A row marked test is never a figure, nor a lead's repeat finish (2.26): left
    # out here by this road's own SQL.
    marketing = marketing_of(config)
    join = ("FROM conversions c JOIN b ON c.at >= b.lo AND c.at < b.hi WHERE c.site = ? "
            f"AND c.test = 0 AND {once('c', marketing)}")
    out: dict[str, Counter] = {}

    def put(rows, *kind):
        for day, *key, n in rows:
            out.setdefault(day, Counter())[(*kind, *key)] += n

    db = _open(path)
    try:
        def q(sql, extra=()):
            return db.execute(head + sql, [*args, site, *extra]).fetchall()

        put(q(f"SELECT b.day, c.action, c.stage, COUNT(*) {join}GROUP BY 1, 2, 3"), "stages")
        # 2.18: the rows with a lead's label, by label and stage.
        labelled = "AND c.label IS NOT NULL AND c.label <> '' "
        put(q(f"SELECT b.day, c.action, c.label, c.stage, COUNT(*) {join}{labelled}"
              f"GROUP BY 1, 2, 3, 4"), "labels")
        for col in COLUMNS:
            rows = db.execute(head + f"SELECT b.day, c.action, COALESCE(NULLIF(c.{col}, ''), "
                              f"?), COUNT(*) {join}AND c.stage IN {_fin()} GROUP BY 1, 2, 3",
                              [*args, UNKNOWN, site]).fetchall()
            put(rows, "by", col)
        put(q(f"SELECT b.day, c.action, {VISITS}, COUNT(*) {join}AND c.stage IN {_fin()} "
              f"GROUP BY 1, 2, 3"), "visits")
        put(q(f"SELECT b.day, c.action, {CONVERT}, COUNT(*) {join}AND c.stage IN {_fin()} "
              f"GROUP BY 1, 2, 3"), "ttc")
        cutoff = (datetime.strptime(now, STAMP) - timedelta(hours=hours)).strftime(STAMP)
        gone = (f"AND c.stage = 'started' AND c.vid IS "
                f"NOT NULL AND c.at <= ? AND NOT EXISTS (SELECT 1 FROM conversions f WHERE "
                f"f.site = c.site AND f.test = 0 AND (f.vid = c.vid OR (c.identity_id IS NOT NULL AND "
                f"f.identity_id = c.identity_id)) AND f.action = c.action AND f.stage IN "
                f"{_fin()} AND f.at >= c.at AND f.at <= strftime('%Y-%m-%dT%H:%M:%SZ', c.at, "
                f"'+{float(hours)} hours')) ")
        put(q(f"SELECT b.day, c.action, COUNT(*) {join}{gone}GROUP BY 1, 2", (cutoff,)),
            "abandoned")
        put(q(f"SELECT b.day, c.action, c.label, COUNT(*) {join}{gone}{labelled}"
              f"GROUP BY 1, 2, 3", (cutoff,)), "labels_abandoned")
        on, window = _attribution(config)
        fetched = _fetches(history, site_name(config or {}),
                           last - timedelta(days=_keep() + 1), last) if on else None
        for day, action, src, stamp, page, n in _likely_rows(db, head, args, site, marketing):
            out.setdefault(day, Counter())[("likely", action,
                                            _likely(src, stamp, page, fetched, window, tz))] += n
        if db.execute("SELECT COUNT(*) FROM journeys WHERE site = ?", (site,)).fetchone()[0]:
            via = join.replace("WHERE", "JOIN journeys j ON j.site = c.site AND j.vid = c.vid "
                                        "AND j.at < c.at WHERE", 1)
            put(q(f"SELECT b.day, c.action, j.source_type, COUNT(DISTINCT c.id) {via}AND "
                  f"c.stage IN {_fin()} AND j.source_type IS NOT NULL AND j.source_type <> '' "
                  f"AND (c.source_type IS NULL OR j.source_type <> c.source_type) "
                  f"AND j.source_type <> '{RETURNED}' "
                  f"GROUP BY 1, 2, 3"), "assisted")
    finally:
        db.close()
    return out


def _keep() -> int:
    from .ai_likely import FETCH_DAYS
    return FETCH_DAYS


def _flat(day: dict) -> Counter:
    """A conversions.json day as the recount's keys."""
    out: Counter = Counter()
    for action, per in (day.get("stages") or {}).items():
        for stage, n in per.items():
            out[("stages", action, stage)] += n
    for action, n in (day.get("abandoned") or {}).items():
        out[("abandoned", action)] += n
    for action, per in (day.get("labels") or {}).items():
        for label, stages in per.items():
            for stage, n in stages.items():
                out[("labels", action, label, stage)] += n
    for action, per in (day.get("labels_abandoned") or {}).items():
        for label, n in per.items():
            out[("labels_abandoned", action, label)] += n
    for col, table in (day.get("by") or {}).items():
        for action, per in table.items():
            for label, n in per.items():
                out[("by", col, action, label)] += n
    for name, kind in (("visits_before", "visits"), ("time_to_convert", "ttc"),
                       ("assisted", "assisted"), ("likely_ai", "likely")):
        for action, per in (day.get(name) or {}).items():
            for key, n in per.items():
                out[(kind, action, key)] += n
    return +out


def recount_since(path: Path, site: str, tz, leads: Path | None) -> str | None:
    """The first local day conversions are recorded for, by SQL: MIN(at) of
    the rows kept and taken away, and, when `leads` is given and the file
    holds the lead sync's mark, MIN(julianday(created_at)) of every lead in
    the lead DB, both opened read-only."""
    db = _open(path)
    try:
        stamp = db.execute("SELECT MIN(at) FROM (SELECT at FROM conversions WHERE site = ? "
                           "UNION ALL SELECT at FROM removed WHERE site = ? AND at IS NOT NULL)",
                           (site, site)).fetchone()[0]
        # The mark from_leads writes after each read of the lead DB (the key is its name).
        read = leads is not None and db.execute(
            "SELECT COUNT(*) FROM meta WHERE key = ?", (f"leads_sync:{site}",)).fetchone()[0]
    finally:
        db.close()
    found = [datetime.strptime(stamp, STAMP).replace(tzinfo=timezone.utc)] if stamp else []
    if read and Path(leads).is_file():
        ldb = _open(leads)
        try:
            jd = ldb.execute("SELECT MIN(julianday(created_at)) FROM submissions").fetchone()[0]
        finally:
            ldb.close()
        if jd is not None:
            # Whole seconds, cut as the main road's stamps are (a float day is off by microseconds).
            secs = math.floor((jd - 2451545.0) * DAY + 0.001)
            found.append(datetime(2000, 1, 1, 12, tzinfo=timezone.utc) + timedelta(seconds=secs))
    return min(found).astimezone(tz).date().isoformat() if found else None


def check_since(path: Path, site: str, tz, leads: Path | None, since) -> list[str]:
    """[] when conversions.json's `since` is the recounted day, else why:
    a day before it reads "not recorded" and a day after it 0, so a wrong
    `since` withholds every day."""
    got = recount_since(path, site, tz, leads)
    return [] if got == since else [f"recorded from: file {since}, SQL recount {got}"]


def check_days(path: Path, site: str, tz, first: date, last: date, now: str, hours: float,
               days: list[dict], history=None, config: dict | None = None
               ) -> dict[str, list[str]]:
    """{day: problems} for every shown day the SQL count disagrees with."""
    shown = [d for d in days if d.get("state") == "ok"]
    if not shown:
        return {}
    counted = recount(path, site, tz, first, last, now, hours, history, config)
    out: dict[str, list[str]] = {}
    for d in shown:
        mine, theirs = _flat(d), +counted.get(d["day"], Counter())
        if d.get("assisted") is None:
            theirs = Counter({k: n for k, n in theirs.items() if k[0] != "assisted"})
        for key in sorted(set(mine) | set(theirs), key=str):
            if mine[key] != theirs[key]:
                out.setdefault(d["day"], []).append(
                    f"{d['day']} {' '.join(map(str, key))}: file {mine[key]}, "
                    f"SQL recount {theirs[key]}")
    return out


def recount_pages(path: Path, site: str, tz, first: date, last: date) -> dict | None:
    """{"converting", "other", "pages": {path: (converting, other)}}; None
    without journeys."""
    lo, hi = _utc(first, tz), _utc(last + timedelta(days=1), tz)
    db = _open(path)
    try:
        if not db.execute("SELECT COUNT(*) FROM journeys WHERE site = ?",
                          (site,)).fetchone()[0]:
            return None
        conv = (f"WITH conv AS (SELECT vid, MIN(at) AS at FROM conversions WHERE site = ? AND "
                f"test = 0 AND vid IS NOT NULL AND stage IN {_fin()} AND at >= ? AND at < ? "
                f"GROUP BY vid) ")
        a = (site, lo, hi, site)
        converting = db.execute(conv + "SELECT COUNT(DISTINCT c.vid) FROM conv c JOIN journeys "
                                "j ON j.site = ? AND j.vid = c.vid AND j.at <= c.at",
                                a).fetchone()[0]
        mine = dict(db.execute(conv + "SELECT j.path, COUNT(DISTINCT c.vid) FROM conv c JOIN "
                               "journeys j ON j.site = ? AND j.vid = c.vid AND j.at <= c.at "
                               "GROUP BY j.path", a).fetchall())
        rest = ("FROM journeys WHERE site = ? AND at >= ? AND at < ? AND vid NOT IN "
                "(SELECT vid FROM conv)")
        b = (site, lo, hi, site, lo, hi)
        other = db.execute(conv + f"SELECT COUNT(DISTINCT vid) {rest}", b).fetchone()[0]
        theirs = dict(db.execute(conv + f"SELECT path, COUNT(DISTINCT vid) {rest} "
                                 f"GROUP BY path", b).fetchall())
    finally:
        db.close()
    return {"converting": converting, "other": other,
            "pages": {p: (mine.get(p, 0), theirs.get(p, 0)) for p in set(mine) | set(theirs)}}


def check_pages(path: Path, site: str, tz, first: date, last: date, block) -> list[str]:
    """Problems with conversions.json's pages_before."""
    got = recount_pages(path, site, tz, first, last)
    if got is None or block is None:
        return [] if got is None and block is None else \
            [f"pages_before is {'missing' if block is None else 'shown'} but the SQL count "
             f"{'has' if got is not None else 'has no'} journeys"]
    out = []
    for key in ("converting", "other"):
        if block.get(key) != got[key]:
            out.append(f"pages_before {key}: file {block.get(key)}, SQL recount {got[key]}")
    ranked = sorted(got["pages"], key=lambda p: (-got["pages"][p][0], -got["pages"][p][1], p))
    if [r[0] for r in block.get("pages") or []] != ranked[:TOP]:
        out.append("pages_before: the pages listed are not the SQL recount's top pages")
    for path_, c, o in block.get("pages") or []:
        if got["pages"].get(path_) != (c, o):
            out.append(f"pages_before {path_}: file {c}/{o}, SQL recount "
                       f"{got['pages'].get(path_)}")
    return out
