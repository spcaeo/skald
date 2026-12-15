"""A data file whose content is unchanged is not written again (SKALD-100).

  * files.write_json puts "content", a hash of everything but generated_at, first in the
    file, and keeps a file (its bytes, gzip copy and time, so nginx's ETag) whose hash
    is the same; files.write_changed does the same by bytes (the CSV exports);
  * a live round rewrites only the data files whose content changed, quality.json always
    (the page reads its time as "now"), live.json whenever its snapshot is new;
  * today's live part is app_today.json: app.json stays unchanged from one live round to
    the next, the page fetches both at once and puts today's back in place, and the
    server's readers (dashboard_webapp.read_app, across_sites, kit_left) do the same.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skald import files  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UTC = timezone.utc


class JsonText(unittest.TestCase):
    def test_the_hash_leaves_out_generated_at_and_comes_first(self):
        a, ha = files.json_text({"schema_version": 1, "generated_at": "10:00", "site": "example.com", "n": [1]})
        b, hb = files.json_text({"schema_version": 1, "generated_at": "10:02", "site": "example.com", "n": [1]})
        c, hc = files.json_text({"schema_version": 1, "generated_at": "10:02", "site": "example.com", "n": [2]})
        self.assertEqual(ha, hb)
        self.assertNotEqual(ha, hc)
        self.assertTrue(a.startswith(f'{{"content":"{ha}","generated_at":"10:00",'))
        self.assertEqual(json.loads(a), {"content": ha, "generated_at": "10:00", "schema_version": 1,
                                         "site": "example.com", "n": [1]})
        own, h1 = files.json_text({"generated_at": "snapshot 1", "x": 1}, volatile=())
        _, h2 = files.json_text({"generated_at": "snapshot 2", "x": 1}, volatile=())
        self.assertNotEqual(h1, h2, "a file's own generated_at is content")
        self.assertEqual(json.loads(files.json_text({})[0]), {"content": files.json_text({})[1]})
        self.assertIn("\\u00e9", files.json_text({"v": "é"}, ascii=True)[0])
        self.assertIn("é", files.json_text({"v": "é"})[0])


class WriteJson(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data" / "x.json"

    def tearDown(self):
        self.tmp.cleanup()

    def body(self, n, at="10:00"):
        return {"schema_version": 1, "generated_at": at, "rows": [{"n": n, "pad": "x" * 2000}]}

    def test_unchanged_content_is_kept_with_its_copy_and_time(self):
        self.assertTrue(files.write_json(self.path, self.body(1), pack=True))
        gz = files.packed(self.path)
        self.assertTrue(gz.exists())
        old = os.stat(self.path)
        os.utime(self.path, (old.st_atime - 60, old.st_mtime - 60))
        before = os.stat(self.path)
        self.assertFalse(files.write_json(self.path, self.body(1, "10:02"), pack=True))
        after = os.stat(self.path)
        self.assertEqual((after.st_ino, after.st_mtime_ns), (before.st_ino, before.st_mtime_ns))
        self.assertIn('"generated_at":"10:00"', self.path.read_text(), "the kept file keeps its time")
        self.assertTrue(files.write_json(self.path, self.body(2, "10:04"), pack=True))
        self.assertIn('"n":2', self.path.read_text())

    def test_a_missing_gzip_copy_or_force_writes_again(self):
        files.write_json(self.path, self.body(1), pack=True)
        files.packed(self.path).unlink()
        self.assertTrue(files.write_json(self.path, self.body(1), pack=True))
        self.assertTrue(files.packed(self.path).exists())
        self.assertTrue(files.write_json(self.path, self.body(1), pack=True, force=True))

    def test_a_file_written_otherwise_is_written_again(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(self.body(1)))
        self.assertTrue(files.write_json(self.path, self.body(1)))
        self.assertTrue(self.path.read_text().startswith('{"content":'))

    def test_write_changed_compares_the_bytes(self):
        csv = Path(self.tmp.name) / "a.csv"
        self.assertTrue(files.write_changed(csv, "day,n\n2026-10-06,5\n"))
        mtime = csv.stat().st_mtime_ns
        self.assertFalse(files.write_changed(csv, "day,n\n2026-10-06,5\n"))
        self.assertEqual(csv.stat().st_mtime_ns, mtime)
        self.assertTrue(files.write_changed(csv, "day,n\n2026-10-06,6\n"))


class Safeguards(unittest.TestCase):
    def test_a_content_key_or_a_value_that_is_not_json_fails(self):
        with self.assertRaises(ValueError):
            files.json_text({"content": "mine", "x": 1})
        with self.assertRaises(TypeError):
            files.json_text({"x": {1, 2}})                 # a data file: never str() of a set
        self.assertIn("2026-10-07", files.json_text({"d": __import__("datetime").date(2026, 10, 7)}, default=str)[0])

    def test_app_json_s_version_says_live_left_it(self):
        from skald import dashboard_webapp
        self.assertEqual(dashboard_webapp.VERSION, 2)


class SlimCopies(unittest.TestCase):
    def test_a_copy_is_made_again_unless_it_is_of_this_file_and_this_code(self):
        from skald import slim
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            body = {"schema_version": 1, "site": "example.com", "pages": [{"path": "/", "views": 3, "daily": {"2026-10-06": 3}}]}
            source = slim.source_of("0123456789abcdef")
            self.assertFalse(slim.current(folder, "pages", source), "no copy yet")
            path = slim.write(folder, "pages", body, source)
            self.assertIsNotNone(path)
            self.assertTrue(path.read_text().startswith(f'{{"source":"{source}"'))
            self.assertTrue(slim.current(folder, "pages", source))
            self.assertFalse(slim.current(folder, "pages", slim.source_of("fedcba9876543210")),
                             "a copy of another content of the file")
            self.assertTrue(source.endswith(":" + slim.CODE))
            self.assertFalse(slim.current(folder, "pages", "0123456789abcdef:000000000000"),
                             "a copy made by other code")
            self.assertNotIn("daily", json.loads(path.read_text())["pages"][0])


class ReadApp(unittest.TestCase):
    def test_today_s_part_is_put_back(self):
        from skald.dashboard_webapp import read_app
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "app.json"
            app.write_text(json.dumps({"days": [], "today": "2026-10-07"}))
            self.assertEqual(read_app(app), {"days": [], "today": "2026-10-07"}, "an older run")
            (Path(tmp) / "app_today.json").write_text(json.dumps({"today": "2026-10-07", "live": {"state": "ok"}, "journeys": [{"seq": 1}]}))
            got = read_app(app)
            self.assertEqual((got["live"], got["journeys"]), ({"state": "ok"}, [{"seq": 1}]))
            # A pair caught between the two writes, or left from another day: not put together.
            (Path(tmp) / "app_today.json").write_text(json.dumps({"today": "2026-10-08", "live": {"state": "ok"}, "journeys": []}))
            self.assertNotIn("live", read_app(app))
            # An older run's app.json with its own, newer live count keeps it.
            app.write_text(json.dumps({"today": "2026-10-07", "live": {"generated_at": "2026-10-07T10:05:00-04:00"}}))
            (Path(tmp) / "app_today.json").write_text(json.dumps({"today": "2026-10-07", "journeys": [],
                                                                  "live": {"generated_at": "2026-10-07T10:00:00-04:00"}}))
            self.assertEqual(read_app(app)["live"]["generated_at"], "2026-10-07T10:05:00-04:00")
            app.write_text("{")
            self.assertIsNone(read_app(app))

    def test_across_sites_reads_today_from_the_part(self):
        from skald import across_sites
        self.assertIsNone(across_sites._today({"journeys": []}))
        got = across_sites._today({"live": {"day": "2026-10-07", "state": "ok",
                                            "figures": {"by": {"source": {"Direct or unknown": 3}}}}})
        self.assertEqual(got, {"day": "2026-10-07", "state": "ok", "source": {"Direct or unknown": 3}})


def sandbox():
    """A sandbox with the app on, one stored day (test_views.mixed_day) and today's log."""
    from support import Sandbox, line
    from test_views import mixed_day
    box = Sandbox()
    box.config.write_text(box.config.read_text().replace("  app: false\n", "  app: true\n"))
    box.today = [line(datetime(2026, 10, 7, 11, tzinfo=UTC), "203.0.113.70", "/pricing")]
    box.log(mixed_day() + box.today)
    assert box.run("--today", "2026-10-07", "collect", "--day", "2026-10-06")[0] == 0
    return box


