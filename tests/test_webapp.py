"""The web app's files: what install() writes, and what the app may not do.

The app runs behind a Content-Security-Policy that allows script, styles and
fetches from the same origin only. These tests keep it that way: no inline
script, no address outside the page's own folder, no font, and nothing in
the app that could carry a visitor's address or user agent.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skald import webapp  # noqa: E402
from support import Sandbox  # noqa: E402
from test_views import KEYS, VIEWS, mixed_day  # noqa: E402

APP = Path(webapp.__file__).resolve().parent


def sources():
    return [p for p in APP.rglob("*") if p.suffix in (".js", ".css", ".html")]


class Install(unittest.TestCase):
    def test_shared_files_and_one_shell_per_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            written = webapp.install(out, ["example.com", "other site"])
            self.assertTrue((out / "_app" / "app.css").is_file())
            self.assertTrue((out / "_app" / "js" / "main.js").is_file())
            self.assertTrue((out / "_app" / "js" / "tabs" / "overview.js").is_file())
            for name in ("example.com", "other-site"):
                shell = (out / name / "index.html").read_text()
                self.assertIn('src="../_app/js/main.js?v=', shell)
            self.assertFalse(any(p.suffix == ".py" for p in written))

    def test_the_shell_asks_for_this_release_s_assets(self):
        # Each at its own version (SKALD-102), not one version for every file.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            webapp.install(out, ["example.com"])
            shell = (out / "example.com" / "index.html").read_text()
            vs = webapp.versions()
            for asset in ("app.css", "features.css", "js/main.js"):
                self.assertIn(f"../_app/{asset}?v={vs[asset]}", shell)
            self.assertNotEqual(vs["app.css"], vs["features.css"])
            self.assertEqual(re.findall(r'_app/[^"?]+(?:"|\?v=")', shell), [])   # none unversioned

    def test_a_file_left_by_an_older_version_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            stale = out / "_app" / "js" / "gone.js"
            stale.parent.mkdir(parents=True)
            stale.write_text("old")
            webapp.install(out, ["example.com"])
            self.assertFalse(stale.exists())

    def test_vendored_components_ship_with_every_file_they_import(self):
        # spcaeo/ui (vendor/spcaeo-ui/VERSION.md): upstream's core files were .mjs, which
        # install() would not copy; every import in the installed app must find its file.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            webapp.install(out, ["example.com"])
            app = out / "_app"
            for rel in ("vendor/spcaeo-ui/folder-tabs/vanilla/folder-tabs.js", "vendor/spcaeo-ui/data-grid/vanilla/data-grid.js",
                        "vendor/spcaeo-ui/data-grid/core/url-state.js", "vendor/spcaeo-ui/spcaeo-ui-skald.css", "js/grid.js", "js/foldertabs.js"):
                self.assertTrue((app / rel).is_file(), rel)
            shell = (out / "example.com" / "index.html").read_text()
            for css in ("folder-tabs/folder-tabs.css", "data-grid/data-grid.css", "spcaeo-ui-skald.css"):
                self.assertIn(f'href="../_app/vendor/spcaeo-ui/{css}?v=', shell)
            for js in app.rglob("*.js"):
                # Static imports (a statement's line starts with import, export or the "}" of a long list) and import("…").
                code = js.read_text()
                specs = re.findall(r"""^\s*(?:import|export|\}|[\w$][\w$\s,]*\})[^\n;]*?\bfrom\s*["'](\.{1,2}/[^"']+)["']""", code, re.M)
                specs += re.findall(r"""^\s*import\s*["'](\.{1,2}/[^"']+)["']""", code, re.M)
                specs += re.findall(r"""\bimport\(\s*["'](\.{1,2}/[^"']+)["']\s*[)+]""", code)
                for spec in specs:
                    self.assertTrue((js.parent / spec.split("?", 1)[0]).resolve().is_file(), f"{js.relative_to(app)} imports {spec}, which is not installed")
            self.assertFalse(list(app.rglob("*.mjs")))

    def test_every_import_carries_the_version(self):
        # The code is kept a year by the browser (DEPLOY.md): an import without the
        # version would be a second copy of the module, or an old one after a release.
        # Each import carries the version of the file it names (SKALD-102).
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            webapp.install(out, ["example.com"])
            vs = webapp.versions()
            seen = opened = 0
            looked_up = set()
            for js in (out / "_app").rglob("*.js"):
                code = js.read_text()
                rel = js.relative_to(out / "_app").as_posix()
                for spec in import_specs(code):
                    seen += 1
                    path, _, v = spec.partition("?v=")
                    dep = os.path.normpath(os.path.join(os.path.dirname(rel), path))
                    self.assertEqual(v, vs[dep], f"{rel} imports {spec}")
                # import("..."): its version from the table main.js imports first.
                self.assertEqual(re.findall(r"""\bimport\(\s*["']\.{1,2}/[^"']+["']\s*\)""", code), [], rel)
                for path, dep in re.findall(r"""\bimport\(\s*["'](\.{1,2}/[^"'?]+)\?v=["'] \+ """
                                            r"""\(\(globalThis\.SKALD_MODULE_VERSIONS \|\| \{\}\)\["([^"]+)"\] \|\| ""\)\s*\)""", code):
                    opened += 1
                    self.assertEqual(os.path.normpath(os.path.join(os.path.dirname(rel), path)), dep)
                    looked_up.add(dep)
            self.assertGreater(seen, 500)
            self.assertGreater(opened, 50)
            # No relative import left without a version, in any form of the statement
            # (a long list's last line "  a, b } from ..." was missed before SKALD-102).
            for js in (out / "_app").rglob("*.js"):
                for line in js.read_text().splitlines():
                    if re.search(r"""\bfrom\s*["']\.{1,2}/[^"'?]+\.js["']""", line) \
                            and not line.lstrip().startswith(("//", "*", "/*")):
                        self.fail(f"{js.name}: {line.strip()}")
            table = (out / "_app" / webapp.MODULE_VERSIONS).read_text()
            listed = json.loads(table.split("= ", 1)[1].rstrip().rstrip(";"))
            self.assertEqual(listed, {d: vs[d] for d in listed})
            self.assertEqual(set(listed), looked_up, "every screen opened on demand is in the table")
            # main.js imports it first, at its version: there whenever main.js is.
            first = (out / "_app" / "js" / "main.js").read_text().splitlines()[0]
            self.assertTrue(first.startswith(f'import "./module-versions.js?v={vs[webapp.MODULE_VERSIONS]}";'), first)
            # Nothing imports main.js: its version covers the table, no module carries it.
            self.assertFalse([m for m, deps in webapp._graph()[0].items() if webapp.ENTRY in deps])
            # The sources themselves stay plain: node and the JS tests import them as they are.
            self.assertNotIn("?v=", (APP / "js" / "main.js").read_text())

    def test_the_version_follows_the_code(self):
        # The app's version (the shells' marker, #38): any file changed is a new one.
        webapp._version.cache_clear()
        try:
            first = webapp._version()
            self.assertRegex(first, r"^[0-9a-f]{12}$")
            from unittest import mock
            real = Path.read_bytes
            changed = lambda p: real(p) + (b"//x" if p.name == "main.js" else b"")  # noqa: E731
            webapp._version.cache_clear()
            with mock.patch.object(Path, "read_bytes", changed):
                self.assertNotEqual(webapp._version(), first)
        finally:
            webapp._version.cache_clear()

    def test_the_shell_preloads_main_js_whole_graph(self):
        # One round of requests for the code instead of one per level of imports (seven).
        from unittest import mock
        graph = webapp.static_graph()
        self.assertGreater(len(graph), 150)
        self.assertIn("js/data.js", graph)
        self.assertIn("js/lazy.js", graph)
        self.assertNotIn("js/main.js", graph)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            webapp.install(out, ["example.com"])
            shell = (out / "example.com" / "index.html").read_text()
            found = re.findall(r'<link rel="modulepreload" href="\.\./_app/([^"?]+)\?v=([0-9a-f]{12})">', shell)
            links = [rel for rel, _ in found]
            self.assertEqual(links, [webapp.MODULE_VERSIONS, *graph])
            self.assertEqual(dict(found), {rel: webapp.versions()[rel] for rel in links})
            self.assertLess(shell.index("modulepreload"), shell.index('<script type="module"'))
            # Closed: every static import of a preloaded module is preloaded too.
            have = set(links) | {"js/main.js"}
            for rel in have:
                code = (out / "_app" / rel).read_text()
                for spec in [p.split("?", 1)[0] for p in import_specs(code)]:
                    dep = os.path.normpath(os.path.join(os.path.dirname(rel), spec))
                    self.assertIn(dep, have, f"{rel} imports {spec}, not preloaded")

    def test_written_in_the_order_they_import_each_other(self):
        # A module after the modules it imports, the table after every screen it names,
        # main.js last: a page loading meanwhile never meets a new address whose file
        # still holds the old text (it would keep that for a year).
        order = list(webapp._texts())
        at = {rel: i for i, rel in enumerate(order)}
        static, opened = webapp._graph()
        cycles = {m for part in webapp._cycles(static) if len(part) > 1 for m in part}
        for mod, deps in static.items():
            for dep in deps:
                if not (mod in cycles and dep in cycles):
                    self.assertLess(at[dep], at[mod], f"{mod} written before {dep}")
        for dep in {d for deps in opened.values() for d in deps}:
            self.assertLess(at[dep], at[webapp.MODULE_VERSIONS])
        self.assertEqual(order[-2:], [webapp.MODULE_VERSIONS, webapp.ENTRY])
        self.assertTrue(all(r.endswith(".css") for r in order[:sum(r.endswith(".css") for r in order)]))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            written = webapp.install(out, ["example.com"])
            rels = [p.relative_to(out / "_app").as_posix() for p in written if (out / "_app") in p.parents]
            self.assertEqual(rels, order)
            self.assertEqual(written[-1], out / "example.com" / "index.html")

    def test_an_unchanged_file_is_not_written_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            webapp.install(out, ["example.com"])
            main = out / "_app" / "js" / "main.js"
            self.assertTrue((out / "_app" / "js" / "main.js.gz").is_file())
            inode = main.stat().st_ino
            webapp.install(out, ["example.com"])
            self.assertEqual(main.stat().st_ino, inode, "rewritten though nothing changed")
            self.assertTrue((out / "_app" / "js" / "main.js.gz").is_file(), "the copy was removed")

    def test_without_script_the_shell_sends_the_reader_to_the_static_page(self):
        shell = (APP / "index.html").read_text()
        self.assertRegex(shell, r'<noscript><meta http-equiv="refresh" content="0;url=classic.html"></noscript>')


