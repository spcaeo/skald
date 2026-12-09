"""The audit's own recount of visits and of our own traffic by label.

Part of audit.py's second road, and written apart from visits.py on
purpose: the visits audit.recount already splits for the readers are
walked again here, in time order, to rebuild every stored visit figure -
pages loaded per visit, pages seen (in-app moves included), duration,
exit page, each step from page to page, the visits that met a 404,
sent a form or moved in-app, the paths each visit sent a form to, and per
page the visits seen on it and the visits that ended on it (pages.json's
exit rate is the one over the other). Nothing from visits.py, parse.py or
dimensions.py is called. The rules are the ones documented in visits.py
and SOP.md, read from the text and written again.

A POST that is no form (NotForm) shares only form_names.py's name lists and
limits, and reads the site's own list (config["site"]["script_posts"]) by
its own code.
"""
from __future__ import annotations

import string
from collections import Counter
from urllib.parse import urlsplit

from .form_names import BEACON_STATUS, ENTRY_LIMIT, MAX_OWN, REFUSED, SCRIPT_POSTS
from .path_names import PATH_CHARS
from .trail_names import OWN_FILES_SECONDS, TOGETHER_SECONDS

OTHER = "(all others)"
_SKIP_EXT = (".css", ".js", ".mjs", ".map", ".png", ".jpg", ".jpeg", ".gif", ".svg",
             ".webp", ".avif", ".ico", ".woff", ".woff2", ".ttf", ".eot", ".txt",
             ".xml", ".json", ".webmanifest", ".xsl", ".xslt", ".rss", ".atom", ".csv",
             ".tsv", ".pdf", ".zip", ".gz", ".tgz", ".rar", ".7z", ".mp4", ".webm", ".mov",
             ".mp3", ".wav", ".ogg", ".m4a", ".doc", ".docx", ".xls", ".xlsx", ".ppt",
             ".pptx", ".wasm")
_SKIP_DIRS = ("/_next/", "/static/", "/assets/", "/_nuxt/", "/build/")
_BEACONS = ("api/events", "api/analytics", "__analytics", "collect", "beacon", "ping")


def _is_asset_path(path: str) -> bool:
    low = path.lower()
    return low.endswith(_SKIP_EXT) or low.startswith(_SKIP_DIRS)


def _own_endpoint(path: str) -> bool:
    """Skald's own endpoints: /traffic-beacon, /traffic-js/, /traffic-hooks/,
    /traffic-ingest/. A POST there is no form post."""
    low = path.lower()
    return (low == "/traffic-beacon" or low.startswith(("/traffic-beacon/", "/traffic-beacon?",
                                                        "/traffic-js/", "/traffic-hooks/",
                                                        "/traffic-ingest/")))


_LOWER = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)


def _own_posts(raw) -> list[str]:
    """The site's own POST paths that are no form, each once; an unreadable
    value (one bad entry, or more than MAX_OWN) is none."""
    if raw is None or raw == "" or raw == []:
        return []
    items = raw.replace(",", " ").split() if isinstance(raw, str) else raw
    if not isinstance(items, (list, tuple)):
        return []
    out = []
    for item in items:
        entry = item.strip() if isinstance(item, str) else ""
        body = entry[:-1] if entry.endswith("*") else entry
        if (not entry or len(entry) > ENTRY_LIMIT or entry[0] != "/" or "*" in body
                or any(c in entry for c in "?#") or ".." in entry
                or any(not (33 <= ord(c) <= 126) for c in entry) or not body.replace("/", "")):
            return []
        if entry not in out:
            out.append(entry)
    return out if len(out) <= MAX_OWN else []


