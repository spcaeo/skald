"""One tool's own page (SKALD-111): Overview › Your tools, in place of the "All figures"
drawer. GET <page>/integrations/yourtools/tool[?tool=<id>][&day=YYYY-MM-DD] (any member, as
Overview's card; yourtools/api.py; no tool named: the first switched on with an answer).

The answer is the card's view of the tool (api.tool_view: its state, freshness, every
report and its figures) with, for a tool that is asked one day at a time and keeps each
day (Microsoft Clarity, `latest_only` False and `daily`):

  days     each UTC day from the first one kept to the newest one, newest first: asked
           (an answer is kept for it) or not. A day not asked has no figures, never 0
  day      the day shown: the one asked for when it is kept, else the newest kept
  before   the totals of the day before the one shown, when that day is kept, for each
           tile's change (both are the tool's own answers; Skald adds nothing up)

and, for every tool whose report is a list of addresses (PAGE_REPORTS: Clarity's
"pages"), which of its rows are not this site's own (OTHER HOSTS below).

OTHER HOSTS. A tool's script sends from wherever the page is loaded: localhost, a LAN
address, preview builds, tag previews or another part of the site on a host of its own
(an app), and Clarity answers for the whole project. A row is the site's own
when its address is a path ("/a/") or its host, without the port, is one of the site's
hosts: the site's name and `site.hosts`, each with and without "www." (own_hosts).
Anything else ("http://localhost:3012/", "http://192.0.2.7:3012/", "Electron", a
preview's host) is another address. Such rows are never dropped silently: the report
names them (`other_dims`) and says how many there are and how many sessions they had
(`other`), and the screen keeps them apart. The tool's own totals still include them:
the tool gives no split by host, so nothing is taken off a total.

audit_clarity_pages.py reads the same days and the same split again by its own code.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import conn, get, store

# The report of a tool whose rows are addresses, and the figure that counts its sessions.
PAGE_REPORTS = {"clarity": ("pages", "Traffic.totalSessionCount")}
MAX_DAYS = 60                           # the days listed in the picker, newest first
HOSTS_NAMED = 5                         # the other hosts named in a note


def own_hosts(config: dict | None, site: str) -> set[str]:
    """The site's own hosts, lower case, each with and without "www."."""
    names = [site]
    got = ((config or {}).get("site") or {}).get("hosts") or []
    names += [got] if isinstance(got, str) else list(got)
    out: set[str] = set()
    for name in names:
        host = str(name or "").strip().lower().rstrip(".")
        if not host:
            continue
        bare = host[4:] if host.startswith("www.") else host
        out |= {bare, f"www.{bare}"}
    return out


def host_of(address) -> str | None:
    """An address's host with its port ("localhost:3012"), "" for a path, None for a
    row that is not an address ("Electron")."""
    text = str(address or "").strip()
    if text.startswith("/"):
        return ""
    if "://" not in text:
        return None
    rest = text.split("://", 1)[1]
    for mark in ("/", "?", "#"):
        rest = rest.split(mark, 1)[0]
    return rest.rsplit("@", 1)[-1].lower() or None


def is_own(address, hosts: set[str]) -> bool:
    """Whether a row's address is the site's own (OTHER HOSTS)."""
    host = host_of(address)
    if host is None:
        return False
    if host == "":
        return True
    name = host[1:].split("]", 1)[0] if host.startswith("[") else host.rsplit(":", 1)[0]
    return name.rstrip(".") in hosts


def split(figures: list[dict], hosts: set[str], sessions: str) -> dict:
    """{other_dims, other: {rows, sessions, hosts}} for one report's figures: the rows not
    the site's own, their sessions summed (None when none of them gave one, never 0), and
    the hosts they are on, most sessions first (at most HOSTS_NAMED)."""
    dims: dict = {}
    own: dict = {}                      # each address decided once, not once per figure
    for f in figures:
        dim = f.get("dim")
        if dim is None:
            continue
        if dim not in own:
            own[dim] = is_own(dim, hosts)
        if own[dim]:
            continue
        dims.setdefault(dim, None)
        if f.get("name") == sessions and f.get("value") is not None:
            dims[dim] = (dims[dim] or 0) + f["value"]
    by_host: dict = {}
    for dim, n in dims.items():
        label = host_of(dim) or str(dim)
        by_host[label] = by_host.get(label, 0) + (n or 0)
    given = [n for n in dims.values() if n is not None]
    named = sorted(by_host, key=lambda k: (-by_host[k], k))
    return {"other_dims": list(dims),
            "other": {"rows": len(dims), "sessions": sum(given) if given else None,
                      "hosts": named[:HOSTS_NAMED], "more_hosts": max(0, len(named) - HOSTS_NAMED)}}


