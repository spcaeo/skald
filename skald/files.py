"""Writing files other processes read while they are being written.

The dashboard is served while cron rewrites it, and the live snapshot is
rewritten every few minutes while the dashboard renderer reads it. Both are
written to a temporary file beside the target and renamed over it, so a
reader sees the old file or the new one, never half of one.

A file can have a gzip copy beside it, `<name>.gz`, that nginx sends instead
to a browser that accepts gzip (gzip_static, DEPLOY.md): the dashboard's data
files and the app's code. `write_atomic(..., pack=True)` writes it. The copy is
never older than its file: whenever a file that has one is written, by any
writer (a privacy redaction too), the old copy is removed before the file is
replaced and a new one is written after it, so a crash in between leaves no
copy at all (nginx then compresses the file itself), never a stale one.

A file whose content has not changed is not written again (SKALD-100): its
bytes, its gzip copy and its time stay, so nginx's ETag stays and a browser
asking again gets a 304. `write_json` puts `"content"`, a hash of everything
but the keys that change at every write (`generated_at`), first in the file and
compares it with the file's own first bytes; `write_changed` compares the bytes
(the CSV exports). Only for files a reader fetches: a job's state file whose
time says when it last ran keeps write_atomic.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

# The content hash at the start of a file write_json wrote.
CONTENT = re.compile(r'^\{"content":"([0-9a-f]{16})"')


def slug(site: str) -> str:
    """A directory name for a site, safe on any filesystem."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", site).strip(".-") or "site"


def own_like_folder(path: Path) -> None:
    """Give a file its folder's owner and group. For the commands an admin
    runs as root (skald user, skald token): the files they write beside the
    history must stay readable by the service user the helper runs as."""
    path = Path(path)
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return
    st = path.parent.stat()
    try:
        os.chown(path, st.st_uid, st.st_gid)
    except OSError:
        pass


# A file smaller than this gets no gzip copy: the packing costs more than it saves.
GZ_MIN = 1024
# zlib's default: about a tenth of a data file's size, at about 100 MB/s on one core.
GZ_LEVEL = 6


def packed(path: Path) -> Path:
    """The gzip copy of `path`: <name>.gz beside it."""
    path = Path(path)
    return path.with_name(path.name + ".gz")


def write_atomic(path: Path, text: str, pack: bool = False) -> None:
    """Write to a temp file beside `path`, then rename over it. With `pack`, or
    when `path` already has a gzip copy, the copy is written again too."""
    write_atomic_bytes(path, text.encode("utf-8"), pack)


def write_atomic_bytes(path: Path, data: bytes, pack: bool = False) -> None:
    """write_atomic for bytes."""
    path = Path(path)
    gz = packed(path)
    had = gz.exists()
    inode = _replace(path, data)
    if had or pack:
        _pack(gz, data, path, inode)


def _replace(path: Path, data: bytes) -> int:
    """Write `data` over `path` atomically; the new file's inode."""
    path.parent.mkdir(parents=True, exist_ok=True)
    gz = packed(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            inode = os.fstat(handle.fileno()).st_ino
        os.chmod(tmp, 0o644)
        # The old copy goes first: from here to the new copy, nginx sends the file
        # itself (compressing it), never the old copy with the new file beside it.
        try:
            gz.unlink()
        except FileNotFoundError:
            pass
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return inode


def _pack(gz: Path, data: bytes, path: Path, inode: int) -> None:
    """Write the gzip copy (none for a small file). mtime 0 in its header: the
    same bytes give the same copy. When another writer replaced `path` while
    this one packed, the copy may be of the older bytes: it is removed (the
    other writer writes its own)."""
    if len(data) < GZ_MIN:
        return
    fd, tmp = tempfile.mkstemp(dir=gz.parent, prefix=f".{gz.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(gzip.compress(data, compresslevel=GZ_LEVEL, mtime=0))
        os.chmod(tmp, 0o644)
        os.replace(tmp, gz)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    try:
        same = os.stat(path).st_ino == inode
    except FileNotFoundError:
        same = False
    if not same:
        try:
            gz.unlink()
        except FileNotFoundError:
            pass


def json_text(body: dict, volatile=("generated_at",), ascii: bool = False,
              default=None) -> tuple[str, str]:
    """(text, hash): `body` as compact JSON with `"content"` first, a hash of everything
    but its `volatile` keys (which follow it, then the rest in order). `default` as for
    json.dumps (app.json's str; a data file's none, so a value that is not JSON fails)."""
    if "content" in body:
        raise ValueError('a file\'s own "content" key would be lost: the hash goes there')
    dump = lambda v: json.dumps(v, ensure_ascii=ascii, separators=(",", ":"), default=default)  # noqa: E731
    core = {k: v for k, v in body.items() if k not in volatile}
    text = dump(core)
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]
    head = f'{{"content":"{digest}"' + "".join(f",{dump(k)}:{dump(body[k])}" for k in volatile if k in body)
    return head + ("," + text[1:] if text != "{}" else "}") + "\n", digest


def unchanged(path: Path, digest: str) -> bool:
    """`path` was written by write_json with this content hash, and has its gzip copy
    when it is big enough for one."""
    path = Path(path)
    try:
        with open(path, "rb") as handle:
            start = handle.read(40).decode("ascii", "replace")
        size = path.stat().st_size
    except OSError:
        return False
    found = CONTENT.match(start)
    if not found or found.group(1) != digest:
        return False
    return size < GZ_MIN or packed(path).exists()


def write_json(path: Path, body: dict, pack: bool = False, volatile=("generated_at",),
               ascii: bool = False, force: bool = False, default=None) -> bool:
    """Write `body` as JSON (json_text) unless the file already holds the same content;
    True when it was written. `force`: always (a file whose own time is read)."""
    text, digest = json_text(body, volatile, ascii, default)
    if not force and unchanged(path, digest):
        return False
    write_atomic(path, text, pack)
    return True


def write_changed(path: Path, text: str, pack: bool = False) -> bool:
    """write_atomic unless the file already holds these bytes; True when written."""
    path, data = Path(path), text.encode("utf-8")
    try:
        if path.stat().st_size == len(data) and path.read_bytes() == data:
            return False
    except OSError:
        pass
    write_atomic_bytes(path, data, pack)
    return True