class NotForm:
    """line -> True for a POST that is no form: Skald's own endpoint, a 204
    with no body, or a path on the shared list or the site's own (an exact
    /path, trailing slashes ignored, or a /prefix*; ASCII case ignored)."""

    def __init__(self, config: dict | None = None) -> None:
        site = (config or {}).get("site") or {}
        self.entries = [e.translate(_LOWER) for e in
                        list(SCRIPT_POSTS) + _own_posts(site.get("script_posts"))]

    def listed(self, path: str) -> bool:
        low = path.translate(_LOWER)
        for entry in self.entries:
            if entry.endswith("*"):
                if low.startswith(entry[:-1]):
                    return True
            elif low.rstrip("/") == entry.rstrip("/"):
                return True
        return False

    def __call__(self, line) -> bool:
        if line.method != "POST":
            return False
        return (_own_endpoint(line.path) or (line.status == BEACON_STATUS and not line.size)
                or self.listed(line.path))

    def form(self, line) -> bool:
        """A POST that counts as a form: not one of the above, and not one
        the site refused (REFUSED: 301, 404, 405, 444...)."""
        return line.method == "POST" and line.status not in REFUSED and not self(line)


def _is_beacon_path(path: str) -> bool:
    low = path.lower()
    if low == "/api" or low.startswith("/api/"):     # any JSON API endpoint
        return True
    for name in _BEACONS:
        head = "/" + name
        if low.startswith(head):
            rest = low[len(head):]
            # A word boundary after the name, as the documented rule says.
            if not rest or not (rest[0].isalnum() or rest[0] == "_"):
                return True
    return False


def _bucket(seconds: int) -> int:
    """Seconds under a minute, 10 s steps under ten minutes, minutes under an
    hour, then 10-minute steps (SOP.md, "Visits")."""
    if seconds < 60:
        return seconds
    step = 10 if seconds < 600 else 60 if seconds < 3600 else 600
    return seconds // step * step


def ours_entries(raw, key: str, addresses: bool) -> list[tuple[str, str]]:
    """(value, label) from one `ours` list, plain or labelled entries; an
    unlabelled address is "Listed address N", never itself."""
    out = []
    for i, item in enumerate(raw or [], 1):
        value, label = (item.get(key) or item.get("value"), item.get("label")) \
            if isinstance(item, dict) else (item, None)
        value = str(value or "").strip()
        if not value:
            continue
        label = str(label or "").strip() or (f"Listed address {i}" if addresses else value)
        out.append((value, label))
    return out


def _iso(text):
    """An aware time from ISO text (UTC when it names no zone); None otherwise."""
    from datetime import datetime, timezone
    if not isinstance(text, str):
        return None
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def _stops(raw) -> list[tuple]:
    """The pauses of one entry, (from, to or None); unreadable pairs skipped."""
    out = []
    for pair in raw if isinstance(raw, list) else []:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            continue
        start, end = _iso(pair[0]), (_iso(pair[1]) if pair[1] is not None else None)
        if start is None or (pair[1] is not None and end is None):
            continue
        out.append((start, end))
    return out


def ours_applies(since, until, stops, when) -> bool:
    """Whether a page-added address counts as ours at `when`: on or after it
    was added, before it was deleted or edited, and in none of its pauses
    (a pause covers from <= when < to; an open one from <= when)."""
    if since is not None and when < since:
        return False
    if until is not None and when >= until:
        return False
    for start, end in stops:
        if when >= start and (end is None or when < end):
            return False
    return True


