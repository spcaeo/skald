"""One page's Microsoft Clarity figures for Traffic > Pages, the page drawer (SKALD-71):
GET <page>/integrations/yourtools/page?tool=clarity&path=&days= (yourtools/api.py; any
member, as Overview's card).

Nothing new is counted: these are the figures of the stored "pages" answers (Clarity's
dimension URL, one answer a day, tool_clarity.py), each already rechecked against its
answer by recount.py; audit_clarity_pages.py reads the same days again from the stored
answers by its own code. Per answer:

  days     each UTC day from the first one kept (or `days` days back) to today: asked
           (an answer was kept that day) or not, and the page's rows that day, each
           with its address as Clarity gave it and its figures. A day not asked has no
           figures (never 0); a day asked whose answer has no row for the page says so
           ("not_listed"), and when that answer was cut at Clarity's 1,000 rows, that
           the page may be past the cut (`top_rows`)
  address  the path the rows are for: the drawer's own, or, when Clarity has no row at
           all for it in these days, the same path with its closing "/" added or taken
           off, when that one has rows (search/page_panel.py's rule)
  links    Clarity's own pages for the project (dashboard, heatmaps, recordings) when
           the connection names the project's ID: the heatmap itself stays in Clarity

{"connected": false} when Clarity was never connected for the site; {"withheld": ...}
while the recheck of its answers does not match (nothing is shown).
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from . import conn, store
from .tool_clarity import project_link

TOOL = "clarity"
REPORT = "pages"
DEFAULT_DAYS = 14
MAX_DAYS = 60


def page_path(address) -> str | None:
    """The path of an address Clarity gave ("https://example.com/a/?x=1" is "/a/"), or
    None when it is not a page's address."""
    text = str(address or "")
    if text.startswith("/"):
        rest = text
    elif "://" in text:
        after = text.split("://", 1)[1]
        cut = after.find("/")
        rest = after[cut:] if cut >= 0 else "/"
    else:
        return None
    for mark in ("?", "#"):
        rest = rest.split(mark, 1)[0]
    return rest or "/"


def toggled(path: str) -> str | None:
    if path == "/":
        return None
    return path[:-1] if path.endswith("/") else path + "/"


def _rows(db, site: str, first: date) -> list:
    return db.execute(
        "SELECT id, period, start, end, fetched_at, flags FROM answers WHERE site = ? AND "
        "tool = ? AND report = ? AND period >= ? ORDER BY period", (site, TOOL, REPORT,
                                                                     first.isoformat())
    ).fetchall()


def answer(history_folder, site: str, path: str, days=DEFAULT_DAYS, now=None) -> dict:
    path = str(path or "").split("?", 1)[0].split("#", 1)[0]
    if not path.startswith("/") or len(path) > 2000:
        return {"ok": False, "error": "path is a page's path, starting with /"}
    try:
        days = max(1, min(MAX_DAYS, int(days)))
    except (TypeError, ValueError):
        days = DEFAULT_DAYS
    part = conn.load(history_folder, site).get(TOOL) or {}
    out = {"ok": True, "path": path, "connected": bool(part.get("connected_at")),
           "on": bool(part.get("on"))}
    if not out["connected"]:
        return out
    project = (part.get("options") or {}).get("project")
    out["links"] = {k: project_link(project, k) for k in ("dashboard", "heatmaps", "recordings")}
    audit = part.get("audit") if isinstance(part.get("audit"), dict) else {}
    if audit.get("ok") is False:
        out["withheld"] = ("Withheld: Skald's recheck of Clarity's stored answers did not "
                           "match (skald tools audit). Nothing from Clarity is shown until it "
                           "does.")
        return out
    out.update(read(history_folder, site, path, days, now))
    return out


def read(history_folder, site: str, path: str, days: int, now=None) -> dict:
    """{address, first, last, days}: the page's rows of the kept answers (the audit's
    comparison: no gate)."""
    out: dict = {}
    today = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).date()
    first = today - timedelta(days=days - 1)
    db = store.reader(history_folder)
    kept: dict = {}
    if db is not None:
        try:
            for r in _rows(db, site, first):
                figs = db.execute("SELECT name, label, dim, value, rank FROM figures WHERE "
                                  "answer_id = ? AND dim IS NOT NULL ORDER BY rank, rowid",
                                  (r["id"],)).fetchall()
                kept[r["period"]] = {"start": r["start"], "end": r["end"],
                                     "top_rows": bool(json.loads(r["flags"] or "{}")
                                                      .get("top_rows")),
                                     "figures": [dict(f) for f in figs]}
        finally:
            db.close()
    address = path
    if not _has(kept, path) and toggled(path) and _has(kept, toggled(path)):
        address = toggled(path)
    out["address"] = address
    first = max(first, min((date.fromisoformat(p) for p in kept), default=today))
    out["first"], out["last"] = first.isoformat(), today.isoformat()
    out["days"] = []
    day = today
    while day >= first:
        got = kept.get(day.isoformat())
        one = {"day": day.isoformat(), "asked": got is not None}
        if got is not None:
            one.update(start=got["start"], end=got["end"], top_rows=got["top_rows"],
                       rows=_page_rows(got["figures"], address))
            one["not_listed"] = not one["rows"]
        out["days"].append(one)
        day -= timedelta(days=1)
    return out


def _has(kept: dict, path: str) -> bool:
    return any(page_path(f["dim"]) == path for k in kept.values() for f in k["figures"])


def _page_rows(figures: list[dict], path: str) -> list[dict]:
    """The rows of one answer whose address is the page's: [{address, figures}], one per
    address (each metric block lists the address on its own)."""
    rows: dict = {}
    for f in figures:
        if page_path(f["dim"]) != path:
            continue
        row = rows.setdefault(f["dim"], {"address": f["dim"], "figures": []})
        row["figures"].append({"name": f["name"], "label": f["label"] or f["name"],
                               "value": f["value"]})
    return list(rows.values())
