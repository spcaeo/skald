"""The second road for the page drawer's Microsoft Clarity block (SKALD-71,
yourtools/clarity_page.py).

The drawer reads a page's rows from the `figures` table of the stored "pages"
answers (Clarity's dimension URL, one answer a UTC day). This road reads the
answers themselves again, by its own SQL over `yourtools.sqlite` opened
read-only, each body by recount.clarity_rows (the audit's own reading of
Clarity's shape, never tool_clarity.py's) and each address's path by its own
parsing (the part after the host, before ? or #), and compares, over the last
WINDOW days, for the PAGES paths with the most rows:

  days     which days were asked (an answer kept), and none other
  rows     each asked day's rows for the page: the addresses and, for each, every
           figure's name and value
  address  the drawer's own path, or the same path with its closing "/" added or
           taken off when only that one has rows; asked for that other form too,
           the drawer must fall back to the path that has rows

SKALD-111: only the site's own rows are a page's (a path, or an address whose host,
without its port, is the site's name or one of `site.hosts`, with or without "www."),
read here by its own parsing. It also checks:

  hosts     the screens' own hosts are the same as this road's
  left out  each asked day's count of other addresses with the page's path
  tool page for each day kept, Overview › Your tools › Microsoft Clarity
            (yourtools/tool_page.py, read without the withheld gate): the days listed as
            asked are the days kept, and
            the Pages report's rows from other addresses (their addresses, how many,
            and their sessions summed) are the ones this road finds

It shares only the table's, the report's and the sessions figure's names. Run with recount.check after
every Clarity sync and by `skald tools audit` (yourtools/sync.recheck); a
problem withholds Clarity.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

WINDOW = 14                             # yourtools/clarity_page.DEFAULT_DAYS
PAGES = 25
SESSIONS = "Traffic.totalSessionCount"  # names.CLARITY_HEADLINE's first


def _hosts(config, site: str) -> set[str]:
    named = ((config or {}).get("site") or {}).get("hosts") or []
    out = set()
    for one in [site, *([named] if isinstance(named, str) else named)]:
        host = str(one or "").strip().lower().rstrip(".")
        if host:
            host = host[4:] if host.startswith("www.") else host
            out.update((host, "www." + host))
    return out


def _host(url: str):
    """(host without port, host with port) of an address; ("", "") for a path; None
    when it is not an address."""
    if url.startswith("/"):
        return "", ""
    if "://" not in url:
        return None
    full = url.split("://", 1)[1]
    for mark in ("/", "?", "#"):
        full = full.split(mark, 1)[0]
    full = full.split("@")[-1].lower()
    if not full:
        return None
    bare = full[1:full.find("]")] if full.startswith("[") else full.split(":")[0]
    return bare.rstrip("."), full


def _own(url: str, hosts: set[str]) -> bool:
    got = _host(url)
    return got is not None and (got[0] == "" or got[0] in hosts)


def _path(url: str) -> str | None:
    if url.startswith("/"):
        rest = url
    elif "://" in url:
        after = url.split("://", 1)[1]
        rest = after[after.find("/"):] if "/" in after else "/"
    else:
        return None
    for mark in ("?", "#"):
        rest = rest.split(mark, 1)[0]
    return rest or "/"


def _other(path: str) -> str | None:
    if path == "/":
        return None
    return path[:-1] if path.endswith("/") else path + "/"


def _same_rows(a: dict, b: dict) -> bool:
    def norm(rows):
        return {addr: sorted((n, round(float(v), 9)) for n, v in figs)
                for addr, figs in rows.items()}
    return norm(a) == norm(b)


def check(history_folder, site: str, now=None, config=None) -> tuple[list[str], int]:
    """(problems, pages checked)."""
    from .yourtools import clarity_page, tool_page
    from .yourtools.recount import FILE, clarity_rows
    where = Path(history_folder) / FILE
    if not where.is_file():
        return [], 0
    today = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).date()
    first = (today - timedelta(days=WINDOW - 1)).isoformat()
    db = sqlite3.connect(f"file:{where}?mode=ro", uri=True, timeout=30)
    try:
        stored = db.execute("SELECT period, body FROM answers WHERE site = ? AND tool = "
                            "'clarity' AND report = 'pages' AND period >= ? AND period <= ?",
                            (site, first, today.isoformat())).fetchall()
    finally:
        db.close()
    hosts = _hosts(config, site)
    problems: list[str] = []
    if tool_page.own_hosts(config, site) != hosts:
        problems.append(f"clarity hosts: the screens take {sorted(tool_page.own_hosts(config, site))}"
                        f" as the site's own, this road {sorted(hosts)}")
    own: dict = {}                      # {period: {path: {address: [(name, value)]}}}
    away: dict = {}                     # {period: {address: sessions or None}}, other hosts
    seen: dict = {}
    for period, text in stored:
        day = own.setdefault(period, {})
        gone = away.setdefault(period, {})
        try:
            body = json.loads(text)
            rows = clarity_rows(body, "pages") if isinstance(body, dict) else {}
        except (ValueError, TypeError, AttributeError):
            continue                    # recount.check names an answer it cannot read
        for (name, row, _), value in rows.items():
            if row is not None and not _own(row, hosts):
                gone.setdefault(row, None)
                if name == SESSIONS and value is not None:
                    gone[row] = (gone[row] or 0) + value
                continue
            path = None if row is None else _path(row)
            if path is None:
                continue
            day.setdefault(path, {}).setdefault(row, []).append((name, value))
            seen[path] = seen.get(path, 0) + 1
    paths = sorted(seen, key=lambda p: (-seen[p], p))[:PAGES]
    for path in paths:
        asks = [(path, path)]
        other = _other(path)
        if other and other not in seen:
            asks.append((other, path))  # the drawer's other form falls back to this one
        for asked, want_address in asks:
            got = clarity_page.read(history_folder, site, asked, WINDOW, now, hosts)
            label = f"clarity page {asked}"
            if got.get("address") != want_address:
                problems.append(f"{label}: read as {got.get('address')}, its rows are under "
                                f"{want_address}")
                continue
            shown = {d["day"]: d for d in got.get("days") or []}
            for period in sorted(set(own) | {k for k, d in shown.items() if d["asked"]}):
                d = shown.get(period)
                if d is None or not d["asked"]:
                    problems.append(f"{label} {period}: an answer is kept, the drawer says "
                                    f"not asked")
                    continue
                if period not in own:
                    problems.append(f"{label} {period}: the drawer shows a day not kept")
                    continue
                have = {r["address"]: [(f["name"], f["value"]) for f in r["figures"]]
                        for r in d.get("rows") or []}
                want = own[period].get(want_address, {})
                if not _same_rows(have, want):
                    problems.append(f"{label} {period}: the drawer's rows differ from the "
                                    f"stored answer's")
                if bool(d.get("not_listed")) != (not want):
                    problems.append(f"{label} {period}: 'not listed' is wrong")
                left = sum(1 for a in away.get(period, {}) if _path(a) == want_address)
                if d.get("left_out") != left:
                    problems.append(f"{label} {period}: {d.get('left_out')} other addresses "
                                    f"left out, the stored answer has {left}")
    problems += _tool_page(history_folder, site, config, now, own, away)
    return problems, len(paths)


def _tool_page(history_folder, site: str, config, now, own: dict, away: dict) -> list[str]:
    """The tool page's days and its Pages report's other addresses, day by day."""
    from .yourtools import tool_page
    out: list[str] = []
    for period in sorted(own):
        # No gate: while this audit has Clarity withheld, it must still see the figures, or
        # the next recheck would pass on nothing and show them again.
        got = tool_page.answer(config, history_folder, site, "clarity", period, now, gate=False)
        if not got.get("connected"):
            return out
        label = f"clarity tool page {period}"
        if got.get("day") != period:
            out.append(f"{label}: shows {got.get('day')}, the day asked for is kept")
            continue
        listed = {d["day"] for d in got.get("days") or [] if d["asked"]}
        if period not in listed:
            out.append(f"{label}: a day kept is listed as not asked")
        rep = (got.get("reports") or {}).get("pages")
        if rep is None:
            out.append(f"{label}: the Pages report is missing")
            continue
        want = away.get(period, {})
        given = [v for v in want.values() if v is not None]
        other = rep.get("other") or {}
        if set(rep.get("other_dims") or []) != set(want):
            out.append(f"{label}: the rows shown as from other addresses differ from the "
                       f"stored answer's ({len(rep.get('other_dims') or [])} against {len(want)})")
        if other.get("rows") != len(want) or other.get("sessions") != (sum(given) if given else None):
            out.append(f"{label}: other addresses {other.get('rows')} rows, {other.get('sessions')} "
                       f"sessions; the stored answer has {len(want)} rows, "
                       f"{sum(given) if given else None} sessions")
    return out
