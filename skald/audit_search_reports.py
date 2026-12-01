"""The second road for Traffic > Search's reports (search/reports.py): new and
lost queries, position tracking, opportunities, and each period's coverage.

Run by audit_search.daily for a site with Search Console connected (so by
run-daily, after the audit). It works every figure out again by SQL over the
stored JSON (SQLite's json_each over `search_days`), never through
search/days.py's reading or search/reports.py's sums, and compares them with
what reports.for_site gives the tab. It shares only the rules' names and
numbers with reports.py (the periods, the bucket sizes, how many rows are
kept, the opportunity thresholds) and the query_page key's separator.

  coverage   days with a `total` row in the period; days before the first
             stored day; the rest missing; days with a row not final
  changes    the newest final day; both windows whole (every day has a query
             row and every row of the day is final); the queries of each
             window summed by SQL; new = in now and not before, lost = the
             other way; ordered by impressions, clicks, query
  positions  every key's sums by SQL over the period, the TRACK most shown;
             each bucket by SQL with the bucket worked out from the day
             (julianday), counted back from the period's last day; a page's
             "#section" addresses added to the page (SKALD-73, by its own
             cut of the key); each bucket's clicks; the trend from the first
             and last TREND_N final buckets with a position (a bucket is final
             when every stored row of its days is); the bands: every query's
             position per bucket, counted per band, and again without the
             queries audit_search_auto marks (SKALD-74)
  opportunities  query sums by SQL, the thresholds applied; the page by SQL
             over query_page, the most shown (then most clicked, then first
             by address)
  earlier    the N days before the period (the tiles' change, SKALD-66): only
             when the period itself is whole; then every earlier day must have
             a `total` row, summed by SQL (position weighted by impressions)

A problem is a figure the tab shows that this road does not give.
"""
from __future__ import annotations

from datetime import date, timedelta

from .search.days import QP_SEP
from .search.reports import (BANDS, BUCKET, FLAG_MOVE, FLAG_SHARE, HIGH, LIST, LOW_CTR,
                             MANY, NEAR, PERIODS, SOME, TRACK, TREND_N)

TOL = 0.011

SUMS = """
SELECT json_extract(r.value, '$[0]'),
       SUM(json_extract(r.value, '$[1]')), SUM(json_extract(r.value, '$[2]')),
       SUM(CASE WHEN json_extract(r.value, '$[3]') IS NOT NULL
                 AND json_extract(r.value, '$[2]') > 0
                THEN json_extract(r.value, '$[3]') * json_extract(r.value, '$[2]') ELSE 0 END),
       SUM(CASE WHEN json_extract(r.value, '$[3]') IS NOT NULL
                 AND json_extract(r.value, '$[2]') > 0
                THEN json_extract(r.value, '$[2]') ELSE 0 END){extra}
  FROM search_days AS d, json_each(d.data, '$.rows') AS r
 WHERE d.site = ? AND d.engine = 'google' AND d.kind = ? AND d.day BETWEEN ? AND ?
 GROUP BY 1{group}
"""


def _cut(kind, key) -> str:
    """A page's address up to its "#" (SKALD-73); a query_page key's page part too."""
    key = str(key)
    start = key.find(QP_SEP) if kind == "query_page" else 0 if kind == "page" else -1
    if start < 0:
        return key
    mark = key.find("#", start)
    return key if mark < 0 else key[:mark]


def _add(out: dict, key, v) -> None:
    got = out.get(key)
    out[key] = v if got is None else tuple(a + b for a, b in zip(got, v))


def _sums(db, site, kind, first, last) -> dict:
    out: dict = {}
    for k, c, i, w, s in db.execute(SUMS.format(extra="", group=""), (site, kind, first, last)):
        _add(out, _cut(kind, k), (c, i, w, s))
    return out


