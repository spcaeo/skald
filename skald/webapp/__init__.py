"""The dashboard web app: copied beside the static pages on every run.

The app is static files - one HTML shell, a stylesheet and ES modules - that
read the JSON the data layer writes beside each page. Nothing is built and
nothing is fetched from outside: the files in this folder are the app.

Layout in dashboard.out, when `dashboard.app` is on:

    _app/app.css, _app/js/...      shared by every site (no site is named _app)
    <site>/index.html              the app's shell
    <site>/classic.html            the static page, for a browser without script;
                                   the shell sends such a browser there itself

Every file is written atomically, and a file left in _app/ by an older
version is removed, so a reader never gets a mix of two versions' modules.

Every address of the code carries that file's own version (`?v=<hash>`): the
shell's links, the modulepreload lines and every import inside the modules, so a
browser may keep the code for a year (DEPLOY.md, Cache-Control) and a changed
file is a new address. Until SKALD-102 one version, a hash of every file, stood
on all of them, so a release that changed one file made every browser download
all ~350 again (17 s from India on 11 Dec 2026). Now (`versions()`):

  a stylesheet   a hash of its bytes
  a module       a hash of its bytes and of the versions of the modules it
                 imports statically: those versions are written into it, so they
                 are part of what it is. A change gives the file a new version,
                 and so every module that imports it, up to main.js; the others
                 keep their addresses
  a cycle        modules that import each other statically share one version: a
                 hash of all their bytes and of the versions of what they import
                 from outside it
  import("...")  a screen opened on demand is looked up in MODULE_VERSIONS, a
                 small module install() writes and main.js imports first, rather
                 than written into the module that opens it. The setup screens
                 open one another, and with their versions written in, 104
                 modules were one cycle above most of the app: a one-file change
                 moved about 200 of the 318 modules' addresses; looked up, about
                 13 (the median). A change to such a screen moves it, the table
                 and main.js (whose version covers the table's)
  FORMAT         how a module is rewritten (the import forms below) is in every
                 module's version and the table's: a change to it is a new
                 address for each

install() writes the files in the order they import each other (a module after
the modules it imports, the table after the screens it names, main.js last,
then the shells): a browser loading the page meanwhile never meets a new
address whose file still holds the old text, which it would keep for a year.

A file whose bytes did not change is not written again (the live run installs
the app every few minutes), and each has a gzip copy beside it for nginx
(gzip_static). The versions and the files' text are worked out once per process.

A new version rewrites every site's shell in the same step (#38, 2.46.6):
the live run installs the app at each site's turn, and on 12 Nov a site's
shell still named the old version 90 seconds after its code was replaced,
so a browser opening it then ran its kept copy of the old code. `_app/VERSION`
holds the version the shells name; when it differs, every `<site>/index.html`
that is an app shell (it loads `../_app/`) is written again.
"""
from __future__ import annotations

import hashlib
import posixpath
import re
from functools import lru_cache
from pathlib import Path

from ..files import GZ_MIN, packed, slug, write_atomic

HERE = Path(__file__).resolve().parent
SHARED = "_app"
VERSION_FILE = "VERSION"           # in _app/: the version the shells name (#38)
# vendor/: third-party code, copied as shipped (vendor/spcaeo-ui/VERSION.md says what and why).
ASSETS = ("app.css", "features.css", "compare.css", "screens.css", "nav.css", "drawer.css", "css", "js", "vendor")
CLASSIC = "classic.html"
# The versions of the modules opened with import("..."), written by install() into
# _app/js/ and imported by main.js before anything else (its first line, added at install),
# so it is there whenever main.js is: the CSP allows no inline script, so no import map.
# Each import("./x.js") in an installed module asks it for x.js's version. A page without
# it would ask for "x.js?v=" (nginx: no-cache, never kept as a version), a second copy of
# a module main.js also imports: that is why main.js imports it, rather than the shell.
MODULE_VERSIONS = "js/module-versions.js"
ENTRY = "js/main.js"
TABLE = "SKALD_MODULE_VERSIONS"
FORMAT = b"2"          # how modules are rewritten (versioned(), _table, the table import)


