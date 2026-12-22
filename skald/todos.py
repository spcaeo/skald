"""todos.json (2.35): Overview > Insights' to-do list, worst leak first.

Each to-do is a problem the site has now, with its proof (the figure and the
window), the rows behind it (for "Show the list" and the CSV), what to do, and
how Skald will know it worked. Built only from figures Skald already counts
and checks; a to-do appears only when its data is there and passes its
threshold (LIMITS, below). Nothing is guessed:

  lost-pages      old page addresses people, search engines or AI still ask for
                  that answer 404 or 410 (lost_pages.py: the day kind not_found)
  server-errors   5xx answers, by address (history's counts, server_error_page,
                  and each group's 5xx: the breakdowns the audit recounts); a short
                  outage that hit many addresses is one line in `outages` and its
                  errors are left out of the addresses (SKALD-116, outages.py)
  ai-markdown     the Markdown copies (.md) AI fetchers asked for, of pages that
                  are live, that answered 404 (lost_pages.py)
  sitemap         a sitemap address (a file named *sitemap*.xml) search engines or AI
                  crawlers asked for that answered 404
  leave-<id>      a page many visits started on, where nearly every one of them
                  left after that page and no form was sent (the stored journeys,
                  kept report.journey_days days; one to-do per page, at most
                  LIMITS["leave_pages"]; the id is an opaque hash of the page)
  search-sync-<engine>
                  (#40) the site's Search Console or Bing sync worked, then failed for a
                  day or search/health.STOPPED_TRIES tries in a row (search/health.py);
                  not from the log, never marked: it goes by itself after a good sync.
                  Its second count is audit_search_sync.check, from the kept tries

The window: lost_pages.WINDOW_DAYS days with figures ending yesterday (the
journeys: the days of it they are kept for).

Marks (todo_marks.py, accounts.sqlite): "done" moves a to-do to "Done, and did
it work?", where it is re-checked on every whole day after the day it was marked (a server-errors
fix that names addresses on its last LIMITS["recheck_days"] of them, SKALD-115), with the same measure that raised it ("Fixed: 0 not-found answers since 25 Oct",
or "Not yet: ..."); "not now" folds it away until someone puts it back. Without
accounts nothing can be marked (`marks: false`).

Second count: audit_todos.check_todos, for every figure and every re-check; a
to-do it disagrees with is left out and named in `withheld`.

The person's own AI agent (2.41): every kind is a job of the kit (`todo-<kind>`,
kit/agent_todos.py); `agent` says so on each to-do. The full rows go to
todo_rows.py's file beside the history (never the browser's), and `first_seen`
is the day the to-do first qualified (new ones queue the "todo.new" webhook).
"""
from __future__ import annotations

import hashlib
from collections import Counter
from datetime import date
from pathlib import Path

from . import lost_pages, outages as outage_rule
from .closest_page import closest

# ---- every threshold, in one place (audit_todos.py reads the same) -------------------
LIMITS = {
    "lost_min_asks": 10,        # old addresses: people, search engines and AI, together
    "markdown_min_asks": 5,     # AI asks for the .md copy of live pages
    "sitemap_min_asks": 3,      # crawlers' asks (search + AI) for a sitemap not there
    "errors_min": 5,            # 5xx answers
    "recheck_days": 7,          # SKALD-115: a fix that names addresses is judged on its last whole days
    # SKALD-116: a short outage (outages.py) is one line, not every address it hit. A minute is
    # failing with this many 5xx that are this share of its requests; failing minutes this many
    # minutes apart are one run; a run is an outage when one minute of it reaches the peak and
    # the run has this many errors on this many addresses. Set on 12 real days with many 5xx:
    # every real outage's worst minute had 8 or more, and one crawler on a quiet site asking
    # for a few broken pages in an empty minute stays listed by address.
    "outage_minute_errors": 2,
    "outage_low_share": 0.1,
    "outage_gap_minutes": 3,
    "outage_peak_errors": 8,
    "outage_high_share": 0.5,
    "outage_min_errors": 20,
    "outage_min_paths": 10,
    "leave_min_visits": 20,     # visits that started on the page
    "leave_share": 0.8,         # of them, at least this share left after that one page
    "leave_pages": 3,           # at most this many such pages, the most visited first
}
ROWS_MOST = 1000                # rows a to-do carries for its list and CSV
STILL_MOST = 100                # addresses a re-check names as still failing (#5, #6)
OTHER = "(all others)"
GROUPS = ("people", "answer_engines", "search_engines", "bots", "ours")
ORDER = ("search", "lost", "errors", "markdown", "sitemap", "leave")
# The kinds the person's own AI agent can work on (kit/agent_todos.py: job todo-<kind>).
AGENT_KINDS = ("lost", "errors", "markdown", "sitemap", "leave")
TAB_NAMES = {"site/notfound": "Site > Not found", "site/health": "Site > Health",
             "traffic/pages": "Traffic > Pages",
             "settings/site/leads": "Settings > Leads & tools > Search Console & Bing"}


