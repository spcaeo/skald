"""What happened to a page since it was published (DATA-CONTRACT.md,
"Page lifecycle"): page_index.json, `skald page /path` and the helper's
<page>/api/page?path=.

Publish and update dates come from the website itself, when it gives them:
`report.pages_meta` names a JSON file written at the website's deploy
({"generated", "pages": [{"path","key","locale","title","published",
"updated"}]}). Without it - or for a page it does not list - the page's
own date wins when Skald read one from the page (page_dates.py, SKALD-64, a
site with `site.page_dates` on: `date_source` "page", `published_at` the
value as the page gave it and `published_from` where: jsonld, meta, time);
else "published" is the first day the logs saw it, and `date_source` says so.

`title` is the website list's title, else the title Skald read from the page
(SKALD-70; `title_from` says where: "website", "html", "meta", "jsonld"), else null.

`updated` is the website list's date, else the latest modified date the page
itself gave ("page", `updated_at` its full value), else the sitemap's latest
lastmod ("sitemap"). `changes` lists every modified date Skald kept for the
page - the page's own and the sitemap's, with their times - one entry per
local day ({"day", "at", "sources"}, oldest first; [] when the site has no
page dates), and `check` the last read of the page ({"at", "outcome",
"status", "error"}, or null).

Change dates come from the site's sitemap too (sitemap_dates.py: each
<lastmod>, read once a day with the Crawl health fetch, kept across days).
A lastmod is when the site says the page last changed, never a publish
date: it fills "updated" only when the website's own list gives none
(`updated_source` "sitemap"; pages_meta wins, "website"). Each page also
carries `lastmod` (the latest change date its sitemap gave) and
`lastmod_seen` ([[date, the first day Skald saw it], ...], oldest first, at
most sitemap_dates.CAP), so "changed since day X" is lastmod >= X. A page
the sitemap lists but the logs never saw has a row too (published null).

Milestones - Googlebot's and Bingbot's first fetch, each AI crawler's and
assistant's, the first person, the first from a search engine and from each
assistant - are each page's earliest times, kept for good in history
(`page_milestones`, filled at every collect from the day's `page_firsts`,
which the audit recounts from the raw log). Beside them, Googlebot's and
Bingbot's latest fetch and the status it got (`googlebot_latest`,
`bingbot_latest`: the same table, the newest kept; null when never fetched).
The first leads come from the CMS: the first whose first touch landed on
the page, and the first sent from a form on it.

Time on page from the log (page_time.py): per day, and over the whole
days, the median seconds from a view to the visit's next view, the views
measured, and the views that were the visit's last page (not measured).

The daily series is the per-page blob (`day_extras` "pages", all pages,
kept `report.retention_days`), from the publish date - or the first day
seen - to yesterday; a day without figures says so (null), never 0.
"""
from __future__ import annotations

import json
import weakref
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import page_time

MAX_DAYS = 400
SINGLE = ("googlebot", "bingbot", "human", "from_search")
MULTI = ("ai_training", "ai_asked", "from_ai")
# Each crawler's newest fetch of the page, {"at", "status"} (#44).
LATEST = ("googlebot_latest", "bingbot_latest")


def _norm(path: str) -> str:
    """One page whether asked for with or without its trailing slash."""
    path = (path or "").split("?", 1)[0]
    return path if path == "/" or path.endswith("/") else path + "/"


def load_meta(config: dict) -> tuple[dict, dict]:
    """({normalised path: entry}, meta) from report.pages_meta."""
    raw = ((config or {}).get("report") or {}).get("pages_meta")
    if not raw:
        return {}, {"source": None, "generated": None}
    try:
        got = json.loads(Path(str(raw)).read_text())
    except (OSError, ValueError):
        return {}, {"source": None, "generated": None}
    pages = {}
    for entry in got.get("pages") or []:
        if isinstance(entry, dict) and str(entry.get("path", "")).startswith("/"):
            pages[_norm(entry["path"])] = entry
    return pages, {"source": "website", "generated": got.get("generated")}


