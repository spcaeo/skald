"""One page's Google Search figures for Traffic > Pages, the page drawer
(SKALD-64): GET <page>/api/page-search?path=&days= (refresh_server.py).

Nothing new is counted: the figures are mcp/tools_search.figures' over the
stored `search_days` rows, the same the MCP's search_performance gives and
audit_search_pages.py recounts by its own SQL (each day's clicks and
impressions, the countries, the queries). Per answer:

  period   `days` days (1 to MAX_DAYS, default DEFAULT_DAYS) in Google's own
           days (Pacific Time). With `to` (SKALD-77: the drawer's period bar, its
           last day) they end there; when Google has no figures that late yet
           (it has none for today and is two or three days late) they end at its
           newest stored day instead, the same length, and `shifted` says so,
           with `asked_first`/`asked_last` the days asked for and `newest` /
           `newest_final` Google's newest day. Without `to`: up to the newest day
  days     each stored day: clicks, impressions, ctr, position, final; null
           figures on a day the page was not in that day's top list while the
           list was not complete (never 0: not known)
  totals   the sums over the days with figures, `totals_partial` when some
           days had none (`not_in_page_table`)
  before   the same number of days just before: totals only
  queries  the page's TOP_QUERIES largest queries (each day's top query-page
           pairs, summed); countries the page's largest countries;
           queries_named / countries_named what all of the page's stored pairs
           add up to (SKALD-77: the tables say how much of the page they cover)
  addresses each address Google gave for the path (http and https, www and
           none), added up in the figures; the Search tab lists each apart
  address  the path the figures are for: the drawer's own, or, when Search
           Console has no row at all for it in the period, the same path with
           its closing "/" added or taken off, when that one has rows

The Search drawers (SKALD-73) ask with `per`, a Search tab period (7, 28, 90
or 480 days, up to the newest stored day; it wins over `days`), and get
search/drill.page_extra's parts too: the page's section links, how many
searches named it, its other addresses for the same searches (and the
figures added together), before and after each update, the first day Google
showed it, Googlebot's latest fetch and its top searches' positions over the
period's buckets. The Pages drawer gets the same parts over its own days.

{"connected": false} when Search Console has never stored a day for the site.
"""
from __future__ import annotations

from datetime import date, timedelta

DEFAULT_DAYS = 28
MAX_DAYS = 480                          # reports.PERIODS' longest: Search's 16 months
TOP_QUERIES = 200


def _newest(db, site: str) -> date | None:
    row = db.execute("SELECT MAX(day) FROM search_days WHERE site = ? AND engine = 'google' "
                     "AND kind = 'page'", (site,)).fetchone()
    return date.fromisoformat(row[0]) if row and row[0] else None


def _seen(got: dict) -> bool:
    return any(d.get("impressions") for d in got.get("days") or [])


def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value not in (None, "") else None
    except ValueError:
        return None


def answer(db, site: str, path: str, days=DEFAULT_DAYS, per=None, config: dict | None = None,
           tz=None, to=None) -> dict:
    from ..mcp.tools_search import figures
    from . import drill
    path = str(path or "").split("?", 1)[0].split("#", 1)[0]
    if not path.startswith("/") or len(path) > 2000:
        return {"ok": False, "error": "path is a page's path, starting with /"}
    try:
        per = int(per) if per not in (None, "") else None
    except (TypeError, ValueError):
        per = None
    if per not in drill.PERIODS:
        per = None
    try:
        days = per or max(1, min(MAX_DAYS, int(days)))
    except (TypeError, ValueError):
        days = DEFAULT_DAYS
    asked = None if per else _day(to)
    try:
        last = _newest(db, site)
        if per and last is not None:
            # A Search tab period ends where the tab's does: the newest day with a total.
            from . import days as sd
            newest = sd.summary(db, site, "google")["last"]
            last = date.fromisoformat(newest) if newest else last
    except Exception:                    # noqa: BLE001 - an older history: no table
        last = None
    if last is None:
        return {"ok": True, "connected": False, "path": path}
    newest = last
    if asked is not None and asked < last:
        last = asked
    first = last - timedelta(days=days - 1)
    got = figures(db, site, "google", path, first, last, TOP_QUERIES)
    address = path
    if not _seen(got) and path != "/":
        other = path[:-1] if path.endswith("/") else path + "/"
        if _seen(figures(db, site, "google", other, first, last, lite=True)):
            got, address = figures(db, site, "google", other, first, last, TOP_QUERIES), other
    extra = drill.page_extra(db, site, address, first, last, per=per, config=config, tz=tz)
    b_last = first - timedelta(days=1)
    before = figures(db, site, "google", address, b_last - timedelta(days=days - 1), b_last,
                     lite=True)
    return {"ok": True, "connected": True, "engine": "google", "path": path,
            "address": address, "first": first.isoformat(), "last": last.isoformat(),
            "length": days, "days": got["days"], "totals": got.get("totals"),
            **_asked(db, site, asked, days, newest),
            "addresses": got.get("addresses") or [],
            "queries_named": got.get("queries_named"),
            "countries_named": got.get("countries_named"),
            "totals_partial": got.get("totals_partial"),
            "not_in_page_table": got.get("not_in_page_table") or [],
            "missing_days": got.get("missing_days") or [],
            "provisional_days": got.get("provisional_days") or [],
            "queries": got.get("top_queries") or [], "countries": got.get("countries") or [],
            "countries_not_stored": got.get("countries_not_stored") or [],
            "index": got.get("index"), **extra,
            "before": {"first": (b_last - timedelta(days=days - 1)).isoformat(),
                       "last": b_last.isoformat(), "totals": before.get("totals"),
                       "totals_partial": before.get("totals_partial"),
                       "missing_days": before.get("missing_days") or []}}


def _asked(db, site: str, asked: date | None, days: int, newest: date) -> dict:
    """The period asked for and whether Google's days had to end earlier (module doc)."""
    if asked is None:
        return {}
    row = db.execute("SELECT final FROM search_days WHERE site = ? AND engine = 'google' "
                     "AND kind = 'page' AND day = ?", (site, newest.isoformat())).fetchone()
    return {"asked_first": (asked - timedelta(days=days - 1)).isoformat(),
            "asked_last": asked.isoformat(), "shifted": asked > newest,
            "newest": newest.isoformat(), "newest_final": bool(row and row[0])}