def import_specs(code: str) -> list[str]:
    """A module's static relative imports (a statement's line starts with import, export
    or the "}" of a long list)."""
    specs = re.findall(r"""^\s*(?:import|export|\}|[\w$][\w$\s,]*\})[^\n;]*?\bfrom\s*["'](\.{1,2}/[^"']+)["']""", code, re.M)
    specs += re.findall(r"""^\s*import\s*["'](\.{1,2}/[^"']+)["']""", code, re.M)
    return specs


def addresses(out: Path) -> set[str]:
    """Every address of the code an installed app names: the shell's links and
    modulepreload lines, every static import in its modules, and the table's
    versions for import("...")."""
    shell = (out / "example.com" / "index.html").read_text()
    found = {m for m in re.findall(r'"\.\./_app/([^"]+\?v=[0-9a-f]+)"', shell)}
    for js in (out / "_app").rglob("*.js"):
        rel = js.relative_to(out / "_app").as_posix()
        for spec in import_specs(js.read_text()):
            path, _, v = spec.partition("?v=")
            found.add(f"{os.path.normpath(os.path.join(os.path.dirname(rel), path))}?v={v}")
    table = (out / "_app" / webapp.MODULE_VERSIONS).read_text()
    found |= {f"{d}?v={v}" for d, v in json.loads(table.split("= ", 1)[1].rstrip().rstrip(";")).items()}
    return found


