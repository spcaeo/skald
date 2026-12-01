"""The second road for the Search drawers' drill-down (SKALD-73, search/drill.py).

Run by audit_search.daily for a site with Search Console connected. It reads
the stored rows by its own SQL (SQLite's json_each over `search_days`, never
search/days.py's reading or drill.py's sums) and its own path parsing, over
the last WINDOW stored days, and compares with what drill.page_extra and
drill.query_answer give the drawers:

  pages     the PAGES most shown paths: their section links ("#..." addresses
            of the path), how many searches named the page and their clicks
            (query_page), the other addresses shown for its OTHER_QUERIES most
            shown searches (how many of them, their clicks and impressions for
            those searches) and each one's relation, and the EDIT_DAYS before
            and after each update day (the days known, clicks, impressions)
            ; "add them together" (the page's and its language and same-name
            addresses' page figures); the first day the page had a row in all of
            history; its LINES most shown searches' position per day (a search's
            rows on this page alone, weighted by impressions)
  searches  the QUERIES most shown searches: every page Google showed for it
            (clicks, impressions, share, its section links), the page it showed
            most each day of the 28-day period (one bucket a day), the days that
            changed (hand-overs), and its LINES most shown pages' position per day
  find      "Search all" for the first word of the most shown search: how many
            searches hold it, and the most shown of them with their figures
  sections  the Search tab's page table (search/data.py, 28 days): each listed
            page's section links, by SQL over the page rows

It shares only the table names, the window's rules, drill.py's numbers and
the update days a page has (drill.update_days: the page's own dates or its
sitemap's, an input like a name list, recounted by audit_page_dates.py and
audit_lastmod.py). A problem is a figure a drawer shows that this road does
not give.
"""
from __future__ import annotations

from datetime import date, timedelta

from .search.drill import EDIT_DAYS, FIND, LINES, OTHER_QUERIES, OTHERS, SECTIONS

WINDOW = 28
PAGES = 10
QUERIES = 10
TOL = 0.011

ROWS = """
SELECT s.day, json_extract(r.value, '$[0]'), json_extract(r.value, '$[1]'),
       json_extract(r.value, '$[2]'), json_extract(r.value, '$[3]')
  FROM search_days AS s, json_each(s.data, '$.rows') AS r
 WHERE s.site = ? AND s.engine = 'google' AND s.kind = ? AND s.day BETWEEN ? AND ?
"""


def _split(url: str) -> tuple[str, str]:
    """(path, section) of an address, by this road's own cut."""
    rest = url.split("://", 1)[1] if "://" in url else url
    cut = rest.find("/")
    if cut < 0:                          # no path: what follows the host is ? or #
        cut = min([k for k in (rest.find("?"), rest.find("#")) if k >= 0], default=-1)
        p = "/" + rest[cut:] if cut >= 0 else "/"
    else:
        p = rest[cut:]
    section = p.split("#", 1)[1] if "#" in p else ""
    for mark in ("?", "#"):
        p = p.split(mark, 1)[0]
    return p or "/", section


def _relation(path: str, other: str) -> str:
    """language / same_name / other, by this road's own reading of the two paths."""
    def bare(p):
        parts = p.split("/")
        first = parts[1] if len(parts) > 2 else ""
        lang = len(first) == 2 or (len(first) in (5, 6, 7) and first[2] in "-_"
                                   and first[3:].isalnum())
        return ("/" + "/".join(parts[2:]) if lang and first[:2].isalpha() else p) or "/"
    if bare(path) == bare(other):
        return "language"
    a = [x for x in path.split("/") if x]
    b = [x for x in other.split("/") if x]
    return "same_name" if a and b and a[-1] == b[-1] else "other"


def _close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= TOL


def _bump(d: dict, key, c, i, p=None) -> None:
    """[clicks, impressions, position x impressions, impressions with a position]."""
    got = d.setdefault(key, [0, 0, 0.0, 0])
    got[0] += c
    got[1] += i
    if p is not None and i:
        got[2] += p * i
        got[3] += i


