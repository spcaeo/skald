"""The MCP tool for the figures from the user's own tools: your_tools.

It reads the members' view behind the dashboard's "From your tools" card
(yourtools/api.view: no key, no robot address, no error text; with every table's
rows, which the card's own answer leaves out, SKALD-114), for any token that may
read the site. Every figure is labelled with the tool it came from: these are
the tool's own counts, never Skald's, and never added to Skald's figures. A
figure the tool did not give is null, never 0; a tool whose recheck failed
(yourtools/recount.py) shows none.
"""
from __future__ import annotations

from .tools import SITE_ARG, schema, tool


def _number(v) -> str:
    if v is None:
        return "not given"
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}"


def _said(f: dict) -> str:
    """A figure as the screen says it: a share as a percent, seconds as minutes (SKALD-55)."""
    if f.get("unit") and f.get("value") is not None:
        from ..yourtools.api import shown
        return shown(f["value"], f["unit"])
    return _number(f.get("value"))


@tool("your_tools", "Figures from the user's own tools (Google Analytics...)",
      "The figures Skald keeps from the site's own marketing tools, connected with the "
      "user's own keys (Google Analytics 4: sessions, users, new users, engaged sessions, "
      "engagement rate, average session, views, key events and the sessions with one, over "
      "the tool's own last 28 days and the 28 days before; its top landing pages, sources, "
      "channels, devices, countries and events, key events first; Vercel Web Analytics: "
      "visitors, page views, top pages, referrers, countries; Calendly: bookings, upcoming, "
      "canceled, canceled in the last 7 days, no-shows; Resend: contacts, segments, email delivery states; Microsoft "
      "Clarity: its own sessions, users, pages per session and click signals for the last 24 "
      "hours, by page, device and channel), and Search "
      "Console's and Bing's sync state (their figures: search_performance). Each tool with its "
      "state (answering, last try failed, stopped answering), when it last answered, and what "
      "the tool said about its own answer (sampled, thresholded). These are the tool's counts, "
      "never Skald's: never add them to Skald's figures or present them as Skald's.",
      schema({"site": SITE_ARG}))
def your_tools(ctx, args):
    from ..yourtools.api import view
    site = ctx.site(args.get("site"))
    folder = ctx.history_path.parent if ctx.history_path is not None else ctx.live_dir
    got = view(ctx.config_for(site), folder, site, admin=False)
    got["search"] = _search(ctx, site)
    search = [f"- {e['name']}: {e['state']}"
              + (f", last answer {e['last_answer']}" if e.get("last_answer") else "")
              + (f". Why: {e['reason']}. What to do: {e['what_to_do']}" if e.get("stopped") else "")
              + f". Its figures: search_performance{'' if e['engine'] == 'google' else ' (engine bing)'}."
              for e in got["search"] if e["state"] != "not connected"]
    if not got["tools"] and search:
        return "\n".join([f"{site}: search engines' own figures (not Skald's):", *search]), got
    if not got["tools"]:
        return (f"{site}: no tool of the user's own is connected (Settings > Leads & tools > "
                "Connect a tool)."), got
    out = [f"{site}: figures from the user's own tools. They are each tool's own counts, "
           "not Skald's (Skald's own: Counted from: your server log); never add them to "
           "Skald's figures."]
    for t in got["tools"]:
        line = f"- {t['name']}: {t['words']}, last answer {t['ago']}. {t['counted_from']}."
        if t.get("withheld"):
            out.append(line + " " + t["withheld"])
            continue
        period = t.get("period") or {}
        if period.get("start"):
            line += f" Its period: {period['start']} to {period['end']}"
            line += f" ({period['note']})." if period.get("note") else "."
        out.append(line)
        for name, rep in t["reports"].items():
            figs = rep["figures"]
            totals = [f for f in figs if f["dim"] is None]
            rows = [f for f in figs if f["dim"] is not None]
            title = rep.get("title") or name
            if rep.get("start") and rep.get("start") != period.get("start"):
                title += f" ({rep['start']} to {rep['end']})"
            if totals:
                out.append(f"  {title}: " + ", ".join(f"{f['label']} {_said(f)}" for f in totals))
            seen: dict = {}
            for f in rows:
                seen.setdefault(f["dim"], []).append(f"{f['label']} {_said(f)}")
            for dim, vals in list(seen.items())[:10]:
                out.append(f"    {dim}: {', '.join(vals)}")
            if rep.get("flags"):
                out.append(f"  {name}, as the tool said: {'; '.join(rep['flags'])}.")
    return "\n".join(out + search), got


def _search(ctx, site: str) -> list[dict]:
    """Search Console's and Bing's sync state (2.48), as search_performance gives it."""
    from .tools_search import ENGINES, engine_state
    path = ctx.history_path
    if path is None or not path.exists():
        return []
    from ..store import History
    try:
        with History.reader(path) as h:
            return [engine_state(ctx, site, e, h.db) for e in ENGINES]
    except Exception:                       # noqa: BLE001 - a label, never a stop
        return []