class FileVersions(unittest.TestCase):
    """SKALD-102: a release changes the addresses of the files it changed and of the
    modules that import them, and no other."""

    def tearDown(self):
        clear()

    def build(self, changed: str | None = None) -> tuple[dict, set]:
        """(versions, addresses) of an install where `changed` has one more line."""
        from unittest import mock
        real_bytes, real_text = Path.read_bytes, Path.read_text

        def extra(p):
            return p.resolve() == (APP / changed).resolve() if changed else False

        def read_bytes(p):
            return real_bytes(p) + (b"\n/* changed */\n" if extra(p) else b"")

        def read_text(p, *a, **kw):
            return real_text(p, *a, **kw) + ("\n/* changed */\n" if extra(p) else "")
        clear()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(Path, "read_bytes", read_bytes), \
                mock.patch.object(Path, "read_text", read_text):
            out = Path(tmp)
            webapp.install(out, ["example.com"])
            got = (dict(webapp.versions()), addresses(out))
        clear()
        return got

    @staticmethod
    def with_table(before: dict, after: dict) -> set[str]:
        """main.js when the table moved (its version covers the table's)."""
        return {webapp.ENTRY} if before[webapp.MODULE_VERSIONS] != after[webapp.MODULE_VERSIONS] else set()

    def importers(self, rel: str) -> set[str]:
        """`rel` and every module that imports it statically, directly or not."""
        graph = webapp._graph()[0]
        found, todo = {rel}, [rel]
        while todo:
            dep = todo.pop()
            for mod, deps in graph.items():
                if dep in deps and mod not in found:
                    found.add(mod)
                    todo.append(mod)
        return found

    def test_one_module_changed(self):
        graph = webapp._graph()[0]
        cycles = {m for part in webapp._cycles(graph) if len(part) > 1 for m in part}
        # A tab module outside any cycle, that some other module imports.
        rel = next(m for m in sorted(graph) if m.startswith("js/tabs/") and m not in cycles
                   and any(m in deps for deps in graph.values()))
        before, seen_before = self.build()
        after, seen_after = self.build(rel)
        moved = {f for f in before if before[f] != after[f]} - {webapp.MODULE_VERSIONS}
        self.assertEqual(moved, self.importers(rel) | self.with_table(before, after))
        self.assertLess(len(moved), len(before) / 2)
        # The two installs' address lists: the new addresses are the moved files' (those
        # the shell or a module names), and every other address is the same.
        named = {a.split("?", 1)[0] for a in seen_after}
        self.assertEqual({a.split("?", 1)[0] for a in seen_after - seen_before}, moved & named)
        self.assertEqual({a for a in seen_before if a.split("?", 1)[0] not in moved},
                         {a for a in seen_after if a.split("?", 1)[0] not in moved})

    def test_a_stylesheet_changed(self):
        before, seen_before = self.build()
        after, seen_after = self.build("css/todos.css")
        self.assertEqual({f for f in before if before[f] != after[f]}, {"css/todos.css"})
        self.assertEqual(seen_after - seen_before, {f"css/todos.css?v={after['css/todos.css']}"})

    def test_a_cycle_shares_one_version(self):
        graph = webapp._graph()[0]
        part = max(webapp._cycles(graph), key=len)
        self.assertGreater(len(part), 1)
        vs = webapp.versions()
        self.assertEqual(len({vs[m] for m in part}), 1)
        before, _ = self.build()
        after, _ = self.build(part[0])
        moved = {f for f in before if before[f] != after[f]} - {webapp.MODULE_VERSIONS}
        self.assertTrue(set(part) <= moved)
        self.assertEqual(moved, set().union(*(self.importers(m) for m in part)) | self.with_table(before, after))

    def test_a_screen_opened_on_demand_changed(self):
        # A module only ever opened with import("..."): its own address and the table move,
        # not the modules that open it (SKALD-102: the setup screens open one another).
        static, opened = webapp._graph()
        rel = next(d for d in sorted({d for deps in opened.values() for d in deps})
                   if not any(d in deps for deps in static.values()))
        before, seen_before = self.build()
        after, seen_after = self.build(rel)
        self.assertEqual({f for f in before if before[f] != after[f]},
                         {rel, webapp.MODULE_VERSIONS, webapp.ENTRY})
        self.assertEqual({a.split("?", 1)[0] for a in seen_after - seen_before},
                         {rel, webapp.MODULE_VERSIONS, webapp.ENTRY})

    def test_a_typical_change_moves_a_handful(self):
        # The median module: how many addresses a change to it alone moves (13 on 11 Dec 2026).
        import statistics
        sizes = [len(self.importers(m)) for m in webapp._graph()[0]]
        self.assertLess(statistics.median(sizes), 30)

    def test_cycles_are_found(self):
        graph = {"a": ["b"], "b": ["c"], "c": ["a", "d"], "d": [], "e": ["d"]}
        parts = webapp._cycles(graph)
        self.assertEqual(sorted(map(tuple, parts)), [("a", "b", "c"), ("d",), ("e",)])
        self.assertLess(parts.index(["d"]), parts.index(["a", "b", "c"]))     # what it imports first


