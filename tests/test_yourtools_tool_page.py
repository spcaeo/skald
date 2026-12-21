"""A tool's own page (SKALD-111, skald/yourtools/tool_page.py) and the rows from
other addresses, with recorded-shape Clarity answers (tests/fixtures/yourtools/clarity.json)
plus the rows the site's developers' copies send (localhost, a LAN address, a preview build,
an app shell). No network; RFC 5737 addresses, example.com hosts.

  * the site's own hosts: its name and site.hosts, with and without www.; a path is its own;
    another host, another port's host, a LAN address, a preview and a non-address are not
  * a page's Clarity panel shows only the site's own rows, and counts the others it left out
  * the tool page: the days kept (asked or not, newest first), the newest by default, the day
    asked for, the day before's totals for each change (none when that day was not asked),
    the Pages report's rows from other addresses named, counted and their sessions summed
  * Overview's card carries the same count for the newest day
  * the audit (audit_clarity_pages.py) agrees, and finds a wrong split, a wrong left-out count,
    other hosts taken for the site's, and a day listed wrong
  * the route: members read it, never a key; a bad day or tool is refused
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auth_support import A  # noqa: E402
from test_agent_many import Base as Server  # noqa: E402
from test_yourtools_clarity import FIXTURE, NOW, SITE, TOKEN, Base, FakeClarity  # noqa: E402
from skald import audit_clarity_pages  # noqa: E402
from skald.yourtools import api, clarity_page, conn, sync, tool_page  # noqa: E402

OTHERS = [("http://localhost:3012/", "6"), ("http://localhost:3012/pricing/", "2"),
          ("http://192.0.2.67:3012/", "1"), ("https://preview-1.example.net/", "0"),
          ("Electron", None)]


def with_others(answers=FIXTURE, host="example.com"):
    """The fixture, its own rows on `host`, plus the other addresses' rows in every block."""
    got = json.loads(json.dumps(answers).replace("https://example.com", f"https://{host}"))
    got = copy.deepcopy(got)
    for block in got["URL"]:
        for url, n in OTHERS:
            row = {"URL": url}
            if block["metricName"] == "Traffic":
                row.update(totalSessionCount=n, distantUserCount=n)
            else:
                row.update(sessionsCount=n or "0", subTotal="1")
            block["information"].append(row)
    return got


class Hosts(unittest.TestCase):
    def test_own_hosts_with_and_without_www(self):
        self.assertEqual(tool_page.own_hosts(None, "www.example.com"),
                         {"example.com", "www.example.com"})
        got = tool_page.own_hosts({"site": {"hosts": ["Shop.Example.org."]}}, "example.com")
        self.assertEqual(got, {"example.com", "www.example.com", "shop.example.org",
                               "www.shop.example.org"})

    def test_which_rows_are_the_sites_own(self):
        own = tool_page.own_hosts(None, "example.com")
        yes = ["/", "/a/?x=1", "https://example.com/", "http://www.example.com/a",
               "https://EXAMPLE.com:443/b", "https://user@example.com/c"]
        no = ["http://localhost:3012/", "http://192.0.2.67:3012/", "http://[2001:db8::1]:8080/",
              "https://preview-1.example.net/", "https://notexample.com/", "Electron", "", None]
        for a in yes:
            self.assertTrue(tool_page.is_own(a, own), a)
        for a in no:
            self.assertFalse(tool_page.is_own(a, own), a)
        self.assertEqual(tool_page.host_of("http://localhost:3012/x?y"), "localhost:3012")
        self.assertIsNone(tool_page.host_of("Electron"))

    def test_split_sums_given_sessions_never_zero_for_none(self):
        figs = [{"name": "Traffic.totalSessionCount", "dim": "http://localhost:3012/", "value": 6},
                {"name": "Traffic.totalSessionCount", "dim": "Electron", "value": None},
                {"name": "Traffic.totalSessionCount", "dim": "https://example.com/", "value": 9}]
        got = tool_page.split(figs, {"example.com"}, "Traffic.totalSessionCount")
        self.assertEqual(got["other_dims"], ["http://localhost:3012/", "Electron"])
        self.assertEqual(got["other"], {"rows": 2, "sessions": 6,
                                        "hosts": ["localhost:3012", "Electron"], "more_hosts": 0})
        none = tool_page.split(figs[1:2], {"example.com"}, "Traffic.totalSessionCount")
        self.assertIsNone(none["other"]["sessions"])


