"""The Search drawers' drill-down (SKALD-73, SKALD-74): a page's searches and
what else Google showed for them, a search's pages and the page Google
preferred over time, and a search over every tracked row. Nothing is asked of
Google and nothing new is counted: every figure is a sum of the stored
`search_days` rows (search/days.py), like page_panel.py's. A page is its path
(props.path_of: scheme, host, query and "#section" taken off), as the page
drawer has it, so one page has one story on Traffic › Pages and Traffic ›
Search.

page_extra(...) adds to page_panel.answer (GET <page>/api/page-search):

  sections      the page's section links (its "page#section" addresses) over
                the period: [{"section", "clicks", "impressions", "ctr",
                "position"}], most shown first, the first SECTIONS. They are
                in the page's totals already: Google counts each address it
                shows, so a result that shows the page and a section link is
                two impressions there (said on screen).
  queries_count how many searches named this page in the period (query_page)
  named_clicks  the clicks Google gave a search for (the query_page rows'),
                beside the page's clicks: the rest are searches Google does not
                name (anonymised), or below a day's top list
  others        other addresses Google showed for this page's OTHER_QUERIES
                most shown searches: [{"path", "relation" ("language": the
                same path under a language folder, as /en-us/...; "same_name":
                the same last part in another folder, often an old or moved
                address; "other": another page), "shared" (how many of those
                searches), "clicks", "impressions", "position" (for those
                searches), "page": its own page-table totals over the period
                (null when no day had a row)}], the first OTHERS by impressions
  together      the page's totals plus every "language" and "same_name"
                address's page totals: "add them together" (null when none)
  edits         one entry per update day of the page in the period (the
                page's own modified dates, else its sitemap's, as the page
                drawers mark them): {"day", "before", "after", "overlap"}; a
                side is the EDIT_DAYS Google days before the update day and
                after it (the day itself in neither): {"first", "last",
                "stored", "known" (days with a figure), "provisional", "clicks",
                "impressions", "position"}; "overlap": another update falls
                inside either side
  first_shown   the first stored day the page had a row in the page table
                (`history_first`: the first stored day at all; when they are
                the same, Google may have shown it before)
  googlebot     Googlebot's latest fetch from the log: {"at", "status"}, or null
  auto          {search: "operator", "burst" or "long"} for the page's searches
                marked likely automated (SKALD-75, SKALD-77, search/automated.py)
  lines         with `per`: the page's LINES most shown searches' positions
                per bucket of that Search tab period (reports.buckets):
                {"buckets", "size", "rows": [tracked rows]}

query_answer(...) (GET <page>/api/search-query?q=&per=): one search over a
Search tab period: its tracked row (reports.tracked_row: points, clicks and
showings per bucket, the trend), its likely-automated mark, every page Google
showed for it (query_page rows, sections folded in, with each page's
sections), the page it showed most in each bucket ("preferred") and when that
changed ("handovers"), and the LINES most shown pages' positions per bucket.

find(...) (GET <page>/api/search-find?kind=&q=&per=): every query or page of
the period (not only the TRACK tracked) whose text holds `q`, the FIND most
shown, as tracked rows.

Second road: audit_search_drill.py.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from functools import lru_cache

from . import automated, days as sd, reports
from .props import path_of

EDIT_DAYS = 7
OTHERS = 10
OTHER_QUERIES = 50
SECTIONS = 20
LINES = 5
FIND = 50
QUERY_PAGES = 100
LOCALE = re.compile(r"^/[a-z]{2}(?:[-_][a-z0-9]{2,4})?(?=/)", re.I)
PERIODS = reports.PERIODS


def _acc():
    return [0, 0, 0.0, 0]


def _add(acc: list, c, i, p) -> None:
    acc[0] += c
    acc[1] += i
    if p is not None and i:
        acc[2] += p * i
        acc[3] += i


def figs(acc: list) -> dict:
    return {"clicks": sd._clean(acc[0]), "impressions": sd._clean(acc[1]),
            "ctr": round(acc[0] / acc[1], 6) if acc[1] else None,
            "position": round(acc[2] / acc[3], 2) if acc[3] else None}


def span(first: date, last: date) -> list[str]:
    return [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]


def section_of(url: str) -> str:
    return str(url).partition("#")[2]


def relation(path: str, other: str) -> str:
    """How another address relates to a page (module doc)."""
    a, b = LOCALE.sub("", path) or "/", LOCALE.sub("", other) or "/"
    if a == b:
        return "language"
    last = [x for x in path.split("/") if x]
    were = [x for x in other.split("/") if x]
    if last and were and last[-1] == were[-1]:
        return "same_name"
    return "other"


# --------------------------------------------------------------------- one page

@lru_cache(maxsize=65536)
def _path(url: str) -> str:
    """props.path_of, kept: a page table repeats the same few hundred addresses daily."""
    return path_of(url)


def page_index(stored: dict, days: set) -> tuple[dict, dict]:
    """One pass over the stored page tables: ({path: {day: acc}} for every stored day,
    {path: {section: acc}} over `days`)."""
    idx: dict = {}
    secs: dict = {}
    for d, blob in stored.items():
        for key, c, i, p in (blob.get("page") or {}).get("rows") or []:
            path = _path(key)
            _add(idx.setdefault(path, {}).setdefault(d, _acc()), c, i, p)
            sec = section_of(key)
            if sec and d in days:
                _add(secs.setdefault(path, {}).setdefault(sec, _acc()), c, i, p)
    return idx, secs


def sections(secs: dict, path: str) -> list[dict]:
    rows = [{"section": k, **figs(v)} for k, v in (secs.get(path) or {}).items()]
    rows.sort(key=lambda r: (-r["impressions"], -r["clicks"], r["section"]))
    return rows[:SECTIONS]


def page_queries(stored: dict, days) -> dict:
    """{path: {query: acc}} from the query_page rows of the days."""
    out: dict = {}
    for d in days:
        for key, c, i, p in ((stored.get(d) or {}).get("query_page") or {}).get("rows") or []:
            query, _, page = str(key).partition(sd.QP_SEP)
            if page:
                _add(out.setdefault(_path(page), {}).setdefault(query, _acc()), c, i, p)
    return out


def page_totals(idx: dict, days, path: str) -> dict | None:
    """The page table's figures for a path over the days (every address of it)."""
    mine = idx.get(path) or {}
    got = [mine[d] for d in days if d in mine]
    if not got:
        return None
    acc = _acc()
    for a in got:
        for k in range(4):
            acc[k] += a[k]
    return figs(acc)


