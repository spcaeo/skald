"""Leads and bookings everywhere (2.5.0): the parts of conversions.json and
insights.json that put leads beside the visitors, from the same rows the
Conversions tab counts.

A lead is a finished (completed or paid) conversion of one of
conversions.LEAD_ACTIONS: a form sent or a demo booked; DEMO_ACTIONS are
also shown on their own, as demos booked. A row marked test is never a
lead: it is listed, marked, and never counted.

    today_block    conversions.json `today`: today's rows of the lead
                   actions (every stage), newest first, test rows marked.
                   A listing; withheld with today's day
    same_time      `today.same_time` (2.27): the last day of the period
                   before Leads' 7, 30 and 90 days, to this time of day
    periods        `today.periods` (#32): the leads of the 7, 30 and 90 days that end
                   today, summed from the file's own days (every Leads & sales tab's
                   period)
    insights       lead findings for insights.json, from conversions.json's
                   `ok` days only, by insights.py's rules (whole periods,
                   min_after, min_change, confidence)

Counted here in Python from plain SELECTs and the file's own days.
audit_conversions_leads.py counts the same again by SQL GROUP BY over the
file opened read-only; a listing or an insight it disagrees with is
withheld (the listing) or left out and named (an insight).
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from .conversions import DEMO_ACTIONS, FINISHED, LEAD_ACTIONS, UNKNOWN

TODAY_ROWS = 100
# subject kind -> (conversions.json `by` dimension, the filter field the app applies)
SUBJECTS = {"source": ("source_type", "source"), "page": ("landing", "path"),
            "country": ("country", "country")}
NOT_A_SUBJECT = {UNKNOWN, "(none)", "(this site)", "(all others)", "(no campaign tag)"}
TOP_KINDS = ("page", "source")


# ------------------------------------------------------------- today

def today_block(db, site: str, tz, today: date, held: set, marketing=frozenset()) -> dict:
    """Today's rows of the lead actions, every stage, newest first (at most
    TODAY_ROWS): {"day","state":"ok","total","tests","rows"} or, when today
    is withheld, {"day","state":"withheld","why"}. Anonymous: no visitor ID,
    no name, no email."""
    from .conversions_data import _local, _stamp
    day = today.isoformat()
    if day in held:
        return {"day": day, "state": "withheld",
                "why": "today's conversions are withheld: the second count disagrees"}
    lo, hi = _stamp(today, tz), _stamp(today + timedelta(days=1), tz)
    found = [r for r in db.execute("SELECT * FROM conversions WHERE site = ? AND at >= ? AND "
                                   "at < ? ORDER BY at DESC, id DESC", (site, lo, hi))
             if r["action"] in LEAD_ACTIONS]
    # id and ref (2.25): a row opens its drawer, with its reference and Mark as test.
    # The page script's reference holds the visitor ID: never in this file (policy.shown_ref).
    from .people.policy import shown_ref
    from .conversions.not_leads import left_out
    from .conversions.store import _again
    # `repeat` (2.26): the lead finished again (a paid after its completed): listed, not a lead.
    # SKALD-97: `not_lead` says why a row of the lead actions is no lead (marketing, tag_only).
    base = _again(db, site)
    why = left_out(db, site, marketing, base)
    again = base | set(why)
    rows = [{"id": r["id"], "ref": shown_ref(r["tool"], r["external_ref"], False),
             "repeat": r["id"] in again, "not_lead": why.get(r["id"]),
             "at": _local(r["at"], tz), "action": r["action"], "stage": r["stage"],
             "tool": r["tool"], "source": r["source_type"], "first_source": r["first_source"],
             "campaign": r["campaign"], "landing": r["landing"], "country": r["country"],
             "device": r["device"], "test": bool(r["test"]),
             # 2.45: the touches Skald filled from the visitor ID's page views (fill.py).
             "filled": [c for c in str((r["filled"] if "filled" in r.keys() else None) or "")
                        .split(",") if c]} for r in found[:TODAY_ROWS]]
    return {"day": day, "state": "ok", "total": len(found),
            "tests": sum(1 for r in found if r["test"]), "rows": rows}


def by_now(db, site: str, tz, today: date, now, held: set, since: str | None,
           marketing=frozenset()) -> dict:
    """conversions.json `today.by_now`: yesterday's leads from midnight to
    `now`'s local time of day, and both days' leads by local hour (today's
    whole so far, yesterday's to that time). A lead: a finished row of the
    lead actions, test rows left out - the days' own rule. Yesterday held
    or before `since` carries no figures: "withheld" or "not_recorded"."""
    from .conversions.store import parse, stamp
    from datetime import datetime, time as dtime
    yday = today - timedelta(days=1)
    t = now.astimezone(tz)
    cut = datetime(yday.year, yday.month, yday.day, t.hour, t.minute, t.second, tzinfo=tz)
    out = {"day": yday.isoformat(), "until": cut.isoformat(timespec="seconds"),
           "state": "ok", "leads": None, "hours": None, "today_hours": None}

    from .conversions.store import repeat_finishes
    again = repeat_finishes(db, site, marketing=marketing)   # one lead counts once (2.26)

    def hours(lo, hi) -> list[int]:
        got = [0] * 24
        for at, rid in db.execute("SELECT at, id FROM conversions WHERE site = ? AND at >= ? "
                                  "AND at < ? AND test = 0 AND action IN (%s) AND stage IN (%s)" % (
                                      ",".join("?" * len(LEAD_ACTIONS)),
                                      ",".join("?" * len(FINISHED))),
                                  (site, lo, hi, *LEAD_ACTIONS, *FINISHED)):
            if rid not in again:
                got[parse(at).astimezone(tz).hour] += 1
        return got

    start = lambda d: stamp(datetime.combine(d, dtime(0), tzinfo=tz))   # noqa: E731
    if today.isoformat() not in held and (since is None or today.isoformat() >= since):
        out["today_hours"] = hours(start(today), start(today + timedelta(days=1)))
    if yday.isoformat() in held:
        out["state"] = "withheld"
    elif since is None or yday.isoformat() < since:
        out["state"] = "not_recorded"
    else:
        out["hours"] = hours(start(yday), stamp(cut))
        out["leads"] = sum(out["hours"])
    return out


# The periods Leads & sales > Leads counts as today so far and the whole days before it
# (2.27): 7, 30 and 90 days. The period before each ends on today minus that many days.
SAME_TIME_BACK = (7, 30, 90)


def same_time(db, site: str, tz, today: date, now, held: set, since: str | None,
              back=SAME_TIME_BACK, marketing=frozenset()) -> dict:
    """conversions.json `today.same_time` (2.27): for each period of `back` days
    that ends today so far, the last day of the period before it (today minus
    `back`) counted from midnight to `now`'s local time of day, so the period
    before is compared like for like (its whole days, then that day to the same
    hour). {"time": "HH:MM:SS", "days": [{"back","day","until","state","leads",
    "actions"}]}: state "ok" (leads, and {action: n}), "withheld" or
    "not_recorded" (before `since`): no figure then. A lead: a finished row of
    the lead actions, test rows and a lead's repeat finish left out, the days'
    own rule."""
    from datetime import datetime
    from .conversions.store import repeat_finishes, stamp
    from .conversions_data import _stamp
    t = now.astimezone(tz)
    again = repeat_finishes(db, site, marketing=marketing)
    out = {"time": t.strftime("%H:%M:%S"), "days": []}
    for k in back:
        d = today - timedelta(days=k)
        cut = datetime(d.year, d.month, d.day, t.hour, t.minute, t.second, tzinfo=tz)
        e = {"back": k, "day": d.isoformat(), "until": cut.isoformat(timespec="seconds"),
             "state": "ok", "leads": None, "actions": None}
        if d.isoformat() in held:
            e["state"] = "withheld"
        elif since is None or d.isoformat() < since:
            e["state"] = "not_recorded"
        else:
            got: Counter = Counter()
            for action, rid in db.execute(
                    "SELECT action, id FROM conversions WHERE site = ? AND at >= ? AND at < ? "
                    "AND test = 0 AND action IN (%s) AND stage IN (%s)" % (
                        ",".join("?" * len(LEAD_ACTIONS)), ",".join("?" * len(FINISHED))),
                    (site, _stamp(d, tz), stamp(cut), *LEAD_ACTIONS, *FINISHED)):
                if rid not in again:
                    got[action] += 1
            e["leads"], e["actions"] = sum(got.values()), dict(sorted(got.items()))
        out["days"].append(e)
    return out



def periods(days: list[dict], today: date, back=SAME_TIME_BACK) -> list[dict]:
    """conversions.json `today.periods` (#32): every Leads & sales tab counts 7, 30 and
    90 days as today so far and the whole days before it. For each, the period's leads
    summed from the file's own days (its `ok` days; the same sum the page makes):
    {"back", "first", "last", "state", "leads", "actions", "days_ok"}. state "ok" when
    every day of the period is `ok`, else "partial" (the sum covers `days_ok` days only).
    A lead: a finished row of the lead actions, the days' own rule.
    audit_conversions_leads.check_periods recounts each whole period in one SQL COUNT
    over the period's own bounds, not day by day."""
    at = {d.get("day"): d for d in days or []}
    out = []
    for k in back:
        first = today - timedelta(days=k - 1)
        got: Counter = Counter()
        ok = 0
        for i in range(k):
            d = at.get((first + timedelta(days=i)).isoformat())
            if not d or d.get("state") != "ok":
                continue
            ok += 1
            for action, per in (d.get("stages") or {}).items():
                if action in LEAD_ACTIONS:
                    got[action] += sum(n for stage, n in per.items() if stage in FINISHED)
        out.append({"back": k, "first": first.isoformat(), "last": today.isoformat(),
                    "state": "ok" if ok == k else "partial", "leads": sum(got.values()),
                    "actions": {a: n for a, n in sorted(got.items()) if n}, "days_ok": ok})
    return out


# ---------------------------------------------------------- insights

def day_leads(day: dict) -> int:
    """A conversions.json `ok` day's leads: finished rows of the lead actions."""
    return sum(n for action, per in (day.get("stages") or {}).items()
               if action in LEAD_ACTIONS for stage, n in per.items() if stage in FINISHED)


def day_demos(day: dict) -> int:
    return sum(n for action, per in (day.get("stages") or {}).items()
               if action in DEMO_ACTIONS for stage, n in per.items() if stage in FINISHED)


def day_by(day: dict, dim: str) -> Counter:
    out: Counter = Counter()
    for action, per in ((day.get("by") or {}).get(dim) or {}).items():
        if action in LEAD_ACTIONS:
            out.update(per)
    return out


class Days:
    """conversions.json's days, read for sums over whole periods."""

    def __init__(self, blob: dict) -> None:
        self.at = {d["day"]: d for d in blob.get("days") or [] if isinstance(d, dict)}

    def whole(self, first: date, last: date) -> bool:
        d = first
        while d <= last:
            if (self.at.get(d.isoformat()) or {}).get("state") != "ok":
                return False
            d += timedelta(days=1)
        return True

    def _each(self, first: date, last: date):
        d = first
        while d <= last:
            yield self.at[d.isoformat()]
            d += timedelta(days=1)

    def leads(self, first: date, last: date) -> int:
        return sum(day_leads(e) for e in self._each(first, last))

    def by(self, dim: str, first: date, last: date) -> Counter:
        out: Counter = Counter()
        for e in self._each(first, last):
            out.update(day_by(e, dim))
        return out


def _title(kind: str, name: str) -> str:
    if kind == "site":
        return "Leads"
    if kind == "page":
        return f"Leads that started on {name}"
    return f"Leads from {name}"


def insights(blob: dict | None, anchor: date, config: dict) -> list[dict]:
    """Lead findings, by insights.py's rules: working, dropped and gone over
    7 and 30 days against the span before (both whole: every day `ok` in
    conversions.json), for all leads and per source (last touch), landing
    page and country; and the source and landing page that sent the most
    leads over the last 30 whole days, when one leads alone with at least
    min_after. Sorted by the caller."""
    from .insights import _insight, _pct, settings
    if not blob or not blob.get("available"):
        return []
    cfg = settings(config)
    days = Days(blob)
    floor = cfg["min_after"]
    out = []
    for span in (7, 30):
        after = (anchor - timedelta(days=span - 1), anchor)
        before = (after[0] - timedelta(days=span), after[0] - timedelta(days=1))
        if not (days.whole(*after) and days.whole(*before)):
            continue
        words = "week on week" if span == 7 else f"{span} days on the {span} before"
        period = ([after[0].isoformat(), after[1].isoformat()],
                  [before[0].isoformat(), before[1].isoformat()])
        tables = [("site", "leads", {"leads": days.leads(*after)}, {"leads": days.leads(*before)})]
        for kind, (dim, _) in SUBJECTS.items():
            tables.append((kind, dim, days.by(dim, *after), days.by(dim, *before)))
        for kind, dim, now, then in tables:
            for name in sorted(set(now) | set(then)):     # sorted: the same order every run
                if name in NOT_A_SUBJECT:
                    continue
                a, b = int(now.get(name, 0)), int(then.get(name, 0))
                change = _pct(b, a)
                subject = {"kind": kind, "name": name}
                filt = {} if kind == "site" else {SUBJECTS[kind][1]: name}
                title = _title(kind, name)
                got = None
                if b >= floor and a == 0 and kind == "source":
                    got = _insight("gone", f"{title}: none in the last {span} days (was {b:,})",
                                   "leads", subject, b, a, after[0].isoformat(), period, filt,
                                   floor)
                elif change is not None and a >= floor and change >= cfg["min_change"]:
                    got = _insight("working", f"{title} up {change:.0f}% {words} ({b:,} to "
                                   f"{a:,})", "leads", subject, b, a, after[0].isoformat(),
                                   period, filt, floor)
                elif change is not None and b >= floor and change <= -cfg["min_change"]:
                    got = _insight("dropped", f"{title} down {-change:.0f}% {words} ({b:,} to "
                                   f"{a:,})", "leads", subject, b, a, after[0].isoformat(),
                                   period, filt, floor)
                if got is not None:
                    out.append(got)
    first = anchor - timedelta(days=29)
    if days.whole(first, anchor):
        period = ([first.isoformat(), anchor.isoformat()], None)
        for kind in TOP_KINDS:
            dim, field = SUBJECTS[kind]
            got = Counter({k: v for k, v in days.by(dim, first, anchor).items()
                           if k not in NOT_A_SUBJECT and v})
            ranked = sorted(got.items(), key=lambda kv: (-kv[1], kv[0]))
            if not ranked or ranked[0][1] < floor or (len(ranked) > 1 and
                                                      ranked[1][1] == ranked[0][1]):
                continue
            name, a = ranked[0]
            whole = days.leads(first, anchor)
            what = "the page that started" if kind == "page" else "the source that sent"
            item = _insight("working", f"{name} is {what} the most leads: {a:,} of {whole:,} "
                            f"in 30 days", "leads", {"kind": kind, "name": name}, None, a,
                            first.isoformat(), period, {field: name}, floor)
            item["of"] = whole
            item["top"] = True
            out.append(item)
    return out


def add_to(found: dict, blob: dict | None, anchor: date, config: dict, path, site: str,
           tz) -> dict:
    """insights.json with the lead findings added, each checked by the
    second count (audit_conversions_leads.check_insights); one it disagrees
    with is left out and named in `leads_withheld`. Sorted as insights.py
    sorts: type, size of the change, title."""
    from .insights import ORDER
    items = insights(blob, anchor, config)
    held: list[str] = []
    if items:
        from . import audit_conversions_leads
        try:
            bad = audit_conversions_leads.check_insights(path, site, tz, items, config)
        except Exception as why:        # noqa: BLE001 - unchecked findings are left out
            bad = {i: [f"the recount could not run: {type(why).__name__}: {why}"]
                   for i in range(len(items))}
        held = [f"{items[i]['title']}: {'; '.join(p)}" for i, p in sorted(bad.items())]
        items = [x for i, x in enumerate(items) if i not in bad]
    out = dict(found)
    out["insights"] = sorted([*found.get("insights", []), *items], key=lambda i: (
        ORDER[i["type"]], -abs((i["after"] or 0) - (i["before"] or 0)), i["title"]))
    out["leads_withheld"] = held
    return out


# ------------------------------------------- a period, for the mails

ACTION_WORDS = {"demo": "Demos booked", "contact": "Contact forms", "signup": "Sign-ups",
                "waitlist": "Early access", "trial": "Trials"}
LEAD_RULE = ("Leads: forms sent (contact, sign-up, early access, trial) and demos booked, "
             "completed, as on the dashboard's Leads tile; test rows left out.")


def store_of(config: dict, history):
    """The conversions file beside `history`'s file (or conversions.db), when it exists."""
    from pathlib import Path
    from .conversions import store
    where = getattr(history, "path", None)
    folder = Path(where).parent if where and str(where) != ":memory:" else None
    path = store.path_for(config, folder)
    return path if path is not None and Path(path).is_file() else None


def period_leads(config: dict, history, site: str, tz, first: date, last: date) -> dict | None:
    """The dashboard's leads (Overview's Leads tile, js/tabs/leadfigs.js) over
    first..last, for the daily and weekly mails and the client reports, so no
    reader sees two "Leads" for one period: finished rows of LEAD_ACTIONS,
    test rows left out.

    None: the site records no conversions. {"state": "not_recorded", "since"}:
    the period starts before conversions were recorded (never a partial sum).
    Else {"state": "ok", "total", "demos", "by_action": {action: n}}, summed by
    day from conversions_data.figures (the Conversions tab's own rows).
    audit_client_reports.recount_leads counts the same by its own SQL."""
    from . import conversions_data as cd
    from .conversions import not_leads, store
    path = store_of(config, history)
    if path is None:
        return None
    db = store.connect(path)
    try:
        since = cd.recorded_since(config, db, site, tz)
        if since is None or first.isoformat() < since:
            return {"state": "not_recorded", "since": since}
        per = cd.figures(db, site, tz, first, last, store.stamp(), 0,
                         marketing=not_leads.labels(config))
    finally:
        db.close()
    by: Counter = Counter()
    for day in per.values():
        for action, stages in (day.get("stages") or {}).items():
            if action in LEAD_ACTIONS:
                by[action] += sum(n for st, n in stages.items() if st in FINISHED)
    by = Counter({k: v for k, v in by.items() if v})
    return {"state": "ok", "total": sum(by.values()),
            "demos": sum(n for a, n in by.items() if a in DEMO_ACTIONS), "by_action": dict(by)}