def _sums_by_bucket(db, site, kind, first, last, size) -> dict:
    """{(key, bucket counted back from `last`): sums}."""
    extra = f", CAST((julianday('{last}') - julianday(d.day)) / {int(size)} AS INTEGER)"
    out: dict = {}
    for k, c, i, w, s, b in db.execute(SUMS.format(extra=extra, group=", 6"),
                                       (site, kind, first, last)):
        _add(out, (_cut(kind, k), b), (c, i, w, s))
    return out


def _p(w, s):
    return w / s if s else None


def _r(v):
    return None if v is None else round(v, 2)


def _ctr(c, i):
    return c / i if i else None


def _close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= TOL


def _day(d: date) -> str:
    return d.isoformat()


def recount(db, site: str, marked: dict | None = None) -> dict:
    """{str(N): {"coverage", "changes", "positions", "opportunities"}} by SQL."""
    last_row = db.execute("SELECT MIN(day), MAX(day) FROM search_days WHERE site = ? AND "
                          "engine = 'google' AND kind = 'total'", (site,)).fetchone()
    if not last_row or not last_row[1]:
        return {}
    history_first, last_s = last_row
    last = date.fromisoformat(last_s)
    window = _day(last - timedelta(days=max(PERIODS) - 1))
    # a day is final when every row stored for it is final
    day_final = {d: bool(f) for d, f in db.execute(
        "SELECT day, MIN(final) FROM search_days WHERE site = ? AND engine = 'google' "
        "AND day BETWEEN ? AND ? GROUP BY day", (site, window, last_s))}
    totals = {d: i for d, i in db.execute(
        "SELECT day, json_extract(data, '$.total.impressions') FROM search_days WHERE "
        "site = ? AND engine = 'google' AND kind = 'total' AND day BETWEEN ? AND ?",
        (site, window, last_s))}
    with_query = {d: o for d, o in db.execute(
        "SELECT day, json_extract(data, '$.others.rows') FROM search_days WHERE site = ? AND "
        "engine = 'google' AND kind = 'query' AND day BETWEEN ? AND ?", (site, window, last_s))}
    with_qp = {d for (d,) in db.execute(
        "SELECT day FROM search_days WHERE site = ? AND engine = 'google' AND "
        "kind = 'query_page' AND day BETWEEN ? AND ?", (site, window, last_s))}
    finals = [d for d in totals if day_final.get(d)]
    last_final = max(finals) if finals else None
    out = {}
    for n in PERIODS:
        first = last - timedelta(days=n - 1)
        days = [_day(first + timedelta(days=i)) for i in range(n)]
        have = [d for d in days if d in totals]
        before = [d for d in days if d < history_first]
        got = {"coverage": {
            "stored": len(have), "before_history": len(before),
            "missing": [d for d in days if d not in totals and d >= history_first],
            "provisional": [d for d in have if not day_final.get(d)],
            "empty": bool(have) and not sum(totals[d] or 0 for d in have)}}
        got["earlier"] = _earlier(db, site, n, first, len(have) == n, day_final)
        got["changes"] = _changes(db, site, n, last_final, day_final, with_query)
        got["positions"] = _positions(db, site, n, first, last, day_final, marked or {})
        got["opportunities"] = _opportunities(db, site, days, with_query, with_qp)
        out[str(n)] = got
    return out


EARLIER = """
SELECT COUNT(*), SUM(json_extract(data, '$.total.clicks')),
       SUM(json_extract(data, '$.total.impressions')),
       SUM(CASE WHEN json_extract(data, '$.total.position') IS NOT NULL
                 AND json_extract(data, '$.total.impressions') > 0
                THEN json_extract(data, '$.total.position') * json_extract(data, '$.total.impressions')
                ELSE 0 END),
       SUM(CASE WHEN json_extract(data, '$.total.position') IS NOT NULL
                 AND json_extract(data, '$.total.impressions') > 0
                THEN json_extract(data, '$.total.impressions') ELSE 0 END),
       GROUP_CONCAT(day)
  FROM search_days WHERE site = ? AND engine = 'google' AND kind = 'total' AND day BETWEEN ? AND ?
"""


