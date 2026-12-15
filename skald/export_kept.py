"""The CSV exports kept between live runs while history is unchanged (SKALD-103).

A page's exports (dashboard.EXPORTS: daily.csv, the 30-day tables, the visit
files) are made from stored days only, the same all day; a live run every few
minutes made them all again, about a tenth of a redraw. They are made again
only when something they are made from has changed:

  the code      a hash of every module of the package (a release, a fix)
  the history   history.sqlite as a file: SQLite's change counter (the file
                header's bytes 24-27, moved by every write in the rollback
                journal mode the history uses), its inode, size and time. Any
                write moves it: a day collected, a recount, a day withheld, a
                prune, a privacy deletion, another site's day. A live run
                writes none, except page dates' checks on a site that has them
                on (`site.page_dates`): those rounds make every site's exports
                again, as before
  the page      the history key (site or view), the last day (yesterday),
                the credit line
  the files     the exports folder, and each file's size and time as made: a
                draw into another folder, or a file replaced or removed, is
                made again

The header is read with os.pread on a descriptor kept open for the life of the
process. Closing a file of the database would drop every SQLite lock this
process holds on it (SQLite's "How To Corrupt", 2.2), so no file is opened and
closed on it here, and no second SQLite connection either. The mark is taken
before the exports are made: a write that lands meanwhile moves it, so the
next run makes them again, never the other way round. When it cannot be told
(a history in memory, WAL mode, an unreadable file), every export is made as
before. today.csv and the other files made from the live snapshot are not
kept: they change every run.

What was made from which mark is kept in the site's state folder (NAME), one
entry per exports folder.
"""
from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

from .files import write_atomic

NAME = "exports-made.json"
# The header's read and write versions: 1 the rollback journal, 2 WAL (in WAL mode a write
# may not move the change counter until a checkpoint).
ROLLBACK = 1
# One descriptor per history file, opened once and never closed (module doc).
_OPEN: dict[str, int] = {}


@lru_cache(maxsize=1)
def code() -> str:
    """A hash of every module of the package."""
    here = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for path in sorted(here.rglob("*.py")):
        h.update(str(path.relative_to(here)).encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()[:16]


def _descriptor(path: str, inode: int) -> int | None:
    """This process's descriptor on the file at `path` now (its inode): opened the first
    time, and again when the file was replaced (the old one stays open: closing it could
    drop a lock an older connection holds on the old file)."""
    fd = _OPEN.get(path)
    try:
        if fd is not None and os.fstat(fd).st_ino == inode:
            return fd
        fd = os.open(path, os.O_RDONLY)
        if os.fstat(fd).st_ino != inode:      # replaced again between stat and open
            _OPEN[path] = fd
            return None
    except OSError:
        return None
    _OPEN[path] = fd
    return fd


def history_mark(path) -> list | None:
    """[change counter, inode, size, mtime_ns] of the history file, or None."""
    if not path or str(path) == ":memory:":
        return None
    path = str(Path(path).resolve())
    try:
        st = os.stat(path)
    except OSError:
        return None
    fd = _descriptor(path, st.st_ino)
    if fd is None:
        return None
    try:
        header = os.pread(fd, 100, 0)
    except OSError:
        return None
    if len(header) < 28 or not header.startswith(b"SQLite format 3\0") \
            or header[18] != ROLLBACK or header[19] != ROLLBACK:
        return None
    return [int.from_bytes(header[24:28], "big"), st.st_ino, st.st_size, st.st_mtime_ns]


def made(history, key: str, anchor, credit: str | None) -> list | None:
    """What a page's exports are made from now, or None (always make them)."""
    mark = history_mark(getattr(history, "path", None))
    return None if mark is None else [code(), *mark, key, anchor.isoformat(), credit]


def _read(state: Path) -> dict:
    try:
        got = json.loads(Path(state).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def _stats(files: list[Path]) -> dict[str, list] | None:
    """{name: [size, mtime_ns]} of the files, or None when one is missing."""
    out = {}
    for p in files:
        try:
            st = p.stat()
        except OSError:
            return None
        out[p.name] = [st.st_size, st.st_mtime_ns]
    return out


def _where(files: list[Path]) -> str:
    return str(files[0].parent.resolve()) if files else ""


def kept(state: Path | None, mark: list | None, files: list[Path]) -> bool:
    """Were these files made from this mark, in this folder, and are they as made?"""
    if state is None or mark is None or not files:
        return False
    entry = _read(state).get(_where(files))
    if not isinstance(entry, dict) or entry.get("mark") != mark:
        return False
    return entry.get("files") == _stats(files)


def save(state: Path | None, mark: list | None, files: list[Path]) -> None:
    """Note that these files were made from `mark`. A file that cannot be written is no
    error: the exports are then made again next run."""
    if state is None or mark is None or not files:
        return
    stats = _stats(files)
    if stats is None:
        return
    got = _read(state)
    got[_where(files)] = {"mark": mark, "files": stats}
    try:
        write_atomic(Path(state), json.dumps(got, sort_keys=True) + "\n")
    except OSError:
        pass
