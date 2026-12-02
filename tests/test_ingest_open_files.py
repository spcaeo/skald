"""The helper never runs out of open files under a burst of ingest posts
(SKALD-87, 1 Dec 2026: on production the helper hit "Too many open files", its
1,024, for 3-5 s at a time; 83 and 115 posts failed, and two dashboard requests).

A post waited for the organisation's byte lock and the site's lock while still
holding its accounts connection (the database and its WAL file): three files
per waiting post with its socket (measured: 3.0, and 1.0 after), so some 240
posts queued behind a slow fsync filled the helper. Pinned here:

  - no accounts connection is open while a post waits for or holds the locks
    (the shipper's batch, a Vercel drain, an edge record);
  - the helpers raise their soft open-file limit to the hard one (at most
    fdlimit.TARGET) before they serve;
  - the organisation's byte counter is written without an fsync (a soft daily
    cap; the site's log and state keep theirs);
  - the image's nginx has room for the connections a burst brings.
"""
from __future__ import annotations

import gzip
import json
import resource
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ingest_support import B, TenantServer, lines  # noqa: E402

from skald import fdlimit, ingest_log  # noqa: E402
from skald.accounts import db as accounts_db  # noqa: E402
from skald.accounts import site_configs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SHOP = "shop.example.com"
EDGE = "edge.example.com"


class Tracked:
    """An accounts connection that says whether it is still open."""
    open_now: set = set()

    def __init__(self, conn):
        self._conn = conn
        Tracked.open_now.add(id(self))

    def close(self):
        Tracked.open_now.discard(id(self))
        return self._conn.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def __enter__(self):
        return self._conn.__enter__()

    def __exit__(self, *exc):
        return self._conn.__exit__(*exc)


class NoConnectionWhileWaiting(TenantServer):
    def setUp(self):
        super().setUp()
        db = self.db()
        try:
            site_configs.create(db, self.beta["id"], SHOP, "cli", fmt="vercel_json")
            site_configs.create(db, self.beta["id"], EDGE, "cli", fmt="edge_json")
        finally:
            db.close()
        self.seen: list[tuple[str, int]] = []
        real_connect, real_reserve, real_append = (accounts_db.connect, ingest_log.reserve,
                                                   ingest_log.Writer.append)
        Tracked.open_now = set()

        def connect(path):
            return Tracked(real_connect(path))

        def reserve(*a, **k):
            self.seen.append(("reserve", len(Tracked.open_now)))
            return real_reserve(*a, **k)

        def append(writer, *a, **k):
            self.seen.append(("append", len(Tracked.open_now)))
            return real_append(writer, *a, **k)
        for target in (mock.patch.object(accounts_db, "connect", connect),
                       mock.patch.object(ingest_log, "reserve", reserve),
                       mock.patch.object(ingest_log.Writer, "append", append)):
            target.start()
            self.addCleanup(target.stop)

    def post(self, site, body: bytes, fmt: str, token: str):
        hdrs = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        return self.call("POST", f"/traffic-ingest/{site}?format={fmt}", headers=hdrs, raw=body)

    def assert_closed_while_waiting(self):
        self.assertTrue(self.seen, "the post reached the locks")
        self.assertEqual({n for _, n in self.seen}, {0}, self.seen)

    def test_a_shipper_batch(self):
        got = self.ship(B, self.token(self.beta), lines(5))
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(got.json["accepted"], 5)
        self.assert_closed_while_waiting()

    def test_a_repeated_batch(self):
        token = self.token(self.beta)
        self.assertEqual(self.ship(B, token, lines(2), batch="x:1").status, 200)
        self.seen.clear()
        again = self.ship(B, token, lines(2), batch="x:1")
        self.assertTrue(again.json["duplicate"])
        self.assert_closed_while_waiting()

    def test_a_vercel_drain(self):
        got = self.post(SHOP, (FIXTURES / "vercel_drain.json").read_bytes(), "vercel",
                        self.token(self.beta, sites=[SHOP]))
        self.assertEqual(got.status, 200, got.json)
        self.assertEqual(got.json["accepted"], 8)
        self.assert_closed_while_waiting()

    def test_an_edge_record(self):
        line = (FIXTURES / "edge_worker.ndjson").read_text().splitlines()[0]
        got = self.post(EDGE, line.encode(), "edge", self.token(self.beta, sites=[EDGE]))
        self.assertEqual(got.status, 200, got.json)
        self.assert_closed_while_waiting()

    def test_refusals_still_answer_and_close(self):
        # Over the day's cap: refused at reserve, the connection already closed.
        self.config["ingest"]["org_daily_mb"] = 0.000001
        self.config_path.write_text(json.dumps(self.config))
        got = self.ship(B, self.token(self.beta), lines(50))
        self.assertEqual(got.status, 429, got.json)
        self.assertEqual(Tracked.open_now, set())