def _earlier(db, site, n, first, whole, day_final) -> dict:
    if n >= max(PERIODS):
        return {"state": "too_long"}
    a, b = _day(first - timedelta(days=n)), _day(first - timedelta(days=1))
    if not whole:
        return {"state": "now_short", "first": a, "last": b}
    k, c, i, w, s, days = db.execute(EARLIER, (site, a, b)).fetchone()
    if k < n:
        return {"state": "short", "first": a, "last": b, "missing": n - k}
    return {"state": "ok", "first": a, "last": b, "clicks": c or 0, "impressions": i or 0,
            "ctr": _ctr(c or 0, i or 0), "position": _r(_p(w or 0, s or 0)),
            "provisional": sorted(d for d in (days or "").split(",") if not day_final.get(d))}


def _listed(sums: dict) -> list:
    rows = [(k, v[0], v[1], _p(v[2], v[3])) for k, v in sums.items()]
    rows.sort(key=lambda r: (-r[2], -r[1], r[0]))
    return rows


def _changes(db, site, n, last_final, day_final, with_query) -> dict:
    if n >= max(PERIODS):
        return {"state": "too_long"}
    if last_final is None:
        return {"state": "no_final"}
    end = date.fromisoformat(last_final)
    now = (_day(end - timedelta(days=n - 1)), _day(end))
    before = (_day(end - timedelta(days=2 * n - 1)), _day(end - timedelta(days=n)))
    whole = sum(1 for d, f in day_final.items()
                if before[0] <= d <= now[1] and f and d in with_query)
    if whole != 2 * n:
        return {"state": "short", "need_from": before[0]}
    cur, old = _sums(db, site, "query", *now), _sums(db, site, "query", *before)
    folded = sum(1 for d, o in with_query.items() if before[0] <= d <= now[1] and o)
    new = _listed({k: v for k, v in cur.items() if k not in old})
    lost = _listed({k: v for k, v in old.items() if k not in cur})
    return {"state": "ok", "now": now, "before": before, "new": new, "lost": lost,
            "queries_now": len(cur), "queries_before": len(old), "folded_days": folded}


def _band(pos) -> int:
    at = 0
    while at < len(BANDS) and pos > BANDS[at]:
        at += 1
    return at


def _trend(points, final_bucket) -> tuple | None:
    seen = [p for p, f in zip(points, final_bucket) if p is not None and f]
    if len(seen) < 2 * TREND_N:
        return None
    a, b = round(sum(seen[:TREND_N]) / TREND_N, 2), round(sum(seen[-TREND_N:]) / TREND_N, 2)
    move = round(a - b, 2)
    if abs(move) < FLAG_MOVE or abs(move) < FLAG_SHARE * min(a, b):
        return (a, b, move, None)
    return (a, b, move, "climb" if move > 0 else "drop")


EDGE = 0.006          # a position this close to a band's edge may round either way


def _bands_agree(shown, want, edge) -> bool:
    """The same counts, or differences no larger than the positions at an edge allow."""
    if shown is None or want is None:
        return shown == want
    for name in ("all", "people"):
        a, b = shown.get(name) or [], want.get(name) or []
        if len(a) != len(b):
            return False
        for i, (x, y) in enumerate(zip(a, b)):
            off = sum(abs(p - q) for p, q in zip(x, y))
            if off > 2 * ((edge or {}).get(name) or [0] * len(b))[i]:
                return False
    return True


def _flag_edge(trend) -> bool:
    """A move a hair from a flag's line: either flag is right."""
    a, b, move, _ = trend
    return abs(abs(move) - FLAG_MOVE) <= TOL or abs(abs(move) - FLAG_SHARE * min(a, b)) <= TOL