def _local(iso: str | None, tz) -> str | None:
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso).astimezone(tz).isoformat(timespec="seconds")
    except ValueError:
        return iso


def _empty() -> dict:
    return {k: None for k in SINGLE + LATEST} | {k: [] for k in MULTI}


def _status(via: str) -> int | None:
    return int(via) if str(via).isdigit() else None


def milestones(history, site: str, path: str | None, tz) -> dict[str, dict]:
    """{path: {"googlebot": {"at"}, ..., "ai_training": [{"who","at"}], ...,
    "googlebot_latest": {"at", "status"}}}, both spellings of a path merged
    (the earliest wins; for a LATEST kind the newest)."""
    out: dict[str, dict] = {}
    for p, kind, who, at, via in history.milestones(site, path):
        got = out.setdefault(_norm(p), _empty())
        if kind in LATEST:
            if got[kind] is None or (at, via) > (got[kind]["_at"], got[kind]["_via"]):
                got[kind] = {"at": _local(at, tz), "status": _status(via), "_at": at,
                             "_via": via}
        elif kind in SINGLE:
            if got[kind] is None or at < got[kind]["_at"]:
                got[kind] = {"at": _local(at, tz), "_at": at,
                             **({"who": via} if kind == "from_search" else {})}
        elif kind in MULTI:
            same = next((m for m in got[kind] if m["who"] == who), None)
            if same is None:
                got[kind].append({"who": who, "at": _local(at, tz), "_at": at})
            elif at < same["_at"]:
                same.update(at=_local(at, tz), _at=at)
    for got in out.values():
        for kind in SINGLE + LATEST:
            if got[kind]:
                got[kind].pop("_at", None)
                got[kind].pop("_via", None)
        for kind in MULTI:
            got[kind].sort(key=lambda m: m["_at"])
            for m in got[kind]:
                m.pop("_at", None)
    return out


def _leads(config: dict, tz) -> tuple[dict, dict]:
    """({path: first lead landed ISO}, {path: first lead sent from ISO})."""
    from .leads import _touch, _utc, connect, counted, db_path, read_rows
    path = db_path(config)
    landed, sent = {}, {}
    if path is None:
        return landed, sent
    try:
        db = connect(path)
        try:
            rows = read_rows(db)
        finally:
            db.close()
    except Exception:                   # noqa: BLE001 - the milestone is null
        return landed, sent
    for row in rows:
        if not counted(row) or row.get("type") == "demo_opened":
            continue
        when = _utc(row.get("created_at"))
        if when is None:
            continue
        iso = when.astimezone(tz).isoformat(timespec="seconds")
        touch = _touch(row.get("first_touch")) or {}
        for target, where in ((landed, touch.get("landingPath")), (sent, row.get("page"))):
            if where:
                key = _norm(str(where))
                if key not in target or iso < target[key]:
                    target[key] = iso
    return landed, sent


def _pages_blobs(history, key: str):
    """(day, parsed pages blob) of every stored day, oldest first, one at a
    time; a blob that does not parse is left out."""
    for day, data in history.db.execute(
            "SELECT day, data FROM day_extras WHERE site = ? AND kind = 'pages' ORDER BY day",
            (key,)):
        try:
            yield day, json.loads(data)
        except ValueError:
            continue


def _first_seen(history, key: str) -> dict[str, str]:
    """{normalised path: the first day its page blob shows it}."""
    out: dict[str, str] = {}
    for day, paths in _pages_blobs(history, key):
        for p in paths:
            out.setdefault(_norm(p), day)
    return out


def _published(path: str, meta: dict, seen: dict,
               own: dict | None = None) -> tuple[str | None, str | None, str]:
    entry = meta.get(path)
    if entry and entry.get("published"):
        return entry["published"], entry.get("updated"), "website"
    mine = ((own or {}).get(path) or {}).get("published")
    if mine and mine.get("day"):
        return mine["day"], None, "page"
    return seen.get(path), None, "first seen"


