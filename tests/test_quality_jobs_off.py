"""Site › Data quality's scheduled jobs: no false alarms (SKALD-79).

Seen live on 1 Dec 2026 (2.60.0), on all 23 sites:
1. PageSpeed and the heartbeat, both optional and set up on no site, read "never ran" in red,
   and the verdict above the days always said "2 scheduled jobs are late, failed or never ran".
2. "History backup: every 23 minutes (measured)" for a job that runs once a day: every real
   day-long gap was over the six-hour "stopped server" cut-off and dropped, so only backups
   run by hand minutes apart during deploys were measured. Crawler address lists (verify-bots)
   read 190.6 minutes the same way.

Pinned here: an optional job the config does not ask for carries `set_up: false` (the page
shows it "off", tests/js/quality-jobs-off.mjs), one that is set up and never ran keeps
"never ran"; the gap cut-off is three times the plan (at least six hours); a gap shorter than
half the plan is not the job's rhythm; a daily job with two runs by hand still reads daily;
the daily run's PageSpeed step follows the same rule; the MCP's health tool lists an off job
apart from the ones that never ran.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import quality, runs  # noqa: E402

T0 = datetime(2026, 11, 20, 8, 30, tzinfo=timezone.utc)
BEAT = {"ours": {"user_agents": [{"agent": "example-heartbeat", "label": "heartbeat"}]}}


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def ok_at(self, name, *times):
        for at in times:
            runs.record(self.dir, name, 0, now=at)

    def build(self, config=None):
        cfg = {"logs": {"dir": str(self.dir / "no-logs")}, **(config or {})}
        p = SimpleNamespace(daily=[], snap=None, live_ok=False, live_dir=self.dir,
                            config=cfg, failures=None)
        with mock.patch.object(quality, "_lines", return_value={}):
            return quality.build(p)["runs"]


class SetUp(Folder):
    def test_nothing_set_up_reads_off(self):
        got = self.build()
        self.assertIs(got["pagespeed"]["set_up"], False)
        self.assertIs(got["heartbeat"]["set_up"], False)
        for name in ("live", "run-daily", "verify-bots", "alerts", "backup"):
            self.assertIs(got[name]["set_up"], True, f"{name} always runs")

    def test_pagespeed_rule(self):
        on = lambda ps: runs.pagespeed_on({"pagespeed": ps})   # noqa: E731
        self.assertTrue(on({"enabled": True}))
        self.assertTrue(on({"enabled": "true"}))
        self.assertTrue(on({"base_url": "https://www.example.com"}), "unset, with a base URL")
        self.assertFalse(on({"enabled": False, "base_url": "https://www.example.com"}))
        self.assertFalse(on({}))
        self.assertFalse(runs.pagespeed_on(None))
        self.assertFalse(on({"enabled": "", "base_url": ""}), "empty is unset")

    def test_heartbeat_rule_is_the_mails(self):
        self.assertTrue(runs.heartbeat_on(BEAT))
        self.assertFalse(runs.heartbeat_on({"ours": {"user_agents": ["example-crawler"]}}))
        moved = {"report": {"heartbeat_label": "uptime"},
                 "ours": {"user_agents": [{"agent": "example-heartbeat", "label": "uptime"}]}}
        self.assertTrue(runs.heartbeat_on(moved), "report.heartbeat_label is followed")
        self.assertFalse(runs.heartbeat_on({**moved, "report": {}}))

    def test_set_up_and_never_ran_stays_never(self):
        got = self.build({**BEAT, "pagespeed": {"enabled": True}})
        for name in ("pagespeed", "heartbeat"):
            self.assertIs(got[name]["set_up"], True)
            self.assertIsNone(got[name]["last_ok"], "no run: the page says never ran")

    def test_the_daily_run_uses_the_same_pagespeed_rule(self):
        # A real run-daily's step list, in the old rule's cases (cli.daily_steps).
        from support import Sandbox
        from skald import cli
        box = Sandbox()
        self.addCleanup(box.close)
        url = "https://www.example.com"
        cases = [({"enabled": True}, True, True), ({"enabled": True}, False, True),
                 ({"base_url": url}, False, True), ({"base_url": url}, True, False),
                 ({}, False, False), ({"enabled": False, "base_url": url}, False, False)]
        for ps, dry, want in cases:
            argv = ["--config", str(box.config), "--today", "2026-11-20", "run-daily"]
            ctx = cli.Context(cli.parser().parse_args(argv + (["--dry-run"] if dry else [])))
            ctx.config["pagespeed"] = ps
            names = [n for n, _ in cli.daily_steps(ctx)]
            self.assertEqual("pagespeed" in names, want, (ps, dry))
            self.assertEqual(runs.pagespeed_on(ctx.config), "enabled" in ps and ps["enabled"] is True
                             or ("enabled" not in ps and "base_url" in ps), ps)


class DailyGaps(Folder):
    def test_a_daily_job_keeps_its_day_long_gaps(self):
        self.ok_at("backup", T0, T0 + timedelta(days=1), T0 + timedelta(days=2, minutes=3))
        self.assertEqual(runs.load(self.dir)["backup"]["gaps_s"], [86400, 86580])

    def test_a_stopped_server_is_still_dropped(self):
        self.ok_at("backup", T0, T0 + timedelta(days=4))         # over 3 x a day
        self.assertNotIn("gaps_s", runs.load(self.dir)["backup"])
        self.ok_at("live", T0, T0 + timedelta(hours=7))          # 3 x 2 min < 6 h: six hours
        self.assertNotIn("gaps_s", runs.load(self.dir)["live"])
        self.assertEqual(runs.longest_gap_s(2), 6 * 3600)
        self.assertEqual(runs.longest_gap_s(1440), 3 * 86400)
        self.assertEqual(runs.longest_gap_s(None), 6 * 3600)

    def test_two_runs_by_hand_still_read_daily(self):
        # The daily 03:30 backup, plus two by hand 23 minutes apart during a deploy.
        self.ok_at("backup", T0, T0 + timedelta(days=1), T0 + timedelta(days=1, hours=2),
                   T0 + timedelta(days=1, hours=2, minutes=23), T0 + timedelta(days=2))
        got = self.build()["backup"]
        self.assertEqual(got["expected_every_min"], 1440)
        self.assertNotEqual(got["measured_every_min"], 23.0)
        self.assertTrue(got["measured_every_min"] is None or got["measured_every_min"] >= 720)

    def test_the_live_file_of_1_dec_reads_daily(self):
        # What runs.json held on every site: only short gaps, all from deploys.
        state = {"backup": {"last_ok": T0.isoformat(), "last_fail": None, "last_exit": 0,
                            "gaps_s": [1380, 1320, 1500, 1380]},
                 "verify-bots": {"last_ok": T0.isoformat(), "last_fail": None, "last_exit": 0,
                                 "gaps_s": [11436, 75000, 11436, 75000, 11436]}}
        runs.path_for(self.dir).write_text(__import__("json").dumps(state))
        got = self.build()
        self.assertEqual((got["backup"]["expected_every_min"], got["backup"]["measured_every_min"]),
                         (1440, None), "no gap is a day's: the plan")
        self.assertEqual(got["verify-bots"]["expected_every_min"], 1440)
        self.assertEqual(got["verify-bots"]["measured_every_min"], 1250.0,
                         "the close-day run three hours before run-daily is not its rhythm")

    def test_every_other_day_is_still_late_after_two_days(self):
        # A daily cron that silently slips to every other day: no failure, only lateness shows it.
        at = T0
        for _ in range(7):
            runs.record(self.dir, "backup", 0, now=at)
            at += timedelta(days=2)
        state = runs.load(self.dir)
        self.assertEqual(runs.measured_s(state["backup"], 1440), 172800.0, "measured: two days")
        self.assertEqual(runs.every_s(state, "backup"), 86400.0, "late still follows the plan")
        self.assertEqual(self.build()["backup"]["expected_every_min"], 1440)

    def test_a_short_plan_is_still_widened(self):
        # #54 stays: a live round of many sites takes longer than its two minutes.
        at = T0
        for _ in range(5):
            runs.record(self.dir, "live", 0, now=at)
            at += timedelta(minutes=8)
        self.assertEqual(runs.every_s(runs.load(self.dir), "live"), 480.0)

    def test_measured_without_a_plan_is_unchanged(self):
        entry = {"gaps_s": [30, 60, 30]}
        self.assertEqual(runs.measured_s(entry), 30.0)
        self.assertIsNone(runs.measured_s(entry, 2), "under a minute: not a two-minute round")


class Mcp(unittest.TestCase):
    def test_off_is_not_never(self):
        from skald.mcp import tools_more
        now = T0 + timedelta(minutes=1)
        quality_json = {"generated_at": now.isoformat(), "runs": {
            "live": {"last_ok": T0.isoformat(), "expected_every_min": 2, "set_up": True},
            "pagespeed": {"last_ok": None, "expected_every_min": 1440, "set_up": False},
            "heartbeat": {"last_ok": None, "expected_every_min": 5, "set_up": True},
            "alerts": {"last_ok": None, "expected_every_min": 2}}}    # older file: no set_up
        ctx = SimpleNamespace(
            site=lambda s: "example.com",
            load=lambda site, view, name, required=False: quality_json if name == "quality" else {})
        text, data = tools_more.site_health(ctx, {})
        self.assertEqual(data["runs_off"], ["pagespeed"])
        self.assertEqual(data["runs_never_ok"], ["heartbeat", "alerts"])
        self.assertIn("Not set up here (off, not a problem): pagespeed.", text)


class Page(unittest.TestCase):
    def test_the_page(self):
        js = Path(__file__).resolve().parent / "js" / "quality-jobs-off.mjs"
        done = subprocess.run(["node", str(js)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("quality-jobs-off: all passed", done.stdout)


if __name__ == "__main__":
    unittest.main()
