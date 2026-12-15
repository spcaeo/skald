# Performance

How fast Skald is, how to measure it, and what was changed to make it faster
(issue #2). No figure changed: every data file, compare answer and page story
came out the same before and after (see "Proof that no figure changed").

## How to run the benchmark

```sh
python3 tools/bench.py                       # 1x and 10x, about 5 minutes on a laptop
python3 tools/bench.py --scale 1x            # one size
python3 tools/bench.py --scale 100x          # the large size: slow to build, many GB
python3 tools/bench.py --json after.json --against before.json   # before | after table
python3 tools/bench.py --keep /tmp/bench     # keep the built installs to look at
```

It needs nothing but Python. It builds each size in a temporary folder and deletes it
afterwards (unless `--keep`). Addresses are documentation addresses (RFC 5737), hosts are
example.com, and the visitor key is a dummy.

## What is measured

The bench builds a synthetic install per size with the real pipeline: the last 7 days of each
site are synthetic logs collected by `skald collect` (people who render pages, scrapers that
do not, AI crawlers and assistants, search crawlers, monitors, scanner probes, our own
heartbeat, a sibling host). Older days are copies of those rows on earlier dates
(`tools/bench_data.py`), so a long history costs a copy, not a parse. Today has a log up to
noon. The install runs in sessions mode with an accounts file, and has a conversions file
with 90 days of conversions and browser journeys.

| size | requests/day per site | days | sites | pages | history file |
|------|----------------------|------|-------|-------|--------------|
| 1x   | 10,000 | 60  | 1 (+3 views) | 60  | 46 MB |
| 10x  | 10,000 | 300 | 2 | 200 | 421 MB |
| 100x | 20,000 | 400 | 8 | 600 | not run here |

1x has the request count and the days of the first live install, but its history is larger
than the live 5 MB file: the synthetic crawlers spread over more pages each day. So the times
err on the slow side.

Each operation is timed by wall clock; the median of its repeats:

- `live`: `skald live` (today's snapshot and the dashboard redraw, every site)
- `dashboard`: `skald dashboard` (every data file and CSV, every site and view)
- `audit --live`: the second count of today so far
- `backup`: `skald backup` (history, accounts and conversions, each restore-tested)
- `api ...`: real HTTP requests to the refresh helper, signed in with a session cookie:
  a data file, compare over 90 and 400 days (cold: the helper's parsed-blob cache emptied;
  warm: asked again), a page's story, the sites list, and nginx's auth check
- `session check`: `access.session_caller` alone (what every gated request pays)
- `mcp ...`: MCP tools through the protocol handler
- `conversions.json body`: `conversions_data.blob`, with its second count

## Results

Apple M3 Max, Python 3.11, SQLite 3.42. Before: the code before this change (2.1.0). After: with it.

| operation                | 1x before | 1x after | 10x before | 10x after |
|--------------------------|-----------|----------|------------|-----------|
| live                     | 2.62 s    | 2.13 s   | 9.35 s     | 6.20 s    |
| dashboard                | 1.90 s    | 1.45 s   | 7.68 s     | 4.95 s    |
| audit --live             | 571 ms    | 580 ms   | 1.23 s     | 1.20 s    |
| backup                   | 1.64 s    | 1.53 s   | 15.50 s    | 14.22 s   |
| api overview (data file) | 1.3 ms    | 1.0 ms   | 1.4 ms     | 1.2 ms    |
| api compare 90 d, cold   | 15 ms     | 13 ms    | 84 ms      | 79 ms     |
| api compare 90 d, warm   | 10 ms     | 7.9 ms   | 41 ms      | 32 ms     |
| api compare 400 d, cold  | 17 ms     | 14 ms    | 138 ms     | 126 ms    |
| api compare 400 d, warm  | 16 ms     | 9.5 ms   | 62 ms      | 46 ms     |
| api page story           | 20 ms     | 11 ms    | 327 ms     | 131 ms    |
| api sites list           | 1.1 ms    | 1.0 ms   | 1.1 ms     | 1.4 ms    |
| api auth check (nginx)   | 0.8 ms    | 0.8 ms   | 0.8 ms     | 0.9 ms    |
| session check (no HTTP)  | 0.7 ms    | 1.4 ms   | 0.6 ms     | 1.0 ms    |
| mcp list_sites           | 0.5 ms    | 0.9 ms   | 2.1 ms     | 2.6 ms    |
| mcp overview             | 0.7 ms    | 0.9 ms   | 1.3 ms     | 1.5 ms    |
| mcp breakdown            | 2.1 ms    | 2.8 ms   | 5.5 ms     | 6.1 ms    |
| mcp top_pages            | 1.7 ms    | 1.9 ms   | 4.6 ms     | 4.5 ms    |
| mcp ai_activity          | 2.2 ms    | 2.5 ms   | 5.2 ms     | 5.5 ms    |
| mcp compare              | 11 ms     | 10 ms    | 16 ms      | 15 ms     |
| mcp page_story           | 18 ms     | 12 ms    | 338 ms     | 133 ms    |
| mcp site_health          | 2.1 ms    | 2.3 ms   | 5.8 ms     | 6.2 ms    |
| mcp data_quality         | 0.8 ms    | 0.7 ms   | 1.5 ms     | 1.6 ms    |
| mcp conversions          | 0.6 ms    | 0.7 ms   | 1.4 ms     | 1.2 ms    |
| conversions.json body    | 90 ms     | 69 ms    | 303 ms     | 294 ms    |

How to read it:

- The big wins are the 2-minute `live` run (-34% at 10x) and the data files (-36%), and
  the page story (-60%).
- Rows under about 2 ms move by noise from run to run (single calls on a busy laptop). The
  session check, measured A/B in one process (min of 5 x 200 calls), went from 0.55 ms to
  0.47 ms; it was never a bottleneck.
- `backup` is disk and gzip; it scales with the file and was not a target.
- At 1x everything a person waits for answers in well under 50 ms.

## What was slow, and what changed

Found by profiling `live` and `dashboard` at 10x, and by tracing every SQL statement the
paths above run, with `EXPLAIN QUERY PLAN` and a timing for each. SQL was rarely the cost:
almost every read keys on `(site, day, ...)`, which the primary keys already serve. Python
was the cost. Each fix keeps the output byte for byte.

| where | what it did | now |
|-------|-------------|-----|
| `export_visits._day_stats` | `out.setdefault(d, VisitStats())` built a new VisitStats (a dozen Counters) for every row, not every day: 370,000 at 10x | one per day |
| `data_files._visit_stats` | asked history for the measured days once per day (an N+1) | once |
| `data_files.Page` | parsed every day kind for 180 days on every page, including the six largest that no builder reads from the Page (`ai_fetches`, `page_firsts`, `crawler_paths`, `cube`, `visit_cube`, `page_counts`) | those six are left out; asking a Page for one raises, so it can never read as "not recorded" |
| `dashboard_webapp.build` | `history.period(key, d, d)` per day: 5 queries x 180 days per page | `History.periods`: 4 queries for all the days, each day summed by the same code as `period` |
| `data_reports._visitor_days` | for each visitor and day, re-parsed every earlier day's date (quadratic) | the previous day alone decides it (the days are in order) |
| `lifecycle.story` | parsed every day's page blob twice (first seen, then the series) | once, keeping only the page asked for |
| `lifecycle.build` (page_index.json) | worked out the same site's index again for each view | once per site per run |
| `ai_likely.fetch_index` | `strptime` on every stored fetch minute | read by position (strptime for anything unusual) |
| `compare._metrics` | `kind = A OR (kind = B AND name = C)` made SQLite read every count of every day | `kind IN (A, B) AND ...`: a seek in the key (14.6 ms to 1.6 ms at 10x) |
| `quality` | one query per day for its lines | one query |
| `accounts.connect`, `conversions.connect` | ran the whole SCHEMA script (25 statements) on every connection, i.e. every signed-in request | skipped when the file is stamped with this SCHEMA and version (`schema_stamp` in `meta`); any change to SCHEMA changes the stamp, so the script runs again once |

## Indexes

Each through its database's normal upgrade path: a version bump, statements that are
idempotent (`CREATE INDEX IF NOT EXISTS`), applied in one transaction when missing. On the
live 5 MB history the upgrade takes milliseconds (0.8 s on the 421 MB 10x file). An index
changes no row, so no backup copy is made for one (the history upgrade still copies the file
aside when it adds a column or a table). Older code refuses a newer file, as before.

| database | version | index | why |
|----------|---------|-------|-----|
| history | 11 to 12 | `day_extras_day (day, kind)` | the daily prune (`DELETE ... WHERE day < ? AND kind IN (...)`) read the whole table: 500 ms cold at 10x, now under 1 ms |
| history | 11 to 12 | `visitor_days_day (day)`, `journeys_day (day)` | the same prune for the 30-day hashes and the 7-day journeys |
| accounts | 4 to 5 | `sites_org (org_id, name)` | an organisation's sites: read on every signed-in request (the member and admin site lists) |
| accounts | 4 to 5 | `settings_key (key, scope)` | a setting by key over its scopes (settings applied at every run) |
| accounts | 4 to 5 | `tokens_org (org_id)`, `invites_org (org_id, email)` | an organisation's tokens and invites (Settings, plan limits) |
| conversions | 2 to 3 | `journeys_site_at (site, at)` | a site's browser journeys in a time range (pages before converting, the audit's recount); before, every journey of the site was read |

Not added: an index for `page_milestones ORDER BY at` (a few thousand rows, the sort is
cheap), and secondary indexes on `counts` (every hot query seeks `(site, day, kind)`).
The cost: about 5% on the 1x history file, 2% at 10x.

## PRAGMA settings

- **History stays in rollback-journal mode.** WAL would let the helper read during the daily
  collect, but a read-only connection (`History.reader`, the helper's user) to a WAL file
  needs write access to the `-shm` file or the folder. Not worth that risk.
- **busy_timeout**: the history waits 5 s (Python's default) in the dashboard helper, live
  and the mails, and **30 s in the jobs that store a day** (`run-daily`, `close-day`,
  `collect`, `backfill`; `skald/db_wait.py`, SKALD-76). On 30 Nov 2026 the history
  had grown to 1.4 GB and three sites' morning run gave up on "database is locked" after
  5 s; a batch job can wait, a page cannot. A prune that still finds the file locked is
  skipped with one line and the collect goes on; the next run prunes (`prune.py`).
  Accounts and conversions set 10 s and run in WAL (unchanged).
- **Tried again, not waited longer (SKALD-94).** On 8 Dec 2026 another process kept
  reading the history for more than 30 s at a time (14:17–14:24 UTC), and two sites'
  writes gave up at their COMMIT: in rollback-journal mode a writer needs every reader
  gone. A longer wait would hold SQLite's PENDING lock longer, which refuses every new
  reader (the live round's sites, a dashboard page). So the steps that only count and
  store (`check`, `collect`, `audit`, `dashboard`, and the in-page events) are tried
  again after 60 s and then 120 s, holding nothing in between (`db_wait.again`,
  `run_steps.AGAIN_WHEN_LOCKED`); a mail or a call to another service never is. Once one
  step has used up its tries, later steps of the same process try once (`db_wait.spent`),
  so a long hold cannot add the pauses again for every site. Each
  give-up, a skipped prune and a site that still crashes name the processes that held
  the file, from Linux's `/proc/locks` ("held by pid 11 skald.refresh_server
  (reading)"), so the next one is named, not guessed.
- **synchronous** left at the default (FULL). NORMAL is only safe in WAL, and accounts
  (sessions, the audit log) and conversions are written rarely.
- **mmap_size and cache_size** were tried on the history (256 MB and 64 MB): `dashboard` at
  10x moved within noise (7.4-7.6 s against 7.4-8.7 s). The OS page cache already holds the
  file. Not added.

## Proof that no figure changed

- `tests/test_performance.py` builds one install (six collected days of synthetic traffic,
  three views, returning visitors, today's snapshot), then draws every data file twice: with
  the code as it is, and with the replaced code put back (kept in the test as references).
  Every file must be equal (the build time set aside). The same for every page's story, the
  compare metrics query, `History.periods` against `period` day by day (down to the order of
  every top list), and the three upgrades. A deliberate one-day change to the repeat-visitor
  window makes it fail.
- On the 1x and 10x installs, every data file, every CSV and HTML page, compare over five
  ranges, three views and five filters, and the story of every page were written before and
  after the change and compared: identical. One difference showed up at 10x and was not from
  this change: `insights.json` ordered tied insights by Python's string hashing, which changes
  per process. With `PYTHONHASHSEED` fixed, the old and new code gave identical files. The
  same release fixed that order (below).
- The full test suite passes.

## Dashboard load (2.41)

What a browser fetches to open a site, and how long until its key figures show
(the owner, 2026-10-26: a new site's Overview took too long as the data grew).

```sh
PLAYWRIGHT=/path/to/node_modules/playwright/index.mjs \
python3 tools/bench_load.py --keep /tmp/loadbench            # build the sample, measure
python3 tools/bench_load.py --keep /tmp/loadbench --reuse --json after.json --against before.json
python3 tools/bench_load.py --keep /tmp/loadbench --reuse --latency 200     # a longer round trip
python3 tools/bench_load.py --keep /tmp/loadbench --serve    # serve it; prints the address and cookie
```

It builds a sample (2 sites, 120 days, 3000 pages, 2500 lost-address lines a day; RFC 5737
addresses, example.com hosts), redraws it with this checkout's code, runs the image's own
nginx config (docker/nginx.conf) on local ports behind a TLS + HTTP/2 front like the
host's, with the real helper, and opens the dashboard signed in with Chromium on a
throttled line (2.5 MB/s down, 40 ms). Five loads, the median of `--repeat` runs each:
cold (empty cache), warm (the same page again), switch (the second site), period (the
Overview over 30 days, until its page cards are drawn) and pages (Traffic > Pages, until
its leaderboard is drawn). Needs nginx with auth_request, openssl, node and Playwright.

| load | requests before | after | bytes before | after | key figures before | after | drawn before | after |
|---|---|---|---|---|---|---|---|---|
| cold | 293 | 290 | 17.79 MB | 1.42 MB | 7.97 s | 1.37 s | | |
| warm | 293 | 30 | 17.79 MB | 44 kB | 7.87 s | 0.29 s | | |
| switch | 293 | 30 | 17.74 MB | 0.36 MB | 7.87 s | 0.39 s | | |
| period | 292 | 31 | 17.78 MB | 0.23 MB | 7.93 s | 0.30 s | 7.94 s | 0.41 s |
| pages | 290 | 30 | 17.76 MB | 66 kB | | | 7.60 s | 0.38 s |

Step by step (cold key figures, cold bytes): gzip 8.0 s to 1.45 s and 17.8 to 2.1 MB;
caching left cold alone and took warm to 44 kB and 0.4 s; loading the four big files when
needed 1.42 MB; the slim copies made the tabs that need them small (Traffic > Pages 66 kB
warm); modulepreload showed no change beyond noise here, at 40 ms or 200 ms (Chromium's
throttling adds its delay per request, so the import chain's round trips are not what it
measures well); it costs one line per module in the page. Gzip at level 6 for the copies:
26 MB of data in 265 ms on a laptop (level 9: 1.3 s for 10% less).

What a cold load still waits for: the code and styles (about 0.9 MB compressed, 255 files), then
app.json, then the core files, then the helper's `me` and, in Live mode, its realtime
answer. A bundle of the code, or app.json asked for from the page itself, are the next
steps if a first load must be faster still.

### The visits out of app.json (SKALD-99, 11 Dec 2026)

The sample above holds a few visits a day; the live install did not. app.json carried
every stored visit of its 180-day window, and a site that keeps everything prunes none, so
it grew every day: on 11 Dec 2026 the biggest site's app.json was 53 MB (4.1 MB gzip),
98% of it the `journeys` list (88,720 visits over 37 days), and its Overview took 8 s to
30 s to show figures from India (about 230 ms from the server), 2.7 s when nothing had
changed. Each live round rewrote the file, so a browser downloaded it again after every
round. Measured read-only on all 23 sites; the full report, which names client sites, is
kept outside the repo.

Now each stored day's visits are a file of their own (`data/journeys/<day>.json`,
`journey_files.py`; DATA-CONTRACT.md), fetched only for the days of the period a tab
shows, at an address with the day's version that the browser keeps for good. app.json
holds today's visits, the list of day files, the values the Filters list offers and the
lead marks. On the 26 Nov production copy (redrawn locally, old and new compared visit by
visit: 142,585 visits and every lead mark the same, the Visitors list and flow, Funnels
and the drawer drawing the same text):

| site (26 Nov copy) | app.json before | after | its day files (gzip, fetched per period) |
|---|---|---|---|
| biggest (66,597 visits, 20 days) | 38.5 MB / 3.0 MB gzip | 0.47 MB / 103 KB gzip | 2.8 MB |
| second (25,644, 29 days) | 17.1 MB / 1.46 MB gzip | 0.84 MB / 143 KB gzip | 1.3 MB |
| third (17,259, 34 days) | 11.4 MB / 959 KB gzip | 0.76 MB / 134 KB gzip | 0.8 MB |

A redraw writes a day's file only when the day was stored again (its `collected_at` and
count): the biggest site's first write took 0.87 s, every later redraw 3 ms, where the old
app.json read, shaped, serialised and compressed every visit each round. Traffic › Visitors
over 30 days fetches 14 day files the first time (2.8 MB gzip for the biggest site), none
after.

### Unchanged files are not written again (SKALD-100)

Every live round rewrote every data file of every site, each with a new `generated_at`, so
a browser asking again every two minutes (no-cache, ETag) almost never got a 304. Now a
data file carries `content`, a hash of everything but its `generated_at`, first in the
file, and a redraw keeps a file whose hash is the same (`files.write_json`): its bytes,
gzip copy and time stay, so its ETag does. The CSV exports are kept by their bytes. Today's
live part moved out of app.json into `app_today.json`, so app.json changes only with the
history, the lead marks or the day. On the 26 Nov production copy, a second redraw of the
22 sites right after the first kept 880 of 947 data files, every app.json and
app_today.json, all 421 day files and all 550 CSV exports, and took 24.6 s instead of 34.0 s
(no gzip and no fsync for what did not change). Rewritten each time: quality.json (the page
reads its time), sites.json (the site list's, never cached) and conversions.json (its
"by this time of day" comparisons hold the time). Not done here: skipping the building of
a file whose inputs did not change; that needs each builder's inputs known, and is
SKALD-103's.

### The page start without its chain (SKALD-101)

On 11 Dec every dashboard took 2.5–3.5 s to show its figures from India, the tiniest too and
with every data file answering 304: the page asked for app.json, then (its file list in
hand) for the ~27 other data files, then for "who am I", one after another, over HTTP/1.1
(six connections, so the 27 files went in waves). Now:

- **Everything at once.** The page notes the file list it got (`data.js` `rememberedPlan`,
  the browser's localStorage, per page and view), and the next start asks for those files
  beside app.json; app.json still decides (a file it no longer lists is dropped when it
  comes, one the note missed is asked for then). "Who am I" goes out beside them too.
- **app.json first, then the files the Overview and every tab's frame are drawn with**
  (`FIRST`: overview, leads, conversions, alerts for the bar's bell, markers, favicons, sites,
  realtime), the rest after them at a low priority: over HTTP/1.1 thirty requests at once
  queued the Overview's own files behind the others. build.json and "who am I" go out first
  too: the frame waits for them.
- **Each tab when its own files are in.** `load({early: true})` hands the model out once
  app.json and overview.json are in; the model notes every read of a file still on its
  way (`missed`), and main.js draws a tab only when every file it read was in, else
  "Loading" in its frame, again when they come. So no tab is drawn from half its files.
  What is read after a tab is drawn (its crumbs, a fold or a drawer opened early, a
  sub-view) is drawn again once, when every file of the start is in; the export and report
  wait for them all. The Overview's Summary reads overview, leads and conversions (and the
  bar, alerts); Right now (realtime.json, new every round) waits on its own (`lazy.js
  later`) for a past period, and the figures above do not (on Today they are drawn from it).

Measured in Chrome on a local copy of a sandbox site, every answer held back 230 ms (about
the round trip from India), HTTP/1.1, the code in the browser's copy (a repeat visit), from
opening the page to the Overview's tiles:

| repeat visit | frame drawn | tiles drawn |
|--------------|-------------|-------------|
| before (SKALD-100's branch) | 1.70–1.85 s | 1.95–2.12 s |
| after | 0.78–0.94 s | 1.03–1.17 s |

Twelve tab views drew the same text with both (Summary for 7 days and All time, Insights,
Visitors, Sources for 7 and 30 days, Places, Assistants, Crawlers, Leads, Site › Health,
Alerts). A first visit is
unchanged (14 s here: the ~350 code files, SKALD-102), and has no note yet.

**HTTP/2** (not switched on here: a server change, waiting for the owner's go): the host's
nginx speaks HTTP/1.1 to browsers; with `http2 on;` in its app server block every request
of a start goes out on one connection at once, so the waves go. Checked on a local nginx
in front of the image's nginx (as on the server): HTTP/2 to the browser, the image's
`gzip_static` copies, ETags, 304s and each path's Cache-Control pass through unchanged.
DEPLOY.md, "Compression and caching"; deployments/skaldanalytics.com/README.md.

## The live round on the live install (SKALD-80, 1 Dec 2026)

The scheduler starts `live` every 2 minutes; it runs every site in turn. On the live install a
round of 23 sites took 8 minutes on 28 Nov, 10 on 30 Nov and 12 on 1 Dec, slower each day.

**How it was measured.** A copy of the live history, accounts and conversions files (26 Nov),
with synthetic logs for "today so far" at each site's real size (from 700 to 123,000 requests
a day, written up to noon by `tools/bench_data.day_lines`), outbound fetches refused, on an
Apple M3 Max. Each site's run now writes one line to `live.log` (`live_steps.py`):

    live time example.com: 11.3 s; snapshot 4.6, save 0.2, after 0.0, redraw 6.4 (todos 0.9, insights 0.5, search 0.5)

**What was slow.** `audit_conversions_page.recount`, the second count of the conversions page
(run inside every redraw of conversions.json), joined every finished lead with every visit's form
times by a CTE. Since SQLite 3.35 a CTE named once is run inside the join, once per lead: on the
site with the most visits, 391 leads over 29,000 visits, that was 45 s every run, and it grew
with every day's visits. With `MATERIALIZED` it is worked out once: 0.03 s, the same counts.

| a full round, 23 sites | seconds |
|------------------------|---------|
| the code before (2.61.0) | 157-160 |
| form times worked out once | 81 |
| and search.json's part kept | 52-59 |

The live server is about four times slower than this laptop (about 160 s here, about 12 minutes
there). Both codes drew the same 1,098 data files with the same figures (run times and the
measured live interval aside), and `audit --live` matched on all 23 sites.

**Where the rest goes** (profiled round, 143 s with the profiler's overhead):

- the redraw, 100 s: the data files 67 s (search.json 21 s, todos 11 s, lost pages 4.6 s,
  insights 4.2 s), the CSV exports 13.5 s (history only, the same all day), the web app's
  files 5 s;
- the snapshot, 37 s: today's log read once for the figures (31 s) and yesterday's log again to
  the same time of day for "vs yesterday at this hour" (by_now.py). These synthetic logs have
  no yesterday, so on the live server that second read costs about as much as the first.

search.json's Search Console part is now kept between runs while its stored days are the same
(search/part_cache.py). Not done here, each a choice for the owner: running sites in parallel
(the CPUs are shared with the daily run and the history file's writers, SKALD-76), counting
"yesterday at this hour" less often than every run, and keeping the CSV exports and the other
files made only from history until history changes.

## The live round, again (SKALD-103, 11 Dec 2026)

On 11 Dec a live round of the 23 sites took about 495 s on the live install (the sum of each
site's median `live time` over the last ~300 rounds), so the `live` process kept one core busy
all day and "right now" was up to 8 minutes old.

**How it was measured.** The 26 Nov copy of the live history, accounts and conversions files,
with synthetic logs at each site's real size (`tools/bench_data.day_lines`: yesterday whole in
`access.log.1`, today to noon in `access.log`, so "yesterday at this hour" reads a real
yesterday), outbound fetches refused, `skald --today 2026-11-25 live`, on an Apple M3 Max. The
old and new code ran one after the other on two copies of the same files.

**What was done again and again** (a profiled round):

- *The bot address lists.* Every count, every draw and every Bots file built a
  `bot_verify.Verifier`, which parsed the ~20 stored lists (`ipaddress`, 4.8 million calls):
  396 times in a 22-site redraw, 13.4 s, a quarter of it. They are now parsed once per process
  and version of each file (`bot_verify._parsed`, keyed by the file's inode, time and size;
  verify-bots writes a list anew, so it is read again at once). dns.json the same way.
- *robots.txt.* `robots_match.decide` cleaned every rule's pattern again for every path:
  1.5 million `clean()` calls for AI readiness alone; `clean` is now remembered (`_clean`). The
  crawler counts of robots.json ask `can_fetch` once per crawler and path per draw.
- *Changed pages.* `page_trends.changed` matched every changed page against every page of
  every day (22 million `key()` calls, 11 s on the busiest site); each day's pages are now
  indexed by key once.
- *The CSV exports.* Made from stored days only, yet made again every round. They are now made
  again only when history.sqlite has changed (`export_kept.py`): SQLite's own change counter in
  the file header, which every write moves in the rollback-journal mode the history uses, with
  the file's inode, size and time, the code's hash, the key, the day and the credit line; and
  only into the same folder, with each file as it was made. A live round writes no history,
  except page dates' checks on a site that has them on (one site on 11 Dec): those rounds make
  every site's exports again, as before. The header is read with `os.pread` on a descriptor
  the process keeps open: closing a file of the database would drop SQLite's locks on it. In
  WAL mode, or when the mark cannot be read, the exports are made every time as before.
- Smaller: `lost_pages.kind_of` (458,000 calls) and the "is this one of ours?" address check
  (an address in none of the ranges is remembered) answer from memory.

| a live round, 23 sites, after a first one | seconds | snapshot | redraw |
|-------------------------------------------|---------|----------|--------|
| before (SKALD-100's branch)               | 86-89   | 43       | 41-45  |
| after                                     | 58-63   | 28-31    | 26-33  |

Two pairs run one after the other: 88.6 and 89.0 s before, 60.5 and 60.2 s after (32% less).
The live server is several times slower than this laptop, so about 495 s there should become
about 335 s. Both codes drew the same 2,713 data files and CSV exports with the same figures
(the clock times of sitemap fetch attempts and run intervals aside), and `audit --live` matched
on all 23 sites (337,076 figures recounted).

**Where the rest goes** (profiled round, 107 s with the profiler): the snapshot 62 s, of which
"yesterday at this hour" (`by_now.py`, yesterday's log read again to the same time of day) is
27 s, a quarter of the round; the redraw 42 s (todos 9 s, with its own second count 4 s; lost
pages 3.7 s; AI readiness 3.2 s; the web app's files 3.4 s, which SKALD-102 works out once per
process). Reading and classifying the logs themselves was not changed.

**Not done here, each a choice for the owner** (as in SKALD-80):

- *Counting "yesterday at this hour" less often* than every round: up to a quarter of a round.
  It cannot be kept and topped up exactly: whether a visit is a crawler, a person or a page that
  never rendered is decided on the whole visit, and a line just after the cut can change the
  verdict on lines before it, so a cut a few minutes later is a new count, not an old one plus
  a few lines.
- *Running sites in parallel*, two or three at a time on the server's 4 cores: about half the
  round's time, at the cost of more readers of history.sqlite at once (SKALD-76, SKALD-94).
- *The data files made only from history*: unlike the exports, most of them read more than the
  history (the site's settings, conversions.sqlite, robots.txt and sitemap copies, the page
  dates, the clock), so keeping one needs its own list of inputs.
- *Decoded day blobs between rounds*: 2 s of the 107; a kept copy would have to be decoded
  again.

## Left for later

- Done in the same release (2.2.0): tied insights are now ordered by their title, so
  `insights.json` comes out the same on every run (`insights.py`).
- `live` at 10x is still 6 s for two sites; most of it is now reading today's log
  (`window.analyse_window_views`) and the CSV exports (`dashboard.write_exports`, 30-day
  tables recomputed on every live run). Caching the CSVs between live runs is the next step.
  Done in SKALD-103 (above): they are made again only when history changes.
- `backup` writes the weekly gzip at the default level; a lower level would be faster.
- The 100x size was not run for this report.

## Each code file at its own version (SKALD-102, 11 Dec 2026)

The dashboard's code is ~350 files (318 modules, 38 stylesheets), kept by the browser for a
year at a versioned address. Until now every address carried one version, a hash of every file,
so any release, even one changed line, gave all of them new addresses: every browser downloaded
them all again, 17 s from India on 11 Dec over HTTP/1.1.

Now each file carries its own (`webapp.versions()`): a stylesheet a hash of its bytes, a module
a hash of its bytes and of the versions of the modules it imports statically (written into it,
so a change moves its importers too, up to main.js; modules importing each other share one).
The modules opened on demand with `import("...")` are looked up at run time in
`_app/js/module-versions.js`, which `install()` writes and main.js imports first: the
setup screens open one another, and with those versions written in, 104 of them formed one
cycle above most of the app, so a one-file change would still have moved about 200 of the 318
modules' addresses. Looked up, a one-file change moves the file and its static importers: a
median of 13 modules (`tests/test_webapp.py` compares two installs' address lists).

Checked in Chrome on a local demo served with DEPLOY.md's cache rules: after a change to one
Overview module (`js/tabs/overview.js`), a reload fetched 16 code files (it, the 14 modules that
import it and are on that page, and the table); the code before fetched all 329. A first visit
downloads the same files as before, plus the small table: what got smaller is what a browser
that already has the code downloads after a release. An import whose list ended on a line starting with names
(`  a, b } from "../hook-key.js"`) carried no version before, so that module was loaded twice;
the import rule now reads that line too. `install()` writes the files in the order they import
each other (main.js last), so a browser that loads the page during an install never keeps an
old file's text at a new address. The versions and the installed text are worked
out once per process, so the live round no longer rewrites every module's imports at each
site's turn (1.5 s a profiled 22-site redraw).