def _short(iso: str | None) -> str:
    if not iso:
        return ""
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b}"


def _span(first: str | None, last: str | None) -> str:
    return f"{_short(first)} to {_short(last)}" if first != last else _short(first)


def _n(v: int) -> str:
    return f"{v:,}"


def _times(v: int) -> str:
    return "once" if v == 1 else f"{_n(v)} times"


def leave_id(site: str, path: str) -> str:
    return "leave-" + hashlib.sha256(f"{site}|{path}".encode()).hexdigest()[:8]


class Days:
    """The days a to-do and its re-check are counted over."""

    def __init__(self, p, found) -> None:
        self.window = found.days
        self.all = [e["day"].isoformat() for e in p.daily if p.has_figures(e)]

    def after(self, day: str) -> list[str]:
        return [d for d in self.all if d > day]

    def upto(self, day: str) -> list[str]:
        return [d for d in self.window if d <= day]


# ------------------------------------------------------------------ the to-dos

def _lost(found, cols) -> dict | None:
    rows = found.lost()
    if not rows:
        return None
    fig = {"paths": len(rows), "people": sum(r["people"] for r in rows),
           "search": sum(r["search"] for r in rows), "ai": sum(r["ai"] for r in rows)}
    asked = fig["people"] + fig["search"] + fig["ai"]
    return {"id": "lost-pages", "kind": "lost", "subject": None, "tag": "Lost traffic", "tone": "bad",
            "title": "Send old pages somewhere useful",
            "proof": f"{_n(fig['paths'])} old page address{'es' if fig['paths'] != 1 else ''} answered "
                     f"'not found' from {_span(found.first, found.last)}: people asked {_times(fig['people'])}, "
                     f"search engines {_times(fig['search'])}, AI {_times(fig['ai'])}.",
            "todo": "Redirect each to the closest live page, or answer 410 gone. Site > Not found suggests "
                    "the page and gives the server line to copy, most asked first.",
            "check": "the not-found answers to the same addresses, on the days after you mark it done",
            "figures": fig, "qualifies": asked >= LIMITS["lost_min_asks"],
            "columns": cols(("path", "Old address", "path"), ("people", "People"), ("search", "Search engines"),
                            ("ai", "AI"), ("target", "Closest live page", "path"), ("match", "How close", "text")),
            "rows": [{k: r[k] for k in ("path", "people", "search", "ai", "target", "match")} for r in rows],
            "file": "old-pages.csv", "open": {"tab": "site/notfound", "nfk": "lost"}}


