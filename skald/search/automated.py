"""Likely-automated searches (SKALD-75): Search Console queries that look like
rank-tracking tools, AI agents or scrapers running Google searches rather than
people, from the stored query rows only (`search_days`, search/days.py).
Nothing is deleted, hidden or recounted: a query gets a mark and the Search tab
gives a second, people-only figure beside the first. The words say "likely",
never "bot": Google gives no way to know who searched.

A query is marked over the WINDOW days up to the newest stored day (one
judgement for every period and drawer, so a mark never flips between screens)
when either rule holds:

  "burst"   shown a lot, almost never clicked, and in bursts:
              - its average position is FLOOR's last line or better (page two
                at worst), and
              - its clicks are under UNDER of what a deliberately low floor of
                people's click rate at that position expects (FLOOR: well under
                the usual rates people give a result there), with that floor
                expecting FLOOR_CLICKS or more clicks (enough showings to judge),
                and
              - BUSY_SHARE or more of its showings came on its busiest days:
                the busiest tenth (BUSY_PART) of the window's stored days, at
                least BUSY_MIN days.
            A steady search people make and click elsewhere (another brand's
            name) is not bursty, so it is not marked.
  "long"    LONG_WORDS or more words, shown LONG_SHOWN or more times, never
            clicked: the phrasing of an AI agent's or a tool's search
            ("evaluate the ... company ... on ..."), rare from people.

marks(stored, first, last) ->
  first, last     the window (Google's own days)
  days            stored days with a query table in it
  rules           every number used here, so the tab can say them
  queries         {query: [why, clicks, impressions, position, expect, busy]}
                  expect: the floor's clicks (null for "long"); busy: the
                  share of its showings on its busiest days (null for "long")

people(stored, days, marked) -> the period's figures with and without the
marked queries: the day totals (`total`) less each marked query's rows on
those days. A marked query below a day's top list counts in "(all others)"
there and cannot be taken out, so "people only" can still hold some of it
(`folded_days` says on how many days that can be).

Second road: audit_search_auto.py, by SQL over the stored JSON.
"""
from __future__ import annotations

from datetime import date, timedelta

WINDOW = 90
FLOOR = ((3.0, 0.003), (6.0, 0.0015), (10.0, 0.0006), (20.0, 0.00015))
FLOOR_CLICKS = 5
UNDER = 0.5
BUSY_SHARE = 0.5
BUSY_PART = 0.1
BUSY_MIN = 3
LONG_WORDS = 9
LONG_SHOWN = 20
WHY = ("burst", "long")


def floor_of(position) -> float | None:
    """The low floor of people's click rate at an average position; None past page two."""
    if position is None:
        return None
    for up_to, rate in FLOOR:
        if position <= up_to:
            return rate
    return None


def words(query) -> int:
    return len(str(query).split())


def busy_days(stored_days: int) -> int:
    return max(BUSY_MIN, round(stored_days * BUSY_PART))


def rules() -> dict:
    return {"window": WINDOW, "floor": [list(x) for x in FLOOR], "floor_clicks": FLOOR_CLICKS,
            "under": UNDER, "busy_share": BUSY_SHARE, "busy_part": BUSY_PART,
            "busy_min": BUSY_MIN, "long_words": LONG_WORDS, "long_shown": LONG_SHOWN}


def judge(query, clicks, shown, position, per_day: list, stored_days: int):
    """[why, expect, busy] when the query is marked, else None (module doc)."""
    if words(query) >= LONG_WORDS and shown >= LONG_SHOWN and clicks == 0:
        return ["long", None, None]
    rate = floor_of(position)
    if rate is None or not shown:
        return None
    expect = shown * rate
    if expect < FLOOR_CLICKS or clicks >= expect * UNDER:
        return None
    top = sorted(per_day, reverse=True)[:busy_days(stored_days)]
    busy = sum(top) / shown
    if busy < BUSY_SHARE:
        return None
    return ["burst", round(expect, 1), round(busy, 4)]


def marks(stored: dict, first: date, last: date) -> dict:
    span = [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    have = [d for d in span if "query" in (stored.get(d) or {})]
    sums: dict = {}
    per_day: dict = {}
    for d in have:
        for key, c, i, p in stored[d]["query"].get("rows") or []:
            got = sums.setdefault(key, [0, 0, 0.0, 0])
            got[0] += c
            got[1] += i
            if p is not None and i:
                got[2] += p * i
                got[3] += i
            per_day.setdefault(key, []).append(i)
    out = {}
    for key, (c, i, w, seen) in sums.items():
        pos = round(w / seen, 2) if seen else None
        got = judge(key, c, i, pos, per_day[key], len(have))
        if got:
            out[key] = [got[0], _clean(c), _clean(i), pos, got[1], got[2]]
    return {"first": first.isoformat(), "last": last.isoformat(), "days": len(have),
            "rules": rules(), "queries": dict(sorted(out.items()))}


def for_window(stored: dict, last: str | None) -> dict | None:
    """The marks over the WINDOW days up to `last` (the newest stored day)."""
    if not last:
        return None
    end = date.fromisoformat(last)
    return marks(stored, end - timedelta(days=WINDOW - 1), end)


def _clean(n):
    return int(n) if float(n).is_integer() else round(float(n), 2)


def people(stored: dict, days: list[str], marked: dict) -> dict:
    """All and people-only clicks, impressions and CTR over `days` (module doc)."""
    c = i = mc = mi = 0
    hit: set = set()
    folded = 0
    for d in days:
        t = ((stored.get(d) or {}).get("total") or {}).get("total") or {}
        c += t.get("clicks") or 0
        i += t.get("impressions") or 0
        blob = (stored.get(d) or {}).get("query") or {}
        for key, rc, ri, _p in blob.get("rows") or []:
            if key in marked:
                mc += rc
                mi += ri
                hit.add(key)
        if marked and (blob.get("others") or {}).get("rows"):
            folded += 1
    pc, pi = c - mc, i - mi
    return {"clicks": _clean(c), "impressions": _clean(i), "ctr": _ctr(c, i),
            "marked": len(hit), "marked_clicks": _clean(mc), "marked_impressions": _clean(mi),
            "people_clicks": _clean(pc), "people_impressions": _clean(pi),
            "people_ctr": _ctr(pc, pi), "folded_days": folded}


def _ctr(c, i):
    return round(c / i, 6) if i else None