def _positions(db, site, n, first, last, day_final, marked) -> dict:
    size = BUCKET[n]
    k = -(-n // size)
    out = {"buckets": k}
    # oldest first: bucket k-1 counted back is the oldest; final when every stored day is
    final_bucket = []
    for b in range(k - 1, -1, -1):
        span = [_day(last - timedelta(days=b * size + j)) for j in range(size)
                if last - timedelta(days=b * size + j) >= first]
        final_bucket.append(all(day_final[d] for d in span if d in day_final))
    for kind in ("query", "page"):
        total = _sums(db, site, kind, _day(first), _day(last))
        keep = sorted(total.items(), key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))[:TRACK]
        cells = _sums_by_bucket(db, site, kind, _day(first), _day(last), size) if total else {}
        if kind == "query":
            every = [[0] * (len(BANDS) + 1) for _ in range(k)]
            people = [[0] * (len(BANDS) + 1) for _ in range(k)]
            # A position a hair from a band's edge may round to either side when the two
            # roads add the same floats in another order: counted, and allowed for.
            edge = {"all": [0] * k, "people": [0] * k}
            for (key, b), (_c, _i, w, s) in cells.items():
                if not s:
                    continue
                at = _band(_r(_p(w, s)))
                near = any(abs(_p(w, s) - e) < EDGE for e in BANDS)
                every[k - 1 - b][at] += 1
                edge["all"][k - 1 - b] += near
                if key not in marked:
                    people[k - 1 - b][at] += 1
                    edge["people"][k - 1 - b] += near
            out["bands"] = {"all": every, "people": people}
            out["bands_edge"] = edge
        rows = []
        for key, v in keep:
            got = [cells.get((key, b)) for b in range(k - 1, -1, -1)]
            points = [_r(_p(*c[2:])) if c else None for c in got]
            clicked = [c[0] if c else None for c in got]
            rows.append((key, v[0], v[1], _r(_p(v[2], v[3])), points, clicked,
                         _trend(points, final_bucket)))
        out[kind] = {"keys": len(total), "rows": rows}
    return out


def _opportunities(db, site, days, with_query, with_qp) -> dict:
    have = [d for d in days if d in with_query]
    pages = [d for d in days if d in with_qp]
    many, some = max(MANY[0], MANY[1] * len(have)), max(SOME[0], SOME[1] * len(have))
    best: dict = {}
    if pages:
        pairs = _sums(db, site, "query_page", pages[0], pages[-1])
        for key, (c, i, _w, _s) in sorted(pairs.items(), key=lambda kv: (-kv[1][1], -kv[1][0],
                                                                          kv[0])):
            query, _, page = str(key).partition(QP_SEP)
            best.setdefault(query, page)
    found = []
    if have:
        for key, (c, i, w, s) in _sums(db, site, "query", have[0], have[-1]).items():
            ctr, pos = _ctr(c, i), _r(_p(w, s))
            ctr = None if ctr is None else round(ctr, 4)
            if pos is None:
                continue
            if NEAR[0] <= pos <= NEAR[1] and i >= some:
                rule = "near"
            elif pos < HIGH and i >= many and ctr is not None and ctr < LOW_CTR:
                rule = "low_ctr"
            else:
                continue
            found.append((key, rule, c, i, pos, best.get(key)))
    found.sort(key=lambda r: (-r[3], -r[2], r[0]))
    return {"rows": found, "many": many, "some": some}


# ------------------------------------------------------------------- compare

def compare(shown: dict, counted: dict) -> list[str]:
    """What the tab shows (reports.for_site) against the recount."""
    out = []
    if set(shown) != set(counted):
        return [f"search reports: periods {sorted(shown)} shown, {sorted(counted)} recounted"]
    for n in sorted(counted, key=int):
        a, b = shown[n], counted[n]
        where = f"search reports {n} days"
        cov = a["coverage"]
        for f in ("stored", "before_history", "missing", "provisional", "empty"):
            if cov.get(f) != b["coverage"][f]:
                out.append(f"{where}: coverage {f} {cov.get(f)!r}, recount {b['coverage'][f]!r}")
        out += _compare_earlier(where, a.get("earlier"), b["earlier"])
        out += _compare_changes(where, a["changes"], b["changes"])
        out += _compare_positions(where, a["positions"], b["positions"])
        out += _compare_opps(where, a["opportunities"], b["opportunities"])
    return out


