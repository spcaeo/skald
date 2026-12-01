"""Which of a site's hosts to ask for robots.txt and /sitemap.xml, and plain
words for a fetch that failed (SKALD-85).

A site lists its hosts (`site.hosts`). The www host is asked first, as before,
then its twin without www, then the others: a site whose www name has a broken
HTTPS certificate still has its robots.txt and sitemap read from the bare name.

  ordered(hosts)     the hosts to try, in that order, each once, at most TRIES
  status_of(why)     the HTTP code of an error answer (404), kept as data
  unreachable(why)   True when the host could not be reached at all (a bad
                     certificate, no answer, a name that does not resolve): the
                     only failure another host can get round. An answer (a 404,
                     a web page) is the site's answer; its twin would give the same.
  words(why)         the failure in plain words, never a Python type name

These are for a fetch's own error; a body that cannot be read (a bad gzip)
is the caller's to word.
"""
from __future__ import annotations

import socket
import ssl
import urllib.error

TRIES = 3


def ordered(hosts) -> list[str]:
    hosts = [str(h).strip().lower() for h in (hosts or []) if str(h).strip()]
    www = [h for h in hosts if h.startswith("www.")]
    out: list[str] = []
    for h in www:
        for one in (h, h[4:]):
            if one in hosts and one not in out:
                out.append(one)
    out += [h for h in hosts if h not in out]
    return out[:TRIES]


def _cause(why: BaseException) -> BaseException:
    """The error under urllib's URLError wrapper, when there is one."""
    if isinstance(why, urllib.error.URLError) and not isinstance(why, urllib.error.HTTPError) \
            and isinstance(why.reason, BaseException):
        return why.reason
    return why


def status_of(why: BaseException) -> int | None:
    """The HTTP status of an answer that was an error (404, 410, 500), else None."""
    return why.code if isinstance(why, urllib.error.HTTPError) else None


def unreachable(why: BaseException) -> bool:
    if isinstance(why, urllib.error.HTTPError):
        return False
    cause = _cause(why)
    return isinstance(cause, (OSError, urllib.error.URLError)) and not isinstance(cause, urllib.error.HTTPError)


def words(why: BaseException) -> str:
    if isinstance(why, urllib.error.HTTPError):
        return f"it answered HTTP {why.code}"
    cause = _cause(why)
    if isinstance(cause, ssl.SSLCertVerificationError):
        detail = (getattr(cause, "verify_message", "") or "").strip().rstrip(".")
        return f"its HTTPS certificate failed the check{f' ({detail})' if detail else ''}"
    if isinstance(cause, ssl.SSLError):
        return "its HTTPS connection failed"
    if isinstance(cause, (socket.timeout, TimeoutError)):
        return "it did not answer in time"
    if isinstance(cause, socket.gaierror):
        return "its name does not resolve"
    if isinstance(cause, ConnectionRefusedError):
        return "it refused the connection"
    if isinstance(cause, urllib.error.URLError):
        return f"the connection failed ({cause.reason})" if isinstance(cause.reason, str) and cause.reason else "the connection failed"
    if isinstance(cause, OSError):
        return f"the connection failed{f' ({cause.strerror})' if cause.strerror else f' ({cause})' if str(cause) else ''}"
    text = str(cause).strip()
    return text or "the fetch failed"