def _markdown(found, cols) -> dict | None:
    md = found.markdown()["live"]
    if not md:
        return None
    fig = {"pages": len(md), "asks": sum(r["ai"] for r in md)}
    return {"id": "ai-markdown", "kind": "markdown", "subject": None, "tag": "AI", "tone": "warn",
            "title": "Give AI the Markdown copies it asks for",
            "proof": f"AI fetchers asked for the Markdown copy (.md) of {_n(fig['pages'])} page"
                     f"{'s' if fig['pages'] != 1 else ''} you have, {_times(fig['asks'])} from "
                     f"{_span(found.first, found.last)}, and got 'not found'.",
            "todo": "Serve a Markdown copy of each page at its .md address, or redirect .md to the page. "
                    "One server rule covers all of them.",
            "check": "AI's not-found answers for .md addresses, on the days after you mark it done",
            "figures": fig, "qualifies": fig["asks"] >= LIMITS["markdown_min_asks"],
            "columns": cols(("path", "Asked for", "path"), ("ai", "AI asks"), ("page", "The page", "path")),
            "rows": [{k: r[k] for k in ("path", "ai", "page")} for r in md],
            "file": "markdown-asks.csv", "open": {"tab": "site/notfound", "nfk": "md"}}


def _sitemap(found, cols) -> dict | None:
    rows = found.sitemaps()
    if not rows:
        return None
    fig = {"paths": len(rows), "asked": sum(r["search"] + r["ai"] for r in rows),
           "search": sum(r["search"] for r in rows)}
    one = rows[0]["path"] if len(rows) == 1 else None
    have = sorted(found.sitemap or ())
    return {"id": "sitemap", "kind": "sitemap", "subject": None, "tag": "Search", "tone": "info",
            "title": "Fix the sitemap address crawlers ask for",
            "proof": (f"{one} was" if one else f"{_n(fig['paths'])} sitemap addresses were") +
                     f" asked for {_times(fig['asked'])} from {_span(found.first, found.last)}"
                     f" (search engines {_times(fig['search'])}, AI crawlers "
                     f"{_times(fig['asked'] - fig['search'])}), and answered 'not found'.",
            "todo": "Publish the sitemap there, or redirect it to the one you have"
                    + (" (Skald reads yours)." if have else "."),
            "check": "crawlers' not-found answers for sitemap addresses, on the days after you mark it done",
            "figures": fig, "qualifies": fig["asked"] >= LIMITS["sitemap_min_asks"],
            "columns": cols(("path", "Address", "path"), ("search", "Search engines"), ("ai", "AI crawlers"),
                            ("status", "Answer", "text")),
            "rows": [{"path": r["path"], "search": r["search"], "ai": r["ai"],
                      "status": " ".join(f"{k} ({v})" for k, v in sorted(r["statuses"].items()))} for r in rows],
            "file": "sitemap-asks.csv", "open": {"tab": "site/notfound", "path": "sitemap"}}


def split_errors(p, days: list[str]) -> dict:
    """SKALD-116: the days' server errors with each short outage as one line (outages.py)."""
    return outage_rule.errors_split(p.history, p.key, days, LIMITS, GROUPS)


def outage_words(outs: list[dict], errors: int) -> str:
    """ " 360 of them in 2 short outages, the whole site failing for some minutes." """
    if not outs:
        return ""
    k, inside = len(outs), sum(o["errors"] for o in outs)
    which = f"{'one short outage' if k == 1 else f'{k} short outages'}, the whole site failing for some minutes"
    return f" {'All' if inside == errors else _n(inside)} of them were in {which}."


def _errors(p, found, cols) -> dict | None:
    got = split_errors(p, found.days)
    total, by_path, by_group, outs = got["total"], got["by_path"], got["by_group"], got["outages"]
    if not total:
        return None
    named = [k for k in by_path if k != OTHER]
    fig = {"errors": total, "paths": len(named), "people": by_group["people"],
           "outages": len(outs), "outage_errors": sum(o["errors"] for o in outs)}
    top = ", ".join(k for k, _ in by_path.most_common(3) if k != OTHER)
    bots_only = not fig["people"]
    return {"id": "server-errors", "kind": "errors", "subject": None,
            "tag": "Bots only" if bots_only else "Broken", "tone": "warn" if bots_only else "bad",
            "title": "Fix the server errors",
            "proof": f"{_n(total)} server error{'s' if total != 1 else ''} (5xx) from {_span(found.first, found.last)}"
                     f"{', on ' + top if top else ''}. People got {_n(fig['people'])} of them."
                     f"{outage_words(outs, total)}",
            "outages": outs,
            "todo": "Send the list to your developer or host: these addresses failed for whoever asked.",
            "check": "the server errors on the days after you mark it done",
            "figures": fig, "qualifies": total >= LIMITS["errors_min"],
            "columns": cols(("path", "Address", "path"), ("errors", "Server errors")),
            "rows": [{"path": k, "errors": v} for k, v in by_path.most_common()],
            "file": "server-errors.csv", "open": {"tab": "site/health"}}


