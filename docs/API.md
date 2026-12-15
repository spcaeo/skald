# Skald read-only API

Every figure the dashboard shows is a JSON file (DATA-CONTRACT.md). The API
serves those files, unchanged, so a script, a spreadsheet or another tool can
read them. It is read-only: nothing can be changed through it.
For leads (sending, checking, marking test, reading back), see
[LEADS-REFERENCE.md](LEADS-REFERENCE.md).

## Two ways in

| | URL | Who can call it |
| --- | --- | --- |
| With the dashboard login | `GET /traffic/<site>/[<view>/]api/v1/<name>` | anyone with a dashboard login: the nginx password in basic mode, a signed-in session in sessions mode |
| With a token | `GET /traffic-api/v1/<site>/[<view>/]<name>` | a script holding a token, sent as `Authorization: Bearer <token>` |

`<site>` is the site's folder (`example.com`), `<view>` a view's slug
(`us-english`, `canada-french`) or nothing for the whole site, and `<name>`
a data file without `.json`: `overview`, `live`, `visits`, `hourly`,
`breakdowns`, `health`, `bots`, `ours`, `not_found`, `ai_activity`,
`campaigns`, `pages`, `insights`, `requests`, `alerts`, `quality`, `markers`,
`leads`, `cube`, `robots`, `speed`, `funnels`, `page_index`, `events`,
`conversions`, `llms_txt`, `crawler_cost`, `crawl_health`, `realtime`, `search`,
`retention`, `ai_answers`, `security`, `page_trends`, `ai_ready`, `todos`,
`lost_pages`, `page_changes`, `sites`, and `app` (the page's own bundle). The
list is `data_files.FILES` and `data_more.FILES`; any file the page's `data/` folder
holds is served by its name, so `GET .../api/v1/` is the list to trust.

**The stored days' visits (SKALD-99).** `visits` no longer carries the stored days'
journeys (only the days' figures and `today`), so its `schema_version` is 2 (1 had
`journeys`); each stored day's are a file of their own.
`GET .../journeys` lists them, `{"ok", "days": {"YYYY-MM-DD": {"version", "visits"}}}`,
and `GET .../journeys?day=YYYY-MM-DD` is that day's file, `{"schema_version", "day",
"version", "journeys": [...]}` (DATA-CONTRACT.md, "data/journeys/&lt;day&gt;.json"); a day
with none, or `day` in any other form (`2026-W49-1`, `20261207`), answers 404. A script that read `visits`' `journeys` asks for the days it wants
instead.

The 2.35 files a script most often asks for: `todos` (Overview > Insights' to-do list,
each with its state: open, done with its re-check, or not now), `lost_pages` (Site > Not
found: old addresses still asked for, the closest live page, the nginx and Apache lines),
`page_changes` (the changes marked on a page and their before/after verdicts), `ai_ready`
(AI readiness: robots.txt per AI crawler, what AI got back by page, the sitemap) and
`page_trends` (each page's landings and AI reads by day, the pages changed lately).
Their fields: [DATA-CONTRACT-TODOS.md](DATA-CONTRACT-TODOS.md),
[DATA-CONTRACT-PAGE-CHANGES.md](DATA-CONTRACT-PAGE-CHANGES.md),
[DATA-CONTRACT-AI-READY.md](DATA-CONTRACT-AI-READY.md) and
[DATA-CONTRACT-TRACKING.md](DATA-CONTRACT-TRACKING.md). None holds an address; the marks
in them carry no account. Marking a to-do, a fixed address or a page change is not part of
this API: it is the dashboard's `settings/todos` call, for owners and admins.

`GET .../api/v1/` lists the files a page really has (404 when the page has
none):

```json
{"ok": true, "version": "v1", "files": ["ai_activity", "alerts", "bots", "..."], "docs": "docs/API.md"}
```

Two more answers come from the history, with the dashboard login only (no
token): `GET <page>/api/compare?a=FROM..TO&b=FROM..TO` (any two date ranges; filters such as
`&country=CA`, or `&page=/x` on its own, never both, and page views are null under a
filter on the visitors; a page group's is `<page>/<group>/api/compare`) and
`GET <page>/api/page?path=/x` (one page's story), and `GET <page>/api/page-search?path=/x&days=28&to=YYYY-MM-DD`
(one page's Search Console figures, SKALD-64). [DATA-CONTRACT-COMPARE.md](DATA-CONTRACT-COMPARE.md) and
[DATA-CONTRACT-PAGE-LIFECYCLE.md](DATA-CONTRACT-PAGE-LIFECYCLE.md) have their fields. A third, `GET <page>/api/realtime`, is
what Overview > Real time polls every 15 seconds (the live snapshot's visits and the newest
log lines' requests per minute, no address and no user agent;
[DATA-CONTRACT-REALTIME.md](DATA-CONTRACT-REALTIME.md)), also with the dashboard login only.

## Examples

```sh
# With the dashboard login
curl -u morgan https://analytics.example.com/traffic/example.com/api/v1/overview