def mark_other(tool: str, reports: dict, hosts: set[str]) -> None:
    """Adds the OTHER HOSTS split to a tool's report of addresses, in place."""
    if tool not in PAGE_REPORTS:
        return
    key, sessions = PAGE_REPORTS[tool]
    rep = reports.get(key)
    if rep is not None:
        rep.update(split(rep.get("figures") or [], hosts, sessions))


def day_list(kept: list[str], shown: str | None) -> list[dict]:
    """[{day, asked}] from the first day kept to the newest, newest first (MAX_DAYS)."""
    if not kept:
        return []
    have = set(kept)
    last = date.fromisoformat(max(kept))
    first = max(date.fromisoformat(min(kept)), last - timedelta(days=MAX_DAYS - 1))
    out, day = [], last
    while day >= first:
        out.append({"day": day.isoformat(), "asked": day.isoformat() in have})
        day -= timedelta(days=1)
    return out


def answer(config: dict, folder, site: str, tool: str | None, day: str | None = None,
           now=None, gate: bool = True) -> dict:
    """The page's answer (module doc), with `tools`: the tools switched on, [{id, name}],
    for the page's switch. No tool named: the first switched on that has an answer kept,
    else the first switched on. {"connected": False} for a tool not switched on (or none).
    `gate` False (the audit only): the figures even while the tool is withheld, so the audit
    that withheld it can see whether they match again."""
    from . import adapters
    from .api import tool_view
    parts = conn.load(folder, site)
    on = [(k, a) for k, a in adapters().items() if (parts.get(k) or {}).get("on")]
    tools = [{"id": k, "name": a.name} for k, a in on]
    if not tool:
        db = store.reader(folder)
        try:
            kept = {k for k, _ in on if db is not None and store.answer_ids(db, site, k)}
        finally:
            if db is not None:
                db.close()
        tool = next((k for k, _ in on if k in kept), on[0][0] if on else None)
        if tool is None:
            return {"ok": True, "connected": False, "tools": []}
    adapter = get(tool)
    if adapter is None:
        return {"ok": False, "error": "no such tool"}
    part = parts.get(tool) or {}
    if not part.get("on"):
        return {"ok": True, "id": tool, "name": adapter.name, "connected": False, "tools": tools}
    by_day = not adapter.latest_only and bool(getattr(adapter, "daily_calls", 0))
    db = store.reader(folder)
    try:
        picked, before, kept = None, None, []
        if by_day and db is not None:
            kept = store.periods(db, site, tool)
            # Only a day the picker lists (the newest MAX_DAYS, kept): else the newest.
            listed = {d["day"] for d in day_list(kept, None) if d["asked"]}
            picked = day if day in listed else (max(kept) if kept else None)
            prev = (date.fromisoformat(picked) - timedelta(days=1)).isoformat() if picked else None
            before = store.on_day(db, site, tool, prev) if prev in kept else None
        got = tool_view(config, folder, site, tool, part, db, False, now,
                        answers=store.on_day(db, site, tool, picked) if picked else None,
                        gate=gate)
    finally:
        if db is not None:
            db.close()
    got.update(ok=True, connected=True, own_hosts=sorted(own_hosts(config, site)), tools=tools)
    if by_day:
        got["days"] = day_list(kept, picked)
        got["day"] = picked
        totals = next((r for r in before or [] if r["report"] == "totals"), None)
        if totals and not got.get("withheld"):
            got["before"] = {f["name"]: f["value"] for f in totals["figures"] if f["dim"] is None}
            got["before_period"] = {"start": totals["start"], "end": totals["end"],
                                    "day": totals["period"]}
    if tool == "clarity":
        from .tool_clarity import project_link
        project = (part.get("options") or {}).get("project")
        got["links"] = {k: project_link(project, k) for k in ("dashboard", "heatmaps", "recordings")}
    return got
