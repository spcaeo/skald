"""The second road for the likely-automated searches (SKALD-75,
search/automated.py) and the people-only figures beside them.

Run by audit_search.daily for a site with Search Console connected. It works
the marks out again by SQL over the stored JSON (SQLite's json_each over
`search_days`), never through search/days.py's reading or search/automated.py's
sums, and compares them with what the Search tab is given:

  marks    the window: the WINDOW days up to the newest day with a `total`
           row; each query's clicks, impressions, impression-weighted
           position and its impressions per day, summed by SQL over the days
           with a query table; the three rules applied to those sums, and
           "operator" (SKALD-77) also to every query key of the longest
           period's days before the window (its own reading of the operator
           names: a name, a colon, then a value; or two quoted phrases with
           "or" between)
  people   per period of the tab (reports.PERIODS): the `total` rows' clicks
           and impressions summed by SQL, the marked queries' rows summed by
           SQL over the same days and taken off; days whose query table had
           rows in "(all others)" counted
  rows     every tracked query (Positions) and every opportunity carries the
           mark this road gives it

It shares only the rules' names and numbers with automated.py (and the periods
with reports.py). A problem is a figure the tab shows that this road does not
give.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from .search.automated import (BUSY_MIN, BUSY_PART, BUSY_SHARE, FLOOR, FLOOR_CLICKS,
                               DATED, LONG_SHOWN, LONG_WORDS, OPERATORS, UNDER, WINDOW)
from .search.reports import PERIODS

TOL = 0.011

QUERIES = """
SELECT json_extract(r.value, '$[0]'),
       SUM(json_extract(r.value, '$[1]')), SUM(json_extract(r.value, '$[2]')),
       SUM(CASE WHEN json_extract(r.value, '$[3]') IS NOT NULL
                 AND json_extract(r.value, '$[2]') > 0
                THEN json_extract(r.value, '$[3]') * json_extract(r.value, '$[2]') ELSE 0 END),
       SUM(CASE WHEN json_extract(r.value, '$[3]') IS NOT NULL
                 AND json_extract(r.value, '$[2]') > 0
                THEN json_extract(r.value, '$[2]') ELSE 0 END),
       GROUP_CONCAT(json_extract(r.value, '$[2]'))
  FROM search_days AS d, json_each(d.data, '$.rows') AS r
 WHERE d.site = ? AND d.engine = 'google' AND d.kind = 'query' AND d.day BETWEEN ? AND ?
 GROUP BY 1
