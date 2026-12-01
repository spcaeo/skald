"""search.json's costly part of an engine, kept between live runs (SKALD-80).

Every live run redraws every site's search.json, and its engine part (the days,
every period's tables, the automated-search marks) was worked out again from
the stored Search Console days each time: about a second a site, and 21 of a
round's 143 profiled seconds on a copy of the live install (1 Dec 2026). Those
days change only when `search sync` stores some, every six hours.

So the part is kept in the site's state folder (`search-part.json`) with the key
it was made from, and used again while the key is the same:

  the code      a hash of the modules that make the part
  the rows      the engine's stored days: how many rows (every kind), the first
                and last day, how many are provisional, and the newest fetch
                time. search/days.write stamps every row it stores with its own
                time, so a sync that changes anything moves the newest one;
                a pruned or deleted row changes the count.

What is kept is what the file holds (JSON in, JSON out): the data file's bytes are
the same as when worked out. A file that cannot be read or written is no error;
the part is then worked out as before.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from ..files import write_atomic

NAME = "search-part.json"
MODULES = ("data.py", "reports.py", "automated.py", "days.py", "part_cache.py")


@lru_cache(maxsize=1)
def code() -> str:
    here = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for name in MODULES:
        h.update((here / name).read_bytes())
    return h.hexdigest()[:16]


def key(db, site: str, engine: str) -> list | None:
    """What the part is made from, or None when it cannot be told."""
    try:
        made = code()
        row = db.execute(
            "SELECT COUNT(*), MIN(day), MAX(day), SUM(1 - final), MAX(fetched_at) "
            "FROM search_days WHERE site = ? AND engine = ?", (site, engine)).fetchone()
    except Exception:                   # noqa: BLE001 - an older history, unreadable code
        return None
    return [made, site, engine, *row]


def load(folder, engine: str, wanted: list | None) -> dict | None:
    if folder is None or wanted is None:
        return None
    try:
        kept = json.loads((Path(folder) / NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entry = kept.get(engine) if isinstance(kept, dict) else None
    if not isinstance(entry, dict) or entry.get("key") != wanted:
        return None
    return entry.get("part") if isinstance(entry.get("part"), dict) else None


def save(folder, engine: str, made: list | None, part: dict) -> None:
    if folder is None or made is None:
        return
    path = Path(folder) / NAME
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(kept, dict):
            kept = {}
    except (OSError, ValueError):
        kept = {}
    kept[engine] = {"key": made, "part": part}
    try:
        write_atomic(path, json.dumps(kept, ensure_ascii=False, separators=(",", ":")) + "\n")
    except OSError:
        pass