def _assets() -> list[Path]:
    found = []
    for name in ASSETS:
        path = HERE / name
        found += sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
    return [p for p in found if p.suffix in (".css", ".js")]


@lru_cache(maxsize=1)
def _version() -> str:
    """The app's version: a hash of its files (and the shell). Any change to the
    code is a new version, in a checkout as in a release, so a browser that kept
    the code never pairs a new page with an old stylesheet or script."""
    digest = hashlib.sha256()
    for path in [*_assets(), HERE / "index.html"]:
        digest.update(str(path.relative_to(HERE)).encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()[:12]


# A module's relative imports, as the app writes them: a static import or export
# (the statement's line starts with import, export or the "}" of a long list, or with
# that list's last names: "  a, b } from ..."; SKALD-102) and import("..."). Only "./"
# and "../" addresses of .js files.
_IMPORTS = (
    re.compile(r"""^(\s*(?:import|export|\}|[\w$][\w$\s,]*\})[^\n;]*?\bfrom\s*["'])(\.{1,2}/[^"'?]+\.js)(["'])""",
               re.M),
    re.compile(r"""^(\s*import\s*["'])(\.{1,2}/[^"'?]+\.js)(["'])""", re.M),
    re.compile(r"""(\bimport\(\s*["'])(\.{1,2}/[^"'?]+\.js)(["']\s*\))"""),
)


def _dep(rel: str, spec: str) -> str:
    """The path under the app ("js/ui.js") of `spec` imported by the module at `rel`."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(rel), spec))


def versioned(code: str, rel: str, versions: dict[str, str]) -> str:
    """The module at `rel` with `?v=<that file's version>` on every static relative
    import, and every import("./x.js") asking MODULE_VERSIONS for x.js's, so the whole
    module graph is fetched at its versions' addresses (one copy of each module per
    page). An import of a file that is not in the app is left as it is
    (tests/test_webapp.py holds every import to an installed file)."""
    def static(m):
        v = versions.get(_dep(rel, m.group(2)))
        return f"{m.group(1)}{m.group(2)}?v={v}{m.group(3)}" if v else m.group(0)

    def dynamic(m):
        dep = _dep(rel, m.group(2))
        if dep not in versions:
            return m.group(0)
        q = m.group(1)[-1]
        return (f'{m.group(1)}{m.group(2)}?v={q} + ((globalThis.{TABLE} || {{}})["{dep}"] || "")'
                f'{m.group(3).lstrip(chr(34) + chr(39))}')
    for rx in _IMPORTS[:2]:
        code = rx.sub(static, code)
    return _IMPORTS[2].sub(dynamic, code)


def _graph() -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """(static, opened): every module's relative static imports, and the modules it
    opens with import("..."), as paths under the app, each once; only files that are
    in the app."""
    static, opened = {}, {}
    for path in _assets():
        if path.suffix != ".js":
            continue
        rel = path.relative_to(HERE).as_posix()
        code = path.read_text(encoding="utf-8")
        for graph, rxs in ((static, _IMPORTS[:2]), (opened, _IMPORTS[2:])):
            deps = []
            for rx in rxs:
                for m in rx.finditer(code):
                    dep = _dep(rel, m.group(2))
                    if dep not in deps:
                        deps.append(dep)
            graph[rel] = deps
    for graph in (static, opened):
        for rel, deps in graph.items():
            graph[rel] = [d for d in deps if d in static]
    return static, opened


def _cycles(graph: dict[str, list[str]]) -> list[list[str]]:
    """The graph's strongly connected parts (Tarjan), each part after every part it
    imports: a module alone, or modules that import each other."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on: set[str] = set()
    out: list[list[str]] = []
    for root in sorted(graph):
        if root in index:
            continue
        work = [(root, iter(graph[root]))]
        index[root] = low[root] = len(index)
        stack.append(root)
        on.add(root)
        while work:
            node, deps = work[-1]
            for dep in deps:
                if dep not in index:
                    index[dep] = low[dep] = len(index)
                    stack.append(dep)
                    on.add(dep)
                    work.append((dep, iter(graph[dep])))
                    break
                if dep in on:
                    low[node] = min(low[node], index[dep])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[node])
                if low[node] == index[node]:
                    part = []
                    while True:
                        member = stack.pop()
                        on.discard(member)
                        part.append(member)
                        if member == node:
                            break
                    out.append(sorted(part))
    return out