def _title(path: str, meta: dict, own: dict | None = None) -> tuple[str | None, str | None]:
    """(title, title_from): the website's list's title ("website"), else the
    page's own (SKALD-70: "html", "meta" or "jsonld", where it was read), else none."""
    got = (meta.get(path) or {}).get("title")
    if got:
        return got, "website"
    mine = ((own or {}).get(path) or {}).get("title")
    return (mine["text"], mine["from"]) if mine else (None, None)


def own_dates(history, site: str, tz) -> dict:
    """page_dates.view for the site: {} when it has none (or no such table)."""
    return own_dates_all(history, site, tz)[0]


def own_dates_all(history, site: str, tz) -> tuple[dict, list]:
    """(own_dates, the days the sitemap re-dated many pages by those rows)."""
    from . import page_dates
    try:
        return page_dates.view_all(history.db, site, tz)
    except Exception:                    # noqa: BLE001 - dates are never worth a failed page
        return {}, []


# ------------------------------------------------------------ change dates

def site_folder(config: dict, site: str | None = None) -> Path | None:
    """The site's live folder (its sitemaps/ are there): the config's own,
    or sites/<slug> beside it when the config is another site's (the helper
    and MCP answer every site with the main config)."""
    raw = ((config or {}).get("_resolved") or {}).get("live_dir")
    if not raw:
        return None
    from .config import site_name
    from .files import slug
    if site and site != site_name(config or {}):
        return Path(raw) / "sites" / slug(site)
    return Path(raw)


def sitemap_changes(config: dict, folder) -> tuple[dict, dict | None]:
    """({normalised path: {"lastmod", "lastmod_seen", "marks"}}, about) from the
    sitemap's lastmod history. Both spellings of a path are one page: their
    [date, day seen] pairs together, sorted by the day seen (then the date), a
    date kept once (the first day seen), the last CAP; `lastmod` the latest
    date. `marks`: the update marks those dates make by redates.py (SKALD-82;
    no baseline, no re-dated day), [{"day", "at", "sources": ["sitemap"],
    "others"}]. `about`: {"day", "dated", "missing", "invalid", "future",
    "redates"} of the last day merged (redates: the re-dated days), or None."""
    from . import redates, sitemap, sitemap_dates
    if folder is None or not sitemap.enabled(config):
        return {}, None
    kept = sitemap_dates.load(folder)
    pairs: dict[str, list] = {}
    cut = set()
    for path, entry in kept.items():
        pairs.setdefault(_norm(path), []).extend(
            (str(d), str(day)) for d, day in entry.get("seen") or [])
        if len(entry.get("seen") or []) >= sitemap_dates.CAP:
            cut.add(_norm(path))
    out = {}
    for path, got in pairs.items():
        got.sort(key=lambda x: (x[1], x[0]))
        dates, seen = set(), []
        for d, day in got:
            if d not in dates:
                dates.add(d)
                seen.append([d, day])
        out[path] = {"lastmod": max(dates) if dates else None,
                     "lastmod_seen": seen[-sitemap_dates.CAP:]}
    marks, bulk = redates.judge({p: [(d, day) for d, day in got] for p, got in pairs.items()},
                                cut)
    for path, entry in out.items():
        entry["marks"] = [{"day": d, "at": d, "sources": ["sitemap"], "others": n}
                          for d, n in (marks.get(path) or {}).items()]
    day = sitemap_dates.last_day(folder)
    entry = (sitemap.entry_for(folder, date.fromisoformat(day)) if day else None)
    counts = (entry[1].get("lastmod") or {}) if entry and entry[0] == day else {}
    about = ({"day": day, **{k: counts.get(k) for k in ("dated", "missing", "invalid",
                                                       "future")}, "redates": bulk}
             if day else None)
    return out, about


