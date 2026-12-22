"""SKALD-116: a short site-wide outage as one line, not as every address it hit.

When a site is down for some minutes, every page asked for in those minutes answers 5xx, and
the server-errors to-do listed each of them as if each page were broken. The day's log is now
also counted by minute (aggregate.Tally: Totals.error_minutes, Totals.minute_hits), and kept in
history's counts, for days that had a 5xx only (DATA-CONTRACT.md):

  server_error_minute       name "HH:MM path": the 5xx in that minute (the site's own time),
                            every group but ours: the same 5xx as server_error_page, so a day's
                            rows add up to its server_error_page rows
  server_error_minute_hits  name "HH:MM": every request (every group but ours) in each minute
                            that had a 5xx

A day with more than ROWS_MOST minute rows keeps none, and a day collected before this kept
none either: its errors stay listed by address, as before.

An outage (the thresholds are todos.LIMITS, passed in as `limits`):
  * a minute is failing when it had at least outage_minute_errors 5xx and they were at least
    outage_low_share of its requests;
  * failing minutes at most outage_gap_minutes apart make one run;
  * a run is an outage when one of its minutes had at least outage_peak_errors 5xx that were at
    least outage_high_share of its requests, and its minutes (first to last, every 5xx in them)
    had at least outage_min_errors 5xx on at least outage_min_paths addresses.
Times are the site's own, as the day was stored: on the night the clocks go back the repeated
hour's minutes are counted together, and an outage over midnight is two, one on each day.
A scanner that gets 5xx on many addresses while the site answers everyone else is no outage.

Second count: audit_todos.outages_of reads the same rows by its own SQL and finds the outages by
its own code, sharing only the limits and these kind names.
"""
from __future__ import annotations

from collections import Counter

MINUTE_KIND = "server_error_minute"
HITS_KIND = "server_error_minute_hits"
ROWS_MOST = 20000
OTHER = "(all others)"


def count_rows(totals) -> list[tuple[str, str, int]]:
    """The two kinds' rows for store.History.record: none on a day without a 5xx, none on a
    day with more than ROWS_MOST of them (it stays listed by address)."""
    em = getattr(totals, "error_minutes", None)
    if not em or len(em) > ROWS_MOST:
        return []
    rows = [(MINUTE_KIND, f"{m} {path}", int(n)) for (m, path), n in sorted(em.items()) if n]
    rows += [(HITS_KIND, m, int(totals.minute_hits.get(m, 0))) for m in sorted({m for m, _ in em})]
    return rows


def _at(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])


def _hhmm(at: int) -> str:
    return f"{at // 60:02d}:{at % 60:02d}"


def find(minutes: dict[str, list], limits: dict) -> list[dict]:
    """One day's outages from {"HH:MM": [requests, Counter{path: 5xx}]}: each
    {"from", "to", "minutes", "errors", "paths", "by_path": Counter}, earliest first."""
    def failing(m, least, share):
        req, paths = minutes[m]
        n = sum(paths.values())
        return n >= least and n >= share * max(req, n)
    low = sorted((m for m in minutes if failing(m, limits["outage_minute_errors"], limits["outage_low_share"])), key=_at)
    runs: list[list[str]] = []
    for m in low:
        if runs and _at(m) - _at(runs[-1][-1]) <= limits["outage_gap_minutes"]:
            runs[-1].append(m)
        else:
            runs.append([m])
    out = []
    for run in runs:
        if not any(failing(m, limits["outage_peak_errors"], limits["outage_high_share"]) for m in run):
            continue
        first, last = _at(run[0]), _at(run[-1])
        by_path = Counter()
        for m, (_, paths) in minutes.items():
            if first <= _at(m) <= last:
                by_path.update(paths)
        if len(by_path) < limits["outage_min_paths"] or sum(by_path.values()) < limits["outage_min_errors"]:
            continue
        out.append({"from": _hhmm(first), "to": _hhmm(last), "minutes": last - first + 1,
                    "errors": sum(by_path.values()), "paths": len(by_path), "by_path": by_path})
    return out


def day_minutes(history, key: str, days: list[str]) -> dict[str, dict[str, list]]:
    """{day: {"HH:MM": [requests, Counter{path: 5xx}]}} for the days that kept minute rows."""
    out: dict[str, dict[str, list]] = {}
    want = set(days)
    for d, kind, name, n in history.count_rows(key, [MINUTE_KIND, HITS_KIND], days):
        if d not in want:
            continue
        m = out.setdefault(d, {})
        if kind == MINUTE_KIND:
            hhmm, path = name[:5], name[6:]
            m.setdefault(hhmm, [0, Counter()])[1][path] += int(n)
        else:
            m.setdefault(name, [0, Counter()])[0] += int(n)
    return out


def errors_split(history, key: str, days: list[str], limits: dict, groups) -> dict:
    """The server errors of the days with short outages taken apart:
      total      every 5xx (server_error_page), outages included
      by_path    each address's 5xx outside the outages ({OTHER: the folded tail}); on a day
                 without minute rows, all of its 5xx
      by_group   every 5xx by group (status_<group>, name 5xx)
      outages    [{"day", "from", "to", "minutes", "errors", "paths"}], earliest first
      by_day     {day: Counter{address: 5xx outside the outages}}
    An address an outage hit that is folded into the day's (all others) is taken from there."""
    want = set(days)
    page: dict[str, Counter] = {}
    by_group = Counter()
    for d, kind, name, n in history.count_rows(key, ["server_error_page"] + [f"status_{g}" for g in groups], days):
        if d not in want:
            continue
        if kind == "server_error_page":
            page.setdefault(d, Counter())[name] += int(n)
        elif name == "5xx":
            by_group[kind[7:]] += int(n)
    outages, by_day = [], {}
    minutes = day_minutes(history, key, days)
    for d in sorted(page):
        left = Counter(page[d])
        for o in find(minutes.get(d) or {}, limits):
            for path, n in o.pop("by_path").items():
                left[path if path in page[d] and path != OTHER else OTHER] -= n
            outages.append({"day": d, **o})
        by_day[d] = left
    by_path = Counter()
    for left in by_day.values():
        by_path.update({k: v for k, v in left.items()})
    return {"total": sum(sum(c.values()) for c in page.values()), "by_path": +by_path,
            "by_group": by_group, "outages": outages, "by_day": by_day}
