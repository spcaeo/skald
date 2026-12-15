"""SKALD-98: the doctor's "Script tag" part read the spool's last file by
name, and "opens-<day>.jsonl" sorts after "<day>.jsonl". A site whose last
page-opening file was weeks old showed "Failing, the last event came 24 days
ago" on Leads & tools while its day file was written minutes before. The
newest file by time decides, whichever kind it is."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import doctor  # noqa: E402

NOW = datetime(2026, 12, 10, 11, 30, tzinfo=timezone.utc)
UP = {"up": True, "script": True, "error": None}


class ScriptTagNewestFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.spool = Path(self.tmp.name) / "beacon"
        self.spool.mkdir()
        self.config = {"beacon": {"origins": ["https://example.com"],
                                  "spool": str(self.spool)}}

    def write(self, name: str, at: datetime) -> None:
        path = self.spool / name
        path.write_text('{"at":"x","e":"page_view","g":"a","p":"/","s":"b"}\n')
        os.utime(path, (at.timestamp(), at.timestamp()))

    def check(self):
        return doctor.script_tag(self.config, UP, None, NOW)

    def test_an_old_opens_file_does_not_hide_todays_events(self):
        """A client site's spool on 10 Dec: the day file written 12 minutes
        ago, the last opens file 24 days old."""
        self.write("2026-12-09.jsonl", NOW - timedelta(hours=12))
        self.write("2026-12-10.jsonl", NOW - timedelta(minutes=12))
        self.write("opens-2026-11-16.jsonl", NOW - timedelta(days=24))
        got = self.check()
        self.assertEqual(got["state"], doctor.OK, got)
        self.assertIn("the last event came 12 min ago", got["says"])

    def test_a_fresh_opens_file_still_counts(self):
        """Page openings are tag requests too: a site that sends no counted
        event for days but opens pages has a working tag."""
        self.write("2026-12-01.jsonl", NOW - timedelta(days=9))
        self.write("opens-2026-12-10.jsonl", NOW - timedelta(minutes=5))
        got = self.check()
        self.assertEqual(got["state"], doctor.OK, got)
        self.assertIn("5 min ago", got["says"])

    def test_everything_quiet_is_still_flagged(self):
        self.write("2026-11-20.jsonl", NOW - timedelta(days=20))
        self.write("opens-2026-11-16.jsonl", NOW - timedelta(days=24))
        got = self.check()
        self.assertEqual(got["state"], doctor.ATTENTION, got)
        self.assertIn("20 days ago", got["says"])

    def test_no_file_says_no_event_yet(self):
        got = self.check()
        self.assertEqual(got["state"], doctor.ATTENTION, got)
        self.assertIn("no event has arrived yet", got["says"])


if __name__ == "__main__":
    unittest.main()
