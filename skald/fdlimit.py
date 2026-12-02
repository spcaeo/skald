"""The helpers' open-file limit (SKALD-87).

A process starts with the soft limit its parent gave it: 1,024 in the Docker
image, though the hard limit there is 524,288. Each request the helper is
answering holds its socket and, for an ingest post, the files of whatever it
has open, so a burst of posts queued behind a slow disk filled the 1,024 on
production (1 Dec 2026: "Too many open files" for 3-5 s; 83 and 115 posts
failed, and two dashboard requests). The helpers raise the soft limit to the
hard one, at most TARGET, before they serve. Never lowered; a refusal is not
fatal (the helper still runs, with the limit it had).
"""
from __future__ import annotations

TARGET = 65536


def raise_nofile(target: int = TARGET) -> int:
    """Raise the soft RLIMIT_NOFILE toward `target`; the soft limit now in force."""
    try:
        import resource
    except ImportError:                  # not a Unix: nothing to raise
        return 0
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    want = target if hard == resource.RLIM_INFINITY else min(target, hard)
    if soft == resource.RLIM_INFINITY or soft >= want:
        return soft                      # already enough: never lowered
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (want, hard))
    except (ValueError, OSError):
        return soft
    return want