def _pos(v):
    return round(v[2] / v[3], 2) if v and v[3] else None


def recount(db, site: str, first: str, last: str, before: str) -> dict:
    pages: dict = {}           # path: {day: [c, i]}
    complete: dict = {}
    sections: dict = {}        # path: {section: [c, i]}
    for d, others, un_c, un_i in db.execute(
            "SELECT day, json_extract(data, '$.others.rows'), "
            "json_extract(data, '$.unattributed.clicks'), "
            "json_extract(data, '$.unattributed.impressions') FROM search_days WHERE site = ? "
            "AND engine = 'google' AND kind = 'page' AND day BETWEEN ? AND ?",
            (site, before, last)):
        complete[d] = not others and not un_c and not un_i
    for d, url, c, i, p in db.execute(ROWS, (site, "page", before, last)):
        path, sec = _split(str(url))
        _bump(pages.setdefault(path, {}), d, c, i, p)
        if sec and d >= first:
            _bump(sections.setdefault(path, {}), sec, c, i, p)
    pq: dict = {}              # path: {query: [c, i]}
    qp: dict = {}              # query: {path: [c, i]}
    qp_day: dict = {}          # query: {day: {path: [c, i]}}
    qp_secs: dict = {}         # query: {path: {section: [c, i]}}
    for d, key, c, i, p in db.execute(ROWS, (site, "query_page", first, last)):
        query, _, url = str(key).partition("\t")
        if not url:
            continue
        path, sec = _split(url)
        _bump(pq.setdefault(path, {}), query, c, i, p)
        _bump(qp.setdefault(query, {}), path, c, i, p)
        _bump(qp_day.setdefault(query, {}).setdefault(d, {}), path, c, i, p)
        if sec:
            _bump(qp_secs.setdefault(query, {}).setdefault(path, {}), sec, c, i, p)
    return {"pages": pages, "complete": complete, "sections": sections, "pq": pq, "qp": qp,
            "qp_day": qp_day, "qp_secs": qp_secs, "first": first, "last": last}


def _days(first: str, last: str) -> list[str]:
    a, b = date.fromisoformat(first), date.fromisoformat(last)
    return [(a + timedelta(days=k)).isoformat() for k in range((b - a).days + 1)]


def _points_close(shown: list, want: list) -> bool:
    return len(shown) == len(want) and all(_close(x, y) for x, y in zip(shown, want))


def _side(got: dict, path: str, days: list[str]) -> tuple:
    """(days stored, days known, clicks, impressions) for the page over the days."""
    stored = known = c = i = 0
    for d in days:
        if d not in got["complete"]:
            continue
        stored += 1
        cell = got["pages"].get(path, {}).get(d)
        if cell is None and not got["complete"][d]:
            continue
        known += 1
        c += cell[0] if cell else 0
        i += cell[1] if cell else 0
    return stored, known, c, i


