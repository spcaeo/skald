"""The second road for the MCP's search_performance (2.48): Search Console's
figures per page and per day, and the index status counts.

Run by audit_search.daily for a site with Search Console connected. It reads
the stored rows by its own SQL (SQLite's json_each over `search_days`, never
search/days.py's reading) and its own SQL over `search_inspect`, and compares
with what mcp/tools_search.figures gives, over the last WINDOW stored days:

  site      each day's clicks and impressions from the `total` row; the sums
  pages     the PAGES most shown paths of the window: each day's clicks and
            impressions summed over every address whose path is the page's
            (its own path parsing: the part after the host, before ? or #);
            a day whose page table has no row for it is 0 when the table is
            complete (no "(all others)", nothing unattributed), else unknown
  countries (2.48) each of those pages' countries over the window, summed by SQL
            from the page_country rows, against the tool's list
  queries   (SKALD-64, the page drawer shows them) each of those pages' QUERIES
            largest queries over the window, summed by SQL from the query_page
            rows ("<query><TAB><address>"), against the tool's list
  covered   (SKALD-77) what all of each page's query_page and page_country rows
            add up to (the drawer's "these add up to N of the page's M"), and
            how many queries and countries
  addresses (SKALD-77) each page's addresses, each summed by SQL from the page
            rows of that address alone (a "#section" link in its address, as
            the Search tab's row has it), and their sum = the page's totals:
            the drawer and Search › Pages tell one story

The drawer's choice of days (SKALD-77: the period bar's, or Google's newest
days of the same length, and the days before) only picks days; it counts
nothing, so it has no second road here. Every figure over the days picked is
figures()', which this road recounts over its own window.
  index     each address's newest answer, counted by status, and each of those
            pages' own newest answer against the tool's; an address with a
            "#" (a section link, SKALD-72) is never a page's answer

It shares only the table names, the status names and the window's rules.
A problem is a figure the tool gives that this road does not.
"""
from __future__ import annotations

from datetime import date, timedelta

WINDOW = 28
PAGES = 25
QUERIES = 200                           # search/page_panel.TOP_QUERIES
TOL = 0.011


def _path(url: str) -> str:
    rest = url.split("://", 1)[1] if "://" in url else url
    cut = rest.find("/")
    p = rest[cut:] if cut >= 0 else "/"
    for mark in ("?", "#"):
        p = p.split(mark, 1)[0]
    return p or "/"


def _window(db, site: str) -> tuple[date, date] | None:
    row = db.execute("SELECT MAX(day) FROM search_days WHERE site = ? AND engine = 'google' "
                     "AND kind = 'total'", (site,)).fetchone()
    if not row or not row[0]:
        return None
    last = date.fromisoformat(row[0])
    return last - timedelta(days=WINDOW - 1), last


def own_addresses(db, site: str, first: date, last: date) -> dict:
    """{path: {address: [clicks, impressions]}} by SQL, the address without "#"."""
    got: dict = {}
    for url, c, i in db.execute(
            "SELECT json_extract(r.value, '$[0]'), json_extract(r.value, '$[1]'), "
            "json_extract(r.value, '$[2]') FROM search_days AS s, json_each(s.data, '$.rows') AS r "
            "WHERE s.site = ? AND s.engine = 'google' AND s.kind = 'page' "
            "AND s.day BETWEEN ? AND ?", (site, first.isoformat(), last.isoformat())):
        address = str(url).split("#", 1)[0]
        cell = got.setdefault(_path(url), {}).setdefault(address, [0, 0])
        cell[0] += c
        cell[1] += i
    return got


def _covered(problems: list, site: str, path: str, what: str, told, mine: dict) -> int:
    want = (len(mine), sum(v[0] for v in mine.values()), sum(v[1] for v in mine.values()))
    got = None if not told else (told["count"], told["clicks"], told["impressions"])
    if got is None or got[0] != want[0] or abs(got[1] - want[1]) > TOL \
            or abs(got[2] - want[2]) > TOL:
        problems.append(f"search_performance {site} {path} {what} covered: tool {got}, "
                        f"recount {want}")
    return 1


