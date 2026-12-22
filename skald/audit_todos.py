"""The second count of the lost pages and the to-dos (2.35: lost_pages.py, todos.py).

lost_pages.py and todos.py add up what the history's day blobs hold, in Python,
from the Page's loaded days. This module counts the same figures again by its own
road: its own SQL over history.sqlite (the `days`, `day_extras`, `counts` and
`journeys` tables), its own reading of each blob, its own path rules written again
from DATA-CONTRACT.md, and its own reading of the sitemap files beside the history.
It shares only the name lists in lost_pages.py (MACHINE, OURS, PAGE_ENDINGS,
MARKDOWN_ENDINGS, WHO), the thresholds in todos.py (LIMITS), and one rule,
closest_page.closest (does an old address have a live page like it? #23).

  check_lost    lost_pages.json: every lost address and its people, search and AI
                asks; the Markdown asks split by whether the page is live; the totals
  check_todos   todos.json: each to-do's figures, and each re-check's figures after
                the day it was marked done (a fix that names addresses: its last days, their
                addresses' last day and the earlier addresses, and for server errors the
                folded tail, SKALD-115), the short outages taken out of the server
                errors (SKALD-116: outages_of, its own scan of the minute rows),
                the addresses it names as still failing,
                and the status the Insights card shows (open, checking, failed, passed)

A figure the recount does not find the same is withheld, never shown: the list is
replaced by the reasons (lost_pages.json `withheld`), a to-do is left out and named
(todos.json `withheld`).
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from .todos import LIMITS, STILL_MOST
from .closest_page import Live, closest
from .lost_pages import MACHINE, MARKDOWN_ENDINGS, OURS, PAGE_ENDINGS, WHO

ERRORS_KIND = "server_error_page"     # history's counts: 5xx by path (DATA-CONTRACT.md)
MINUTE_KIND = "server_error_minute"   # "HH:MM path": 5xx in that minute (SKALD-116)
MINUTE_HITS_KIND = "server_error_minute_hits"   # "HH:MM": every request in that minute
OTHER = "(all others)"                # a folded tail: real requests, no one address
GROUPS = ("people", "answer_engines", "search_engines", "bots", "ours")


# ------------------------------------------------------------------ reading history

def verified_days(db, key: str, first: str | None, last: str | None) -> list[str]:
    """The days in [first, last] whose figures stand (verified: whole or partial)."""
    if not first or not last:
        return []
    return [r[0] for r in db.execute("SELECT day FROM days WHERE site = ? AND day >= ? AND day <= ? "
                                     "AND verified = 1 ORDER BY day", (key, first, last))]


def _blobs(db, key: str, days: list[str], kind: str) -> dict[str, object]:
    if not days:
        return {}
    marks = ",".join("?" * len(days))
    out = {}
    for d, data in db.execute(f"SELECT day, data FROM day_extras WHERE site = ? AND kind = ? "
                              f"AND day IN ({marks})", (key, kind, *days)):
        try:
            out[d] = json.loads(data)
        except ValueError:
            continue
    return out


def _sort(path: str) -> str | None:
    """This module's own reading of an address: page, markdown, sitemap or None."""
    if not path or path[0] != "/" or path[:2] == "//":
        return None
    bare = path.partition("?")[0].lower()
    first = "/" + bare[1:].split("/")[0]
    if first in OURS:                  # Skald's own addresses (#16), with or without a slash
        return None
    last = [s for s in bare.split("/") if s]
    name = last[-1] if last else ""
    if name.find("sitemap") >= 0 and (name[-4:] == ".xml" or name[-7:] == ".xml.gz"):
        return "sitemap"
    for start in MACHINE:
        if bare[:len(start)] == start:
            return None
    for end in MARKDOWN_ENDINGS:
        if name[-len(end):] == end:
            return "markdown"
    if "." in name:
        dot = name[name.rindex("."):]
        if 1 < len(dot) <= 9 and dot[1:].isascii() and dot[1:].isalnum() and dot not in PAGE_ENDINGS:
            return None
    return "page"