def others(pq: dict, idx: dict, days, path: str) -> list[dict]:
    mine = pq.get(path) or {}
    top = sorted(mine, key=lambda q: (-mine[q][1], -mine[q][0], q))[:OTHER_QUERIES]
    out = []
    for other, queries in pq.items():
        if other == path:
            continue
        shared = [q for q in top if q in queries]
        if not shared:
            continue
        acc = _acc()
        for q in shared:
            for k in range(4):
                acc[k] += queries[q][k]
        out.append({"path": other, "relation": relation(path, other), "shared": len(shared),
                    **figs(acc)})
    out.sort(key=lambda r: (-r["impressions"], -r["clicks"], r["path"]))
    out = out[:OTHERS]
    for r in out:
        r["page"] = page_totals(idx, days, r["path"])
    return out


def together(own: dict | None, other_rows: list[dict]) -> dict | None:
    """The page's totals and its language and same-name addresses' added up."""
    near = [r["page"] for r in other_rows if r["relation"] != "other" and r["page"]]
    if not near or not own:
        return None
    acc = _acc()
    for t in [own, *near]:
        _add(acc, t["clicks"], t["impressions"], t.get("position"))
    return {**figs(acc), "addresses": 1 + len(near)}


def side(per_day: dict, finals: dict, days: list[str]) -> dict:
    """One side of an edit: the page's figures over `days` (module doc)."""
    acc = _acc()
    stored = known = provisional = 0
    for d in days:
        if d not in per_day:
            continue
        stored += 1
        if not finals.get(d):
            provisional += 1
        got = per_day[d]
        if got is None:
            continue
        known += 1
        _add(acc, got["clicks"], got["impressions"], got["position"])
    return {"first": days[0], "last": days[-1], "stored": stored, "known": known,
            "provisional": provisional, **(figs(acc) if known else
                                           {"clicks": None, "impressions": None, "ctr": None,
                                            "position": None})}


def edits(per_day: dict, finals: dict, updates: list[str], first: str, last: str) -> list[dict]:
    """per_day: {day: the page's figures or None (not known)} for the stored days."""
    marks = sorted(set(u for u in updates if first <= u <= last))
    out = []
    for u in marks:
        d = date.fromisoformat(u)
        before = [(d - timedelta(days=k)).isoformat() for k in range(EDIT_DAYS, 0, -1)]
        after = [(d + timedelta(days=k)).isoformat() for k in range(1, EDIT_DAYS + 1)]
        out.append({"day": u, "before": side(per_day, finals, before),
                    "after": side(per_day, finals, after),
                    "overlap": any(v != u and before[0] <= v <= after[-1] for v in updates)})
    return out