class Page(Base):
    def setUp(self):
        super().setUp()
        self.connect()
        self.run_sync(FakeClarity(answers=with_others()))
        self.run_sync(FakeClarity(answers=with_others()), NOW + timedelta(days=2))  # 1 Dec not asked
        self.now = NOW + timedelta(days=2)

    def test_the_page_panel_shows_only_the_sites_own_rows(self):
        got = clarity_page.answer(self.folder, SITE, "/", now=self.now, config=self.config)
        rows = got["days"][0]["rows"]
        self.assertEqual([r["address"] for r in rows], ["https://example.com/"])
        self.assertEqual(got["days"][0]["left_out"], 3)        # localhost, the LAN, the preview
        self.assertEqual(got["left_out"], {"rows": 3, "hosts": ["192.0.2.67:3012", "localhost:3012",
                                                                "preview-1.example.net"]})
        pricing = clarity_page.answer(self.folder, SITE, "/pricing/", now=self.now)
        self.assertEqual(pricing["left_out"]["rows"], 1)
        self.assertNotIn("Electron", json.dumps(pricing["days"]))

    def test_a_site_known_by_its_hosts_keeps_those_rows(self):
        config = {**self.config, "site": {"name": SITE, "hosts": ["localhost"]}}
        got = clarity_page.answer(self.folder, SITE, "/", now=self.now, config=config)
        self.assertEqual(len(got["days"][0]["rows"]), 2)        # localhost's port is not the host

    def test_the_days_the_newest_and_the_day_asked_for(self):
        got = tool_page.answer(self.config, self.folder, SITE, "clarity")
        self.assertEqual([(d["day"], d["asked"]) for d in got["days"]],
                         [("2026-12-02", True), ("2026-12-01", False), ("2026-11-30", True)])
        self.assertEqual(got["day"], "2026-12-02")
        self.assertNotIn("before", got, "1 Dec not asked: no change, never against 0")
        old = tool_page.answer(self.config, self.folder, SITE, "clarity", "2026-11-30")
        self.assertEqual((old["day"], old["period"]["start"][:10]), ("2026-11-30", "2026-11-29"))
        self.assertEqual(tool_page.answer(self.config, self.folder, SITE, "clarity",
                                          "2026-12-01")["day"], "2026-12-02")
        self.assertEqual(got["links"]["recordings"],
                         "https://clarity.microsoft.com/projects/view/abcd1234ef/recordings")
        self.assertIn("example.com", got["own_hosts"])

    def test_the_day_before_when_it_was_asked(self):
        self.run_sync(FakeClarity(answers=with_others()), NOW + timedelta(days=3))
        got = tool_page.answer(self.config, self.folder, SITE, "clarity")
        self.assertEqual(got["day"], "2026-12-03")
        self.assertEqual(got["before_period"]["day"], "2026-12-02")
        self.assertEqual(got["before"]["Traffic.totalSessionCount"], 9554)

    def test_the_pages_report_names_its_other_addresses(self):
        got = tool_page.answer(self.config, self.folder, SITE, "clarity")
        pages = got["reports"]["pages"]
        self.assertEqual(set(pages["other_dims"]), {u for u, _ in OTHERS})
        self.assertEqual(pages["other"]["rows"], 5)
        self.assertEqual(pages["other"]["sessions"], 9)
        self.assertEqual(pages["other"]["hosts"][0], "localhost:3012")
        self.assertNotIn("other", got["reports"]["devices"])
        card = api.view(self.config, self.folder, SITE, admin=False, now=self.now)
        tool = next(t for t in card["tools"] if t["id"] == "clarity")
        self.assertEqual(tool["reports"]["pages"]["other"]["sessions"], 9)

    def test_a_tool_not_switched_on(self):
        got = tool_page.answer(self.config, self.folder, SITE, "ga4")
        self.assertEqual((got["connected"], got["name"]), (False, "Google Analytics"))
        self.assertEqual(got["tools"], [{"id": "clarity", "name": "Microsoft Clarity"}])
        self.assertFalse(tool_page.answer(self.config, self.folder, SITE, "nope")["ok"])

    def test_no_tool_named_the_first_with_an_answer(self):
        got = tool_page.answer(self.config, self.folder, SITE, None)
        self.assertEqual((got["id"], got["connected"]), ("clarity", True))
        self.assertEqual(got["tools"], [{"id": "clarity", "name": "Microsoft Clarity"}])
        conn.update(self.folder, SITE, "clarity", on=False)
        self.assertEqual(tool_page.answer(self.config, self.folder, SITE, None),
                         {"ok": True, "connected": False, "tools": []})

    def test_withheld_shows_no_figures_and_no_change(self):
        conn.update(self.folder, SITE, "clarity", audit={"ok": False})
        got = tool_page.answer(self.config, self.folder, SITE, "clarity")
        self.assertIn("Withheld", got["withheld"])
        self.assertEqual(got["reports"], {})
        self.assertNotIn("before", got)

    def test_the_audit_agrees(self):
        problems, checked = audit_clarity_pages.check(self.folder, SITE, self.now, self.config)
        self.assertEqual(problems, [])
        self.assertEqual(checked, 2)
        part = conn.load(self.folder, SITE)["clarity"]
        self.assertTrue(part["audit"]["ok"], part["audit"])

    def test_the_audit_finds_a_wrong_split(self):
        real = tool_page.split

        def drops_one(figures, hosts, sessions):
            got = real(figures, hosts, sessions)
            got["other_dims"] = got["other_dims"][1:]
            got["other"]["sessions"] = 3
            return got
        with mock.patch.object(tool_page, "split", drops_one):
            problems, _ = audit_clarity_pages.check(self.folder, SITE, self.now, self.config)
        self.assertTrue(any("rows shown as from other addresses differ" in p for p in problems),
                        problems)
        self.assertTrue(any("sessions; the stored answer has 5 rows, 9 sessions" in p
                            for p in problems), problems)

    def test_the_audit_still_checks_while_clarity_is_withheld(self):
        # A recheck reads the state the last one left: withheld must not switch the check off.
        conn.update(self.folder, SITE, "clarity", audit={"ok": False})
        real = tool_page.split

        def drops_one(figures, hosts, sessions):
            got = real(figures, hosts, sessions)
            got["other_dims"] = got["other_dims"][1:]
            return got
        with mock.patch.object(tool_page, "split", drops_one):
            problems, _ = audit_clarity_pages.check(self.folder, SITE, self.now, self.config)
        self.assertTrue(any("other addresses differ" in p for p in problems), problems)
        self.assertIn("Withheld", tool_page.answer(self.config, self.folder, SITE, "clarity")["withheld"],
                      "the screens stay gated")

    def test_a_day_not_listed_shows_the_newest(self):
        with mock.patch.object(tool_page, "MAX_DAYS", 2):     # lists 2 Dec and 1 Dec only
            got = tool_page.answer(self.config, self.folder, SITE, "clarity", "2026-11-30")
        self.assertEqual(got["day"], "2026-12-02")
        self.assertEqual([d["day"] for d in got["days"]], ["2026-12-02", "2026-12-01"])
        self.assertEqual(tool_page.answer(self.config, self.folder, SITE, "clarity", "2026-10-01")["day"],
                         "2026-12-02", "a day never kept")

    def test_the_audit_finds_rows_let_in_and_hosts_that_differ(self):
        with mock.patch.object(tool_page, "own_hosts",
                               lambda config, site: {"example.com", "www.example.com", "localhost"}):
            problems, _ = audit_clarity_pages.check(self.folder, SITE, self.now, self.config)
        self.assertTrue(any("clarity hosts" in p for p in problems), problems)
        self.assertTrue(any("other addresses differ" in p for p in problems), problems)
        real = clarity_page.read

        def lets_all_in(folder, site, path, days, now=None, hosts=None):
            return real(folder, site, path, days, now, hosts | {"localhost", "192.0.2.67"})
        with mock.patch.object(clarity_page, "read", lets_all_in):
            problems, _ = audit_clarity_pages.check(self.folder, SITE, self.now, self.config)
        self.assertTrue(any("rows differ" in p or "left out" in p for p in problems), problems)

    def test_the_audit_finds_a_day_listed_wrong(self):
        real = tool_page.day_list

        def drops(kept, shown):
            return [{**d, "asked": False} for d in real(kept, shown)]
        with mock.patch.object(tool_page, "day_list", drops):
            problems, _ = audit_clarity_pages.check(self.folder, SITE, self.now, self.config)
        self.assertTrue(any("listed as not asked" in p for p in problems), problems)