def check_page(got: dict, path: str, extra: dict, updates: list[str], first: str,
               last: str) -> list[str]:
    out = []
    want = sorted(((s, v) for s, v in (got["sections"].get(path) or {}).items()),
                  key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))[:SECTIONS]
    shown = [(r["section"], r["clicks"], r["impressions"]) for r in extra["sections"]]
    if [s for s, _ in want] != [s for s, *_ in shown] or not all(
            _close(a[1], b[1][0]) and _close(a[2], b[1][1]) for a, b in zip(shown, want)):
        out.append(f"search drill {path}: sections {shown[:3]}, recount "
                   f"{[(s, *v) for s, v in want[:3]]}")
    mine = got["pq"].get(path) or {}
    if extra["queries_count"] != len(mine) or not _close(
            extra["named_clicks"], sum(v[0] for v in mine.values())):
        out.append(f"search drill {path}: {extra['queries_count']} searches, "
                   f"{extra['named_clicks']} named clicks; recount {len(mine)}, "
                   f"{sum(v[0] for v in mine.values())}")
    top = sorted(mine, key=lambda q: (-mine[q][1], -mine[q][0], q))[:OTHER_QUERIES]
    others = []
    for other, queries in got["pq"].items():
        shared = [q for q in top if q in queries] if other != path else []
        if shared:
            others.append((other, len(shared), sum(queries[q][0] for q in shared),
                           sum(queries[q][1] for q in shared)))
    others.sort(key=lambda r: (-r[3], -r[2], r[0]))
    told = [(r["path"], r["shared"], r["clicks"], r["impressions"]) for r in extra["others"]]
    want_o = others[:OTHERS]
    if [r[0] for r in told] != [r[0] for r in want_o] or not all(
            a[1] == b[1] and _close(a[2], b[2]) and _close(a[3], b[3])
            for a, b in zip(told, want_o)) or any(
            r["relation"] != _relation(path, r["path"]) for r in extra["others"]):
        out.append(f"search drill {path}: other addresses {told[:3]}, recount {want_o[:3]}")
    marks = sorted(set(u for u in updates if first <= u <= last))
    if [e["day"] for e in extra["edits"]] != marks:
        out.append(f"search drill {path}: update days {[e['day'] for e in extra['edits']]}, "
                   f"recount {marks}")
        return out
    for e in extra["edits"]:
        u = date.fromisoformat(e["day"])
        for name, days in (("before", [(u - timedelta(days=k)).isoformat()
                                       for k in range(EDIT_DAYS, 0, -1)]),
                           ("after", [(u + timedelta(days=k)).isoformat()
                                      for k in range(1, EDIT_DAYS + 1)])):
            stored, known, c, i = _side(got, path, days)
            s = e[name]
            if (s["stored"], s["known"]) != (stored, known) or (known and not (
                    _close(s["clicks"], c) and _close(s["impressions"], i))):
                out.append(f"search drill {path} update {e['day']} {name}: "
                           f"{s['stored']}/{s['known']} days {s['clicks']}/{s['impressions']}, "
                           f"recount {stored}/{known} {c}/{i}")
    return out + check_together(got, path, extra, want_o) + check_lines(got, path, extra)


def _page_sum(got: dict, path: str) -> tuple | None:
    cells = [v for d, v in (got["pages"].get(path) or {}).items()
             if got["first"] <= d <= got["last"]]
    return (sum(v[0] for v in cells), sum(v[1] for v in cells)) if cells else None


def check_together(got: dict, path: str, extra: dict, others: list) -> list[str]:
    """"Add them together": the page's own figures and its near addresses'."""
    own = _page_sum(got, path)
    near = [_page_sum(got, o[0]) for o in others if _relation(path, o[0]) != "other"]
    near = [x for x in near if x]
    want = None if not own or not near else (own[0] + sum(x[0] for x in near),
                                             own[1] + sum(x[1] for x in near), 1 + len(near))
    t = extra.get("together")
    shown = None if t is None else (t["clicks"], t["impressions"], t["addresses"])
    if (shown is None) != (want is None) or (want and not (
            _close(shown[0], want[0]) and _close(shown[1], want[1]) and shown[2] == want[2])):
        return [f"search drill {path}: together {shown}, recount {want}"]
    return []


def check_lines(got: dict, path: str, extra: dict) -> list[str]:
    """The page's top searches' positions per day (one bucket a day at 28 days)."""
    lines = extra.get("lines")
    if lines is None:
        return [f"search drill {path}: no search lines"]
    mine = got["pq"].get(path) or {}
    top = sorted(mine, key=lambda q: (-mine[q][1], -mine[q][0], q))[:LINES]
    if [r["key"] for r in lines["rows"]] != top:
        return [f"search drill {path}: lines for {[r['key'] for r in lines['rows']]}, "
                f"recount {top}"]
    for r in lines["rows"]:
        want = [_pos((got["qp_day"].get(r["key"]) or {}).get(d, {}).get(path))
                for d in _days(got["first"], got["last"])]
        if not _points_close(r["points"], want):
            return [f"search drill {path} line {r['key']!r}: {r['points']}, recount {want}"]
    return []