def own_pages(db, site: str, first: date, last: date) -> tuple[dict, dict]:
    """({path: {day: [clicks, impressions]}}, {day: complete}) by SQL."""
    got: dict = {}
    complete: dict = {}
    for d, others, un_c, un_i in db.execute(
            "SELECT day, json_extract(data, '$.others.rows'), "
            "json_extract(data, '$.unattributed.clicks'), "
            "json_extract(data, '$.unattributed.impressions') FROM search_days "
            "WHERE site = ? AND engine = 'google' AND kind = 'page' AND day BETWEEN ? AND ?",
            (site, first.isoformat(), last.isoformat())):
        complete[d] = not others and not un_c and not un_i
    for d, url, c, i in db.execute(
            "SELECT s.day, json_extract(r.value, '$[0]'), json_extract(r.value, '$[1]'), "
            "json_extract(r.value, '$[2]') FROM search_days AS s, json_each(s.data, '$.rows') AS r "
            "WHERE s.site = ? AND s.engine = 'google' AND s.kind = 'page' "
            "AND s.day BETWEEN ? AND ?", (site, first.isoformat(), last.isoformat())):
        cell = got.setdefault(_path(url), {}).setdefault(d, [0, 0])
        cell[0] += c
        cell[1] += i
    return got, complete


