"""When each scheduled job last succeeded or failed (quality.json `runs`).

One small JSON file beside the history, `runs.json`, rewritten atomically
by each command at its end: {name: {"last_ok", "last_fail", "last_exit"}}.
It holds times and exit codes only, and for run-daily `last_outcome`: ok,
waiting (a site made from the dashboard with no log line yet, exit 0),
withheld (stopped by design: a day that does not reconcile, or a mail refused
for its data) or failed, which the failure mail reads (failmail.py); and
`last_step` / `last_reason`: the step it stopped at and why, in one line
(null when it ran to the end), which `skald doctor` shows.

On each success it also keeps `gaps_s`: the seconds between the last few
successes (#54). A live round of many sites takes longer than the two
minutes it is planned for, so "next" and "late" use the measured gap
(`every_s`), never less than the plan. Only a plan under an hour is widened
this way: a daily job is late after twice its plan, as before, so one whose
schedule silently slips to every other day is still caught (SKALD-79). A gap is kept up to three times the
job's plan (at least six hours), so a daily job's real day-long gaps count;
gaps shorter than half the plan (a backup run by hand during a deploy) are
left out of the measure (SKALD-79: "History backup: every 23 minutes").

Two jobs are optional (OPTIONAL, `set_up`): PageSpeed and the heartbeat.
One that is not set up is "off", never "never ran" (SKALD-79).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .files import write_atomic

FILE = "runs.json"

# How often each job is meant to run, in minutes (for "late" in the panel).
EXPECTED = {"live": 2, "run-daily": 1440, "verify-bots": 1440, "alerts": 2,
            "backup": 1440, "pagespeed": 1440, "heartbeat": 5}
# Jobs of the whole install, not of one site (SKALD-26): the backup copies the one history file
# that holds every site's figures. Each is recorded once, beside the history (the first site's
# folder), and every site's Data quality reads it there.
INSTALL_WIDE = ("backup",)
# Jobs that run only once the site's config asks for them (set_up): one that is not set up is
# shown "off", not "never ran", and is not counted among late or failed jobs (SKALD-79).
OPTIONAL = ("pagespeed", "heartbeat")
GAPS = 6                 # the last few gaps between successes, kept
LONGEST_GAP_S = 6 * 3600  # the floor: a longer gap is a stopped server; longest_gap_s raises it to 3 x a longer plan
WIDEN_BELOW_MIN = 60      # only a plan shorter than this is widened by the measured gap (#54, SKALD-79)


def path_for(directory: Path) -> Path:
    return Path(directory) / FILE


def load(directory: Path) -> dict:
    try:
        got = json.loads(path_for(directory).read_text())
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def record(directory: Path | None, name: str, code: int, now: datetime | None = None,
           outcome: str | None = None, step: str | None = None,
           reason: str | None = None) -> None:
    """Note that job `name` ended with exit `code`. With an `outcome`, also
    the step it stopped at and the one-line reason (both null when given
    none). Never raises: a job's bookkeeping must not turn a success into a
    failure."""
    if directory is None:
        return
    try:
        runs = load(directory)
        at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
        entry = runs.setdefault(name, {"last_ok": None, "last_fail": None, "last_exit": None})
        entry["last_exit"] = int(code)
        if code == 0:
            _note_gap(entry, at, EXPECTED.get(name))
        entry["last_ok" if code == 0 else "last_fail"] = at
        if outcome is not None:
            entry["last_outcome"] = outcome
            entry["last_step"] = step
            entry["last_reason"] = one_line(reason)
        write_atomic(path_for(directory), json.dumps(runs, indent=1, sort_keys=True) + "\n")
    except OSError:
        pass


def longest_gap_s(planned_min: float | None) -> float:
    """The longest gap that is still a round, not a stopped server: three times the plan,
    at least six hours (a daily job's day-long gaps were all dropped, SKALD-79)."""
    return max(LONGEST_GAP_S, 3 * 60.0 * (planned_min or 0))


def _note_gap(entry: dict, at: str, planned_min: float | None = None) -> None:
    """Keep the gap from the last success to this one, in seconds."""
    try:
        gap = (datetime.fromisoformat(at) - datetime.fromisoformat(entry["last_ok"])).total_seconds()
    except (KeyError, TypeError, ValueError):
        return
    if 0 < gap <= longest_gap_s(planned_min):
        kept = [g for g in entry.get("gaps_s") or [] if isinstance(g, (int, float))]
        entry["gaps_s"] = (kept + [round(gap)])[-GAPS:]


def measured_s(entry: dict | None, planned_min: float | None = None) -> float | None:
    """The median gap between a job's successes, in seconds; None until
    two gaps are known. With a plan, a gap shorter than half of it is an
    extra run (by hand, or a second command that runs the job), not the
    job's rhythm, and is left out (SKALD-79)."""
    floor = (planned_min or 0) * 30.0
    gaps = sorted(g for g in (entry or {}).get("gaps_s") or []
                  if isinstance(g, (int, float)) and g >= floor)
    if len(gaps) < 2:
        return None
    mid = len(gaps) // 2
    return float(gaps[mid] if len(gaps) % 2 else (gaps[mid - 1] + gaps[mid]) / 2)


def every_s(state: dict | None, name: str, planned_min: float | None = None) -> float | None:
    """How often job `name` really runs, in seconds: the measured gap, never
    below the plan; the plan until it is measured (None for no plan). A plan
    of an hour or more stays the plan: the measure widens only short plans
    (a live round of many sites, #54), so a daily job that runs every other
    day is late after two days, not four (SKALD-79)."""
    planned = planned_min if planned_min is not None else EXPECTED.get(name)
    got = measured_s((state or {}).get(name), planned)
    if planned is None:
        return got
    if planned >= WIDEN_BELOW_MIN:
        return planned * 60.0
    return max(planned * 60.0, got or 0.0)


def pagespeed_on(config: dict | None) -> bool:
    """Whether the daily run tests page speed: pagespeed.enabled, or, with it unset, a
    pagespeed.base_url written in the config (cli.daily_steps)."""
    from .config import setting
    on = setting(config or {}, "pagespeed", "enabled", None)
    return on in (True, "true") or (on is None and bool(setting(config or {}, "pagespeed",
                                                                "base_url")))


def heartbeat_on(config: dict | None) -> bool:
    """Whether the config has a heartbeat rule: an `ours` entry labelled
    report.heartbeat_label (the same rule as the weekly mail's uptime row)."""
    from .config import ours_rules, setting
    label = str(setting(config or {}, "report", "heartbeat_label", "heartbeat"))
    try:
        return any(r["label"] == label for r in ours_rules(config or {}))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def set_up(config: dict | None, name: str) -> bool:
    """Whether job `name` is meant to run on this site: always, but for the
    OPTIONAL jobs, which run only once their config is set. "Set up" is the
    daily run's rule: a `skald pagespeed` run by hand still records its times,
    but the job reads off until the daily run would run it."""
    if name not in OPTIONAL:
        return True
    if name == "pagespeed":
        return pagespeed_on(config)
    if name == "heartbeat":
        return heartbeat_on(config)
    return True


def one_line(text) -> str | None:
    """The first line of a reason, at most 300 characters; None for none."""
    if not text:
        return None
    line = str(text).strip().splitlines()[0] if str(text).strip() else ""
    return (line[:297] + "...") if len(line) > 300 else (line or None)