def check_first_shown(db, site: str, path: str, extra: dict) -> list[str]:
    first = None
    for d, url in db.execute(
            "SELECT s.day, json_extract(r.value, '$[0]') FROM search_days AS s, "
            "json_each(s.data, '$.rows') AS r WHERE s.site = ? AND s.engine = 'google' "
            "AND s.kind = 'page' ORDER BY s.day", (site,)):
        if _split(str(url))[0] == path:
            first = d
            break
    if extra.get("first_shown") != first:
        return [f"search drill {path}: first shown {extra.get('first_shown')}, recount {first}"]
    return []


def check_query(got: dict, query: str, answer: dict) -> list[str]:
    out = []
    pages = got["qp"].get(query) or {}
    whole = sum(v[1] for v in pages.values())
    want = sorted(pages.items(), key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))
    told = answer.get("pages") or []
    if answer.get("pages_count") != len(want) or [r["path"] for r in told] != \
            [p for p, _ in want[:len(told)]] or not all(
            _close(r["clicks"], v[0]) and _close(r["impressions"], v[1])
            and _close(r["share"], round(v[1] / whole, 4) if whole else None)
            for r, (_, v) in zip(told, want)):
        out.append(f"search drill {query!r}: pages "
                   f"{[(r['path'], r['clicks'], r['impressions']) for r in told[:3]]} of "
                   f"{answer.get('pages_count')}, recount "
                   f"{[(p, *v) for p, v in want[:3]]} of {len(want)}")
    for b, pref in zip(answer.get("buckets") or [], answer.get("preferred") or []):
        if b["first"] != b["last"]:
            continue
        cells = (got["qp_day"].get(query) or {}).get(b["first"])
        best = min(cells.items(), key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))[0] \
            if cells else None
        if (pref or {}).get("path") != best:
            out.append(f"search drill {query!r} {b['first']}: preferred "
                       f"{(pref or {}).get('path')!r}, recount {best!r}")
            break
    # Each page's section links for this search.
    for r in told:
        secs = (got["qp_secs"].get(query) or {}).get(r["path"]) or {}
        want_s = sorted(secs.items(), key=lambda kv: (-kv[1][1], kv[0]))[:SECTIONS]
        if [(x["section"], x["impressions"]) for x in r.get("sections") or []] != \
                [(k, v[1]) for k, v in want_s]:
            out.append(f"search drill {query!r} {r['path']}: section links differ from the "
                       "recount's")
            break
    # The hand-overs: each day the most shown page changed (days without a page skipped).
    was, want_ho = None, []
    for d in _days(got["first"], got["last"]):
        cells = (got["qp_day"].get(query) or {}).get(d)
        if not cells:
            continue
        best = min(cells.items(), key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))[0]
        if was is not None and best != was:
            want_ho.append({"first": d, "from": was, "to": best})
        was = best
    if answer.get("size") == 1 and answer.get("handovers") != want_ho:
        out.append(f"search drill {query!r}: hand-overs {answer.get('handovers')}, recount "
                   f"{want_ho}")
    # The most shown pages' positions per day.
    top = [p for p, _ in want[:LINES]]
    lines = answer.get("page_lines") or []
    if [r["key"] for r in lines] != top:
        out.append(f"search drill {query!r}: page lines {[r['key'] for r in lines]}, recount "
                   f"{top}")
    elif answer.get("size") == 1:
        for r in lines:
            pts = [_pos((got["qp_day"].get(query) or {}).get(d, {}).get(r["key"]))
                   for d in _days(got["first"], got["last"])]
            if not _points_close(r["points"], pts):
                out.append(f"search drill {query!r} page line {r['key']}: {r['points']}, "
                           f"recount {pts}")
                break
    return out


