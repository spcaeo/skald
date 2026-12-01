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

It shares only the table's and the report's names. Run with recount.check after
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


def check(history_folder, site: str, now=None) -> tuple[list[str], int]:
    """(problems, pages checked)."""
    from .yourtools import clarity_page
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
    own: dict = {}                      # {period: {path: {address: [(name, value)]}}}
    seen: dict = {}
    for period, text in stored:
        day = own.setdefault(period, {})
        try:
            body = json.loads(text)
            rows = clarity_rows(body, "pages") if isinstance(body, dict) else {}
        except (ValueError, TypeError, AttributeError):
            continue                    # recount.check names an answer it cannot read
        for (name, row, _), value in rows.items():
            path = None if row is None else _path(row)
            if path is None:
                continue
            day.setdefault(path, {}).setdefault(row, []).append((name, value))
            seen[path] = seen.get(path, 0) + 1
    problems: list[str] = []
    paths = sorted(seen, key=lambda p: (-seen[p], p))[:PAGES]
    for path in paths:
        asks = [(path, path)]
        other = _other(path)
        if other and other not in seen:
            asks.append((other, path))  # the drawer's other form falls back to this one
        for asked, want_address in asks:
            got = clarity_page.read(history_folder, site, asked, WINDOW, now)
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
    return problems, len(paths)
