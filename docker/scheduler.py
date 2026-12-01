#!/usr/bin/env python3
"""The container's clock: cron's three lines (DEPLOY.md section 5), no cron daemon.

    live        every SKALD_LIVE_MINUTES minutes (2), and once at start
    run-daily   at SKALD_DAILY_AT (07:15) in the site's time zone; on failure,
                one `notify-failure` mail (at most one per 12 hours)
    close-day   at SKALD_CLOSE_AT (00:20; "off" turns it off) in the same zone:
                yesterday checked, collected, audited and drawn, so it shows from
                soon after midnight, not only after run-daily (SKALD-61,
                day_close.py). run-daily still counts it again in the morning.
    backup      at SKALD_BACKUP_AT (03:30) in the same zone; on failure, the same
    reports     every SKALD_REPORTS_MINUTES minutes (15; 0 turns it off): the client
                reports whose time has come (`skald reports --due`; each report keeps
                its own schedule in the site's zone, records every send and retries
                a failed one once, client_reports.py)
    rotate      at 00:05: the in-image nginx's beacon log, Debian style
                (.1, then .2.gz ... .14.gz), then nginx reopens it
    search      `search sync` every SKALD_SEARCH_HOURS hours (6; 0 turns it off)
                from SKALD_SEARCH_AT (01:40): 01:40, 07:40, 13:40, 19:40. The 07:40
                sync runs while a long daily run is still going (on a busy install the
                run lasts past 08:40): both use the history file, and the run's batch
                steps wait up to 30 s for it (db_wait.py, SKALD-76; the sync itself
                keeps 5 s and mails if it gives up). Each connected
                site in turn, under its own lock (search/sync.py); a site with
                nothing connected is skipped at once. Its failures mail once by
                themselves, so no failure mail here.
    tools       `tools sync` every SKALD_TOOLS_HOURS hours (6; 0 turns it off) from
                SKALD_TOOLS_AT (02:10): the figures from each site's own tools (Google
                Analytics...; yourtools/sync.py), at an even lower priority than the
                other jobs (SKALD_JOB_NICE + TOOLS_NICE, at most 19): they are never
                urgent. A site with no tool on is skipped at once; its failures mail
                once by themselves.
    ai-answers  `ai-answers --due` every SKALD_AI_ANSWERS_MINUTES minutes (15; 0 turns
                it off): the AI answers tracking profiles whose time has come, or
                that an admin asked to run now (answers/run.py). Nothing is asked
                until an install admin saved a provider's key and a site admin made
                a profile; a profile past its daily cap waits for the next day.
    summary     `summary-mail` at SKALD_SUMMARY_AT (01:00; "off" turns it off) in the
                same zone: one mail per person with what to look at on every site
                (security items, to-dos, set-up problems; summary_mail.py). It
                records each send, so a restart the same day sends nothing again.

Like cron with `flock -n`: a job still running when it is next due is not
started twice; a time missed while the container was down is not caught up.
Every job runs at a lower CPU priority (nice SKALD_JOB_NICE, 10; 0 turns it off),
so nginx and the helper, which answer the person reading the dashboard, come
first when the live run and the daily run want the same CPUs (2026-10-26).
Each job's output goes to /var/log/skald/<job>.log; one line per run
goes to the container's log. Standard library only.
"""
from __future__ import annotations

import argparse
import gzip
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

APP = Path(os.environ.get("SKALD_APP", "/opt/skald"))
LOGS = Path(os.environ.get("SKALD_JOB_LOGS", "/var/log/skald"))
BEAT = Path("/tmp/skald-scheduler.beat")
NGINX_PID = Path("/tmp/skald-nginx/nginx.pid")
BEACON_LOG = Path("/var/log/nginx/skald-beacon.log")
LOG_CAP = 5 * 1024 * 1024
UTC = timezone.utc
TOOLS_NICE = 5                  # the tools' sync: below every other job


# ------------------------------------------------------------ the timing