def _redates(own: dict, bulk: list, lastmod: dict | None) -> list:
    """The days the sitemap re-dated many pages (SKALD-82, redates.py), as
    page_index's meta says them: by the page dates' rows when the site has any,
    else by the sitemap history."""
    return bulk if own else ((lastmod or {}).get("redates") or [])


def redated(config: dict, folder, history=None, site: str | None = None) -> list:
    """page_index's `redates` for the site (audit_page_dates and audit_lastmod
    compare it with their own count)."""
    from .config import site_name
    from .window import zone
    _, about = sitemap_changes(config, Path(folder) if folder is not None else None)
    own, bulk = (own_dates_all(history, site or site_name(config or {}), zone(config or {}))
                 if history is not None else ({}, []))
    return _redates(own, bulk, about)


def _updated(path: str, meta: dict, changes: dict,
             own: dict | None = None) -> tuple[str | None, str | None]:
    """(updated, updated_source): the website's own date wins, then the page's
    own modified date, then the sitemap's."""
    got = (meta.get(path) or {}).get("updated")
    if got:
        return got, "website"
    mine = ((own or {}).get(path) or {}).get("modified")
    if mine and mine.get("day"):
        return mine["day"], "page"
    got = (changes.get(path) or {}).get("lastmod")
    return (got, "sitemap") if got else (None, None)


def _dated(path: str, meta: dict, changes: dict, own: dict | None = None) -> dict:
    updated, source = _updated(path, meta, changes, own)
    mine = changes.get(path) or {}
    page = (own or {}).get(path) or {}
    # SKALD-82: the marks a page's sitemap history alone makes, for a page whose
    # page dates' rows hold no sitemap date (else their `changes` judge them).
    return {"updated": updated, "updated_source": source,
            "updated_at": (page.get("modified") or {}).get("at") if source == "page" else None,
            "lastmod": mine.get("lastmod"), "lastmod_seen": mine.get("lastmod_seen") or [],
            "lastmod_marks": [] if page.get("sitemap_rows") else mine.get("marks") or [],
            "published_at": (page.get("published") or {}).get("at"),
            "published_from": (page.get("published") or {}).get("from"),
            "changes": page.get("changes") or [], "check": page.get("check")}


def page_dates(config: dict, folder, history=None, site: str | None = None) -> dict:
    """{path: {"updated", "updated_source", "updated_at", "lastmod", "lastmod_seen",
    "published_at", "published_from", "changes", "check"}} for every page the
    website, the sitemap or the page itself dates: what page_index.json and the
    story show (audit_lastmod.py and audit_page_dates.py compare them with their
    own reading). `history` and `site` bring the page's own dates (page_dates.py);
    a page with any adds "published" and "date_source" as page_index.json shows
    them when they are not the first day seen (null then)."""
    from .config import site_name
    from .window import zone
    meta, _ = load_meta(config)
    changes, _ = sitemap_changes(config, Path(folder) if folder is not None else None)
    own = own_dates(history, site or site_name(config or {}), zone(config or {})) \
        if history is not None else {}
    out = {}
    for path in set(meta) | set(changes) | set(own):
        out[path] = _dated(path, meta, changes, own)
        if path in own:                  # the publish date the page shows, when not first seen
            published, _, source = _published(path, meta, {}, own)
            out[path].update(published=published if source != "first seen" else None,
                             date_source=source if source != "first seen" else None)
            out[path]["title"], out[path]["title_from"] = _title(path, meta, own)
    return out


# ------------------------------------------------------------ page_index.json

# page_index.json is the same on a site's every page (a view gets the
# site's), so one dashboard run works it out once per site: kept per open
# History file, which a run reads and never writes while it draws.
_INDEX: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()


def build(p) -> dict:
    """page_index.json (the whole site's page only; a view gets the same)."""
    site = p.key.split("::", 1)[0]
    done = _INDEX.setdefault(p.history, {})
    tag = (site, p.today, p.anchor)
    if tag not in done:
        done[tag] = _build(p, site)
    return done[tag]