def clear():
    for fn in (webapp._version, webapp.versions, webapp._texts, webapp.static_graph):
        fn.cache_clear()


class SameOriginOnly(unittest.TestCase):
    def test_no_inline_script_and_no_outside_address(self):
        for path in sources():
            text = path.read_text()
            if path.suffix == ".html":
                for tag in re.findall(r"<script[^>]*>", text):
                    self.assertIn("src=", tag, f"inline script in {path.name}")
                self.assertNotRegex(text, r"(?:src|href)=\"https?://", path.name)
            self.assertNotRegex(text, r"@import|url\(\s*['\"]?https?:", path.name)
            self.assertNotIn("fonts.googleapis", text, path.name)

    def test_fetches_stay_beside_the_page(self):
        for path in APP.rglob("*.js"):
            for call in re.findall(r"fetch\(([^,)]+)", path.read_text()):
                self.assertNotRegex(call, r"https?:|//", f"{path.name}: {call}")

    def test_robots_and_referrer_metas(self):
        shell = (APP / "index.html").read_text()
        self.assertIn('content="noindex, nofollow, noarchive"', shell)
        self.assertIn('name="referrer" content="no-referrer"', shell)


class Rendered(unittest.TestCase):
    """`dashboard.app: true`: the shell at the site's address, the static
    page beside it, and the figures as data/app.json for the site and each view."""

    def setUp(self):
        self.box = Sandbox(views=VIEWS)
        text = self.box.config.read_text().replace("  app: false\n", "  app: true\n")
        self.box.config.write_text(text)
        self.box.log(mixed_day())
        code, _, err = self.box.run("--today", "2026-10-07", "collect")
        self.assertEqual(code, 0, err)
        code, _, err = self.box.run("--today", "2026-10-07", "dashboard")
        self.assertEqual(code, 0, err)
        self.site = self.box.root / "www" / "example.com"

    def tearDown(self):
        self.box.close()

    def data(self, *view):
        return json.loads(self.site.joinpath(*view, "data", "app.json").read_text())

    def test_shell_static_page_and_shared_files(self):
        self.assertIn("../_app/js/main.js", (self.site / "index.html").read_text())
        self.assertIn("<h1>", (self.site / "classic.html").read_text())
        self.assertTrue((self.site.parent / "_app" / "js" / "main.js").is_file())

    def test_a_verified_day_carries_its_figures(self):
        day = next(d for d in self.data()["days"] if d["day"] == "2026-10-06")
        self.assertEqual(day["state"], "ok")
        self.assertEqual(sum(day["hits"].values()), day["requests"])
        self.assertEqual(day["readers"], sum(day["by"]["country"].values()))
        for key in KEYS:
            self.assertEqual(self.data(key)["site"], "example.com")

    def test_each_journey_step_carries_its_offset(self):
        # `at` comes from the journey store (visits.py): seconds since the
        # visit's first request, bucketed, one per trail step. A stored day's
        # visits are in data/journeys/<day>.json (SKALD-99).
        from skald import journey_files
        journeys = journey_files.read(self.site / "data")
        self.assertTrue(journeys)
        for j in journeys:
            at = [step["at"] for step in j["trail"]]
            self.assertTrue(all(isinstance(a, int) for a in at), j)
            self.assertEqual(at[0], 0, j)
            self.assertEqual(at, sorted(at), j)
            self.assertLessEqual(at[-1], j["seconds"], j)  # buckets round down

    def test_no_address_or_user_agent_in_the_data(self):
        for view in ((), *[(k,) for k in KEYS]):
            text = self.site.joinpath(*view, "data", "app.json").read_text()
            self.assertNotRegex(text, r"203\.0\.113|198\.51\.100|Mozilla|curl/")



class AppByDefault(unittest.TestCase):
    """A config without dashboard.app gets the web app (2.2.2): installs made
    from an older config.example.yml have no such key."""

    def test_no_key_means_the_app(self):
        box = Sandbox()
        try:
            box.config.write_text(box.config.read_text().replace("  app: false\n", ""))
            box.log(mixed_day())
            self.assertEqual(box.run("--today", "2026-10-07", "collect")[0], 0)
            code, _, err = box.run("--today", "2026-10-07", "dashboard")
            self.assertEqual(code, 0, err)
            site = box.root / "www" / "example.com"
            self.assertTrue((site / "classic.html").exists(), "the plain page moves beside the app")
            self.assertTrue((site / "data" / "app.json").exists())
        finally:
            box.close()

if __name__ == "__main__":
    unittest.main()