"""


def _newest(db, site: str) -> str | None:
    row = db.execute("SELECT MAX(day) FROM search_days WHERE site = ? AND engine = 'google' "
                     "AND kind = 'total'", (site,)).fetchone()
    return row[0] if row and row[0] else None


def _uses_operator(query) -> bool:
    """Its own reading: each word (and the part after a leading "-", "+" or "(") as
    name:value with a name from OPERATORS; or '"..." or "..."'."""
    text = str(query or "")
    for word in text.split():
        word = word.lstrip("-+(")
        name, colon, value = word.partition(":")
        if not colon or not value or value.startswith(":") or name.lower() not in OPERATORS:
            continue
        if name.lower() not in DATED or value[0].isdigit():
            return True
    return re.search(r'"[^"]+"\s+or\s+"[^"]+"', text, re.I) is not None


def _rate(position):
    for up_to, rate in FLOOR:
        if position <= up_to:
            return rate
    return None


def recount_marks(db, site: str) -> dict | None:
    """{"first", "last", "days", "queries": {query: (why, clicks, impressions,
    position)}} by SQL; None when nothing is stored."""
    last_s = _newest(db, site)
    if last_s is None:
        return None
    last = date.fromisoformat(last_s)
    first = (last - timedelta(days=WINDOW - 1)).isoformat()
    days = db.execute("SELECT COUNT(DISTINCT day) FROM search_days WHERE site = ? AND "
                      "engine = 'google' AND kind = 'query' AND day BETWEEN ? AND ?",
                      (site, first, last_s)).fetchone()[0]
    busiest = max(BUSY_MIN, round(days * BUSY_PART))
    out = {}
    for query, c, i, w, s, each in db.execute(QUERIES, (site, first, last_s)):
        position = round(w / s, 2) if s else None
        if _uses_operator(query):
            out[query] = ("operator", c, i, position)
            continue
        if len(str(query).split()) >= LONG_WORDS and i >= LONG_SHOWN and c == 0:
            out[query] = ("long", c, i, position)
            continue
        if position is None or not i:
            continue
        rate = _rate(position)
        if rate is None or i * rate < FLOOR_CLICKS or c >= i * rate * UNDER:
            continue
        per_day = sorted((float(x) for x in str(each).split(",")), reverse=True)
        if sum(per_day[:busiest]) / i >= BUSY_SHARE:
            out[query] = ("burst", c, i, position)
    oldest = (last - timedelta(days=max(PERIODS) - 1)).isoformat()
    for (query,) in db.execute(
            "SELECT DISTINCT json_extract(r.value, '$[0]') FROM search_days AS d, "
            "json_each(d.data, '$.rows') AS r WHERE d.site = ? AND d.engine = 'google' "
            "AND d.kind = 'query' AND d.day >= ? AND d.day < ?", (site, oldest, first)):
        if query not in out and _uses_operator(query):
            out[query] = ("operator", None, None, None)
    return {"first": first, "last": last_s, "days": days, "queries": out}


def recount_people(db, site: str, marked: dict) -> dict:
    """{str(N): (clicks, impressions, marked clicks, marked impressions, marked
    queries seen, folded days)} by SQL."""
    last = date.fromisoformat(_newest(db, site))
    out = {}
    for n in PERIODS:
        first, last_s = (last - timedelta(days=n - 1)).isoformat(), last.isoformat()
        c, i = db.execute(
            "SELECT COALESCE(SUM(json_extract(data, '$.total.clicks')), 0), "
            "COALESCE(SUM(json_extract(data, '$.total.impressions')), 0) FROM search_days "
            "WHERE site = ? AND engine = 'google' AND kind = 'total' AND day BETWEEN ? AND ?",
            (site, first, last_s)).fetchone()
        mc = mi = 0
        seen = set()
        for query, qc, qi, *_ in db.execute(
                QUERIES.replace("d.kind = 'query' AND",
                                "d.kind = 'query' AND d.day IN (SELECT t.day FROM search_days "
                                "AS t WHERE t.site = d.site AND t.engine = 'google' AND "
                                "t.kind = 'total') AND"), (site, first, last_s)):
            if query in marked:
                mc += qc
                mi += qi
                seen.add(query)
        folded = 0
        if marked:
            folded = db.execute(
                "SELECT COUNT(*) FROM search_days AS d WHERE d.site = ? AND d.engine = 'google' "
                "AND d.kind = 'query' AND d.day BETWEEN ? AND ? AND "
                "COALESCE(json_extract(d.data, '$.others.rows'), 0) > 0 AND d.day IN "
                "(SELECT t.day FROM search_days AS t WHERE t.site = d.site AND "
                "t.engine = 'google' AND t.kind = 'total')", (site, first, last_s)).fetchone()[0]
        out[str(n)] = (c, i, mc, mi, len(seen), folded)
    return out


def _close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= TOL


def compare(auto: dict | None, periods: dict, counted: dict | None, people: dict) -> list[str]:
    out = []
    if counted is None:
        return [] if not auto else ["search marks: shown, but nothing is stored"]
    if auto is None:
        return ["search marks: not shown, recount has a window"]
    if (auto["first"], auto["last"], auto["days"]) != (counted["first"], counted["last"],
                                                       counted["days"]):
        out.append(f"search marks: window {auto['first']}..{auto['last']} ({auto['days']} days), "
                   f"recount {counted['first']}..{counted['last']} ({counted['days']})")
    shown, want = auto.get("queries") or {}, counted["queries"]
    if set(shown) != set(want):
        extra = sorted(set(shown) - set(want))[:3]
        missing = sorted(set(want) - set(shown))[:3]
        out.append(f"search marks: {len(shown)} marked, recount {len(want)} (only shown: "
                   f"{extra}, only recounted: {missing})")
    for q in sorted(set(shown) & set(want)):
        a, b = shown[q], want[q]
        if a[0] != b[0] or not (_close(a[1], b[1]) and _close(a[2], b[2]) and _close(a[3], b[3])):
            out.append(f"search marks {q!r}: shown {a[:4]}, recount {list(b)}")
            break
    for n, got in sorted(periods.items(), key=lambda kv: int(kv[0])):
        p = got.get("people")
        if p is None:
            out.append(f"search people {n} days: not shown")
            continue
        c, i, mc, mi, k, folded = people[n]
        pc, pi = c - mc, i - mi
        if not all(_close(x, y) for x, y in ((p["clicks"], c), (p["impressions"], i),
                                             (p["marked_clicks"], mc),
                                             (p["marked_impressions"], mi),
                                             (p["people_clicks"], pc),
                                             (p["people_impressions"], pi))) \
                or p["marked"] != k or p["folded_days"] != folded:
            out.append(f"search people {n} days: shown {p['clicks']}/{p['impressions']} less "
                       f"{p['marked_clicks']}/{p['marked_impressions']} ({p['marked']} queries, "
                       f"{p['folded_days']} folded days), recount {c}/{i} less {mc}/{mi} "
                       f"({k}, {folded})")
        want_ctr = round(pc / pi, 6) if pi else None
        if (p["people_ctr"] is None) != (want_ctr is None) or (
                want_ctr is not None and abs(p["people_ctr"] - want_ctr) > 1e-6):
            out.append(f"search people {n} days: people-only CTR {p['people_ctr']}, recount "
                       f"{want_ctr}")
        for r in (got.get("positions") or {}).get("query", {}).get("rows") or []:
            mark = (want.get(r["key"]) or (None,))[0]
            if r.get("auto") != mark:
                out.append(f"search positions {n} days {r['key']!r}: mark {r.get('auto')!r}, "
                           f"recount {mark!r}")
                break
        for r in (got.get("opportunities") or {}).get("rows") or []:
            mark = (want.get(r["query"]) or (None,))[0]
            if r.get("auto") != mark:
                out.append(f"search opportunities {n} days {r['query']!r}: mark "
                           f"{r.get('auto')!r}, recount {mark!r}")
                break
    return out


def check(db, site: str) -> list[str]:
    """The tab's marks and people-only figures against the recount."""
    from .search import automated, days as sd, reports
    try:
        summary = sd.summary(db, site, "google")
        if not summary["days"]:
            return []
        last = date.fromisoformat(summary["last"])
        stored, _ = sd.read(db, site, "google", last - timedelta(days=max(PERIODS) - 1), last,
                            ("query",))
        auto = automated.for_window(stored, summary["last"])
        periods = reports.for_site(db, site)
    except Exception as why:            # noqa: BLE001 - a crash is a finding, said plainly
        return [f"search marks: could not be worked out ({type(why).__name__}: {why})"]
    counted = recount_marks(db, site)
    if counted is None:
        return []
    return compare(auto, periods, counted, recount_people(db, site, counted["queries"]))