def asks(db, key: str, days: list[str]) -> dict[str, dict]:
    """{path: {"people", "search", "ai", "ai_asked", "ai_training", "last", "gone", "asked"}} of
    the days' 404 rows, probes left out; "gone" is the last day of a 410 (2.38.0: an answer
    given on purpose, never an ask), "last" the last day of a 404, "asked" the last day of a
    404 to people, a search engine or AI."""
    out: dict[str, dict] = {}
    for d, rows in sorted(_blobs(db, key, days, "not_found").items()):
        for r in rows if isinstance(rows, list) else []:
            status = int(r.get("status") or 0)
            if r.get("probe") is True or status not in (404, 410):
                continue
            slot = out.setdefault(r["path"], {"people": 0, "search": 0, "ai": 0, "ai_asked": 0,
                                              "ai_training": 0, "last": "", "gone": "", "asked": ""})
            if status == 410:
                slot["gone"] = d if d > slot["gone"] else slot["gone"]
                continue
            who = WHO.get(r.get("group"))
            if who is not None:
                slot[who] += int(r["n"])
                slot["asked"] = d if d > slot["asked"] else slot["asked"]      # SKALD-116
            if r.get("group") in ("ai_asked", "ai_training"):
                slot[r["group"]] += int(r["n"])
            slot["last"] = d if d > slot["last"] else slot["last"]
    return out


def served(db, key: str, days: list[str]) -> dict[str, str]:
    """{path: the last of the days it was served as a page}, from the pages blobs."""
    out: dict[str, str] = {}
    for d, pages in _blobs(db, key, days, "pages").items():
        for path, v in (pages or {}).items():
            if sum(int(v.get(k) or 0) for k in ("views", "search", "ai_asked", "ai_training")):
                out[path] = max(out.get(path, ""), d)
    return out


