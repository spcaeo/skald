"""Microsoft Clarity: Clarity's own sessions, users, scrolling and click signals (rage,
dead, quick-back clicks...) for the last 24 hours, asked once a day and kept day by day
(SKALD-71, docs/TOOLS.md).

Microsoft documents the Data Export API
(https://learn.microsoft.com/clarity/setup-and-installation/clarity-data-export-api):

  GET https://www.clarity.ms/export-data/api/v1/project-live-insights
      ?numOfDays=1[&dimension1=URL]       Authorization: Bearer <the project's token>

  totals    no dimension: the project's own figures
  pages     dimension1=URL      each page Clarity saw, with its own figures
  devices   dimension1=Device
  channels  dimension1=Channel

Clarity answers a list of blocks, {"metricName", "information": [{...}]}. Microsoft shows
one block's fields only (Traffic: totalSessionCount, totalBotSessionCount,
distantUserCount, PagesPerSessionPercentage), so figures are read by names.py's one rule
(every number in an entry is a figure; its row is the dimension's field), never by a
field name Skald guessed; recount.py reads them again by the same rule, its own code.

Clarity's limits shape the sync: numOfDays is 1 to 3 (no older history: a day not asked
is never fetched later), 10 questions per project per day, 1,000 rows per answer with no
next page (flag "top_rows"). So Clarity is asked once a day (`every_hours`), four
questions, each tried once (no retry spends the day's questions), and the sync keeps a
count of the day's questions (sync.budget).

The answer's window is "the last 24 hours" before Skald asked, in UTC (Microsoft's words).
Each answer is kept under its UTC day (`period`), so one a day stays, a newer one of the
same day replaces it, and the page drawer reads the days back (clarity_page.py).

The key: a Clarity Data Export token (a JWT), made by a project admin in Clarity >
Settings > Data Export > Generate new API token; one token is one project, and it can
only read that project's figures. Option: the project's ID (from the tracking code,
clarity.ms/tag/<id>), only for the "Open in Clarity" links.

Heatmaps and recordings are not in the API: Skald links out to Clarity for them.
"""
from __future__ import annotations

import math
import re
import urllib.parse
import urllib.request
from datetime import timedelta, timezone

from ..search import http
from .base import Adapter, Answer, BadKey, Figure, Option, Unreachable, plain_key_words, \
    pointer
from .names import CLARITY_DAILY, CLARITY_DAYS, CLARITY_EVERY_HOURS, CLARITY_HEADLINE, \
    CLARITY_LABELS, CLARITY_METRIC_WORDS, CLARITY_REPORTS, CLARITY_ROWS, CLARITY_SEP, NONE_DIM

API = "https://www.clarity.ms"
PATH = "/export-data/api/v1/project-live-insights"
SITE = "https://clarity.microsoft.com"
TOKEN = re.compile(r"[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")
PROJECT = r"[a-z0-9]{6,20}"
NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
STAMP = "%Y-%m-%d %H:%M UTC"