def page_added(config: dict) -> list[tuple]:
    """(ip or range, label, from when, until when or None, pauses) for the
    addresses added on the page: the JSON file `ours.file` (else ours.json
    beside the history), read here on its own terms. Deleted and edited
    entries stay in the file with `removed_at` and are kept here, so the
    days before still recount the same. An entry with `org` counts only on
    that organisation's sites (SKALD-92): the site's organisation is read
    here on its own (_site_org), not through ours_store."""
    import json
    import os
    from datetime import datetime, timezone
    made = (((config or {}).get("_resolved") or {}).get("history_db")
            or ((config or {}).get("history") or {}).get("db"))
    made = os.path.expanduser(str(made)) if made else ""
    raw = ((config or {}).get("ours") or {}).get("file")
    if not raw:
        if not os.path.isabs(made):
            return []
        raw = os.path.join(os.path.dirname(made), "ours.json")
    try:
        with open(str(raw), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    out = []
    org = ...                          # the site's organisation, read once if an entry has one
    for e in (data.get("entries") or []) if isinstance(data, dict) else []:
        if not isinstance(e, dict) or not e.get("ip") or not e.get("label"):
            continue
        if e.get("org"):
            if org is ...:
                org = _site_org(config, made)
            if org is None or str(e["org"]) != org:
                continue
        try:
            when = datetime.fromisoformat(str(e.get("added_at") or ""))
        except ValueError:
            continue
        out.append((str(e["ip"]), " ".join(str(e["label"]).split()),
                    when if when.tzinfo else when.replace(tzinfo=timezone.utc),
                    _iso(e.get("removed_at")), _stops(e.get("paused"))))
    return out


def _site_org(config: dict, history: str) -> str | None:
    """The organisation id (text) of the config's site, from accounts.sqlite
    (`access.accounts`, else beside the history), read-only; None when either
    is not known."""
    import os
    import sqlite3
    site = (config or {}).get("site") or {}
    name = site.get("name") or next(iter(site.get("hosts") or []), None)
    path = ((config or {}).get("access") or {}).get("accounts") or (
        os.path.join(os.path.dirname(history), "accounts.sqlite") if os.path.isabs(history) else "")
    if not name or not path or not os.path.isfile(str(path)):
        return None
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        try:
            row = db.execute("SELECT org_id FROM sites WHERE name = ?", (str(name),)).fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        return None
    return str(row[0]) if row and row[0] is not None else None


def trail_of(lines: list, is_page, where_of) -> tuple[list[str], list, int]:
    """(pages seen in order, the time each was seen, moves seen in the browser):
    a page loaded, or the page a later request's referrer names on this site
    (`where_of`). Not a move (trail rule 2, trail_names.py): a request that is
    no page made from a page loaded within OWN_FILES_SECONDS of it, and a
    page from the same page as the page loaded just before it, within
    TOGETHER_SECONDS. audit_funnels.Recount takes its trails from here too."""
    seen: list[str] = []
    when: list = []
    moved = 0
    loaded_at: dict = {}            # page -> when it was last loaded
    before = None                   # (referrer page, when) of the page loaded last
    for l in lines:
        here = is_page(l)
        if seen and l.status[:1] in ("2", "3"):
            where = where_of(l)
            if where and where != seen[-1] and not (here and where == l.path[:PATH_CHARS]):
                if here:
                    skip = (before is not None and before[0] == where
                            and abs((l.when - before[1]).total_seconds()) <= TOGETHER_SECONDS)
                else:
                    t = loaded_at.get(where)
                    skip = t is not None and abs((l.when - t).total_seconds()) <= OWN_FILES_SECONDS
                if not skip:
                    seen.append(where)
                    when.append(l.when)
                    moved += 1
        if here:
            seen.append(l.path[:PATH_CHARS])
            when.append(l.when)
            loaded_at[l.path[:PATH_CHARS]] = l.when
            before = (where_of(l), l.when)
    return seen, when, moved


class VisitRecount:
    """Every stored visit figure, from visits handed over one at a time."""

    def __init__(self, own: set[str], not_form: NotForm | None = None) -> None:
        self.own = own
        self.not_form = not_form or NotForm()
        self.visits = 0
        self.pages: Counter = Counter()
        self.trail: Counter = Counter()
        self.seconds: Counter = Counter()
        self.exits: Counter = Counter()
        self.steps: Counter = Counter()
        self.flags: Counter = Counter()
        self.post_paths: Counter = Counter()      # visits by path they sent a form to (2xx)
        self.page_visits: Counter = Counter()      # per page: visits seen on it
        self.page_seconds: dict[str, list[int]] = {}   # per page: seconds to the next entry
        self.journeys_pages = 0

    def _where(self, line) -> str:
        """The page on this site the request was made from, or ""."""
        if not line.referrer:
            return ""
        try:
            parts = urlsplit(line.referrer)
        except ValueError:
            return ""
        host = (parts.hostname or "").lower()
        own = self.own or ({line.host.lower()} if line.host else set())
        if not host or host not in own:
            return ""
        path = parts.path or "/"
        if _is_asset_path(path) or _is_beacon_path(path):
            return ""
        return path[:PATH_CHARS]

    def visit(self, lines: list, is_page) -> None:
        """One visit's lines, oldest first. Ignored unless it loaded a page."""
        loaded = [l for l in lines if is_page(l)]
        if not loaded:
            return
        seen, when, moved = trail_of(lines, is_page, self._where)
        # Time on page (#46): from each entry to the next one, in whole seconds.
        for i in range(len(seen) - 1):
            gap = int((when[i + 1] - when[i]).total_seconds())
            self.page_seconds.setdefault(seen[i], []).append(max(0, gap))
        self.visits += 1
        self.pages[str(len(loaded))] += 1
        self.trail[str(len(seen))] += 1
        span = int((lines[-1].when - lines[0].when).total_seconds())
        self.seconds[str(_bucket(max(0, span)))] += 1
        self.exits[seen[-1]] += 1
        self.page_visits.update(set(seen))
        for i in range(1, len(seen)):
            self.steps[f"{seen[i - 1]} → {seen[i]}"] += 1
        if any(l.status == "404" and not _is_asset_path(l.path) for l in lines):
            self.flags["not_found"] += 1
        forms = [l for l in lines if self.not_form.form(l)]
        if forms:
            self.flags["posted"] += 1
        self.post_paths.update({l.path[:PATH_CHARS] for l in forms if l.status.startswith("2")})
        if moved:
            self.flags["in_app"] += 1
        self.journeys_pages += len(loaded)

    def figures(self) -> dict:
        return {"visits": self.visits, "pages": self.pages, "trail": self.trail,
                "seconds": self.seconds, "exits": self.exits, "steps": self.steps,
                "flags": self.flags, "post_paths": self.post_paths,
                "page_visits": self.page_visits, "page_seconds": self.page_seconds}


def _folded(name: str, stored: Counter, counted: Counter, same) -> None:
    """Each label the stored list kept, exactly, and its folded tail
    against what the recount has left over."""
    kept = [k for k in stored if k != OTHER]
    for k in sorted(kept):
        same(f"visits by {name}: {k}", stored[k], counted.get(k, 0))
    same(f"visits by {name}: {OTHER}", stored.get(OTHER, 0),
         sum(counted.values()) - sum(counted.get(k, 0) for k in kept))


def compare(stored: dict, ours: Counter | None, figures: dict, same) -> None:
    """Compare stored visit figures ({name: Counter}, as history or the
    snapshot holds them) and our own traffic by label with the recount."""
    got = figures["journeys"]
    same("visits", stored.get("visits", 0), got["visits"])
    for name in ("pages", "trail", "seconds", "flags"):
        want = Counter(stored.get(name) or {})
        for k in sorted(set(want) | set(got[name])):
            same(f"visits by {name}: {k}", want.get(k, 0), got[name].get(k, 0))
    for name in ("exits", "steps", "post_paths"):
        _folded(name, Counter(stored.get(name) or {}), got[name], same)
    if ours is not None:
        for k in sorted(set(ours) | set(figures["ours"])):
            same(f"our own traffic: {k}", ours.get(k, 0), figures["ours"].get(k, 0))


def compare_pages(pages: dict | None, got: dict, same) -> None:
    """The pages blob's per-page visits (in-app pages included) and exits,
    every page, against the recount's: the two halves of the exit rate. Each
    page's seconds to the next entry (`page_seconds`, time on page) are
    compared by audit_page_time.py."""
    pages = pages or {}
    for path in sorted(set(pages) | set(got["page_visits"]) | set(got["exits"])):
        row = pages.get(path) or {}
        same(f"page {path}: visits", int(row.get("visits", 0)), got["page_visits"].get(path, 0))
        same(f"page {path}: exits", int(row.get("exits", 0)), got["exits"].get(path, 0))


def from_counts(counts: dict[str, Counter]) -> dict:
    """History's visit figures for one day, from its counts rows."""
    kinds = {"pages": "visit_pages", "trail": "visit_trail", "seconds": "visit_seconds",
             "exits": "visit_exit", "steps": "visit_step", "flags": "visit_flag",
             "post_paths": "visit_post"}
    out = {name: counts.get(kind, Counter()) for name, kind in kinds.items()}
    out["visits"] = sum(out["pages"].values())
    return out