def sitemap(live_dir, day: str | None) -> frozenset | None:
    """The sitemap's paths kept for `day` or the latest day before it, read from
    sitemaps/days.json and the list it names; None when none is kept."""
    if live_dir is None or not day:
        return None
    folder = Path(live_dir) / "sitemaps"
    try:
        days = json.loads((folder / "days.json").read_text())
        kept = max(d for d in days if d <= day)
        paths = json.loads((folder / f"{days[kept]['list']}.json").read_text())["paths"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return frozenset(paths)


def _same(what: str, mine, theirs, out: list) -> None:
    if mine != theirs:
        out.append(f"{what}: the second count finds {mine}, the list says {theirs}")


# ------------------------------------------------------------------ lost pages

def ignored_of(config, live_dir, key: str, until: str | None = None, state: str = "ignored") -> dict[str, str]:
    """SKALD-116: {address: the day it was marked} for the addresses whose newest mark (at or
    before `until`, the moment the list read the marks up to) is `state` ("ignored", or
    "fixed"), by this module's own SQL over the install's accounts.sqlite (opened read-only):
    none without accounts."""
    import sqlite3
    from .settings_store import accounts_file
    path = accounts_file(config) or (accounts_file(config, live_dir) if live_dir else None)
    if path is None:
        return {}
    newest: dict[str, tuple] = {}
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        try:
            for item, mark, day in con.execute(
                    "SELECT item, state, day FROM todo_marks WHERE site = ? AND item LIKE 'path:%' AND at <= ? "
                    "ORDER BY at, rowid", (key.split("::", 1)[0], until or "9999")):
                newest[item] = (mark, day)
        finally:
            con.close()
    except sqlite3.Error:                 # no table yet: nothing marked
        return {}
    return {item[5:]: day for item, (got, day) in newest.items() if got == state}


def recount_lost(db, key: str, first, last, live_dir, anchor: str | None, ignored=(), fixed=None) -> dict:
    """The lost addresses and the Markdown asks, counted by this module's road; a lost address
    marked ignored (SKALD-116: `ignored`, ignored_of's) counted apart, in `ignored`; one marked
    fixed (`fixed`: {path: day}) left out unless asked for again after the day of its mark."""
    fixed = fixed or {}
    days = verified_days(db, key, first, last)
    found = asks(db, key, days)
    seen = served(db, key, days)
    listed = sitemap(live_dir, anchor) or frozenset()
    live = set(seen) | set(listed)
    lower = {p.lower().rstrip("/") or "/": p for p in live}
    lost, md_live, md_other, apart = {}, {}, {}, {}
    for path, f in found.items():
        kind = _sort(path)
        if kind == "page" and f["people"] + f["search"] + f["ai"] and path not in listed \
                and seen.get(path, "") < f["last"] and not (f["gone"] and f["gone"] >= f["last"]) \
                and not (path in fixed and f["asked"] <= fixed[path]):
            (apart if path in ignored else lost)[path] = (f["people"], f["search"], f["ai"])
        elif kind == "markdown" and f["ai"]:
            stem = path.partition("?")[0]
            stem = stem[:stem.lower().rindex(".md")]
            if stem.lower()[-6:] == "/index":
                stem = stem[:-6] or "/"
            page = lower.get(stem.lower().rstrip("/") or "/")
            (md_live if page else md_other)[path] = f["ai"]
    return {"lost": lost, "md_live": md_live, "md_other": md_other, "ignored": apart}


def check_lost(db, key: str, first, last, body: dict, found=None, live_dir=None,
               anchor: str | None = None, config=None, until: str | None = None) -> list[str]:
    """Problems with lost_pages.json's figures (empty: they match)."""
    if found is not None:
        live_dir, anchor = live_dir or getattr(found, "live_dir", None), anchor or getattr(found, "anchor", None)
    ignored = ignored_of(config, live_dir, key, until)
    got = recount_lost(db, key, first, last, live_dir, anchor, ignored, ignored_of(config, live_dir, key, until, "fixed"))
    out: list[str] = []
    theirs = {r["path"]: (r["people"], r["search"], r["ai"]) for r in body.get("lost") or []}
    _same("lost addresses", len(got["lost"]), len(theirs), out)
    for path in sorted(set(got["lost"]) | set(theirs))[:2000]:
        if got["lost"].get(path) != theirs.get(path):
            out.append(f"{path}: the second count finds {got['lost'].get(path)} (people, search, AI), "
                       f"the list says {theirs.get(path)}")
            if len(out) > 5:
                break
    # SKALD-116: the addresses marked ignored, apart, each with its own asks and its day.
    apart = {r["path"]: (r["people"], r["search"], r["ai"], r.get("ignored")) for r in body.get("ignored") or []}
    if apart != {p: (*v, ignored[p]) for p, v in got["ignored"].items()}:
        out.append(f"ignored addresses: the second count finds {len(got['ignored'])} "
                   f"{sorted(got['ignored'])[:3]}, the list says {len(apart)} {sorted(apart)[:3]}")
    md = body.get("markdown") or {}
    for part, name in (("live", "md_live"), ("other", "md_other")):
        mine = {r["path"]: r["ai"] for r in md.get(part) or []}
        _same(f"Markdown asks ({part})", got[name], mine, out)
    t = body.get("totals") or {}
    _same("people's asks", sum(v[0] for v in got["lost"].values()), t.get("people"), out)
    _same("search engines' asks", sum(v[1] for v in got["lost"].values()), t.get("search"), out)
    _same("AI's asks", sum(v[2] for v in got["lost"].values()), t.get("ai"), out)
    return out[:6]


# ------------------------------------------------------------------ the to-dos

def outages_of(db, key: str, days: list[str]) -> tuple[list[dict], dict[str, Counter]]:
    """(the days' short outages [{day, from, to, minutes, errors, paths}], {day: Counter{address:
    its 5xx inside them}}), by this module's own SQL over the minute rows and its own scan of
    each day's 1,440 minutes (SKALD-116). It shares only LIMITS and the kind names."""
    if not days:
        return [], {}
    memo = (id(db), key, tuple(days))
    if memo in _OUTAGES:
        return _OUTAGES[memo]
    marks = ",".join("?" * len(days))
    errs: dict[str, list] = {}
    reqs: dict[str, list] = {}
    for d, kind, name, n in db.execute(
            f"SELECT day, kind, name, n FROM counts WHERE site = ? AND kind IN (?, ?) AND day IN ({marks}) "
            f"AND day IN (SELECT day FROM counts WHERE site = ? AND kind = ?) ORDER BY day",
            (key, MINUTE_KIND, MINUTE_HITS_KIND, *days, key, ERRORS_KIND)):
        at = int(name[0:2]) * 60 + int(name[3:5])
        if kind == MINUTE_HITS_KIND:
            reqs.setdefault(d, [0] * 1440)[at] += int(n)
        else:
            errs.setdefault(d, [Counter() for _ in range(1440)])[at][name[6:]] += int(n)
    found, inside = [], {}
    L = LIMITS
    for d in sorted(errs):
        e, r = errs[d], reqs.get(d, [0] * 1440)
        k = [sum(c.values()) for c in e]
        low = [i for i in range(1440) if k[i] >= L["outage_minute_errors"]
               and k[i] >= L["outage_low_share"] * max(r[i], k[i])]
        high = {i for i in low if k[i] >= L["outage_peak_errors"] and k[i] >= L["outage_high_share"] * max(r[i], k[i])}
        start = 0
        while start < len(low):
            end = start
            while end + 1 < len(low) and low[end + 1] - low[end] <= L["outage_gap_minutes"]:
                end += 1
            run, a, b = low[start:end + 1], low[start], low[end]
            start = end + 1
            if not high.intersection(run):
                continue
            hit = Counter()
            for i in range(a, b + 1):
                hit += e[i]
            if len(hit) < L["outage_min_paths"] or sum(hit.values()) < L["outage_min_errors"]:
                continue
            found.append({"day": d, "from": f"{a // 60:02d}:{a % 60:02d}", "to": f"{b // 60:02d}:{b % 60:02d}",
                          "minutes": b - a + 1, "errors": sum(hit.values()), "paths": len(hit)})
            inside.setdefault(d, Counter()).update(hit)
    _OUTAGES[memo] = (found, inside)
    return found, inside


_OUTAGES: dict = {}      # one scan per window while check_todos runs (cleared at its start)


def errors(db, key: str, days: list[str]) -> tuple[int, Counter, Counter]:
    """(5xx responses, by path outside the short outages, by group) over the days, from history's
    counts rows (SKALD-116: an outage's errors come off its addresses; one folded into the
    day's tail comes off the tail)."""
    if not days:
        return 0, Counter(), Counter()
    total = sum(sum(c.values()) for c in errors_by_day(db, key, days).values())
    by_path = Counter()
    for left in errors_by_day(db, key, days, outside=True).values():
        by_path.update(left)
    by_path = +by_path
    marks = ",".join("?" * len(days))
    by_group = Counter()
    for g in GROUPS:
        row = db.execute(f"SELECT SUM(n) FROM counts WHERE site = ? AND kind = ? AND name = '5xx' "
                         f"AND day IN ({marks})", (key, f"status_{g}", *days)).fetchone()
        by_group[g] = int(row[0] or 0)
    return total, by_path, by_group


def errors_by_day(db, key: str, days: list[str], outside: bool = False) -> dict[str, Counter]:
    """{day: Counter{address: 5xx}} from history's counts rows; `outside`: with the short
    outages' errors taken off (SKALD-116)."""
    if not days:
        return {}
    marks = ",".join("?" * len(days))
    out: dict[str, Counter] = {}
    for d, name, n in db.execute(f"SELECT day, name, n FROM counts WHERE site = ? AND kind = ? "
                                 f"AND day IN ({marks})", (key, ERRORS_KIND, *days)):
        out.setdefault(d, Counter())[name] += int(n)
    if outside:
        for d, hit in outages_of(db, key, days)[1].items():
            if d in out:
                named = set(out[d]) - {OTHER}
                for path, n in hit.items():
                    out[d][path if path in named else OTHER] -= n
    return out


def landings(db, key: str, days: list[str], path: str) -> dict:
    """The visits that started on `path` over the days, from the stored journeys:
    {"visits", "one_page", "posted", "sources": Counter}."""
    out = {"visits": 0, "one_page": 0, "posted": 0, "sources": Counter()}
    if not days:
        return out
    marks = ",".join("?" * len(days))
    for (data,) in db.execute(f"SELECT data FROM journeys WHERE site = ? AND day IN ({marks})",
                              (key, *days)):
        try:
            j = json.loads(data)
        except ValueError:
            continue
        if j.get("landing") != path:
            continue
        out["visits"] += 1
        out["one_page"] += int(j.get("pages") or 0) == 1
        out["posted"] += bool(j.get("posted"))
        out["sources"][j.get("source") or ""] += 1
    return out


def _after(day: str, days: list[str]) -> list[str]:
    return [d for d in days if d > day]


def figures_of(db, key: str, todo: dict, days: list[str], live_dir=None, anchor=None,
               before: list[str] | None = None, ignored=(), fixed=None) -> dict:
    """A to-do's figures over `days`, this module's way. `before`: for a re-check of the
    old addresses, the days before the mark that name which addresses they were."""
    kind = todo["kind"]
    if kind == "lost":
        if before is not None:
            old = {p for p, f in asks(db, key, before).items()
                   if _sort(p) == "page" and f["people"] + f["search"] + f["ai"]} - set(ignored)
            now = asks(db, key, days)
            return {"asked": sum(f["people"] + f["search"] + f["ai"] for p, f in now.items() if p in old)}
        got = recount_lost(db, key, days[0] if days else None, days[-1] if days else None,
                           live_dir, anchor, ignored, fixed)["lost"]
        return {"paths": len(got), "people": sum(v[0] for v in got.values()),
                "search": sum(v[1] for v in got.values()), "ai": sum(v[2] for v in got.values())}
    if kind == "markdown":
        got = recount_lost(db, key, days[0] if days else None, days[-1] if days else None,
                           live_dir, anchor)
        return {"pages": len(got["md_live"]), "asks": sum(got["md_live"].values())} if before is None \
            else {"asked": sum(got["md_live"].values()) + sum(got["md_other"].values())}
    if kind == "sitemap":
        mine = {p: f for p, f in asks(db, key, days).items() if _sort(p) == "sitemap"
                and (before is not None or not (f["gone"] and f["gone"] >= f["last"]))}
        got = {p: f["search"] + f["ai"] for p, f in mine.items() if f["search"] + f["ai"]}
        return {"paths": len(got), "asked": sum(got.values()),
                "search": sum(f["search"] for f in mine.values())} if before is None else \
            {"asked": sum(got.values())}
    if kind == "errors":
        total, by_path, by_group = errors(db, key, days)
        named = [k for k in by_path if k != OTHER]
        outs = outages_of(db, key, days)[0]
        return {"errors": total, "paths": len(named), "people": by_group["people"], "outages": len(outs),
                "outage_errors": sum(o["errors"] for o in outs)} if before is None \
            else {"errors": total, "people": by_group["people"]}
    if kind == "leave":
        got = landings(db, key, days, todo["subject"])
        return {"visits": got["visits"], "one_page": got["one_page"], "posted": got["posted"]}
    return {}


def still_of(db, key: str, todo: dict, after: list[str], before: list[str], live_dir=None, anchor=None,
             ignored=()) -> dict:
    """{address: asks or errors on the days after the mark}, this module's way: the addresses
    a failed fix's card names (#5, #6)."""
    kind = todo["kind"]
    if kind == "lost":
        old = {p for p, f in asks(db, key, before).items()
               if _sort(p) == "page" and f["people"] + f["search"] + f["ai"]} - set(ignored)
        got = {p: f["people"] + f["search"] + f["ai"] for p, f in asks(db, key, after).items() if p in old}
    elif kind == "markdown":
        both = recount_lost(db, key, after[0] if after else None, after[-1] if after else None, live_dir, anchor)
        got = {**both["md_live"], **both["md_other"]}
    elif kind == "sitemap":
        got = {p: f["search"] + f["ai"] for p, f in asks(db, key, after).items() if _sort(p) == "sitemap"}
    elif kind == "errors":            # SKALD-115: the folded tail is no address
        got = {p: n for p, n in errors(db, key, after)[1].items() if p != OTHER}
    else:
        return {}
    return {p: n for p, n in got.items() if n}


def last_error_days(db, key: str, days: list[str]) -> dict[str, str]:
    """{address: the last of the days it had a 5xx outside a short outage}, by this module's own
    SQL (SKALD-115, SKALD-116)."""
    out: dict[str, str] = {}
    for d, left in errors_by_day(db, key, days, outside=True).items():
        for path, n in left.items():
            if n > 0 and d > out.get(path, ""):
                out[path] = d
    return out


def last_asked_days(db, key: str, days: list[str], kind: str, paths: set) -> dict[str, str]:
    """{address: the last of the days it was asked for, by the kind's own askers}, read from the
    days' 404 rows by this module's own road (SKALD-115): an old page by people, search engines
    and AI, a .md copy by AI, a sitemap by search engines and AI; probes and 410s left out."""
    askers = {"lost": ("people", "search_engines", "ai_asked", "ai_training"),
              "markdown": ("ai_asked", "ai_training"),
              "sitemap": ("search_engines", "ai_asked", "ai_training")}[kind]
    out: dict[str, str] = {}
    for d, rows in sorted(_blobs(db, key, days, "not_found").items()):
        for r in rows if isinstance(rows, list) else []:
            if (r.get("probe") is True or int(r.get("status") or 0) != 404 or r.get("path") not in paths
                    or r.get("group") not in askers or not int(r.get("n") or 0)):
                continue
            out[r["path"]] = max(out.get(r["path"], ""), d)
    return out


def recheck_window(db, key: str, marked_day: str, last: str | None,
                   anchor: str | None) -> tuple[list[str], list[str]]:
    """(every verified day after the mark up to `last`, the last LIMITS["recheck_days"] of them):
    the days a fix that names addresses is judged on (SKALD-115), read by this module's own SQL.
    Never before the page's own first day (data_files.DAYS back from the anchor): a mark older
    than the page is judged on the days the page has, as the main count is."""
    from .data_files import DAYS
    first = date.fromisoformat(marked_day) + timedelta(days=1)
    if anchor:
        first = max(first, date.fromisoformat(anchor) - timedelta(days=DAYS - 1))
    since = verified_days(db, key, first.isoformat(), last)
    return since, since[-LIMITS["recheck_days"]:]


def check_window(db, key: str, t: dict, r: dict, after: list[str], got: dict, before: list[str],
                 live_dir=None, anchor: str | None = None, ignored=()) -> str | None:
    """What the second count does not find the same in a re-check's own words (SKALD-115): its
    days, each address's last day, `earlier`, and for server errors the folded tail."""
    kind = t["kind"]
    since, window = recheck_window(db, key, r["marked_day"], r.get("last"), anchor)
    if after != window or r.get("since_days") != len(since):
        return (f"the re-check's days: the second count judges {window[:1]}..{window[-1:]} "
                f"({len(window)} of {len(since)}), the list {r.get('first')}..{r.get('last')} "
                f"({r.get('days')} of {r.get('since_days')})")
    last = (last_error_days(db, key, after) if kind == "errors"
            else last_asked_days(db, key, after, kind, set(got)))
    mine = [(p, n, last.get(p)) for p, n in sorted(got.items(), key=lambda kv: (-kv[1], kv[0]))[:STILL_MOST]]
    if mine != [tuple(x) for x in r.get("still") or []]:
        return f"the re-check's last days: the second count finds {mine[:3]}, the list says {(r.get('still') or [])[:3]}"
    earlier = len(set(still_of(db, key, t, since, before, live_dir, anchor, ignored)) - set(got))
    if earlier != r.get("earlier"):
        return f"the re-check's earlier addresses: the second count finds {earlier}, the list says {r.get('earlier')}"
    if kind == "errors":
        other = int(errors(db, key, after)[1].get(OTHER, 0))
        if other != r.get("other"):
            return f"the re-check's folded tail: the second count finds {other}, the list says {r.get('other')}"
        outs = outages_of(db, key, after)[0]
        if outs != (r.get("outages") or []):
            return f"the re-check's outages: the second count finds {outs[:2]}, the list says {(r.get('outages') or [])[:2]}"
    return None


def bots_only_of(db, key: str, still: dict, after: list[str], days: list[str], live_dir=None,
                 anchor=None) -> list[str]:
    """The still-failing old addresses only bots ask for (#23), this module's way: no person
    asked on the days after the mark (its own SQL), and no live page like them, the live
    pages read by its own road (the pages blobs over the to-do's days and the kept sitemap).
    It shares one rule with the main count: closest_page.closest, which says whether an old
    address has a live page like it, as it shares LIMITS and the name lists."""
    people = {p: f["people"] for p, f in asks(db, key, after).items()}
    live = Live(set(served(db, key, days)) | set(sitemap(live_dir, anchor) or ()))
    return sorted(p for p in still if not people.get(p) and closest(p, live)[0] is None)


def own_status(todo: dict, again: dict | None) -> str:
    """The card's status from this module's recount: never from the list's own verdict."""
    state = todo.get("state")
    if state in ("open", "notnow"):
        return state
    if not again:
        return "checking"
    if todo["kind"] == "leave":
        if again["visits"] < LIMITS["leave_min_visits"]:
            return "checking"
        held = again["one_page"] / again["visits"] >= LIMITS["leave_share"] and not again["posted"]
        return "failed" if held else "passed"
    if todo["kind"] == "lost":
        return "failed" if again.get("left", sum(again.values())) else "passed"
    return "failed" if sum(again.values()) else "passed"


def check_todos(db, key: str, todos: list[dict], live_dir=None, anchor: str | None = None,
                config=None, until: str | None = None) -> dict[str, str]:
    """{to-do id: why} for each to-do whose figures, or whose re-check's, the second
    count does not find the same."""
    out: dict[str, str] = {}
    _OUTAGES.clear()
    ign = ignored_of(config, live_dir, key, until)          # SKALD-116: the list's own moment
    fix = ignored_of(config, live_dir, key, until, "fixed")
    for t in todos:
        w = t.get("window") or {}
        days = verified_days(db, key, w.get("first"), w.get("last"))
        mine = figures_of(db, key, t, days, live_dir, anchor, ignored=ign, fixed=fix)
        if mine != t.get("figures"):
            out[t["id"]] = f"the second count finds {mine}, the list says {t.get('figures')}"
            continue
        if t["kind"] == "errors" and outages_of(db, key, days)[0] != (t.get("outages") or []):
            out[t["id"]] = (f"the outages: the second count finds {outages_of(db, key, days)[0][:2]}, "
                            f"the list says {(t.get('outages') or [])[:2]}")
            continue
        r = t.get("recheck")
        again = None
        if r and r.get("days"):
            after = verified_days(db, key, r["first"], r["last"])
            before = verified_days(db, key, w.get("first"), r["marked_day"])
            if t["kind"] == "leave":
                again = figures_of(db, key, t, after, live_dir, anchor, ignored=ign)
            else:
                again = figures_of(db, key, t, after, live_dir, anchor, before=before, ignored=ign)
            if again != r.get("figures"):
                out[t["id"]] = f"the re-check: the second count finds {again}, the list says {r.get('figures')}"
                continue
            if t["kind"] != "leave":
                got = still_of(db, key, t, after, before, live_dir, anchor, ignored=ign)
                mine = sorted(got.items(), key=lambda kv: (-kv[1], kv[0]))[:STILL_MOST]
                theirs = [tuple(x[:2]) for x in r.get("still") or []]
                if len(got) != r.get("still_total") or mine != theirs:
                    out[t["id"]] = (f"the re-check's addresses: the second count finds {len(got)} still failing "
                                    f"{mine[:3]}, the list says {r.get('still_total')} {theirs[:3]}")
                    continue
                why = check_window(db, key, t, r, after, got, before, live_dir, anchor, ignored=ign)
                if why:
                    out[t["id"]] = why
                    continue
                if t["kind"] == "lost":
                    bots = bots_only_of(db, key, got, after, days, live_dir, anchor)
                    if bots != (r.get("bots_only") or []):
                        out[t["id"]] = (f"the re-check's addresses only bots ask for: the second count finds "
                                        f"{bots[:3]} ({len(bots)}), the list says {(r.get('bots_only') or [])[:3]}")
                        continue
                    again = {**again, "left": sum(v for p, v in got.items() if p not in set(bots))}
        if "status" in t and own_status(t, again) != t["status"]:
            out[t["id"]] = f"the status: the second count finds {own_status(t, again)}, the list says {t['status']}"
    return out