def _rows_differ(shown_rows, counted_rows) -> str | None:
    for x, y in zip(shown_rows, counted_rows):
        if x[0] != y[0] or not (_close(x[1], y[1]) and _close(x[2], y[2])
                                and _close(x[4], _r(y[3]))):
            return f"{x[0]!r}: shown {x[1:3] + [x[4]]}, recount {[y[1], y[2], _r(y[3])]}"
    return None


def _compare_earlier(where, a, b) -> list[str]:
    if a is None:
        return [f"{where}: the earlier period is not shown, recount {b['state']!r}"]
    if a.get("state") != b["state"] or (a.get("first"), a.get("last")) != (b.get("first"), b.get("last")):
        return [f"{where}: earlier period {a.get('state')!r} {a.get('first')}..{a.get('last')}, "
                f"recount {b['state']!r} {b.get('first')}..{b.get('last')}"]
    if b["state"] == "short" and a.get("missing") != b["missing"]:
        return [f"{where}: earlier period misses {a.get('missing')} days, recount {b['missing']}"]
    if b["state"] != "ok":
        return []
    ctr_a, ctr_b = a.get("ctr"), b["ctr"]
    same_ctr = (ctr_a is None and ctr_b is None) or (
        ctr_a is not None and ctr_b is not None and abs(ctr_a - ctr_b) < 0.0001)
    if not (_close(a.get("clicks"), b["clicks"]) and _close(a.get("impressions"), b["impressions"])
            and _close(a.get("position"), b["position"]) and same_ctr) \
            or a.get("provisional") != b["provisional"]:
        return [f"{where}: earlier period {a.get('clicks')}/{a.get('impressions')}/{a.get('ctr')}/"
                f"{a.get('position')} provisional {a.get('provisional')}, recount {b['clicks']}/"
                f"{b['impressions']}/{ctr_b}/{b['position']} provisional {b['provisional']}"]
    return []


def _compare_changes(where, a, b) -> list[str]:
    if a.get("state") != b["state"]:
        return [f"{where}: new and lost {a.get('state')!r}, recount {b['state']!r}"]
    if b["state"] == "short" and a.get("need_from") != b["need_from"]:
        return [f"{where}: new and lost need days from {a.get('need_from')}, recount "
                f"{b['need_from']}"]
    if b["state"] != "ok":
        return []
    out = []
    if (a["now"]["first"], a["now"]["last"]) != b["now"] or \
            (a["before"]["first"], a["before"]["last"]) != b["before"]:
        out.append(f"{where}: new and lost compare {a['now']} with {a['before']}, recount "
                   f"{b['now']} with {b['before']}")
    for f in ("queries_now", "queries_before", "folded_days"):
        if a.get(f) != b[f]:
            out.append(f"{where}: {f} {a.get(f)}, recount {b[f]}")
    for side in ("new", "lost"):
        got, want = a[side], b[side]
        if got["count"] != len(want) or not _close(got["clicks"], sum(r[1] for r in want)) \
                or not _close(got["impressions"], sum(r[2] for r in want)):
            out.append(f"{where}: {side} queries {got['count']} ({got['clicks']} clicks, "
                       f"{got['impressions']} impressions), recount {len(want)} "
                       f"({sum(r[1] for r in want)}, {sum(r[2] for r in want)})")
        if len(got["rows"]) != min(LIST, len(want)):
            out.append(f"{where}: {side} lists {len(got['rows'])} rows, recount "
                       f"{min(LIST, len(want))}")
        bad = _rows_differ(got["rows"], want)
        if bad:
            out.append(f"{where}: {side} {bad}")
    return out


