"""The second count of who asked for each missing address (SKALD-93, nf_kept.py).

Part of the audit's road: it reads the raw lines audit.recount already parsed
and classified, and keeps, for each 404 and 410 that is not a scanner probe,
its path (the first 100 characters), status, who asked - the audit's group,
an AI fetch by its tier ("ai_asked", "ai_training") - and its address. The
probe rule is audit_extras'/audit.py's own: classify's PROBE and PROBE_QUERY
name lists, a path under one of the site's legacy_paths never a probe.

On a whole day kept with addresses (nf_days state "whole"), the kept rows are
set against it:

    the day's own row count      nf_days.rows against the rows kept
    every row kept               rows + dropped against the recount's total
    by path, status, who asked   the rows of each, when nothing was dropped
    the addresses                each kept address against the recount's
                                 addresses of the same path, status and who:
                                 in full, shortened by the documented rule on
                                 a site that shortens (audit_people's), or
                                 "(removed)" (a forgotten address: not checked)

No address is ever written into a problem.
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from pathlib import Path

from .classify import PROBE, PROBE_QUERY

REMOVED = "(removed)"


class Recount:
    def __init__(self, config: dict, day, tz, own: set) -> None:
        self.config, self.day = config, day
        raw = ((config or {}).get("site") or {}).get("legacy_paths") or []
        self.legacy = tuple(str(p) for p in (raw.split() if isinstance(raw, str) else raw)
                            if str(p).startswith("/"))
        self.who: Counter = Counter()          # (path, status, who, address) -> n

    def hit(self, line, group: str, tier: str, name: str) -> None:
        if line.status not in ("404", "410"):
            return
        probe = bool(PROBE.search(line.path) or PROBE_QUERY.search(line.url)) \
            and not any(line.path.startswith(p) for p in self.legacy)
        if probe:
            return
        who = ("ai_" + tier) if group == "answer_engines" else group
        self.who[(line.path[:100], int(line.status), who, line.address or "")] += 1

    def visit(self, lines, is_page, labels) -> None:
        return

    def _kept(self):
        """(rows, dropped, [(path, status, group, ip)]) of a whole kept day, or None."""
        from .audit_people import _site, _store
        path = _store(self.config)
        if path is None or not Path(path).is_file():
            return None
        db = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
        try:
            names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE "
                                              "type = 'table'")}
            if not {"nf_rows", "nf_days"} <= names:
                return None
            key = (_site(self.config), self.day.isoformat())
            day = db.execute("SELECT state, rows, dropped FROM nf_days WHERE site = ? "
                             "AND day = ?", key).fetchone()
            if day is None or day[0] != "whole":
                return None
            rows = db.execute("SELECT path, status, grp, ip FROM nf_rows WHERE site = ? "
                              "AND day = ?", key).fetchall()
        finally:
            db.close()
        return int(day[1]), int(day[2] or 0), rows

    def compare(self, stored: dict, same, problems: list) -> None:
        got = self._kept()
        if got is None:
            return
        count, dropped, rows = got
        from .audit_people import short_address, shortens
        same("not found: the day's own row count", count, len(rows))
        same("not found: requests kept and left out", len(rows) + dropped,
             sum(self.who.values()))
        if dropped:
            return              # past the day's cap: which ones were kept is not checked
        mine = Counter()
        for (p, s, w, _), n in self.who.items():
            mine[(p, s, w)] += n
        kept = Counter((p, int(s), w) for p, s, w, _ in rows)
        for key in sorted(set(kept) | set(mine), key=str):
            same(f"not found: requests kept for {key[0]} ({key[2]}, {key[1]})",
                 kept.get(key, 0), mine.get(key, 0))
        cut = shortens(self.config)
        pool: dict[tuple, Counter] = {}
        for (p, s, w, address), n in self.who.items():
            pool.setdefault((p, s, w), Counter())[address] += n
        differ = 0
        for p, s, w, ip in rows:
            if ip == REMOVED:
                continue
            left = pool.get((p, int(s), w)) or Counter()
            # In full, or (a full-address site may hold a day kept while it
            # shortened) shortened; on a site that shortens, only shortened.
            if not cut and left.get(ip, 0) > 0:
                match = ip
            else:
                match = next((a for a, n in left.items() if n > 0 and short_address(a) == ip),
                             None)
            if match is None:
                differ += 1
            else:
                left[match] -= 1
        same("not found: kept rows whose address differs from the recount", differ, 0)