class OpenFileLimit(unittest.TestCase):
    def limits(self, soft, hard, fail=None):
        calls = []

        def setrlimit(kind, value):
            if fail:
                raise fail
            calls.append(value)
        return calls, mock.patch.multiple(resource, getrlimit=lambda kind: (soft, hard),
                                          setrlimit=setrlimit)

    def test_raised_to_the_hard_limit_at_most_the_target(self):
        calls, patch = self.limits(1024, 524288)
        with patch:
            self.assertEqual(fdlimit.raise_nofile(), fdlimit.TARGET)
        self.assertEqual(calls, [(fdlimit.TARGET, 524288)])

    def test_a_low_hard_limit_is_the_ceiling(self):
        calls, patch = self.limits(256, 4096)
        with patch:
            self.assertEqual(fdlimit.raise_nofile(), 4096)
        self.assertEqual(calls, [(4096, 4096)])

    def test_an_unlimited_hard_limit_and_a_soft_one_already_high(self):
        calls, patch = self.limits(1024, resource.RLIM_INFINITY)
        with patch:
            self.assertEqual(fdlimit.raise_nofile(), fdlimit.TARGET)
        self.assertEqual(calls, [(fdlimit.TARGET, resource.RLIM_INFINITY)])
        calls, patch = self.limits(200000, 524288)
        with patch:
            self.assertEqual(fdlimit.raise_nofile(), 200000)
        self.assertEqual(calls, [], "never lowered")
        calls, patch = self.limits(resource.RLIM_INFINITY, resource.RLIM_INFINITY)
        with patch:
            self.assertEqual(fdlimit.raise_nofile(), resource.RLIM_INFINITY)
        self.assertEqual(calls, [], "an unlimited soft limit is never lowered")

    def test_a_refusal_is_not_fatal(self):
        calls, patch = self.limits(1024, 524288, fail=ValueError("not allowed"))
        with patch:
            self.assertEqual(fdlimit.raise_nofile(), 1024)

    def test_both_helpers_raise_it_before_they_serve(self):
        from skald import beacon_server, refresh_server

        class Started(Exception):
            pass

        class Configured(Exception):
            """Reached the config before raising the limit: never serve in a test."""
        from skald import config as config_module
        for module, argv in ((refresh_server, ["--config", "/nonexistent.yml"]),
                             (beacon_server, ["--config", "/nonexistent.yml"])):
            stops = [mock.patch.object(fdlimit, "raise_nofile", side_effect=Started),
                     mock.patch.object(config_module, "load_config", side_effect=Configured)]
            if hasattr(module, "load_config"):
                stops.append(mock.patch.object(module, "load_config", side_effect=Configured))
            for s in stops:
                s.start()
            try:
                with self.assertRaises(Started, msg=module.__name__):
                    module.main(argv)
            finally:
                for s in stops:
                    s.stop()


class OrgCounterWithoutFsync(unittest.TestCase):
    def test_the_counter_skips_fsync_the_site_log_keeps_it(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with mock.patch.object(os, "fsync", wraps=os.fsync) as fsync:
                self.assertTrue(ingest_log.reserve(base, 7, 100, 1000))
                ingest_log.release(base, 7, 40)
                self.assertEqual(fsync.call_count, 0)
                self.assertEqual(ingest_log.org_bytes(base, 7), 60)
                writer = ingest_log.Writer(ingest_log.site_folder(base, "a.example"))
                writer.append("s1", 1, b"line\n", 1, 0)
                self.assertGreaterEqual(fsync.call_count, 1, "the site's log is fsynced")
            self.assertFalse(ingest_log.reserve(base, 7, 2000, 1000), "the cap still holds")


class NginxRoom(unittest.TestCase):
    def test_the_image_nginx_takes_a_burst(self):
        conf = (ROOT / "docker" / "nginx.conf").read_text()
        self.assertIn("worker_connections 4096;", conf)
        self.assertIn("worker_rlimit_nofile", conf)


if __name__ == "__main__":
    unittest.main()