@lru_cache(maxsize=1)
def versions() -> dict[str, str]:
    """Each file's own version (module doc): {"js/ui.js": "<12 hex>", "app.css": ...}."""
    out: dict[str, str] = {}
    for path in _assets():
        if path.suffix == ".css":
            rel = path.relative_to(HERE).as_posix()
            out[rel] = hashlib.sha256(rel.encode() + b"\0" + path.read_bytes()).hexdigest()[:12]
    graph, opened = _graph()
    for part in _cycles(graph):          # what a part imports is versioned before it
        inside = set(part)
        digest = hashlib.sha256(FORMAT + b"\0")
        for rel in part:
            digest.update(rel.encode() + b"\0" + (HERE / rel).read_bytes() + b"\0")
        for dep in sorted({d for rel in part for d in graph[rel] if d not in inside}):
            digest.update(b"dep\0" + dep.encode() + b"\0" + out[dep].encode() + b"\0")
        v = digest.hexdigest()[:12]
        for rel in part:
            out[rel] = v
    table = _table({d: out[d] for deps in opened.values() for d in deps})
    out[MODULE_VERSIONS] = hashlib.sha256(FORMAT + b"\0" + table.encode()).hexdigest()[:12]
    # main.js imports the table first (_texts): its version covers the table's. Nothing
    # imports main.js (tests/test_webapp.py), so no other module carries its version.
    if ENTRY in out:
        out[ENTRY] = hashlib.sha256(f"{out[ENTRY]}\0{out[MODULE_VERSIONS]}".encode()).hexdigest()[:12]
    return out


def _table(found: dict[str, str]) -> str:
    """MODULE_VERSIONS's text: the version of each module opened with import("...")."""
    import json
    return ("// Skald: the version of each module the app opens with import(\"...\")"
            " (webapp/__init__.py, SKALD-102).\n"
            f"globalThis.{TABLE} = {json.dumps(dict(sorted(found.items())), indent=0)};\n")


@lru_cache(maxsize=1)
def _texts() -> dict[str, str]:
    """Each file as installed, in the order install() writes them (module doc): the
    stylesheets, every module after the modules it imports, MODULE_VERSIONS, main.js
    (with the table's import first)."""
    vs = versions()
    graph, opened = _graph()
    css, mods = {}, {}
    for path in _assets():
        rel = path.relative_to(HERE).as_posix()
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".js":
            mods[rel] = versioned(text, rel, vs)
        else:
            css[rel] = text
    out = dict(css)
    for part in _cycles(graph):
        out.update((rel, mods.pop(rel)) for rel in part if rel != ENTRY)
    out.update((rel, text) for rel, text in mods.items() if rel != ENTRY)
    out[MODULE_VERSIONS] = _table({d: vs[d] for deps in opened.values() for d in deps})
    if ENTRY in mods:
        out[ENTRY] = (f'import "./{posixpath.basename(MODULE_VERSIONS)}?v={vs[MODULE_VERSIONS]}";'
                      f"  // SKALD-102: the versions of the screens opened on demand\n" + mods[ENTRY])
    return out


@lru_cache(maxsize=1)
def static_graph(entry: str = "js/main.js") -> tuple[str, ...]:
    """Every module main.js loads before it runs (its static imports, and theirs),
    nearest first, as paths under the app ("js/ui.js"). The shell asks for all of
    them at once (modulepreload), rather than one level of imports at a time: seven
    levels deep, each a round trip on a slow line. import("...") is left out: those
    load when their screen opens."""
    seen, queue = [entry], [entry]
    while queue:
        rel = queue.pop(0)
        code = (HERE / rel).read_text(encoding="utf-8")
        for rx in _IMPORTS[:2]:
            for m in rx.finditer(code):
                dep = (HERE / rel).parent.joinpath(m.group(2)).resolve().relative_to(HERE.resolve()).as_posix()
                if dep not in seen and (HERE / dep).is_file():
                    seen.append(dep)
                    queue.append(dep)
    return tuple(seen[1:])


