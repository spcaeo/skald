"""Not a lead (SKALD-97): the finished rows of a lead action that are stored and
listed on Leads & sales › Leads, and never counted as leads (conversions/__init__.py:
MARKETING, TAG_ONLY, and the DROPPED starts the list shows).

    labels(config)                     the site's marketing labels, as a set
    left_out(db, site, marketing)      {row id: MARKETING | TAG_ONLY}
    dropped(db, site, lo, hi, now, limit)  the script tag's starts with no finish in time

store.repeat_finishes adds left_out's rows to the rows that are no lead, so every
figure built from it (conversions_data, conversions_leads, the Leads list, the
mails) leaves them out. The second count is its own SQL:
audit_conversions_figures.once(marketing=...), with the setting read there.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right

from . import (BEACON_TOOL, DROP_OFF_SECONDS, FINISHED, LABEL, LEAD_ACTIONS, MARKETING,
               MARKETING_SETTING, TAG_ONLY, TAG_ONLY_DAYS)
from ..config import setting


def labels(config: dict | None) -> frozenset:
    """`conversions.marketing_labels`: a list of lead labels (or one as text), each
    trimmed and lower-cased; anything that is not a label (conversions.LABEL) is
    dropped. Empty when unset."""
    raw = setting(config or {}, *MARKETING_SETTING)
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)):
        return frozenset()
    out = set()
    for item in raw:
        if isinstance(item, str) and LABEL.match(item.strip().lower()):
            out.add(item.strip().lower())
    return frozenset(out)


MAX_LABELS = 50


def clean(value) -> list[str]:
    """The setting as saved from Settings: lead labels, one per line or separated by
    commas, each a label (conversions.LABEL) once lower-cased, each once, at most
    MAX_LABELS. ValueError in plain words otherwise."""
    items = value.replace(",", "\n").splitlines() if isinstance(value, str) else value
    if not isinstance(items, (list, tuple)):
        raise ValueError("A list of lead labels, one per line.")
    out: list[str] = []
    for item in items:
        if isinstance(value, str) and isinstance(item, str) and not item.strip():
            continue
        raw = item.strip().lower() if isinstance(item, str) else ""
        if not LABEL.match(raw):
            raise ValueError(f"A label is lowercase letters, digits, - and _, up to 40: "
                             f"{str(item)[:40]!r}.")
        if raw not in out:
            out.append(raw)
    if len(out) > MAX_LABELS:
        raise ValueError(f"At most {MAX_LABELS} labels.")
    return out


def _seconds(at: str) -> int:
    from .store import parse
    return int(parse(at).timestamp())


def left_out(db, site: str, marketing=frozenset(), base: set | None = None) -> dict[int, str]:
    """{row id: MARKETING | TAG_ONLY} for the site's finished, unmarked rows of the
    lead actions that are not a lead. `base`: the rows already no lead (a repeat
    finish, a paired tag finish: store.repeat_finishes' own), never named here;
    found when not given."""
    from .store import _again
    if base is None:
        base = _again(db, site, True)
    rows = db.execute(f"SELECT id, tool, action, at, label FROM conversions WHERE site = ? AND "
                      f"test = 0 AND stage IN ({','.join('?' * len(FINISHED))}) AND action IN "
                      f"({','.join('?' * len(LEAD_ACTIONS))})",
                      (site, *FINISHED, *LEAD_ACTIONS)).fetchall()
    others: dict[str, list[int]] = {}
    for _, tool, action, at, _ in rows:
        if tool != BEACON_TOOL:
            others.setdefault(action, []).append(_seconds(at))
    for found in others.values():
        found.sort()
    span = TAG_ONLY_DAYS * 86400
    out: dict[int, str] = {}
    for rid, tool, action, at, label in rows:
        if rid in base:
            continue
        if label and label in marketing:
            out[rid] = MARKETING
        elif tool == BEACON_TOOL and action in others:
            t = _seconds(at)
            seen = others[action]
            if bisect_right(seen, t) > bisect_left(seen, t - span):
                out[rid] = TAG_ONLY
    return out


def dropped(db, site: str, lo: str, hi: str, now: str, limit: int | None = None) -> list[int]:
    """The ids of the script tag's starts of a lead action in [lo, hi), unmarked, at
    least DROP_OFF_SECONDS before `now`, with no finished, unmarked row of a lead
    action from any tool by the same visitor ID from the start's second to
    DROP_OFF_SECONDS after it. Newest first, at most `limit` when given. Two
    queries whatever the number of starts (PR #150 review: the script tag is
    public, so fake starts can pile up)."""
    from datetime import timedelta
    from .store import parse, stamp
    acts, fin = ",".join("?" * len(LEAD_ACTIONS)), ",".join("?" * len(FINISHED))
    starts = db.execute(f"SELECT id, vid, at FROM conversions WHERE site = ? AND tool = ? AND "
                        f"stage = 'started' AND test = 0 AND vid IS NOT NULL AND action IN "
                        f"({acts}) AND at >= ? AND at < ? ORDER BY at DESC, id DESC",
                        (site, BEACON_TOOL, *LEAD_ACTIONS, lo, hi)).fetchall()
    if not starts:
        return []
    # Every finish that can end one of them: from the first start to DROP_OFF_SECONDS
    # after the last.
    first, last = starts[-1][2], stamp(parse(starts[0][2]) + timedelta(seconds=DROP_OFF_SECONDS))
    ends: dict[str, list[int]] = {}
    for vid, at in db.execute(f"SELECT vid, at FROM conversions WHERE site = ? AND test = 0 AND "
                              f"vid IS NOT NULL AND stage IN ({fin}) AND action IN ({acts}) "
                              f"AND at >= ? AND at <= ?",
                              (site, *FINISHED, *LEAD_ACTIONS, first, last)):
        ends.setdefault(vid, []).append(_seconds(at))
    for seen in ends.values():
        seen.sort()
    cut = _seconds(now) - DROP_OFF_SECONDS
    out = []
    for rid, vid, at in starts:
        t = _seconds(at)
        if t > cut:
            continue
        seen = ends.get(vid, [])
        if bisect_right(seen, t + DROP_OFF_SECONDS) == bisect_left(seen, t):
            out.append(rid)
            if limit is not None and len(out) >= limit:
                break
    return out
