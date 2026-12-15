"""Each stored day's visits in a file of its own beside the page (SKALD-99).

app.json used to carry every stored visit of its 180-day window: on a site that keeps
everything that is the whole window, about 600 bytes a visit, so the file grew every day
(53 MB on the biggest site on 11 Dec 2026, 98% of it visits) and every page waited for it.
The Overview draws its figures from the days; only Traffic > Visitors, Funnels, the
drill-down drawer, the Filters dialog and a visit's drawer read visits of past days, and
only of the period picked. So the visits go here:

    data/journeys/<day>.json       {"schema_version": 1, "day", "version", "journeys": [...]}
                                   (+ its .gz), the day's visits as the app reads them
                                   (dashboard_webapp.journey), newest first
    data/journeys/index.json       {"format", "days": {day: {"v", "n", "values"}}}: what
                                   was written, so a redraw rewrites only a changed day

app.json names each day's file and version (`visitDays`, {day: version}) and carries the
values the Filters list offers (`visitValues`), so the page never scans every visit for
them. Today's visits stay in app.json: they are the live count's, not stored yet.

A day's visits change only when the day is stored again: History.record replaces the
`days` row (a new `collected_at`) and the day's `journeys` rows in one transaction
(store_visits.write_journeys). So a day's version is a hash of FORMAT, the page's key, the
day, its `collected_at`, the lines it read, parsed and kept, and its number of visits: two
cheap queries per redraw, and a file is written only when that changes. FORMAT must be
bumped whenever a visit's shape here changes (dashboard_webapp.journey, lean):
tests/test_journey_files.py pins it. A day whose visits are gone (pruned past
report.journey_days, or past the window) loses its file at the next redraw, so a deleted
visit is never served.

The `won` mark (people/lead_visits.py) is not in these files: a visit can be proven to
have sent a lead days later, so app.json carries the marks (`won`, {"<day>.<seq>": mark})
and the page puts them on the visits it loads.

Empty optional fields are left out of each visit (lean): the app reads them as "present
and not empty" (j.utm?.campaign, j.ref_page ? ... : ""), the same as for older visits
that never had them.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

from . import store_visits as sv
from .files import packed, write_atomic

FOLDER = "journeys"
INDEX = "index.json"
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")    # a day file's name, nothing looser
# Bump when the shape of a visit in these files changes (dashboard_webapp.journey, lean):
# every day's file is written again at the next redraw.
FORMAT = 1
# The visit fields the Filters list offers values of (data.js options()).
VALUES = ("country", "source", "device", "browser", "campaign")
# Optional fields left out when empty. Never `returning` (False is "a new visitor"), a
# count, `first_touch` ({"by": "none"} is an answer) or a field every visit has.
LEAN = ("utm", "paid", "ref_param", "ref_host", "ref_page", "search_terms", "city",
        "likely_ai", "ai_read", "likely_direct")


def lean(j: dict) -> dict:
    """The visit without its empty optional fields."""
    return {k: v for k, v in j.items() if not (k in LEAN and (v is None or v == "" or v == {} or v == []))}


def versions(db, key: str, first: date, last: date) -> dict[str, str]:
    """{day: version} of the days in [first, last] that have stored visits."""
    span = (key, first.isoformat(), last.isoformat())
    counts = db.execute("SELECT day, COUNT(*) FROM journeys WHERE site = ? AND day BETWEEN ? AND ? "
                        "GROUP BY day", span).fetchall()
    stamps = {r[0]: r[1:] for r in db.execute(
        "SELECT day, collected_at, lines_read, parsed, hits FROM days WHERE site = ? "
        "AND day BETWEEN ? AND ?", span)}
    out = {}
    for day, n in counts:
        if n:
            raw = f"{FORMAT}|{key}|{day}|{'|'.join(str(x) for x in stamps.get(day) or ())}|{n}"
            out[day] = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]
    return out


def values_of(journeys: list[dict]) -> dict[str, list[str]]:
    """The VALUES fields' values these visits carry, each sorted."""
    return {k: sorted({str(j[k]) for j in journeys if j.get(k)}) for k in VALUES}


def _index(root: Path) -> dict:
    try:
        got = json.loads((root / INDEX).read_text())
    except (OSError, ValueError):
        return {}
    days = got.get("days") if isinstance(got, dict) and got.get("format") == FORMAT else None
    return days if isinstance(days, dict) else {}


def sync(data_folder, history, key: str, first: date, last: date) -> dict:
    """Write the files of the stored days in [first, last] that changed, remove those of
    days no longer stored, and return {"days": {day: version}, "values": {field: [..]}}
    for app.json."""
    from .dashboard_webapp import journey
    root = Path(data_folder) / FOLDER
    want = versions(history.db, key, first, last)
    had = _index(root)
    days: dict[str, dict] = {}
    for day, v in sorted(want.items()):
        entry = had.get(day)
        if isinstance(entry, dict) and entry.get("v") == v and (root / f"{day}.json").is_file():
            days[day] = entry
            continue
        d = date.fromisoformat(day)
        shaped = [lean(journey(j, day)) for j in sv.journeys(history.db, key, d, d)]
        body = {"schema_version": 1, "day": day, "version": v, "journeys": shaped}
        write_atomic(root / f"{day}.json", json.dumps(body, separators=(",", ":")) + "\n", pack=True)
        days[day] = {"v": v, "n": len(shaped), "values": values_of(shaped)}
    if root.is_dir():
        for path in root.iterdir():
            name = path.name
            if name.startswith(".") or name in (INDEX, packed(root / INDEX).name):
                continue
            if name.split(".", 1)[0] not in days:
                path.unlink(missing_ok=True)
    if days != had or not (root / INDEX).is_file():
        if days or root.is_dir():
            write_atomic(root / INDEX, json.dumps({"format": FORMAT, "days": days},
                                                  separators=(",", ":"), sort_keys=True) + "\n")
    merged: dict[str, set] = {k: set() for k in VALUES}
    for entry in days.values():
        for k in VALUES:
            merged[k].update((entry.get("values") or {}).get(k) or [])
    return {"days": {d: e["v"] for d, e in days.items()},
            "values": {k: sorted(merged[k]) for k in VALUES}}


def day_file(data_folder, day: str) -> Path | None:
    """The file of a stored day, when there is one (the API: api/v1/journeys?day=).
    Only YYYY-MM-DD: date.fromisoformat alone also takes "2026-W49-1" and "20261207"."""
    if not isinstance(day, str) or not DAY.fullmatch(day):
        return None
    try:
        date.fromisoformat(day)
    except ValueError:
        return None
    path = Path(data_folder) / FOLDER / f"{day}.json"
    return path if path.is_file() else None


def listing(data_folder) -> dict:
    """The stored days written, {day: {"version", "visits"}} (the API: api/v1/journeys)."""
    return {d: {"version": e.get("v"), "visits": e.get("n")}
            for d, e in sorted(_index(Path(data_folder) / FOLDER).items()) if isinstance(e, dict)}


def read(data_folder, first: date | None = None, last: date | None = None) -> list[dict]:
    """The visits of the stored days in [first, last] from their files, newest day first
    (the MCP's funnel, the demo). A file that cannot be read is left out."""
    root = Path(data_folder) / FOLDER
    out: list[dict] = []
    for day in sorted(_index(root), reverse=True):
        if (first and day < first.isoformat()) or (last and day > last.isoformat()):
            continue
        try:
            got = json.loads((root / f"{day}.json").read_text())
        except (OSError, ValueError):
            continue
        out += [j for j in got.get("journeys") or [] if isinstance(j, dict)]
    return out