def check_find(db, site: str, got: dict, find: dict, term: str) -> list[str]:
    """Search all: every query of the 28 days holding the term (case aside)."""
    sums: dict = {}
    for _d, key, c, i, p in db.execute(ROWS, (site, "query", got["first"], got["last"])):
        if term in str(key).lower():
            _bump(sums, key, c, i, p)
    keys = db.execute(
        "SELECT COUNT(DISTINCT json_extract(r.value, '$[0]')) FROM search_days AS s, "
        "json_each(s.data, '$.rows') AS r WHERE s.site = ? AND s.engine = 'google' AND "
        "s.kind = 'query' AND s.day BETWEEN ? AND ?", (site, got["first"], got["last"])).fetchone()[0]
    want = sorted(sums.items(), key=lambda kv: (-kv[1][1], -kv[1][0], str(kv[0])))[:FIND]
    rows = find.get("rows") or []
    if (find.get("matched"), find.get("keys")) != (len(sums), keys) or \
            [r["key"] for r in rows] != [k for k, _ in want] or not all(
            _close(r["clicks"], v[0]) and _close(r["impressions"], v[1])
            for r, (_, v) in zip(rows, want)):
        return [f"search drill find {term!r}: {find.get('matched')} of {find.get('keys')}, "
                f"recount {len(sums)} of {keys}"]
    return []


def check_table_sections(db, site: str, got: dict) -> list[str]:
    """The Search tab's page table (search/data.py): each listed page's section links."""
    from .search import data, days as sd
    last = date.fromisoformat(got["last"])
    stored, finals = sd.read(db, site, "google", last - timedelta(days=WINDOW - 1), last,
                             ("page",))
    table = (data.period(stored, finals, got["last"], WINDOW).get("page") or {})
    secs: dict = {}
    for _d, url, c, i, p in db.execute(ROWS, (site, "page", got["first"], got["last"])):
        page, mark, sec = str(url).partition("#")
        if mark:
            _bump(secs.setdefault(page, {}), sec, c, i, p)
    shown = table.get("sections") or {}
    for row in table.get("rows") or []:
        want = sorted((secs.get(row[0]) or {}).items(),
                      key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))[:SECTIONS]
        if [(x[0], x[1], x[2]) for x in shown.get(row[0]) or []] != \
                [(k, v[0], v[1]) for k, v in want]:
            return [f"search table {row[0]}: section links differ from the recount's"]
    return []


def check(db, site: str, config: dict | None = None, tz=None) -> list[str]:
    """The drawers' drill-down figures against the recount; empty when they match."""
    from .search import drill
    row = db.execute("SELECT MAX(day) FROM search_days WHERE site = ? AND engine = 'google' "
                     "AND kind = 'total'", (site,)).fetchone()
    if not row or not row[0]:
        return []
    last_d = date.fromisoformat(row[0])
    first_d = last_d - timedelta(days=WINDOW - 1)
    first, last = first_d.isoformat(), last_d.isoformat()
    got = recount(db, site, first, last, (first_d - timedelta(days=EDIT_DAYS)).isoformat())
    shown = {p: sum(v[1] for d, v in days.items() if d >= first)
             for p, days in got["pages"].items()}
    out: list[str] = []
    try:
        for path in sorted(shown, key=lambda p: (-shown[p], p))[:PAGES]:
            extra = drill.page_extra(db, site, path, first_d, last_d, per=WINDOW,
                                     config=config, tz=tz)
            out += check_page(got, path, extra,
                              drill.update_days(db, site, path, config, tz), first, last)
            out += check_first_shown(db, site, path, extra)
        totals: dict = {}
        for query, pages in got["qp"].items():
            totals[query] = sum(v[1] for v in pages.values())
        ranked = sorted(totals, key=lambda q: (-totals[q], q))
        for query in ranked[:QUERIES]:
            out += check_query(got, query, drill.query_answer(db, site, query, WINDOW))
        term = (str(ranked[0]).split() or [""])[0].lower() if ranked else ""
        if term:
            out += check_find(db, site, got, drill.find(db, site, "query", term, WINDOW), term)
        out += check_table_sections(db, site, got)
    except Exception as why:            # noqa: BLE001 - a crash is a finding, said plainly
        return out + [f"search drill: could not be worked out ({type(why).__name__}: {why})"]
    return out