def landings_of(p, days: list[str]) -> tuple[dict[str, dict], list[str]]:
    """{landing page: {"visits", "one_page", "posted", "sources"}} from the stored journeys
    of the days, and the days that had journeys."""
    out: dict[str, dict] = {}
    seen = set()
    if not days:
        return out, []
    want = set(days)
    for j in p.history.journeys(p.key, date.fromisoformat(days[0]), date.fromisoformat(days[-1])):
        if j.get("day") not in want:
            continue
        seen.add(j["day"])
        got = out.setdefault(j.get("landing") or "", {"visits": 0, "one_page": 0, "posted": 0,
                                                      "sources": Counter()})
        got["visits"] += 1
        got["one_page"] += 1 if int(j.get("pages") or 0) == 1 else 0
        got["posted"] += 1 if j.get("posted") else 0
        got["sources"][j.get("source") or ""] += 1
    return out, sorted(seen)


def _leave_one(site, path, got, jdays, cols) -> dict:
    fig = {"visits": got["visits"], "one_page": got["one_page"], "posted": got["posted"]}
    share = got["one_page"] / got["visits"] if got["visits"] else 0
    ok = (got["visits"] >= LIMITS["leave_min_visits"] and share >= LIMITS["leave_share"]
          and not got["posted"])
    return {"id": leave_id(site, path), "kind": "leave", "subject": path, "tag": "Leaving", "tone": "warn",
            "title": f"Make {path} lead somewhere",
            "proof": f"{_n(got['visits'])} visit{'s' if got['visits'] != 1 else ''} started on {path} from "
                     f"{_span(jdays[0] if jdays else None, jdays[-1] if jdays else None)} and {_n(got['one_page'])} of them "
                     f"({round(share * 100)}%) left after that one page. "
                     + ("No form was sent from them." if not got["posted"] else
                        f"{_n(got['posted'])} sent a form."),
            "todo": "Give the page a clear next step (a link to what they came for, a form or a call to act), "
                    "and check that the links bringing people here promise what the page has.",
            "check": "the share of visits that leave after this one page, on the days after you mark it done",
            "figures": fig, "qualifies": ok, "journey_days": jdays,
            "columns": cols(("source", "Came from", "text"), ("visits", "Visits")),
            "rows": [{"source": k or "Not recorded", "visits": v} for k, v in got["sources"].most_common()],
            "file": "landing-visits.csv", "open": {"tab": "traffic/pages", "page": path}}


def _leaving(p, found, marks, cols) -> list[dict]:
    site = p.key.split("::", 1)[0]
    pages, jdays = landings_of(p, found.days)
    wanted = {k for k, v in (marks or {}).items() if k.startswith("leave-")}
    out = []
    ranked = sorted(((k, v) for k, v in pages.items() if k), key=lambda kv: (-kv[1]["visits"], kv[0]))
    picked = 0
    for path, got in ranked:
        todo = _leave_one(site, path, got, jdays, cols)
        if todo["qualifies"] and picked < LIMITS["leave_pages"]:
            picked += 1
            out.append(todo)
        elif todo["id"] in wanted:
            out.append(todo)
    if out:
        days = jdays
        for t in out:
            t["window"] = {"first": days[0] if days else None, "last": days[-1] if days else None,
                           "days": len(days)}
    return out


# ------------------------------------------------------------------ re-checks