def _preloads(shell: str, vs: dict[str, str]) -> str:
    """The shell with a modulepreload line for each module of main.js's graph, the
    table main.js imports first among them."""
    tag = '<script type="module" src="../_app/js/main.js'
    links = "".join(f'<link rel="modulepreload" href="../_app/{rel}?v={vs[rel]}">\n'
                    for rel in (MODULE_VERSIONS, *static_graph()) if rel in vs)
    return shell.replace(tag, links + tag, 1) if tag in shell else shell


def shell_text() -> str:
    """The site shell (index.html) with each file's version on its address."""
    vs = versions()
    shell = (HERE / "index.html").read_text(encoding="utf-8")
    shell = re.sub(r'((?:href|src)="\.\./_app/([^"?]+\.(?:css|js)))"',
                   lambda m: f'{m.group(1)}?v={vs.get(m.group(2)) or _version()}"', shell)
    return _preloads(shell, vs)


def _write(dest: Path, text: str) -> None:
    """Write the file and its gzip copy, unless it already holds these bytes."""
    try:
        same = dest.read_bytes() == text.encode("utf-8")
    except OSError:
        same = False
    if same and (packed(dest).exists() or len(text.encode("utf-8")) < GZ_MIN):
        return
    write_atomic(dest, text, pack=True)


def _in_flight(path: Path) -> bool:
    """A temp file write_atomic is writing (.<name>.<random>.tmp)."""
    return path.name.startswith(".") and path.name.endswith(".tmp")


def _stale(path: Path, minutes: int = 60) -> bool:
    import time
    try:
        return time.time() - path.stat().st_mtime > minutes * 60
    except FileNotFoundError:
        return False


def installed(out) -> bool:
    """True when `out`'s _app holds this code's files (its VERSION names this version).
    A page made outside the app shells (the All sites page, site_picker.py) names
    `?v=` addresses only then: right after an upgrade, until the first live run installs
    the app, the files there are the old ones, and a browser would keep the old text at
    the new address for a year (SKALD-112)."""
    try:
        return (Path(out) / SHARED / VERSION_FILE).read_text(encoding="utf-8").strip() == _version()
    except (OSError, TypeError):
        return False


def install(out: Path, sites: list[str]) -> list[Path]:
    """Copy the app into `out` and write each site's shell. Paths written."""
    out = Path(out)
    written = []
    shared = out / SHARED
    keep = set()
    v = _version()
    for rel, text in _texts().items():
        dest = shared / rel
        _write(dest, text)
        keep.update((dest, packed(dest)))
        written.append(dest)
    keep.add(shared / VERSION_FILE)
    if shared.is_dir():
        for old in shared.rglob("*"):
            # Another run may be writing beside us (the live run every few minutes, a
            # site's daily run): its temp file is not ours to delete until it is
            # stale (2026-10-22: a deleted temp file failed one site's morning run).
            if not old.is_file() or old in keep or (_in_flight(old) and not _stale(old)):
                continue
            try:
                old.unlink()
            except FileNotFoundError:
                pass
    shell = shell_text()
    pages = {out / slug(site) / "index.html" for site in sites}
    marker = shared / VERSION_FILE
    try:
        named = marker.read_text(encoding="utf-8").strip()
    except OSError:
        named = ""
    if named != v:
        # A new version: every site's shell names it now, not at its own turn (#38).
        pages |= set(_shells(out))
    for page in sorted(pages):
        _write(page, shell)
        written.append(page)
    _write(marker, v + "\n")
    return written


def _shells(out: Path) -> list[Path]:
    """Every <site>/index.html under `out` that is an app shell (it loads ../_app/)."""
    found = []
    for page in Path(out).glob("*/index.html"):
        if page.parent.name == SHARED:
            continue
        try:
            if '"../_app/' in page.read_text(encoding="utf-8", errors="replace"):
                found.append(page)
        except OSError:
            continue
    return found