def number(raw):
    """A Clarity value as a number (Clarity sends counts as text: "9554"), or None
    when it is not one."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        if not math.isfinite(raw):
            return None
        return int(raw) if raw.is_integer() and abs(raw) < 2 ** 53 else raw
    if isinstance(raw, str) and NUMBER.fullmatch(raw.strip()):
        text = raw.strip()
        return int(text) if "." not in text else float(text)
    return None


def row_of(entry: dict, dim: str | None, alone: bool):
    """(the entry's row, the field it was read from): names.py's rule."""
    if dim and dim in entry and entry[dim] is not None:
        got = str(entry[dim])
        return (got if got else NONE_DIM), dim
    for name in sorted(entry):
        value = entry[name]
        if isinstance(value, str) and number(value) is None:
            return (value if value else NONE_DIM), name
    return (None if alone else NONE_DIM), None


def _order(metric: str, field: str) -> tuple:
    """A block's fields in the order shown: names.py's labelled ones first, then by name."""
    known = list(CLARITY_LABELS)
    name = f"{metric}{CLARITY_SEP}{field}"
    return (known.index(name), "") if name in known else (len(known), field)


def label(name: str) -> str:
    """A figure's label: names.py's, else from Clarity's own names ("Rage clicks:
    sessions with metric percentage")."""
    if name in CLARITY_LABELS:
        return CLARITY_LABELS[name]
    metric, _, field = name.partition(CLARITY_SEP)
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", field).lower().strip()
    return f"{CLARITY_METRIC_WORDS.get(metric, metric)}: {words}"


def project_link(project: str | None, page: str = "dashboard") -> str | None:
    """Clarity's own page for the project (its dashboard, its heatmaps, its recordings),
    or None without the project's ID. Clarity has no documented address for one page's
    heatmap: the heatmaps page opens on the project, where the page is picked."""
    if not project or not re.fullmatch(PROJECT, str(project)):
        return None
    return f"{SITE}/projects/view/{project}/{page}"


class Clarity(Adapter):
    id = "clarity"
    name = "Microsoft Clarity"
    key_words = "a Clarity Data Export token"
    permission = ("a Data Export token: it reads this one project's figures and nothing else. "
                  "Only a project admin can make one")
    make_key = ("Clarity > the project > Settings > Data Export > Generate new API token "
                "(https://clarity.microsoft.com, project admins only)")
    env_names = ("CLARITY_API_TOKEN", "CLARITY_TOKEN", "CLARITY_EXPORT_TOKEN")
    find_more = ("The project's ID is in the site's Clarity tracking code "
                 "(clarity.ms/tag/<id>, or the last argument of the snippet): not secret.")
    options = {
        "project": Option("Project ID", PROJECT,
                          "The project's ID: Clarity > Settings > Overview, or the end of "
                          "clarity.ms/tag/<id> in the site's tracking code. Only for the "
                          "\"Open in Clarity\" links.", required=False,
                          env=("CLARITY_PROJECT_ID", "NEXT_PUBLIC_CLARITY_PROJECT_ID"),
                          example="abcd1234ef")}
    key_most = 4096
    latest_only = False                 # every day kept: Clarity cannot give it again
    every_hours = CLARITY_EVERY_HOURS
    daily_calls = CLARITY_DAILY
    calls_per_sync = len(CLARITY_REPORTS)
    notes = ("These are Clarity's own counts, from its script in visitors' browsers (in the "
             "EEA, the UK and Switzerland only where the visitor allowed it), over the 24 "
             "hours before Skald asked, in UTC. Clarity filters bots its own way. They are "
             "shown apart and never added to Skald's.",
             "Clarity's API gives only the last few days, so Skald asks once a day and keeps "
             "each day. A day Skald could not ask stays empty, never 0. Clarity allows 10 "
             "questions a day per project; Skald uses 4.",
             "Heatmaps and recordings stay in Clarity: its API gives neither. Each page's "
             "drawer (Traffic > Pages) links to the project's heatmaps.")

    def __init__(self, api: str = API) -> None:
        self.api = api.rstrip("/")

    def check_key(self, text: str) -> dict:
        got = plain_key_words(text, self.key_most)
        if got.lower().startswith("bearer "):
            got = got[7:].strip()
        if not TOKEN.fullmatch(got):
            raise BadKey("That is not a Clarity Data Export token: three parts joined by "
                         "dots, with no spaces. A project admin makes one in Clarity > "
                         "Settings > Data Export > Generate new API token.")
        return {"who": f"a Clarity token ending ...{got[-4:]}"}

    def _get(self, params: list, key: str, opener, sleep) -> dict:
        request = urllib.request.Request(
            f"{self.api}{PATH}?{urllib.parse.urlencode(params)}", method="GET",
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"})
        try:
            # Tried once: Clarity counts every question against the day's 10.
            return http.call(request, opener, sleep, hide=(key,), retries=0)
        except http.Failed as why:
            raise Unreachable(_words(why), why.code) from None

    def fetch(self, key, options, now, opener=None, sleep=None) -> list[Answer]:
        if key.lower().startswith("bearer "):
            key = key[7:].strip()
        asked = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
        start = (asked - timedelta(days=CLARITY_DAYS)).strftime(STAMP)
        end = asked.strftime(STAMP)
        out = []
        for report, dim in CLARITY_REPORTS.items():
            params = [("numOfDays", str(CLARITY_DAYS))] + ([("dimension1", dim)] if dim else [])
            got = self._get(params, key, opener, sleep)
            blocks = got.get("d") if set(got) == {"d"} else None
            if not isinstance(blocks, list) or not all(
                    isinstance(b, dict) and isinstance(b.get("information"), list) for b in blocks):
                raise Unreachable("Clarity's answer was not in the shape its documentation "
                                  "gives (a list of metrics). The API may have changed; Skald "
                                  "keeps the days it has.", 200)
            full = any(len(b["information"]) >= CLARITY_ROWS for b in blocks)
            out.append(Answer(report=report, period=asked.date().isoformat(), start=start,
                              end=end, request={"path": PATH, **dict(params)},
                              body={"metrics": blocks}, flags={"top_rows": full},
                              note="the 24 hours before Skald asked, UTC, Clarity's own count"))
        return out

    def figures(self, answer: Answer) -> list[Figure]:
        dim = CLARITY_REPORTS.get(answer.report)
        out = []
        for b, block in enumerate(answer.body.get("metrics") or []):
            metric = str(block.get("metricName") or "")
            info = block.get("information") or []
            for i, entry in enumerate(info):
                if not isinstance(entry, dict):
                    continue
                row, row_field = row_of(entry, dim, len(info) == 1)
                for field in sorted(entry, key=lambda k: _order(metric, k)):
                    if field == row_field:
                        continue
                    value = number(entry[field])
                    if value is None:
                        continue
                    name = f"{metric}{CLARITY_SEP}{field}"
                    out.append(Figure(
                        name=name, value=value, label=label(name), dim=row,
                        rank=None if row is None else i,
                        src=pointer("metrics", b, "information", i, field),
                        dim_src=pointer("metrics", b, "information", i, row_field)
                        if row_field and row != NONE_DIM else None))
        return out

    def headline(self, figures: list[Figure]) -> list[Figure]:
        by = {f.name: f for f in figures if f.dim is None}
        picked = [by[n] for n in CLARITY_HEADLINE if n in by]
        return picked or [f for f in figures if f.dim is None][:3]

    def suggest(self, found: dict | None) -> dict:
        tags = ((found or {}).get("tags") or {}).get("clarity") or []
        return {"project": tags[0]} if tags else {}


def _words(why: http.Failed) -> str:
    detail = f" (Clarity said: {why.detail})" if why.detail else ""
    if why.code == 401:
        return ("Clarity refused the token: it is missing, wrong or expired (a token stops "
                "when its maker leaves the project). A project admin makes a new one in "
                "Clarity > Settings > Data Export." + detail)
    if why.code == 403:
        return "Clarity does not allow this token to read the project's figures." + detail
    if why.code == 400:
        return "Clarity refused the question as asked." + detail
    if why.code == 429:
        return ("Clarity's limit of 10 questions a day for this project is reached (another "
                "tool may use the project's questions too). Skald asks again tomorrow; the "
                "days it has stay." + detail)
    if why.code == 0:
        return f"Could not reach Clarity: {why}"
    return f"Clarity answered {why.code}." + detail


ADAPTER = Clarity()