def _compare_positions(where, a, b) -> list[str]:
    out = []
    if len(a["buckets"]) != b["buckets"]:
        out.append(f"{where}: {len(a['buckets'])} position buckets, recount {b['buckets']}")
    for kind in ("query", "page"):
        got, want = a[kind], b[kind]
        if got["keys"] != want["keys"] or len(got["rows"]) != len(want["rows"]):
            out.append(f"{where}: positions {kind} {got['keys']} keys / {len(got['rows'])} "
                       f"tracked, recount {want['keys']} / {len(want['rows'])}")
            continue
        for x, y in zip(got["rows"], want["rows"]):
            key, clicks, shown, pos, points, clicked, trend = y
            if x["key"] != key or not (_close(x["clicks"], clicks) and _close(x["impressions"], shown)
                                       and _close(x["position"], pos)):
                out.append(f"{where}: positions {kind} {x['key']!r}: shown {x['clicks']}/"
                           f"{x['impressions']}/{x['position']}, recount {key!r} {clicks}/"
                           f"{shown}/{pos}")
                break
            if len(x["points"]) != len(points) or \
                    not all(_close(p, q) for p, q in zip(x["points"], points)):
                out.append(f"{where}: positions {kind} {key!r}: points {x['points']}, "
                           f"recount {points}")
                break
            if len(x.get("clicked") or []) != len(clicked) or \
                    not all(_close(p, q) for p, q in zip(x["clicked"], clicked)):
                out.append(f"{where}: positions {kind} {key!r}: clicks per bucket "
                           f"{x.get('clicked')}, recount {clicked}")
                break
            t = x.get("trend")
            shown_trend = None if t is None else (t["from"], t["to"], t["change"], t["flag"])
            if (shown_trend is None) != (trend is None) or (trend is not None and not (
                    _close(shown_trend[0], trend[0]) and _close(shown_trend[1], trend[1])
                    and _close(shown_trend[2], trend[2])
                    and (shown_trend[3] == trend[3] or _flag_edge(trend)))):
                out.append(f"{where}: positions {kind} {key!r}: trend {shown_trend}, "
                           f"recount {trend}")
                break
    if not _bands_agree(a.get("bands"), b.get("bands"), b.get("bands_edge")):
        out.append(f"{where}: position bands {a.get('bands')}, recount {b.get('bands')}")
    return out


def _compare_opps(where, a, b) -> list[str]:
    out = []
    if (a["rules"]["many"], a["rules"]["some"]) != (b["many"], b["some"]):
        out.append(f"{where}: opportunity floors {a['rules']['many']}/{a['rules']['some']}, "
                   f"recount {b['many']}/{b['some']}")
    want = b["rows"]
    if a["count"] != len(want) or len(a["rows"]) != min(LIST, len(want)):
        return out + [f"{where}: {a['count']} opportunities, recount {len(want)}"]
    for x, y in zip(a["rows"], want):
        key, rule, clicks, shown, pos, page = y
        if (x["query"], x["rule"], x["page"]) != (key, rule, page) or not (
                _close(x["clicks"], clicks) and _close(x["impressions"], shown)
                and _close(x["position"], pos)):
            out.append(f"{where}: opportunity {x['query']!r} {x['rule']} {x['page']!r} "
                       f"{x['clicks']}/{x['impressions']}/{x['position']}, recount {key!r} "
                       f"{rule} {page!r} {clicks}/{shown}/{pos}")
            break
    return out


def check(db, site: str) -> list[str]:
    """The tab's reports against the recount; empty when they match."""
    from .search import reports
    from .audit_search_auto import recount_marks
    try:
        shown = reports.for_site(db, site)
    except Exception as why:            # noqa: BLE001 - a crash is a finding, said plainly
        return [f"search reports: could not be worked out ({type(why).__name__}: {why})"]
    marks = recount_marks(db, site)
    return compare(shown, recount(db, site, (marks or {}).get("queries") or {}))