def parse_hhmm(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*([01]?\d|2[0-3]):([0-5]\d)\s*", text or "")
    if not m:
        raise ValueError(f"{text!r} is not a time of day (HH:MM, 24-hour)")
    return int(m.group(1)), int(m.group(2))


def next_daily(after: datetime, hhmm: str, tz: str) -> datetime:
    """The first HH:MM in `tz` strictly after `after` (an aware time), in UTC.

    A day the clocks change keeps working: a time that does not exist that
    day (02:30 when the clocks go forward) runs at the same moment cron's
    zone arithmetic gives, an hour on; a time that happens twice runs once.
    """
    h, m = parse_hhmm(hhmm)
    zone = ZoneInfo(tz)
    local = after.astimezone(zone)
    for add in range(0, 3):
        day = local.date() + timedelta(days=add)
        at = datetime(day.year, day.month, day.day, h, m, tzinfo=zone).astimezone(UTC)
        if at > after:
            return at
    raise AssertionError("unreachable")


def next_hours(after: datetime, hhmm: str, hours: int, tz: str) -> datetime:
    """The first of HH:MM, HH:MM + `hours`, ... (in `tz`, within each day,
    from the day's HH:MM) strictly after `after`, in UTC. `hours` divides 24."""
    if hours < 1 or 24 % hours:
        raise ValueError("hours must divide 24")
    h, m = parse_hhmm(hhmm)
    times = sorted({f"{(h + k * hours) % 24:02d}:{m:02d}" for k in range(24 // hours)})
    return min(next_daily(after, t, tz) for t in times)


def next_every(after: datetime, minutes: int) -> datetime:
    """The next multiple of `minutes` since the epoch strictly after `after`,
    as cron's */N does within an hour (N divides 60: 2, 5, 10...)."""
    if minutes < 1:
        raise ValueError("minutes must be at least 1")
    step = minutes * 60
    t = int(after.timestamp()) // step * step + step
    return datetime.fromtimestamp(t, UTC)


# -------------------------------------------------------------- rotation

def rotate(path: Path, keep: int = 14) -> bool:
    """logrotate's daily/rotate N/delaycompress: <log>.1 plain, older gzipped.
    False when there is nothing to rotate (no file, or an empty one)."""
    if not path.exists() or path.stat().st_size == 0:
        return False
    oldest = path.with_name(f"{path.name}.{keep}.gz")
    if oldest.exists():
        oldest.unlink()
    for n in range(keep - 1, 1, -1):
        src = path.with_name(f"{path.name}.{n}.gz")
        if src.exists():
            os.replace(src, path.with_name(f"{path.name}.{n + 1}.gz"))
    one = path.with_name(f"{path.name}.1")
    if one.exists():
        with open(one, "rb") as f, gzip.open(path.with_name(f"{path.name}.2.gz"), "wb") as g:
            shutil.copyfileobj(f, g)
        one.unlink()
    os.replace(path, one)
    return True


def reopen_nginx() -> None:
    try:
        os.kill(int(NGINX_PID.read_text().strip()), signal.SIGUSR1)
    except (OSError, ValueError):
        pass


def rotate_job() -> int:
    if rotate(BEACON_LOG):
        reopen_nginx()
    return 0


# ------------------------------------------------------------------ jobs

def job_nice(raw: str | None = None) -> int:
    """How much lower than the clock's own priority a job runs: SKALD_JOB_NICE,
    0 to 19 (10 when unset or not a number)."""
    raw = os.environ.get("SKALD_JOB_NICE") if raw is None else raw
    try:
        n = int(str(raw).strip()) if str(raw).strip() else 10
    except ValueError:
        n = 10
    return max(0, min(19, n))


def lower_priority(n: int):
    """The child's first step (Popen preexec_fn): nice itself by n; None for 0."""
    return (lambda: os.nice(n)) if n > 0 else None


class Job:
    def __init__(self, name: str, args: list[str] | None, due, notify: bool = False, fn=None,
                 nicer: int = 0):
        self.name, self.args, self.due_after, self.notify, self.fn = name, args, due, notify, fn
        self.nicer = nicer                  # added to SKALD_JOB_NICE for this job (at most 19)
        self.proc: subprocess.Popen | None = None
        self.out = None
        self.started = 0.0
        self.started_at: datetime | None = None   # wall clock, for notify-failure --started
        self.next: datetime | None = None


class Scheduler:
    def __init__(self, config: str, tz: str, live_minutes: int, daily_at: str, backup_at: str,
                 report_minutes: int = 15, search_hours: int = 0, search_at: str = "01:40",
                 answers_minutes: int = 0, summary_at: str | None = None,
                 tools_hours: int = 0, tools_at: str = "02:10", close_at: str | None = None):
        self.config = config
        ti = [sys.executable, str(APP / "bin/skald"), "--config", config]
        self.ti = ti
        self.jobs = []
        if live_minutes > 0:
            self.jobs.append(Job("live", ti + ["live"], lambda t: next_every(t, live_minutes)))
        self.jobs.append(Job("run-daily", ti + ["run-daily"],
                             lambda t: next_daily(t, daily_at, tz), notify=True))
        if close_at:
            # No failure mail: run-daily counts the same day again at daily_at and mails then.
            self.jobs.append(Job("close-day", ti + ["close-day"],
                                 lambda t: next_daily(t, close_at, tz)))
        self.jobs.append(Job("backup", ti + ["backup"],
                             lambda t: next_daily(t, backup_at, tz), notify=True))
        if report_minutes > 0:
            self.jobs.append(Job("reports", ti + ["reports", "--due"],
                                 lambda t: next_every(t, report_minutes)))
        self.jobs.append(Job("rotate", None, lambda t: next_daily(t, "00:05", tz), fn=rotate_job))
        if search_hours > 0:
            self.jobs.append(Job("search", ti + ["search", "sync"],
                                 lambda t: next_hours(t, search_at, search_hours, tz)))
        if tools_hours > 0:
            self.jobs.append(Job("tools", ti + ["tools", "sync"],
                                 lambda t: next_hours(t, tools_at, tools_hours, tz),
                                 nicer=TOOLS_NICE))
        if answers_minutes > 0:
            self.jobs.append(Job("ai-answers", ti + ["ai-answers", "--due"],
                                 lambda t: next_every(t, answers_minutes)))
        if summary_at:
            self.jobs.append(Job("summary-mail", ti + ["summary-mail"],
                                 lambda t: next_daily(t, summary_at, tz)))
        self.stopping = False

    def log_path(self, job: Job) -> Path:
        return LOGS / f"{'run' if job.name == 'run-daily' else job.name}.log"

    def start(self, job: Job) -> None:
        if job.fn is not None:
            try:
                job.fn()
            except Exception as why:          # noqa: BLE001 - never stops the clock
                say(f"{job.name}: {type(why).__name__}: {why}")
            return
        path = self.log_path(job)
        try:
            if path.exists() and path.stat().st_size > LOG_CAP:
                os.replace(path, path.with_name(path.name + ".1"))
            job.out = open(path, "a")
            job.out.write(f"---- {datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ} {job.name}\n")
            job.out.flush()
        except OSError:
            job.out = subprocess.DEVNULL
        job.proc = subprocess.Popen(job.args, cwd=str(APP), stdout=job.out,
                                    stderr=subprocess.STDOUT,
                                    preexec_fn=lower_priority(min(19, job_nice() + job.nicer)))
        job.started = time.monotonic()
        job.started_at = datetime.now(UTC)

    def finish(self, job: Job, code: int) -> None:
        took = time.monotonic() - job.started
        if job.out not in (None, subprocess.DEVNULL):
            job.out.close()
        job.proc, job.out = None, None
        if job.name == "live" and code in (0, 1):
            # 1 is "today does not reconcile": the panel says withheld. Quiet.
            if code == 1:
                say(f"live: withheld (exit 1, {took:.0f} s)")
            return
        if job.name == "reports" and code == 0:
            return                      # every 15 minutes: quiet unless a send failed
        say(f"{job.name}: exit {code} after {took:.0f} s")
        if code != 0 and job.notify:
            when = (job.started_at or datetime.now(UTC)).isoformat(timespec="seconds")
            got = subprocess.run(self.ti + ["notify-failure", "--job", job.name, "--exit", str(code),
                                            "--log", str(self.log_path(job)), "--started", when],
                                 cwd=str(APP), capture_output=True, text=True, timeout=120)
            say(f"{job.name}: failure mail: {(got.stdout or got.stderr).strip()[:200] or got.returncode}")

    def tick(self, now: datetime) -> None:
        for job in self.jobs:
            if job.proc is not None:
                code = job.proc.poll()
                if code is not None:
                    self.finish(job, code)
            if job.next is None:
                job.next = job.due_after(now)
            if now >= job.next:
                job.next = job.due_after(now)
                if job.proc is None:
                    self.start(job)
                else:
                    say(f"{job.name}: still running; this turn is skipped")
        try:
            BEAT.touch()
        except OSError:
            pass

    def run(self) -> int:
        signal.signal(signal.SIGTERM, lambda *_: setattr(self, "stopping", True))
        signal.signal(signal.SIGINT, lambda *_: setattr(self, "stopping", True))
        LOGS.mkdir(parents=True, exist_ok=True)
        now = datetime.now(UTC)
        for job in self.jobs:
            job.next = job.due_after(now)
        live = [j for j in self.jobs if j.name == "live"]
        if live:
            self.start(live[0])               # the dashboard exists from the first minute
        for job in self.jobs:
            say(f"{job.name}: next {job.next:%Y-%m-%d %H:%M} UTC")
        while not self.stopping:
            self.tick(datetime.now(UTC))
            time.sleep(5)
        end = time.monotonic() + 45
        for job in self.jobs:
            while job.proc is not None and job.proc.poll() is None and time.monotonic() < end:
                time.sleep(0.5)
            if job.proc is not None and job.proc.poll() is None:
                job.proc.terminate()
        return 0


def say(msg: str) -> None:
    print(f"scheduler: {msg}", flush=True)


def site_timezone(config: str) -> str:
    sys.path.insert(0, str(APP))
    from skald.config import load_config, setting
    return str(setting(load_config(Path(config)), "report", "timezone", "UTC"))


def daily_time(raw: str | None, default: str = "01:00") -> str | None:
    """A daily job's time that "off" turns off: SKALD_SUMMARY_AT ("01:00" when unset),
    SKALD_CLOSE_AT ("00:20"). None for "off"; a bad time raises."""
    text = str(raw if raw is not None else default).strip() or default
    if text.lower() in ("off", "0", "no", "false"):
        return None
    parse_hhmm(text)
    return text


summary_time = daily_time               # its first name (2.36), kept for callers


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--config", required=True)
    p.add_argument("--tz", help="the zone the daily times are in (default report.timezone)")
    a = p.parse_args(argv)
    tz = a.tz or os.environ.get("SKALD_SCHEDULE_TZ") or site_timezone(a.config)
    ZoneInfo(tz)                              # an unknown zone fails here, loudly
    daily = os.environ.get("SKALD_DAILY_AT") or "07:15"
    backup = os.environ.get("SKALD_BACKUP_AT") or "03:30"
    parse_hhmm(daily), parse_hhmm(backup)
    minutes = int(os.environ.get("SKALD_LIVE_MINUTES") or 2)
    reports = int(os.environ.get("SKALD_REPORTS_MINUTES") or 15)
    search_hours = int(os.environ.get("SKALD_SEARCH_HOURS") or 6)
    search_at = os.environ.get("SKALD_SEARCH_AT") or "01:40"
    parse_hhmm(search_at)
    tools_hours = int(os.environ.get("SKALD_TOOLS_HOURS") or 6)
    tools_at = os.environ.get("SKALD_TOOLS_AT") or "02:10"
    parse_hhmm(tools_at)
    answers = int(os.environ.get("SKALD_AI_ANSWERS_MINUTES") or 15)
    summary = daily_time(os.environ.get("SKALD_SUMMARY_AT"))
    close = daily_time(os.environ.get("SKALD_CLOSE_AT"), "00:20")
    say(f"times in {tz}: close-day {close or 'off'}, run-daily {daily}, backup {backup}, live every {minutes} min, "
        f"client reports every {reports} min, search sync every {search_hours} h from {search_at}, "
        f"tools sync every {tools_hours} h from {tools_at}, "
        f"AI answers every {answers} min, summary mail {summary or 'off'}")
    return Scheduler(a.config, tz, minutes, daily, backup, report_minutes=reports,
                     search_hours=search_hours, search_at=search_at,
                     answers_minutes=answers, summary_at=summary, tools_hours=tools_hours,
                     tools_at=tools_at, close_at=close).run()


if __name__ == "__main__":
    raise SystemExit(main())