def recheck(p, found, todo: dict, mark: dict, span: Days) -> dict:
    """The same measure on the whole days after the day the to-do was marked done."""
    since = mark["first_day"]
    after = span.after(since)
    out = {"marked_day": since, "days": len(after), "first": after[0] if after else None,
           "last": after[-1] if after else None, "figures": None, "verdict": "waiting"}
    if not after:
        out["words"] = f"Marked done {_short(since)}. Re-checked once a whole day has passed after it."
        return out
    kind = todo["kind"]
    if kind == "leave":
        pages, _ = landings_of(p, after)
        got = pages.get(todo["subject"]) or {"visits": 0, "one_page": 0, "posted": 0}
        out["figures"] = {"visits": got["visits"], "one_page": got["one_page"], "posted": got["posted"]}
        if got["visits"] < LIMITS["leave_min_visits"]:
            out["words"] = f"{_n(got['visits'])} visits started there since {_short(since)}: too few to judge yet."
            return out
        share = got["one_page"] / got["visits"]
        out["verdict"] = "fixed" if share < LIMITS["leave_share"] or got["posted"] else "not_yet"
        out["words"] = (f"{'Fixed' if out['verdict'] == 'fixed' else 'Not yet'}: {round(share * 100)}% of "
                        f"{_n(got['visits'])} visits left after this page since {_short(since)}.")
        return out
    # SKALD-115: a fix that names addresses is judged on its last LIMITS["recheck_days"] whole
    # days after the mark, not on every day since: one ask or one error weeks ago no longer keeps
    # an address on the list for good. `since_days`: the whole days after the mark the page holds.
    window = after[-LIMITS["recheck_days"]:]
    out.update(days=len(window), first=window[0], last=window[-1], since_days=len(after))
    span_words = (f"in the last {len(window)} days (your fix: {_short(since)})" if len(after) > len(window)
                  else f"since {_short(since)}")
    if kind == "errors":
        return _recheck_errors(p, out, after, window, span_words)
    tail = " for .md" if kind == "markdown" else ""
    old = None
    if kind == "lost":
        # SKALD-116: an address marked ignored is no old page to judge the fix on.
        old = {path for path, g in lost_pages.tally([(d, found_blob(p, d)) for d in span.upto(since)]).items()
               if lost_pages.kind_of(path) == "page" and g["people"] + g["search"] + g["ai"]} - set(found.ignored)
    now = lost_pages.tally([(d, found_blob(p, d)) for d in window])
    by = _asked(kind, now, old)
    if kind == "lost":
        # Only bots ask for these (#23): no person on those days, and no live page like them
        # to send them to (closest_page). They stay not found on purpose and never fail a fix.
        out["bots_only"] = sorted(path for path, v in by.items()
                                  if v and not now[path]["people"] and closest(path, found.live)[0] is None)
    n = sum(by.values())
    out["figures"] = {"asked": n}
    # The addresses still failing on those days, most first, each with the last day it was asked
    # for: what a failed fix's card and list name (#5, #6). The second count recounts them
    # (audit_todos.still_of, check_window).
    last: dict[str, str] = {}
    for d in window:
        for path, v in _asked(kind, lost_pages.tally([(d, found_blob(p, d))]), old).items():
            if v:
                last[path] = d
    still = sorted(((k, v) for k, v in by.items() if v), key=lambda kv: (-kv[1], kv[0]))
    out["still"], out["still_total"] = [[k, v, last[k]] for k, v in still[:STILL_MOST]], len(still)
    ever = {k for k, v in _asked(kind, lost_pages.tally([(d, found_blob(p, d)) for d in after]), old).items() if v}
    out["earlier"] = len(ever - {k for k, _ in still})
    skip = set(out.get("bots_only") or ())
    left = sum(v for k, v in by.items() if k not in skip)
    out["verdict"] = "not_yet" if left else "fixed"
    out["words"] = (f"Fixed: 0 not-found answers{tail} {span_words}." if not n else
                    f"Fixed: only addresses bots ask for still answer not found {span_words}." if not left else
                    f"Not yet: {_n(n)} not-found answer{'s' if n != 1 else ''}{tail} {span_words}.")
    return out


