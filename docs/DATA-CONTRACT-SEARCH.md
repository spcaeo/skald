# Search: Search Console and Bing figures, and the cross-check (P1-6)

Part of [DATA-CONTRACT.md](../DATA-CONTRACT.md) (kept apart to hold that file
under 1000 lines); the rules there apply. Code: `skald/search/`
(`days.py` the table, `sync.py` the sync, `data.py` the file, `reports.py` the
opportunities, new and lost queries and positions),
`skald/search_landing.py` (Skald's own side). Second roads:
`skald/audit_search.py` (the synced figures, and through
`skald/audit_search_reports.py` the reports) and
`skald/audit_search_landing.py` (`search_landing`), and (2.48)
`skald/audit_search_pages.py` (the MCP's `search_performance`). Setup:
[INTEGRATIONS.md](INTEGRATIONS-SEARCH.md#search-console-and-bing).

The engines' figures are theirs, never Skald's: nothing here is ever added
to a Skald figure, and a search figure is never drawn as people.

## The history table `search_days` (history schema 14)

One row per site, engine, day and kind. A table, not a column: older days
simply have no rows. The upgrade to 14 copies the file aside first, then
adds the table (DEPLOY.md section 7).

| column | meaning |
|---|---|
| `site` | the site (never a view: search figures are for the whole site) |
| `engine` | `google` (Search Console) or `bing` (Bing Webmaster Tools) |
| `day` | the engine's own day, `YYYY-MM-DD`. Search Console's days are Pacific Time (America/Los_Angeles), as Google gives them; Bing's are the dates Bing gives. Never re-cut into the site's time zone. |
| `kind` | `total`, `query`, `page`, `country`, `device`, `appearance`, `query_page`, and from 2.48 `page_country` (each page with a country, keyed `<page>\t<country>`, counted by page; days fetched before have none) (Bing: `total`, `query`, `page`) |
| `data` | the blob below, JSON |
| `final` | 1 when the engine says the day will not change (Search Console: before the answer's `first_incomplete_date` and 3 days old or more, 2.45.2; Bing: 10 days old or more); 0 provisional, fetched again by the next sync |
| `source` | the property or site address it was read from |
| `fetched_at` | UTC, ISO 8601 |

The blob (`days.fold`):

| field | meaning |
|---|---|
| `total` | `{"clicks", "impressions", "position"}`: the engine's own total for the day in this kind's terms. Search Console counts the page table by page and the others by property, so `page` has its own total. Bing's `query` and `page` have no total from Bing: theirs is the sum of the rows. |
| `rows` | `[[key, clicks, impressions, position], ...]`: the top rows by clicks, then impressions, then key. Top: query 500, page 300, country 250, device 10, appearance 100, query_page 500; `total` holds one row `"(all)"` |
| `others` | `{"rows", "clicks", "impressions", "position"}`: every row past the top, summed ("(all others)"); position their impression-weighted mean |
| `unattributed` | `{"clicks", "impressions"}`: the total minus every row the engine returned. Positive: counted, but not given by this dimension (Search Console leaves anonymised queries out of the query table). Negative: rows overlap (one result can count under more than one search appearance). Shown, never forced to 0. |
| `complete` | true when there are no others and nothing unattributed |

**The sum rule**, for clicks and for impressions: `sum(rows) + others +
unattributed = total`. The sync refuses a blob that breaks it, writes a
day's kinds in one transaction, reads them back, and keeps nothing when what
is stored differs from what the engine gave.

Counts are whole numbers when whole (Google sends doubles). Position is
rounded to 2 places; null when the engine gives none (Bing writes -1 for
none; Skald keeps null).

`query_page` (Search Console only): each query with the page it showed,
keyed `"<query>\t<page address>"` (a tab between them). Google counts a
table with the page by page, so its `total` is the page blob's total (the
second road checks it); anonymised queries are in `unattributed`. Days
synced before this kind was kept have no `query_page` row: the reports say
the page is not known for them.

A day inside a Search Console range that Google leaves out had no
impressions (Google omits empty days): it is stored with zeros. A day after
the newest day Google has is never stored.

## The history table `search_inspect` (history schema 15, 2.48)

Search Console's URL Inspection answer per page, kept as Google gives it
(`search/inspect.py`). One row per site, address and Google's quota day
(Pacific); kept 486 days. The upgrade to 15 copies the file aside first.

| column | meaning |
|---|---|
| `site`, `url`, `path` | the address asked about, and its path |
| `day` | the Pacific day it was asked (Google's quota day) |
| `inspected_at` | UTC, ISO 8601 |
| `status` | `indexed`, `crawled_not_indexed`, `discovered_not_indexed`, `unknown_to_google`, `excluded`, `not_known`: read from `verdict` and `coverage` (`inspect.status_of`) |
| `verdict`, `coverage` | Google's `verdict` (PASS, PARTIAL, FAIL, NEUTRAL) and `coverageState` words |
| `indexing`, `robots`, `page_fetch` | Google's `indexingState`, `robotsTxtState`, `pageFetchState` |
| `last_crawl`, `crawled_as` | Google's `lastCrawlTime` (NULL when not given) and MOBILE / DESKTOP |
| `google_canonical`, `user_canonical` | the canonical Google chose and the page's own (NULL when not given) |
| `source` | the property asked |

These are Google's labels, never a Skald count. Read by the MCP's
`search_performance` (docs/MCP.md); its status counts, and each audited page's own
newest answer, are recounted by `audit_search_pages.py`.

**Section links (SKALD-72).** Search Console lists Google's jump links into a
page's sections as addresses of their own (`page#section`). Before SKALD-72 they
were asked about as they were; Google answers "URL is unknown to Google" for
every one, and the row shares its page's `path`. Those rows stay (sites that
keep everything), but every reading leaves out a row whose `url` holds a `#`
(`inspect.PAGE_ONLY`): a page's status and the status counts come only from
answers about the page itself. From SKALD-72 a section link is asked as its page
(the `#...` dropped, its impressions counted for the page), so no new such row
is made. The sync state file keeps the last run under
`google.inspect`: `{asked, kept, error, at}`.

## The day kind `search_landing`

Skald's own side of the cross-check: people's visits from search engines,
per day, from the day's journeys (`search_landing.py`; in `day_extras`).

| field | meaning |
|---|---|
| `visits` | every people visit whose source is "Search engine" |
| `engines` | `{"Google", "Bing", "Other", "Paid"}`: by the referring host (a google.<tld> search domain or Google's Android search app; bing.com). `Paid` when the landing address carries an ad click id (the engines count unpaid results only); `Other` every other engine and a tagged link with no referrer |
| `pages` | `{"Google": {landing path: visits}, "Bing": {...}}`: the top 200 and `"(all others)"` |

Sums: `engines` adds up to `visits`, and to the day's visits by source
"Search engine"; each engine's `pages` add up to its visits. Second count:
`audit_search_landing.py`, from the raw lines with its own host and
click-id rules (it shares only classify.py's click-id names). A day that
disagrees is withheld, like any day kind.

## search.json

The Search tab (Traffic › Search). Written for the site and every view; a
view's file says `view_note` (search figures are for the whole site).

| field | type |
|---|---|
| `engines` | `{"google": part, "bing": part}` (below) |
| `keys` | `{"google": bool, "bing": bool}`: is a usable key set on the install. Never the key, never the robot's email. |
| `view_note` | `"Search figures are for the whole site."` on a view, else null |
| `crosscheck` | below |

Each engine's `part`:

| field | type |
|---|---|
| `name` | `"Search Console"` or `"Bing Webmaster Tools"` |
| `connected` | the property or site address, or null when not connected |
| `status` | the sync state (`search/state.py`): `last_sync`, `last_ok`, `ok`, `error` (plain words, null after a good sync), `error_since`, `error_mailed`, `next_sync` (about when the scheduler syncs next), `rows`, `note`, `days`, `first`, `last`, `provisional`, `backfill` `{"state": "queued"/"running"/"done"/"failed", "months", "done", "of", "started_at", "finished_at", "error"}`, `audit` `{"at", "ok", "problems"}` (the second road's last result); since #40 `fails` (failed tries in a row, 0 after a good one), `stopped_mailed` (when the one "stopped" mail went; null again after the good sync that sends the "back" mail), `back_mailed`. The state file's `tries` (each try's `{"at", "ok", "error"}`) stays on the server and is left out here |
| `health` | #40, `search/health.py`: `{"state": "off"/"waiting"/"answering"/"failing"/"not_answering"/"stopped", "stopped", "since" (the last good sync), "fails", "hours" (from the last good sync to the newest failed try), "reason" (the engine's own words in one line), "advice" (what to do), "words", "pill", "rule": {"tries": 4, "hours": 24}}`. Stopped: connected, worked before, and every try since failed, for 24 hours or 4 tries in a row. Settings › Leads & tools › Search Console & Bing gets the same in its `engines[].health` |
| `summary` | `{"days", "first", "last", "provisional", "fetched_at"}` of what history holds |
| `days[]` | every stored day of the last 480 up to the newest, oldest first: `{"day", "clicks", "impressions", "ctr", "position", "final"}`. `ctr` is clicks / impressions (null when 0 impressions). |
| `periods` | `{"7", "28", "90", "480"}`: the last N days up to the newest stored day, each `{"first", "last", "days", "provisional_days": [day], "totals": {"clicks", "impressions", "ctr", "position"}, "query", "page", "country", "device", "appearance", "coverage"}`, and for Search Console also `"earlier"`, `"changes"`, `"positions"`, `"opportunities"`, `"people"` (below) |
| `automated` | Search Console only (SKALD-75, `search/automated.py`): the likely-automated searches over the 90 days up to the newest stored day: `{"first", "last", "days" (stored days with a query table), "rules": {"window", "floor": [[position up to, rate]], "floor_clicks", "under", "busy_share", "busy_part", "busy_min", "long_words", "long_shown", "operators"}, "queries": {query: [why, clicks, impressions, position, expect, busy]}}`. `why` is `"operator"` (SKALD-77: the query uses one of `operators` as `name:value`, or two quoted phrases joined by "or", whatever its figures; also marked from any stored day of the longest period before the window, with 0 figures in the window), `"burst"` (position 20 or better, clicks under half of `floor` x impressions with that expecting 5 or more, and half or more of its impressions on its busiest tenth of the days, at least 3) or `"long"` (9 words or more, shown 20 times or more, never clicked); `expect` the floor's clicks and `busy` the busiest days' share (null for `"long"` and `"operator"`). A mark only: no figure is changed. Recounted by `audit_search_auto.py` |

Each table in a period: `{"rows": [[key, clicks, impressions, ctr,
position]], "others": {"rows", "clicks", "impressions", "position"},
"unattributed": {"clicks", "impressions"}, "total": {"clicks",
"impressions", "ctr", "position"}, "folded_days"}`. Rows are each day's top
rows summed, then the top (query 300, page 200, country 100, device 10,
appearance 50); the rest go to `others`. `folded_days` counts the days on
which some rows were already in "(all others)": a row's sum may then be
short, and the tab says so. Position is impression-weighted. The sum rule
holds for every table.

The page table keys a page by its address without `#section` (SKALD-73): each
day's `page#section` rows are added to the page's row before the sums, as the
page drawer (`page_panel.py`) always did. Only the `#section` is cut: other
spellings of one address (http and https, www and none, a `?query`) stay rows of
their own in this table, while the drawers (`page_panel.py`, `drill.py`) add them
together by path. Google counts each address it shows, so a result that shows the
page and a section link counts two impressions there; clicks are not doubled.
The page table also has `sections`: `{page: [[section, clicks, impressions,
ctr, position]]}`, the 20 most shown section links of each listed page.

### A period's reports (`search/reports.py`)

Worked out from the stored days only; nothing is asked of Google. Second
road: `audit_search_reports.py`, by SQL over the stored JSON, run by
`audit_search.py` every day; a difference ends run-daily "withheld".

`coverage` (both engines): `{"days", "stored", "before_history" (days before
the first stored day), "missing": [day] (inside the history, no figures),
"provisional": [day], "history_first", "empty"}` (`empty`: every stored day
has 0 impressions).

`earlier` (Search Console; SKALD-66), the N days just before the period, for the
tiles' change, whole or nothing: `{"state", "first", "last"}` and, when `state` is
`"ok"`, `"clicks", "impressions", "ctr", "position"` (each day's own total summed, the
position weighted by impressions) and `"provisional": [day]`. `state`: `"ok"`;
`"too_long"` (16 months: Search Console keeps no earlier 16 months); `"now_short"` (the
period itself is not whole, so it is not set against anything); `"short"` (an earlier
day is not stored; with `missing`, how many). The tab never works a change out from a
part of a period. Recounted by `audit_search_reports.py` (SQL over the `total` rows).

`changes`, new and lost queries, on whole days only:

| field | type |
|---|---|
| `state` | `"ok"`; `"too_long"` (16 months: the period and the one before are longer than Search Console keeps); `"no_final"`; `"short"` (a day of the two is not stored or not final; with `need_from`, `history_first`, `not_whole`) |
| `now`, `before` | `{"first", "last"}`: the last N final days (ending at the newest final day) and the N days before |
| `new`, `lost` | `{"count", "clicks", "impressions", "rows": [[query, clicks, impressions, ctr, position]]}`: queries in the query rows of one stretch and on no day of the other; `lost` has the figures of `before`. The first 300 rows, by impressions, clicks, query |
| `queries_now`, `queries_before` | distinct queries in each |
| `folded_days` | days of the two with queries below the day's top 500 |

`positions`: `{"size": days per bucket (7 and 28 days: 1; 3 months: 7; 16 months: 30),
"buckets": [{"first", "last", "days", "provisional"}] (oldest first; the oldest may be
short), "query" and "page": {"keys": distinct keys, "rows": the 100 most shown, each
{"key", "clicks", "impressions", "position", "points": [position or null per bucket],
"shown": [impressions or null], "clicked": [clicks or null] (SKALD-74), "first", "last",
"change": first - last (positive: up), null with fewer than two points, "trend", and for a
query "auto": its likely-automated mark ("operator", "burst", "long") or null}}, "bands"}`.
Positions are Google's, weighted by impressions; a bucket where the key had no row is
null, never 0. A page is its address without `#section` (above).

`trend` (SKALD-74): `{"from", "to", "change", "flag"}`: the mean of the first 3 final
points with a position against the mean of the last 3 (a bucket is final when every
stored day of it is), `change` = from - to (positive: up); `flag` `"drop"` or `"climb"`
when it moved 3 places or more and by a quarter or more of the better of the two, else
null. null when fewer than 6 final points have a position.

`bands` (SKALD-74): `{"all": [[top3, to10, to20, past] per bucket], "people": [...]}`:
how many queries (every query with a row in the bucket, not only the 100 tracked) had a
bucket position of 3 or better, over 3 to 10, over 10 to 20 and over 20; `people` the
same without the likely-automated queries.

`people` (SKALD-75): `{"clicks", "impressions", "ctr", "marked", "marked_clicks",
"marked_impressions", "people_clicks", "people_impressions", "people_ctr",
"folded_days"}`: the period's day totals, the marked queries' rows on those days, and
the totals without them. `marked` counts the marked queries with a row in the period;
`folded_days` the days whose query table had rows in "(all others)" (a marked query
below the top 500 that day cannot be taken out). Recounted by `audit_search_auto.py`.

`opportunities`: `{"days", "count", "by_rule": {"low_ctr", "near"}, "rules": {"many",
"some", "low_ctr", "high", "near"}, "pages_from", "pages_days", "rows"}`. Rules:
`low_ctr` when shown at least `many` times (the larger of 100 and 5 per stored day), a
click rate under 1% and an average position better than 8; `near` when the average
position is 8 to 20 and it was shown at least `some` times (the larger of 30 and 1 per
day). Each row `{"query", "rule", "clicks", "impressions", "ctr", "position", "page",
"pages", "page_share", "auto"}`: `page` is the page it showed most by impressions in
`query_page`, its section links added to it (null when not known), `pages` how many pages,
`page_share` that page's share of its impressions, `auto` its likely-automated mark or
null. The first 300, by impressions, clicks, query.

### The drawers' drill-down (`search/drill.py`, SKALD-73)

Not in search.json: the helper answers each drawer from history, read-only.
Sums of the stored rows only; a page is its path (scheme, host, query and
`#section` taken off), as on Traffic › Pages. Second road:
`audit_search_drill.py` (by SQL, its own path cut), run by `audit_search.py`.

`GET <page>/api/page-search?path=&days=&per=&to=`: `page_panel.answer` (SKALD-64)
with `per` (7, 28, 90 or 480: a Search tab period, ending at the newest stored
day; it wins over `days`), its `queries` now the 200 with most clicks, and:

| field | type |
|---|---|
| `sections` | the page's section links over the period: `[{"section", "clicks", "impressions", "ctr", "position"}]`, the 20 most shown. Already in the page's figures |
| `queries_count`, `named_clicks` | how many searches named the page (`query_page`) and their clicks: the rest of its clicks Google does not name |
| `others` | other paths Google showed for the page's 50 most shown searches: `[{"path", "relation" ("language": the same path under a language folder; "same_name": the same last part in another folder; "other"), "shared" (how many of those searches), "clicks", "impressions", "ctr", "position" (for them), "page" (its own page-table figures, or null)}]`, the 10 most shown |
| `together` | the page's totals plus every `language` and `same_name` address's page figures, `"addresses"` how many; null when none |
| `edits` | one per update day in the period (the page's own modified dates, else its sitemap's, as the drawers mark them): `{"day", "overlap", "before", "after"}`, each side the 7 Google days before or after the day (the day in neither): `{"first", "last", "stored", "known", "provisional", "clicks", "impressions", "ctr", "position"}` (null figures when no day is known) |
| `first_shown`, `history_first` | the first stored day the page had a page-table row; the first stored day |
| `googlebot` | Googlebot's latest fetch from the log (`page_milestones`): `{"at", "status"}` or null |
| `auto` | `{search: "operator"/"burst"/"long"}` for the page's marked searches; "operator" also for a search only the page's `query_page` rows name |
| `lines` | with `per`: `{"size", "buckets", "rows"}`, the page's 5 most shown searches as `positions` rows (that search's rows on this page only) |

`GET <page>/api/search-query?q=&per=`: one search over a Search tab period:
`{"query", "first", "last", "length", "size", "buckets", "row"` (a `positions` row, or
null), `"auto"` (its `automated` entry, or null), `"rules"`, `"pages"` (every page shown
for it: `{"path", "clicks", "impressions", "ctr", "position", "share", "sections"}`, the
100 most shown), `"pages_count"`, `"pages_from"`, `"pages_days"`, `"preferred"` (per
bucket the page with most impressions: `{"path", "share", "pages"}` or null),
`"handovers"` (`[{"first", "from", "to"}]` each change of the preferred page),
`"page_lines"` (the 5 most shown pages as `positions` rows)`}`.

`GET <page>/api/search-find?kind=query|page&q=&per=`: every key of the period whose text
holds `q` (case aside): `{"kind", "q", "first", "last", "keys", "matched", "size",
"buckets", "rows"}`, the 50 most shown as `positions` rows.

`crosscheck` (Search Console only):

| field | type |
|---|---|
| `engine` | `"google"` |
| `days[]` | `{"day", "search_console_clicks", "skald_visits", "difference", "ratio"}` over the last 28 days that are final in Search Console and whole and verified in Skald. `skald_visits` is `search_landing` `engines.Google`; `difference` is visits minus clicks; `ratio` visits / clicks (null for 0 clicks) |
| `pages[]` | the 30 largest landing paths: `{"path", "search_console_clicks", "skald_visits", "difference"}`. Search Console's page addresses are cut to their path; two addresses of one path are added together |
| `totals` | the same four fields over the days |
| `left_out[]` | `{"day", "why"}`: days left out (withheld, not counted by Skald, partial, missing) |
| `notes[]` | why the two differ, in plain words (Pacific days, a click is not a visit, lost referrers, web results only, paths) |
| `flag` | a sentence when the last 7 days' ratio moved by more than half against the 21 before (both with at least 20 clicks): usually a tracking break; else null |
| `state` | `"no final Search Console days yet"` when there is nothing to compare |

The cross-check is a comparison, never a check: the two count different
things and are never expected to match.