def update_days(db, site: str, path: str, config: dict | None, tz) -> list[str]:
    """The page's update days, as the drawers mark them: its page dates' marks
    (page_dates), else the marks its sitemap's lastmod dates make (lifecycle).
    Neither has the first sitemap date seen or a day the sitemap re-dated many
    pages (SKALD-82, redates.py). An input to the before-and-after figures,
    like a name list: audit_page_dates.py and audit_lastmod.py recount the
    dates themselves."""
    from .. import lifecycle
    try:
        from .. import page_dates
        own = (page_dates.view(db, site, tz) if tz is not None else {}).get(
            page_dates._page(path)) or {}
    except Exception:                    # noqa: BLE001 - an older history: none
        own = {}
    # As the charts draw them (page-dates.js updateMarks): the rows' marks, else the
    # sitemap history's unless the rows hold the sitemap's dates (lifecycle._dated).
    if own.get("changes"):
        return [c["day"] for c in own["changes"]]
    if own.get("sitemap_rows"):
        return []
    try:
        changes, _ = lifecycle.sitemap_changes(config or {},
                                               lifecycle.site_folder(config or {}, site))
    except Exception:                    # noqa: BLE001 - no sitemap kept: none
        return []
    entry = changes.get(lifecycle._norm(path)) or {}
    return sorted({str(c["day"]) for c in entry.get("marks") or []})


FIRST_SHOWN = """
SELECT s.day, json_extract(r.value, '$[0]')
  FROM search_days AS s, json_each(s.data, '$.rows') AS r
 WHERE s.site = ? AND s.engine = 'google' AND s.kind = 'page'
   AND instr(json_extract(r.value, '$[0]'), ?) > 0
 ORDER BY s.day
"""


def first_shown(db, site: str, path: str) -> tuple[str | None, str | None]:
    """(the first stored day the page had a page-table row, the first stored day):
    SQLite narrows the rows to addresses holding the path, path_of decides."""
    summary = sd.summary(db, site, "google")
    if not summary["first"]:
        return None, summary["first"]
    for d, key in db.execute(FIRST_SHOWN, (site, path)):
        if _path(key) == path:
            return d, summary["first"]
    return None, summary["first"]


def googlebot(db, site: str, path: str) -> dict | None:
    from .. import lifecycle
    spellings = {path, path.rstrip("/") or "/", path if path.endswith("/") else path + "/"}
    marks = ",".join("?" * len(spellings))
    try:
        row = db.execute(f"SELECT at, via FROM page_milestones WHERE site = ? AND kind = "
                         f"'googlebot_latest' AND path IN ({marks}) ORDER BY at DESC LIMIT 1",
                         (site, *sorted(spellings))).fetchone()
    except Exception:                    # noqa: BLE001 - an older history: no table
        return None
    return {"at": row[0], "status": lifecycle._status(row[1])} if row else None


def day_finals(db, site: str, first: date, last: date) -> dict:
    """{day: final} with every kind of the day final, as Positions has it (reports.py)."""
    return {d: bool(f) for d, f in db.execute(
        "SELECT day, MIN(final) FROM search_days WHERE site = ? AND engine = 'google' "
        "AND day BETWEEN ? AND ? GROUP BY day", (site, first.isoformat(), last.isoformat()))}


def period_days(db, site: str, per) -> tuple[date, date, int] | None:
    """(first, last, N) of a Search tab period ending at the newest stored day."""
    try:
        n = int(per)
    except (TypeError, ValueError):
        return None
    if n not in PERIODS:
        return None
    summary = sd.summary(db, site, "google")
    if not summary["last"]:
        return None
    last = date.fromisoformat(summary["last"])
    return last - timedelta(days=n - 1), last, n


def _tracked(stored, finals, first, last, n, kind, keys, marked=None) -> dict:
    """reports' tracked rows for `keys` over the period's buckets; `finals` from
    day_finals, so a bucket is provisional exactly when Positions says so."""
    parts = reports.buckets(first, last, n)
    bucket_list = [{"first": b[0], "last": b[-1], "days": sum(1 for d in b if d in finals),
                    "provisional": any(d in finals and not finals[d] for d in b)}
                   for b in parts]
    every = reports.sums(stored, [d for b in parts for d in b], kind)
    by_bucket = [reports.sums(stored, b, kind) for b in parts]
    rows = [reports.tracked_row(kind, k, every[k], [got.get(k) for got in by_bucket],
                                bucket_list, marked or {}) for k in keys if k in every]
    return {"size": reports.BUCKET[n], "buckets": bucket_list, "rows": rows}


