"""The app's copies of the biggest data files (2.41): data/slim/<name>.json.

The web app opened a site by fetching every data file, and three of them grew
with the site: not_found.json (each day's every lost address), pages.json
(each page's count for every day, and its sources, countries and assistants)
and page_index.json (each page's every sitemap date). None of those parts is
drawn by the app. The slim copy is the same file without them:

  not_found   each day's `rows` (its totals stay; `paths`, the 30 days' list
              with trends, and today's rows stay whole)
  pages       each page's breakdowns: `daily`, `sources`, `countries`,
              `assistants` (also under `prev`); every count stays
  page_index  each page's `lastmod_seen`, and its milestones other than the
              first Google crawl and the first visitor

Every row is kept, in the same order, and every value kept is the full
file's: a projection, never a recount. Before a copy is written the audit
(audit_slim.py, its own walk) checks just that; a copy that does not match is
not written, and the app reads the full file instead. The full files are not
changed: the API, MCP and anyone reading data/<name>.json get all of it.
DATA-CONTRACT.md, "The app's slim copies".

Each copy starts with `"source"` (SKALD-100): the full file's content hash and this code's,
so a redraw that keeps an unchanged full file (files.write_json) makes its copy again only
when the copy is not of that file and that code (a round stopped between the two, a release
that changes the projection or its audit).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .files import packed, write_atomic

FOLDER = "slim"
SOURCE = re.compile(r'^\{"source":"([0-9a-f:]+)"')


def _code() -> str:
    """A hash of the projection's code and its audit's: a copy made by other code is made again."""
    from . import audit_slim
    text = Path(__file__).read_text(encoding="utf-8") + Path(audit_slim.__file__).read_text(encoding="utf-8")
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


CODE = None


def source_of(digest: str) -> str:
    """What a copy of the full file with content hash `digest` is made from."""
    global CODE
    if CODE is None:
        CODE = _code()
    return f"{digest}:{CODE}"


def current(folder: Path, name: str, source: str) -> bool:
    """The copy beside `folder` is made from `source` (and has its gzip copy when it needs one)."""
    path = path_of(folder, name)
    try:
        with open(path, "rb") as handle:
            start = handle.read(80).decode("ascii", "replace")
        size = path.stat().st_size
    except OSError:
        return False
    found = SOURCE.match(start)
    return bool(found and found.group(1) == source) and (size < 1024 or packed(path).exists())
NAMES = ("not_found", "pages", "page_index")
PAGE_PARTS = ("daily", "sources", "countries", "assistants")
MILESTONES = ("googlebot", "human")


def _no_parts(row: dict) -> dict:
    out = {k: v for k, v in row.items() if k not in PAGE_PARTS}
    if isinstance(row.get("prev"), dict):
        out["prev"] = {k: v for k, v in row["prev"].items() if k not in PAGE_PARTS}
    return out


def not_found(body: dict) -> tuple[dict, list[str]]:
    days = [{k: v for k, v in d.items() if k != "rows"} if isinstance(d, dict) else d
            for d in body.get("days") or []]
    return {**body, "days": days}, ["days[].rows"]


def pages(body: dict) -> tuple[dict, list[str]]:
    out = {**body, "pages": [_no_parts(r) if isinstance(r, dict) else r
                             for r in body.get("pages") or []]}
    if isinstance(body.get("today"), dict) and isinstance(body["today"].get("pages"), list):
        out["today"] = {**body["today"], "pages": [_no_parts(r) if isinstance(r, dict) else r
                                                   for r in body["today"]["pages"]]}
    return out, [f"pages[].{p}" for p in PAGE_PARTS] + [f"pages[].prev.{p}" for p in PAGE_PARTS]


def page_index(body: dict) -> tuple[dict, list[str]]:
    def row(r):
        if not isinstance(r, dict):
            return r
        out = {k: v for k, v in r.items() if k != "lastmod_seen"}
        if isinstance(r.get("milestones"), dict):
            out["milestones"] = {k: v for k, v in r["milestones"].items() if k in MILESTONES}
        return out
    return ({**body, "pages": [row(r) for r in body.get("pages") or []]},
            ["pages[].lastmod_seen", "pages[].milestones (all but googlebot, human)"])


PROJECT = {"not_found": not_found, "pages": pages, "page_index": page_index}


def path_of(folder: Path, name: str) -> Path:
    return Path(folder) / "data" / FOLDER / f"{name}.json"


def remove(path: Path) -> None:
    for p in (path, packed(path)):
        try:
            p.unlink()
        except FileNotFoundError:
            pass


def write(folder: Path, name: str, body: dict, source: str | None = None) -> Path | None:
    """The slim copy of one data file, checked against it; None (and no copy
    left behind) when the file failed or the copy does not match. `source`
    (source_of): written first in the copy, for current()."""
    from . import audit_slim
    path = path_of(folder, name)
    if name not in PROJECT or body.get("state") == "error":
        remove(path)
        return None
    slim, left = PROJECT[name](body)
    slim = {**slim, "slim": {"of": f"{name}.json", "left_out": left}}
    if audit_slim.problems(body, slim):
        remove(path)
        return None
    if source:                       # after the audit: the full file has no such key
        slim = {"source": source, **slim}
    write_atomic(path, json.dumps(slim, ensure_ascii=False, separators=(",", ":")) + "\n", pack=True)
    return path


def listed(data_folder: Path) -> list[str]:
    """The slim copies beside a page's data (app.json `slim`)."""
    return sorted(p.stem for p in (Path(data_folder) / FOLDER).glob("*.json") if p.stem in NAMES)