def _build(p, site: str) -> dict:
    meta, about = load_meta(p.config)
    folder = getattr(p, "live_dir", None)
    changes, about["lastmod"] = sitemap_changes(
        p.config, Path(folder) if folder is not None else site_folder(p.config, site))
    seen = _first_seen(p.history, site)
    own, bulk = own_dates_all(p.history, site, p.tz)
    about["redates"] = _redates(own, bulk, about["lastmod"])
    marks = milestones(p.history, site, None, p.tz)
    landed, sent = _leads(p.config, p.tz)
    views = {"7": Counter(), "30": Counter(), "r30": Counter()}
    for d, blob in p.history.extras(site, p.anchor - timedelta(days=29), p.anchor,
                                    ("pages",)).items():
        recent = d >= (p.anchor - timedelta(days=6)).isoformat()
        for path, v in (blob.get("pages") or {}).items():
            k = _norm(path)
            views["30"][k] += int(v.get("views", 0))
            views["r30"][k] += int(v.get("readers", 0))
            if recent:
                views["7"][k] += int(v.get("views", 0))
    rows = []
    for path in sorted(set(meta) | set(seen) | set(changes) | set(own)):
        published, _, source = _published(path, meta, seen, own)
        title, title_from = _title(path, meta, own)
        m = marks.get(path) or {}
        first_ai = [x["at"] for x in m.get("from_ai") or []]
        rows.append({
            "path": path, "title": title, "title_from": title_from,
            "locale": (meta.get(path) or {}).get("locale"),
            "published": published, "date_source": source,
            **_dated(path, meta, changes, own), "first_seen": seen.get(path),
            "days_since_publish": ((p.today - date.fromisoformat(published)).days
                                   if published else None),
            "milestones": {"googlebot": (m.get("googlebot") or {}).get("at"),
                           "bingbot": (m.get("bingbot") or {}).get("at"),
                           "human": (m.get("human") or {}).get("at"),
                           "from_search": (m.get("from_search") or {}).get("at"),
                           "from_ai": min(first_ai) if first_ai else None,
                           "lead": min([x for x in (landed.get(path), sent.get(path)) if x],
                                       default=None)},
            "views_7d": views["7"].get(path, 0), "views_30d": views["30"].get(path, 0),
            "readers_30d": views["r30"].get(path, 0)})
    return {"meta": about, "pages": rows}


# ------------------------------------------------------------ one page's story