def lines(stored: dict, finals: dict, first: date, last: date, n: int, path: str,
          pq: dict | None = None) -> dict:
    """The page's LINES most shown searches per bucket of a Search tab period."""
    days = span(first, last)
    mine = (pq if pq is not None else page_queries(stored, days)).get(path) or {}
    top = sorted(mine, key=lambda q: (-mine[q][1], -mine[q][0], q))[:LINES]
    # Each search's rows on this page alone, per bucket, keyed by the search.
    only = {d: {"query": {"rows": [
        [str(k).partition(sd.QP_SEP)[0], c, i, p]
        for k, c, i, p in (stored.get(d, {}).get("query_page") or {}).get("rows") or []
        if _path(str(k).partition(sd.QP_SEP)[2]) == path]}} for d in days if d in stored}
    return _tracked(only, finals, first, last, n, "query", top)


def page_extra(db, site: str, path: str, first: date, last: date, *, per=None,
               config: dict | None = None, tz=None) -> dict:
    """What page_panel.answer adds for the Search drawers (module doc). With `per`,
    first and last are that Search tab period (page_panel: days = per)."""
    stored, _ = sd.read(db, site, "google", first - timedelta(days=EDIT_DAYS), last,
                        ("page", "query_page"))
    finals = day_finals(db, site, first - timedelta(days=EDIT_DAYS), last)
    days = [d for d in span(first, last) if d in stored]
    idx, secs = page_index(stored, set(days))
    pq = page_queries(stored, days)
    mine = pq.get(path) or {}
    own = page_totals(idx, days, path)
    other_rows = others(pq, idx, days, path)
    zero = figs(_acc())
    mine_days = idx.get(path) or {}
    per_day = {d: (figs(mine_days[d]) if d in mine_days else zero if blob["page"].get("complete")
                   else None) for d, blob in stored.items() if "page" in blob}
    shown, history_first = first_shown(db, site, path)
    out = {"sections": sections(secs, path), "queries_count": len(mine),
           "named_clicks": sd._clean(sum(v[0] for v in mine.values())),
           "others": other_rows, "together": together(own, other_rows),
           "edits": edits(per_day, finals, update_days(db, site, path, config, tz),
                          first.isoformat(), last.isoformat()),
           "first_shown": shown, "history_first": history_first,
           "googlebot": googlebot(db, site, path)}
    marks = window_marks(db, site)
    out["auto"] = {q: automated.why(marks, q) for q in mine if automated.why(marks, q)}
    if per is not None and int(per) in PERIODS:
        out["lines"] = lines(stored, finals, first, last, int(per), path, pq)
    return out


_MARKS: dict = {}


def window_marks(db, site: str) -> dict:
    """automated.marks' queries over its window up to the newest stored day; kept
    while the stored days are the same (the newest day and the last fetch)."""
    summary = sd.summary(db, site, "google")
    last = summary["last"]
    if not last:
        return {}
    try:
        where = db.execute("PRAGMA database_list").fetchone()[2]
    except Exception:                    # noqa: BLE001 - a stand-in database
        where = id(db)
    key = (where, site, last, summary["fetched_at"], summary["days"])
    if key not in _MARKS:
        end = date.fromisoformat(last)
        # The longest Search period: "operator" marks come from its text on any of them.
        stored, _ = sd.read(db, site, "google", end - timedelta(days=max(PERIODS) - 1), end,
                            ("query",))
        if len(_MARKS) > 16:
            _MARKS.clear()
        _MARKS[key] = (automated.for_window(stored, last) or {}).get("queries") or {}
    return _MARKS[key]


# ------------------------------------------------------------------- one search