def stamp_log(box):
    stamp = datetime(2026, 10, 7, 23, tzinfo=UTC).timestamp()
    os.utime(box.root / "logs" / "access.log", (stamp, stamp))


class LiveRounds(unittest.TestCase):
    def setUp(self):
        self.box = sandbox()
        stamp_log(self.box)
        code, _, err = self.box.run("--today", "2026-10-07", "live")
        self.assertEqual(code, 0, err)
        self.data = self.box.root / "www" / "example.com" / "data"

    def tearDown(self):
        self.box.close()

    def state(self):
        out = {}
        for p in sorted(self.data.glob("*.json")):
            text = p.read_text()
            out[p.stem] = (os.stat(p).st_mtime_ns, files.CONTENT.match(text).group(1) if files.CONTENT.match(text) else None)
        return out

    def test_a_second_round_rewrites_only_what_changed(self):
        from support import line
        before = self.state()
        self.assertIn("app_today", before)
        for p in self.data.glob("*.json"):           # an older time, so a rewrite shows
            st = os.stat(p)
            os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns - 10**9))
        before = self.state()
        # A new visit today: the live part changes, the history does not.
        from test_views import mixed_day
        self.box.log(mixed_day() + self.box.today + [line(datetime(2026, 10, 7, 11, 40, tzinfo=UTC), "203.0.113.71", "/")])
        stamp_log(self.box)
        code, _, err = self.box.run("--today", "2026-10-07", "live")
        self.assertEqual(code, 0, err)
        after = self.state()
        # sites.json is the site list's (cli.cmd_dashboard), per person and never cached (no-store).
        hashed = [n for n in before if before[n][1] is not None]
        self.assertEqual(sorted(set(before) - set(hashed)), ["sites"])
        kept = sorted(n for n in hashed if after[n][0] == before[n][0])
        rewritten = sorted(n for n in hashed if after[n][0] != before[n][0])
        for n in rewritten:
            if n != "quality":
                self.assertNotEqual(after[n][1], before[n][1], f"{n}.json was written with the same content")
        for n in kept:
            self.assertEqual(after[n][1], before[n][1], n)
        self.assertIn("app", kept, "app.json changed although only today did")
        self.assertIn("app_today", rewritten)
        self.assertIn("quality", rewritten, "quality.json is always written")
        self.assertIn("live", rewritten)
        self.assertGreater(len(kept), 10, f"kept {kept}, rewrote {rewritten}")
        app = json.loads((self.data / "app.json").read_text())
        self.assertNotIn("live", app)
        self.assertNotIn("journeys", app)
        self.assertIn("app_today", app["files"])
        part = json.loads((self.data / "app_today.json").read_text())
        self.assertEqual(part["live"]["state"], "ok")
        self.assertEqual(len(part["journeys"]), 2)

    def test_the_csv_exports_are_kept_when_unchanged(self):
        exports = self.box.root / "www" / "example.com" / "exports"
        csvs = sorted(exports.glob("*.csv"))
        self.assertTrue(csvs)
        for p in csvs:
            st = os.stat(p)
            os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns - 10**9))
        before = {p.name: os.stat(p).st_mtime_ns for p in csvs}
        stamp_log(self.box)
        self.assertEqual(self.box.run("--today", "2026-10-07", "live")[0], 0)
        kept = [n for n, m in before.items() if (exports / n).stat().st_mtime_ns == m]
        self.assertGreater(len(kept), 5, kept)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class InNode(unittest.TestCase):
    def test_the_page_reads_today_from_its_own_file(self):
        box = sandbox()
        try:
            stamp_log(box)
            self.assertEqual(box.run("--today", "2026-10-07", "live")[0], 0)
            done = subprocess.run(["node", str(ROOT / "tests" / "js" / "app-today.mjs"),
                                   str(box.root / "www" / "example.com")],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
            self.assertIn("app-today: all passed", done.stdout)
        finally:
            box.close()


if __name__ == "__main__":
    unittest.main()