def story(history, site: str, path: str, config: dict, tz, today: date) -> dict:
    path = _norm(path)
    meta, _ = load_meta(config)
    # One pass over the page blobs: every path's first day, and this page's
    # entries per day (each blob is parsed once, and only this page is kept).
    seen: dict[str, str] = {}
    mine: dict[str, list] = {}
    for day, pages in _pages_blobs(history, site):
        for p in pages:
            seen.setdefault(_norm(p), day)
        if pages is not None:
            mine[day] = [(p, v) for p, v in pages.items() if _norm(p) == path]
    changes, _ = sitemap_changes(config, site_folder(config, site))
    own = own_dates(history, site, tz)
    if path not in meta and path not in seen and path not in changes and path not in own:
        return {"ok": False, "error": "no such page in the website's list, its sitemap or "
                                      "the logs"}
    published, _, source = _published(path, meta, seen, own)
    marks = milestones(history, site, None, tz).get(path) or _empty()
    landed, sent = _leads(config, tz)
    start = date.fromisoformat(published or seen.get(path) or today.isoformat())
    last = today - timedelta(days=1)
    start = max(start, last - timedelta(days=MAX_DAYS - 1))
    days = []
    timed: list[dict] = []          # the page's blob rows of the whole days (time on page)
    timed_days = 0
    if start <= last:
        for e in history.daily(site, start, last):
            d = e["day"].isoformat()
            row = {"day": d, "state": e["state"],
                   "days_since_publish": (e["day"] - date.fromisoformat(published)).days
                   if published else None}
            pages = mine.get(d)
            if e["state"] in ("ok", "partial") and pages is not None:
                got = Counter()
                parts = {"sources": Counter(), "assistants": Counter(), "countries": Counter()}
                for p, v in pages:
                    for k in ("readers", "views", "ai_asked", "ai_training", "search"):
                        got[k] += int(v.get(k, 0))
                    for k in parts:
                        parts[k].update({a: int(b) for a, b in (v.get(k) or {}).items()})
                row.update({k: got[k] for k in ("readers", "views", "ai_asked", "ai_training",
                                                 "search")},
                           **{k: dict(c) for k, c in parts.items()},
                           time_on_page=page_time.figure([v for _, v in pages]))
                if e["state"] == "ok":
                    timed.extend(v for _, v in pages)
                    timed_days += 1
            else:
                row.update({k: None for k in ("readers", "views", "ai_asked", "ai_training",
                                              "search", "sources", "assistants", "countries",
                                              "time_on_page")})
            days.append(row)
    whole = page_time.figure(timed) if timed_days else None
    entry = meta.get(path) or {}
    title, title_from = _title(path, meta, own)
    return {"ok": True, "path": path, "title": title, "title_from": title_from,
            "locale": entry.get("locale"),
            "published": published, "date_source": source,
            **_dated(path, meta, changes, own), "first_seen": seen.get(path),
            "days_since_publish": (today - date.fromisoformat(published)).days
            if published else None,
            "milestones": {**marks,
                           "lead_landed": {"at": landed[path]} if path in landed else None,
                           "lead_sent": {"at": sent[path]} if path in sent else None},
            # Over the whole, verified days (page_time.py); None: not recorded.
            "time_on_page": ({**whole, "min_measured": page_time.MIN_MEASURED,
                              "days": timed_days} if whole is not None else None),
            "days": days}


def cmd_page(ctx) -> int:
    from .store import History
    with History(ctx.db_path) as history:
        got = story(history, ctx.site, ctx.args.path, ctx.config, ctx.tz, ctx.now.date())
    if ctx.args.json or not got.get("ok"):
        ctx.out(json.dumps(got, indent=1))
        return 0 if got.get("ok") else 1
    ctx.out(f"{got['path']}  {got.get('title') or ''}")
    ctx.out(f"  published {got['published']} ({got['date_source']}), "
            f"{got['days_since_publish']} days ago; first seen {got['first_seen']}")
    if got.get("published_at"):
        ctx.out(f"  the page says published {got['published_at']} ({got['published_from']})")
    if got.get("updated"):
        ctx.out(f"  changed {got.get('updated_at') or got['updated']} "
                f"(from the {got['updated_source']})")
    for c in got.get("changes") or []:
        ctx.out(f"  modified {c['at']} ({', '.join(c['sources'])})")
    for d, day in got.get("lastmod_seen") or []:
        ctx.out(f"  sitemap lastmod {d}, first seen {day}")
    for kind, value in got["milestones"].items():
        if isinstance(value, list):
            for m in value:
                ctx.out(f"  {kind:<12} {m['who']:<24} {m['at']}")
        elif value:
            ctx.out(f"  {kind:<12} {value.get('who', ''):<24} {value['at']}"
                    + (f"  status {value['status']}" if value.get("status") else ""))
    t = got.get("time_on_page")
    if t:
        ctx.out(f"  time on page (whole days): median {t['median_s']} s over {t['measured']} "
                f"views measured; {t['not_measured_last_page']} not measured (last page of "
                f"the visit); no median under {t['min_measured']}")
    for d in got["days"]:
        ctx.out(f"  {d['day']} {d['state']:<8} readers {d['readers']}  views {d['views']}  "
                f"AI {d['ai_asked']}/{d['ai_training']}  search {d['search']}")
    return 0


def add_command(sub) -> None:
    p = sub.add_parser("page", help="one page's story since it was published")
    p.add_argument("path")
    p.add_argument("--json", action="store_true")
    p.set_defaults(run=cmd_page)
