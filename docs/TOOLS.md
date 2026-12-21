# From your tools: figures from a person's own tools

Skald counts from the server log. A person's own tools (Google Analytics 4, and later Search
Console beyond Traffic › Search, Vercel Web Analytics, Calendly, Resend, Microsoft Clarity)
count in their own way.
The owner's decision of 2026-10-27: Skald may show those tools' numbers, read with the person's
OWN keys from the tools' free APIs, in their own area, **never mixed into the log's counts**.
No LLM call, ever. The end-user guide is [help/your-tools.md](help/your-tools.md).

## The rules

- **Apart.** Every figure from a tool is labelled with its tool ("Counted from: Google
  Analytics"), on Overview's card **From your tools**, in MCP's `your_tools` and in the API
  answers. Nothing here is added to, compared into or subtracted from a log figure.
- **Every figure reconciles, or it is withheld.** Each answer is stored exactly as it came,
  with its SHA-256. Each figure shown records where in that answer it was read (a JSON pointer,
  RFC 6901). After every sync, `recount.py` reads every figure again from the stored answer
  by its own code; a mismatch sets the tool to **Withheld** and hides its figures.
- **Unknown stays unknown.** A figure the tool did not give is NULL ("Not given"), never 0. No
  answer kept: no figure.
- **No secrets.** A key lives in the server's environment (named in the config) or in
  `secrets.json` (0600, `conversions/secrets_store.py`) as `tools/<site>/<tool>`. It is never
  shown again, logged, mailed or put in an address; the pages show only "who" (a service
  account's address, a token's last four characters).
- **No new crawling.** A suggestion (a GA4 `G-...` tag) comes only from what the site check
  already fetched (`accounts/site_setup`'s `found`).
- **Low priority.** The scheduler's `tools` job runs every 6 hours (`SKALD_TOOLS_HOURS`, `0`
  off), first at `SKALD_TOOLS_AT` (02:10), at a nice level 5 above the other jobs.

## The parts (`skald/yourtools/`)

| File | What it does |
|---|---|
| `__init__.py` | `adapters()`: every `tool_<id>.py` that exports `ADAPTER`, found by name; `get(id)`; `register`/`unregister` for tests |
| `base.py` | the adapter interface: `Adapter`, `Option`, `Answer`, `Figure`, `BadKey`, `Unreachable`, `pointer()`; `when()` (a tool's time to aware UTC) and `kept_person()` (the People rule for a name or email) |
| `names.py` | the name lists the main code and the audit share (GA4's metrics, reports, labels, flags) |
| `keys.py` | where a site's key lives: `find`, `state` (`{set, where, who, problem}`), `put`, `remove`, `in_env` |
| `conn.py` | which tools are on, per site (`<history folder>/yourtools/<site>.json`): options, who connected it, the last try and the last good answer, the error, the audit; `status()` gives the one state every screen shows |
| `store.py` | the raw answers and their figures (`<history folder>/yourtools.sqlite`, never `history.sqlite`) |
| `sync.py` | `run(job)`: ask each tool that is on, keep its answers and figures, recheck them; `connect`, `pause`; the CLI `skald tools` |
| `recount.py` | the second road: shares only `names.py` with the rest |
| `api.py` | the dashboard's routes, under `<page>/integrations/yourtools` |
| `tool_<id>.py` | one tool each: `tool_ga4.py` (Google Analytics 4), `tool_vercel.py` (Vercel Web Analytics), `tool_calendly.py` (Calendly history), `tool_resend.py` (Resend), `tool_clarity.py` (Microsoft Clarity, SKALD-71; with `clarity_page.py`, a page's Clarity days for the page drawer) |
| `tool_page.py` | SKALD-111: one tool's own page (Overview › Your tools): per-day answers for Clarity, the site's own hosts and the rows from other addresses |

`kit/agent_tools.py` is the agent's route and step text; `mcp/tools_yourtools.py` the MCP tool.

### States

| State | Pill | When |
|---|---|---|
| `off` | off | not connected, or paused (`paused_at`) |
| `no_key` | warn | on, but no key found (or the secrets file is not 0600) |
| `waiting` | info | on, never tried yet |
| `answering` | good | the last try was good and its recheck matched |
| `failing` | warn | the last try failed; the last good answer is under 26 hours old |
| `stopped` | bad | no good answer for 26 hours, or never |
| `withheld` | bad | the last recheck (`recount.py`) did not match |

A failure keeps the figures from the last good answer and mails the site's recipients once
per run of failures (`failmail`). The scheduler's sync exits 1 when a tool fails, except for a
**known** failure (SKALD-84): the tool's own refusal (a key it refused, or an HTTP error from
it), word for word, for `sync.KNOWN_AFTER_DAYS` (3) days, such as a project with the tool's
feature switched off, or a robot not given access. A failure on Skald's side (an answer it
cannot read, a secrets file others can read, no answer at all) always counts. That
one is still asked every time, still shown failing on Settings › Leads & tools, logged as
`STILL FAILING since <day> ... (known; not counted in the exit code)`, and `tools status` says
"known since". So exit 1 means something newly broke. A good answer, a different refusal, or
connecting the tool again starts the count afresh (`same_error_since` in the site's
`yourtools/<site>.json`). A sync asked for one tool (`tools sync <tool>`) always exits 1 on a
failure.

## The routes

Dashboard (sessions, `yourtools/api.py`; the nginx helper's `integrations/...` location covers them):

| Route | Who | What |
|---|---|---|
| `GET <page>/integrations/yourtools/figures` | any member | the tools that are on, their state and headline figures; each table without its rows, with `rows`, its count of figures (Clarity's Pages: about 37 per page; `other.rows` counts addresses) (`api.light`, SKALD-114); no key, no "who", no error |
| `GET <page>/integrations/yourtools` | owner, admin, install admin | every tool Skald knows: state, where its key lives and "who", options, what key it needs and which permission, suggestions; tables without rows, as above |
| `POST .../yourtools/key` `{site, tool, key, options, replace}` | admins | keep a pasted key (never replaces one unless `replace: true`) and switch it on; audit `tools.key` |
| `POST .../yourtools/set` `{site, tool, options}` | admins | change its options, switch it on; audit `tools.set` |
| `POST .../yourtools/pause` | admins | stop asking; the key and figures stay; audit `tools.pause` |
| `POST .../yourtools/remove` | admins | remove its key (not one in the environment) and pause; the figures stay; audit `tools.remove` |
| `POST .../yourtools/sync` | admins | ask now, at most once in 10 minutes (429); audit `tools.sync` |

The two screen answers leave out each table's rows (SKALD-114). Clarity's Pages alone made the
card's answer 3.5 MB on one site, and nginx compresses no helper answer (BREACH). The card shows
only the headline. The rows are read by the tool's own page (`integrations/yourtools/tool`) and
by `api.view()` (mails, alerts, MCP), which are unchanged. The page also keeps the card's last
answer for each site address (`ov-tools.js`). A period click draws it at once, and it is asked
again quietly once it is older than `KEEP_MS` (60 s). A POST from Settings › Leads & tools
forgets it.

The agent's route: `POST /traffic-kit/<code>/toolkey?tool=<id>[&<option>=<value>][&replace=1][&key=search]`,
the key on stdin, only for a line with the `connect-tools` job made by an install admin (checked
again at the upload), its own rate limit, one audit row `tools.key` without the key
([INGEST.md](INGEST.md), "The agent line"). nginx: the kit's POST location takes
`(report|hooksecret|searchkey|toolkey)` (DEPLOY.md; `docker/nginx.conf` has it).

MCP: `your_tools` (read-only; any token that may read the site).

## The CLI

```
skald --site <site> tools status                 # every tool: state, options, where its key lives
skald --site <site> tools sync [<tool>]          # ask now (the scheduler's job, without --site: every site)
skald --site <site> tools audit [<tool>]         # recheck every stored figure; exit 1 on a mismatch
skald --site <site> tools connect <tool> --option name=value [--key-stdin] [--replace]
skald --site <site> tools pause <tool>
```

## A key in the server's environment

```yaml
your_tools:
  example.com/ga4: SKALD_GA4_KEY_EXAMPLE        # flat: "<site>/<tool>": the variable's name
# or, nested:
your_tools:
  example.com:
    ga4: {key_env: SKALD_GA4_KEY_EXAMPLE}
```

A key named this way wins over `secrets.json`, cannot be changed or removed from the pages or
the agent (409), and the pages say so.

## Google Analytics 4 (`tool_ga4.py`)

- **Key.** A service-account key file (JSON) by default: a JWT bearer signed by `search/rsa.py`
  through `search/google.Client` with the scope `analytics.readonly`. It may be the install's
  Search Console key (option `key=search`; nothing copied, `keys.find` reads it where Search
  Console keeps it). Or an OAuth `authorized_user` file (client_id, client_secret,
  refresh_token): Skald trades the refresh token at `oauth2.googleapis.com/token`. "Who": the
  service account's address, or "a Google sign-in (OAuth client ...)".
- **Option.** `property`: the property ID's digits (not the `G-` measurement ID).
- **Calls.** One `POST analyticsdata.googleapis.com/v1beta/properties/<id>:runReport` per
  report (eight, every 6 hours), dates `28daysAgo` to `yesterday` (GA4's own days), except
  `previous` (`names.GA4_WINDOWS`). One dimension at most per report, so the recheck reads
  every row back:

  | Report | Dimensions | Metrics | Also |
  |---|---|---|---|
  | `totals` | none | sessions, totalUsers, newUsers, engagedSessions, engagementRate, averageSessionDuration, screenPageViews, keyEvents, sessionKeyEventRate | the one row is the total |
  | `previous` | none | the same | `56daysAgo` to `29daysAgo`: the 28 days before, for each figure's change (SKALD-55) |
  | `landing` | landingPage | sessions, keyEvents | limit 10, ordered by each metric in turn, `metricAggregations: TOTAL` |
  | `sources` | sessionSourceMedium | sessions, keyEvents | the same |
  | `channels` | sessionDefaultChannelGroup | sessions, keyEvents | the same (SKALD-55) |
  | `devices` | deviceCategory | sessions, keyEvents | the same (SKALD-55) |
  | `countries` | country | sessions, keyEvents | the same (SKALD-55) |
  | `events` | eventName | keyEvents, eventCount | the same: key events first, then the most fired (SKALD-55) |

- **The window.** The answer names the property's time zone (`metadata.timeZone`); the 28 days
  kept are worked out in it (`zoneinfo`; without tz data, UTC, and the note says so).
- **Figures.** GA4's string values as numbers. Totals come from GA4 (the no-dimension row or
  its TOTAL), never by adding rows: users are not additive. A metric GA4 did not give, or an
  answer with no rows: NULL. Headline: sessions, users, new users, engagement rate, average
  session, key events. A share (engagementRate, sessionKeyEventRate: 0.568 is 56.8%) and
  seconds (averageSessionDuration) carry their unit (`names.TOOL_UNITS`) to every screen,
  the mail and MCP, which say them the same way (`api.shown`, `ov-tools.js said`).
- **Flags.** `subjectToThresholding`, `samplingMetadatas`, `dataLossFromOtherRow`, shown in
  plain words (`names.GA4_FLAGS`).
- **Recheck.** `recount._ga4` recounts every answer whole from its headers, rows and totals
  and finds a figure changed, missing or extra, besides the pointer check every tool gets.
  "Asked" is the stored request's metrics (SKALD-55): GA4 keeps an answer a day, and one kept
  before Skald asked for more is judged by what it asked then, never withheld for the
  metrics it did not ask for; a request naming a metric outside `names.GA4_REPORTS` is a
  problem.
- **On the screen** (SKALD-55). Overview's **From your tools** (a period, and Today, where it
  says these are the tool's own days): the headline, each with its change against
  `previous` (a share's in points), and **All figures from Google Analytics**: the tool's own
  page (below, SKALD-111; a drawer until then) with the totals beside the 28 days before, then
  channels, sources, landing pages, devices, countries and events, GA4's rows in its order,
  each row's share of GA4's own total, and what GA4 said about each answer. The figures API
  (`integrations/yourtools/figures`) gives each report's `title` and its count of figures
  (`rows`), each headline figure's `unit`, and `before` / `before_period` from `previous`; the
  rows themselves, with their `unit` and `rank`, come in the tool page's answer (SKALD-114).
- **Refusals.** 403: add the robot as a Viewer, or turn on the Data API; 400/404: no such
  property (use the digits); 429: quota; a token refused: the key was deleted or the refresh
  token revoked. Never a token or secret in the words.
- **Suggestions.** The site check (`site_detect.tags_of`) reads `G-` tags and Calendly links
  from the home page it already fetched (`found.tags`); the drawer shows the `G-` id.
- **The agent.** With Skald's Search Console robot: `key=search` and the one Viewer click.
  Else a key file from the project, a JSON key in `.env`, or (with `gcloud` and a yes) a new
  service account `skald-ga4` with the Data API turned on, its key sent from a 0600 file and
  removed.

## Vercel Web Analytics (`tool_vercel.py`)

Vercel's documented Web Analytics API (public since May 2026), with a Vercel access token:

- `GET https://api.vercel.com/v1/query/web-analytics/visits/count?projectId=&teamId=&since=&until=`:
  `data.visitors`, `data.pageviews` (production only).
- `GET .../visits/aggregate?by=<requestPath|referrerHostname|country>&limit=10&...`: the top 10
  rows (`data[].key`, `visitors`, `pageviews`); the rest in Vercel's own "Others" row, kept
  as Vercel gave it (flag `others`). An empty key (no referrer) is shown as `(none)`.
- The window: the last 28 whole UTC days (`since` = today - 28, `until` = yesterday, both
  inclusive); note "Vercel's own days, UTC, production only". `latest_only`.
- Options: `project` (required; env `VERCEL_PROJECT_ID`) and `team` (`team_...`; env
  `VERCEL_TEAM_ID`, `VERCEL_ORG_ID`). Key names an agent may find: `VERCEL_TOKEN`,
  `VERCEL_ACCESS_TOKEN`, `VERCEL_API_TOKEN`.
- Vercel tokens cannot be read-only: the permission asks for one scoped to the project's team,
  with an expiry. Refusals in words: 401/403 (expired or out of scope), 402 (Web Analytics not
  on the plan), 404 (no such project), 429. An answer not in the documented shape keeps the
  last figures and says so.
- The drawer's note: Skald's own count of the site comes from Vercel's log drain (the ingest
  road every Vercel site uses); this is Vercel's own count, apart. Recounted whole by
  `recount._vercel`.

## Microsoft Clarity (`tool_clarity.py`, SKALD-71)

Optional, like every tool here. Skald counts from the server log and needs nothing from
Clarity; this shows Clarity's own figures beside Skald's, never in them.

Microsoft's Data Export API, with a project's Data Export token (a JWT a project admin makes in
Clarity › Settings › Data Export › Generate new API token; it reads that one project and
nothing else):

- `GET https://www.clarity.ms/export-data/api/v1/project-live-insights?numOfDays=1`, Bearer.
  Four questions: `totals` (no dimension), `pages` (`dimension1=URL`), `devices` (`Device`),
  `channels` (`Channel`). Each is tried once: a retry would spend the project's questions.
- **Clarity's limits shape the sync.** `numOfDays` is 1 to 3 only, so there is no history to
  fetch later: Skald asks once a day (`every_hours = 24`; the scheduler's 6-hourly sync skips it
  while its last answer is fresh, `sync.due`) and keeps every day (`latest_only = False`), one
  answer per report per UTC day (`period`; a second sync the same day replaces it). Clarity
  allows **10 questions per project per day**: the sync counts the day's questions before
  sending them (`calls_day`, `calls_used` in conn.py; `sync.budget`) and asks nothing that would
  pass 10; "Sync now" says so (429) instead of starting. 1,000 rows at most, no next page: an
  answer that full is flagged `top_rows`. A day not asked stays empty, never 0.
- **The window** is "the last 24 hours" before Skald asked, in UTC (Microsoft's words): `start`
  and `end` are those times, the note says so.
- **The figures, by one rule** (names.py), since Microsoft documents only the Traffic block's
  fields (`totalSessionCount`, `totalBotSessionCount`, `distantUserCount` as text,
  `PagesPerSessionPercentage` as a number): every number (or number's text) in an entry of a
  `{"metricName", "information": [...]}` block is a figure `<metricName>.<field>`; its row is the
  report's dimension field (`URL`, `Device`, `Channel`), else the entry's first text field by
  name that is not a number, else the block's total when the entry is its only one. A `null` is
  no figure (unknown, never 0). Labels: names.py for the documented ones, else from Clarity's own
  names ("Rage clicks: sessions with metric percentage"). The answer is kept whole under
  `metrics`. Recounted whole by `recount.clarity_rows`, its own reading of the same rule.
- **The headline**: sessions, distinct users, pages per session (the documented Traffic fields).
- **The page drawer and the page story** (Traffic › Pages: the drawer `dd=landing:` / `dd=path:`
  and the story `?page=`, which Pages by publish date opens, so a page opened from any list
  reaches it; `tabs/page-clarity.js`): `GET
  integrations/yourtools/page?tool=clarity&path=&days=` (any member; under `integrations/`, so
  no nginx change) answers `clarity_page.answer`: each UTC day of the last 14 asked or not, the
  page's rows that day (each address as Clarity gave it, with its query string), "not listed"
  for a day without it (and that the list may be cut at 1,000 rows), the closing-"/" fallback of
  search/page_panel.py, and links to the project's heatmaps, recordings and dashboard when the
  connection names the project's ID (option `project`, suggested from the site check:
  `site_detect.TAGS["clarity"]`, `clarity.ms/tag/<id>`). Hidden when Clarity was never
  connected. Its own second road: `audit_clarity_pages.py` reads the stored answers again by
  its own SQL and path parsing and compares every day and row; it runs with the recheck after
  each sync and in `skald tools audit` (`sync.recheck`), and a problem withholds Clarity.
- **Heatmaps and recordings are not in any Clarity API** and there is no embed: Skald links out.
  Clarity has no documented address for one page's heatmap, so the link opens the project's
  heatmaps page and the drawer names the page to pick.
- **Still to confirm with a real token (the spike):** whether `numOfDays=1` is a rolling 24 hours
  or a UTC day, the real `metricName` strings and fields of the other blocks, whether URL rows
  are full addresses or paths (both are read), and a per-page heatmap address. The rule above
  needs none of them; labels and the headline may change once seen.
- Consent: Clarity enforces consent signals in the EEA, the UK and Switzerland, so its counts
  there are of visitors who allowed it. The drawer's notes say so.
- **Rows from other addresses (SKALD-111, `tool_page.py`).** Clarity answers for the whole
  project, by whatever address the browser was on: `localhost`, a LAN address, preview builds,
  a tag preview or another part of the site on a host of its own (an app) send rows too. A row is
  the site's own when its address is a path or its host, without the port, is the site's name
  or one of `site.hosts`, with or without `www.` (`tool_page.own_hosts`, `is_own`; anything
  that is not an address, such as `Electron`, is another address). A page's panel shows only
  the site's own rows and counts the rest (`left_out`); the Pages report names them
  (`other_dims`) with their count, their sessions summed (`Traffic.totalSessionCount`; none
  given is None, never 0) and their hosts (`other`). Nothing is taken off Clarity's totals,
  Devices or Channels: Clarity gives no split by host. `audit_clarity_pages.py` checks the hosts,
  the left-out counts and the split by its own parsing.

## A tool's own page (SKALD-111)

Overview › **Your tools** (`#overview/tools?yt=<tool>[&yday=<day>]`, `tabs/ov-tool-page.js`,
`ov-tool-reports.js`, `css/tools-page.css`) replaced the "All figures" drawer of SKALD-55, whose
table headers scrolled out of view. `#overview/tools/<tool>` and the drawer's old `?ytool=<tool>`
open it (`routes.js`). It is an Overview tab shown in the strip only while open (`strip: false`),
with no period bar (`ranged: false`): the tool's own days apply.

- **Its answer:** `GET integrations/yourtools/tool?tool=<id>[&day=YYYY-MM-DD]` (any member, as the
  card; `tool_page.answer`): the card's view of the tool (`api.tool_view`), its `own_hosts`, and
  for a tool asked one day at a time that keeps each day (Clarity: `daily_calls`, not
  `latest_only`) the `days` kept from the first to the newest (asked or not, newest first, at
  most 60), the `day` shown (the one asked for when kept, else the newest) and `before` /
  `before_period` from the day before when it is kept (the tiles' change; none when that day
  was not asked). Clarity's `links` (dashboard, heatmaps, recordings). A tool never switched on:
  `connected: false`. Store: `store.periods`, `store.on_day`.
- **The page:** the head (name, Counted from, never added, pill, last answer, links, a switch
  between the connected tools), Clarity's day picker, six tiles (the headline plus, for
  Clarity, scroll depth and dead and rage clicks' share of sessions when given; Clarity's
  changes grey), the line on other addresses, a contents bar under the top bar (its height
  measured: two rows on a narrow window), Totals (against the days before for GA4; one card per
  kind for Clarity), then each report in `ORDER` as the standard grid (`grid.js`, `pageSize:
  50`): rows in the tool's order until sorted, the site's own addresses as paths with copy and
  open, each row's share of the tool's first total, the tool's own total under it, "Show:" chips
  on a report with more than 8 figures (Main figures, each kind, All; they set the grid's own
  `<ns>_hide`), and the other addresses folded into their own grid.
- **Nothing new is counted:** every figure is a stored answer's, already rechecked; a share is
  the only thing worked out, as before. No new audit road beyond the split above.

## Calendly history (`tool_calendly.py`)

Calendly API v2 with a personal access token (scopes `users:read`, `scheduled_events:read`;
legacy tokens have every scope):

- `GET /users/me`, then every page of `GET /scheduled_events` (`user` or, with option
  `scope=organization`, `organization`; `min_start_time` = 90 days back, `max_start_time` =
  60 ahead, `count=100`, `sort=start_time:asc`; at most 20 pages, else `incomplete`); then
  `GET /scheduled_events/<uuid>/invitees` for past active meetings (no-shows; at most 150,
  else `no_shows_partial`) and the 10 newest bookings.
- Only whitelisted fields are kept (`EVENT_KEEP`, `INVITEE_KEEP`; a cancellation keeps only
  who and when): no answers to questions, phone numbers or reasons.
- One answer `totals`, with counted figures (names.py `CALENDLY_COUNTS`): bookings, upcoming,
  past, canceled, no_shows (NULL when not every past meeting's invitees were read),
  booked_7d and booked_prev_7d (by `created_at`, days (0, 7] and (7, 14] before UTC midnight
  of the ask), canceled_7d (canceled meetings by the cancellation's own `created_at`, the same
  days as booked_7d; NULL when one does not say when; SKALD-86), and each event type's
  bookings. The headline is booked_7d, upcoming and canceled_7d: the window's `canceled` is
  150 days and read wrongly beside a 7-day count. Both 7-day counts see only meetings that
  start inside the window: a meeting booked or canceled this week that starts more than 60
  days ahead is not in them. `incomplete`: every figure NULL.
- Never a lead: the webhook adapter (`conversions/adapters/calendly.py`) stays the only road.
  `more()` says "Of these N bookings, M reached Skald by the webhook too; K did not", matched
  on the meeting's URI against the leads' `external_ref` (the invitee URI), counted twice:
  a Python prefix set here, SQL `LIKE` in `recount.webhook_match`; when they differ the
  line is withheld.

## Resend (`tool_resend.py`)

Resend's API with a full-access key (a sending-only key cannot read: refused in words);
0.6 s between calls (two a second):

- every page of `GET /contacts` (`limit=100`, `after`; at most 50 pages): contacts,
  subscribed, unsubscribed (NULL when not every page was read);
- `GET /segments` (Resend's audiences are now segments), at most 20, and each one's contacts
  (`GET /contacts?segment_id=`);
- `GET /emails?limit=100`: the newest 100 emails' `last_event` states (flag `recent_only`
  when there are more).
- Kept: ids, times, states, segment names; an address only for the 10 newest contacts and
  emails; never a name or a subject.

## Names and emails in an answer

`Adapter.scrub(answer, policy)` runs before an answer is stored. `policy` is
`sync.people_policy(job)`: `identity` (`people.policy.identity_full`, the site's
`conversions.identity`), `keep_days` (the People days) and `now`. A name or email is kept only
when `kept_person(at, policy)`: identity full and within the People days. `latest_only` tools
keep only their newest answer, so an old answer's names go at the next good sync. A tool that
stopped answering keeps its last answer, so the daily prune also sweeps the stored answers
(`yourtools/people_days.py`, from `cli_conversions.cmd_prune`): each goes through its tool's
`scrub` again with the site's People days counted back from midnight UTC. Only the names and
emails go; the figures stay, and the answer's sha256 is made again from the cut text in the
same write, so the recount still matches (no figure reads a name or an email). A site that
keeps everything (`keep_everything.Keeper`, the organisation rule deciding) loses nothing. `more(ctx)`
gives admins extra lines and the newest people (`{"lines": [...], "people": [{when, what,
state, name, email}]}`), shown in the drawer with copy icons; members never get it.
`notes` are the drawer's fixed lines about where the figures come from.

Calendly's and Resend's figures are counts of records, with no single place in the answer:
`recount.COUNTED` lists them, and their `src` may be NULL; the recount works each one out
again from the stored answer by its own reading of names.py's rules, keyed by (name, dim,
rank), so a changed, missing or extra figure withholds the tool.

## Marketing alerts and the Monday mail

`alerts_marketing.py` reads these figures for four alerts (`tool_stopped`, `leads_drop`,
`bookings_drop`, `ga4_log_gap`; docs/DATA-CONTRACT-ALERTS.md), and `mail_marketing.py` puts
each connected tool's headline figures in the optional Monday marketing mail, under
"Counted from: <tool>", after Skald's own (docs/SETTINGS.md `mail.marketing`).

## Adding a tool

One file and its tests:

1. `skald/yourtools/tool_<id>.py` with `ADAPTER = <your Adapter subclass>()`. Set `id`
   (the file's `<id>`), `name` (the label every figure carries), `key_words`, `permission`
   (read-only first), `make_key`, `env_names` (the `.env` names an agent may find), and
   `options` (`{name: Option(label, pattern, words, env=(...))}`, never a secret).
2. `check_key(text)`: read the key with `plain_key_words`, refuse a wrong shape with `BadKey`
   in plain words (never echo the key), return `{"who": <what may be shown again>}`.
3. `fetch(key, options, now, opener, sleep)`: ask the tool's free API (standard library only;
   `search/http.call` for retries), return `[Answer]`, one per question, each with the tool's
   own window (`start`, `end`, `note`) and what the tool said about its answer in `flags`.
   Raise `Unreachable(words, code)` in plain words.
4. `figures(answer)`: one `Figure` per value shown, each with `src` (where the value is), and
   `name_src`/`dim_src` when the answer names it. A value the tool did not give: `value=None`,
   `src=None`.
   A tool with a daily limit of questions sets `daily_calls` and `calls_per_sync`; one asked
   less often than the scheduler's sync sets `every_hours` (Clarity: 10 a day, 4 a sync, 24 h).
5. Put the names the audit needs in `names.py`, and, for a full recount, add the tool to
   `recount.RECOUNTS` with its own reading of the answer's shape (sharing only `names.py`).
6. Tests with recorded answers through `opener`, no network: the figures, NULL for a missing
   value, the audit finding a changed figure, `check_key` refusing a wrong shape.

The framework does the rest: the key's storage, the routes, the agent's steps and its route,
the set-up line ("<name> connected", optional), the drawer on Leads & tools, Overview's card and
MCP.
