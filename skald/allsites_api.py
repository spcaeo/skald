"""One overview of every site (SKALD-110 Part B): Settings > Organisation > Overview
and the All sites page (/traffic/, site_picker.py) draw the same three tabs from
these routes. orgs_api.py serves them, under orgs/ so nginx needs no new line:

  GET <page>/orgs/allsites/tokens     {orgs: [{id, name, role, sites: [{site, tokens}],
                                       whole}]}                      owner or admin
  GET <page>/orgs/allsites/setup      {orgs: [{id, name, role, sites: [{site, done,
                                       lines, tools}]}]}             any member
                                      (tools: your tools, {name, state}: answering,
                                       waiting, failing, stopped, withheld, no_key...)
  GET <page>/orgs/allsites/countries?range=today|7d|30d|90d
                                      {range, orgs: [{id, name, role, sites: [{site,
                                       days, verified, withheld, missing, countries}]}]}

Who sees what (agreed in review, 16 Dec 2026; docs/plans/2026-12-16-skald-110-overview-design.md):

  * Tokens: owners, every site of the organisation and its whole-organisation tokens;
    admins, only their own sites, and a token only when all its sites are theirs
    (apitokens.seen_by, Part A); viewers none (an organisation where the reader is a
    viewer is left out; a reader who is a viewer everywhere gets 403).
  * Set-up and Countries: every member, over the sites they may see
    (users.visible_sites).
  * An install admin sees every organisation as an owner would.

A removed site is left out. Nothing is counted here: the set-up lines are
setup_items' (as kit_left.py and the MCP's setup_left), the countries are each
site's own breakdowns.json `readers_by.country` on its verified days - the figures
its Traffic > Places shows - summed as across_sites.py sums its sources. A day
that is not verified is counted as withheld or missing and named, never added as 0.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from .accounts import apitokens, org_admin, site_configs, site_state, users

RANGES = ("today", "7d", "30d", "90d")
STAFF = ("owner", "admin")


def _orgs(c) -> list[dict]:
    """The reader's organisations, each {id, name, role, limit, sites}: every one,
    as an owner, for an install admin. `limit`: the sites the reader is limited to
    (None: every site); `sites`: those they may see, removed ones left out."""
    states = site_state.every(c.db)
    out = []
    for card in org_admin.cards(c.db, c.uid, c.install_admin):
        oid = card["id"]
        role = "owner" if c.install_admin else card.get("role")
        if role is None:
            continue
        got = None if c.install_admin else users.site_access(c.db, oid, c.uid)
        limit = None if got is None else set(got)
        removed = {r["name"] for r in site_configs.listing(c.db, oid) if r.get("removed_at")}
        sites = [s for s in card["sites"]
                 if (limit is None or s in limit) and s not in removed
                 and not (states.get(s) or {}).get("removed_at")]
        out.append({"id": oid, "name": card["name"], "role": role, "limit": limit,
                    "sites": sorted(sites)})
    return out


def _head(o: dict) -> dict:
    return {"id": o["id"], "name": o["name"], "role": o["role"]}


def tokens(c, form):
    staff = [o for o in _orgs(c) if o["role"] in STAFF]
    if not staff:
        return c.no(403, "Only an owner or an admin sees the tokens.")
    out = []
    for o in staff:
        live = [t for t in apitokens.listing(c.db, o["id"])
                if not t["revoked_at"] and apitokens.seen_by(t, o["limit"])]
        # Who made it: a member's email (their number means nothing to a reader); "cli"
        # stays as the command line; anyone no longer a member stays a number.
        who = {str(m["id"]): m["email"] for m in users.members(c.db, o["id"])}
        for t in live:
            t.pop("org_id", None)
            t["created_by"] = who.get(str(t.get("created_by")), t.get("created_by"))
        sites = [{"site": s, "tokens": [t for t in live if apitokens.covers(t, s)]}
                 for s in o["sites"]]
        whole = [t for t in live if not t.get("sites")]
        out.append({**_head(o), "sites": sites, "whole": whole})
    return c.ok(orgs=out)


def _app(c, site: str) -> dict | None:
    from .kit_left import _app as app_of
    return app_of(c, site)


def _lines(c, site: str, origin: str, viewer: bool = False) -> dict:
    from . import setup_items
    try:
        got = setup_items.answers(c.config, site, c.live_dir, getattr(c, "config_path", None),
                                  base=origin, accounts_db=c.db)
        lines = setup_items.items(_app(c, site), **got)
    except Exception as why:                 # noqa: BLE001 - a site that cannot be read says so
        setup_items._warn(f"the overview of {site}", why)
        return {"site": site, "done": False, "lines": None, "tools": None}
    tools = [{"name": str(t.get("name") or t.get("tool")), "state": t.get("state")}
             for t in got.get("yourtools") or () if isinstance(t, dict) and t.get("tool")]
    # A viewer gets each line's state, not its words: those name hooks, recipients and a
    # tool's own error, which Settings › To do shows to owners and admins only.
    return {"site": site, "done": setup_items.done(lines),
            "lines": [{"id": i["id"], "title": i["title"], "state": i["state"],
                       "says": "" if viewer else i["says"], "optional": bool(i.get("optional"))}
                      for i in lines],
            "tools": tools}


def setup(c, form):
    from .integrations_api import _origin
    origin = _origin(c)
    out = [{**_head(o), "sites": [_lines(c, s, origin, o["role"] not in STAFF)
                                  for s in o["sites"]]} for o in _orgs(c)]
    return c.ok(orgs=out)


_CACHE: dict[str, tuple] = {}


def _countries_of(path: Path):
    """breakdowns.json's days and today, each {state, country} (readers_by.country),
    worked out once per version of the file. Its own cache: across_sites._read keys
    by path alone, so a different pick of the same file there would be handed ours."""
    try:
        st = path.stat()
    except OSError:
        return None
    stamp = (st.st_mtime_ns, st.st_size)
    got = _CACHE.get(str(path))
    if got and got[0] == stamp:
        return got[1]
    try:
        body = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    one = lambda d: ({"state": d.get("state"),            # noqa: E731
                      "country": (d.get("readers_by") or {}).get("country")}
                     if isinstance(d, dict) else None)
    value = ({"days": {d["day"]: one(d) for d in body.get("days") or []
                       if isinstance(d, dict) and d.get("day")},
              "today": one(body.get("today"))} if isinstance(body, dict) else None)
    if len(_CACHE) > 200:
        _CACHE.clear()
    _CACHE[str(path)] = (stamp, value)
    return value


def site_countries(out, site: str, rng: str) -> dict:
    """One site's visitors by country over a range, from its own verified days:
    {days, verified, withheld, missing, countries: {code: n} or None}. None: no
    verified day of the range. A verified day with no visitor adds nothing (it is
    verified, its countries are none). Today counts only while the live count is
    today's and "ok", as across_sites.figures has it."""
    from .across_sites import _app, _read, _today
    from .files import slug
    data = Path(out) / slug(site) / "data" if out is not None else None
    row = {"days": 0, "verified": 0, "withheld": 0, "missing": 0, "countries": None}
    if data is None:
        return row
    app = _read(data / "app.json", _app)           # across_sites' own pick: one cache entry
    part = _read(data / "app_today.json", _today)
    bd = _countries_of(data / "breakdowns.json")
    if rng == "today":
        row["days"] = 1
        live = (part if part is not None else (app or {}).get("live")) or {}
        fresh = app and live.get("day") == app.get("today") and live.get("state") == "ok"
        entries = [(bd or {}).get("today") if fresh else None]
    else:
        n = int(rng.rstrip("d"))
        row["days"] = n
        try:
            anchor = date.fromisoformat((app or {}).get("anchor") or "")
        except ValueError:
            row["missing"] = n
            return row
        days = (bd or {}).get("days") or {}
        entries = [days.get((anchor - timedelta(days=i)).isoformat()) for i in range(n)]
    sums: dict[str, int] = {}
    for e in entries:
        state = e.get("state") if isinstance(e, dict) else None
        if state != "ok":
            row["withheld" if state in ("withheld", "partial") else "missing"] += 1
            continue
        row["verified"] += 1
        by = e.get("country")
        for code, n in (by.items() if isinstance(by, dict) else ()):
            sums[str(code)] = sums.get(str(code), 0) + int(n or 0)
    row["countries"] = sums if row["verified"] else None
    return row


def countries(c, form):
    rng = form.get("range") or "7d"
    if rng not in RANGES:
        return c.no(400, f"A range is one of: {', '.join(RANGES)}.")
    out_dir = getattr(c, "out", None)
    out = [{**_head(o), "sites": [{"site": s, **site_countries(out_dir, s, rng)}
                                  for s in o["sites"]]} for o in _orgs(c)]
    return c.ok(range=rng, orgs=out)


ROUTES = {"orgs/allsites/tokens": tokens, "orgs/allsites/setup": setup,
          "orgs/allsites/countries": countries}
