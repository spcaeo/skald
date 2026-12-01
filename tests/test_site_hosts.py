"""SKALD-85: robots.txt and the sitemap are read from the site's other host when the
www one cannot be reached, a web page at /sitemap.xml is said plainly, and each
error is shown once, in words (site_hosts.py, robots.py, sitemap.py)."""
from __future__ import annotations

import gzip
import json
import socket
import time
import ssl
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from skald import ai_ready, audit_ai_ready, robots, sitemap, site_hosts  # noqa: E402

NOW = datetime(2026, 12, 1, 9, tzinfo=timezone.utc)
URLSET = b'<?xml version="1.0"?><urlset><url><loc>https://example.com/</loc></url>' \
         b'<url><loc>https://example.com/pricing/</loc></url></urlset>'
HOME = b"<!doctype html><html><head><title>Home</title></head><body>hi</body></html>"


def bad_cert(host: str) -> urllib.error.URLError:
    why = ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")
    why.verify_message = f"Hostname mismatch, certificate is not valid for '{host}'."
    return urllib.error.URLError(why)


def http(url: str, code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, code, "x", {}, None)


class Hosts(unittest.TestCase):
    def test_www_first_then_its_bare_twin_then_the_rest_at_most_three(self):
        self.assertEqual(site_hosts.ordered(["example.com", "cdn.example.com", "www.example.com"]),
                         ["www.example.com", "example.com", "cdn.example.com"])
        self.assertEqual(site_hosts.ordered(["example.com"]), ["example.com"])
        self.assertEqual(site_hosts.ordered(["a.example", "b.example", "c.example", "d.example"]),
                         ["a.example", "b.example", "c.example"])
        self.assertEqual(site_hosts.ordered(None), [])

    def test_only_a_host_that_cannot_be_reached_sends_us_to_the_next(self):
        self.assertTrue(site_hosts.unreachable(bad_cert("www.example.com")))
        self.assertTrue(site_hosts.unreachable(urllib.error.URLError(socket.timeout("timed out"))))
        self.assertTrue(site_hosts.unreachable(OSError("down")))
        self.assertFalse(site_hosts.unreachable(http("https://www.example.com/robots.txt", 404)))
        self.assertFalse(site_hosts.unreachable(ValueError("a web page")))

    def test_plain_words_never_a_type_name(self):
        got = site_hosts.words(bad_cert("www.example.com"))
        self.assertEqual(got, "its HTTPS certificate failed the check "
                              "(Hostname mismatch, certificate is not valid for 'www.example.com')")
        self.assertEqual(site_hosts.words(http("u", 404)), "it answered HTTP 404")
        self.assertEqual(site_hosts.words(urllib.error.URLError(socket.timeout("timed out"))),
                         "it did not answer in time")
        self.assertEqual(site_hosts.words(urllib.error.URLError(socket.gaierror(8, "nodename"))),
                         "its name does not resolve")
        for why in (bad_cert("x"), http("u", 500), OSError("down"), ValueError("v")):
            self.assertNotRegex(site_hosts.words(why), r"URLError|HTTPError|OSError|ValueError|SSL")