# With a token, for a script
curl -H "Authorization: Bearer skald_ab12cd34_..." \
     https://analytics.example.com/traffic-api/v1/example.com/canada-french/pages
```

## Tokens

There are two kinds, one per access mode.

### Basic mode (`access.mode: basic`, the default)

Made on the server, by an admin, with the tool:

```sh
skald token create "Weekly sheet"                 # all sites, no addresses
skald token create "Ops" --site example.com --private # may also read requests and ai_activity
skald token list
skald token revoke ab12cd34
```

The token is printed once, when it is made; only a SHA-256 of it is kept
(`tokens.json` beside the history, mode 0640). A token without `--private`
cannot read `requests` or `ai_activity`, the two files that hold visitor
addresses, nor look a person up. A token never changes anything.

**A person (2.4.0).** `GET /traffic-api/v1/<site>/people?q=Q` with a private
token (`--private` / `read_private`; `tokens.PRIVATE` holds `people`) answers
what the page's search answers (`people/lookup.py`): for one IP address,
email, visitor ID (`skv_...`) or lead id, every visit kept with the address,
the last 6 hours of requests, the lead database's rows (spam, duplicates and
test too), every conversion (test, cancelled and removed too), the visitor
IDs' journeys, the visits that sent a form within 2 minutes before a lead
(`candidates`, matched by time, not certain), the linked `keys` and the days
withheld. A site that keeps no addresses or emails (`privacy.keep_ips` off,
`conversions.identity: anonymous`, SETTINGS.md) has fewer rows to find. 400
for a value that is none of those. Each call is written to the
audit log (accounts) or `privacy.log` (basic mode) by its kind and a hash
prefix, never the value. A listing, not a figure.

### Sessions mode (`access.mode: sessions`, docs/ACCOUNTS.md)

Tokens belong to an organisation and read only its sites, or the sites named.
Admins make them in Settings > Connections (route `settings/api`; called API & tokens
before), or on the server. The page's card "Read your figures (API)" makes a `read` token for
the current site (with `read_private` when "Can also read visitor addresses" is ticked) and
tests it against `overview`; "Make a token by hand" takes any sites and scopes:

```sh
skald token create "Weekly sheet" --scope read --site example.com
skald token create "Claude" --scope mcp --site example.com        # for the MCP server (MCP.md)
skald token list
skald token revoke ab12cd34
```

| Scope | Lets the token |
| --- | --- |
| `read` | read the data files at `/traffic-api/v1/...` |
| `read_private` | also read `requests` and `ai_activity`, the files with addresses, and look a person up (`people?q=`, MCP `find_person`) |
| `mcp` | use the MCP endpoint `/traffic-mcp` (MCP.md) |
| `ingest` | add log lines to one site at `/traffic-ingest/<site>` (INGEST.md); it reads nothing |
| `setup` | (2.39.0) MCP `setup_line` and `mark_todo_done` for one site; only with `mcp`, made by an owner or admin (MCP.md) |
| `add_sites` | (Unreleased) MCP `add_site`, `site_progress`, `check_site` and `send_invites`: add a site to the organisation within its plan and watch its set-up; for the whole organisation (no site list), only with `mcp`, made by an owner or admin who sees every site (MCP.md) |

Only a SHA-256 is kept, in `accounts.sqlite`. A token made in the page stops
when the person who made it is disabled, demoted or removed. When the switch
to sessions mode is made, the basic-mode tokens move over as they are and keep
working.

## Answers

| Status | Body | When |
| --- | --- | --- |
| 200 | the file, as DATA-CONTRACT.md describes it | |
| 400 | `{"ok": false, "error": "..."}` | `people?q=` with a value that is not an address, email, visitor ID or lead id |
| 401 | `{"ok": false, "error": "..."}` | no token, an unrecognised or revoked one, a token for another site (or another organisation's), a token without the `read` scope, or a private file without `--private` / `read_private` |
| 404 | `{"ok": false, "error": "no such file"}` | the page or file does not exist |

Answers are `application/json`, never cached (`Cache-Control: no-store`).
Files are rewritten by the live run, every few minutes; `generated_at` in each
says when. A field may be added without notice; one is never renamed or
removed without a new `schema_version` (DATA-CONTRACT.md).

## How it is served

In basic mode nginx keeps the password check for the first form and passes
the request, with the user's name (`X-Skald-User`), to the local helper
(`skald/refresh_server.py`, on 127.0.0.1 or a Unix socket). In sessions mode the
helper reads the session cookie itself and never trusts that header. The
token form has no password at nginx; the helper checks the token. The helper
reads files only inside the dashboard's own folder.