def check(db, site: str) -> tuple[list[str], int]:
    """(problems, figures compared)."""
    from .mcp.tools_search import figures
    span = _window(db, site)
    if span is None:
        return [], 0
    first, last = span
    problems: list[str] = []
    n = 0
    # The site's days.
    mine = {d: (c, i) for d, c, i in db.execute(
        "SELECT day, json_extract(data, '$.total.clicks'), "
        "json_extract(data, '$.total.impressions') FROM search_days WHERE site = ? "
        "AND engine = 'google' AND kind = 'total' AND day BETWEEN ? AND ?",
        (site, first.isoformat(), last.isoformat()))}
    tool = figures(db, site, "google", None, first, last)
    for row in tool["days"]:
        n += 1
        if mine.get(row["day"]) is None or abs(mine[row["day"]][0] - row["clicks"]) > TOL \
                or abs(mine[row["day"]][1] - row["impressions"]) > TOL:
            problems.append(f"search_performance {site} {row['day']}: tool "
                            f"{row['clicks']}/{row['impressions']}, recount {mine.get(row['day'])}")
    if set(mine) != {r["day"] for r in tool["days"]}:
        problems.append(f"search_performance {site}: days differ")
    # The pages.
    pages, complete = own_pages(db, site, first, last)
    shown = sorted(pages, key=lambda p: (-sum(v[1] for v in pages[p].values()), p))[:PAGES]
    index_told: dict = {}
    # One answer per page, every check below reads it (the drawer asks for QUERIES).
    told_by = {path: figures(db, site, "google", path, first, last, QUERIES) for path in shown}
    for path in shown:
        tool = told_by[path]
        index_told[path] = tool.get("index")
        for row in tool["days"]:
            n += 1
            have = pages[path].get(row["day"])
            want = have if have else ([0, 0] if complete.get(row["day"]) else None)
            if want is None:
                if row["clicks"] is not None:
                    problems.append(f"search_performance {site} {path} {row['day']}: tool "
                                    f"{row['clicks']}, recount unknown")
            elif row["clicks"] is None or abs(want[0] - row["clicks"]) > TOL \
                    or abs(want[1] - row["impressions"]) > TOL:
                problems.append(f"search_performance {site} {path} {row['day']}: tool "
                                f"{row['clicks']}/{row['impressions']}, recount {want}")
    # The pages' countries.
    pc: dict = {}
    for url_country, c, i in db.execute(
            "SELECT json_extract(r.value, '$[0]'), json_extract(r.value, '$[1]'), "
            "json_extract(r.value, '$[2]') FROM search_days AS s, json_each(s.data, '$.rows') AS r "
            "WHERE s.site = ? AND s.engine = 'google' AND s.kind = 'page_country' "
            "AND s.day BETWEEN ? AND ?", (site, first.isoformat(), last.isoformat())):
        url, _, country = str(url_country).partition("\t")
        cell = pc.setdefault(_path(url), {}).setdefault(country, [0, 0])
        cell[0] += c
        cell[1] += i
    for path in shown:
        told = told_by[path].get("countries") or []
        for row in told:
            n += 1
            want = (pc.get(path) or {}).get(row["country"])
            if want is None or abs(want[0] - row["clicks"]) > TOL \
                    or abs(want[1] - row["impressions"]) > TOL:
                problems.append(f"search_performance {site} {path} country {row['country']}: "
                                f"tool {row['clicks']}/{row['impressions']}, recount {want}")
    # The pages' queries.
    pq: dict = {}
    for key, c, i in db.execute(
            "SELECT json_extract(r.value, '$[0]'), json_extract(r.value, '$[1]'), "
            "json_extract(r.value, '$[2]') FROM search_days AS s, json_each(s.data, '$.rows') AS r "
            "WHERE s.site = ? AND s.engine = 'google' AND s.kind = 'query_page' "
            "AND s.day BETWEEN ? AND ?", (site, first.isoformat(), last.isoformat())):
        query, _, url = str(key).partition("\t")
        cell = pq.setdefault(_path(url), {}).setdefault(query, [0, 0])
        cell[0] += c
        cell[1] += i
    for path in shown:
        told = told_by[path].get("top_queries") or []
        mine = pq.get(path) or {}
        ranked = sorted(mine, key=lambda q: (-mine[q][0], -mine[q][1], q))[:QUERIES]
        if [r["query"] for r in told] != ranked:
            problems.append(f"search_performance {site} {path}: queries listed differ from "
                            "the recount's")
        for row in told:
            n += 1
            want = mine.get(row["query"])
            if want is None or abs(want[0] - row["clicks"]) > TOL \
                    or abs(want[1] - row["impressions"]) > TOL:
                problems.append(f"search_performance {site} {path} query {row['query']!r}: "
                                f"tool {row['clicks']}/{row['impressions']}, recount {want}")
    # What the tables cover, and each page's addresses (SKALD-77).
    addresses = own_addresses(db, site, first, last)
    for path in shown:
        tool = told_by[path]
        n += _covered(problems, site, path, "queries", tool.get("queries_named"),
                      pq.get(path) or {})
        n += _covered(problems, site, path, "countries", tool.get("countries_named"),
                      pc.get(path) or {})
        mine = addresses.get(path) or {}
        told = {r["address"]: [r["clicks"], r["impressions"]] for r in tool.get("addresses") or []}
        n += 1
        if set(told) != set(mine) or any(abs(told[a][0] - mine[a][0]) > TOL
                                         or abs(told[a][1] - mine[a][1]) > TOL for a in mine):
            problems.append(f"search_performance {site} {path} addresses: tool {told}, "
                            f"recount {mine}")
        t = tool.get("totals") or {"clicks": 0, "impressions": 0}
        if abs(sum(v[0] for v in told.values()) - t["clicks"]) > TOL \
                or abs(sum(v[1] for v in told.values()) - t["impressions"]) > TOL:
            problems.append(f"search_performance {site} {path}: its addresses add up to "
                            f"{[sum(v[0] for v in told.values()), sum(v[1] for v in told.values())]}"
                            f", its totals {[t['clicks'], t['impressions']]}")
    # The index counts.
    try:
        own: dict = {}
        for (status,) in db.execute(
                "SELECT status FROM search_inspect AS a WHERE site = ? "
                "AND a.url NOT LIKE '%#%' AND inspected_at = "
                "(SELECT MAX(b.inspected_at) FROM search_inspect AS b "
                " WHERE b.site = a.site AND b.url = a.url)", (site,)):
            own[status] = own.get(status, 0) + 1
    except Exception:                                   # noqa: BLE001 - an older history
        own = {}
    from .search import inspect
    told = (inspect.counts(db, site) or {}).get("by_status") or {}
    if own or told:
        n += 1
        if own != told:
            problems.append(f"search_performance {site} index: tool {told}, recount {own}")
    # Each page's own newest answer (the page drawer's and the MCP's index line).
    for path in shown:
        try:
            row = db.execute(
                "SELECT status, inspected_at FROM search_inspect WHERE site = ? AND path = ? "
                "AND url NOT LIKE '%#%' ORDER BY inspected_at DESC, url DESC LIMIT 1",
                (site, path)).fetchone()
        except Exception:                               # noqa: BLE001 - an older history
            row = None
        ix = index_told.get(path)
        said = (ix["status"], ix["inspected_at"]) if isinstance(ix, dict) else None
        if row is None and said is None:
            continue
        n += 1
        if said != (tuple(row) if row else None):
            problems.append(f"search_performance {site} {path} index: tool {said}, "
                            f"recount {tuple(row) if row else None}")
    return problems, n
