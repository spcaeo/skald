"""Shared data for the Search drill-down tests (SKALD-73, 74, 75): 28 days of
Search Console rows written as the sync writes them (search/days.fold, write),
shaped like the cases in GitHub #124 and #125 with example hosts only.

  - "monday vs asana": shown in a three-day burst, one click (likely automated);
    its main page moves from /blog/monday-vs-asana/ to /compare/monday-vs-asana/
  - "steady brand": shown as much every day, almost never clicked: not bursty,
    so not marked (a search people make for another site)
  - "evaluate the b2b buyer company clickup on digital workplace": nine words,
    shown 30 times, never clicked (likely automated)
  - "clickup review": the review page, its two section links, its language
    copy (/en-us/...) and its old address (/blog/clickup-review/)
  - "falling query": position 2 for the first days, 10 for the last (a drop);
    "small move": 40 to 43 (not flagged: under a quarter of 40)
Not a test module.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skald.search import days as sd  # noqa: E402

SITE = "alpha.example"
HOST = "https://www.alpha.example"
FIRST = date(2026, 10, 1)
LAST = date(2026, 10, 28)
PROVISIONAL = {date(2026, 10, 27), date(2026, 10, 28)}
NOW = datetime(2026, 10, 29, 12, tzinfo=timezone.utc)
REVIEW = HOST + "/project/clickup-review/"
LANG = HOST + "/en-us/project/clickup-review/"
OLD = HOST + "/blog/clickup-review/"
CMP_OLD = HOST + "/blog/monday-vs-asana/"
CMP_NEW = HOST + "/compare/monday-vs-asana/"
PRICING = HOST + "/pricing/"
LONG = "evaluate the b2b buyer company clickup on digital workplace"
QP = sd.QP_SEP


def records(day: date) -> list[tuple]:
    """(query, page, clicks, impressions, position) for one day."""
    k = (day - FIRST).days
    out = [("clickup review", REVIEW, 2, 60, 3.0), ("clickup review", REVIEW + "#what-is", 0, 20, 4.0),
           ("clickup review", REVIEW + "#pricing", 0, 10, 5.0), ("clickup review", LANG, 0, 8, 9.0),
           ("clickup review", OLD, 0, 6, 12.0), ("clickup pricing", REVIEW, 1, 30, 6.0),
           ("clickup pricing", PRICING, 1, 20, 4.0),
           ("steady brand", PRICING, 1 if k == 0 else 0, 5000, 5.0),
           ("falling query", PRICING, 1, 40, 2.0 if k < 10 else 10.0),
           ("small move", PRICING, 0, 30, 40.0 if k < 10 else 43.0)]
    shown = 50000 if 19 <= k <= 21 else 100
    out.append(("monday vs asana", CMP_OLD if k < 14 else CMP_NEW, 1 if k == 20 else 0, shown,
                6.0))
    if k < 3:
        out.append((LONG, REVIEW, 0, 10, 4.0))
    return out


def blobs(day: date) -> dict:
    recs = records(day)
    queries: dict = {}
    pages: dict = {}
    pairs = []
    for q, page, c, i, p in recs:
        for key, acc in ((q, queries), (page, pages)):
            got = acc.setdefault(key, [0, 0, 0.0])
            got[0] += c
            got[1] += i
            got[2] += p * i
        pairs.append([f"{q}{QP}{page}", c, i, p])
    clicks = sum(r[2] for r in recs)
    shown = sum(r[3] for r in recs)
    pos = round(sum(r[3] * r[4] for r in recs) / shown, 2)
    total = {"clicks": clicks, "impressions": shown, "position": pos}
    return {
        "total": sd.fold([], total, 0),
        "query": sd.fold([[k, v[0], v[1], round(v[2] / v[1], 2)] for k, v in queries.items()],
                         total, sd.TOP["query"]),
        "page": sd.fold([[k, v[0], v[1], round(v[2] / v[1], 2)] for k, v in pages.items()],
                        total, sd.TOP["page"]),
        "query_page": sd.fold(pairs, total, sd.TOP["query_page"]),
    }


def write(db, site: str = SITE) -> None:
    days, finals = {}, {}
    d = FIRST
    while d <= LAST:
        days[d] = blobs(d)
        finals[d] = d not in PROVISIONAL
        d += timedelta(days=1)
    sd.write(db, site, "google", days, finals, "sc-domain:alpha.example", NOW)