def _asked(kind: str, tallied: dict, old: set | None) -> dict[str, int]:
    """{address: its asks} the kind's re-check counts, from lost_pages.tally: an old page
    (one of `old`) by people, search engines and AI; a .md copy by AI; a sitemap by search
    engines and AI."""
    if kind == "lost":
        return {path: g["people"] + g["search"] + g["ai"] for path, g in tallied.items() if path in old}
    if kind == "markdown":
        return {path: g["ai"] for path, g in tallied.items() if lost_pages.kind_of(path) == "markdown"}
    return {path: g["search"] + g["ai"] for path, g in tallied.items() if lost_pages.kind_of(path) == "sitemap"}


def _recheck_errors(p, out: dict, after: list[str], window: list[str], span: str) -> dict:
    """SKALD-115: a server-errors fix on its window (recheck): each address still failing, its
    errors on those days and the last day it had one. `earlier`: the addresses that had errors
    after the fix but none on those days. `other`: the errors of the folded tail (OTHER),
    counted, never an address. The second count reads the same days by its own road
    (audit_todos.check_window)."""
    # SKALD-116: an address's errors in a short outage are the outage's line, not the address's.
    got = split_errors(p, window)
    total, by_path, by_group = got["total"], got["by_path"], got["by_group"]
    last = {}
    for d, left in got["by_day"].items():
        for name, n in left.items():
            if n > 0 and d > last.get(name, ""):
                last[name] = d
    named = {k: v for k, v in by_path.items() if v and k != OTHER}
    ever = {k for k, v in split_errors(p, after)["by_path"].items() if v and k != OTHER}
    out["outages"] = got["outages"]
    still = sorted(named.items(), key=lambda kv: (-kv[1], kv[0]))
    out["still"], out["still_total"] = [[k, v, last[k]] for k, v in still[:STILL_MOST]], len(still)
    out["other"], out["earlier"] = int(by_path.get(OTHER, 0)), len(ever - set(named))
    out["figures"] = {"errors": total, "people": by_group["people"]}
    out["verdict"] = "not_yet" if total else "fixed"
    out["words"] = (f"Fixed: 0 server errors {span}." if not total else
                    f"Not yet: {_n(total)} server error{'s' if total != 1 else ''} {span}."
                    f"{outage_words(got['outages'], total)}")
    return out


def status_of(t: dict) -> str:
    """What the Insights card says (#5, #6): open (to do), notnow, checking, failed or passed.
    A marked to-do is judged by its daily re-check of the log only: a live check that found
    every address fixed (state "fixed") still shows failed while the log finds the problem."""
    if t["state"] in ("open", "notnow"):
        return t["state"]
    verdict = (t.get("recheck") or {}).get("verdict")
    return {"not_yet": "failed", "fixed": "passed"}.get(verdict, "checking")


def found_blob(p, d: str):
    return (p.extras.get(d) or {}).get("not_found")


# ------------------------------------------------------------------ the file

def _cols(*spec) -> list[dict]:
    out = []
    for s in spec:
        key, label, kind = (s + (None,))[:3]
        col = {"key": key, "label": label}
        if kind == "path":
            col["path"] = True
        elif kind is None:
            col["num"] = True
        out.append(col)
    return out


def people_met(t: dict) -> int:
    """How many times people met the problem: lost pages and server errors count
    people's requests, a leaving page its visits; markdown and sitemap are asked by
    machines only (0)."""
    fig = t["figures"]
    return int(fig.get("people", fig.get("visits", 0)) or 0) if t["kind"] in ("lost", "errors", "leave") else 0


def rank(t: dict) -> tuple:
    """2.45.4: worst leak first means what people met first; then the kind's order,
    the most visits, the id (stable)."""
    return (0 if people_met(t) else 1, ORDER.index(t["kind"]), -t["figures"].get("visits", 0), t["id"])