class Robots(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.config = {"site": {"hosts": ["example.com", "www.example.com"]}}

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_www_name_with_a_bad_certificate_falls_back_to_the_bare_host(self):
        calls = []

        def fetch(url):
            calls.append(url)
            if "://www." in url:
                raise bad_cert("www.example.com")
            return b"User-agent: *\nSitemap: https://example.com/sitemap.xml\n"

        st = robots.refresh(self.config, self.dir, NOW, fetch)
        self.assertEqual(calls, ["https://www.example.com/robots.txt", "https://example.com/robots.txt"])
        self.assertTrue(st["ok"])
        self.assertEqual(st["url"], "https://example.com/robots.txt", "which host answered")
        self.assertIsNone(st["error"])
        self.assertIn("certificate failed the check", st["failed"][0])
        self.assertIn("Sitemap: https://example.com/sitemap.xml", robots.cached(self.dir))
        # The hour's throttle still holds with the bare host's URL kept.
        robots.refresh(self.config, self.dir, NOW.replace(minute=30), fetch)
        self.assertEqual(len(calls), 2)

    def test_an_answer_is_the_sites_own_no_fallback_and_one_plain_error(self):
        calls = []

        def fetch(url):
            calls.append(url)
            raise http(url, 404)

        st = robots.refresh(self.config, self.dir, NOW, fetch)
        self.assertEqual(calls, ["https://www.example.com/robots.txt"], "a 404 is the site's answer")
        self.assertFalse(st["ok"])
        self.assertEqual(st["error"], "https://www.example.com/robots.txt: it answered HTTP 404")

    def test_no_robots_txt_still_reads_as_every_crawler_allowed(self):
        """A 404 is kept as data (status), so AI-ready and its audit still say "no robots.txt"."""
        robots.refresh(self.config, self.dir, NOW, lambda url: (_ for _ in ()).throw(http(url, 404)))
        st = robots.state(self.dir)
        self.assertEqual(st["status"], 404)
        part = ai_ready.robots_part(self.config, self.dir)
        self.assertTrue(part["missing"])
        self.assertEqual(part["status"], 404)
        self.assertTrue(audit_ai_ready.robots_of(self.dir)["missing"], "the second road agrees")
        # A state written before (the code only in the error's text) still reads the same.
        (self.dir / robots.STATE).write_text(json.dumps({"ok": False, "error": "HTTPError: HTTP Error 404: Not Found"}))
        self.assertTrue(ai_ready.robots_part(self.config, self.dir)["missing"])
        self.assertTrue(audit_ai_ready.robots_of(self.dir)["missing"])
        # 429 and an unreachable host are not "missing".
        robots.refresh(self.config, self.dir, NOW.replace(hour=12), lambda url: (_ for _ in ()).throw(http(url, 429)))
        self.assertFalse(ai_ready.robots_part(self.config, self.dir)["missing"])
        robots.refresh(self.config, self.dir, NOW.replace(hour=14), lambda url: (_ for _ in ()).throw(bad_cert("x")))
        self.assertIsNone(robots.state(self.dir)["status"])
        self.assertFalse(ai_ready.robots_part(self.config, self.dir)["missing"])
        self.assertFalse(audit_ai_ready.robots_of(self.dir)["missing"])

    def test_a_copy_that_cannot_be_kept_is_a_failure_not_a_raise_nor_a_next_host(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return b"User-agent: *\n"

        (self.dir / robots.TEXT).mkdir()            # writing robots.txt fails
        st = robots.refresh(self.config, self.dir, NOW, fetch)
        self.assertFalse(st["ok"])
        self.assertIn("could not be kept", st["error"])
        self.assertEqual(len(calls), 1, "a disk problem is not another host's to solve")
        self.assertTrue((self.dir / robots.STATE).exists(), "tried_at kept: the hour's limit holds")

    def test_every_host_unreachable_names_each_once(self):
        def fetch(url):
            raise urllib.error.URLError(socket.timeout("timed out"))

        st = robots.refresh(self.config, self.dir, NOW, fetch)
        self.assertFalse(st["ok"])
        self.assertEqual(st["error"], "https://www.example.com/robots.txt: it did not answer in time; "
                                      "https://example.com/robots.txt: it did not answer in time")


class Sitemap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.config = {"site": {"hosts": ["example.com", "www.example.com"]}, "report": {"timezone": "UTC"}}

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_guessed_sitemap_falls_back_to_the_bare_host_and_page_reads_follow_it(self):
        calls = []

        def fetch(url):
            calls.append(url)
            if "://www." in url:
                raise bad_cert("www.example.com")
            return URLSET

        st = sitemap.refresh(self.config, self.dir, NOW, fetch)
        self.assertTrue(st["ok"], st)
        self.assertEqual(calls, ["https://www.example.com/sitemap.xml", "https://example.com/sitemap.xml"])
        self.assertEqual(st["urls"], ["https://example.com/sitemap.xml"])
        self.assertEqual(st["paths"], 2)
        self.assertIn("certificate failed the check", st["file_errors"][0])
        self.assertEqual(sitemap.home_of(self.config, self.dir), "example.com",
                         "page dates read the pages from the host that answered")
        self.assertEqual(sitemap.home_of(self.config, None), "www.example.com")

    def test_robots_named_bare_sitemap_is_read_and_no_second_bare_fetch(self):
        calls = []

        def fetch(url):
            calls.append(url)
            if "://www." in url:
                raise bad_cert("www.example.com")
            return URLSET

        robots_text = "User-agent: *\nSitemap: https://example.com/sitemap.xml\n"
        got = sitemap.collect(self.config, robots_text, fetch)
        self.assertEqual(got["sources"], ["https://example.com/sitemap.xml"])
        self.assertEqual(calls.count("https://example.com/sitemap.xml"), 1, "each address once")

    def test_a_web_page_at_sitemap_xml_is_said_plainly_once(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return HOME

        st = sitemap.refresh(self.config, self.dir, NOW, fetch)
        self.assertFalse(st["ok"])
        self.assertEqual(st["error"], "https://www.example.com/sitemap.xml answers with a web page, "
                                      "not a sitemap: the site has no sitemap there")
        self.assertEqual(calls, ["https://www.example.com/sitemap.xml"], "an answer: no other host tried")
        self.assertNotIn("DOCTYPE", st["error"])

    def test_web_page_shapes_and_the_xml_refusal_kept(self):
        page = sitemap.NotASitemap
        for body in (HOME, b"  \n<HTML lang=en><body></body></HTML>", b"\xef\xbb\xbf<!DOCTYPE html>\n<html>",
                     b'<?xml version="1.0"?>\n<!-- x -->\n<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0//EN"><html>'):
            with self.assertRaises(page, msg=body[:30]):
                sitemap.read_entries(body, "https://www.example.com/sitemap.xml")
        with self.assertRaisesRegex(ValueError, "DOCTYPE or ENTITY, refused") as got:
            sitemap.read_entries(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><urlset>&a;</urlset>', "u")
        self.assertNotIsInstance(got.exception, page)
        # A sitemap that merely mentions html further in is still a sitemap.
        kind, locs = sitemap.read_body(b'<urlset><url><loc>https://example.com/html</loc></url></urlset>', "u")
        self.assertEqual((kind, locs), ("urlset", ["https://example.com/html"]))

    def test_the_page_host_moves_only_when_www_cannot_be_reached(self):
        # www works; robots.txt names a sitemap on the bare host: pages still read from www.
        def fetch(url):
            return URLSET if url.endswith("sitemap_index.xml") else HOME
        robots_text = "Sitemap: https://example.com/sitemap_index.xml\n"
        got = sitemap.collect(self.config, robots_text, fetch)
        self.assertEqual(got["sources"], ["https://example.com/sitemap_index.xml"])
        self.assertEqual(got["home"], "www.example.com")

    def test_a_named_sitemap_on_an_unreachable_www_is_read_from_the_bare_host(self):
        calls = []

        def fetch(url):
            calls.append(url)
            if "://www." in url:
                raise bad_cert("www.example.com")
            if url == "https://example.com/sitemap-index.xml":
                return URLSET
            raise http(url, 404)

        got = sitemap.collect(self.config, "Sitemap: https://www.example.com/sitemap-index.xml\n", fetch)
        self.assertEqual(got["sources"], ["https://example.com/sitemap-index.xml"])
        self.assertEqual(calls.count("https://www.example.com/sitemap-index.xml"), 1)
        self.assertNotIn("https://www.example.com/sitemap.xml", calls, "www found unreachable once: not asked again")
        self.assertEqual(got["home"], "example.com")

    def test_a_bad_gzip_is_the_sites_answer_not_an_unreachable_host(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return b"\x1f\x8bxxxx"

        st = sitemap.refresh(self.config, self.dir, NOW, fetch)
        self.assertEqual(calls, ["https://www.example.com/sitemap.xml"])
        self.assertTrue(st["error"].startswith("https://www.example.com/sitemap.xml: could not be read ("), st["error"])
        self.assertNotIn("connection", st["error"])
        self.assertIsNotNone(gzip)

    def test_the_web_page_check_is_linear_and_stops_at_its_own_comment(self):
        many = b"<!-- generated -->" * 5000 + b"<urlset><url><loc>https://example.com/</loc></url></urlset>"
        start = time.monotonic()
        self.assertIsNone(sitemap._HTML.match(many))
        self.assertLess(time.monotonic() - start, 1.0, "no catastrophic backtracking on site-sent bytes")
        some = b"<!-- generated -->" * 30 + b"<urlset><url><loc>https://example.com/</loc></url></urlset>"
        self.assertEqual(sitemap.read_body(some, "u"), ("urlset", ["https://example.com/"]))
        later = b"<!-- gen --><urlset><url><loc>https://example.com/a</loc></url><!-- end --><html></urlset>"
        self.assertEqual(sitemap.read_body(later, "u"), ("urlset", ["https://example.com/a"]))

    def test_errors_are_not_wrapped_twice(self):
        def fetch(url):
            raise http(url, 404)

        st = sitemap.refresh(self.config, self.dir, NOW, fetch)
        self.assertEqual(st["error"], "https://www.example.com/sitemap.xml: it answered HTTP 404")
        self.assertEqual(st["error"].count("sitemap.xml"), 1)
        json.dumps(st)


if __name__ == "__main__":
    unittest.main()
