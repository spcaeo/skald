"""How long each step of one site's live run took (SKALD-80).

`live` runs every site in turn every SKALD_LIVE_MINUTES (2). On 1 Dec 2026 a
round of 23 sites took 12 minutes, and live.log said nothing about where the
time went. Each site's run now ends with one line there:

    live time <site>: 14.2 s; snapshot 8.5, save 0.1, after 0.4
    (alerts 0.2, page dates 0.1), redraw 5.3 (insights 1.2, todos 0.6, overview 0.4)

`snapshot` is today's log read (live.build), `save` the snapshot and requests
feed written, `after` the checks that ride on the run (after_live below; its
parts of 0.05 s or more, slowest first), `redraw` the dashboard (cmd_dashboard;
its three slowest data files, each summed over the site and its page groups, which
are drawn with it). Wall-clock seconds. Never fails the run.
"""
from __future__ import annotations

import time
from collections import Counter
from contextlib import contextmanager, nullcontext

SHOWN = 0.05                # a part under this is left out of the line
TOP_FILES = 3

_files: Counter | None = None


@contextmanager
def files_timed():
    """While open, data_files.write adds each file's build time here."""
    global _files
    _files = Counter()
    try:
        yield _files
    finally:
        _files = None


def file_took(name: str, seconds: float) -> None:
    if _files is not None:
        _files[name] += seconds


class Steps:
    """Seconds per named step, and per part of a step."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.began = clock()
        self.took: dict[str, float] = {}
        self.parts: dict[str, Counter] = {}

    @contextmanager
    def step(self, name: str):
        start = self.clock()
        try:
            yield
        finally:
            self.took[name] = self.took.get(name, 0.0) + self.clock() - start

    @contextmanager
    def part(self, step: str, name: str):
        start = self.clock()
        try:
            yield
        finally:
            self.parts.setdefault(step, Counter())[name] += self.clock() - start

    def line(self, site: str) -> str:
        total = self.clock() - self.began
        bits = []
        for name, seconds in self.took.items():
            parts = sorted(((n, s) for n, s in (self.parts.get(name) or {}).items()
                            if s >= SHOWN), key=lambda kv: -kv[1])
            if name == "redraw":
                parts = parts[:TOP_FILES]
            more = f" ({', '.join(f'{n} {s:.1f}' for n, s in parts)})" if parts else ""
            bits.append(f"{name} {seconds:.1f}{more}")
        return f"live time {site}: {total:.1f} s; " + ", ".join(bits)


def after_live(ctx, snap: dict, feed, steps: Steps | None = None) -> None:
    """The cheap checks that ride on every live run: markers (config and
    website version) and alerts. A failure here never fails the live run.
    `steps` (live_steps.Steps): each part's seconds, for the "live time" line."""
    from . import live, markers, runs
    from .cli import _favicons

    def part(name: str):
        return steps.part("after", name) if steps is not None else nullcontext()
    with part("markers"):
        try:
            markers.note_config(ctx.config_path, ctx.live_dir)
            markers.refresh_version(ctx.config, ctx.live_dir)
        except Exception as why:        # noqa: BLE001 - bookkeeping only
            ctx.err(f"markers: {why}")
    with part("robots"):
        try:
            from . import robots        # the site's robots.txt, at most hourly
            robots.refresh(ctx.config, ctx.live_dir)
        except Exception as why:        # noqa: BLE001
            ctx.err(f"robots: {why}")
    try:
        from . import page_dates, sitemap   # the site's sitemaps, at most hourly
        with part("sitemap"):
            sitemap.refresh(ctx.config, ctx.live_dir)
        with part("page dates"):
            page_dates.live_step(ctx)       # SKALD-64: pages' own dates; never raises
    except Exception as why:            # noqa: BLE001
        ctx.err(f"sitemap: {why}")
    with part("favicons"):
        _favicons(ctx, snap, limit=10)
    from .conversions import jobs       # leads into conversions, outgoing webhooks
    with part("conversions jobs"):
        jobs.live(ctx)
    from . import setup_live            # 2.43: a set-up's invites once data came; never fails
    with part("set-up"):
        setup_live.run(ctx)
    if ctx.waiting:                     # no line yet: nothing to alert on
        return
    try:
        from . import alerts
        with part("alerts"), live.site_lock(ctx.live_dir, ctx.site, "alerts"):  # #50
            code = alerts.run(ctx, snap, feed.signals())
        runs.record(ctx.live_dir, "alerts", code)
    except ImportError:
        pass
    except Exception as why:            # noqa: BLE001
        ctx.err(f"alerts: {type(why).__name__}: {why}")
        runs.record(ctx.live_dir, "alerts", 1)