def search_todos(p) -> tuple[list[dict], list[dict]]:
    """(the to-dos of a stopped search sync, the ones the second count left out). The
    whole site's: a view's page shows them too."""
    from . import audit_search_sync, todo_rows
    from .search import health
    resolved = ((p.config or {}).get("_resolved") or {}).get("history_db")
    folder = Path(resolved).parent if resolved else todo_rows.folder_of(p)
    if folder is None:
        return [], []
    site = p.key.split("::", 1)[0]
    try:
        made = health.todos(p.config, folder, site)
        problems = audit_search_sync.check_site(p.config, folder, site)
    except Exception:                   # noqa: BLE001 - a to-do, never a stop
        return [], []
    out, gone = [], []
    for t in made:
        why = problems.get(t["subject"])
        if why:
            gone.append({"id": t["id"], "title": t["title"], "why": "; ".join(why)})
            continue
        t.update(state="open", marked=None, recheck=None, status="open", rows_total=0,
                 agent=False, window=None, first_seen=None)
        t["open"]["name"] = TAB_NAMES[t["open"]["tab"]]
        out.append(t)
    return out, gone


def build(p) -> dict:
    """todos.json's body (DATA-CONTRACT.md)."""
    from . import audit_todos, todo_marks, todo_rows
    found = lost_pages.Found(p)
    site = p.key.split("::", 1)[0]
    marks = todo_marks.read(p.config, site, p.live_dir)
    span = Days(p, found)
    made = [t for t in (_lost(found, _cols), _errors(p, found, _cols), _markdown(found, _cols),
                        _sitemap(found, _cols)) if t]
    for t in made:
        t["window"] = {"first": found.first, "last": found.last, "days": len(found.days)}
    made += _leaving(p, found, marks, _cols)
    # 2.44: "fixed" is a check's mark (todo_check.py); one the second count does not bear
    # out (audit_todo_checks.py) is shown as done, with why.
    from . import audit_todo_checks
    unproven = audit_todo_checks.read(p.config, site, p.live_dir) if marks else {}
    todos, full = [], {}
    for t in made:
        mark = (marks or {}).get(t["id"])
        t["state"] = mark["state"] if mark and mark["state"] in ("done", "notnow", "fixed") else "open"
        if t["state"] == "fixed" and t["id"] in unproven:
            t["state"], t["fixed_withheld"] = "done", unproven[t["id"]]
        t["marked"] = mark if t["state"] != "open" else None
        t["recheck"] = recheck(p, found, t, mark, span) if t["state"] in ("done", "fixed") else None
        t["status"] = status_of(t)
        if t["state"] == "open" and not t["qualifies"]:
            continue                     # under its threshold and not marked: not a to-do
        t["rows_total"] = len(t["rows"])
        full[t["id"]] = t["rows"]
        t["rows"] = t["rows"][:ROWS_MOST]
        t["agent"] = t["kind"] in AGENT_KINDS
        t["open"]["name"] = TAB_NAMES.get(t["open"]["tab"], t["open"]["tab"])
        todos.append(t)
    todos.sort(key=rank)
    # The second count: a to-do it does not find the same is left out, and named.
    held = audit_todos.check_todos(p.history.db, p.key, todos, p.live_dir, p.anchor.isoformat(), config=p.config,
                                   until=found.marks_until)
    withheld = [{"id": t["id"], "title": t["title"], "why": held[t["id"]]} for t in todos if t["id"] in held]
    todos = [t for t in todos if t["id"] not in held]
    got, gone = search_todos(p)
    todos, withheld = sorted(todos + got, key=rank), withheld + gone
    window = {"first": found.first, "last": found.last, "days": len(found.days),
              "of": lost_pages.WINDOW_DAYS}
    # Every row, beside the history, for the person's own AI agent (todo_rows.py).
    seen = todo_rows.keep(p, todos, full, list(held), window)
    for t in todos:
        t["first_seen"] = seen.get(t["id"])
    return {"window": window,
            "limits": LIMITS, "marks": marks is not None, "todos": todos, "withheld": withheld}