def query_answer(db, site: str, query: str, per) -> dict:
    query = str(query or "")
    if not query or len(query) > 500:
        return {"ok": False, "error": "q is a search, as Google gives it"}
    got = period_days(db, site, per)
    if got is None:
        return {"ok": True, "connected": False, "query": query} \
            if not sd.summary(db, site, "google")["last"] else \
            {"ok": False, "error": f"per is one of {', '.join(map(str, PERIODS))}"}
    first, last, n = got
    stored, _ = sd.read(db, site, "google", first, last, ("query", "query_page"))
    finals = day_finals(db, site, first, last)
    marked = window_marks(db, site)
    mark = marked.get(query) or (["operator", None, None, None, None, None]
                                 if automated.operator(query) else None)
    row = _tracked(stored, finals, first, last, n, "query", [query], marked)
    days = span(first, last)
    with_pages = [d for d in days if "query_page" in (stored.get(d) or {})]
    pages: dict = {}
    secs: dict = {}
    per_day: dict = {}
    for d in with_pages:
        for key, c, i, p in stored[d]["query_page"].get("rows") or []:
            q, _, page = str(key).partition(sd.QP_SEP)
            if q != query or not page:
                continue
            path = _path(page)
            _add(pages.setdefault(path, _acc()), c, i, p)
            _add(per_day.setdefault(d, {}).setdefault(path, _acc()), c, i, p)
            if section_of(page):
                _add(secs.setdefault(path, {}).setdefault(section_of(page), _acc()), c, i, p)
    shown_all = sum(v[1] for v in pages.values())
    page_rows = [{"path": k, **figs(v),
                  "share": round(v[1] / shown_all, 4) if shown_all else None,
                  "sections": sorted(({"section": s, **figs(a)}
                                      for s, a in (secs.get(k) or {}).items()),
                                     key=lambda r: (-r["impressions"], r["section"]))[:SECTIONS]}
                 for k, v in pages.items()]
    page_rows.sort(key=lambda r: (-r["impressions"], -r["clicks"], r["path"]))
    parts = reports.buckets(first, last, n)
    preferred = []
    for b in parts:
        acc: dict = {}
        for d in b:
            for path, v in (per_day.get(d) or {}).items():
                a = acc.setdefault(path, [0, 0])
                a[0] += v[0]
                a[1] += v[1]
        if not acc:
            preferred.append(None)
            continue
        top = min(acc.items(), key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))
        whole = sum(v[1] for v in acc.values())
        preferred.append({"path": top[0], "share": round(top[1][1] / whole, 4) if whole
                          else None, "pages": len(acc)})
    handovers = []
    was = None
    for b, got_b in zip(parts, preferred):
        if got_b is None:
            continue
        if was is not None and got_b["path"] != was:
            handovers.append({"first": b[0], "from": was, "to": got_b["path"]})
        was = got_b["path"]
    top_pages = [r["path"] for r in page_rows[:LINES]]
    only = {d: {"page": {"rows": [[path, *v[:2], v[2] / v[3] if v[3] else None]
                                  for path, v in paths.items()]}}
            for d, paths in per_day.items()}
    page_lines = _tracked(only, finals, first, last, n, "page", top_pages)
    return {"ok": True, "connected": True, "engine": "google", "query": query,
            "first": first.isoformat(), "last": last.isoformat(), "length": n,
            "size": row["size"], "buckets": row["buckets"],
            "row": row["rows"][0] if row["rows"] else None,
            "auto": mark, "rules": automated.rules(),
            "pages": page_rows[:QUERY_PAGES], "pages_count": len(page_rows),
            "pages_from": with_pages[0] if with_pages else None,
            "pages_days": len(with_pages), "preferred": preferred, "handovers": handovers,
            "page_lines": page_lines["rows"]}


# ------------------------------------------------------------------ find a row

def find(db, site: str, kind: str, text: str, per) -> dict:
    if kind not in ("query", "page"):
        return {"ok": False, "error": "kind is query or page"}
    text = str(text or "").strip().lower()
    if not text or len(text) > 200:
        return {"ok": False, "error": "q is the text to look for"}
    got = period_days(db, site, per)
    if got is None:
        return {"ok": False, "error": "no such period, or nothing stored"}
    first, last, n = got
    stored, _ = sd.read(db, site, "google", first, last, (kind,))
    finals = day_finals(db, site, first, last)
    every = reports.sums(stored, span(first, last), kind)
    hits = [k for k in every if text in str(k).lower()]
    hits.sort(key=lambda k: (-every[k][1], -every[k][0], str(k)))
    marked = window_marks(db, site) if kind == "query" else {}
    rows = _tracked(stored, finals, first, last, n, kind, hits[:FIND], marked)
    return {"ok": True, "kind": kind, "q": text, "first": first.isoformat(),
            "last": last.isoformat(), "keys": len(every), "matched": len(hits), **rows}
