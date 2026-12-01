"""Which sitemap dates are a page's update, and which are the sitemap re-dating
many pages at once (SKALD-82). One rule for every sitemap date Skald shows as an
update mark: the page dates' rows (page_dates.view: the sitemap history copied
in, and each later read) and the sitemap history alone (lifecycle.sitemap_changes,
for a site without page dates). audit_page_dates.py and audit_lastmod.py apply
it again by their own code.

  baseline  the first sitemap date Skald saw for a page (the earliest seen, then
            the earliest day) is where its history starts, not an update: the
            first read of a sitemap dates every page, and a page that is new in
            the sitemap gets its first date when it is published. Another value
            on the baseline's own day, or before it (the sitemap now says an
            older date: no update), is not one either. A page whose oldest
            dates were dropped (the sitemap history keeps the last
            sitemap_dates.CAP) has no baseline left: each of its days is a change.
  a change  each other local day a page's sitemap dates fall on, after the
            baseline's
  re-dated  a day on which at least BULK_MIN pages, and at least BULK_SHARE of
            the pages the sitemap dates (every page with a sitemap date) or
            BULK_PAGES pages, have a change: a theme, plug-in or cache rebuild
            that stamps many pages at once,
            not edits. It is one site event, {"day", "pages", "dated"}, and no
            page gets a mark for it from the sitemap.

Two edges, said so they are not taken for bugs: page dates' rows keep a value
that came back (A, then B, then A again) as first seen when it came back, so B
can become that page's baseline there (a flapping date, not an edit); and a
sitemap history holding exactly CAP dates of a page is taken as cut, its oldest
kept date a change.

A page's own date (structured data, meta tags, a date tag) is never judged here:
it is always a mark. A sitemap date on a day the page itself dates joins that
mark as a second source. Kept sitemap dates are never changed or dropped: the
rule decides only what is drawn (and what the before-and-after figures count).
"""
from __future__ import annotations

from collections import Counter

BULK_SHARE = 0.05
BULK_MIN = 10
BULK_PAGES = 100


def is_bulk(pages: int, dated: int) -> bool:
    """True when `pages` changed on one day out of `dated` is the sitemap re-dating."""
    return pages >= BULK_MIN and (pages >= BULK_SHARE * dated or pages >= BULK_PAGES)


def judge(seen: dict, cut=frozenset()) -> tuple[dict, list]:
    """`seen`: {page: [(day, seen), ...]}, each sitemap date a page had as its
    local day, with when Skald first saw it (text that sorts in time order);
    `cut`: the pages whose oldest dates were dropped (no baseline).
    ({page: {day: other pages changed that day}} for the days that are marks,
    [{"day", "pages", "dated"}] the re-dated days, oldest first)."""
    dated = 0
    changed: dict[str, set] = {}
    for page, pairs in seen.items():
        pairs = [(str(d), str(s)) for d, s in pairs if d]
        if not pairs:
            continue
        dated += 1
        base = "" if page in cut else min(pairs, key=lambda x: (x[1], x[0]))[0]
        days = {d for d, _ in pairs if d > base}
        if days:
            changed[page] = days
    count = Counter(d for days in changed.values() for d in days)
    bulk = {d for d, n in count.items() if is_bulk(n, dated)}
    marks = {p: {d: count[d] - 1 for d in sorted(days) if d not in bulk}
             for p, days in changed.items()}
    return ({p: m for p, m in marks.items() if m},
            [{"day": d, "pages": count[d], "dated": dated} for d in sorted(bulk)])