class Route(Server):
    def test_members_read_a_tools_page_never_a_key(self):
        sync.connect(self.config, self.live, A, "clarity", {"project": "abcd1234ef"}, "cli",
                     key=TOKEN)
        job = sync.Job(self.config, A, self.live, datetime.now(timezone.utc), lambda *a: None,
                       lambda *a: None, opener=FakeClarity(answers=with_others(host=A)),
                       sleep=lambda s: None, send=lambda *a: None)
        self.assertEqual(sync.run(job), 0)
        viewer, _ = self.session("viewer@example.com")
        base = f"/traffic/{A}/integrations/yourtools/tool"
        got = self.call("GET", f"{base}?tool=clarity", cookie=viewer)
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual((got.json["name"], got.json["counted_from"]),
                         ("Microsoft Clarity", "Counted from: Microsoft Clarity"))
        self.assertTrue(got.json["days"][0]["asked"])
        self.assertEqual(got.json["reports"]["pages"]["other"]["rows"], 5)
        self.assertNotIn("IzNA", json.dumps(got.json))
        self.assertNotIn("key", got.json)
        day = got.json["day"]
        self.assertEqual(self.call("GET", f"{base}?tool=clarity&day={day}", cookie=viewer).json["day"],
                         day)
        self.assertEqual(self.call("GET", f"{base}?tool=clarity&day=12-01", cookie=viewer).status, 400)
        self.assertEqual(self.call("GET", f"{base}?tool=nope", cookie=viewer).status, 400)
        first = self.call("GET", base, cookie=viewer)
        self.assertEqual((first.status, first.json["id"]), (200, "clarity"))
        self.assertEqual(first.json["tools"], [{"id": "clarity", "name": "Microsoft Clarity"}])
        self.assertFalse(self.call("GET", f"{base}?tool=ga4", cookie=viewer).json["connected"])
        self.assertEqual(self.call("GET", f"{base}?tool=clarity", cookie="skald_session=nope").status,
                         401)


if __name__ == "__main__":
    unittest.main()
