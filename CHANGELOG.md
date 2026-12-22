# Changelog

All notable changes to Skald. Dates are UTC. Versions follow [Semantic Versioning](https://semver.org).

## Unreleased

### Fixed

- **`skald backup` no longer exits 1 when `backup.weekly` is 0.** The weekly gzip was
  written and then pruned in the same run, and printing the written files failed on the
  deleted path (FileNotFoundError) after the daily copy had succeeded; the run was
  recorded as failed. With `backup.weekly` (or `--weekly-keep`) 0, no weekly copy is
  written. Affects: installs that keep 0 weekly copies; daily copies were fine.

## 2.67.0 (2026-12-22)

A fix marked done is judged on its last 7 whole days, not on every day since the mark, so addresses
that work again leave "Fixes that failed" (SKALD-115). A short site-wide outage is one line with
its time, not every address it hit; Site › Not found › Lost pages marks many addresses fixed at
once, can Ignore the ones that will never be pages, and has pages (SKALD-116). One loading mark
takes the place of about 100 loading texts (SKALD-117).

### Upgrade

- **Back up first** (`docker exec skald skald backup`). No schema version changes. In
  `accounts.sqlite`, the marks table (`todo_marks`) is rebuilt once, in one transaction with every
  row kept, at the first mark made after the upgrade: it then takes the new state "ignored".
  2.66.0 can still read the rebuilt table.
- **Optional recount:** days counted from now on know their outages by the minute. To split the
  days before the upgrade too, count them again while the web server's raw logs are kept
  (usually 14 days): `collect --day` for each day. Days not counted again stay listed by address.
- **No setting, no host nginx change.** Every marked fix is judged again at the next data update,
  so some "failed" fixes may turn to passed.
- **MCP:** `lost_pages` takes `part=ignored`; an ignored or fixed address leaves its totals.

### Changed

- **Site › Not found › Lost pages: mark many addresses fixed at once, and pages instead of "Show all" (SKALD-116).** The table had a "Fixed?" column with a Mark fixed button on every row, and "Show all 282" under it. Now each row has a checkbox (the header's ticks the page), and one **Mark fixed** before **Filter** marks every address ticked in one go (one request: settings/todos takes `items`, up to 200 site paths, all or none, each with its own audit row). An address marked fixed leaves the list and its counts (After the fix shows it), and comes back with "Marked fixed <day>" only if people, search engines or AI still get "not found" there on a later day; Undo stays on After the fix. **Ignore**, beside Mark fixed with the same ticks, is for addresses that will never be pages (a typo, a made-up address): they leave Lost pages, its counts and the Insights lost-pages to-do (and its re-check), and are listed on a new **Ignored** tab with **Put back**; their asks still count in the rest of Not found. The marks table takes the new state once rebuilt in place, every row kept; the second count reads the marks itself and checks the same split. Both read the marks up to the moment the list is built, so a mark made meanwhile never withholds it; the table is rebuilt in one transaction. The MCP tool lost_pages has part=ignored. The list is the standard grid, in pages of 25. Who: owners and admins who mark lost pages; everyone who reads the list. To do: nothing. Checked: tests (the bulk mark's rights, CSRF, all-or-none, size; Ignore on both roads, its to-do and re-check, Put back, the table rebuilt and rolled back, a mark made during a build; the page's buttons, notes and tabs), an independent code review (its findings fixed), and by hand on a local copy in Chrome (tick, Ignore, Ignored, Put back, Mark fixed, pages, Clear).

- **A short site-wide outage is one line, not every address it hit (SKALD-116).** When a site was down for some minutes, every page asked for in those minutes answered a server error, and Overview › Insights' "Fix the server errors" to-do, and its "Fixes that failed" card, listed each of those addresses as if each page were broken (one site's 10-minute outage on 15 Dec put 209 addresses on the list). The day's log is now also counted by minute (history counts `server_error_minute` and `server_error_minute_hits`, days with a 5xx only), and an outage (a run of minutes where at least 10% of requests failed, with one minute of 8 or more errors that were half its requests or more, and at least 20 errors on 10 addresses in all; thresholds in `todos.LIMITS`, set on real days) shows as "Site down 15 Dec, 03:02–03:11 (site time): 341 server errors on 209 addresses". Its errors stay in the total and the verdict, but not in the address list. A scanner that gets errors on many addresses while the site answers everyone else is not an outage. The second count (`audit_todos.outages_of`) finds the same outages by its own SQL and scan. Who: every site with server errors. To do: after the deploy, count the last 14 days again from the kept raw logs (`collect --day` for each day), so they are split too; older days stay listed by address. Checked: tests, and 12 real site-days with many errors re-read read-only from the kept raw logs.

- **A loading mark instead of loading words (SKALD-117).** About 100 places showed a line of text
  while they waited, such as "Loading the figures…" (the first screen) and "Loading your tools'
  figures…" (Overview › Your tools). They now show one mark: a ring turning around Skald's quill.
  A place that only waits shows the mark alone; a longer step that says what it does ("Checking
  3 of 7: …", "Saving…") keeps its words with a small mark beside them; a button at work keeps
  its label ("Refresh now") with the small mark in front. The sign-in pages and the website's
  Check my site pages use the same mark. Screen readers still hear the words, and with Reduce
  motion the mark stands still. Who: everyone who uses the dashboard. To do: nothing. Checked:
  the test suite, and by eye on a local copy in light and dark.

### Fixed

- **"Server errors came back after your fix" listed addresses that answer fine (SKALD-115).** On
  Overview › Insights › Fixes that failed, a server-errors fix was judged on every whole day since
  it was marked done (and so were old pages, Markdown copies and sitemaps, below). One server error on any of those days, weeks before, kept the address on the
  list as "still failing", and the list only grew. On one site, a fix marked 52 days earlier listed
  692 addresses, most of them hit by short outages on the site's own side weeks before, and mostly
  by bots. Now the fix is judged on its last 7 whole days (`todos.LIMITS["recheck_days"]`):
  on the same data that site lists 160 addresses (a 40-minute outage 4 days ago is still in them),
  and the 606 with errors only before those days are one line. An address with no server error in
  those 7 days counts as fixed. Each address still failing shows its errors and its **Last error**. The addresses with
  errors only before those days, and the errors of addresses folded together ("all others"), are
  one line each and never listed. The card says whether people got any of them, or only bots. The
  re-check's figures gain `people`, and each `still` entry gains its last day (`since_days`,
  `other`, `earlier` are new). Who: sites with a server-errors fix marked done. Nothing to do: the
  next data update re-judges it. Checked: tests (`tests/test_todos_recheck_window_115.py`,
  `tests/js/todos.mjs`), and the second count (`audit_todos.check_window`, its own SQL for
  the window, the last days, the tail and the earlier addresses), run read-only on production's
  own data for all 23 sites: it agrees on every one, nothing withheld.
- **Old pages, Markdown copies and sitemaps: the same 7 days decide a fix (SKALD-115).** "Old
  pages still answer "Page not found"", "AI tools still can't get some Markdown copies" and
  "Sitemaps are still missing" were judged the same way: one ask weeks after the fix kept it
  failed. Now their last 7 whole days decide too. Each address shows its **Last asked** day (old
  pages: people, search engines and AI; `.md` copies: AI; sitemaps: search engines and AI), and the
  addresses asked for only before those days are one line. A page that loses its readers is still
  judged on every day since its fix (a share of visits, not addresses). Also fixed: the words said
  "0 not-found answer for .mds"; now "0 not-found answers for .md". Checked: tests
  (`tests/test_todos_recheck_window_115.py`, `tests/js/todos.mjs`) and the second count
  (`audit_todos.check_window`, `last_asked_days`) read-only on production's own data.

## 2.66.0 (2026-12-21)

Overview › Your tools: each tool's figures (Microsoft Clarity, Google Analytics) on a page of
their own, with pages of 50, a search, headers that stay in view and copy/open on addresses, and
Clarity's rows from other addresses kept apart (SKALD-111). The "From your tools" card comes with
the rest of the page instead of ~7 s later (SKALD-114). All sites › Countries opens on a world
map, and By country has pages of 20 and a search (SKALD-112). Text columns are no longer squeezed
on a smaller window, and the hammering list names each address once (SKALD-113).

### Upgrade

- **Back up first** (`docker exec skald skald backup`). No database schema changes:
  `history.sqlite`, `conversions.sqlite`, `accounts.sqlite` and `yourtools.sqlite` stay as they
  are.
- **No recount, no setting, no host nginx change.** The tool page's route is under
  `integrations/`, which the container's nginx already serves.
- **Answers:** `GET integrations/yourtools/figures` and the admins' `GET integrations/yourtools`
  now give each table without its rows (`rows` says how many it holds); a script that read the
  rows there reads them from the new `GET integrations/yourtools/tool?tool=<id>&day=`. MCP's
  `your_tools`, the mails and alerts are unchanged.
- **Clarity's recheck** now also checks the split of rows from other addresses; a mismatch
  withholds Clarity as before.

### Added

- **All sites › Countries: a world map, and By country in pages with a search (SKALD-112).**
  The approved design for the overview had a world map above the tables. It was left out of
  2.65.0 to ship the tables first, so the tab opened straight on By site. Now **All sites ›
  Countries** (and **Settings › Organisation › Overview › Countries**) opens on Real time's
  world map, without its "active now" bubbles: each country is shaded light to dark by its
  visitors over your sites for the period (Today, 7, 30 or 90 days). Hover or focus a country
  for its visitors and share; a click (Enter or Space) opens its row in **By country** with
  its split by site, on the right page, and scrolls to it. Visitors with no country, the
  folded "(all others)" and places too small for the map's shapes are not drawn, and the line
  under the map says how many. **By country** now shows 20 countries a page, with page buttons,
  and a **Search countries** box (code or name, such as IND or India), in place of "Show all N
  countries" (owner's review of the samples, 21 Dec). Who it affects: everyone who opens the
  Countries tab (owners, admins and viewers, over the sites they see). What to do: nothing.
  The map uses the very figures of the By country table, so there is no new figure and no new
  count. Checked: JS tests (map shading, not-drawn total = table total, paging, search, click
  to the right page), page test (the All sites page loads the map's styles), and Chrome on a
  local copy of production data as owner, limited admin and viewer, Light and Dark.

### Changed

- **Your tools' figures have a page of their own: Overview › Your tools (SKALD-111).** "All
  figures from Microsoft Clarity" (and from Google Analytics and any other tool you connected)
  opened a side drawer; Clarity's Pages table there has hundreds of rows and about 37 columns,
  and when it was scrolled the column names went out of view, leaving numbers with no
  headings. It is now a full page, `#overview/tools?yt=clarity` (the old `?ytool=` links and
  `#overview/tools/clarity` open it): the tool's name and "Counted from", its state and links
  into the tool, a switch between your tools, six tiles of its main figures with their change,
  a contents bar that stays at the top, then Totals and every report. Each report is the
  dashboard's standard table: search, filters, columns, Download CSV and pages of 50 rows
  instead of "Show all (725)"; its header row and first column stay in view while it scrolls
  down or sideways; rows stay in the tool's own order until you sort; the tool's own total sits
  under it. Clarity's page has a day picker (it answers one day at a time; a day Skald did not
  ask is greyed, never 0), its tiles change against the day before when that day was asked,
  grey rather than green or red (a fall in dead clicks is good news), its totals in one small
  card per kind, and "Show:" buttons on Pages (Main figures, Traffic, Dead clicks... All 37).
  The period buttons do not show there: the tool's own days apply. Who: everyone who sees the
  card. Nothing to do. Checked: Python and JS tests, the design approved first, and a
  Chrome check on a local copy with sample Clarity (20 days, 725 pages) and Google Analytics
  answers, Light and Dark, wide and narrow.

### Fixed

- **Text columns are no longer squeezed on a smaller window (SKALD-113).** On a window under
  about 1,400 px, Traffic › Events › By page broke page addresses one letter a line: the Page
  column was 63 px wide at 1,280 px, one row 259 px tall, because nine figure headers that never
  wrap took the room (seen on a live site, 17 Dec). Now every table: a page or address column is
  never narrower than 28 characters and wraps after a `/`, `?`, `&` or `=`, not letter by
  letter; the first column of words (what the row is) keeps at least 14 characters; when the
  window is too small the table scrolls sideways with that column held, instead of squeezing
  it. Events' figure headers may take two lines (the Page column is now 268 px at 1,280 px, rows
  at most three lines). Traffic › Agent files: "Other bots and tools" stays on one line (it took
  four). Security › Who is scanning us?: the user agent is one line cut with "…", the whole on
  hover; what it looked for, what was answered and its signs keep 16 characters a line; the
  search hint is short enough for its box. Site › Data quality: headers take at most two lines
  (one took four: "Browser-like requests moved to bots" is now "Moved to bots", in full in its
  tooltip and the CSV); "Why" takes no width when every day of the period is good. Overview's
  change words ("≈ about the same") stay on one line.
- **Login and form hammering listed one address 153 times (SKALD-113).** Each row lists one
  suspect per address and user agent, so an address that sent each POST with another user
  agent came back once per POST. The Address cell (and Bursts' and Injection's) now names each
  address once, with how many user agents it used ("203.0.113.7 (153 user agents)"), the first
  five then "and N more" (all on hover, for a screen reader and in the CSV, which listed
  internal row numbers before). Copy takes the addresses alone. Someone who may not see addresses gets the count ("153 suspects") instead of 153 row numbers. The POSTs and every other figure
  are unchanged.
- Who it affects: everyone who opens these tables on a window under ~1,400 px; the hammering
  list at any width. What to do: nothing. Checked: tests (tests/test_ui_widths_113.py and
  tests/js/ui-widths-113.mjs), and a Chrome sweep of 15 tabs on a copy of a live site's data at
  1,024, 1,280, 1,440 and 1,920 px before and after.
- **All sites could keep an old copy of its tabs' code for a year after an upgrade (SKALD-112).**
  Found while checking SKALD-112 on a local copy: the All sites page (`/traffic/`) named
  each script at its new version (`?v=`, kept a year by the browser) as soon as the new
  image started. But the files themselves are replaced only by the first live run, a few
  minutes later. A browser that opened All sites in between kept the old code under the new
  address, so it would not have shown the new map. The page now names versioned addresses only
  once the installed app is this version (`_app/VERSION`), and plain addresses (never kept)
  before that. The dashboard's own pages were never affected (their shells are rewritten
  with the app). Who it affects: anyone opening All sites in the minutes after an upgrade.
  What to do: nothing. Checked: a test for both cases, plus the same stale copy seen and
  then gone on a local container.
- **Rows from localhost, a LAN address or a preview build no longer read as the site's own
  Clarity figures (SKALD-111).** Clarity answers for the whole project, wherever it is loaded:
  a developer's computer (`localhost:3012`), a local network, preview builds, or another part
  of the site on a host of its own, such as an app; on one site 127 of 7,744 sessions in 16
  days came from such addresses. A page's Clarity panel (Traffic › Pages) matched rows by path only, so the home page
  `/` also showed `localhost:3012/`. Now only rows whose host is the site's own (its name or
  `site.hosts`, with or without www.) are a page's; the panel says how many it left out. On the
  tool page, Pages lists the site's own rows and folds the others into "From other addresses,
  not this site" with their count and sessions, and the card and the page say Clarity's totals
  include them (Clarity gives no split by address, so nothing is taken off). Addresses in these
  tables have copy and open, as every other address in the dashboard. Who: sites with
  Microsoft Clarity connected. Nothing to do; the site's developers can stop it at the source by
  loading Clarity only on the live host. Checked: tests, and the independent audit
  (`audit_clarity_pages.py`, run after every Clarity sync) now reads the same split, the
  left-out counts and the tool page's days again by its own code.

- **Overview's "From your tools" card shows up with the rest of the page (SKALD-114).** On
  Overview › Summary and Today, each period click drew the page at once, but the card stayed
  empty for about 7 seconds. Its answer (`integrations/yourtools/figures`) carried every row
  of every table the tools gave: 3.5 MB on one site, 3.3 MB of it Microsoft Clarity's Pages,
  sent unpacked (Skald never compresses the helper's answers, against BREACH), and it was asked
  again on each click, though a tool's figures never follow the period. Now the card's answer,
  and the admins' list in Settings › Leads & tools, carry each table without its rows: its
  name, days, what the tool said and its count of figures. The page keeps the card's last
  answer for the site, draws it with the page, and asks again quietly once it is a minute old;
  a change in Settings › Leads & tools forgets it. Every row stays on the tool's own page, in
  the mails and in MCP. Who: sites with a tool connected, most of all with Clarity. Nothing to
  do. Checked: tests (the answers have no rows; the card draws the kept answer at once, asks
  again once it is old, keeps a drawn card when a re-ask fails, drops it on a refusal, keeps
  each site's apart, forgets it after a change in Settings); a local copy of the live data
  (15 sites, 77 tool views: the same headline, changes, days and notes, 8.5 MB of answers
  down to 73 KB; the card on one site 4.1 MB → 4.3 KB, drawn within 25 ms of a period click);
  the tools' recheck audit still matches.
## 2.65.0 (2026-12-17)

One overview of every site: All sites and Settings › Organisation › Overview show countries,
tokens and set-up across your sites, and the All sites page follows the dashboard's theme and
has Sign out (SKALD-110). A site's AI assistants page lists only that site's tokens (SKALD-110).
A UI sweep: long addresses no longer cover the figures, one width for every Settings page, plain
words instead of internal setting names (SKALD-109).

### Upgrade

- **Back up first** (`docker exec skald skald backup`). No database schema changes:
  `history.sqlite`, `conversions.sqlite` and `accounts.sqlite` stay as they are.
- **No recount, no setting, no host nginx change.** The overview's routes are under `orgs/`,
  which the container's nginx already serves.
- **Tokens:** `GET tokens` answers `tokens` (this site's), `org_tokens` (the whole
  organisation's, only for those who see every site) and `elsewhere` (how many more); a script
  that read every token from `tokens` reads all three.

### Added

- **One overview of every site: All sites and Settings › Organisation › Overview (SKALD-110).**
  Owners asked for one place to see what is common to all their sites. Today's "Choose a site"
  page (site menu › All sites) is now **All sites**, with three new tabs beside Sites, and the
  same tabs are under **Settings › Organisation › Overview**: **Countries** (visitors by
  country over your sites for today, 7, 30 or 90 days, by site and by country), **Tokens &
  assistants** (one line per site, opening to its tokens, which are idle - the To do rule - and
  Revoke; a token for two sites under both, counted once; a kind, In use or Idle filter lists
  only the sites with a matching token) and **Set-up** (a row per site, a column per To do
  line; filters: not finished, no lead has ever arrived, a tool failing). Who sees
  what: owners every site of their organisations; admins only their own sites, and a token
  only when all its sites are theirs (Part A's rule); viewers set-up (each line's state, not
  its details) and countries of their sites, no tokens; install admins everything. The server filters (new routes under
  `orgs/allsites/`, so nginx needs no new line). No new figure: the countries are each site's
  own Traffic › Places figures on its verified days, summed; a day that is not verified is left
  out and named, never added as 0. Affects: owners, admins and viewers with accounts. Nothing to
  do. Settings › To do and the overview now share one idle rule. Checked: 24 new tests over real
  HTTP (each role, a mixed admin/viewer, the sums against each site's own days, a stale live
  count, Countries opened before Sites), a JS test of the tabs, an independent code review
  (its findings fixed), and a Chrome check on a local copy of the production data as an
  owner, a limited admin and a viewer (a site's Countries figure matched its Traffic ›
  Places figure).
  The All sites page also follows the theme picked in the dashboard's menu (Light or Dark; it
  followed only the system's before, so Light still showed dark on a dark Mac), with a theme
  button at its top (System, Light, Dark, the dashboard's icons, one setting for both), and the
  signed-in address there opens a menu with **Sign out** (a plain form: no script needed).
  Checked: tests (the tab order, the filters on every kind, the theme script's three steps,
  Sign out ending the session), an independent code review (a long address overflowing a
  phone screen, fixed), and a Chrome check on the local production copy as an owner, a limited
  admin and a viewer: each filter's sites matched the server's tokens, Light/Dark/System on
  both pages, Sign out back to the sign-in page.

### Fixed

- **Long addresses no longer cover the figures beside them; a UI sweep of the dashboard
  (SKALD-109).** Seen on 15 Dec in Overview › From your tools › Microsoft Clarity › all its
  figures, where a page address with query strings was drawn over the number columns (334
  cells on one site), and in a page drawer's Clarity days. The global `th { white-space:
  nowrap }` beat the rule meant to wrap the row's name. Who: everyone; nothing to do.
  - A tool's "all its figures" tables wrap the row's name in its column, keep it in view while
    the figures scroll sideways, and show the first 50 rows with "Show all (N)" / "Show fewer"
    (one site's Clarity Pages had 638 rows).
  - The page drawer's Clarity days cut a long address with "…" (the whole one on hover), and an
    address on another host (a developer's `localhost:3012/`) keeps its host instead of reading
    as `/` (the site's own host is the site's name when Clarity gives it).
  - Settings: every page has one width (To do, Alerts, Audit log, Your account, Tokens and
    Billing were 880 px, the rest full width); the menu shows a shadow where more rows are
    below or above, and its rows are tighter on windows under 760 px tall.
  - Plain words for owners where internal setting names were shown: Site › Speed ("Once your
    Skald admin turns page speed on…", the setting names in a "For your Skald admin" fold), a
    setting's source "set by your Skald admin" instead of `config.yml`, and the keep-everything
    line and Settings › Privacy say "your Skald admin" instead of `retention.keep_everything`,
    and a locked setting says "Locked by your Skald admin" instead of naming `settings.locked`.
  - "Before: not measured" says a period is "only partly measured" when it is, or "has days that
    were not collected", instead of always "was before the site was measured".
  - Traffic › Events: the days left out say each reason once, with runs of days ("Left out (did
    not pass the checks): 16–26 Nov, 13 Dec."), and every card's figure sits under its name.
  - Settings › Leads & tools and every Security tab draw an outline of their panels while they
    load instead of one line of text; a Security file that fails to load says so instead of
    loading for ever.
  - Checked: `tests/test_ui_sweep_109.py` and `tests/js/ui-sweep-109.mjs`, the full suite, and
    in Chrome on a local copy with production's tool answers (overflowing cells 334 → 0, every
    Settings page 1,184 px on a 1,512 px window, no console error).
- **A site's AI assistants page listed every site's tokens, and let you revoke them
  (SKALD-110).** Settings › AI › AI assistants (MCP and Tokens & links) showed the whole
  organisation's tokens on each site's page (77 tokens across 19 sites on one site's page), each
  with Revoke. An admin limited to some sites saw them too (names, sites, makers) and could revoke
  a token for a site they cannot see; the same on Settings › Organisations › Keys, the Test
  button of a token, and the audit log (a token's rows name its sites). Now a site's page lists only its own tokens (a token for several sites shows
  on each, "this site, also …"); the whole organisation's tokens are apart, under "For the whole
  organisation", shown only to those who see every site; a line says how many more are for your
  other sites. The server filters (`GET tokens` gives `tokens`, `org_tokens`, `elsewhere`), and
  revoke answers 403 for a token whose sites are not all the reader's (checked on the row it
  revokes); a limited admin's audit log leaves out other sites' token rows; install admins see
  every token on both pages. Affects owners and admins;
  nothing to do. Checked by tests (`tests/test_site_tokens_110.py`, `tests/js/site-tokens-110.mjs`,
  a limited admin over real HTTP) and in Chrome on a local copy of the live accounts.

## 2.64.0 (2026-12-15)

### Upgrade

- **Back up first** (`docker exec skald skald backup`). No database schema changes:
  `history.sqlite`, `conversions.sqlite` and `accounts.sqlite` stay as they are.
- **No recount, no setting.** Lead pairing (SKALD-95) and the lead buckets (SKALD-97) are rules
  applied when the figures are drawn, so past days follow at the first redraw; the conversions
  audit makes its per-site cache (`conversions-audit.<site>.json`) by itself, and lead days that
  were withheld by the shared cache come back at the next build.
- **Data files:** `visits.json` is `schema_version` 2 (its `journeys` field moved to
  `data/journeys/<day>.json`, SKALD-99); `app.json` is version 2 with today's live part in
  `app_today.json` (SKALD-100). A dashboard tab left open across the upgrade shows no live count
  until it is reloaded.
- **Script tag:** `skald.js` gives Microsoft Clarity the visitor ID only with
  `data-clarity="true"` on the tag (off by default). Pages load the new tag by themselves.
- **No host nginx change.** The container's own nginx config gains the journeys day files.
- **Search Console:** a history download left at "running" by an earlier crash is resumed by
  the next sync by itself (SKALD-104).

### Changed

- **Set-up is finished only once a lead arrived (SKALD-106).** "Set up <site>" (Overview,
  Settings › To do, the MCP tool `setup_left`) counted a site as finished as soon as its visits
  arrived: the script tag and the lead hook were optional, so a site whose forms never sent a
  lead looked done. It has a new line, **Leads arriving**, that is not optional: done once a
  real lead reached Skald (a finished contact, sign-up, waitlist, trial or demo, never a test,
  never a form only started, and only a row the Leads figure counts: not a marketing form or a
  script-tag form left out by SKALD-97), "No lead has ever arrived" until then, "not checked" when the
  conversions file cannot be read. Its Set up opens the lead dialog, and that dialog (from this
  line or the lead hook's) now starts on the way that fits what Skald found on the site (the
  WordPress plugin on WordPress, the lead hook on Next.js, Calendly when it is on the page)
  instead of the first tool. GET integrations answers `leads` ({first}); store.first_lead
  reads it. No figure changes. Who: every site with no lead yet: on production on 11 Dec, 11 of
  23 sites had never had one, so their set-up shows as not finished again (Hide on Overview
  still hides it). What to do: nothing, or connect where the leads come from. Checked by
  test_setup_items (with the page's twin), tests/js/setup.mjs, setup-checklist, hook-key.mjs,
  test_setup_leads_106, test_mcp_setup, each site's first lead on production (read only), and a
  local container in Chrome.
- **A lead is a real lead: marketing forms, unconfirmed script-tag forms and started forms are
  listed apart, never counted (SKALD-97).** On one site Leads & sales counted every form as a
  lead: guide and template downloads, newsletter sign-ups and video requests (sent by the
  site's own server with their labels) and forms only the page's script tag saw, though the
  server reports its forms. 30 days held 301 "leads" where about 50 were people asking for a
  demo. Three changes, on every figure that says Leads (Leads & sales, Overview's Leads tile,
  the daily and weekly mails, client reports, funnels, insights):
  - **Marketing forms.** A new setting, **Settings › Leads & tools › Marketing forms**
    (`conversions.marketing_labels`): the labels that are marketing, one per line. Their rows
    stay stored and listed (Leads › **Show: Marketing forms**) and are never counted as leads.
    Empty by default: nothing changes until a site sets it.
  - **Script tag only, not confirmed.** A form or a booking only the script tag saw, while
    another tool (the site's server, a booking tool) sent that kind of lead in the 7 days
    before it, is listed (**Show: Script tag only, not confirmed**) and never counted. A form
    both saw was one lead already (SKALD-95). A site whose server sends nothing still counts
    every tag form.
  - **Started, not sent.** **Show: Started, not sent** lists each form started (or booking
    opened) with nothing sent by the same browser within 30 minutes: the page, the pages read
    before it, Microsoft Clarity's figures for that page when Clarity is connected, and for
    owners and admins the value to find that browser's recordings in Clarity. A listing, never
    a figure.
  Also: a booking no page of the site saw says **booked outside the site** (it is a lead, with
  no journey); with `data-clarity="true"` on the tag (opt-in per site: a new tick box
  "Give Microsoft Clarity the visitor ID" on Leads & tools › The script tag; off by default,
  the owner's decision of 15 Dec) the script tag gives Microsoft Clarity, when it runs on the
  page, the visitor ID as its `skald_vid` custom tag, under the same consent as the ID, again
  after consent is taken back and given (the tag is about 220 bytes larger); the privacy
  notice Skald drafts has a marked line for it; and "leads.db not set" says in plain words that no lead database is needed. Who:
  sites with the script tag and a server or booking tool that reports the same kind of lead
  (on the production copy of 11 Dec only one site changed: 301 to 50 leads over 30 days, every
  other site the same), and any site that sets marketing forms. What to do: set the
  marketing labels on a site that sends them; nothing else (a read-time rule: no recount, no
  schema change). Checked by `tests/test_conversions_not_leads.py` (every road: the main
  count, the conversions recount through check_file, the mails' recount, the Leads list) and
  `tests/js/leads-kinds.mjs`, red before the change; and on the production copy, where the
  main count and the second counts agree on every day of every site.
  Review fixes (PR #150): marking a server or booking-tool lead as test no longer brings back
  its script-tag twin as a lead of its own: the tag's finish pairs with the other tool's row
  whether that row is marked test or not (main count and both second counts), and the test
  lead lists the page's steps. A marketing form sent by the server still counts as "the
  server reports this kind of lead" for the script tag's own forms (a review asked to drop
  it; on the 9 Dec production copy that brought back 82 unpaired script-tag forms on one
  site, most likely marketing forms whose server copy has no visitor ID, so it was taken
  back). "Started, not sent" rows
  stop at 2000 a period, the newest, like the leads (the script tag is public, so fake starts
  could pile up), and are read in a few queries, not one per row.
- **One form sent, seen by the script tag and by your server, is one lead (SKALD-95).** With
  visitor IDs on, a site whose server also sends its forms to the lead hook (or whose booking tool
  sends its webhook) showed each send twice on Leads & sales › Leads: a row from the page's script
  tag with no name and a row from the server with the name and email. Both counted. Now the tag's
  finished row is a step of the other row when both carry the same visitor ID and action and are
  no more than 2 minutes apart (`conversions.PAIR_SECONDS`). The other row is the lead, and the
  page's steps (opened the form, sent it) are listed under it. Without a visitor ID on both,
  further apart, or for another action (a demo request form, then a booking) they stay two. Who:
  sites with the script tag and a lead hook or booking webhook for the same form. On the
  production copy of 9 Dec this joined 28 rows on one site (24 forms, 4 bookings, 0–86 s apart;
  the slower ones are a tool whose server sends its lead after a short step); no other site
  changed. What to do: nothing; past days change when they are next built, with no recount
  (both rows stay stored, and the store's check against the spools still counts both). The
  second counts follow by their own rules (`audit_conversions_figures.once`,
  `audit_client_reports`). Checked by `tests/test_conversions_paired.py`, which fails when the
  main road leaves the rule out, and on the production copy, where both roads give the same total.
- **The live round takes about a third less time (SKALD-103).** On 11 Dec 2026 a live round of
  the 23 sites took about 495 s on the live server, one core busy all day, and "right now" was
  up to 8 minutes old. Most of it was the same work done again and again: every count, draw and
  Bots file parsed the ~20 bot address lists anew (396 times in one 22-site redraw, a quarter of
  it); robots.txt's rules were cleaned again for every page (1.5 million times); the changed
  pages were matched against every page of every day (22 million times on the busiest site); and
  the CSV exports, made from stored days only, were made again every round. Now the lists are
  parsed once per process and read again when verify-bots writes them; robots.txt answers and
  page keys are remembered; and the exports are made again only when history.sqlite has changed
  (SQLite's own change counter in the file header; a live round writes no history but page
  dates' checks, where a site has them on; `export_kept.py`, docs/PERFORMANCE.md). Who: every
  install. Do: nothing. Checked: `tests/test_round_caches.py` (lists parsed once and read again
  when rewritten; cached robots answers equal to the uncached rule; the changed pages equal to
  the old loop on random days; exports kept until any write to the history, a new day, a missing
  or replaced file, another folder or new code; SQLite's locks left in place); on the 26 Nov
  production copy with synthetic logs at each site's real size, a full round took 60 s instead
  of 89 s, the two codes drew the same 2,713 data files and CSVs with the same figures, and
  `audit --live` matched on all 23 sites. Left for the owner: counting "yesterday at this hour"
  less often (a quarter of a round) and running sites in parallel.
- **A dashboard opens without waiting for its files one after another (SKALD-101).** On 11 Dec
  2026 every dashboard took 2.5 to 3.5 s to show its figures from India, the smallest too and
  with every file unchanged: the page asked for app.json, then for the ~27 other data files,
  then for "who am I", one after another, over HTTP/1.1. Now the page notes the file list of its
  last start (the browser's own storage) and asks for those files beside app.json: app.json
  first, then the ones the Overview and every tab's frame are drawn with, the rest at a low
  priority; app.json still decides which there are. "Who am I" goes out beside them. The page
  draws its frame once app.json, overview.json and "who am I" are in, and each tab once every
  file it reads is in, never from half of them (a read of a file still on its way is noted, and
  the tab waits for it; what is read after a tab is drawn is drawn again once every file is in;
  an export or report waits for them all); the Overview's Right now waits for its own file on
  its own. Who: everyone opening a dashboard; a first visit is as before (there is no list yet).
  Do: nothing; HTTP/2 on the server's front nginx (DEPLOY.md) is the next step, a server change
  for the owner. Checked: `tests/test_start_early.py` and `tests/js/start-early.mjs` on a real
  run's files (the first visit asks for app.json first; the next asks for app.json, then the
  first files, then the rest; a file no longer listed is dropped, a new one asked for, a slim
  copy no longer listed replaced by the file on a refresh; a missing file and a failed one; the
  Overview drawn with only the first files in, Right now after realtime.json; a narrowed model
  still notes reads); in Chrome on a local copy with every answer held back 230 ms, a repeat
  visit drew the Overview's figures in 1.03 to 1.17 s instead of 1.96 to 2.12 s, and twelve tab
  views drew the same text as before; HTTP/2 checked on a local nginx in front of the image's
  (compressed copies, ETags, 304s and Cache-Control pass through).
- **Unchanged data files are no longer written again, and today's figures have a file of their
  own (SKALD-100).** Every live round (every few minutes) rewrote every data file of every site
  with a new time inside, so a browser that asked again every two minutes almost never got a
  "not changed" answer and downloaded app.json and the other files again. Now each data file
  starts with `content`, a hash of everything but its time, and a redraw keeps a file whose
  content is the same (its bytes, compressed copy and time), so the browser's copy answers 304;
  the CSV exports are kept the same way. Today's live count and visits moved from app.json to
  `app_today.json` beside it (DATA-CONTRACT.md), which the page asks for at the same time, so
  app.json changes only with the history; on the server `dashboard_webapp.read_app()` puts the
  two back together (app.json's own `version` is now 2). quality.json is still written every
  time. Who: every install; a script reading `app` through the API reads today's count from
  `app_today` now. Do: nothing else. Checked: `tests/test_unchanged_files.py` and
  `tests/js/app-today.mjs` (two live rounds in a row: only the files whose content changed are
  written; app.json unchanged); on the 26 Nov production copy a second redraw kept 880 of 947
  data files, every app.json and all CSV exports and took 24.6 s instead of 34.0 s; in Chrome
  the Overview, Visitors and Funnels drew the same text as before.
- **A site's dashboard opens without downloading every stored visit (SKALD-99).** app.json
  carried every visit of its 180-day window, one object per visit, and a site that keeps
  everything never prunes them, so it grew every day: on 11 Dec 2026 the biggest site's was 53
  MB (4.1 MB compressed), 98% of it visits, and its Overview took 8 to 30 s to show figures from
  India; each live round rewrote it, so the browser downloaded it again after every round. Now
  each stored day's visits are a file of their own (`data/journeys/<day>.json`,
  DATA-CONTRACT.md), fetched only for the days of the period a tab shows (Traffic › Visitors,
  Funnels, the drill-down drawer, the Filters dialog, a visit's drawer), once each, at an
  address the browser keeps; app.json keeps today's visits, the list of day files, the values
  the Filters list offers and the lead marks. A redraw writes a day's file only when the day was
  stored again (3 ms instead of rebuilding every visit each round). visits.json no longer
  carries its second copy of the stored visits (7.7 MB on that site, never read by the page),
  so its `schema_version` is now 2 (a field taken out is a version change, DATA-CONTRACT.md);
  the MCP's custom funnel reads the day files, and the read-only API has them as `journeys` (the
  list) and `journeys?day=YYYY-MM-DD` (one day, that form only: a week date such as
  `2026-W49-1` is a 404; docs/API.md). Empty optional fields are left out
  of each visit. Who: every install; the biggest sites most; a script that read `visits`'
  `journeys` through the API asks for `journeys?day=` instead (it can tell by `visits`'
  `schema_version` 2). Do: nothing else; the first
  redraw after the upgrade writes the day files. Checked: `tests/test_journey_files.py` and
  `tests/js/journey-days.mjs`; on the 26 Nov production copy, old and new compared visit by
  visit (142,585 visits and every lead mark the same; the biggest app.json 38.5 MB to 0.47 MB,
  3.0 MB to 103 KB compressed), and in Chrome the Visitors list and flow (7, 30 and 90 days),
  Funnels and the drawer drew the same text as before.
- **A release no longer makes every browser download all of the dashboard's code again
  (SKALD-102).** Every code file's address carried one version, a hash of all ~350 files, so a
  release that changed one line gave every file a new address and every browser downloaded all
  of them again: 17 s from India on 11 Dec 2026, for every user after every release. Now each
  file carries its own version: a stylesheet's is a hash of its bytes; a module's also covers
  the versions of the modules it imports, which are written into it; and the screens opened on
  demand are looked up in a small `module-versions.js` that main.js imports first, so they do
  not tie the whole app together. The files are written in the order they import each other. A
  one-file change now moves that file's address and those of the modules that import it (a
  median of 13 of 318 modules). Who: everyone opening a dashboard after a release. Do: nothing;
  the first visit after this release downloads the code once as before. Checked:
  `tests/test_webapp.py` (two installs that differ in one module, one stylesheet or one screen
  opened on demand: only the expected addresses change; every import carries its file's version;
  the write order; every installed module passed `node --check`, run by hand); in Chrome on a
  local demo served with DEPLOY.md's cache rules, a reload after a change to one Overview module
  fetched 16 code files, where the code before fetched 329. Also fixed: an import whose list
  ends on a line starting with names (`  a, b } from "../hook-key.js"`) got no version, so that
  module was loaded a second time, unversioned.

### Fixed

- **The morning run tries a step again when another process holds the history file, and says who
  held it (SKALD-94).** On 8 Dec 2026 the daily run failed with "database is locked" for two
  sites, one at `collect` and one at `audit`, although each write already waited 30 s
  (SKALD-76): from 14:17 to 14:24 UTC another process kept reading the history for longer than
  that, and in rollback-journal mode a write cannot commit while anyone reads. Their daily mails
  and recounts for 7 Dec were lost (no figure: close-day had stored and audited the day at
  00:20). Now the steps that only count and store (`check`, `collect`, `audit`, `dashboard`, and
  the in-page events) are tried again after 60 s and then 120 s, holding nothing in between; a
  mail or a call to another service is never tried again. Once one step has used up its tries,
  later steps of the same run try once, with no pause, so a long hold cannot add four and a half
  minutes for every site; the log says so in one line. Each give-up, a skipped prune and a
  site that still crashes name the processes that held the file, from Linux's `/proc/locks` (for
  example "held by pid 11 skald.refresh_server (reading)"; once per crash), so the next one can
  be fixed at its source. Linux writes one process's touching locks of the same kind as one
  line, so each line is read by both its ends: a writer in its last commit is "writing", not "waiting for readers"
  or "reading" (`/proc/locks` samples with merged lines in the test). runs.json now records the
  step a crashed run stopped at. The failure mail named the install's first site, which had run
  fine; it now names the sites that failed and their step
  ("<site> (at collect) and <site> (at audit)"), from each site's own record: only the sites the
  install runs now, by their name (not their folder), and not a site waiting for its first log
  lines or one held or taken out that still has an old record. The mail's "Why" line reads
  the same sites, so such an old record no longer turns a withheld day (no mail) into a
  "left no record of this run" mail. Who: every install
  with more than one site, or a busy history file. Do: nothing. Checked:
  `tests/test_lock_again.py` (a real reader holding the file past the writer's wait, then gone:
  the second try stores the audit) and `tests/test_failmail.py`; the 8 Dec logs and a read-only
  lock watch on the live server.
- **A Your tools sync checks Clarity's page drawer on the sync's own day.** The second road
  for Clarity's pages (SKALD-71) read the last 14 days up to the machine's date, not up to the
  day the sync asked for, so a sync for an earlier day checked no pages, and
  `tests/test_yourtools_clarity.py` (`Sync.test_kept_day_by_day_and_rechecked`) has failed on
  master since mid-December. The sync now hands its clock to that check. Who: a sync run for an
  earlier day; the daily sync asks for today, so its figures do not change. Do: nothing.
  Checked: that test, which failed before the change and passes now.
- **A Search Console history download that stopped no longer says "Syncing" for ever
  (SKALD-104).** On one site, Settings › Leads & tools › Search Console & Bing has said
  "Syncing the history (16 months): 9 of 70 weeks..." since 15 Nov, with 84 days stored instead
  of 16 months. The download had ended on "database is locked" (another job was writing the
  history file), and that error was not caught, so the state stayed "running" and nothing tried
  again. Now the sync waits up to 30 s for a busy history file and tries a week up to 3 times,
  20 s apart. A download that still stops is kept as failed with its reason. The next sync
  resumes it by itself (3 times), fetching only the weeks older than the oldest stored day, and
  the card has a **Resume** button (`search sync --resume`). Each resume counts as soon as it
  starts, so one that fails before its first week (a revoked key, a busy file at plan time) or
  finds no recent data still uses up a try, and Resume shows after 3; a Resume pressed while
  another sync of the site runs is kept and done by the next sync. A download left "running" by a
  process that died is shown as **History stopped** at N of M weeks, not "Syncing", and the
  pages stop polling for it. While the first download runs, the card says "Getting the
  history now", not "Not synced yet". No figure changes. Who: sites whose history download
  stopped (one on production on 11 Dec, of 17 connected). What to do: nothing; the next sync
  after the upgrade resumes it. Checked by tests/test_search_history_104.py (a busy file waited
  for, a file that stays busy recorded as failed, the resume asking only older weeks, a dead
  process's "running", the try limit and Resume, a resume failing on its key 3 times, a Resume
  that met a running sync), tests/js/live.mjs and test_connect_check.py
  (the words), test_search_api.py (Resume), each site's search state on production (read only),
  and a local container in Chrome.
- **Leads & tools says why a tool stopped, and what to do (SKALD-105).** On one site, Vercel
  Web Analytics has failed every 6 hours since 15 Nov with Vercel's own answer "Web Analytics
  is not enabled for this project". The row said only "Not answering", the set-up line said
  "Check its key" (the key was fine), and the details said "Vercel refused the question as
  asked". Now that answer reads "Web Analytics is off for this Vercel project. Turn it on in
  Vercel: open the project › Analytics › Enable.", and a failing tool's row and set-up line show
  the tool's own reason and fix (GA4's "no access to property … add it as a Viewer", and so on)
  instead of "Not answering" or "Check its key". A lead hook whose every real delivery was
  refused now says "no lead has ever arrived" first, then the last refusal; it named only the
  refusal before (two sites on production, each with one refused delivery and nothing kept).
  "Never" is decided over all time (any delivery taken in, or any kept lead that is not a
  test), not the last 50 deliveries, so a run of refusals after a rotated key does not hide the
  leads a hook brought before.
  No figure changes. Who: sites with a failing tool or a hook that never kept a lead. What to do:
  nothing; the Vercel words appear after its next sync. Checked by tests (test_yourtools_vercel,
  test_setup_items with the page's twin, tests/js/connect.mjs, test_conversions_hooks with 60
  refusals after a kept lead), each
  site's tool and hook states on production (read only), and a local container in Chrome.
- **A lead the script tag counted says why it has no name (SKALD-108).** On Leads & sales ›
  Leads, contact forms and bookings counted by the script tag showed "–" for Name and Email
  with no reason, so people thought names were lost. The tag never reads what people type, and
  no access log holds a form's body. For owners and admins, such a lead's details now say "Not
  sent: the script tag never reads what people type." with a link to the way to send names:
  the lead dialog, which starts on the way that fits the site (the WordPress plugin, the lead
  hook), or the booking tools for a booking. Viewers see no names, so no note. No figure
  changes. Who: sites whose leads come from the script tag. What to do: nothing. Checked by
  tests/js/lead-noname.mjs and in a local container in Chrome.
- **Leads days withheld on a site whose script tag sends form events (SKALD-95).** With visitor
  IDs on, Leads & sales showed "6 of 30 days recorded" and called each other day withheld:
  "the second count disagrees". The second count keeps its own day counts of the script tag's
  conversions in a file beside the history, and every site of an install wrote to the same file.
  The last site checked wrote its days over the others', so a site whose tag sends no form events
  gave every other site zeros. Each site now has its own file
  (`conversions-audit.<site>.json`); the old shared file is no longer read, and each site counts
  its days again from its own beacon spool, which is kept 400 days. Who: installs with more than
  one site where a site's tag makes conversions. What to do: nothing; the days come back on the
  next dashboard build. Checked by a test with two sites in one history folder, which gave `{}`
  before the fix, and against the live symptom (only the two sites with script-tag conversions
  were withheld).
- **Leads: a period with withheld days no longer says "No new leads" and hides its list
  (SKALD-96).** On one site, Leads & sales › Leads on 7 days said "0 leads · 1 of 7 days
  recorded, the others not recorded" and "No new leads in the last 7 days", with no list,
  while Yesterday and 30 days listed that week's leads (66 rows). Six of the seven days were
  withheld (their second count disagrees), so the figure counted only today, which had none
  yet, and a figure of 0 replaced the list. Now the list is always drawn when a day of the
  period is withheld; "No new leads" shows only when no day is withheld (days never recorded
  still hold no rows, so they keep it). The words say what each day is: "1 of 7 days verified,
  6 withheld (the second count disagrees), never zero", not "not recorded". The line under the
  figure (Leads and Summary) no longer calls withheld days "whole days, verified": "Fri 4 Dec
  to Wed 9 Dec: 6 days withheld (the second count disagrees), not verified". The empty state's
  30-day and all-time figures say on how many days they count when some are withheld ("counted
  on 17 of 30 days (13 withheld)"). The figures themselves do not change. Affects every site
  with a withheld lead day; nothing to do. Checked by tests/js/leads-period.mjs (withheld,
  mixed, never-recorded and partly withheld 30-day cases).
- **Leads & tools no longer says the script tag is failing while its events arrive (SKALD-98).**
  On three sites, Settings › This site › Leads & tools showed "Script tag on your pages: Failing,
  the last event came 24 days ago" (49 days on one) while the tag sent events every few minutes.
  The check took the last file in the tag's spool folder by name, and the page-opening files
  (`opens-<day>.jsonl`) sort after every day file (`<day>.jsonl`), so it read the date of the
  last page-opening file, which on these sites was weeks old. It now takes the newest file by
  time, of either kind; a tag that is really quiet for 48 hours is still flagged. Only the
  check's line changes: no figure, no count. Affects every site with the script tag; nothing
  to do. Checked by tests/test_doctor_script_tag_98.py (red before the fix), by the old and new
  check on every live site's spool file names and times (read only: three go from Failing to
  OK, none the other way), and in a local container in Chrome (Failing before, Connected after).

## 2.63.0 (2026-12-09)

Site › Not found shows who asked for each missing address; organisation owners and admins add
their own internal addresses; Overview's day chart names each dashed line (SKALD-93, SKALD-92,
SKALD-91).

### Upgrade

- **Back up first** (`docker exec skald skald backup`), and keep a copy off the server: this
  release changes the schema.
- **Schema:** `conversions.sqlite` schema 12 (two new tables for Not found, `nf_rows` and
  `nf_days`; the upgrade copies the file aside as `.v11.bak` first). History does not change.
- **No recount, no setting.** Days before the upgrade have Not found counts only; who asked is
  kept from the upgrade on, and only while `privacy.keep_ips` keeps addresses.
- **No nginx change:** `people/*` is already routed.

### Changed

- **Overview's day chart names each dashed line (SKALD-91).** With Compare on, Overview ›
  Summary's chart "Visitors, pages read and leads, by day" draws two dashed lines, one blue
  (visitors) and one green (pages read), but its legend had one grey "Previous period" entry,
  so people could not tell which dashed line was which. The legend now has one dashed entry per
  line in that line's colour, "Visitors, previous period" and "Pages read, previous period" (the
  tooltip's words; "last year" or "B (dates)" for the other kinds), and the chart's "?" says the
  dashed lines are the compared period's dates, day by day. A custom B now reads "B (…)", not
  "b (…)", in the tooltip. Bar charts with one grey dashed total keep their single entry.
  Affects everyone who compares; nothing to do. Checked by tests/js/compare-legend.mjs and in a
  local container in Chrome.
- **Organisation owners and admins add their own internal addresses (SKALD-92).** Settings ›
  This site › Site › Internal traffic showed no **Add an address** to an organisation's owner or
  admin. Only an install admin could add, because every entry applied to every site of the
  install. An owner or admin of the organisation could not keep their own office out of their
  visitor figures. Now they can add, pause, edit and delete addresses for their organisation.
  Each such entry applies to that organisation's sites only, including sites added later, and
  never to another organisation's. Install-wide entries and config.yml lines stay with install
  admins, shown locked to others. An admin who sees only some of the organisation's sites gets
  read-only rows, and answers never reveal hidden lines. A locked row and a refused change say
  the caller's own reason: an organisation's row names its sites and who may change it, a
  limited admin is told they see only some sites, a viewer that the list is for admins (the
  local audit found "only an install admin" on all three). Each row says where it applies, and the limit of 50 counts
  per organisation. The classifier, the "our own traffic" box, the audit's own road and the
  chart markers all apply the same scope. As before, an entry applies from the moment it is
  added, and stored days are not recounted. Affects installs with team accounts; nothing to
  do. Checked by tests/test_ours_org.py (HTTP, counting, audit, markers, limits),
  tests/js/set-parts.mjs and a local container.

### Added

- **Site > Not found: who asked for each missing address (SKALD-93).** Not found showed
  only counts per address (People, Search engines, AI), so nobody could tell a real visitor
  from a bot that looks like a browser, or from their own team testing. Each row of **Old
  addresses still asked for** and **Each broken path** now has a **Who asked** button
  (owners and admins). It opens every 404 and 410 answer for that address: the time, the
  address and country, the browser or bot, what Skald counted it as and the rule that
  decided it, where it came from, and the status, with a summary by who asked. Scanner
  probes are never kept. The rows live in `conversions.sqlite` (schema 12: `nf_rows`,
  `nf_days`), never in history, only while the site keeps visitors' addresses
  (`privacy.keep_ips`), for `privacy.keep_days`, pruned and forgotten with the kept visits.
  Read through the helper's `people/notfound`, each read written to the audit log. Second
  count: `audit_nf_kept.py` recounts each whole day's 404s and 410s from the raw log, with
  their addresses, against the kept rows. **What to do:** nothing; the conversions file is
  upgraded by itself (a `.v11.bak` copy first). Days before the upgrade have counts only.
  Checked by tests (capture, privacy modes, forget, prune, the day's cap, the route's
  roles, the audit catching a swapped address and a lost row, the drawer).

## 2.62.1 (2026-12-02)

Log posts no longer fail with "Too many open files" (SKALD-87).

### Upgrade

- **Back up first** (`docker exec skald skald backup`). **No schema change, no recount, no
  setting.** Nothing to do: the helpers raise their open-file limit by themselves, and the
  image's own nginx takes more connections. Behind your own nginx, nothing changes.

### Fixed

- **Log posts no longer fail with "Too many open files" (SKALD-87).** On the live install the
  helper that takes log posts (shippers, Vercel and Netlify drains, Cloudflare Worker records)
  hit its limit of 1,024 open files for 3 to 5 seconds at a time, during live rounds and the
  daily run: on 1 Dec 2026, 83, 115 and 32 posts failed in three bursts, with "ingest: failed
  (OSError: [Errno 24] Too many open files)" and "(OperationalError: unable to open database
  file)", and two dashboard requests failed with them. Older versions did the same: their log
  said only "ingest: failed (OSError)". A post that failed was not kept unless its sender
  tried again. Why: every post waits for one lock per organisation (its daily byte count,
  written with an fsync) and one per site, and it held its accounts database open (two
  files) while it waited; when the disk was busy, a few hundred posts queued up and filled the
  1,024. Now:
  - a post closes the accounts database before it waits, so a waiting post holds one file
    (its connection), not three;
  - the organisation's byte count is written without an fsync (it is a soft daily cap; each
    site's log and state keep theirs), so one site's slow disk write no longer holds up every
    other site of the organisation;
  - the helpers raise their open-file limit to the container's hard limit (at most 65,536)
    when they start;
  - the image's nginx takes 4,096 connections a worker (was 512; it logged "worker_connections
    are not enough" in the same burst).
  Affects installs that take log posts. Nothing to do: the next image carries it. Checked:
  tests (no accounts connection open at the locks, for a shipper's batch, a repeated batch, a
  Vercel drain and an edge record; the limit; no fsync on the count; nginx), and 100 posts held
  at the organisation's lock: 3.0 open files each before, 1.0 after.

## 2.62.0 (2026-12-01)

A page's drawer tells one story: its figure equals its row and follows Traffic's filter, and
its Google Search part follows the period and draws unknown days honestly (SKALD-81,
SKALD-77); searches written with search operators are marked likely automated (SKALD-77);
"More countries" is one searchable list (SKALD-78); the live round is about three times faster
and "Today" is never yesterday after midnight (SKALD-80); a busy history file no longer stops a
site's morning run (SKALD-76); page update marks are page updates, not a sitemap re-dating
hundreds of pages (SKALD-82); robots.txt and the sitemap are read from the site's other host
when www cannot be reached (SKALD-85); and Data quality, the tools sync and four screens stop
giving false alarms (SKALD-79, SKALD-84, SKALD-86).

### Upgrade

- **Back up first** (`docker exec skald skald backup`). **No schema change, no recount.**
- From the next Search Console sync on, every page Google gives is kept for the days it
  fetches (it was each day's 300 most clicked): about 7 MB a month more across 14 sites. Days
  already stored keep their 300.
- Nothing else to do: no setting, no nginx change.

### Fixed

- **A busy history file no longer stops a site's morning run (SKALD-76).** On one install
  the history file had grown to 1.4 GB, and on 30 Nov the morning run lost three sites to
  "database is locked": the live count, the reports and the dashboard helper were reading
  the file while the run wrote, and Skald gave up after SQLite's default 5 seconds. On two
  sites the prune of old journeys, at the start of the day's collect, failed and nothing
  caught it, so the whole run stopped: no recount of the day with its late lines, no audit,
  no daily mail. On the third the day's in-page events were not stored and the retention
  recount could not read its stores. The day itself was safe, stored by the midnight
  close-day.
  - **Changed:** the jobs that store a day (`run-daily`, `close-day`, `collect`, `backfill`)
    wait up to 30 seconds for the history file, their leads audit too; everything else
    (the dashboard helper, the live count, the search sync) keeps 5 seconds, so a page
    never hangs. While a day's job waits to write, a dashboard page can fail for a few
    seconds and needs a reload, where before the morning run failed. A prune that still
    finds the file locked or busy is skipped with one line ("prune journeys: ... skipped,
    the next run prunes") and the collect goes on; any other error (disk full, a read-only
    file, a missing table) still stops the run and mails. The ingest helper's failure line
    now gives the error's message, not only its type.
  - **Who:** every install, most of all a large one. **Do:** nothing. Nothing is
    recounted; a day hit before the upgrade can be collected again by hand.
  - **Checked:** tests (a real lock held by another connection skips the prune and leaves
    the file usable; the day is still stored and verified; a broken file or another error is
    not hidden; the waits per command, the leads audit's too; the ingest line), and a local run against a lock held for 8 seconds:
    the old code stops the collect, the new one waits and stores the day.

- **Data quality: no more false alarms from jobs that are off, or from a daily backup read as
  "every 23 minutes" (SKALD-79).** Seen on 1 Dec 2026 on every live site: Site › Data quality's
  **Scheduled jobs** showed Page speed and Heartbeat in red as "never ran", and the line above
  the days always said "2 scheduled jobs are late, failed or never ran", though no site has
  either one set up; so a real failure, such as a failed daily run, sat among two that were
  only off, and the warning was easy to ignore. Both jobs are optional. Now one the site's
  config does not ask for reads **off: not set up** in grey, with how to turn it on under the
  table, and is not counted in that line. One that is set up and has never run still reads
  "never ran". Page speed is set up when `pagespeed.enabled` is on, or unset with a
  `pagespeed.base_url` (the daily run's own rule, now shared); the heartbeat when `ours` has
  an entry labelled `report.heartbeat_label` (the weekly mail's uptime rule). The same
  **History backup** row read "every 23 minutes (measured)" for a job that runs once a day:
  a gap over six hours counted as a stopped server and was dropped, so every real day-long gap
  was lost and only backups run by hand minutes apart during deploys were measured (Crawler
  address lists measured 190 minutes the same way, in the CSV and over MCP). Now a gap counts up
  to three times the job's plan (at least six hours), and a gap shorter than half the plan is an
  extra run, not the job's rhythm: both read **daily**. "Late" is unchanged: a job planned daily
  is late after two days without a success, and only a plan under an hour (the live count, the
  alert check) is widened by its measured round. Site › Speed no longer says page speed is on
  by default when the site's hosts are set: the daily run tests only with `pagespeed.enabled`
  (or a `pagespeed.base_url`). The MCP's `site_health` lists an
  off job as `runs_off`, apart from `runs_never_ok`. `skald doctor` reads only the daily run
  and needed no change. Affects every site; nothing to do, and nothing stored changes (old
  short gaps in `runs.json` are left out when read). Checked with tests
  (`tests/test_quality_jobs_off.py`, `tests/js/quality-jobs-off.mjs`) and on a local copy.

- **The tools sync no longer exits 1 on every run because of one long-known refusal
  (SKALD-84).** The scheduler's `tools sync` (every 6 hours) ended with exit 1 on every run (every
  run in the container log kept, 28 Nov to 1 Dec, and likely since 15 Nov). The cause was two
  site connections that the tool itself refused, one since 15 Nov and one since 23 Nov: Web Analytics switched off in a Vercel project, and a Google
  Analytics property its robot could not read. So a new, real failure would have looked the
  same as every other run. Now the tool's own refusal (a key it refused, or an HTTP error from it) with the same
  words for 3 days is **known**: it no
  longer counts in the scheduler's exit code, and its log line says `STILL FAILING since <day>
  ... (known; not counted in the exit code)`. Skald still asks it every time, so it recovers by
  itself once the owner fixes the tool. Settings › Leads & tools still shows it failing, and
  `tools status` adds "known since". A different refusal, a good answer, or connecting the tool
  again starts the count afresh. A failure on Skald's side never becomes known: an answer Skald
  cannot read, a secrets file others can read, or no answer at all. Asking for one tool by hand (`tools sync <tool>`) still exits 1
  on any failure. The mails are unchanged: one per run of failures. This affects installs with a
  connected tool that keeps failing. Nothing to do: a failure already running when this is
  installed becomes known 3 days after its next try. Checked with tests
  (`tests/test_yourtools_known.py`) and in a local container on a copy of the live data, with
  Vercel's real "not enabled" answer replayed through the real Vercel code (no network): exit 1
  for 3 days, then 0 with the STILL FAILING line, and the site's Leads & tools still showing
  the tool as Failing.

- **The live round is much faster, and "Today" is never yesterday after midnight (SKALD-80).**
  The live count is planned every 2 minutes, but on the live install a round of its 23 sites
  took 8 minutes on 28 Nov, 10 on 30 Nov and 12 on 1 Dec, slower each day. So "Right now" and
  today's figures were up to 12 minutes old for the sites late in a round, and just after
  midnight those sites still showed yesterday as "Today" (on 1 Dec at 00:12 New York, one
  site's Overview said "Today, 30 Nov, 00:00 to 23:56" and its Leads "Mon 30 Nov (today, so
  far)"). Timed step by step on a copy of the live data (26 Nov) with today's logs at their real
  size, **one query took over half the round**: the second count of the conversions page
  (`audit_conversions_page.py`) joined every finished lead with every visit's form times, and
  SQLite worked those form times out again for each lead. On the site with the most visits that
  was 45 seconds on every live run, and it grew with each day's visits. The form times are now
  worked out once (`MATERIALIZED`, SQLite 3.35 and later, which the Docker image has; older
  SQLite runs the query as before): 0.03 seconds, the very same counts. Also:
  - **One line per site in `live.log`** says where its run's time went: `live time
    shop.example: 11.3 s; snapshot 4.6, save 0.2, after 0.0, redraw 6.4 (todos 0.9,
    insights 0.5, search 0.5)` (the log read, the files saved, the checks after it with their
    slow parts, and the redraw with its three slowest data files). The next slow round shows
    its cause.
  - **Each site counts up to the start of its own turn**, not of the round: the last site of a
    round no longer reads "now" as of minutes ago.
  - **search.json's Search Console part is kept between live runs** (`search-part.json` in each
    site's state folder) while the stored Search Console days are the same; the six-hourly
    sync that stores any day makes it again. It was a sixth of the redraw; the file is the same
    byte for byte.
  - **After the site's midnight, before its first count of the new day**, the pages say "No
    count yet for today (1 Dec); yesterday's last count was at 23:56" instead of calling
    yesterday "Today", and a Leads & sales period ending yesterday no longer says "today, so
    far". It is said from 5 minutes past the site's midnight (a reader's clock a few minutes fast
    does not end the day early), and only for a site with a live count that day (a paused site, or
    an install drawn only by the morning run, has none coming). The public demo, whose figures
    stay on the day it was built, never says it.

  Who it affects: every install, most those with many sites or many leads. Nothing to do; the
  first live run after the upgrade writes `search-part.json` beside each site's state.
  Checked on a copy of the live data (26 Nov, 23 sites, today's logs at their real size): a
  full round went from 157-160 seconds (the code before) to 52-59 seconds on a laptop, about
  three times faster (the live server is about four times slower than the laptop: about 12
  minutes before, about 4 expected now; the new `live time` lines will say). The code before and
  after drew the same 1,098 data files with the same figures (only run times and the measured
  live interval differ); `audit --live` matched on all 23 sites (529,018 figures); the
  conversions page recount gave identical counts with and without the change. New tests:
  `tests/test_live_speed.py`, `tests/js/day-over.mjs`.

- **robots.txt and the sitemap are read from the site's other host when the www one cannot be
  reached, and a web page at /sitemap.xml is said plainly (SKALD-85).** Skald asked only the www
  host. On a site whose www name has an HTTPS certificate that does not cover it, robots.txt and
  /sitemap.xml both failed, so Crawl health, Crawler rules and page dates stayed empty, although
  the bare name answered fine. Now the www host is tried first, then its bare twin, then the
  site's other hosts (at most three), but only when a host cannot be reached at all (a bad
  certificate, no answer, a name that does not resolve): a 404 or a web page is the site's own
  answer. A host found unreachable is not asked again in the same read: a sitemap that
  robots.txt names on it is read from the next host at the same address. The tab names the host
  that answered, and page dates read the pages from the bare host only when the www one could
  not be reached. A missing robots.txt (a 404) still reads as "no robots.txt, every crawler may
  read" on AI-ready: the HTTP code is now kept as data beside the words. A site
  that answers /sitemap.xml with its home page used to show "a DOCTYPE or ENTITY, refused",
  twice, with Python type names; it now says "/sitemap.xml answers with a web page, not a
  sitemap: the site has no sitemap there". Every robots.txt and sitemap error is shown once,
  in words. A real XML DOCTYPE or ENTITY is still refused. Affects sites whose www name fails;
  nobody needs to do anything: the next hourly try reads them. Checked with tests
  (`tests/test_site_hosts.py`), an independent review (all findings fixed), and on a local copy
  of real data against the two live sites, with the sitemap's pages counted again by hand.

- **A page's "updated" marks are its updates, not the sitemap re-dating every page
  (SKALD-82).** On one site a page's Google Search chart showed 8 update marks in a month,
  7 of them only the sitemap's. The site's sitemap plug-in re-dated 160 to 330 of its 370
  pages on one day, several times a month (a theme or cache rebuild), and the first day
  Skald read the sitemap counted as an update for every page. The charts said "the page was
  updated" on those days, and the drawers' "before and after each update" measured them.
  - **Changed:** the first sitemap date Skald saw for a page is where its history starts,
    never a mark, and a later sitemap date older than it is no update either. A day on
    which the sitemap changed at least 10 pages, and at least 5% of the pages it dates or
    100 pages, is one "re-dated many pages at once" day for the site: no page is
    marked for it, and the page drawer says it once under the chart. A date the page itself
    gives (structured data, meta tags, a date tag) is always a mark, the sitemap joining
    it on the same day. A day only the sitemap gives is now a lighter mark whose hover
    says "sitemap only" and how many other pages changed that day. One rule
    (`redates.py`) for every source: the page dates' rows (the sitemap history copied in
    and every later read) and the sitemap history alone (a site without page dates; new
    `lastmod_marks` in page_index.json, and `meta.redates`). Nothing kept is changed or
    dropped: Pages by publish date still shows the sitemap's latest date.
  - **Who:** every site with a sitemap, most of all one whose sitemap plug-in re-dates
    pages in bulk. **Do:** nothing; page_index.json is rebuilt by the next dashboard run,
    and the drawers read the stored dates when opened.
  - **Checked:** new tests (`tests/test_redates.py`: the baseline, the thresholds, a cut
    history, both sources, the drawers' update days, page_index's re-dated days, and both
    audits catching a mark on a re-dated day), the browser test of the marks and their
    words, and the second roads (`audit_page_dates.py`, `audit_lastmod.py`) re-deriving the
    marks and the re-dated days by their own code, sharing only the thresholds. On a
    copy of real sitemap histories the rule leaves the bulk days unmarked and keeps edits
    of a handful of pages.

- **Four small display bugs (SKALD-86).** Seen in a read-only sweep of the live dashboard on
  1 Dec 2026. Who is affected: anyone reading these screens. What to do: nothing. Checked with
  unit tests for each, and on a local copy of the live data in Chrome.
  - **Security › Is anything exposed?:** the Checked column printed the word "null" on every
    "Can't tell" row for owners and admins. It is now empty there; rows that can be marked keep
    their button.
  - **Traffic › Visitors:** "Typical visit (the median): 1 page over under 1 s" now reads
    "1 page in under 1 s".
  - **Leads never connected:** on a site no lead has ever reached (no first day in the
    conversions data), the site picker said "not recorded for today yet" every day, and
    Overview's Leads tile said "covers 0 of 7 days (the others not checked)". Both now say
    "No lead has reached Skald yet", and so do the Today and Live tiles. Days before a site's
    first lead read "recorded from <day>". A day not checked yet keeps the old words.
    `sites.json`'s `today` gains `leads_note`.
  - **Overview › From your tools › Calendly:** the headline put "Canceled" for the whole 150-day
    window (90 days back to 60 ahead) beside "Booked, last 7 days", so 22 cancellations read
    against 4 bookings. A new count, **Canceled, last 7 days** (`canceled_7d`, by when the
    meeting was canceled, the same days as `booked_7d`), takes its place in the headline. The
    window's count stays in the drawer. It is counted a second way in the tools' recheck. It is
    NULL, never 0, when a canceled meeting does not say when it was canceled. It appears from
    each site's next tools sync.

- **A drawer's figure now equals its row, follows Traffic's filter, and never shows an uncounted
  day as 0 (SKALD-81).** On Traffic › Pages with 7 days and a country picked, one page's row said
  2 visitors (that country only) while its drawer said 4 under "Per day" and 5 under "Over the
  period" (both every country: the drawer ignored the filter), and the three numbers came from
  three different counts. Just after midnight, with Yesterday not counted yet, the drawer said
  "0 Visitors" with an empty chart and the country chip said 0. Now:
  - the drawer opens on the value's figure, **the same number as its row** on Pages, Places &
    devices, Sources and AI & bots › Assistants, from the row's own count: the period's totals,
    or with the filter on the same crossed figures the tab shows (Compare's B in the same
    answer). Opened from a list that counts something else, it says which tab lists the
    figure. A value below a folded or cut list is "not known", never 0;
  - the filter holds only on its four tabs (not a page's story or another section, though the
    address keeps it); there, the period's crossed visits, the visits and the requests keep
    only the matching ones. "Per day" (history keeps each breakdown on its own), Google Search and
    Microsoft Clarity say on the part that they are every visitor's. A page read has no
    filtered figure (page views are not kept by country, source or device), and says so;
  - "Per day" is labelled a trend; when the period's crossed figures count a few more visits
    than the headline, the drawer says why;
  - a period with no counted day shows the tab's own "not counted yet" words and **Show today so
    far**, never a 0 or an empty chart; the filter's chips show "-" and "not counted yet for this
    period";
  - Today with the filter on no longer adds an unfiltered "Visitors, today so far" line;
  - wording: one day reads "Mon 30 Nov", not "30 Nov to 30 Nov"; "not counted yet" (or
    "withheld", "a partial day", "before history begins") instead of "0 whole days recorded,
    1 not"; "this day is not whole and verified yet" instead of
    "only 0 of this period's 1 days".
  Affects everyone. Nothing to do. Checked: a JS test drawing the real tabs and the real drawer
  (row = headline, filter off and on; Places, assistants, Today with the filter, a tab and a
  page story the filter does not hold on; folded and cut lists; Yesterday not counted; the
  chip), an independent code review, the full test suite, and a local copy of production data
  in Chrome.

### Changed

- **Traffic's shared filter: "More countries" is one searchable list, not a wall of chips
  (SKALD-78).** On a site with many countries, "More countries (116)" opened all of them as chips,
  about 14 rows that pushed the tabs far down, and most had no visits in the period (101 of 116
  on one site), listed A to Z among the few that did. Now the button opens a panel under the
  Country row, over the page and with its own scroll: a search box that finds a country by name
  or code ("ger", "DEU", "United K"), then the countries with visits in the period, most first,
  then the ones with none, apart and A to Z, still pickable. Where a day's list folded its tail
  into "(all others)" (each day keeps its top 25 countries by name), that second group says
  "not counted by name", never "no visits". The button says what it holds ("More countries (15
  with visits)"). A pick sets the filter as a chip does. Arrow keys, Enter, Esc and Tab work, a
  screen reader hears each country with its visits, and on a phone the panel is full width.
  Affects everyone who uses the Traffic filter; nobody needs to do anything. Checked with tests
  (`tests/js/more-countries.mjs`), a headless-Chrome audit on a local copy of real data (two
  sites, light, dark and 390 px), and the list's counts recounted from the history database.

- **A page's Google Search figures follow the period, and a day not known is drawn as such
  (SKALD-77).** On Traffic › Pages, a page's drawer showed its Google figures over 28 days
  whatever the period bar said (Today, Yesterday and 7 days too), and for a small page most
  days were missing (15 of 28 on one site's page): the chart showed scattered bars and pieces
  of the position line, and the KPIs were sums over the known days with only a note under the
  chart. Cause: the search sync kept each day's 300 most-clicked pages; a small page fell
  below that on most days. Now:
  - the sync keeps **every page** Google gives each day (up to 25,000). Measured on a copy of
    the production data: nothing more for a site with under 300 pages, up to about 90 KB a
    day for a site with about 1,300; about 7 MB a month over the 14 sites. Days synced before
    keep their 300, and no backfill is run;
  - the section follows the period bar. When the period ends after Google's newest day (Google
    has no today and is two or three days late) it shows Google's newest days of the same
    length and says so, with the dates of the days before it is compared with. "Its searches"
    and "Its countries" cover the same days;
  - a day not known is a hatched strip, never 0; the position line joins the known days with a
    thin dashed line; the KPIs say "Over 13 of 28 days", and no change against the days before
    is shown unless both sides are whole;
  - the chart has a legend (impressions, average position, provisional, not known, page
    updated), round ticks (0/10/20/30, not 0/24/47), a titled position axis with three labels
    or more, ◆ update marks above the plot instead of round handles on the zero line, and each
    day read out to a screen reader;
  - under its searches and countries a line says how much of the page they add up to (13% of
    one page's impressions for its searches);
  - when Google gave the page under more than one address (http and https, www and none) the
    drawer lists them, which explains a drawer total above Traffic › Search's row for one
    address. Traffic › Search › Pages says each row is one address;
  - with a Country, Source or Device filter on, the section says Google's per-page figures are
    not split that way; "Its countries" shows the picked country alone.
  Affects everyone with Search Console connected. Nothing to do. Checked: unit tests, a JS
  test of the drawer, `audit_search_pages.py` (new recounts: each address, and what the
  searches and countries add up to), an independent code review, and a local copy of
  production data (audits: 0 problems on 14 sites).

- **Searches written with search operators are marked likely automated (SKALD-77).** A page's
  "Its searches" listed `-site:facebook.com -site:fb.me ... ("brand.com" or "branddotcom")`, a
  brand-monitoring tool's search, as an ordinary search: SKALD-75's rules need 20 or more
  impressions and look at no operator. A third rule, **operator**, marks any search using
  `site:`, `-site:`, `inurl:`, `intitle:`, `filetype:` and Google's other operators (`before:`
  and `after:` with a date), or two quoted phrases joined by "or", whatever its figures; on
  every stored day and wherever it is listed (a page's searches too), and People only leaves
  it out. On the production copy 12 of 14 sites have such searches. A long search is shortened
  in the tables, the full text on hover, in the copy and in the CSV. Nothing to do. Checked:
  unit tests and `audit_search_auto.py` (its own reading of the operators).

## 2.61.0 (2026-12-01)

Microsoft Clarity can be connected as one of your own tools, with its figures per page beside
each page (SKALD-71); the Search drawers drill down from a page to its searches and back, with
the page's other addresses, its section links, before and after each update, and Google's view
of it (SKALD-73); Positions says whether the site is moving up and flags the biggest drops and
climbs (SKALD-74); searches that look automated are marked, with a CTR for people only
(SKALD-75); and index status no longer reads an indexed page as "not seen by Google" because of
its `#section` links (SKALD-72).

### Upgrade

- **Back up first** (`docker exec skald skald backup`). **No schema change:** Clarity's answers
  go in `yourtools.sqlite` like every tool's.
- **No recount.** Index status, the section links folded into a page and the "Likely automated"
  marks are all worked out when the stored figures are read; nothing stored is changed.
- **nginx:** the Docker image carries its own. If you run Skald behind your own nginx copied from
  DEPLOY.md, add `search-query|search-find` to the `api/(?:...)` list of the per-site route
  location (the whole line is in DEPLOY.md), then `nginx -t` and reload. Clarity's page route is
  under `integrations/` and needs nothing.
- **Outbound HTTPS** to `www.clarity.ms`, only for a site that connects Clarity.

### Added

- **Microsoft Clarity as one of your own tools, optional (SKALD-71).** Many sites Skald
  measures already run Clarity for its free heatmaps and recordings; Palak asked whether Skald
  could show it, as it shows Google Analytics and Vercel. Now a site's owner or admin can connect
  Clarity in Settings › Leads & tools with the project's **Data Export token** (Clarity ›
  Settings › Data Export, project admins only; it reads that project only). Once a day Skald
  asks Clarity for the last 24 hours: its sessions, distinct users, pages per session and the
  rest of its answer (scroll depth, rage and dead clicks...), for the site and by page, device
  and channel. They show on Overview's **From your tools** card and drawer, and for each page
  (Traffic › Pages: the page's drawer and its story, so a page opened from any list, even on a
  day with no visits yet, reaches it) as **Microsoft Clarity**: the page's last 14 days, a day not asked
  said so (never 0), with **Open heatmaps in Clarity**, **Recordings** and **Clarity
  dashboard**. Heatmaps and recordings stay in Clarity: no Clarity API gives them. Labelled
  "Counted from: Microsoft Clarity", never added to Skald's figures. Clarity is free; nothing to
  buy.
  - **Clarity's limits:** it gives only the last 1 to 3 days (so Skald keeps every day as it
    comes; a missed day cannot be fetched later), 10 questions per project per day (Skald asks
    4, once a day, and counts them: **Sync now** past the limit says to try after midnight UTC),
    1,000 rows per answer (a full answer is flagged).
  - **Framework:** a tool may now be asked less often than the 6-hourly sync (`every_hours`) and
    within a daily number of questions (`daily_calls`); the scheduler's sync skips it while fresh.
    The site check finds Clarity's project ID in its snippet and fills it in.
  - **Who:** sites that connect Clarity. **Nothing to do** for anyone else; no schema change
    (answers go in `yourtools.sqlite` as every tool's), no nginx change (the page route is under
    `integrations/`).
  - **Checked:** 33 new tests with answers shaped as Microsoft's documented sample (no
    network): the calls, the figures (text counts read as numbers, a null never 0), once a day,
    10 questions a day, every day kept, the recheck finding a changed figure or answer, the page
    drawer's days and its own second road (`audit_clarity_pages.py`, which reads the stored
    answers again by its own SQL and path parsing; a problem withholds Clarity), the route for a
    viewer, and the drawer block in the browser test (`tests/js/page-clarity.mjs`). **Not yet
    checked with a real token:** Microsoft documents only the Traffic block's fields, so every
    other figure is read by one rule (every number in Clarity's answer), not by names. The real
    field names, whether "1 day" is a rolling 24 hours or a UTC day, and a link to one page's
    heatmap still wait for a real project's token.
- **Search drawers drill down both ways (SKALD-73, GitHub #124).** On Traffic › Search, a
  page's drawer now lists its searches (each opens that search's drawer), its section links,
  the other addresses Google showed for the same searches (a language copy such as `/en-us/...`,
  an old address with the same page name, another page) with "Add them together", the 7 days
  before against the 7 days after each update of the page, its 5 most shown searches over time,
  Skald's own people from Google with a link to what they did next, Google's view of it (index
  status, canonical, Googlebot's latest fetch from the log) and a warning when its published
  date is more than 90 days from the first day Google showed it or Skald saw it. A search's
  drawer lists every page Google showed for it with each one's share, which page Google
  preferred over time (one line per page) and the days it switched. Every step is a new entry
  in the address (`sq=`), so Back walks the steps and closing the drawer leaves them all. The
  page drawer on Traffic › Pages shows the same page parts. **Why:** the drawers said how much,
  never why or what next; on one site a review page's figures were split across its old `/blog/`
  address and its `/en-us/` copy, and a comparison search's main page moved twice in November,
  and nothing showed it. **Who:** every site with Search Console connected. **Do:** nothing.
  Country and device per search are not stored (Search Console gives them only when asked per
  search), so the search drawer says so. Index status still asks about `#section` addresses
  until SKALD-72 ships. **Checked:** tests of each part and of the helper's routes; a second road
  (`audit_search_drill.py`, by SQL) recounts the section links, the other addresses, the
  searches named and before and after each update for the 10 most shown pages, and each
  search's pages and preferred page for the 10 most shown searches; on a copy of the live data
  (26 Nov) it matched on all 15 sites with Search Console.

- **Positions tell the story (SKALD-74, GitHub #125).** Traffic › Search › Positions now opens
  with "Is the site moving up?": per day (week, month), how many searches sat in the top 3, 4 to
  10, 11 to 20 and past 20, counting every search, not only the 100 tracked. The biggest drops
  and climbs are flagged, judged on the first 3 against the last 3 final days (never one
  provisional day), when a search moved 3 places or more and by a quarter or more of its
  position. Tick up to 5 rows to compare them on one chart (kept in the address); a row's chart
  draws its clicks as bars under the position line; "Search all" looks through every search or
  page of the period. **Why:** the table showed falls nothing warned about ("asana
  alternatives" from 3.0 to 21.9 over final days), and its search box covered only the 100
  shown of 2,947. **Who:** every site with Search Console connected. **Do:** nothing.
  **Checked:** tests; the second road (`audit_search_reports.py`) recounts the bands, each
  row's clicks per bucket and trend by SQL; it matched the live data copy on all 15 sites.
  The four drops in the issue are flagged on that copy; "best project management tool" reads
  2.6 to 5.9 over final days (its 39.0 and 77.0 were single provisional days).

- **Likely-automated searches are marked, with a people-only CTR (SKALD-75).** A search shown
  in bursts and almost never clicked for its position (rank trackers, AI agents running Google
  searches), or one of 9 words or more shown 20 times and never clicked, is marked "Likely
  automated" on the Search tables, Opportunities, Positions and the drawers, judged over the last
  90 days (the thresholds are in the guide). The CTR tile gives a second figure without them,
  and Positions has All / People only / Likely automated views, its top chart too. Nothing is
  deleted or hidden. **Why:** on one site "monday vs asana" was shown 559,589 times in 28 days
  with 1 click and topped the Positions table, and its CTR read 0.07%; without the 261 marked
  searches it is 0.26%. A steady search people make for another brand is not marked (it is not
  bursty). **Who:** every site with Search Console connected. **Do:** nothing. **Checked:** tests
  of each rule's edges; its own second road (`audit_search_auto.py`, by SQL) recounts the marks
  and the people-only figures every day; it matched the live data copy on all 15 sites.

### Changed

- **A page's section links are its own figures on Traffic › Search (SKALD-73).** The Search
  tab listed `page#section` addresses as rows apart, so its page row left them out, while the
  page drawer on Traffic › Pages already added them: one page, two totals. The Search tab's
  page table, Positions' pages and Opportunities' "shown most on" now add them to the page too,
  and say how many section links a page has. Only the `#section` is folded: other spellings of
  an address (http and https, www, a `?query`) stay rows of their own there, and the drawers add
  them together by path, as before. Google counts each address it shows, so a result
  that shows the page and a section link counts two impressions; the guide says so.
- The page drawer's searches list holds the 200 with most clicks (was 25); the second road
  recounts the same 200.

### Fixed

- **Index status said an indexed page was "not seen by Google yet" (SKALD-72, GitHub #123).**
  Search Console lists Google's jump links into a page's sections as addresses of their own
  (`https://example.com/review/#pricing`). Index status asked URL Inspection about each of
  them, and Google answers "URL is unknown to Google" for every section link. The answer was
  filed under the page's own path, so it became the page's newest status: an indexed page
  read "not seen by Google yet" in the page drawer and in the MCP's `search_performance`, the
  site's count of pages not seen by Google was far too high, and the day's inspection budget
  went on addresses Google can never know.
  - **Changed:** a section link is asked as its page, once (the `#...` dropped, its
    impressions counted for the page). Every reading of the stored answers leaves out an
    answer about an address with a `#`, so a page's status and the status counts come from
    answers about the page itself. Old answers stay in history, unread. When two addresses
    of one page (http and https) were answered in the same run, the https one is read, by
    the page drawer, the MCP and the audit alike.
  - **Who:** every site with Search Console connected. **Nothing to do**, no recount: the
    stored answers are only read differently, and pages never asked as themselves are asked
    in the next days within the usual budget.
  - **Checked:** tests (a page asked once whatever its section links; a newer section-link
    answer never hides the page's own; the audit finds a reading that lets one back in). On a
    copy of production history (26 Nov, read-only, 15 sites): 4,049 of 21,685 stored answers
    were about section links and every one said unknown; pages counted as not seen by Google
    fell from 567 to 3 on one site, 267 to 3 and 124 to 0 on others; no section link is left
    among the pages to ask; the audit's second road, which now also compares each audited
    page's own status, matched on all 15 sites.

## 2.60.0 (2026-11-28)

Search finds a page by its full address and by its title (SKALD-70); a click from a site that
hid its address is split out of Direct as Hidden referral, where the log records
Sec-Fetch-Site (SKALD-69); the tag counts real forms only, and Events says what Form sent
counts (SKALD-67); harmless answers are no "possible exposure", and a checked one can be
marked Not a problem (SKALD-59); Claude's fetches from Anthropic's outbound addresses are
verified again (SKALD-52); Gemini's live fetch is a named bot (SKALD-51); RiverBot is an AI
training crawler (SKALD-50); and Google AI Mode is described as it is (SKALD-68).

### Upgrade

- **Back up first** (`docker exec skald skald backup`). No schema change: the "Not a problem"
  marks get their own table in the accounts database the first time one is saved.
- **Recount yesterday for the exposure rule** (SKALD-59): right after the upgrade,
  `skald backfill --days 1 --force` and `skald audit --day yesterday`, so yesterday's possible
  exposures are judged by the new rule and the 01:00 summary does not repeat old ones; then
  `skald backfill --days 14 --force` for the days the logs still hold.
- **No other recount:** days counted before keep RiverBot under bots, a bare "Google" agent
  unnamed, Claude-User from Anthropic's outbound addresses as "claims to be", and no Hidden
  referral. The audit recounts an old day without Claude-User's lists and without Hidden
  referral, as it was counted; a manual `audit --day` of a day stored before the upgrade can
  still differ on RiverBot, the Google fetch proxy and exposures until that day is recounted.
- **Hidden referral needs one log field** (SKALD-69): after this release is running, add
  ` sec_fetch_site=$http_sec_fetch_site` to nginx's `log_format` (DEPLOY.md); edge Workers send
  it once redeployed; Caddy logs the header already. An older release does not know the field.
- **Outbound HTTPS** for two more lists: River's crawler list and Anthropic's outbound
  addresses page (DEPLOY.md). A failed fetch keeps the last good copy.
- **The tag changes** (SKALD-67): sites load the new `skald.js` from Skald itself; nothing to do.

### Added

- **RiverBot is named as an AI crawler (SKALD-50).** `RiverBot`, River's crawler for training
  and evaluating its AI models (river.ai/bot), is now counted with the AI crawlers that collect
  for training. Its addresses are checked against River's published list
  (`river.ai/riverbot.json`, fetched once a day with the other lists). A request that uses the
  name from any other address is filed under bots, as "claims to be RiverBot". It is also in
  the AI crawler controls, under River, and in `/bots.json`. **Why:** on 2026-11-23 RiverBot
  fetched robots.txt, `/` and `/install/` on one site, from an address on River's list. No name
  list held it, so Overview's "AI and crawlers now" and AI & bots counted it under "Other bots
  and scanners". It was not one visit: the live server's stored days hold about 17,500 RiverBot
  requests on 19 of its 23 sites from 30 Oct to 24 Nov, all filed that way. **Who:** every site
  RiverBot visits. **Do:** nothing. Days counted before the upgrade keep RiverBot under bots
  until they are recounted; this release recounts nothing. **Checked:** tests on both counting roads, with River's list and
  without (a real RiverBot, a fake one, a stale list, a browser agent from River's addresses).
  River's live list was read in the same format, and it holds the address seen on 2026-11-23,
  whose reverse DNS is River's.

- **Hidden referral: Direct split by the browser's Sec-Fetch-Site header (SKALD-69,
  GitHub #118).** A visit with no referrer and no campaign tag was always "Direct", mixed in
  with people who typed the address. Some of them clicked a link on another website that hid
  its address (`rel="noreferrer"`, a no-referrer policy, some Google AI Mode clicks). Modern
  browsers say so in the `Sec-Fetch-Site` request header: `cross-site` for a click from
  another site, `none` for a typed address, a bookmark or a link an app opened. Where the log
  records it, a first page view with no referrer, no tag and `cross-site` is now the source
  **Hidden referral**; the rest stays Direct. It never says which site, and it is never
  called AI Mode.
  - **Rules:** only a page view's header counts (a file or a call a page makes is sent by the
    page). Like Direct, a Hidden referral never starts a new visit inside the visit gap, so
    visit counts do not change. "Likely from AI assistants" now looks at Direct and Hidden
    referral visits (and so do leads' and conversions' likely-AI labels); "Direct, likely"
    explains the Direct row only.
  - **Where it comes from:** a new optional log field ` sec_fetch_site=$http_sec_fetch_site`
    (Apache ` sec_fetch_site=%{Sec-Fetch-Site}i`; docs/INGEST.md, "Hidden referrals"); the
    Skald Cloudflare Worker sends `fetch_site` (and the Netlify example); Caddy's JSON log
    already holds it. The Vercel and Netlify drains carry no request headers, so those sites
    stay Direct. Lines without the field read as before.
  - **Who it affects:** only sites whose log records the header, from the first day this
    release counts. Days already stored keep their figures, and the audit recounts them as
    they were counted (each new day's quality blob is marked `hidden_referral`). A Caddy log
    (one live site) already held the header: only a recount of its past days, the owner's
    call, would split them.
  - **What to do:** upgrade first, then add the field to the `log_format` and reload nginx,
    or deploy the Worker's newest copy. An older release does not know the field, and one
    written after `rid=` or a trailing `"$host"` hides them from it. On a client
    server only with the owner's go.
  - **Checked:** a second count on the audit's road (`audit_labels.py`, `audit_lines.py`,
    `audit_drains.py`, `audit_ai_likely.py`, `audit_conversions_figures.py`, written apart,
    sharing only `hidden_names.py`); new tests in `tests/test_hidden_referral.py` (every log
    shape on both roads, the label matrix, page views only, no visit split, likely-AI, a
    collected day and a live snapshot whose audits match; they fail when either road's rule
    is switched off); the full suite.

- **Find a page by its full address or its title, not only its path (SKALD-70).**
  On Traffic › Pages, the search box found a page by its path only.
  A page's title or its full address as copied from the browser
  (`https://www.example.com/blog/post/`) found nothing, because the table search matches the
  text a cell shows, and the cell showed only the path.
  - **Full address:** every table search (the Pages grids, the leaderboard, Pages by
    publish date, Search › Pages, Agent files, Not found and the rest) now also looks for an
    address on the site as its path. Its scheme and host are taken off when the host is one
    of the site's own (app.json's new `hosts`, and the site's name, each with and without
    `www.`), and a `#part` is left out. The path must start a cell, so
    `https://www.example.com/blog/` finds `/blog/` and the pages under it (as typing the path
    does), never `/en-us/blog/`, and the home address finds the home row only. `/pricing/` also finds `/pricing`. A `?query` is kept
    where a row shows the path with a query. Another site's address stays plain text. Words
    typed without the site's address match anywhere, as before.
  - **Title:** with Page dates on, the page read that finds the dates now keeps the page's
    title too: its `<title>` (never an `<svg>` icon's), else `og:title`, else its own JSON-LD
    `headline`. Entities are read, spaces folded, and a title over 300 characters is cut at a
    word. It is kept beside the dates in history (kind `title`, no schema change, every
    title kept) and fills page_index.json's `title` and the page story. The website's own
    page list still wins.
    - Pages read before this are read once more for their title, after any retries, within
      the 500-a-day limit (a large site takes some days).
    - The Pages tables show the title under the path, where known, and their search finds
      it. The cell's words stay the path, so column filters, saved filters and the CSV are
      unchanged.
    - A title the page had before and says again is shown again.
    - The page drawer shows it in its subtitle.
  - **The hint** in the Pages search boxes says "Search by path, address or title" where
    titles are known, else "Search by path or address".
  - **Second count:** audit_page_dates.py now holds each kept title (one line, folded
    spaces, 1 to 300 characters, read from the page's own HTML) and the one shown, the
    website's list first.
  - **Who it affects:**
    - Every site: the full-address search.
    - Sites with Page dates on: the titles.
    - Nothing to do. The titles fill in as the pages are read again (500 a day).
  - **Checked:**
    - Tests: title reading (the tag with entities and spaces, an `<svg>` title, og:title,
      the JSON-LD headline, a nested related post's headline never taken, a long title), every
      title kept and the latest shown, the website's list winning, the once-more read of
      untitled pages, the audit catching a wrong title and a bad row, app.json's hosts.
    - A node test runs address queries (with and without `www.` or the scheme, a fragment, a
      query, the home page, a closing "/", a title with "?", another site), a title query, and
      a site with no titles, through a real table.
    - An independent review was done, and its findings were fixed with tests: the home
      address showing every row, a title glued to the path in filters, a title going back,
      `<title>` edge cases, the order of the once-more read, and an audit gap.

### Changed

- **Gemini's live page fetch has a name: "Google fetch proxy (Gemini, Sheets, Apps Script)"
  (SKALD-51).** Asked on 23 Nov 2026 to open a page live, Gemini fetched it once with the bare
  user agent `Google` from `rate-limited-proxy-<ip>.google.com`. That address is on none of
  Google's published crawler lists, so the request was an unnamed bot under "Other bots and
  scanners" (in AI & bots › Crawlers it was a row called just "Google"). The same proxy fetches
  for Google Sheets (`IMPORTXML`, `IMPORTDATA`), Apps Script and feed readers, so the request
  cannot say it was Gemini. It stays a bot, never an AI read and never credited to Gemini,
  but under that name. It is checked by reverse DNS like Googlebot: a name in `google.com`
  that resolves back (`verify-bots` now looks these addresses up). A request with that user
  agent from an address that is not Google's is "claims to be Google fetch proxy (...)". A scanner probe
  stays a scanner. Both counts (classify.py rule 6d and the audit's judge) give the same name,
  and the "new crawler or assistant" alert skips it, because its name says Gemini.
  Group totals do not change: only the name of a bots row. Who is affected: any site Gemini,
  Sheets or Apps Script fetches; on skaldanalytics.com only the one probe request so far. What anyone must
  do: nothing. Days already stored keep the old row name (an `audit --day` of such a day reports
  that row as different until `collect --day` recounts it).
  Checked: unit tests for the rule, the DNS check on both roads, `verify-bots`, a full collect
  with the audit agreeing, the alert and Recent requests (tests/test_google_fetch_proxy.py).

- **Security: images, stylesheets, WordPress's own cron and a home page under another name are
  no longer "possible exposures"; a checked one can be marked "Not a problem" (SKALD-59).**
  The 25 Nov 2026 daily summary listed about 240 possible exposures on six WordPress sites, so
  the site developers thought their security fixes had failed. Almost all were harmless: public
  images under `/wp-content/uploads/`, theme and cache CSS/JS (on one site 21,806 answers in a
  day, since its Worker began sending files, filling the 200 rows a day lists, so a real
  exposure could have been pushed off the list), WordPress calling its own `/wp-cron.php`, and
  `/index.php` answered with the home page. Exposure rule 3 adds three harmless verdicts on both
  counts, each kept narrow so that it cannot hide a leak: `static` (an image, stylesheet,
  script or font in `wp-content/` or `wp-includes/`, never behind a script name such as
  `/x.php/a.css`, `/x.php%2fa.css` or `/shell.php.png`, and never a secret file), `own` (a
  POST to `/wp-cron.php` at the root or one folder down but never inside `wp-content`,
  `wp-includes`, `wp-admin` or `uploads`, with WordPress's own agent naming one of the site's
  hosts) and `home` (a script name such as `/index.php` within 1%, at least 16 bytes, of one
  of the 20 sizes the host answered a bare `/` with most often that day; never a search page
  `/?s=...`, whose size follows the query). A static file or own
  call no longer sets a host's fallback size. An owner or admin can now press **Not a
  problem** on a possible exposure (Security › Is anything exposed?, a row or the alert's
  link): an answer with the same status and a size within the day's tolerance opens no item,
  no daily-summary line and no site alert, and the verdict leaves it out. A path with two
  answers (compressed and not) takes a mark for each; another answer is judged again; **Check
  it again** takes the marks back. The alert's link now shows today's answer first, so an
  item opened again by a changed file is never shown as marked. Marks live in accounts.sqlite
  (`security_marks`, cleared and purged with the site's data), each one an audit-log row
  (`security.item.not_a_problem` / `security.item.check_again`); new route `POST
  settings/security-mark`, and `GET settings/security-prefs` carries the marks. Not done: a
  signed-in request cannot be told from the log (no cookie is recorded), and a site's saved
  `asset_prefixes` are not used (`/wp-content/` would also cover `/wp-content/debug.log`):
  those answers are marked instead. **Who it affects:** every site with security alerts, and
  each person who gets the daily summary. **What to do:** at deploy, recount yesterday on
  every site (`backfill --days 1 --force`, then `audit` it). A day stored before the upgrade
  was counted with rule 2, which no alert or mail reads (as in 2.21.1), so without it the old
  items stay open (SKALD-60 holds them) and the next 01:00 summary lists them all once more.
  Recount the other days the raw log still holds (`backfill --days 14 --force`) so their
  audit passes and the dashboard shows rule 3 for them. **How it was checked:** new
  `tests/test_security_harmless.py` (each new verdict and the paths it must not cover: a
  script behind a static name, a secret, a server build file, the cron path elsewhere or
  without its POST, a dump or log the size of a search page; the audit catching a changed
  verdict; one path with two marked answers; the live run and the site alert reading marks
  from the accounts file; a rule-2 day; the route by role and bad input; clear and purge),
  `tests/js/security.mjs` (sums, verdict, marks, the button by role, the alert's link); the
  fixtures moved to rule 3. An independent review, run twice, found rules too wide (a script through
  PATH_INFO, an encoded slash or a double extension counted static; `/?s=` search pages
  counted as the home page; the cron path inside `wp-content`) and smaller faults (one mark
  per path, marks left by Clear data, the alert's link showing an old answer, no cap on
  marks: a site keeps at most 5,000); all fixed and tested. Real data: 25 Nov 2026's raw logs of the six sites collected
  and audited on a local copy with master's code and with this change. Both counts agree on
  every site; possible exposures fell from 25,880 answers on 308 listed paths to 121 answers
  on 32 paths (one site: 21,806 to 56). A local install showed the mark end to end: the item
  closed, stayed closed through a live run, left the summary, was refused without the CSRF
  value or the same origin, and came back after Check it again. A release check in Chrome (28 Nov) found
  that the button saved the mark but the screen kept the row open until a reload: the
  dashboard took a redraw at the same address for "only a drawer changed". A forced redraw
  (`S.emit(true)`, which Funnels and the report's Close use too) now draws the tab again in
  place; a test covers it.

### Fixed

- **Claude's fetches for a person are counted as Claude again, not as a fake (SKALD-52).**
  When someone asks Claude to read a page, Claude fetches it as `Claude-User` from Anthropic's
  outbound addresses (the "Outbound IP addresses" on Anthropic's IP address page).
  Skald checked every Anthropic agent only against Anthropic's crawler list
  (claude.com/crawling/bots.json), which does not hold them, so each real fetch was judged
  "claims to be Claude-User": moved to bots, out of the AI figures. Seen on 23 Nov on
  skaldanalytics.com: a fetch asked of claude.ai showed as "Other bots and scanners", and AI
  assistants as none; the kept logs of the drain sites held 1,790 such fetches in about 14
  days, and every site's Claude-User figures were too low since at least 20 Oct. Now the
  daily list fetch also reads the "Outbound IP addresses" section of that page (new stored
  list `anthropic-outbound`, with its date; the last good copy is kept when the page cannot
  be read, and its "Phased out" addresses never count). It proves Claude-User only:
  ClaudeBot, Claude-SearchBot and anthropic-ai from those addresses stay "claims to be ...".
  Without a fresh copy of both lists a Claude-User claim is not called fake (not checked).
  The audit's own road reads the list itself and judges the same way, and recounts a day
  stored before this release as it was counted (the day's bots blob now says which lists it
  was counted with; `audit_rules.py`), so no stored day is withheld for it. Who it affects:
  every site that Claude reads for people. What to do: nothing; days from the upgrade on are
  counted right. Earlier days keep the old split unless recounted (`collect --day`), the
  owner's call. Not changed: Claude-SearchBot from Google Cloud addresses that neither list
  holds is still counted as a fake (an open question on the ticket). Checked: unit tests for
  reading the page (HTML and Markdown forms, phased-out, contents and script text left out,
  a changed page refused), both roads giving the same verdict for every Anthropic agent and
  state of the lists, a collected day and a live snapshot audited, and a day stored before
  the rule audited as it was counted; the real page read on 26 Nov gives exactly its two
  outbound ranges, and the addresses of the fetch seen on 23 Nov are verified on both roads.

- **Form started and Form sent counted things that are not forms (SKALD-67, GitHub #116).**
  On one measured site, Traffic › Events showed 30 Form sent in 7 days for 1 contact form a
  person really sent (the server log's form post, and Leads & sales' 1 lead). The counting
  was sound (every day checked, the audit matched); what `skald.js` called a form was not:
  - a pop-up's close button is often `<form method="dialog"><button>Close</button></form>`,
    and pressing it fires a real submit, so every close was a Form started and a Form sent;
  - focus on any button or radio inside a `<form>` was a Form started, and a picker made of
    buttons or a radio quiz was "sent";
  - the form's name was its `id`, else its `name`, else `form`, so 84 of 86 form events on
    that site were just `form` and the contact form, the close button and the picker looked
    the same.
  - **Changed:** a form counts when it carries any `data-skald` value but `off`, or else when
    it has a field a person types into (`textarea`, or `input` with no or an empty type, or of
    type text, email, tel, number, url, password, date, time, month, week or datetime-local).
    An unmarked `method="dialog"` form and a button with `formmethod="dialog"` never count; a
    marked dialog form does (a pop-up form the site's own script sends). A form with no `id`
    or `name` is named by its `aria-label`, its `data-skald` value, the path on the page's own
    site it posts to (`action` or `data-endpoint`; parts with a digit, `@` or `%`, or of 25
    characters or more, are dropped, so an order number, an email or a webhook secret never
    travels), or its first class, before `form`. Still never a field's value. The tag grew to
    7.9 KB (budget 8 KB, from 7.5 KB).
  - **Traffic › Events:** under Form started → Form sent, one line says Form sent counts
    presses of the send button, not forms received. **Forms received: N** is shown beside it
    when the site's server or a form tool reports forms (a lead hook, a JSON or Typeform or
    HubSpot hook, or the lead database): the finished form leads of the same verified days
    from Leads & sales' checked breakdown by tool, never the tag's own rows (with visitor IDs
    on, the tag's Form sent are also "contact completed" rows) and no demo bookings. Whole site
    only: with a page, source or page-group filter it says so instead. A day Leads & sales
    withheld or never recorded is named, and no figure is shown when no day is checked. A note
    says that before 2.60.0 Form started and Form sent also counted close buttons, pickers and
    quizzes. The Form sent and Read ¾ tiles say what they count (Read ¾: a page that fits on
    the screen never counts).
  - **Not recounted:** each past event carried only the form's name, and that was `form` for
    almost every form, so past days cannot be split. From the update on, the figures drop on
    sites with such pop-ups or pickers.
  - **Who:** every site using `skald.js`. Funnel steps and goals built on `form_start` /
    `form_submit` read lower from the update on, and right. On sites with visitor IDs on, the
    tag's form presses are also "contact" rows in Leads & sales (by the tool "The page"), so
    those drop too. **Do:** nothing; a site can mark a picker, quiz or dialog form it wants
    counted with `data-skald="<name>"`.
  - **Docs:** docs/BEACON.md (which forms count, the name), docs/INTEGRATIONS.md, the help
    guide "The tracking script" (also what Read ¾ means).
  - **Checked:** fake-DOM tests (tests/js/skald-snippet.mjs: a dialog close form, a
    `formmethod="dialog"` button, a button picker, a radio quiz and a search box send
    nothing; each typed field counts; a marked picker and a marked dialog form count; a
    control named "form"; names, and an address on another site, a digit, `@` or long part
    never in a name), the Events tab in node (tests/js/form-events-67.mjs), the tag in real
    Chrome on a test page and, with every send blocked, on one site's real pages (its two
    pop-up closes, a picker and a quiz sent nothing; its contact form still sent both events,
    now named by its path), the Events tab on a local copy of production in Chrome (light,
    dark, phone), its Forms received figure recounted from the files in Python, and an
    independent code review (its findings fixed: tag rows and demos out of the figure, the
    path name's privacy, a control named "form", marked dialog forms, empty and time types).

### Fixed (website and docs)

- **Google AI Mode is not told apart today, and the website, docs and help now say so
  (27 Nov 2026).** The site claimed that Skald names AI Mode "when the click carries
  `udm=50`". Google never passes it to your site. Across 22 measured sites, about 101,000
  visits from Google in about 14 days of kept logs had `udm=50` on the referrer in none and on
  the landing URL in none, and the live server has never stored a "(AI Mode)" label. Real
  tests in desktop Chrome on 27 Nov: clicks on links inside Google AI Mode answers arrived in
  two ways. Some carried the referrer `https://www.google.com/` and nothing more, exactly like
  an ordinary result click (counted as Search engine); others carried no referrer at all
  (counted as Direct). Google's results page sets its referrer policy to origin, so the
  search address that holds `udm=50` is never sent. AI Overview clicks look like ordinary
  Google clicks. GA4 has the same limit: its AI Assistant channel excludes AI Overviews and
  AI Mode. A text fragment (`#:~:text=`) never reaches the server and also appears on
  ordinary results, so it proves nothing.
  - **Mistake, written down (SKALD-68, GitHub #117):** the first upload (2026-11-27 02:48
    UTC) said AI Mode clicks always arrive with no referrer, and that GA4 counts them as
    Direct too. A later test found that some arrive as plain `google.com`. GA4 sees the same
    referrer, so it files them under Organic Search, or under Direct when there is none. The
    second pass corrects every page that said it; the compare page's Skald cell and the AI Mode
    page now name Organic Search for GA4.
  - **Changed:** `/ai-traffic-analytics/google-ai-mode/` (same address) now answers "Can you
    see Google AI Mode traffic?" with the real cases first (plain google.com, or no
    referrer) and the
    `udm=50` case marked "if Google ever sends it"; the Compare page for Google Analytics
    (Skald's cell and a broken sentence), the features page and its comparison row (now
    "No"), the home page, the AI traffic, AI visibility, server log, Search Console, SEO
    team, Otterly, Profound, Promptwatch and GA4 pages and their FAQ answers, the What's new
    entry of 2.10.0 (a dated correction), `llms.txt` and `llms-full.txt`; in the repo
    `README.md`, `CLASSIFICATION.md`, `docs/COMPARISON.md`, `docs/EDGE-CASES.md`, the help FAQ
    (and the generated `help-data.js` and `about-data.js`), `public/docs/FEATURES.md`, the
    dashboard's "Google AI Mode" What's new line in `keys.js` and HANDOVER D56 (a dated note).
  - **Not changed:** the code. `dimensions.google_ai_mode` and its tests stay: if Google ever
    sends `udm=50` on the referrer or the landing URL, a visit reads `google.com (AI Mode)` on
    its own. No figure was recounted.
  - **Who:** anyone who read the old claim on the website, the docs or the dashboard's
    What's new. **Do:** nothing. The first wording went up on 27 Nov 02:48 UTC; the corrected
    wording (SKALD-68) goes up with the next website upload, and the dashboard text
    (`keys.js`, help) reaches the live dashboard with the next release.
  - **Checked:** `python3 -m unittest discover tests` OK; the site rebuilt with `build.py`
    (164 pages, problems: none; rubric on the AI Mode page met); `tools/build-about.py`; a
    search of the built site for `udm` and "told apart"; live pages read by curl after the
    first upload. SKALD-68: the site rebuilt (problems: none), a sweep of the source and the
    built pages for any AI Mode sentence that says every click has no referrer (none left),
    an independent review, and the full suite OK.

## 2.59.0 (2026-11-26)

Traffic's tabs say more and hide less: one Country / Source / Device filter for Visitors,
Sources, Pages and Places & devices (SKALD-62), and Compare stays honest under it (SKALD-63);
Search figures up or down with why each query is an opportunity, why the Retention curve
moves, when to release on Time, and every event the site sends on Events (SKALD-66); each
page's own published and updated dates and Google's figures in the page drawer (SKALD-64);
Yesterday next to Today, counted soon after midnight (SKALD-61); Agent files by kind
(SKALD-65); and Events no longer withheld when a page closes before Skald answers (SKALD-15).

### Upgrade

- **Back up first** (`docker exec skald skald backup`), and keep a copy off the server: this
  release changes the schema.
- **Schema:** history schema 16 (two new tables for page dates; the upgrade copies the file
  aside first).
- **Setting:** Page dates is off on every site until an admin turns it on (Settings › Sites ›
  Page dates).
- **No recount:** no stored figure changes. Events days already withheld by the beacon's 499s
  stay withheld; new days match.
- **The image's nginx changes** (SKALD-15 `proxy_ignore_client_abort on` on the beacon; SKALD-64
  passes `api/page-search`). A server with its own nginx adds both (DEPLOY.md, docs/UPGRADING.md).
- **Without Docker:** add the `close-day` cron line (DEPLOY.md section 5) for Yesterday after
  midnight; the image runs it by itself at 00:20.

### Added

- **Traffic: Search figures up or down, why a query is an opportunity, why the Retention
  curve moves, when to release, and a plainer Events page (SKALD-66).** Palak asked on 26 Nov:
  the Search tiles gave no sense of direction, Opportunities did not say why a query was
  listed, New and lost were unexplained, the dashed ◆ lines on the Cross-check chart were a
  mystery, the Retention curve fell with no reason given, Time had no figures to plan a release
  by, and Events was hard to read.
  - **Search:** each tile (clicks, impressions, CTR, average position) has an arrow and its
    change against the same number of days just before, and what it was then; a line under the
    tiles names those days. Only whole periods: 16 months has no change (Search Console keeps
    16 months), and a period whose earlier days are not all stored says so. The earlier
    totals are new in search.json (`earlier`) and recounted by SQL in
    `audit_search_reports.py`. Example, one site on 26 Nov, 7 days: clicks 131, down
    11% from 148; impressions 264,931, up 103%.
  - **Opportunities:** each row says why it is listed in its own numbers, and the figures that
    met the rule are highlighted; the two rules are listed above the table with this period's
    thresholds and what usually helps.
  - **New and lost:** plain words above the list: what new and lost mean, that it ends at the
    newest final day (so its days differ from the tiles), and that a query may only have moved
    across the day's top 500.
  - **Chart markers:** a chart with a marker says what the dashed line and ◆ are, and a
    recount reads "Skald recounted 14 past days from the logs", not the command line. The two
    lines on one site's Cross-check were such recounts (12 and 17 Nov).
  - **Retention:** under the curve, one line per step: the move as drawn, and the move on the
    cohorts counted at both steps (the same people), so a fall that is only fewer cohorts
    being old enough is told apart; points over fewer than 100 new visitors are marked.
  - **Time:** busiest three hours, quietest three hours (a time to release) and the busiest day
    of the week, above the charts, from the same verified hour counts the charts draw.
  - **Events:** every event the site sends is shown, biggest first, with what it is, its rate
    per 100 visitors and its top pages. **Fixed:** Form started, Form sent, phone and email
    clicks and the booking tools' events were never shown at the top, nor in By page and By
    source: one site's 44 forms started and 26 sent in 7 days were hidden while the page said
    its forms were "Not set up". Through the forms now uses the pairs the site sends; what is
    not set up is one line with the how behind one button.
  - **Who:** every site. **What to do:** nothing. No schema change, no setting, no recount.
  - **Checked:** tests (search reports and their audit, including a planted error; node tests
    for each part); a local copy of production data with the new audit run on every site; the
    pages checked in Chrome.

- **Each page's own published and updated dates, every update kept, and Google's figures in
  the page drawer (SKALD-64).** Palak asked for it on 26 Nov. Skald's "published" date was the
  first day the logs saw a page, on every site: a guide that says "Nov 5, 2024 · Updated Nov
  26, 2026" showed as published 29 Oct 2026, the day the site was connected. Its "updated"
  date came only from the sitemap, as a date, read once a day, so a change made after the
  morning read showed a day late, and only the last 20 sitemap dates per page were kept.
  - **The setting:** Settings › Sites › **Page dates**, per site, off until an admin turns it
    on.
  - **What is read:** each page's own dates from its HTML. First an article's or a web page's
    `datePublished` and `dateModified` in its structured data (JSON-LD), else its
    `article:published_time` and `article:modified_time` meta tags, else a date tag the page
    marks as its own. The page's own node comes first; a node nested in another that is not
    the page (a related post in a listing, a comment) is never read, nor the organisation's
    date or a bare `<time>`. A page that gives no date says so.
  - **When:** every live run reads a few pages (at most 6 a run and 500 a day, a short pause
    between them):
    - a page never read, once (a published date does not change);
    - a page whose sitemap date changed since its last read;
    - a page whose last read failed, at most once a day;
    - every page once in 30 days.

    The pages are the sitemap's list and the 200 pages people read most in the last 7 days
    that it does not list, never a feed, API or other not-a-page address. The sitemap's dates
    are read again every 6 hours for this (the list Crawl health uses stays the day's first);
    a page's new value is kept with its time. A read where more than half the pages get one
    and the same new value keeps nothing: that sitemap stamps its build time. A page that
    fails is recorded and the run goes on.
  - **Skald's own request:** the request is `site-page-dates/1`, which Skald always counts as
    its own, never as a visitor or a bot. Redirects are followed only on the site's own hosts.
    A page behind a bot check or one that errors is "could not read", with the reason, and
    keeps the sitemap's date.
  - **Every date kept:** each value ever seen, with its time and where it came from (the
    page's structured data, meta tags, date tag, or the sitemap), in two new history tables,
    never pruned. When a site is turned on, the dates its sitemap history already holds are
    copied in.
  - **Where it shows:**
    - Traffic › Pages, Pages by publish date: the page's own dates, marked "from the page".
    - The page story: "Published 5 Nov 2024 (from the page's structured data)", every update
      on the timeline with its time, and why a page could not be read.
    - The Search query drawer: the page's published and last updated dates under Average
      position, and a dashed mark on the position chart for each update.
    - The page drawer (Traffic › Pages, select a page) has a new **Google Search** section:
      the same dates; Search Console's clicks, impressions, CTR and average position against
      the days before; a chart of impressions and position with the update marks; and the
      page's top queries and countries. Google has no figures for today and is two or three
      days late, so the section uses Google's own days (the last 28, or the drawer's period
      when longer, up to 93) and says so. A day the page was below Google's top list is a gap,
      never 0. A site without Search Console gets one line pointing to Settings.
  - **Rules:** "published" is the website's page list's date, then the page's own, then the
    first day seen. "Updated" is the website's, then the page's own modified date, then the
    sitemap's. Changed in the last 30 days (Overview and Pages) follows the same rule.
  - **Second counts:** `audit_page_dates.py` (new, run-daily) reads the stored rows by its own
    SQL and works out every page's published, updated and update list again. The sitemap-date
    audit takes the page's own date first, as the page does. The Search Console page audit
    now also recounts each page's queries.
  - **Who it affects:** sites where an admin turns Page dates on (one site first). Every other site sees nothing new except the Google Search section in the page
    drawer, from the Search Console figures it already has. No traffic figure changes.
  - **Upgrade:** history schema 16 (two new tables; the upgrade copies the file aside first).
    Download the production backup before the deploy. The helper answers a new
    `api/page-search`, which the image's nginx passes on. A server with its own nginx in front
    of the helper adds `page-search` to its list of helper routes (docs/UPGRADING.md). Then
    turn Page dates on for the sites wanted.
  - **Page story:** a page older than Skald's logs (as its own publish date now often shows)
    charts from the first counted day, and Compare this page starts there, with one line
    saying so, instead of listing every day before the logs.
  - **Checked:**
    - Tests cover the HTML reading (each place, broken and future values, a bare `<time>`, a
      listing with a related post), and the fetch rules (new, changed, retry, monthly, the
      batch and the day cap, a redirect off the site, a bot check, a page that raises, a
      locked history, an encoded path). They also cover the sitemap's build stamp and a date
      going back, the state kept when the day's sitemap list is written, the schema upgrade,
      the rows and both audits (published, updated, changes), the page drawer's answer (a
      gap, the other spelling, no Search Console) and the page's words and marks in node.
    - An independent review was done, and its findings were fixed.
    - A local copy of the 26 Nov production data was used, with Page dates on for one site
      only. 20 of its pages were read live (all dated, none blocked): a guide shows published
      5 Nov 2024 06:42 UTC and updated 26 Nov 2026 05:42 UTC, both from the page. The sitemap
      read kept 364 dates with their times.
      audit_page_dates, audit_lastmod and audit_page_trends matched. The Search Console page
      audit, with the new query recount, matched on all 14 sites with Search Console: 18,698
      figures, 0 differences.
    - The page drawer, the query drawer, Page story, Pages by publish date and the Settings
      card were looked at in a browser, with no console error.

- **Traffic: one Country / Source / Device filter for Visitors, Sources, Pages and Places &
  devices (SKALD-62).** Palak asked for it on 26 Nov. On Traffic › Visitors, the Source,
  Device and Country chips above "Each visit" narrowed only that one table. Picking USA there
  did nothing on Sources, Pages or Places & devices, and those tabs could not cross their own
  breakdowns (USA visitors by source).
  - **The strip:** Visitors, Sources, Pages and Places & devices now sit in one shaded box on
    the Traffic strip, with a filter mark. Places & devices moved up beside Pages.
  - **The bar:** under the strip, one bar holds Country, Source and Device chips, each with its
    visits in the period. A pick sets the address's own `country=`, `source=` and `device=`, the
    same filters as the top-bar Filters button. So it stays from tab to tab, a link keeps it,
    and these four tabs show it in the bar instead of as chips. The rows count together: with
    USA picked, Source and Device count only USA visits.
  - **Sources:** shows the matching visits' source types and campaigns.
  - **Pages:** shows their landing pages.
  - **Places & devices:** shows their devices, browsers, systems and countries. Cities still
    follow a country picked on its own.
  - **Visitors:** as before. Its list keeps only the New / Returning chips, because that is
    known for the 7 days of kept visits only.
  - **What the filter cannot narrow** is said in place and never shown as the whole site's
    figure: social networks, referring sites, page views, Before and Change, the trend, the
    page columns, and leads crossed with another dimension.
  - **Compare** works on the filtered figures.
  - **Where the figures come from:** for whole days, the server's compare (the visit records,
    every visit with all its labels at once, kept 400 days). A new `landing_pages` breakdown in
    its answer serves Pages (docs/DATA-CONTRACT-COMPARE.md). A page group asks its own
    group's answer. For today, today's visits, used for a list only when they add up exactly
    to today's own list. Without the server (the demo), the page's daily cube is used, and
    the page says what it leaves out.
  - **A new second count for the combinations.** The audit held each label's total in the
    visit records (visitors by country, by device) but never their combinations, which this
    filter now shows (USA on mobile). `audit_visit_combos.py`, run by `audit` and the daily
    run, labels each visit with the audit's own labels and holds every combination of country,
    landing page, source, device, browser, system and campaign to the stored rows. A test
    swaps two visits' countries, so that every total still matches, and the audit withholds
    the day. It adds one figure to each day's "figures recounted"; when combinations differ,
    it names the first 20 and counts the rest.
  - Agent files, Search, Retention, Time and Events are unchanged.
  - **Who it affects:** everyone who uses Traffic. Nothing to do, and no stored figure
    changes.
  - **Checked:**
    - A compare test pins the new landing-page split.
    - A node test covers the check on today's visits, the server answer and its B, the
      withheld answer, the browser fallback, the bar's counts, the strip and the three
      filtered tabs.
    - A local review build was run on a generated log of 12 days. Every filtered figure shown
      (USA by source and device, USA on mobile, mobile by country, landing pages, today, B of
      Compare) equals a count made directly from the generated visits. `audit --day` matched
      on the days checked. Light, dark and phone width were looked at.
    - On a copy of the 25 Nov production history, `landing_pages` was compared with the stored
      readers by landing page one day at a time: 373 days on 21 sites, 9,998 named pages, no
      difference.
    - An independent review was done. Its findings were fixed: the page group, today's landing
      pages, unknown counts shown as 0, Compare's B before the records began, the page story,
      a stuck "Counting…", focus and screen-reader words, and the audit gap above.

### Changed

- **Yesterday is a button next to Today, and it shows yesterday from soon after midnight
  (SKALD-61).** The period group is now Today · Yesterday · 7 days · 30 days · 90 days · More;
  More keeps All time and Custom. Until now a day was stored only by the morning run (07:15
  in the site's zone, about an hour for every site). So from midnight to about 08:15 New York
  time, yesterday was "not collected" on every site. Seen live on 26 Nov at 02:40 EST: all 23
  sites had 25 Nov missing and 0 visits for it. Yesterday showed nothing, 7, 30 and 90 days
  each lost their last day (the visit list stopped on 24 Nov), and Overview's changes said
  "Not compared". In India that window is 10:30 to about 18:45. A new scheduler job,
  `close-day` at `SKALD_CLOSE_AT` (00:20; `off` stops it), runs run-daily's own check,
  collect and audit for yesterday, then redraws the dashboard: no mail, no recount beside the
  log, no network. The morning run is unchanged and counts the day again, taking in lines that
  reached the server late; its count is the one kept. A day already stored whole and verified
  is left alone. Just after midnight a remote sender's late lines can still land between the
  collect and its audit: an audit that does not match is followed by one more count of the
  whole day, and only a second mismatch leaves the day withheld. Until the morning run has
  run, a withheld or missing yesterday is not a set-up problem in `doctor` (so not in the
  01:00 summary mail), and a scheduled client report waits for the morning's count (a report
  is never sent twice). Alerts that read the stored yesterday now see it from soon after
  midnight instead of after 07:15. Yesterday's period line says when its count was made
  ("counted 26 Nov 00:24 EST"). Before the day is stored, it says "not counted yet" instead
  of "not collected".
  Leads & sales names a whole-day period's days from the lead store, as its 7 days already
  did: before, Yesterday said "0 whole days recorded, 1 not" for a day its own 7 days called
  "whole days, verified". app.json's last day carries `counted_at`. Who: everyone. Do: Docker,
  nothing (the job is on by default). Without Docker: add the `close-day` cron line
  (DEPLOY.md section 5). No schema change, no recount. Checked: `tests/test_close_day.py` (a
  day closed, audited and drawn; a second close leaves it alone; the morning run counts it
  again with a late line; a mismatched audit counts the day once more; a day that does not add
  up is not stored; doctor and client reports before the morning run; the scheduler's 00:20
  and `off`), `tests/js/yesterday.mjs` (the bar, the words before and after the close, the Leads &
  sales line), the full suite, and a local container with a set clock.

- **Traffic › Agent files: one section per kind of file, and Copy + Open with the full
  address on every file (SKALD-65).** Palak asked for it on 26 Nov. The page mixed every
  kind of file together: one Needs a look list, one file list and one name table, narrowed
  by a row of chips. In Needs a look and in the file list, a file's address had a copy icon
  only, and it copied the path alone (`/blog/sitemap.xml`), while the page links beside it had
  Copy and Open and copied the full address. Now each kind someone fetched has its own
  section, in this order: Markdown copies, llms.txt, Sitemaps, robots.txt, agent cards, the OKF
  bundle. Each section has its requests, the AI share, its files listed, who asked (the groups and
  the busiest names), its own Needs a look and its own file list. robots.txt is one file, so
  it is one line, with a note when it needs a look. Every file's address has Copy and Open,
  as page links do: Copy writes `https://<site>/<path>` and Open opens the file in a new tab.
  The cards now show robots.txt and Sitemaps apart, say how many files need a look, and a
  click goes to the kind's section. The chips are gone. "Who fetches them" (all agent files)
  moved to the bottom; its table is unchanged. Who it affects: everyone who opens Agent files. What to do:
  nothing. Counting does not change and nothing is recounted. Checked with a new node test
  (`tests/js/agent-files-page.mjs`: section order, figures, Needs a look per kind, Copy and
  Open with the full address, robots.txt line, card jumps, page order, empty range, ranges
  older than the 30 days files are kept, files only beyond the busiest 50, two robots.txt
  spellings, the OKF bundle, an absolute-form address from the log), an independent review,
  the full suite, and a local container with example.com data at 1440 px, 1280 px and phone
  width. Fixed from the review before it was merged: a logged absolute-form address
  (`GET http://other.example/llms.txt`) gets no Copy or Open, so a link never leaves the site;
  "files" counts the files listed and says "not listed" rather than 0; robots.txt is one
  line only when its requests and its answers cover the same days.

### Fixed

- **Events withheld every day on two sites: a page that closed before Skald answered (SKALD-15).**
  Two sites have had every event day withheld since 16 and 17 Nov, so their Traffic › Events
  showed no figures. Each day the audit found the spool 1 to 17 events
  ahead of nginx's count: a form sent or a link out can close the page before the beacon helper
  answers, and nginx then logs `499 -` (no 204, no site) for an event the helper had kept. 638
  such lines since 12 Nov; on every day they outnumber the gap. The beacon location now has
  `proxy_ignore_client_abort on`: nginx waits for the helper and logs its 204 and site, so the
  two counts agree again. Also in docs/BEACON.md and DEPLOY.md for installs without the image.
  - **Who:** every site with the tag; the two above most (their pages send events as they close).
  - **What to do:** nothing with the image. A server set up from DEPLOY.md or docs/BEACON.md adds
    the line to its `location = /traffic-beacon`, then `nginx -t` and a reload. Days before the
    release stay withheld: their 499 lines name no site, so they cannot be counted back to one.
  - **Checked:** a slow stand-in helper behind two nginx copies, clients closing after 0.3 s:
    without the line every early close logged `499 -` though the helper kept it; with it,
    `204 <site>`. `nginx -t` on the image's config; a test pins the line.

- **Compare no longer shows the whole site's page views under a filter, and a page group's
  compare is the group's own (SKALD-63).** Found while building SKALD-62.
  - **Page views under a filter:** `GET <page>/api/compare` with a country, source, device or
    any other visitor filter narrowed the visitors, but still answered `dimensions.pages` with
    the whole site's page views. On the test data, `country=CA` gave 13 visitors beside every
    visitor's page views, including a page only a visitor from the UK read. The same list fed
    the MCP `compare` tool's "Pages that moved most". Under a visitor filter, `pages` is now
    null ("cannot be split by these filters"); a page filter alone keeps its own page's views.
  - **A page with another filter:** `page=` with another filter (country, say) quietly
    answered the page's every visitor. It is now refused with a clear error, because a page's
    figures are not split by a visitor's labels.
  - **Page groups:** the Compare page (`tabs/versus.js`) asked `api/compare` at the site's own
    address, so a page group's compare was the whole site's. Its fallback cube was kept once
    for every group. Both now go under the group (`<group>/api/compare`,
    `<group>/data/cube.json`). That page is not linked from the dashboard today (old `#compare`
    links open the tabs with Compare on), so it mattered only if reopened. The demo now also
    treats a group's helper address as one it never asks.
  - **Who it affects:** anyone using the compare API or the MCP `compare` tool with a filter.
    No stored figure changes. Nothing to do.
  - **Checked:** compare tests (filtered page views null for country, source, device,
    continent and landing; a page alone keeps its views; page plus a filter refused); a node
    test (a group's address and cube; the demo asks nothing); the full suite.

## 2.58.0 (2026-11-25)

Traffic › Agent files: who reads the files a site made for AI (SKALD-56); NeetoCal bookings
(SKALD-54); security items no longer close at midnight and come back after the morning run
(SKALD-60); set-up steps name the site exactly as it was added (SKALD-57); and To do's
"Visits count as people" reads the site's saved file paths (SKALD-58).

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting, no recount: no stored figure changes. Agent files are counted
  from the first day collected after the upgrade (today's live view at once); an older day can
  be counted with `collect --day`. Security items closed by mistake at midnight open again,
  with their first date, once a run sees them again (at the latest when the morning run stores
  yesterday). To do's "Visits count as people" turns done on the next page load on sites whose
  file paths were saved on the page.

### Added

- **Traffic › Agent files: who reads the files you made for AI (SKALD-56).** Sites now publish
  files for AI agents and tools rather than for people: Markdown copies of pages (`page.md`,
  linked with `rel="alternate" type="text/markdown"`), OKF bundles (`/okf/index.md`),
  `/llms.txt` and agent or MCP cards under `/.well-known/`. Skald recorded those requests but
  showed them nowhere, except as one number per AI tier for the named AI bots: on one site, 3
  of 78 `.md` requests in six hours reached any figure. The new tab counts every request for
  them from every group (AI assistants, AI crawlers, search engines, other bots and tools,
  people): cards per kind with the AI share, chips to narrow to one kind, requests per day by
  who asked, who fetches them by name, files that answered errors or redirects, and every file
  with its page, answers and last fetch, each with its own drawer (`afile=<path>`). New day
  kind `agent_files` (whole site, verified, kept like the other per-day detail) with its own
  second count (`audit_agent_files.py`) and the data file `agent_files.json`
  (docs/DATA-CONTRACT-AGENT-FILES.md). Page views and every other figure are unchanged.
  Counted from the first day collected after the upgrade; an older day can be counted with
  `collect --day`. Who must do anything: nothing. Checked: unit tests for the path rule (main
  and audit agree), the day kind, verify and the audit against tampered figures, the data file
  and the range sums (node); the tab in a local review build with sample data.

- **NeetoCal bookings (SKALD-54).** Some sites book demos with NeetoCal instead of Calendly,
  and others plan to move to it; until now a NeetoCal booking reached Skald only through the
  generic lead hook, without its steps. There is now a `neetocal` hook, next to Calendly and
  Cal.com under Settings › Leads & tools › Bookings: Skald makes the secret, shows the address
  and the steps (Admin Panel › Webhooks in NeetoCal; webhooks are on every NeetoCal plan).
  - **Signature:** `X-Neeto-Webhook-Signature: sha256=<hex HMAC-SHA256 of the raw body>`
    (checked on real deliveries); the HTML-escaped form NeetoCal's help shows is taken too. No
    timestamp is signed, so a repeated body is refused by its hash for 30 days, as for Cal.com.
  - **Events,** as a real test booking showed them (one `webhook` object with a `method`):
    `create` is a demo completed (started while it waits for approval), an `update` with
    reschedule details rescheduled, `cancel` (or a rejected or cancelled update) cancelled,
    and an update whose outcome says no-show a no-show. Other updates (notes, host, place)
    are ignored. Every step of one booking shares its sid.
  - **The journey:** a hidden booking question (Short text, field code `skv`) carries the
    visitor ID. The script tag adds `?skv=` to NeetoCal links and embeds, and now also hears
    the embed's own messages: `neetocal_open` (when it loads), `neetocal_time_selected` and
    `neetocal_booked` (only from `https://<workspace>.neetocal.com`). "Chose a time" counts
    them too.
  - **Privacy:** of a booking's answers only `skv` and `utm_` (and the name and email when the
    site keeps them) are read or kept; a phone, a company or a note never is. A delivery
    Skald refuses (a bad signature, say) is held as it came for 24 hours (longer where the
    site keeps everything), as for Calendly and Cal.com.
  - **Several businesses on one account:** "Only these NeetoCal scheduling links" (by slug,
    address, id or SID), as for Calendly's and Cal.com's event types.
  - Also: NeetoCal in the connection check, the setup plan and the site check (a
    `*.neetocal.com` link on the home page), and the second count (`audit_conversions.py`
    reads NeetoCal's kept bodies with its own code). The tag grew to 7.4 KB (budget 7.5 KB).
  - Who is affected: sites that book with NeetoCal; nothing changes for anyone else. To do:
    make the NeetoCal webhook and the hidden `skv` question (Webhooks › NeetoCal).
  - Checked live end to end (25 Nov, a NeetoCal test workspace and a local Skald reached
    through a temporary tunnel): a booking made in the real embed on a page with the tag sent
    `neetocal_open`, `neetocal_time_selected` and `neetocal_booked`; NeetoCal's signed
    webhooks for the booking, its move and its cancellation were each verified with
    NeetoCal's generated key and kept as one booking's three steps, joined to the visitor's
    pages through the hidden `skv` answer; the second count agreed. The signature is an HMAC
    of the raw body, also sent as `X-Neeto-Hook-Secret-Sha-256`. The three real bodies
    (personal values replaced) are the test fixtures. `tests/test_hooks_neetocal.py` and
    `tests/js/skald-snippet.mjs`. Not seen live: a no-show (NeetoCal sends it as a changed
    meeting outcome, after a meeting).

### Fixed

- **Set-up steps name the site exactly as it was added (SKALD-57).** The steps always put
  "www." in front of the site's name, so a site added as `www.example.com` was told to add
  the Cloudflare route `www.www.example.com/*` (seen on 25 Nov when a Next.js site was
  connected with the Worker). Now every step uses the name as added, and never adds "www.":
  the Cloudflare route on the set-up page and in the Connect dialog, the log-file steps of the
  Docker and systemd kits, the kit READMEs, `skald-ship-check`'s lines, and the agent pack's
  Cloudflare notes and logs job. A site added as `example.com` gets `example.com` only. The
  "Common problems" row (Connect dialog, set-up link page, help) now says "The site and another
  host name share one log file" instead of assuming the site is the bare name.
  The installers no longer guess `/var/log/nginx/www.<site>.access.log`, and the one-file
  installer no longer looks for `www.www.<site>`'s log when nginx logs by `$host`; it still
  accepts a server block that names `www.<site>` for a site added without "www.". Affects
  anyone setting up a site whose name starts with "www.". Nothing to do: a route or log set up
  by hand stays as it is. Checked with new tests (tests/test_setup_site_name.py,
  tests/js/setup-site-name.mjs, a www site in the installer's dry run).

- **Set-up: "Visits count as people" stayed To do after the site's file paths were saved
  (SKALD-58).** On any site whose paths were saved on the page (Settings › Data › What
  counts, for example `/wp-content/` or `/assets/`), the daily count used them, but
  Settings › To do, Leads & tools' "Page assets" line, the Overview set-up bar and MCP
  `setup_left` did not. Those still checked the default `/_next/static/`, so the step said "none counts
  as a person yet" on sites whose visitors were being counted (seen on 24–25 Nov on four
  WordPress and static sites). The page's doctor lines now read the saved settings, as
  `skald doctor` and run-daily do. Who: owners and admins setting up a site that is not Next.js.
  To do: nothing; the step turns done on the next page load. Figures: none change. Checked:
  tests (a saved row turns the line OK on the first site and on a dashboard site, rendering off
  says "not needed", MCP the same, the other lines do not move, a broken accounts file still
  answers with the config file's view), and the fixed lines run read-only against the live
  install's 23 sites: only the "Page assets" line changed, from To do to OK on the 5 sites with
  saved paths (the 4 above and one added on 25 Nov), plus a wording change on one already OK.
  If accounts.sqlite cannot be read, the lines fall back to the config file's view and say why
  on stderr.

- **Security items no longer close at midnight and come back after the morning run (SKALD-60).**
  Skald built the open items from today's live count plus the last whole day. Between local midnight
  and run-daily (07:15 in the schedule's zone), yesterday is not stored yet, so every exposure seen
  only yesterday was closed. The live server showed 31 to 143 closures each night right after
  midnight New York. The 01:00 daily summary is sent inside that gap, so it listed only the first
  hour's items, and run-daily opened the rest again. Now an item closes only when every source that
  could show it was read: an exposure waits for yesterday to be stored (and held while that day is
  withheld or today's live count did not reconcile), and an advisory waits for a stack check. A
  partial day counts as stored, so a quiet site's items still close. run-daily also reads today's
  saved live count, so an item seen only today stays open at 07:15. Who it affects: everyone who
  gets the security part of the daily summary or right-away security mail. What to do: nothing; the
  items closed wrongly open again on the first run after the upgrade, with their first date kept.
  Checked: new tests (a live run at 00:30 before run-daily, a withheld day, a partial day, a
  withheld or missing live count, run-daily with and without today's count, advisories without a
  stack check), and a real install (collect, history and live snapshots) run on a set clock. On the
  old code the item closes at 00:30 and reopens at run-daily; on the new code it stays open, and
  closes at run-daily once the stored day lacks it.

## 2.57.0 (2026-11-24)

Google Analytics on Overview › Today, with more of its own figures and a drawer with every
table (SKALD-55); AI training figures count pages, with files apart (SKALD-49); Overview's AI
card split the way AI & bots names it (SKALD-53); and a compact Requests per minute chart
(SKALD-48).

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting, no recount: no stored figure changes. Google Analytics' new
  figures arrive with each site's next sync (every 6 hours; 8 read-only calls instead of 3),
  and the answers kept before still pass `tools audit`. Overview's AI card shows one list
  until the next live run (about 30 seconds).

### Added

- **Google Analytics: on Overview › Today, with more of its own figures (SKALD-55).** Google
  Analytics' figures showed only at the foot of Overview on 7, 30 or 90 days, as three numbers;
  the landing pages and sources Skald already read were never drawn. **From your tools** is now
  on Today too (saying these are the tool's own days, never today's). Skald now also asks
  Google Analytics for new users, views, engagement rate, average session time and the share
  of sessions with a key event; the same totals over the 28 days before, so each figure shows
  its change (a share in points); and its top channels, devices, countries and events (key
  events first). **All figures from Google Analytics** opens a drawer (`ytool=ga4`) with the
  totals beside the 28 days before and every table in Google's own order, each row with its
  share of Google's own total. Every figure is still Google's, labelled so, rechecked by
  `ti.py tools audit`, and never added to Skald's counts. Eight read-only calls every 6 hours
  instead of three. The recheck now judges each stored answer by what Skald asked for then,
  so the answers kept before the upgrade still match. The Monday marketing mail and MCP's
  `your_tools` say a share as a percent and a time in minutes. Affects every site with Google
  Analytics connected; nothing to do: the new figures come with the next sync.

### Fixed

- **AI & bots: "AI collecting for training" counts pages, with files apart (SKALD-49).** The
  figure said "pages fetched" but counted every request a training crawler made: robots.txt,
  sitemaps, images, styles and scripts too. On one site on 22 Nov it showed 1,522: 789 pages
  and 733 files (628 images, styles and scripts, 54 Markdown, 41 robots.txt, 10 sitemaps).
  ClaudeBot alone made 175 requests there that day, 27 of them pages. The figure is now **pages**, with "+ N files" beside it, on Assistants, Crawlers
  and Overview's **Who else came**. **AI collecting for training, by name** has **Pages** and
  **Files** columns, the chart per day counts pages, and **All AI activity today** lists pages
  only and says how many file fetches it left out. The split comes from `ai_formats` (stored
  since 18 Oct 2026, recounted by `audit_ai_formats.py`): pages + files is exactly the requests,
  so no new count and no audit change. A period with a day before 18 Oct shows **requests**, as
  before but named so. With Compare on, a compared day before 18 Oct is no point on the dashed line, never
  0 pages. People's figures never counted files and are unchanged. Affects
  everyone who reads AI & bots; nothing to do. Checked with tests (the split, the figures, the
  table, the tile, the feed, and the page rule in the browser matching the server's) and on a
  local Skald with crawler traffic.

- **AI & bots: alignment and spacing in the bot drawer and on Assistants (SKALD-49).** In a
  bot's drawer, **Back** sat 5px below the breadcrumbs, a request's path sat 3px above the
  rest of its line ("200 GET /favicon.ico AI page file: ..."), the gap under "Open in
  Crawlers" and under the first figures was 44px instead of 26px, the rows of figures did not
  line up, and "User agents it sent" touched the cards above it. On Assistants, "All AI
  activity today" began on the edge of the "pages AI can't read well" card. The drawer's
  breadcrumbs were cut at 260px ("Claude-User user fetc..."): they now show the whole name up
  to 80 characters, and a longer one ends in "…" with the whole name on hover
  (`drillview.js` `crumbWords`). When every request listed in a drawer has the same label
  ("AI training: GPTBot"), it is said once above the list instead of on each row. In a bot's
  own drawer, whose title already names it, rows with different labels keep only their kind
  ("AI asked", "AI page file") without the name; in any other drawer (a page's) every row keeps
  its whole label, which says who made it (`sharedRule`). Checked in Chrome on a local Skald, measured before and
  after, light and dark; the 80-character rule has a test.
- **Overview, AI and crawlers now: AI split the way AI & bots names it (SKALD-53).** The card
  listed every AI crawler under "AI assistants", so a training crawl (PerplexityBot fetching
  11 pages on 23 Nov) looked like an assistant answering someone, while AI & bots > Crawlers
  called the same fetches "AI collecting for training". The card now has two lists, **AI reading
  for someone** and **AI collecting for training**, from the same tier the AI & bots tabs use.
  The live snapshot carries the split (`machines.answer_tiers`) beside the old list, and
  `audit --live` recounts each list on its own road. A snapshot from before the upgrade shows
  one list headed "AI assistants and AI crawlers" until the next live run (30 seconds). Affects
  everyone who reads Overview; nothing to do. No count changed. Checked with tests (the split,
  an audit catching a moved crawler, the card with both lists, one empty and an old snapshot).
- **Overview: "Requests per minute" is compact again (SKALD-48).** On Overview (Today) the chart
  stood about 300px high, with axis numbers and times about twice the dashboard's text size. It was
  drawn for half the page's width, as on the Real time tab where it sits beside the visitors chart,
  but on Overview it is alone and spans the row, so the browser stretched it. It is now drawn for
  the width it is shown at: 120px high when alone, 150px beside the visitors chart, axis text at
  11px. A line beside its title gives the window's requests, the busiest minute and the average a
  minute (finished minutes only). Its bars are the sky blue of Right now's minute bars, not grey
  (the running minute paler). Same data, same 15-second refresh. Affects everyone who opens
  Overview; nothing to do. Checked by tests/js/rpm-chart.mjs (fails on the old drawing) and in a
  local Skald on a wide screen.

## 2.56.1 (2026-11-23)

Two fixes after 2.56.0: a missing picture under a site's own asset folder no longer makes the
audit withhold the day (SKALD-45), and a withheld day in a long multi-site run no longer sends a
failure mail that calls it a crash (SKALD-46).

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting. The count itself did not change, only the audit's recount.
  A day the audit withheld for this reason is counted again with `collect --day <day>`
  (only that day), then checked with `audit --day <day>`.

### Changes

- **A missing file in a site's own asset folder no longer withholds the day** (SKALD-45). On
  22 Nov the daily run withheld skaldanalytics.com's 21 Nov: a crawler sent a Chrome agent from
  17 addresses, one request each, for picture lists read as one address
  (`/img/x-700.webp%20700w,%20/img/x.webp%201400w`, 404). The count took each one as a drawing
  under the site's own asset folder (`/img/`) with no page, so a bot; the audit's recount took
  it as both the page and its drawing, so a person, and 17 requests, 17 visits and the security
  rows that follow them disagreed. The recount now treats a request under an own asset folder as
  a drawing only, as the count always did. Who: sites that name asset folders whose files a bot
  asks for under a broken name. What to do: nothing; recount a withheld day after the upgrade
  (`collect --day <day>`, then `audit --day <day>`). Checked: a test with the live
  lines' shape fails before and passes after; the fixed recount on the live 21 Nov day matches.
- **The failure mail no longer calls a withheld day a crash** (SKALD-46). Each site writes its
  run record when it ends, and the mail took a record older than 15 minutes for none at all; a
  run over every site now takes about an hour, so when the first site's day was withheld, the
  mail said "left no record of this run: ... a crash" and was sent, though a withheld day sends
  no mail by design. The scheduler now passes when the run started (`notify-failure
  --started`), and a record since then is this run's. Who: installs with several sites. What to
  do: nothing. Checked: tests for a record 59 minutes old in a 60-minute run (no mail) and one
  from the day before (mailed), and that the scheduler passes the start.

## 2.56.0 (2026-11-20)

A Cloudflare Worker's bursts are no longer refused by nginx, and refused posts are counted and
shown in Data quality; a log that holds a CDN's addresses instead of the visitors' is said and
counted right (real crawlers through Cloudflare are no longer called impostors, the block list
never lists Cloudflare); scanners hunting Next.js server actions and checkers asking for images
with HEAD are bots; an unknown address shows "No such page"; the visitor drawer shows each
browser-seen step's time, and "First seen" no longer comes after "First came from".

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting.
- **Counting changes** (SKALD-21, SKALD-24, SKALD-25): from the upgrade on. Days already stored
  keep their counts until recounted (`backfill --days 14 --force`, then `audit --day` each day);
  an audit of an old day recounts it with the rules it was counted under, so none is withheld.
- The image's nginx changes (SKALD-34). A self-hosted nginx copied from DEPLOY.md needs the new
  `map` lines, the three `limit_req_zone` lines and the two new `limit_req` lines in
  `location ^~ /traffic-ingest/`.
- Cloudflare's published address ranges are fetched with the crawler lists on the next
  `verify-bots` run (part of the daily run; `docker exec skald skald verify-bots` fetches them
  at once); until then nothing CDN-related changes.

### Changes

The first five come from the review of a live site's dashboard on 17 Nov (SKALD-19). All were
checked by an independent code review as well as the tests named below; the whole release was
reviewed again together.

- **A scanner hunting for React and Next.js server actions is a bot, and its server errors leave
  the people figures (SKALD-24).** Site › Health on a live site said "Server errors (5xx) 30", 28
  of them in the People row. One scanner with a browser's user agent had asked `/__flight/`,
  `/_next/`, `/_next/server-actions/`, `/_next/server/`, `/_react/`, `/_rsc/`, `/actions/`,
  `/admin/`, `/api/` and more, twice each, and the site answered 5xx. Only `/admin/` was a probe.
  The probe list now has the paths no browser asks for: a bare `/_next/`, `/_next/server/`,
  `/_next/server-actions/`, `/__flight/`, `/_rsc/` and `/_react/`. `/api/`, `/app/`, `/actions/`
  and `/api/auth/` stay out, because a site may have them; a Next.js site's own `/_next/static/`
  and `?_rsc=` requests are never probes. For rule 6c a folder (an address ending in `/`) is never
  a file, even under a file prefix such as `/_next/`, `/static/` or `/assets/`, so the scanner's
  seven probe paths make it a probe sweep, and
  every request it made that day moves to bots, on both counting roads (`audit_tools.py`, sharing
  only the name list). Who it affects: sites that scanners probe this way. What to do: nothing;
  days already stored keep their counts until recounted. Checked: `tests/test_tool_visits.py`
  (the scanner in its live shape is bots with its errors; four such paths alone are not a sweep;
  none of a Next.js site's own requests or the made-up sitemap's 475 pages matches; the audit
  agrees). The probe name lists moved from `classify.py` to `probes.py` (classify.py was at its
  1000-line limit); `classify.py` still offers them, so nothing else changes.
- **The visitor drawer's "First seen" no longer comes after "First came from" (SKALD-18).** A
  visitor drawer said "3 visits over 2 days. First came from Direct, 26 days ago." beside "First
  seen 16 Nov". The visits shown are the ones linked here and still kept; the first touch is kept
  longer, and may be a visit from another address. First seen is now the older of the two, and the
  sentence adds "(that visit is not shown here)" when the first touch is older than every visit
  shown. The two are compared in the site's time, whatever zone the reader picked. Who it affects:
  owners and admins opening a returning visitor. What to do: nothing. Checked:
  `tests/js/visitor-drawer.mjs` (a site behind UTC and one ahead of it, read in UTC).
- **Data quality says that duplicate lines stay in the figures (SKALD-25).** A live site showed
  "2,193 duplicate lines" of 15,226, and nothing said whether they were counted. They are, as
  before: without a request ID (`rid=`) in the log, a line written twice and a real repeat look the
  same (COUNTING-TRAPS.md 7). The note under Duplicate lines now says "kept in the figures" and how
  many lines that repeated a request ID were dropped; the help says what many duplicates usually
  mean. What to do: nothing. Checked: `tests/js/quality-dups.mjs`.
- **A checker that asks for a page's images with HEAD is a bot, not people (SKALD-25).** The live
  log behind those duplicates (17 Nov, read on the server) showed no line written twice: 2,794 of
  the day's 3,011 repeats came from six addresses sending one Chrome name. Each opened blog pages and
  their Next.js data (so it passed the rendering test), then sent HEAD for each page's images
  through `/_next/image/`, the same picture up to 37 times in one second. Rule 8b caught a checker
  sending HEAD for pages only, so these 51 visits a day were counted as people. A browser fetches
  an image with GET, so a visit that sends HEAD for images twice or more (the same picture or not)
  is now a link checker, every request of it; one such HEAD stays a person's, and scripts, styles
  and data files never count. Who it affects: sites a checker crawls this way; on that site's 17
  Nov, those addresses' people visits go from 51 to 7. Across nine days of every site's log, one
  other visit is caught: a reader who came from Bing and whose browser (likely an extension, no
  referrer) then checked the page's images with HEAD; like rule 8b for pages, it now counts as a
  tool. Stored days keep their counts until recounted. What to do: nothing. Checked:
  `tests/test_tool_visits.py` (both roads, and the audit catches a main road blind to images), and
  a recount of those addresses' lines from the live log.
- **"History backup: never ran" no longer shows on every site but the first (SKALD-26).** On an
  install of several sites, Site › Data quality › Scheduled jobs said the history backup never
  ran, in red, on every site but the first. The backup runs once for the whole install (it copies
  the one history file that holds every site) and recorded its run in the first site's folder
  only. Every site now reads it there (a newer one made with `backup --site` in the site's own
  folder still wins). Who it affects: installs with more than one site. What to do: nothing.
  Checked: `tests/test_quality_jobs.py`.

- **A site whose server logs its CDN's address, not the visitor's, is said and counted right
  (SKALD-17, 20, 21, 22, 23).** Seen on 17 Nov 2026: on two live sites behind Cloudflare, 98.5%
  and 98.9% of log lines carried a Cloudflare edge's address, because their servers log the
  address they see (the CDN's), not the visitor's (CF-Connecting-IP). Skald did not know those
  addresses, so: a real crawler coming through Cloudflare (OAI-SearchBot, meta-externalagent, and
  Googlebot by DNS) failed its owner's address check, was judged spoofed and **moved to bots as
  "claims to be ..."**, out of the crawler's own figures; Security's Block list offered nginx deny
  lines and a Cloudflare IP list for Cloudflare's own networks, which would shut out real
  visitors; "Who is scanning us?" listed Cloudflare edges as scanners, in Cloudflare's countries,
  one edge on many rows; AI & bots › Assistants called visitors "Repeat" by the edge's address; and
  Data quality said nothing. Now Skald keeps Cloudflare's published ranges with the crawler lists
  (`bot_verify` `CDN_LISTS`, fetched daily, replaced only when both files arrive) and:
  - **Crawler checks (SKALD-21):** a crawler's claim from a CDN address its owner's list does not
    hold is checked `cdn`, "Can't check (CDN)": counted as the crawler it names, neither verified
    nor called an impostor, on both counting roads; `bots.json` counts it apart (`cdn`); no DNS
    lookup is spent on such an address. Assistants shows no Repeat for a CDN edge's address.
  - **Scanners (SKALD-22):** a row from a CDN edge says so ("(Cloudflare edge)") and has no
    country; scanner countries count its probes as not known; a "Through a CDN" figure; the user
    agent is shown when one address is on several rows. Both counting roads.
  - **Block list (SKALD-20):** never a CDN edge's address or network, on any site and for any
    day (the addresses it loads are marked by today's list; counted apart, and said); when most
    of the period's probes came through a CDN, it says so and lists only the scanners that came
    directly.
  - **Data quality (SKALD-23):** each day counts its lines from a CDN's addresses (`cdn_lines`,
    recounted by the audit); half or more is worth a look, with the fix; `skald doctor` has a
    **Visitor addresses** check, and the Set up list **Log the visitor's real address**. The help
    (Connections, "Behind a CDN: the visitor's real address") gives the nginx lines.
  **Who it affects:** sites behind a CDN whose server does not log the visitor's address.
  **What to do:** on such a site, have the web server log the visitor's address (the help's
  nginx lines); figures from then on are the visitors'. Past days stay as counted unless
  recounted, and an audit of a day counted before this release (or without the list) recounts
  it the same way, so it is never withheld for these rules. **How it was checked:** `tests/test_cdn_addresses.py` (the list, the check on both
  roads, a CDN address over a DNS answer, no DNS lookup, a day collected and audited: 5 real
  crawler requests through the CDN counted as the crawler, 1 impostor still spoofed, all
  match; a day counted without the list audited without it), `tests/test_cdn_security.py`,
  `tests/test_cdn_quality.py` (CDN lines on both roads, a day stored before not withheld, the
  doctor check) and `tests/js/cdn-screens.mjs`; each failed before the change (the crawler
  test: "spoofed: 5" before). An independent review found five problems, all fixed with tests.

- **A Worker's burst of posts is no longer refused by nginx, and refused posts are counted
  and shown (SKALD-34).** Seen on 18 Nov 2026: nginx in front of Skald allowed 5 posts a second
  per sending address (burst 20) to the log endpoint. A Cloudflare Worker posts once per request
  from Cloudflare's addresses, which every Worker-fed site shares, so a scanner's sweep of one
  site went over it and nginx refused 1,157 of that site's posts in two bursts. A Worker never
  sends a refused post again, so those requests were lost, and nothing in Skald said so. Now
  nginx limits a Worker's posts (`?format=edge`) per **sending token**, at 40 a second with a
  burst of 600, above Skald's own edge limit (`ingest.edge_per_minute` 1,200, burst 300), so
  for a Worker Skald's limit is the one that refuses. The key is the token, not the site's
  path: anyone may post to a path, and a stranger with no token must not use up the real
  Worker's budget. One address still has a cap (100 a second, burst 1,000); a post refused by
  it never reaches Skald and is not counted. A shipper's batches keep 5 a second per address.
  An edge post over Skald's limit is refused with its own words (reason `edge_limited`: "those
  records are lost"), every refusal is counted per quarter hour and reason (before, only the
  last one was kept, at most once a second), and **Site health › Data quality** shows
  **Refused at the log endpoint** per day: a day with lost records is worth a look, even one
  with no figures at all; other refusals (a shipper that waits, a stranger's post) are in the
  column only; days before this release, or past the 35 days kept, say "not recorded".
  **Who it affects:** sites that send records with the Cloudflare Worker (or another edge
  function), and anyone reading Data quality. **What to do:** nothing with the image; a
  self-hosted nginx copied from DEPLOY.md needs the new `map` lines, the three
  `limit_req_zone` lines and the two new `limit_req` lines in `location ^~ /traffic-ingest/`.
  **How it was checked:** `tests/test_nginx_ingest_limit.py` against a real nginx 1.22 (150
  posts with one site's token at once: 124 refused before, none after; two sites at once: 214
  refused before, none after; 700 posts to a site's path with no token leave its Worker's
  budget whole, which a path key did not; a shipper's batches and one address with made-up
  tokens are still limited), the config in DEPLOY.md and docker/nginx.conf;
  `tests/test_intake_refusals.py` (every refusal counted though the file is written once a
  second, the edge's own reason and words through the real endpoint, quarter hours added up by
  the site's own day, a half-hour time zone, "not recorded" before counting and past 35 days,
  a damaged file, and every site of an install, not only the first, reading the counts the
  server keeps beside the history: the combined review of this release found the others read
  their own folder and said "not recorded") and `tests/js/quality-intake.mjs` (the grade and
  the column); each failed before the change. Measured on the live server first: Worker posts
  for all sites peak at 152 a second and 1,309 a minute, which the new limits take.

- **An unknown address no longer shows another page (SKALD-28).** A typed or old link could open
  the wrong screen: `#security` opened Settings › Organisation › People › Sign-in rules (its short
  name before Security became a section), and `#threats/blocklist` (the tab is `#threats/block`)
  showed Overview's Summary while the address bar kept `#threats/blocklist`, so the address and
  the screen disagreed (seen in the SKALD-19 review, 17 Nov). Now `#security` opens Security. A
  tab that doesn't exist opens its section's first tab, and the address bar is corrected to match.
  An unknown settings page opens Settings. An address that names no page at all says "No such
  page", shows the address as typed and links to Overview. `#settings/security` still opens
  Sign-in rules. Who it affects: anyone opening a typed, old or mistyped link. What to do:
  nothing. Checked: `tests/test_routes.py` (unknown tabs, settings pages and pages, `#security`,
  `set()` and page names; no address is still Overview; the old `cmp=1` never hides "No such
  page"; leaving it redraws), an independent review (its points applied: no drawer or drill-down
  opens over "No such page"), and every case as a fresh page load in a demo built from the
  branch, desktop and phone width (the address bar, the screen, the menu's mark, the typed
  address shown as text).

- **The visitor drawer shows the time of each step seen in the browser (SKALD-43).** On a site
  that moves between pages without loading them (Next.js and other single-page sites), most
  steps of a visit are "seen in the browser" (dashed). The gap after such a step says "time not
  known" (#62), so a visit of 15 steps showed one time in all (seen on a live site, 18 Nov). Each
  dashed step now shows its own time in the visit under its chip, for example "+46 s". Until now
  it was only in the tooltip. It is when the first request from that step came (a request whose
  referrer names it), counted from the visit's first request: often within a second of arriving,
  at the latest when the person left it. The gaps keep their words, because the log doesn't
  record when the person moved on. Who it affects: anyone opening a visitor's
  journey. What to do: nothing; no schema change, no recount. Checked: `tests/js/journey-steps.mjs`
  (times under dashed steps only, a 404 one too, never inside the chip's button, the row's copy
  and open icons kept, gaps unchanged), an independent review, and the visitor drawer in a demo
  built from the branch (light, dark, phone width).

## 2.55.0 (2026-11-19)

Saves work on a new or just-restored site before its first dashboard build, and a stale save
tries once more; a person named on several new sites' set-ups gets all of them, and
Settings › Organisation › People shows (and changes) which sites each member sees.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting, no recount.
- New route `POST team/access` (admins who see every site), served by the helper like the
  other `team/` routes: a self-hosted nginx copied from DEPLOY.md needs no change.

### Changes

- **Saves work on a new or just-restored site before its first dashboard build (SKALD-40).**
  Seen on 18 Nov 2026: on a site restored that day, with no data yet, many settings pages
  refused every save with "The page is out of date. Reload it and try again.", and a reload
  did not help until the site's first build. The page asked who is reading (`<page>/me`: the
  role, the menu and the value every save must carry) only once the site's funnels file
  existed, so before that no save carried the value. Now the page always asks (the demo
  still doesn't), and when the helper refuses a request as out of date (a new sign-in in
  another tab, say) the page asks once more and tries once again before showing the message,
  but only as the same person: if someone else signed in in another tab, the message shows
  and a reload says who is signed in.
  The role's menu (Team, Your account, a viewer's hidden pages) is right on such a site too.
  **Who it affects:** everyone with accounts, on a site before its first build. **What to
  do:** nothing. **How it was checked:** `tests/js/csrf-me.mjs` (a site with no funnels file
  saves; a stale value is replaced and the save tried once more, never a third time, never
  as another person; any other refusal shows at once; no helper stays basic mode) and `tests/test_csrf_me.py`
  (runs it, and holds every helper module that checks the value to the refusal words the
  page knows).

- **A person named on several new sites gets all of them, not only the last (SKALD-42).** Seen
  on 17-19 Nov 2026: three sites added one morning each named the same person, "this site
  only". Each invite deleted the one before (one open invite per address and organisation), so
  the links in the first two mails said "This invite has expired, was used already, or was
  cancelled", and the person joined seeing one site of three. Settings › Organisation › People
  listed them, but showed nothing about which sites they see. Now an invite from Add a site
  adds to the open one: every open link of that address gets all the sites named (every site
  when one said so) and the strongest role, and stays valid until one is used. Someone already
  in the organisation but limited to some sites gets the new site added instead of being
  skipped (their role stays), and the wizard lets you tick them. An invite typed on People or
  in Organisations still replaces the open one, and now says so: "It replaces the invite sent
  before: that link no longer works." People shows each member's **Sites**, with **Change** for
  admins who see every site (a new `POST team/access`), as the Organisations drawer does. A
  set-up never changes its maker's own access, and "every site" widens a member only when the
  maker sees every site. Someone who sees only some sites is shown other sites as "and others",
  never by name, on People and in Organisations (where, before, each member's full list went to
  every member), and can no longer change who sees which there. **Who it affects:**
  owners and admins who add sites or invite people. **What to do:** nothing; someone already
  short of sites gets them with **Change**. **How it was checked:**
  `tests/test_invites_add_sites.py` (three set-ups, every link working, the union, every site,
  the strongest role, an expired invite, a typed invite still replacing, members widened, never
  narrowed, People's column, `team/access` and its refusals, `replaced` on both pages) and
  `tests/js/team-sites.mjs` and `tests/js/setup-live.mjs` (the column, Change, the words, the
  tick); each failed before the change.

## 2.54.1 (2026-11-19)

A fix to 2.54.0's prefetch-proxy join (SKALD-41): on a site whose log lines carry no country,
a visitor joined from Google's proxy was shown in the proxy's country, and the audit disagreed.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting, no recount. Upgrade from 2.54.0 before its first daily run if
  you can: on such a site that run's audit would withhold the day it counts.

### Changes

- **A visitor joined from Chrome's prefetch proxy keeps their own country on a log with no
  country, and every audit road counts the join (SKALD-41).** Seen live on 19 Nov 2026, right
  after 2.54.0: `audit --live` disagreed on 4 of 19 sites. On sites whose log lines carry no
  country (the country file fills it in), the first pass that finds the join read the log
  without the country file, so the join kept the browser's country empty and the page line
  kept the proxy's: a few readers a day showed in the proxy's country (FR, PL, NL, CA), with no
  city, while the audit (which fills countries first) said the visitor's own. Reader totals
  were right. The audit's "yesterday at this hour" and per-view roads did not apply the join at
  all, so they disagreed by a visitor or a page. Now the first pass reads with the country file,
  and both audit roads apply the join. **Who it affects:** sites whose log carries no country,
  with visitors from Google Search on Chrome. **What to do:** nothing; days counted with 2.54.0
  are counted again by the daily run as usual. **How it was checked:**
  `tests/test_prefetch_proxy_country.py` (lines with no country and a country file: the
  reader's country on the main road, collect and the day audit agree, `audit_by_now` and
  `audit_views` count the joined page as the browser's visit); each failed on 2.54.0.

## 2.54.0 (2026-11-19)

Add a site says at its first step why an address can't be added and what to do; a person
invited to some sites only lands on one of them, and a site they may not see shows Skald's
page, not nginx's; and a visitor from Google Search on Android Chrome is counted again when
Chrome's prefetch proxy fetched the page.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting. No recount needed: from the day you upgrade, a visit from
  Google through Chrome's prefetch proxy counts as a visitor; past days stay as they were
  unless you recount them. The proxy list arrives with the next daily run, or at once with
  `docker exec skald skald verify-bots`.
- A self-hosted nginx copied from DEPLOY.md: add the new `error_page 403 = @skald_no_access;`
  line and the `location @skald_no_access` block (the image's own nginx has them).

### Changes

- **Add a site says why an address can't be added, and what to do, at the first step
  (SKALD-38).** Seen on 18 Nov 2026: adding a site whose name was removed in another
  organisation failed only after the whole form was filled in, with just "<name> is already a
  site of this install": no why, no where, no next step. Now the first step asks while the
  address is typed (a new `POST sites/name`, which makes nothing) and says one of: **already
  one of your sites** (pick it in the site menu); **removed on <date>, its data is kept**
  (an owner of its organisation gets **Restore** right there; anyone else is told to ask an
  owner, and where); **already in use on this install** (another organisation's site, never
  named; someone who is an admin of both can move it, or the install's admin can free it);
  **set up in the server's config**; or the name **held after its data was deleted**, as
  before. **Next** stays on the step. `sites/add` and the MCP's `add_site` refuse with the same
  words. **Who it affects:** owners and admins adding sites, and AI agents with the add-sites
  scope. **What to do:** nothing. **How it was checked:** `tests/test_site_name_taken.py`
  (every case, its words, that the other organisation is never named, who gets Restore, the
  route) and `tests/js/add-site.mjs` (the words under the address, Next refused, Restore,
  nothing sent to `sites/add`); each failed before the change.

- **A visitor from Google Search on Android Chrome is counted again** (SKALD-41). Google Search
  on Android Chrome often fetches a result's page through Chrome's private prefetch proxy, from
  Google's network, while the phone fetches the page's own files from its own address. Skald
  checks that a browser drew the page by joining a page and its files on one address, so neither
  half passed, and the visitor went to Bots ("browser-like, never rendered"). Seen on a live site
  on 18 Nov: a phone visit from Google showed "No visitor has read a page yet today". Now Skald
  fetches Google's published list of proxy addresses each day with the crawler lists (in
  `bots.ranges_dir`). A page line from a proxy address counts as the browser's when the same
  browser fetched that page's own files from its own address within the render window, with
  the page as their referrer: one visit, with the person's own country. A page the proxy fetched
  and nobody opened stays a bot. The audit recounts it its own way. Affects every site with
  visitors from Google on Android; past days change only on a recount. Nothing to do: the list
  is fetched by the next daily run (or `skald verify-bots`). Checked with tests (the 18 Nov
  pattern, a prefetch never opened, a person who fetched the page itself, another browser, files
  too late, both counting roads agree) and on copies of every live site's 18 Nov log: 5 of 18
  sites gain readers that day (1 to 23 each, desktop Chrome too, which uses the same proxy for
  Google Search), the 18 Nov phone visit counts, and the audit recounts all three busiest of them
  with every figure matching.

- **A person invited to some sites only now lands on one of them, and a site they may not see
  shows Skald's page, not nginx's (SKALD-39).** A member invited to one site of an
  organisation with several sites saw a bare nginx "403 Forbidden" page right after accepting
  the invite: the next page was the organisation's first site by name, which their site access
  left out. The invite now opens the first site the person may see (their own sites, else every
  site of the organisation). A 403 anywhere under `/traffic/` (a site outside the person's
  access, or of an organisation they are not in) now shows "You don't have access to this site"
  with a link to the sites they can open; it is still a 403 for scripts and monitors. Who it
  affects: members limited to some sites, and anyone following a link to a site they may not
  see. What to do: nothing; the page comes with the image's nginx (a self-hosted nginx copied
  from DEPLOY.md needs the new `error_page 403` line and `location @skald_no_access`). Checked:
  tests for a site-limited invite (new and existing account) and for the page in the nginx
  config, run against a real nginx 1.22; end to end in a local container (invite limited to one
  site, landed on it; the organisation's first site and another organisation's data file
  answered Skald's page).

## 2.53.1 (2026-11-19)

Two server errors fixed: the visitor drawer's **Recorded journeys** answers again, and a log
sender that hangs up before Skald's answer is one plain line, not a double traceback.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting, no recount.

### Changes

- **Two server errors in the log: Recorded journeys in the visitor drawer, and a log sender's
  hang-up (SKALD-36).**
  - **Recorded journeys failed for every visit an owner opened.** Since 2.49.0 the drawer
    names a visit by its place and its start; the server then read the visit's row by column
    name on a connection that returns plain rows, raised a TypeError, and the request failed
    (a 502 behind nginx). The drawer quietly left its Recorded journeys out. The visit lookup
    now reads its rows by name whatever the connection, and the route answers the visit's
    linked sessions again.
  - **A sender that hangs up before Skald's answer is one line, not a double traceback.** A
    log drain that closed its connection while Skald was still answering (the batch already
    kept) was logged as "ingest: failed", then a 500 was written to the closed connection,
    which failed again, and the site's sending status showed a refusal for a batch that was
    accepted. Now: one line naming the site, nothing more written, no refusal noted. A batch
    the sender posts again is answered as a duplicate and kept once, as before.
  - **Who it affects:** owners and admins opening visits (part 1); installs whose sites send
    logs with a drain or the shipper (part 2). **What to do:** nothing; no figure changes and
    nothing needs a recount. **How it was checked:** `test_recorded_journeys.VisitRoute` calls
    the route on a plain store connection, with and without the visit's start;
    `test_ingest_hangup.py` covers a hang-up while answering a kept batch, a failure whose 500
    cannot be sent, and a refused connection that is not the sender's. Each failed before
    the fix.

## 2.53.0 (2026-11-18)

Six small fixes from a review of the live dashboard: Back after the left menu, "(all others)"
last in every table, clearer AI answers, how fresh Right now is, why Leads & sales opens on
7 days, and an example in the help.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting, no recount.

### Changes

- **"← Back to" no longer points at an unrelated old screen after the left menu (SKALD-27).**
  After opening a drawer or a page's story and then picking another section in the left menu,
  the line over the tab kept the old step: AI & bots said "← Back to Landing page: /pricing/",
  Leads & sales "← Back to AI answers" (seen on a live site, 17 Nov). A section or page picked
  in the left menu, its settings links or the phone's tab bar now starts a new trail there, so
  there is no Back line until you go deeper. Links inside a page keep the trail as before.
  **Who it affects:** everyone using the dashboard. **What to do:** nothing. **How it was
  checked:** `tests/js/crumbs.mjs` (a menu click gives a one-step trail and no line; a link
  after it adds a step; a mark for another tab is not used), failing before the fix.
- **"(all others)" stays the last row of a table, whatever the sort (SKALD-29).** Traffic ›
  Pages › Landing pages, sorted by Most visits, showed "(all others) 28" second, between "/"
  (30) and the real pages (seen on a live site, 17 Nov). That row is what each day's list cut
  off, added up, not a page, so it now stays last in every table and grid, in either direction
  and after a filter or search. Its figures are unchanged. **Who it affects:** everyone using
  the dashboard. **What to do:** nothing. **How it was checked:** `tests/js/tables.mjs`
  (sorted both ways, the folded row is last and the others keep their order; both table
  builders use it), failing before the fix.
- **AI answers: the empty "From an answer to a lead" card says what it measures, and the New
  profile form no longer opens by itself (SKALD-30).** On a live site with AI answers off, the
  card said "No assistant cited one of your pages in an answer from 18 Oct to 16 Nov yet"
  while ChatGPT had sent visitors that week (17 Nov). The card starts from Skald's own sample
  of API answers, so it now says that: with AI answers not set up, there is no sampled answer to
  follow; with them on, "None of the answers Skald sampled … cited one of your pages", and that
  the sample is not every answer people get. Both point to AI assistants, where the visitors
  assistants sent are counted. With no profile yet, the page also opened the "New profile" form
  on its own with "Loading the settings…" for several seconds; it now opens only on "+ New
  profile", and the settings are fetched as the tab opens, so the form shows at once. No figure
  changes. **Who it affects:** admins and members looking at AI & bots › AI answers. **What to
  do:** nothing. **How it was checked:** new `tests/js/ai-answers-tab.mjs` (the words with AI
  answers off and on, no form without "+ New profile", one settings request, the form without a
  wait).
- **"Right now" says it is counted every few minutes (SKALD-31).** On a live site the card said
  "Updated 4 min ago" several times while the requests chart beside it moved every 15 seconds,
  so the list of people looked stuck, and a new visitor showed only after Refresh now (17 Nov).
  The people are counted by the live count, which runs every few minutes for each site in turn;
  that was only in the clock's tooltip. The clock now reads "Updated 4 min ago · counted every
  few minutes", next to Refresh now, which counts the site at once. The count itself is
  unchanged. **Who it affects:** everyone on Overview. **What to do:** nothing. **How it was
  checked:** `tests/js/right-now.mjs` (the clock's words, with and without a count).
- **Leads & sales says it opens on 7 days (SKALD-32).** Moving from Overview (Today) to Leads &
  sales switched the period to 7 days without a word, so Overview said Leads 0 and Leads & sales
  said 19 (a live site, 17 Nov). The 7 days are on purpose (the owner's rule of 2026-10-22: leads
  are few, and today alone was too often empty), so the period stays, and every Leads & sales
  tab now says under its heading "Leads & sales opens on 7 days, today included: leads are few,
  so today alone is often empty. Other sections open on Today." The line shows only while the 7
  days are the section's default, not when a period is picked or named in the link. **Who it
  affects:** everyone who opens Leads & sales. **What to do:** nothing. **How it was checked:**
  `tests/js/sales-period.mjs` (said with no period, not with one named, only in Leads & sales)
  and `tests/js/leads-period.mjs` (the line on the Leads tab).
- **Help: an example in Connections uses example.com (SKALD-37).** The invite example in
  Connections named a real host; it now uses `example.com`, like every other example. No
  behaviour change.
- **Tests: three Leads & sales test files now run with the suite.** `sales-period.mjs`,
  `sales-rate.mjs` and `sales-routes.mjs` passed by hand but no test ran them; they run from
  `test_navigate_js.py` now.

## 2.52.0 (2026-11-18)

The weekly mail's Top pages count every read of a page, "What changed" says which window
each line covers, and the uptime row is left out when no uptime check is set up.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting, no recount.

### Changes

- **The traffic mails: a true weekly Top pages, "What changed" says its window, no empty
  uptime row, two wording fixes (SKALD-12).** Found by checking one site's daily mail (15 Nov 2026)
  and weekly mail (9-15 Nov) against `skald audit` and `skald compare`: every other figure
  matched.
  - **Top pages in the weekly mail undercounted.** The list was the sum of each day's top 50
    pages, so a page read on busy days outside the day's top 50 lost those reads: one page
    showed 6 reads instead of 8, and in a test week a page read every day showed 4 instead of
    7. The weekly mail now lists each page by every read, from each day's full page
    counts, the same list Compare in the dashboard and `skald compare` read
    (`mailer.whole_pages`). The dashboard's other page lists are still summed from each day's
    top 50. A week with a day collected by older code keeps the summed list, and the card says
    it may miss pages and that Compare counts every read.
  - **"What changed" names its window.** The daily mail shows the same lines as the weekly:
    week-on-week changes and ideas from the last 30 days. The idea lines now say "in the last
    30 days". The card's note says which window each kind of line covers: comparisons say
    theirs (week on week, 30 days on the 30 before, the last 30 days), while a spike, a drop
    or a "New" line is about the mail's last day alone, named in the note. A page where no
    visit went on says "none went on" instead of "almost none went on (0 more pages)".
  - **No uptime row without an uptime check.** "Uptime (our 5-minute check)" showed "—" in
    every mail of a site with no heartbeat rule. It is left out until a heartbeat rule is set.
  - **Wording:** "Server errors (5xx), all requests" (it counts bots and scanners too, not
    visitors), and the footer points to Settings › This site › Mail & reports instead of
    "mail.to", which Gmail turned into a link to an outside website. An install without the
    dashboard names the to list in the mail section of config.yml.
  - **Who it affects:** everyone who gets the daily or weekly mail. **What to do:** nothing; no
    stored figure changes and nothing needs a recount. **How it was checked:** new tests
    (`test_mail_top_pages.py`, `test_mail_windows.py`, uptime and wording in
    `test_mail_html.py`), each failing before the fix; a week's page list adds up to its pages
    read, and holds the same views as the per-page list the audit recounts.

## 2.51.0 (2026-11-18)

The site switcher scrolls inside the window however many sites you have, and with seven or
more it has a **Find a site** box.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting, no recount.

### Changes

- **The site switcher scrolls, and finds a site as you type (SKALD-35).** Seen on 18 Nov
  2026 on a laptop (1512×703 window): with 18 sites the switcher at the top of the sidebar ran
  from y=72 to y=1068, past the window's bottom. The sidebar is one screen high and cuts off
  what sticks out, so the last 7 sites and **All sites** could not be reached or scrolled to.
  The switcher had no height limit. Now it ends just above the window's bottom (above the
  tab bar on a phone), the sites scroll inside it, and **All sites** stays below them. It
  opens scrolled to the site you are on. With seven sites or more, a **Find a site** box sits
  at its top: typing narrows the list by site or organisation name, an organisation whose
  sites are all hidden hides its name too, and no match says "No site matches". ↓ goes into
  the list, Enter opens the first site shown, and the first Esc empties the box (the second
  closes the switcher). On a touch screen the box waits to be tapped, so the keyboard does
  not cover the list. Affects everyone with many sites, in the sidebar, the icon rail and
  the phone's top bar. Under seven sites the switcher looks and works as before. Nothing to
  do. Checked: the unit tests; `tests/e2e/switcher.mjs` (now also at 600 px high, with a
  search, no match and Esc) passes all 28 checks in a local install with 24 sites in two
  organisations; and by hand in Chrome.

## 2.50.1 (2026-11-17)

Page addresses longer than 70 characters are kept whole: right in every list, and **Open**
goes to the real page.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting.
- **Recount, then audit.** Days stored before the upgrade keep their cut paths. Recount the
  days the raw log still holds whole (`backfill --days N --force`, away from the 07:15 daily
  run), then audit them. Audit a day stored before the upgrade only after its recount: with a
  path longer than 70 characters it does not match, and `--withhold` would hold it back.

### Changes

- **Page addresses are kept whole, not cut at 70 characters (#71).** Seen on 16 Nov 2026
  in a visitor drawer: an 82-character blog address showed as its first 70 characters
  (`...-for-trash-va`), and **Open** went to a page not found. Every figure keyed by a page
  (pages read, landing pages, 404s, slow pages, journeys, the visitor drawer, Right now, live,
  the pages an assistant fetched) kept only a path's first 70 characters. On one site 61 of
  257 pages read in 30 days were cut, and two different articles that differ only after the
  70th character were counted as one row. Now both counting roads keep a path, without its
  query, to 512 characters (`path_names.py`). A longer path (a scanner's probe,
  mostly) is still cut, at 512. Funnel steps take paths up to 512 characters too, and llms.txt
  can list long pages.
  - **Days already stored keep their cut paths.** A site path of exactly 70 characters now
    shows "may be cut short" after it, with the copy icon only and no Open.
    A page whose address really is 70 characters long is marked too. A period that spans the
    upgrade can list a long page twice: cut (older days) and whole.
  - **The AI alerts** take a long page and its old cut name as one page, so the change
    starts or stops no alert by itself.
  - **Who it affects:** every site with addresses longer than 70 characters.
  - **What to do:** after the upgrade, recount the days the raw log still holds
    (`backfill --days 14 --force`, away from the 07:15 daily run), then
    `audit --day ... --withhold` for each of them. Older days stay cut, marked. **Recount
    before you audit:** a day stored before the upgrade, audited by the new version, does
    not match wherever it has a path longer than 70 characters (its history holds the cut
    path, the recount finds the whole one), and `--withhold` would hold it back. The daily
    run audits only the day it has just counted, so it is not affected.
  - **Checked:** tests/test_path_chars.py (both roads keep a long page whole, two pages that
    differ after character 70 stay two rows, a probe is cut at 512, a collected day
    recounts "all match", no `[:70]` left, the numbers equal in Python and JS, the
    alerts); tests/js/urlactions.mjs (the "may be cut short" mark, no Open); the full suite; and a before and
    after on copies of a local install with a long-address visit.

## 2.50.0 (2026-11-17)

A short daily summary mail; visit journeys no longer show pages the browser only loaded
ahead; a visit that went on past midnight is one visit in the visitor drawer.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change, no setting. The script tag (`skald.js`, `journeys.js`) is served new
  with the upgrade: nothing to change on the sites.
- Journeys of days already stored keep the old trail rule until recounted. To clean up recent
  visitor drawers, recount the days whose raw log is still on the server
  (`backfill --days N --force`), then audit them. Optional: no total changes.

### Changes

- **The daily summary mail is short and clear (#68).** Seen on 16 Nov 2026: one mail held
  155 items on 14 sites as a single block of text. The HTML part was that text in a `<pre>`,
  with long raw links and "What to do" about 100 times; a newly exposed `/.git` sat among
  to-dos; 57 lines were one WordPress site's public `/wp-json/wp/v2/pages/<id>` and
  `/hire/<id>` addresses, and 24 were "version not shown: Check your version". A first
  redesign that still listed every to-do came to 141 KB: Gmail clipped it and filed it as
  spam. Now the mail says the day and the last whole day counted ("Figures up to Sat 14
  Nov", since the 01:00 mail goes before that morning's count); four counts; **Act now**
  (possible exposures, advisories that need an update, set-up problems; new first), one line
  each with New or Still open and one link, items of one site with one name as one line
  ("Possible exposure (62)"); and an **Overview** row per site whose act-now, to-dos and
  notes figures link to their lists. No descriptions, addresses or hidden text. Every figure
  is counted from the open items, each count is the sum of its overview column (the notes
  count used to be the number of sites with notes). The HTML part uses the daily and weekly
  mails' branded layout (dark mode, the mark sent inside the mail). The subject says "11 to
  act on, 53 to-dos on 14 sites" instead of "155 things to look at". Nothing changes in what
  is found, who gets it, when, New / Still open, or what is recorded (every item is still
  carried and recorded). `ti.py summary-mail --dry-run --html DIR` writes each mail's HTML
  part to look at. Affects everyone who gets the summary; nothing to do. Checked: tests for
  the folding, the counts as column sums, the size, the HTML part, the mark and the dry run;
  full suite OK; a dry run on the live data (nothing sent or recorded), one sample sent to
  the lead developer.

### Fixes

- **Pages the browser loads ahead no longer make false moves back in a visit's journey (#62).**
  Seen on one site's visit (13 Nov), on a site whose pages carry Chrome's speculation rules
  (`prerender` and `prefetch`, `eagerness: moderate`). The visit read "pricing, consulting,
  implementation, pricing, consulting, implementation", with three steps seen in the browser
  and "under 1 s" between them. Chrome loads a linked page and its files when the pointer
  rests on the link, so two pages arrived the same second from pricing. Each one's files then
  read as a move back.
  - **Journeys (trail rule 2):** a page from the same page as the page before it, within
    2 s, is opened together, not a move back. A request that is not a page, made from a page
    loaded within 30 s, is that page's own file. The same visit now reads pricing,
    consulting, implementation. The Back button, then a click elsewhere, is still a step
    seen in the browser.
  - **The script tag and recorded journeys** send nothing while a page is only loaded ahead.
    They send one page view when it is shown, timed from then. Before, a page only hovered
    sent a page view.
  - **The visitor drawer** no longer writes "under 1 s" for a time it doesn't know. It shows
    "opened together" for two pages in the same second, and "under 10 s" or "about …" past a
    visit's first minute, where times are kept to 10 s. A step seen in the browser shows
    "time not known".
  - **Page views are unchanged.** The server log can't tell a page loaded ahead and never
    shown from one the person opened: Chrome marks both `Sec-Purpose: prefetch`, and the
    click makes no request. So the planned rule "`Sec-Purpose: prefetch` is not a page view"
    is dropped (EDGE-CASES B2, ROADMAP P0-5).

  Affects every site whose journeys hold such visits. Nothing to do for the count: new days
  use the new rule. Days already stored keep their journeys until recounted. That includes
  the visits a visitor's drawer shows, which are kept for up to 395 days. To clean up recent
  drawers after the upgrade, recount the days whose raw log is still on the server
  (`backfill --days N --force`).

  Checked:
  - the live visit's request pattern replayed: 3 pages, no browser step;
  - real Chrome against a copy of the site's speculation rules, in five cases (hover only;
    hover, then click; pass over one link and click another; a new tab; the Back button);
  - new tests for the trail rule, with both counting roads agreeing and a collected day's
    audit matching, plus tests for the tag and the drawer;
  - the full suite;
  - a before-and-after recount of 63 days of a local install's test log, with master and
    with this change, on copies of the same data. Every stored figure was the same except one
    visit's time on page, whose step seen in the browser takes the next page's time instead
    of a file's. The audit matched on all 63 days on both.

- **A visit that went on past midnight shows as one visit in the visitor drawer (#66).** Seen in
  a live drawer on 16 Nov: "16 Nov, 00:00 · 1 page, 31 min 36 s · Direct", the rest of a visit
  still going from the day before. Each day is counted on its own, midnight to midnight in the
  site's time zone, so the visit was cut in two. The part after midnight took the source of its
  first page then ("This site" or "Direct"), and both parts looked short.
  - Now the visitor drawer draws the two as one visit, tagged "continued past midnight", with
    "past midnight" on the line where the day changed. It keeps the visit's own source and
    start, its pages in order, and a form or lead from either part.
  - This only happens when the two would have been one visit inside a day: the next day,
    within the session gap (30 minutes by default), and not from a new outside site.
  - The day figures don't change. Each part stays a visit of its own day, on both counting
    roads, so totals, audits and other lists are as before. Counting such a visit once is a
    separate decision (#66, option B).

  Affects visitor drawers of sites that keep addresses. Nothing to do.

  Checked:
  - new tests for the rule (marked, or not: a new source, a longer gap, a day skipped, the
    same day; the site's own gap; nothing written) and for the drawer (joined, offsets, leads
    from either part, a visit over three days, drawn);
  - the full suite;
  - side by side with master on copies of a local install, with a returning visitor whose visit
    crosses midnight, checked in the browser.

## 2.49.1 (2026-11-13)

One odd referrer from a scanner can no longer stop a site's count.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting. A site whose live count or daily run stopped on
  such a line counts again at the next round; nothing was lost, the log still holds every line.

### Fixes

- **A referrer no URL parser can read no longer stops a count (#61).** Seen on Skald's own
  site at 00:20 UTC on 13 Nov: a router-attack scanner sent 5 requests with the referrer
  `{[RootURL]}/admin/more.html`. Python's `urlsplit` takes the `[` and `]` for a broken IPv6
  address and raises an error; four places that read referrers did not catch it, so the
  site's live count crashed on every round (Right now stood still at 00:20 for that site
  while the others went on), and the next daily run would have stopped on the same line.
  Now such a referrer has no host and no path: no source, no citation, no own-site file.
  The second counts read it the same way on their own road (one audit place caught it
  too). Affects any site whose log holds such a line; nothing to do. Checked: a new test
  runs the real line and three more like it through the day's count, its audit, the live
  count and the live audit; a guard fails if any referrer is split without catching the
  error; full suite OK; the live count of that site checked after the upgrade.

## 2.49.0 (2026-11-13)

Leads & sales in four simple tabs with one period rule; your AI assistant can ask how people reach your pages and on which page they booked; newest first everywhere; and a warning when Search Console stops syncing.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- `conversions.sqlite` moves to schema 11 on first open (a new `visits.posts_from` column, #57); a copy of the old file is kept beside it (`conversions.sqlite.v10.bak`). 2.48 and older refuse a schema 11 file, so roll back from the backup.
- Past days stay as they were counted. Leads sent by the script tag and leads Skald fills from page views get their sources again at the next daily run (#34).
- Leads & sales has four tabs; every old link still opens the same view (#33).

### Added

- **A Search Console or Bing sync that stopped now says so (#40).** Found on 12 Nov: one
  site's Search Console sync had failed on every try for 12 days, because Google said the
  Cloud project behind Skald's robot key had been deleted, and nobody knew. The only sign was
  a small red line on Settings. Now a sync that worked before and then failed on every try
  for a whole day (24 hours), or 4 tries in a row (one day of the 6-hourly syncs), counts as
  stopped. Not connected is never stopped. Then: a to-do on Overview › Insights (which
  engine, since when, Google's or Bing's own reason in one line, what to do, and one button
  to the settings), the same state on Settings › Leads & tools › Search Console & Bing and on
  Traffic › Search, `your_tools` over MCP says "stopped answering" with the reason, and one
  mail to the site's mail recipients when it stops and one when it works again, never one
  per try. A single failed try no longer mails; a sync that never worked still mails once
  at its first failure. A second count (`audit_search_sync.py`, in the daily audits) works
  "stopped" out again from the kept tries and withholds a to-do it does not bear out. Who it
  affects: every site with Search Console or Bing connected. What to do: nothing. Checked:
  `tests/test_search_health.py` (never worked, under a day, a day, 4 tries, back again, one
  mail each way, Bing the same, the audit agreeing and catching a planted change, old state
  files) and `tests/js/todos.mjs`, with example data and fake engines only.

- **MCP: `page_journeys`, how people reach a set of pages and where they go next (#51).**
  Asked by a developer working with an AI assistant: "for a given set of URLs, user
  profiles, journeys, how people come on that page". For 1 to 20 pages over whole days (at
  most 93), the new read-only tool answers the visits that read each page; how they arrived
  (landed on it, by source and referring site, or the page read just before); the page read
  next, or left the site; who they were (new or returning, lead or customer when the visit is
  proven to have sent a form, countries, devices); and the newest 20 visits, newest first,
  each with its pages in order. From Skald's stored visits, which carry no address. Days
  before the oldest kept visit are named in `not_kept`, never counted as 0. Who it affects:
  anyone using Skald's MCP; 31 tools now. What to do: nothing. Checked:
  `tests/test_mcp_journeys.py`, a second count by its own road
  (`audit_page_journeys.py`, SQL over the stored trails, run in the daily audit), and a
  read-only trial on three live sites' real visits: 75 figures each, 0 differences.

- **MCP `conversions`: by the page it happened on, and the pages read before it (#52).**
  Asked by a developer: "How did demos get booked from what page." The tool could group
  completed actions by source, first touch, landing page, country, campaign, device or
  tool, but not say on which page a demo was booked or a form sent, nor what the person
  read first. Now `by: "page"` gives the page last seen at or before the action in its
  visit, and `by: "path"` that visit's pages up to it (the 20 most common paths, each its
  last 10 pages). A conversion is tied to its visit by a proven link only, never a likely
  one: its visitor ID's page views, or the only server-log visit that sent a form within
  10 seconds of it; the answer says how many came each way. One with no such link counts
  as "page not known" ("page not known (visit not kept)" when that day's server-log
  visits are not kept), never dropped. Counted each run into `conversions.json`
  (`pages_at`, `paths_to`, `page_link`) and recounted by a new second count,
  `audit_conversions_page.py`, by its own SQL; a day the two disagree on is withheld.
  Affects anyone asking Skald through MCP; nothing to do. Checked by unit tests with
  example data (both links, the form's own second, a page in the form's own step, two
  visits sending a form at once, a day with no kept visits, a long path cut to 10) and a
  planted wrong page that withholds its day.

### Changed

- **Leads & sales has four tabs, not eight: Leads, Summary, Revenue and Funnels (#33).** The
  owner asked for it "simple and easy": eight tabs, three of them about the same leads, made
  people hunt for a figure. Where each old tab went: **Sources** is Summary's "Where they came
  from" (the five best sources, then one fold with every breakdown, the touches, likely from
  AI and the time to convert); **Calendar bookings** is Leads with **What: Demos**, its steps
  (opened, chose a time, booked, cancelled, rescheduled, no-show, won, lost) above the list,
  and its cancelled, removed and test lists under Leads' **More > Show left out**; **Events**
  moved to Traffic, since it counts what visitors did, not leads; **Find a person** is a
  search box at the top of Leads, for owners and admins (still the first result of Search or
  jump to). Summary no longer has "Count from" or Status, and no longer shows the lead
  database's own view (Lead quality by source, Funnel by source, Per day by kind), the demo
  funnel (now on Leads with What: Demos) or "Pages seen before converting", which counted
  every kind of conversion, not only leads. Who it affects: everyone who opens Leads & sales.
  What to do: nothing. Every old link opens the same view in its new place, and the new
  address replaces the old one, so Back never loops: `#sales/sources` opens Summary with the
  fold open, `#sales/bookings?bact=…` opens Leads with that kind, `#sales/events` and
  `#events` open Traffic › Events, `#sales/people` opens Leads with the box focused, and
  `#leads`, `#conversions` and links with `lsrc` or `lstage` open Summary. An old Sources
  link shows "Where they came from" first, under the figures, so it is on screen without
  scrolling. The keyboard
  shortcuts and the set-up cards' links land there too. Checked:
  `tests/js/sales-routes.mjs` (every old address, Back and Forward, the address keys),
  `tests/test_routes.py`, the e2e route table, and a click-through of the demo in light and
  dark, at desktop and phone width.

### Fixed

- **Opening a visitor could show another visit when the day's visit numbers moved (#56).**
  Found 12 Nov while checking the drill-downs: the page opens a visitor by its place in the
  day's list (day 2026-11-12, number 14). A late log line or a shipped batch can shift those
  places between two counts, so the page and the server could mean different visits, and an
  owner or admin could see another address's visits in the drawer. Now the page also sends
  the visit's start (site time, to the minute): the server opens the visit only when it
  started then, else the one visit of that day that did, and with none it says the place
  changed and to reload, never another visit. The same check on a visit's recorded sessions
  and on Right now's newest visits. Who it affects: owners and admins on sites that keep
  addresses. What to do: nothing. Checked: `tests/test_firsttouch.py` (a moved place, a start
  no visit has, a bad start refused), `tests/js/visitor-short.mjs` (the page sends it).
- **A booking's page came out "page not known" when the visit's page times rounded
  together (#57).** Seen in a read-only trial of the MCP `conversions` tool by page (#52)
  on 12 Nov: on one site, 3 of 3 bookings tied to their visit through the server log came
  out "page not known". A visit's page times are kept rounded (to 10 seconds after the
  first minute, then to the minute), so a page in the form's own step could be before or
  after the form, and Skald rightly refused to guess. Now each form a visit sends keeps the
  page it was sent from (its referrer on the site) beside its time, in a new column
  `visits.posts_from`; that page is the one the booking happened on, and the path runs to
  it. A form with no referrer from the site keeps the old rule. The answer says how many
  came this way (`page_form` in conversions.json, `page_from_form` in the tool). Who it
  affects: sites that keep visits with addresses and get forms through the server log.
  What to do: back up before the upgrade (`docker exec skald skald backup`);
  `conversions.sqlite` moves to schema 11 on first open, a copy of the old file kept
  beside it (`conversions.sqlite.v10.bak`). Days kept before stay as they were: their
  forms have no recorded page, so they keep the old answer, never a guess. Checked: unit
  tests with example data (a page in the form's own step, a page not in the trail, a page
  read twice, an old row with no page, a list out of step with the forms, the upgrade from
  schema 10 with its copy, an older Skald refusing schema 11), a second count by its own
  SQL (`audit_conversions_page.py`, json_each over the forms and their pages) that agrees
  and withholds a day with a planted wrong page, and the whole suite.

- **Paid customers showed as coming from stripe.com, and script-tag leads as "Not
  recorded" (#34).** Seen on the Leads & sales and Sources tabs: a buyer who paid on
  Stripe Checkout or PayPal came back with the payment page as referrer, so the visit after
  the payment was a new visit from "Other website: checkout.stripe.com", and the lead or sale
  made in it took that as its source; and a lead sent by the page's script tag did not take
  the source of the visit it was sent from (only the source its own event carried), so some
  read Unknown (shown Not recorded) or Direct. The owner's decisions of 11 Nov: (6) a referrer that is a payment page
  (`checkout.stripe.com`, `paypal.com`, `www.paypal.com`, `checkout.paypal.com`, one list in
  `payment_names.py`, plus a site's own `site.checkout_hosts`) is the new source
  type **Returned from payment**. Back within the 30-minute visit gap it continues the open
  visit, which keeps its source (splitting it would add a reader who is not there and hand
  the lead to the payment page); later it is a visit of its own under that label, never a
  referral, with the referrer row `(payment page)`. A lead or sale after it keeps the source
  of the visit before it (the same browser's page views, or the sender's first touch), and
  it is never a lead's source, first touch or assisting source. (7) A script-tag lead's
  source is now the source of the visit it was sent from, by its visitor ID's page views
  (filled by Skald); only with no page view to prove a visit does its event's own source
  stay, and a payment page's is then Not recorded. Who it affects: every site whose buyers
  pay on Stripe Checkout or PayPal, and every site with the script tag's visitor IDs on. What
  to do: nothing. Traffic days already stored keep their figures unless someone counts them
  again (`backfill --force`, then `audit --day ... --withhold`); script-tag leads and leads
  Skald filled from page views are filled again at the next daily run, so their sources on
  past days change then; the lead database's figures are worked out afresh on every build.
  Checked: `tests/test_payment_and_beacon_sources.py` (a Stripe return inside the gap keeps
  the search source; after the gap it is Returned from payment and adds no referral; PayPal
  the same; a script-tag lead takes its visit's source; one with no proven visit keeps its
  own, and from a payment page stays Not recorded), both rules recounted by their own second
  roads (`audit.py` with `audit_labels.py` for visits, `audit_filled.py` and
  `audit_leads.py` for leads, `audit_conversions_figures.py` for assisted sources), which
  agree and catch a planted change; the whole suite.
- **The same click showed different counts on Leads & sales (#32).** The owner saw it: "the
  same click showed different counts". Leads counted 7 days up to today from every tool,
  while Summary and Sources counted 7 whole days up to yesterday, from the lead database by
  default, and some tables counted button clicks or a site's own actions as if they were
  leads. Now every tab reads one period, from one function: 7, 30 and 90 days, All time and
  a custom period that ends today include today so far, marked live; Yesterday is that whole
  day. Every Leads figure counts leads only: forms sent and demos booked, completed, never a
  click, a payment or an app's own action. So Summary's Leads tile and the Leads tab show the
  same number for the same period. A completion rate is shown only where the page's script
  saw both the starts and the completions; anywhere else it says "not comparable", with one
  line why, on Summary's table and on Leads' booking steps alike. Compare is off by default
  on Leads & sales, because each period holds today so far. Revenue per visitor, for a period
  that ends today, is taken over its whole days (today's visitors are not whole until the day
  is), and says so, instead of going blank. Who it affects: everyone who reads
  Leads & sales; a figure on Summary can move up (today's leads are now in it) or down (a
  non-lead action is no longer in it). What to do: nothing. Checked: a second count for the
  new figure, `conversions.json`'s `today.periods` (the 7, 30 and 90 days that end today),
  recounted in one SQL window per period by `audit_conversions_leads.check_periods`, so a sum
  that does not agree is withheld (`tests/test_leads_today_period.py`); the page compares its
  own figure with that block and withholds it, with why, when they differ
  (`tests/js/sales-period.mjs`); the rate rule in `tests/js/sales-rate.mjs`; the same count on
  Leads, Summary and Revenue for 7 and 30 days; and a source check that no Leads & sales tab
  builds a period of its own.

- **A drill-down on today lagged Right now and did not say how old it was (#53).** Seen on
  a client's site on 12 Nov: Right now showed the owner's visit from a city, and the city's
  panel did not. The panel read the page's data file, which the page re-reads every two
  minutes, and its request and period parts were kept from the first time the tab opened
  them. Now a panel opened on Today reads the newest count at once, says "as of 17:24"
  beside its visits, reads its request and period parts fresh every time, and lists the
  latest visits newest first (visits that started in the same minute: the later one on
  top). Who it affects: every site. What to do: nothing. Checked: `tests/js/live-newer.mjs`
  (newest first with the tie-break; the as-of words only on Today), the whole suite.
- **Newest first everywhere: lists that showed or kept the oldest rows (#55).** The owner's
  rule (12 Nov): every list ordered by time shows the newest on top. Some did not, and a
  few that were cut to a limit kept the oldest rows and dropped the newest. Now newest
  first, and a cut list keeps the newest: a lead profile's "Everything they did" and its
  visits; Find a person's pages seen by its visitor IDs (500), its conversions (500), its
  visits (one list, not grouped by address) and the visits at a lead's time; the journeys
  on the Conversions lists (the newest 200 pages kept, read in time order as a path); the page-script visits in the visitor drawer (500); a
  lead's own visits (200); open security items on the page and in the summary and
  right-away mails; a visit's recorded sessions and a session's log visits; pending
  invites. Closed alerts are now listed by when they closed, with a Closed column, on
  Site › Alerts and Health › Alerts. Left in time order on purpose, because each is a
  path: the pages inside one visit, the steps of one lead or conversion, and a page
  story's firsts. "First came from" still names the earliest visit. Who it affects: owners
  and admins who look people up, everyone who reads alerts or security items. What to do:
  nothing. Checked: `tests/test_newest_first.py` (newest on top, and with more rows than
  the limit the newest kept; each fails on the old code), new tests in
  `test_accounts_invites.py` and `test_recorded_journeys.py`, `tests/js/closed-alerts.mjs`,
  `tests/js/lead-profile.mjs`, and the whole suite.
- **"Next update" and "late" now follow how often the live count really runs (#54).** On a
  server with many sites, one live round of them all takes 5-6 minutes, so the scheduler's
  2-minute turns in between are skipped. The footer counted down two minutes and then said
  "next any moment" for most of every round, and Data quality showed amber "late" badges on
  the live count and the alert check for part of every round. Now each job keeps the gaps
  between its last few successful runs (`runs.json` `gaps_s`; a gap over 6 hours, a stopped
  server, is left out), and uses their median, never less than the plan. The footer says
  "next in about N min" to that time, and "any moment" only once it has passed. Data
  quality says how often a job really runs ("every 6 minutes (measured)",
  `measured_every_min` in `quality.json`) and calls it late only after twice that; the MCP's
  `site_health` uses the same figure. About 100 places that said the live count runs every
  2 minutes (dashboard, help, docs, website) now say every few minutes, and that Refresh now
  counts the site at once. Who it affects: every install; most visible with many sites. What
  to do: nothing; a server measures its round after its first three live runs. Checked:
  `tests/test_live_round.py` (gaps kept, median, a long gap left out, an old `runs.json`
  loads, late after twice the measured gap, the MCP), `tests/js/live-round.mjs` (the
  footer), the whole suite. Also: an upgrade by `upgrade.py` (servers set up with install.sh) waits up to 10 minutes for a running live round, not 2, and Site › Alerts says the check runs every few minutes.

## 2.48.2 (2026-11-12)

Right now never steps back: an older count no longer replaces a newer one, so a visitor you just saw does not vanish again.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting.

### Fixes

- **Right now: an older count no longer replaces a newer one (#50).** Seen on a client's
  site on 12 Nov: the owner opened a page, pressed Refresh now and saw their visit; two
  minutes later it was gone again. Live counts overlap (the server's round of every site
  takes minutes, Refresh now counts one site at once), and a round that had started
  earlier finished later and saved its older count over the newer one. The same could
  happen in four more places, found by a review of the whole app. Now:
  - a count is saved under a lock, and only when it reaches further than the one already
    saved; an older one is dropped with "a newer count is already saved; kept it";
  - today's kept visits (the person search) are replaced only by a run that read further
    (a "kept up to" marker beside the count);
  - one page redraw per site at a time, each drawing the newest saved count, so a redraw
    that started on an older count never finishes last;
  - one alerts check per site at a time, so two overlapping counts cannot mail one alert
    twice;
  - an open dashboard takes a refreshed count only when it is later than the one shown.

  Who it affects: every site, mostly busy servers with many sites. What to do: nothing.
  Checked: `tests/test_live_newest.py` and `tests/js/live-newer.mjs` (an earlier count
  finishing later leaves the saved count, request list and kept visits untouched; a
  later count and a new day still write; draws wait their turn; the first test fails on
  the old code), the whole suite.

## 2.48.1 (2026-11-12)

Each page's index status comes in about four times faster, and a check stopped part-way keeps what came in.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting.

### Fixes

- **The index status check was slow and kept nothing until it ended (#49).** Seen on
  a client's site right after 2.48.0 went live: the URL Inspection step after a Search
  Console sync asked Google one page at a time (about 6.5 s each, 22 minutes for 200
  pages) and kept every answer in memory until the end, so a job stopped part-way (an
  upgrade, a restart) lost every answer while Google still counted them against the
  day's quota. Now four pages are asked at once and the answers are kept 20 at a time:
  200 pages take about 5 minutes, and a stop keeps what came in. A refusal still stops
  further asking. Who it affects: every site with Search Console connected. What to do:
  nothing. Checked: `tests/test_search_inspect.py` (several pages in flight at once; a
  refusal part-way keeps the batch before it and the day's count), the whole suite.
- **Docs: Restricted access is enough for index status.** Google answered a client site's
  Restricted robot for all 200 pages on 12 Nov; the help and `INTEGRATIONS-SEARCH.md`
  say so.
- **No client named in a test note.** `tests/test_crawler_browsers.py` named a client's site in its
  opening note; it now says "a client site". Nothing to do.

## 2.48.0 (2026-11-12)

Search Console for AI agents: the MCP's new search_performance gives Google's own clicks, impressions, CTR and position per page and day, with the page's queries and countries and whether Google has it indexed. A page's story shows Googlebot's and Bingbot's latest fetch and its time on page, counted from the log.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- **History schema 15** (a new table, `search_inspect`): the first start copies the history file to `history.sqlite.schema-v14.bak`, then adds the table. Check there is room for one more copy.
- New setting `search_console.inspect_per_day` (200; 0 turns URL Inspection off).
- A page's latest crawl fills from the next collect on; `backfill --force` fills the stored days. Countries per page start with the next Search Console sync; a 16-month backfill fetches them for the past.

### New

- **Search Console for AI agents, and each page's index status (#41, #45).** A client's
  page tracker reads Skald through the MCP and needed Search Console's figures per page to
  see whether 45 rebuilt pages were found: none of the 29 tools gave clicks, impressions,
  position or whether a page is indexed. Now:
  - **`search_performance`**, a new read-only MCP tool (30 tools now): Search Console's (or
    Bing's) own clicks, impressions, CTR and position per day, for the whole site or one
    page (every address of the path added), with the page's top 10 queries and countries
    (Skald now keeps each page with its country, `page_country`, counted by page and re-added
    by the audit like every stored table; days fetched before are named, never 0); without a page,
    the site's days, top pages, top queries and countries. A day not stored is named; a page
    with no row is 0 only on a day whose page table is complete, else "not known" (null),
    never 0. Labelled as the engine's own figures, never added to Skald's visits.
  - **Index status per page.** After each good Search Console sync Skald asks Google's URL
    Inspection about up to 200 pages a day (`search_console.inspect_per_day`, 0 turns it
    off): the pages Google showed in the last 28 days, then pages people read that Googlebot
    fetched, never-asked first. Google's answer is kept as given, one row per page and day
    for 16 months (history schema 15, table `search_inspect`): indexed, crawled or
    discovered but not indexed, not seen by Google yet, or excluded with Google's reason, its last
    crawl, and the canonical Google chose against the page's own. A refusal (permission,
    quota) is kept in the sync state and never fails the sync.
  - **`your_tools`** also names Search Console's and Bing's state (answering, last try
    failed, stopped answering) and when it last answered.

  Who: anyone using the MCP with Search Console connected. To do: nothing; the upgrade to
  schema 15 copies the history file aside once (DEPLOY.md). Checked: tests against the fake
  Search Console (the answers kept as given, the daily budget, a refusal, never-asked
  first, nothing asked twice in 20 hours), the tool's figures on a fixture (two addresses of
  one path, a complete and an incomplete page table, a missing day), and the second count
  `audit_search_pages.py`, run by the daily audit, which recounts the tool's per-page days
  and the index counts by its own SQL and catches a wrong figure.

- **A page's latest Googlebot and Bingbot fetch, beside the first (#44).** A client's page
  tracker rebuilt more than 45 pages from 10 Nov and could not tell whether Google had fetched
  the new versions: the page story (MCP `page_story` and Traffic > Pages > a page) gave only each
  crawler's first fetch, weeks old. Now it also gives each one's latest fetch and the status it
  got (`milestones.googlebot_latest` / `bingbot_latest`, `{"at", "status"}`; null when the
  crawler never fetched the page since the logs began), and the page story shows it as
  **Latest crawl** under the firsts. Same rule as the first fetch: verified Googlebot or Bingbot,
  and a page view (200-299 or 304), never a redirect or an error. Kept for good in the page
  milestones table (no schema change, no setting), so it survives log rotation; a day collected
  again never moves it back. Pages gain it from the next collect on (a `backfill --force` fills
  it for the stored days). Who: anyone reading a page's story; nothing to do. Checked: tests for
  the first and latest, a 304, a 404 and a 301 left out, a re-collected earlier day, pruned
  stored days, the command line and the MCP text; the audit recounts each day's latest fetch from
  the raw log (`audit_release2.FirstsRecount`) and a changed status in history fails it.
  A day kept before 2.48 has no latest fetch: the audit leaves it out for that day (not
  recorded) rather than calling it a mismatch, found by auditing 11 Nov on a copy of the live
  data before release.

- **Time on page from Skald's own log, per page per day (#46).** A client's page tracker read
  time on page only from Google Analytics, which stopped answering from 1 to 12 Nov. Skald
  already kept, per page per day, the seconds from each view to the visit's next view; the page
  story now shows it: `time_on_page` `{"median_s", "measured", "not_measured_last_page"}` per day
  in `days[]`, and over the whole, checked days at the top (with `min_measured` and `days`). A
  view that was the visit's last page has no next view, so it is not measured and is counted
  apart; under 5 measured views the median is withheld (null), never 0. Shown in the MCP
  `page_story` text and under the page story's daily chart. An estimate: the log sees when the
  next page was asked for, not how long someone read. Who: anyone who wants time on page without
  Google Analytics; nothing to do (the stored days already have it). Checked: tests for the
  median, the minimum, the last page and the whole days; a new second count
  (`audit_page_time.py`) recounts each day's seconds per page from the raw log and the shown
  figure by its own median, and fails on a changed day; until now those stored seconds were not
  recounted at all.

## 2.47.0 (2026-11-12)

Overview is one page with Right now on top: who is on the site now, the page each person is on, New, Returning, Lead or Customer, and Refresh now that counts this site at once. A lead's drawer shows their profile, and a visit that sent a lead carries a Lead or Customer pill.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting. `#overview/realtime` links still work (they open Overview for today).

### New

- **Overview is one page, with Right now on top (#43).** The owner could not see who was on the
  site at that moment: the visitor figures were 4 to 7 minutes old with no way to count again,
  Summary and Real time showed the same thing twice, and "What converted today" and "Where
  today's visitors came from" were confusing on the main page. Now:
  - **Right now**, on top of Overview in every period: people on the site now, the last 30
    minutes minute by minute, and the people here now, one row each: where they are and their
    device, the page they are on now (copy and open), time on the site, pages, where they came
    from, and a pill: **New** or **Returning** (with how many of the last 30 days and where they
    first came from), **Lead** or **Customer** when the visit carries #31's proven mark. No pill
    when Skald cannot tell (never shown as New). A row opens the visitor drawer; the first six
    are listed, the rest in a fold kept in the address.
  - **Updated 40 s ago** says how old the count is, and **Refresh now** counts this site at once:
    `POST <page>/refresh` now runs `live` for that site only (`--site`), not every site (which
    took about 4 minutes on an install with 14 sites, longer than the run's 90-second limit), answers JSON when
    the page asks for it, keeps one run at a time and a 15-second gap per site; a site the
    install does not have is refused and nothing runs. Saving internal addresses, funnels or a
    test mark also recounts only that page's site now.
  - Real time is no longer a tab: its requests chart, map, pages being read, newest visits,
    sources, devices and machines now sit under today's tiles, then the flow. `#overview/realtime`
    opens Overview for today. "What converted today" and "Where today's visitors came from" left
    the page (they stay on Leads & sales and Traffic › Sources).
  - The live run's `doing` rows carry `returning` and `days_seen` (visitors.py's labels, the
    ones the visit list shows). No figure is counted anew: every number is Real time's, which
    `audit --live` recounts.

  Who: everyone who opens Overview. To do: nothing. Checked: tests (`tests/js/right-now.mjs`,
  the refresh helper's per-site run and JSON answer, routes, the realtime `doing` labels), the
  full suite, and the demo build in a browser (Today and 7 days, a row opening its journey,
  `#overview/realtime` landing on Overview, Refresh now in the demo).

- **A lead's profile in its drawer, and a Lead or Customer pill on visits (#31).** The owner
  asked, about a new customer, to see "everything about him in his profile", and a pill on a
  visitor who is a customer. Before, a lead's drawer on Leads & sales > Leads showed its steps
  and facts but not the visits that sent it: you had to search its reference in Find a person.
  Now owners and admins see **Their profile** in the lead's drawer: who (name and email, only
  where the site keeps them), everything they did with its time and value, where they first came
  from and every visit in order with its pages, each marked proven or likely. It is asked by the
  lead's reference, like Find a person, and written to the audit log; the link keeps only the
  lead's row number. On Traffic > Visitors and in the visitor drawer, a visit proven to have sent
  a lead (the only visit that sent a form at the lead's time) shows a small **Lead** pill, or
  **Customer** when that person has paid; a likely visit never gets one. The pill is a label,
  never counted; the daily second count (audit_lead_visits) now finds every pill again by its
  own road. Who: owners and admins for the profile; every member sees the pills. Nothing to do.
  Checked: Python tests on a sandbox shaped on a real lead (proven, likely, two visits at one
  second, a test row, a lead that has not paid, app.json carrying the pill on that visit only,
  the audit catching a wrong pill), and tests/js/lead-profile.mjs (the profile for an owner,
  none for a viewer, no reference or email in the link, the pills on the list and the drawer).
  Speed: the pills cost the live run one read-only look at the conversions store per site (the
  last days' finished conversions and the visits that sent a form around them).

## 2.46.6 (2026-11-12)

Right after an upgrade every dashboard page shows the new version at once; and a small Find a person fix.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting.

### Fixes

- **Fix: right after an upgrade, a dashboard could show the old screens (#38).** Checking 2.46.5
  live on 12 Nov, Find a person did not show its new part though the server sent it. The live run
  replaces the shared code first and rewrites each site's page only at that site's turn, so for up
  to 2 minutes a page still named the old version and a browser ran its kept copy of the old code
  until a reload. Now a new version rewrites every site's page in the same step (`_app/VERSION`
  says which version the pages name). Who: anyone opening a dashboard just after an upgrade;
  nothing to do. Checked: a test installs a new version for one site and finds another site's page
  naming it (it failed before the fix), and a static page left as it was.

- **Find a person: no stray full stop under "First came from" (#30).** On the live check the
  full stop after the landing page's copy and open icons wrapped onto a line of its own. Removed.
  Who: owners and admins; nothing to do. Checked: tests/js/person-path.mjs and on the live page.

- Housekeeping: the 2.45.3 entry named the customer whose request led to the fix; it now says
  "a customer". Client sites are not named in public text. Nothing to do. Checked: the full test
  suite.

## 2.46.5 (2026-11-11)

Find a person shows a lead's own visits, in order: where they first came from, every page, and whether each visit is proven or likely theirs.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting.

### Changes

- **A lead's own visits, in order (#30).** Find a person showed a server-sent lead's steps but
  not how the person got there: on freshlycited.com, lead 1179's journey had to be rebuilt by hand
  from the server log. Find a person now lists that person's visits, oldest first,
  with where they first came from, every page and what each visit sent. A visit is "proven" when
  it is the only one that sent a form within 10 seconds of the lead, "likely" when it has the same
  address and browser within a day; a step no visit is proven for is listed as not matched. Owners
  and admins only; never counted in a figure. Who: every site that keeps addresses with its visits;
  nothing to do. Checked: lead-visit tests (proven, likely, another browser not linked, two
  visits at one second prove nothing) and tests/js/person-path.mjs. Second count:
  `audit_lead_visits.py`, run every day by run-daily, finds each conversion's proven visit again
  by its own road and checks every likely visit against the rule; a mismatch ends the run with
  exit 1 (no figure is withheld: these links are never counted).

- **Website: the 2.46.4 "What's new" entry closed properly.** On skaldanalytics.com/whats-new/
  the 2.46.4 entry was missing its closing tags, so the 2.46.3 entry sat inside it. A release
  helper mistake, fixed the same evening. Who: website readers; nothing to do. Checked: every
  list and box on the page opens and closes in order (an HTML tag check), site build problems none.

## 2.46.4 (2026-11-11)

Funnels count the leads your site sends, the default funnel fits a site without a pricing page, and three small Leads & sales fixes.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting.

### Fixes

- **Funnels count the leads your site sends (#25).** On a site without a lead database (its leads
  come from its own server or a tool, through the hooks), every lead step of a funnel read
  "not recorded": freshlycited.com's default funnel never showed its sign-ups. A lead step now adds
  up the leads the site sent on the funnel's visit days, from the day counts Leads & sales already
  shows (each checked by its second count; a day that failed is left out), each lead once. With a
  starting source it shows "-" (a lead's first touch is not the visit's source). A lead step may
  also name any action the site has sent (Add a step › "A lead, sent by your site"). Sites with
  a lead database are unchanged. Who: every site on the hooks; nothing to do. Checked:
  tests/js/funnel-leads.mjs (counts, a withheld day, the page), funnel tests.
- **The default funnel has no Pricing step (#25, #27).** "Landing to lead" required a pricing page
  in order, so on a site without one (freshlycited.com) every step after the first read 0. It is now
  landed, a sign-up or contact page, then the lead steps; its lead steps no longer say
  "(lead database)". A saved funnel can still have a pricing step. The default keeps no daily
  history, so none is lost. Nothing to do. Checked: funnel tests.
- **Calendar bookings no longer shows another action's sale (#27).** Since 2.46.3, freshlycited.com's
  Calendar bookings › Every stage showed a "Sign-ups" row with its $25.00 sale while "Demos" was
  chosen: the page narrowed every figure to the booking except the new sales by action. It now
  narrows those too, and on a range with no booking it says "No booking in this range" (it said
  "No conversion", on a day with five other conversions). Affects every site with sales; nothing to
  do. Checked: tests/js/summary-sales.mjs, and on the live page before the fix.
- **A form page called /sign-up or /register counts (#27).** Funnels' "Sign-up, contact or
  early-access page" step and Leads › Funnel's "Opened a form" matched `signup` but not `sign-up`:
  freshlycited.com's form page (16 visits on 4–11 Nov) was never counted. The list gains
  `sign-up` and `register`; the second count (audit_leads) takes the same list, so both move
  together. Counting change: sites with such pages show more "Opened a form" visits from the next
  build (every build recounts every day); nothing to do. Checked: a new leads test.
- **A visitor's "Leads and conversions (n)" counts each lead once (#27).** One lead with a sign-up
  and a payment on its reference read "(3)": the heading added the steps and the reference. It now
  counts what the part lists. Checked: tests/js/visitor-drawer.mjs.

## 2.46.3 (2026-11-11)

Leads & sales › Summary shows a payment: a Sales figure and each action's sales and value, and no completion rate clamped to 100%.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting. conversions.json's `revenue.by` gains `action` on the first build.

### Fixes

- **Leads & sales › Summary shows a payment (#26).** On freshlycited.com today a sign-up paid $25.00, yet Summary showed only "Leads 1" and "Won 0": no sale anywhere. Summary now has a **Sales** figure (sales and their value per currency, the Revenue tab's figures) and the table, renamed **What people did**, has **Sales** and **Value** per action; a sale belongs to the lead it was paid for (revenue's new `by.action`, the lead's own action, counted again by `audit_revenue`). Columns and tiles of stages a site has never sent in the file's days (Started, Abandoned, rate, Cancelled or no-show, Won, Lost, Demos booked) are left off (freshlycited.com keeps Won, Lost and Started: it sent them in October; it loses Cancelled and Demos booked), and **Count from** is gone on a site with no lead database. Who: every site with sales; nothing to do. The completion rate is no longer clamped to 100%: an action whose completions came partly from your server or a tool (no start to match them) says "not comparable"; freshlycited's 30-day sign-ups read 100% from 25 starts and 84 completions. Checked: a column-by-column check of every Leads & sales tab on freshlycited.com against the live store (the rest is #27), `tests/js/summary-sales.mjs` (freshlycited's day), revenue tests with a second count, the full suite.
- **Two tests no longer fail on a busy machine (#29).** Publishing 2.46.3 failed twice while the
  Mac ran other projects: the live speed check timed itself by the wall clock (15.6 s against
  15 s; about 3.4 s when quiet), and a test server's temp folder was removed while a handler
  thread still wrote into it. The speed check now counts CPU time; the folder clean-up ignores a
  late write. Affects nobody using Skald; nothing to do. Checked: both files' tests pass.

## 2.46.2 (2026-11-11)

A fix for 2.46.0: an opened failed fix says plainly what is still wrong, and addresses only bots ask for no longer fail a lost-pages fix.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting.

### Fixes

- **Insights: an opened failed fix says plainly what is still wrong (#23).** On one site, an
  opened failed "Old pages still answer Page not found" card was confusing: the AI assistant's "Done" note and a week-old check ("4 fixed, 46 not yet ... none answered
  404") read as good news above a Failed card, there were six actions, and the list mixed 2
  real pages with 4 addresses only bots probe (`/wp-/`, `/_astro/`, `/*/`,
  `apple-app-site-association`), which the assistant had left as not found on purpose. Now an
  opened failed fix shows "Still not found since your fix on <day>", each real address with
  **Send it to** (its closest live page), the bot-only addresses folded into one line ("stay
  not found; that is right for them", Show lists them, `tdbots=`), and three actions: Check
  again, Undo and History. The assistant's note and older checks sit behind **History**
  (`tdhist=`); a check just made shows its answer at once. Who it affects: anyone opening a
  failed fix. What to do: nothing. Checked: the Insights JS tests, the full test suite, the
  page in a browser (desktop and phone) with one site's real to-do list.
- **Counting change: addresses only bots ask for never fail a lost-pages fix (#23, owner's
  choice).** A still-failing old address that no person asked for since the fix, and that has
  no live page like it (`closest_page`), is named in the re-check's new `bots_only` list and no
  longer keeps the fix Failed; one with a live page to send it to, or that a person asked for,
  still does. The second count (`audit_todos.bots_only_of`) recounts the list by its own SQL and
  its own reading of the live pages, sharing only the closest-page rule, and withholds a to-do it
  disagrees with. Who it affects: sites with a lost-pages fix marked done. What to do: nothing.
  Checked: new tests (bots only passes; a page to send it to, or a person, keeps it failing; a
  nudged list or status is caught), and a read-only dry run on the live server: every site's
  to-do list built with the new code, nothing withheld (one site's fix still Failed with 4 bot
  addresses set apart, another's with 1).
- **Test fix: the "fill past days" page test waited a fixed 30 ms (2026-11-11).** On a busy
  machine the first progress read landed later, so the test sometimes saw "starting" instead of
  "4 of 9" and failed the full run (seen once in the 2.46.2 release run; 2 of 5 reruns). It now
  waits until the progress shows, up to 2 s. Who it affects: developers only. What to do:
  nothing. Checked: 30 runs in a row, 10 of them with the machine under load.

## 2.46.1 (2026-11-10)

A fix for 2.46.0: each Insights card shows only its three lines until it is opened.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting.

### Fixes

- **Fix: an Insights card shows only its three lines until it is opened (#21).** On the live
  2.46.0, a "Fixes that failed" card showed the AI assistant's done note (a paragraph and its
  files) and the last Check again result ("Checking 50 of 386 addresses ...") under its three
  lines, before Fix this and Open. The approved design keeps every card to what is wrong, why
  and what to do; the sample data the design was checked on had no such note, so it did not
  show there. Now the note and the check's answer sit behind Open, and a link to a check's
  answer opens its card. Who it affects: anyone whose to-dos were fixed by an AI assistant or
  checked again. What to do: nothing. Checked: the Insights JS tests (the card's face has no
  note or answer; Open and a check link show them), the full test suite, the page in a browser.

## 2.46.0 (2026-11-10)

Insights shows only what needs fixing, in plain words, and a fix the log still finds failing
says Failed. Crawlers that read pages in a real browser are counted as crawlers, not people.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- No schema change. Two new settings, both on by default: `site.cloud_fast_pages` (20) and
  `site.cloud_fast_seconds` (10); `cloud_fast_pages: 0` turns rule 9c off.
- People figures can drop a little where crawlers read the site in a real browser. Days
  already stored keep their figures unless recounted (`skald backfill --days 14 --force`).

### Changes

- **Overview > Insights shows only what needs fixing (#5, #6).** Insights was hard to read:
  long cards with proof sentences, five buttons each, a "Done, and did it work?" list, and the "What changed" cards below, with figures that did not match each other
  (59 visits on one card, 62 on another, for the same page). Now the tab shows only open
  problems: **To do this week** and **Fixes that failed**, one card each, in three plain lines
  (what is wrong, why it matters, Do: what to do) with no counts, percentages or dates, a pill
  (Needs fixing, Failed), **Fix this** and **Open**. Every open leaving page shares one card
  ("3 pages lose their readers", `todo=leave`). One small link, "N fixes being checked"
  (`show=checking`), lists the fixes still being checked, the ones that worked and the page
  changes marked on Traffic > Pages; with nothing open the page says "Nothing to fix right
  now." Open shows the list behind a card (a failed fix: the addresses still failing since the
  mark), its tab, and the smaller actions (Check again, Mark done, Not now, Undo). The cards'
  words are written in one place (`js/tabs/todo-words.js`), from each to-do's own fields; no
  site is typed in. What rose or fell stays on Overview > Summary. Who it affects: everyone
  who opens Insights. What to do: nothing. Checked: the JS tests of the cards, Open, the
  marks, Check again and Fix this (todos.mjs, todo-check.mjs), the full test suite, and the
  page in a browser against the approved mock-up (light and 390 px).
- **Fix: a fix that the log still shows failing says Failed (#5).** When Check again found
  every address fixed, the to-do showed "Fixed", even when visitors and crawlers kept getting
  "not found" on the days after (on one site, Check again passed on 2 Nov, then
  `/news_sitemap.xml` answered 404 twice a day). Now the daily re-check of the log decides:
  todos.json gives each to-do a `status` (open, checking, failed, passed, notnow) and, on a
  re-check, `still` (the addresses still failing, most first) and `still_total`; the card says
  "1 of 3 sitemaps is still missing". The second count (audit_todos.py) recounts the
  addresses and the status by its own road and withholds a to-do it disagrees with. Who it
  affects: any site with a to-do marked fixed by Check again. What to do: nothing. Checked: new
  tests (a passing live check with a failing log shows failed; waiting is checking; the audit
  agrees, and catches a nudged status, address figure or count), the to-do tests, the full
  test suite.
- **Fix: Skald's own addresses are no longer "lost pages" (#16).** Skald's beacon
  (`/traffic-beacon/`) answers 404 to anything but its own posts, so crawlers that found it in
  a page were counted as asking for an old page: on one site, lost pages said 409 addresses and
  592 asks, 152 of them the beacon's, and the lost-pages re-check counted 82 "not found"
  answers since the fix, 74 of them the beacon's. Now `/traffic-beacon`, `/traffic-js/`,
  `/traffic-hooks/` and `/traffic-ingest/` (any case, with or without a trailing slash) are
  never a lost page, a Markdown or sitemap ask, or an address a re-check counts, on both roads
  (lost_pages.py and its second count). Look-alikes such as `/traffic-beaconx/` stay pages.
  Who it affects: every site with the beacon or the page script on. What to do: nothing; the
  next data update counts without them. Checked: new tests (both roads leave them out and
  keep the look-alikes, the audit agrees and names a beacon row slipped back in, the re-check
  never counts them), the to-do tests, the full test suite.

- **Counting change: crawlers in a real browser are no longer counted as people.** One site's
  31 Oct showed about 400 scroll events in two hours, counted as people's. OpenAI's crawler
  rendered pages in a real Mac Chrome: its page loads named the crawler and were counted right,
  but its page script's events did not, so they counted as people's. Checking a week of every
  site's logs also found headless browsers on Amazon and Google Cloud reading exactly 20 pages
  in a minute or two, counted as people on most sites. Two new rules, both
  counted on both roads: (1) a normal browser name from an address on a crawler's own published
  list (Google's common crawlers, Bing, Apple, OpenAI's GPTBot, OAI-SearchBot and OAI-AdsBot,
  PerplexityBot, DuckDuckBot) is that crawler, verified, not a person; lists a person can be
  behind (ChatGPT-User, Perplexity-User, Google's user fetchers) are left out (CLASSIFICATION.md
  rule 5b). (2) A browser from a hosting or cloud network that reads 20 pages or more at 10
  seconds a page or faster in one visit is "too fast to be a person" (rule 9c; settings
  `site.cloud_fast_pages`, `site.cloud_fast_seconds`, 0 pages turns it off). Before, a cloud
  address was only a flag, because people on a VPN come from there too; a VPN reader that fast
  is now counted as a bot, the price of the rule. Who it affects: sites with the crawler lists
  on (`bots.ranges_dir`, on by default in Docker); people figures can drop a little where such
  crawlers read the site. What to do: nothing; days already stored keep their figures unless
  recounted (`skald backfill --days 14 --force`). In-page events arriving one at a time follow
  rule 1, not rule 2 (it needs the whole visit), and 31 Oct's events stay as they are, with this
  note. Checked: new tests (both rules, the edges that stay people, the audit agreeing and
  catching a nudged figure), the full test suite, and a dry count of a week of every site's live
  logs, old rules against new, read only.
- **Fix: a weekly mail that cannot go out no longer stops the Monday run.** On Mondays the
  weekly mail is refused when its week is not complete (a site that started mid-week, or a day
  in it held back). That refusal stopped the whole morning run, skipped everything after it,
  and sent "[Skald] Daily run failed" (seen on two Mondays for one site). Now it skips that
  one mail with a line in the run log ("weekly mail skipped: ...; the run goes on"); the run
  goes on and ends ok. A mail that fails to send (the mail server) still fails the run as
  before. Who it affects: every install with the weekly mail on. What to do: nothing; the
  weekly mail comes back by itself on the first Monday after a whole week. Checked: the tests
  of a part week (the run ends ok, no failure mail), the full test suite.
- **Fix: two equal rows in the security list no longer hold back a day.** Security's "possible
  exposure" rows were ordered by time (to the second), host and path. When two addresses asked
  for the same path in the same second, the main count and its second count (the audit) could
  list them in opposite orders; the audit compares the list row by row, found two rows that
  differ and withheld the whole day (one site's 4 Nov: "history has 110, the recount finds 63"
  and the other way round). Both now settle a tie the same way: the answer, its size, the
  category, then the address number. Who it affects: any site, on a day two such rows tie. What
  to do: nothing; a day withheld for this can be counted again while its log is kept (`skald
  backfill`). Days already stored are not re-judged. Checked: new test (two tied rows, seen in
  either order, come out in one order on both roads), the security tests, the full test suite,
  and the live recount of the day that showed it.
- **Fix (website tests): the /check/ agency-mode browser test no longer fails one run in two.**
  The test clicked "Download one PDF" and then waited a fixed 3 seconds before looking for the
  "done" message. It runs in headless Chrome with virtual time (a test clock that only stops
  while a network request is open). The PDF step reads the logo with a FileReader, which does
  not stop that clock, so virtual time jumped ahead while the read finished. The done message
  came anywhere from a quarter of a second to more than 10 seconds of virtual time after the
  click, so the fixed wait often ended too early (`out["done"]` false, empty error). The
  test now waits for the real result: it asks the test server for a short answer again and
  again (each request holds the clock) until the done message or an error shows, for up to
  about 15 seconds. The page itself was right and is unchanged; the checks are unchanged. Who
  it affects: developers running the site tests. What to do: nothing. Checked: the failure
  reproduced 4 times in 8 runs and was traced to the FileReader; after the fix the test passed
  20 runs in a row, and all 51 site tests and the main suite passed.

## 2.45.7 (2026-11-09)

In-page events are kept even on a day whose log figures are held back, and an older day's events
can be checked.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting. A day's events withheld because the audit found no
  beacons in nginx's log can be collected again while that log is kept:
  `skald events --day <day> --collect`.

### Fixes

- **Fix: in-page events are stored even on a day whose log figures are held back.** When a
  day's log figures did not reconcile (so the day was withheld), the morning run stopped there
  and skipped every later step, the in-page events (scrolls, form starts, clicks from the
  script tag) among them. One site's events for a whole day were never stored. The steps that
  do not rest on the day's log figures (events, favicons, logo, updates, stack, kit tokens,
  page speed) now still run after a stop; the mails and the dashboard still wait, as before.
  Who it affects: sites with the script tag on. What to do: nothing. Checked: new test (a stop
  at the audit still runs events, not the mails), the full test suite.
- **Fix: the events audit can check an older day.** It read only the newest three files of
  nginx's beacon log, so a day collected or recounted later (here five days on) found none of
  its beacons and was withheld. It now reads every rotation there is, counting only the day's
  window. Who it affects: anyone recounting events for an older day. What to do: nothing; a day
  withheld for this can be collected again (`skald events --day <day> --collect`) while its
  beacon log is kept. Checked: new test (a day whose lines are in `skald-beacon.log.5.gz`
  audits ok), the full test suite, and the live recount of the day that showed it.

## 2.45.6 (2026-11-09)

An upgrade no longer leaves a dashboard on "404 Not Found" for minutes (Docker).

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no setting. This first start writes the dashboards anew on
  the volume, so a site not yet written says "This dashboard is being prepared" for a few
  minutes; from the next upgrade on the pages stay. If you run nginx yourself, take the new
  `@skald_not_written` lines from DEPLOY.md.

### Fix

- **Fix: no more 404 on a dashboard right after an upgrade (Docker).** Each site's dashboard
  pages were kept inside the container, not on the data volume, so every upgrade (`docker rm`,
  `docker run`) dropped them, and each site answered nginx's "404 Not Found" until the first
  live run wrote its pages again, one site after another (about ten minutes for thirteen
  sites). Seen on the live install after 2.45.5. Now the image links `/var/www/skald` to
  `/var/lib/skald/www` on the volume, so an upgrade keeps serving the last pages until they
  are rewritten. And a site's page that is not written yet (a new site, a fresh install, the
  first start after this upgrade) says "This dashboard is being prepared" (HTTP 503 with
  `Retry-After`, reloads by itself) instead of a 404; any other missing file is still a 404.
  Who it affects: Docker installs (an install without Docker kept its pages on disk already;
  it gets the "being prepared" page for a new site). What to do: nothing. The first start on
  this version still writes the pages anew; from the next upgrade on they stay. Checked: new
  tests (the image's link and the folder made at start; a real nginx answers 503 for a site
  not written yet and 404 for a missing data file), the full test suite, and on the live install.

## 2.45.5 (2026-11-09)

A fix for 2.45.4: a day where your own server got a server error adds up again.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no nginx line, no setting. A day withheld on 2.45.4 for this
  reason can be recounted while its log is kept (`skald backfill`).

### Fix

- **Fix: 2.45.4 could withhold a day when your own server got a server error.** 2.45.4 left
  your own requests out of the server errors by address, but the check that every figure adds
  up still compared that list with the 5xx of every group, ours included. A day where your own
  server or monitor got a 5xx no longer added up and was withheld (not shown, not mailed). It
  showed on the public demo's build right after 2.45.4. Now each day stored also keeps how many
  of your own 5xx were left out (counts kind `server_error_ours`), and the check is: by address
  = every 5xx minus those. Days stored before 2.45.4 kept yours in the list and left none out,
  so they, and any span that mixes old and new days (a month's mail, an export, a client
  report), still add up. The second count (`audit.py`) checks the new number against its own
  recount. Who it affects: installs on 2.45.4 whose own requests got a 5xx. What to do: nothing;
  a day withheld for this on 2.45.4 can be recounted while its log is kept (`skald backfill`).
  Checked: new tests (a day with your own 502 passes the check; a span of an old-style day and a
  new day adds up), the full test suite, the demo build.

## 2.45.4 (2026-11-09)

Server errors your own server makes no longer count against your site, and the to-dos people
met come first on Insights.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no nginx line, no setting. Add your own server's address or
  your monitor's user agent to your own list (Settings › Data › What counts › Ours) so its
  requests are known as yours.

### Changes

- **Your own traffic is no longer counted as a site's server errors.** A site's deploy smoke
  test, sent from its own server, made 137 of one site's 168 server errors (5xx) in ten days,
  and the "Fix the server errors" to-do counted them. Requests Skald classifies as yours (the
  addresses and user agents on your own list) are now left out of the server errors by
  address (`server_error_page`), so out of the to-do, its re-check and Site > Health's list,
  the same way they are never counted as traffic. The day's total "5xx to anyone" is
  unchanged. The second count (`audit.py`) follows the same rule. Stored days are not
  rewritten: on the live install only two older days had any (1 and 7), and their raw logs
  have rotated away. Who it affects: everyone whose own tools hit their site. What to do: add
  your server's address or your monitor's user agent to your own list. Checked: new tests
  (an own 502 is counted under ours, not by address), the full test suite.
- **To-dos people met come first.** Insights' "To do now" was ordered by the kind of
  problem, so server errors that only bots met were placed above a page where 95% of visits
  left. Now what people met (lost pages people asked for, server errors people got, a page
  people leave) comes first, then what only machines met. A server-errors to-do no person met
  says **Bots only** (amber), not **Broken** (red). What to do: nothing. Checked: new tests
  of the order and the label.

## 2.45.3 (2026-11-06)

A booking from Calendly or Cal.com that carries only the visitor ID now shows the pages its
visitor read before booking.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no nginx line, no setting.

### A visitor ID in `utm_content` is no campaign tag

- **What:** a Calendly or Cal.com booking that carries only the visitor ID now gets its source,
  first source and landing page from that visitor's pages (marked filled by Skald), and its lead
  drawer shows each page in order, ending in "Booked a demo". A real `utm_content` (a campaign's
  own) is kept as before.
- **Why:** the script tag puts the visitor ID in `utm_content` of Calendly embeds and links, and
  Skald read it as the booking's own campaign tag. The booking was stored as "Direct or unknown"
  and never filled from its journey. Found while building the booking journey a customer asked for.
- **Who:** sites with visitor IDs on and a Calendly or Cal.com webhook. No site has visitor IDs
  on yet, so no stored booking is affected.
- **What to do:** nothing. To see a booking's pages, turn on visitor IDs (Settings › This site ›
  Data › Script tag & goals; the privacy notice must say so). Bookings made before that have no
  journey.
- **Checked:** new adapter and fill tests (the second count agrees), the full test suite, and a
  local run with signed Calendly bookings: with only the ID, the drawer shows each page then
  "Booked a demo"; without an ID, "None linked"; with the booking's own UTM tags, those are kept.

### Housekeeping

- A few code comments that name old commits were updated after the project's private history
  was rewritten (new commit IDs). No change in behaviour; nothing to do. Checked: the full test
  suite.
- A test of the log installer (`tests/test_kit_server.py`) built its sealed tool folder with
  `exists()`, which says no for a broken link, so a machine with a broken link in both `/bin` and
  `/usr/bin` (GitHub's Ubuntu runner, `grub-ntldr-img`) failed the test before it began. It now
  checks the link itself. Test only; nothing to do. Checked: the full test suite.

## 2.45.2 (2026-10-31)

The morning run no longer reports "failed" for two checks that were wrong, not the figures.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- Nothing else: no schema change, no nginx line. The next Search Console sync marks the last
  days provisional again by itself.

### Held webhook deliveries on a keep-everything site no longer fail the morning run

- **What:** the second count of held webhook deliveries (`audit_hooks_held.py`) now follows the
  keep-everything rule, as the hold itself does: on such a site nothing is deleted by age, so a
  held delivery older than 24 hours is no finding; more than 2,000 held for one hook is.
- **Why:** on 31 Oct the morning run failed and mailed "Daily run failed": one site's 22
  held Calendly deliveries (28 to 29 Oct, signed with an old key) were kept, as the rule says,
  and the check expected them gone after 24 hours.
- **Who:** sites that keep everything and have held deliveries.
- **What to do:** nothing.
- **Checked:** a test holds deliveries on a keep-everything site two days, finds them kept and
  the check quiet, the 2,000 cap reported, and the 24-hour finding back with the rule off.

### A Search Console day is final only once it is 3 days old

- **What:** a day counts as final (Google will not change it) only before Google's first
  incomplete date and at least 3 days old. Younger days are provisional and fetched again.
- **Why:** on 31 Oct Google named no incomplete date, so 30 Oct was stored as final; the
  morning check asked Google for 30 Oct's final figures, got 0 / 0, and failed the run
  (docomatic.ai 1 click, 48 impressions; another site 97 clicks). Google's final figures come 2
  to 3 days after a day ends. The stored figures were Google's own; only the label was early.
- **Who:** every site with Search Console.
- **What to do:** nothing; the next sync relabels the last days.
- **Checked:** sync tests, among them the 31 Oct case (no incomplete date: yesterday and the
  day before stay provisional).

## 2.45.1 (2026-10-31)

A POST your site refused no longer counts as "sent a form", and an audit of a day whose log is
gone no longer hides that day.

### Upgrade

- **Back up first** (`docker exec skald skald backup`).
- **Recount the past days** again, as for 2.45.0: `docker exec skald skald backfill --days 14
  --force` (more where the raw log is kept longer). A day not recounted says it was counted the
  old way, as before.
- Nothing else: no new nginx line, no schema change.

### "Sent a form" leaves out POSTs the site refused

- **What:** a POST answered 301, 307, 308, 404, 405, 410, 444 or 501 (nothing at that address
  took it) no longer marks a visit "sent a form", and is left out of Form posts and a page's
  "posts from". A form that was taken (2xx, 302, 303), failed on the server (5xx) or was turned
  back with a reason (400, 403, 422, 429) still counts. Site › Requests names such a request
  "a POST the site refused (not a form)" (new kind `refused_post`). Days counted with the 2.45.0
  rule say they were counted the old way until recounted.
- **Why:** after 2.45.0's recount, docomatic.ai's 24 Oct still had 18 of 34 visits "sent a
  form". Read from the raw log, every one was a scanner posting to `/`, `/api`, `/app`,
  `/graphql`, `/v1/graphql` or `/xmlrpc.php` and getting 301, 404, 405 or 444 back. Not one of
  that day's browser POSTs was answered 2xx.
- **Who:** every site; most of all sites that scanners probe.
- **What to do:** the recount above.
- **Checked:** tests on both roads (each refused answer, each answer that still counts, a
  scanner's visit, the Requests kind; collect and audit agree on a day with a refused POST);
  the 24 Oct raw log grouped per visitor by path and answer, by Skald's own parser.

### An audit of a day with no log lines leaves the day alone

- **What:** `audit --day D` on a day whose raw log lines are gone (rotated away) now says "no
  log lines in this day's window; nothing to compare" and exits 2. Before, it compared history
  with a recount of nothing, reported a mismatch and, with `--withhold`, withheld the day.
- **Why:** 2.45.0's recount audited 13 and 14 Oct with `--withhold` on three sites whose raw
  lines for those days had rotated away, so six good days were withheld. They were put
  back the same hour from the backup taken before the upgrade (state and audit note as they
  were), written in the deploy history.
- **Who:** anyone running day audits over old days. The daily run audits yesterday, whose log is
  there, and was never affected.
- **What to do:** nothing.
- **Checked:** a test collects a day, audits it against an empty log with `--withhold`, and
  finds the day still verified with no problems.

## 2.45.0 (2026-10-30)

"Sent a form" means a form again, and a lead's visits fill in from its visitor ID. **Not
forms:** a POST a page's own script sends by itself (an event beacon such as `/api/events`, or
any POST answered 204 with nothing in it) no longer marks a visit "sent a form"; a site's own
list of such paths is in Settings › Data › What counts › Not forms, with suggestions from the
log; past days are recounted from the raw logs where they are kept. **Leads:** a lead sent with
a visitor ID and no touches gets its first and last touch from that browser's page views, marked
"filled by Skald", with a second count of its own; **ad click IDs** can be kept on leads (off by
default). **Compare:** Skald next to Hyros on the website and in the comparison.

### Upgrade

- **Back up first** (`docker exec skald skald backup`, and a copy of `conversions.sqlite`): the
  leads file moves to schema 10 on the first start (columns added, no row changed). 2.44.1
  refuses a schema-10 file, so going back means restoring that copy.
- **Recount the past days** so "sent a form" follows the new rule: `docker exec skald skald
  backfill --days 14 --force` (more days where the raw log is kept longer), then the audits
  (`docs/plans/not-forms-recount.md`). A day whose raw log is gone keeps its old count and says so.
- Nothing else: no new nginx line. Click IDs stay off until turned on.

### A lead's first and last visit filled from its visitor ID; ad click IDs kept when you turn them on

- **What:** a lead sent with a visitor ID but no touches read "Unknown" everywhere, though Skald
  keeps that browser's page views. Now its first touch (the earliest page view at or before the
  lead: source, landing page, time) and last touch (the last visit's first page view: source,
  campaign) are filled from those page views, by visitor ID only (never an address), never from a
  page view after the lead, and never over a value the sender gave. Filled values say "filled by
  Skald" in the lead list and drawer. Script-tag leads get their landing visit's source, campaign
  and first touch time (the tag now sends `utm_medium` and `utm_campaign` with page views).
  **Ad click IDs**, a new setting, off by default (Settings › Data retention › Leads): with it on, a
  lead keeps its ad click ID (gclid, gbraid, wbraid, msclkid, fbclid, li_fat_id, ttclid, twclid),
  shown only to people allowed to see names, never in data files, MCP figures or webhooks; deleted
  with the lead, cleared with names and emails, and cleared at the next run when turned off.
- **Why:** buyers comparing Skald with ad attribution tools (Hyros) ask for touches on every lead
  and for click IDs; the gap report is `docs/marketing/GAP-HYROS-2026-10-30.md`.
- **Who:** every site that sends leads with a visitor ID. **What to do:** nothing; the first daily
  run fills older leads and recounts past days. Turn on click IDs only if you need them.
- **Checked:** `tests/test_conversions_fill.py` (43 tests: the fill rules, a second count in
  `audit_filled.py` that works the touches out on its own and withholds a day it disagrees with,
  the click ID setting), `tests/js/skald-snippet.mjs`, both full suites.

### Skald compared with Hyros

- **What:** a new website page, /compare/hyros/ (twelve questions side by side, each Hyros answer
  linked to its own page, read 30 Oct 2026; where each is the better choice; using both), the
  compare hub now lists 15 tools, and `docs/COMPARISON.md` has Hyros under "Also checked" with four
  attribution rows. Doc fixes found on the way (BEACON.md's one cookie, prices public since 26 Oct).
- **Why:** buyers weighing lead attribution ask about Hyros. **Who:** website readers.
  **What to do:** nothing. **Checked:** the site build ("problems: none"), all 13 Hyros links answer.

### README: the 2.45 gallery, Not forms and "filled by Skald"

- **What:** two new README images, `not-forms.png` (Settings › Data › What counts › Not forms,
  one suggested path with Add and one saved path with Remove) and `lead-filled.png` (a lead's
  drawer whose first and last touch say "filled by Skald"), in a 2.45 gallery block; one line
  each in docs/FEATURES.md.
- **Why:** the GitHub page shows every new feature before the version is tagged.
- **Who:** readers of the public README. **What to do:** nothing.
- **Checked:** taken from the current build's demo (`tools/demo.py --now 2026-10-22T19:07:00Z`),
  light, 1440 wide at scale 2, cropped to the drawer; the helper's answers stubbed with sample
  data only (example.com, made-up people at example.org); the README tests and the public
  export check pass.

### A page's own script is no longer "sent a form"

- **What:** a POST no longer marks a visit "sent a form" when the page's own script sent it by
  itself: a POST answered 204 with no body (a beacon by definition: a real form gets a page or
  a redirect back), a path on a shared list of well-known beacons (`/api/events`, `/api/event`,
  `/api/analytics`, `/api/collect`, `/api/track`, `/api/sentry*`, `/monitoring`,
  `/_vercel/insights/*`, `/_vercel/speed-insights/*`, `/cdn-cgi/rum`, `/ingest/*`), or a path
  on the site's own new list, **Settings › Data › What counts › Not forms**. That card suggests
  a path when most page views send it (half the visits that sent a POST and a fifth of all
  visits, on 3 of the last 14 days, answered without an error), each with **Add**; it never
  adds one by itself. The doctor names a suggested path once. Site › Requests names a skipped
  one "sent by the page's own script (not a form)". The same rule applies to Site health's
  Form posts, the pages' posts, the POST times kept with a visit (lead matching by time), the
  visit list's "form sent" badge and filter, and Insights. `/contact`, `/api/contact` and
  WordPress's `admin-ajax.php` (unless answered 204) stay forms.
- **Why:** on docomatic.ai most visits read "sent a form" (29 of 34 on 24 Oct, 18 of 28 on
  27 Oct). Each page view sends `POST /api/events` to the site's own server four seconds
  after it opens, answered 204 with no body; the visitor did nothing.
- **Who:** every site; docomatic.ai most. Real form posts are counted as before.
- **What to do:** nothing. Past days are recounted from the raw log (`backfill --days 14
  --force`, docs/plans/not-forms-recount.md). A day older than the log (14 days) keeps its old
  count and says so: Site health › Form posts says how many days of the range were counted
  before, an older visit that posted says "counted before the page's own script was told from
  a form", and the doctor names the stored days still counted the old way.
- **Checked:** tests for `/api/events` 204 after a page (not a form), a real form POST (200
  and 303) still a form, the list, the 204 rule, the site's own list, the suggestion rule,
  the independent audit agreeing (it matches the lists by its own code), and the recount
  rebuilding the stored figures; the full suite, also without PyYAML.

## 2.44.1 (2026-10-28)

A webhook whose key does not match no longer loses its events, and the key's screen says the
truth. A refused delivery now says why: the tool sent no signature (its webhook was made
without a key) or signed with another key. Refused deliveries are held (24 hours on a client
site; until taken in on a site that keeps everything), and saving the right key takes them in
with their own times. Each tool uses its own word for its key (Calendly "signing key"), asks
first how its webhook was made, keeps the saved state on screen ("Signing key saved … by …"),
and **Test Skald's address** says it checks Skald's side only, beside the last real delivery.
A tool shows Connected only after a real delivery was accepted since the key was saved.

### Upgrade

- Nothing is required: no schema change, no new nginx line. Refused deliveries start being held
  from the upgrade on; ones refused before it cannot be taken in.
- A webhook made without a signing key (Calendly with a personal access token and no
  `signing_key`) must be made again with Skald's key: the tool's details give the requests.

### A webhook key that does not match no longer loses the events: refused deliveries are held

- **Keep everything:** on a site that keeps everything (internal and enterprise) the held
  deliveries are never deleted by age or count; they wait for the right key or a person's
  deletion request. Past 2,000 a hook no more are held. Client sites hold them 24 hours.
- **What:** a hook delivery refused for its key now says which way it failed: `unsigned` (the
  tool sent no signature at all: its webhook was made without a key) or `bad_signature` (it
  signed with another key), in the tool's own word for its key (Calendly "signing key", Stripe
  "signing secret", HubSpot "client secret", the others "secret"), with the fix for each. Either
  is held for 24 hours (raw, 0600, at most 200 a hook; never a test of Skald's own). When someone
  then pastes, makes or rotates the hook's key in Settings › Leads & tools, Skald checks every
  held delivery with it and takes in the ones that match, with the time each first came (logged
  `accepted_held`, counted like any accepted delivery); the answer says how many were held,
  matched and taken. Each tool now says when its key was saved, by whom and how, the last real
  delivery, and what arrived since. **Test Skald's address** says it proves the address only, and the
  set-up check turns good only after a real event was accepted since the key was saved.
- **Why:** a site's Calendly sent eight real bookings that Skald refused (the pasted key was not
  the one Calendly signed with), while all five of Skald's own tests passed: a test is signed with
  the key Skald has and posted to itself, so it can only prove the address. Calendly does not
  send a refused booking again, so no booking was kept. Calendly's signing key is optional with a
  personal access token and never shown again; a subscription made without one can only be made
  again with Skald's key, and Skald now says so.
- **Who:** every site with an incoming hook (Calendly, Cal.com, Stripe, Typeform, HubSpot, a lead
  or json sender). **What to do:** nothing. A hook whose deliveries were refused before the
  upgrade stays refused until its key is fixed; only refusals from the upgrade on are held.
- **Privacy:** held bodies are never logged, backed up or shown; `ti.py forget --email/--vid/--lead`
  deletes the ones holding that value, and clearing a site's data deletes its folder. Documented in
  docs/DATA-CONTRACT-CONVERSIONS.md ("Refused deliveries held").
- **Checked:** new tests (tests/test_hooks_held.py): unsigned and bad signature for every tool;
  hold, cap and the 24-hour purge; the right key takes the held deliveries in with their times and
  only once, a wrong key leaves them held, a test is never held; the deletion request; the tools
  list fields; the set-up check good only after a real accepted delivery; the audit's own road
  (audit_hooks_held.py: accepted_held in the delivery log against the spool's held lines, a held
  file past 24 hours, a held body with no refusal row). Full suite, also with PyYAML hidden.

### A tool's key in the tool's own word, kept on screen, and a Test that says what it proves

- **What:** a tool's details on Settings › Leads & tools and the Connect your leads dialog now call
  the key by the tool's own name (Calendly's **signing key**, Stripe's **signing secret**,
  HubSpot's **client secret**, **secret** for the others) and say once which way it goes ("Skald
  gives Calendly a signing key; Calendly signs each booking with it"). Calendly, Cal.com and
  Typeform ask one question first ("How was your Calendly webhook made?": not made yet, made
  with a `signing_key`, made without one or not sure), kept in the address as `how=`; a Calendly
  webhook made without a signing key gets the two requests that delete it and make it again with
  Skald's key, and **Let your AI agent do it**. After Save or Make the details stay open on
  "Signing key saved 28 Oct 10:16 by Ann (pasted)", with **Replace**, and the paste's answer in
  plain words: it matches (and how many held bookings were taken in), it is not the key the tool
  signs with, the tool sends no signature, or saved and waiting for the next one. **Send a test
  event** is now **Test Skald's address** and says it proves the address only, beside the last
  real delivery. A live line on top of the details says whether real deliveries work, with the
  next step under it. A row says Connected only after a real delivery was taken in since its key
  was saved, never on a passed test alone (a passed test alone now reads Waiting, not Ready).
  The help guides (Webhooks, Leads and conversions, If a connection does not work, Connections,
  Demo bookings) and the agent's lead job say the same, and no longer claim Calendly has no screen
  for webhooks.
- **Why:** on a site's Calendly the page said "secret" where Calendly says "signing key"; once
  saved, nothing on screen said a key was saved; Skald's own test passed (it signs its own sample
  with the key it holds) while every real booking was refused, so the hook looked fine and failed
  at once.
- **Who:** owners and admins connecting Calendly, Cal.com, Typeform, Stripe, HubSpot, their site's
  server, Zapier, Make or n8n. **What to do:** nothing. A Calendly webhook made without a signing
  key must be made again; its details say so.
- **Checked:** `tests/js/hook-key.mjs` (each state with stubbed helper answers: not made yet, saved
  and no match, matches and taken in, unsigned, an older server's answer; the set-up dialog's
  steps), `tests/js/setup-checklist.mjs`, `tests/js/set-leads.mjs`; both test suites (with and
  without PyYAML); the public sweep; screenshots of the Calendly details in each state
  (`docs/plans/hook-key-shots/`, sample data only). Needs the server side (`key_word`, `saved_at`,
  `since_saved`, `last_real`, `check`) for the times and answers; an older server shows none of
  them.

## 2.44.0 (2026-10-28)

Set-ups that say by themselves whether they worked, and leads with their country. **Live status:**
every connect journey (an agent line, an install command, a hook address, a share page, Search
Console) checks itself while it is open, has a **Test** beside it, and says in plain words when
something failed; Your tools no longer says "Connected" before a tool has answered. **Search
Console connects by itself** once Google shows Skald's robot, on whichever property (Domain or
URL-prefix) the robot can see, and Traffic › Search fills in as Google's history arrives, with no
reload. **Shorter set-up steps:** one status line, the next thing to do under it, the details and
the safety list folded. **Lead countries:** Skald's lead files (PHP, Node, Python, WordPress 1.1.0)
send the visitor's address, Skald looks up the country and drops the address; a warning shows when
the last three leads came without one. **MCP:** a new "Add sites (AI agent)" token lets an agent
add a site, follow it and send the invites, within the plan's site and member limits. **Welcome:**
a new person's first sign-in says whose sites they see and where to start. Docs, help and
screenshots are brought up to date, and Leads & tools no longer says "All connected" over a red line.

### Upgrade

- Nothing is required: no schema change, no new nginx line, no new setting.
- **Lead countries:** if your site sends leads with one of Skald's lead files, download it again
  (Settings › Leads & tools) or add the visitor's address as `ip` to your own call; leads sent
  without it keep "Country not recorded". The WordPress plugin is 1.1.0.
- Search Console: a site whose robot was added but never connected connects by itself within a
  minute of the upgrade (Skald checks every minute for 7 days after a set-up).

### Check again's "In the log since" time follows the check, not the wall clock

- **What:** the log line under a Check again result writes the mark's time alone when it is on
  the check's own day, and "27 Oct 14:10" when it is on another day. It compared with the
  server's wall clock instead of the check's time, so near midnight the day could be wrong.
- **Why:** found by the 2.44 public test run, which crossed midnight UTC and failed one test.
- **Who:** anyone using Check again near midnight. **What to do:** nothing.
- **Checked:** `tests/test_todo_check.py`, also run with the clock set two days later.

### Leads & tools no longer says "All connected" over a red line

- **What:** when every tool that fits is connected but a check needs a fix (for example the
  lead-country warning), the Next step card now says **1 to fix** and "everything that fits is
  connected, but one thing needs a fix: see below", not a green **All connected**. The red line's
  word is **Needs a fix** (was **Broken**), and its name reads "Lead countries: Your site's server"
  (was "Lead countries (Your site's server (lead))").
- **Why:** found while checking the 2.44 screenshots: the page said all was well and broken at once.
- **Who:** owners and admins on Settings › Leads & tools. **What to do:** nothing.
- **Checked:** `tests/js/set-leads.mjs` (all connected with nothing to fix stays green; with one
  red line it says 1 to fix), the doctor and lead-country tests, a fresh screenshot.

### Screenshots of the signed-in screens retaken, and the 2.44 gallery

- **What:** the README and website screenshots the static demo cannot draw, because they need a
  signed-in Skald, are retaken from the current build: Leads & tools (and its status crop), Data,
  People, Add a site's two steps, the set-up dialogs (Who will do it?, Finish set-up's line, the
  one command), Privacy's address choice and notice wording, the logo, and the three person
  searches; on the website, the client report preview (`reports-preview*.webp`, on about 163
  pages) and the tracking profiles (`ai-answers-profiles*.webp`, now 1200 × 327). Same names,
  sizes and crops where the screen allows; alt texts carry the new figures. The README gets a
  2.44 gallery (set-up lines with their Test, the short Watch it work, Search Console syncing by
  itself, the Add sites token, the lead-country warning, the welcome line), a 2.44 line in
  What's new, and FEATURES.md the 2.44 lines. Site rebuilt.
- **Why:** the 2.43 sweep left them showing screens from before 2.43 (Leads & tools before its
  rebuild, the old Reports page, profile cards with five buttons each).
- **Who:** readers of the GitHub page and the website. **What to do:** nothing.
- **How it was made and checked:** the demo build (`tools/demo.py --now 2026-10-22T19:07:00Z
  --keep`) served to a browser with the real helper behind it, in sessions mode, on the kept
  install: made-up people at example.com, .org and .net, sample data only, every site fetch
  answered locally, one-time codes replaced by a sample before each picture. Both test suites OK
  (with and without PyYAML); public sweep 0 hits; every image the README and the website name
  exists.

### The "Is it safe to paste this into a chat?" list starts folded

- **What:** under every line for an AI agent, the seven-point safety list now starts folded, its
  title in view; one press opens it. It used to be open on a wide screen, pushing Next below the fold.
- **Why:** the owner (27 Oct) on the set-up dialogs: "so long, so much info"; help belongs behind a press.
- **Who:** everyone who opens a set-up line. **What to do:** nothing.
- **Checked:** `tests/js/agent-setup.mjs` (folded, the same seven points), both suites.

### Every connect journey says by itself whether it worked, with a Test beside it

- **What:** wherever Skald gives someone something to do (a line for an AI agent, the install
  command, the set-up pack, the script tag, a "Share with your developer" page, a webhook
  address, a tool key, recorded journeys, a new API or MCP token), a pill and one plain sentence
  now say whether it arrived yet ("Waiting for your agent: it has not opened the line yet.",
  "Connected. The last delivery from Calendly came at 10:44"), and update by themselves: every
  5 seconds for 3 minutes, then every 30 seconds, never while the tab is hidden. A **Test**
  button beside it checks at once and says the next thing to do; the technical words are behind
  Details. Traffic › Search and the connect cards follow the live state and read their data
  again by themselves when it changes: no reload. People who only view re-read the page's file
  once a minute while a history is still syncing. New route POST `sites/arrived`
  (docs/DATA-CONTRACT-CONNECT.md).
- **Why:** the owner (27 Oct), on docomatic.ai's Traffic › Search: it kept saying "Search
  Console is not connected yet" while it was connected and its history was syncing, because the
  page decided from its file read once. "Status does not get updated, and it's very confusing
  ... wherever you have a command, 'copy this and give it to Claude Code', there should be a
  test button." The full list of journeys and what each one does now:
  docs/plans/connect-journeys-audit.md.
- **Who:** owners and admins setting anything up; viewers of Traffic › Search while it syncs.
- **What to do:** nothing.
- **Checked:** `tests/test_connect_check.py` (every kind of `what`, the words, a viewer
  refused, an unknown kind, the limit per hour), `tests/js/live.mjs` (the poller, the redraw, the
  Test button, Traffic › Search turning connected and syncing without a reload),
  `tests/js/setup-checklist.mjs`, both suites (with and without PyYAML).

### Search Console connects by itself, and the agent's watch fits on one screen

- **What:** when an AI agent reports a Search Console property, or someone presses Connect or
  Check now, Skald asks Google which properties its robot can see and connects the one that
  covers the site. If the robot is on another property than the one named, Skald uses it and
  says so in one line. If Google shows none yet, the page says "Waiting for Google: Skald's
  robot address is not on a <site> property yet. Google can take a few minutes. Last checked
  17:56." with Check now, and Skald keeps checking by itself (at most once a minute, for 7 days),
  then connects and starts the 16-month history. The agent's report gets the same answer, so
  the agent tells the person what Skald sees; the agent's steps no longer send anyone to
  Settings to press Connect. Step 3 of every agent line ("Watch it work") now has one status
  line on top, the next action right under it (Apply, Check now), the ticks folded once done,
  and the keys, Cancel and the agent's full report behind Details. A failed connect shows on the
  open page in plain words, not only by mail.
- **Why:** the owner (27 Oct), on one of his sites: the agent reported the domain property and
  sent him to Settings to connect; at the foot of a long step 3 he pressed Apply, Google refused
  because the robot was on the site's URL-prefix property instead, the connection went
  failed and the open page did not say so.
- **Who:** anyone connecting Search Console, by hand or with an AI agent.
- **What to do:** nothing. A site waiting for Google connects by itself once the robot address
  is on its property.
- **Checked:** `tests/test_search_auto.py` (the property the robot sees is used and said, none
  visible waits then connects by itself, Check now, gives up after a week, the agent's report
  answer), `tests/js/agent-jobs.mjs`, `tests/js/agent-setup.mjs`, `tests/js/live.mjs` (the
  watch's top line, Traffic › Search waiting for Google), both suites.

### Docs, screenshots and website brought up to 2.43

- **What:** the marketing site's dashboard screenshots (`/img/*.webp`, same names and sizes)
  and 45 README screenshots, the README hero (light and dark) and the GitHub social card are
  retaken from the 2.43 demo (sample data for example.com only). The Security story page's
  numbered hotspots moved to match. The help guides and technical docs, the website's feature,
  docs, compare and pricing pages, and the alt texts now describe the 2.42 screens and the 2.43
  features (your tools, organisations, Add a site's questions and live progress, connect cards,
  Check again, Search Console reports, recorded journeys, AI reads). Detailed GitHub release
  notes for v2.43.0 and corrected links for v2.38.0 to v2.42.0 are written in
  `docs/plans/release-notes/`, to publish by hand.
- **Why:** the owner asked for every document, release note and screenshot to match the live
  2.43.0 (27 Oct). The website still showed the 2.13 screens; the README showed the top bar
  from before its seven controls; the GitHub release notes' "Full release notes" links pointed
  at sections that moved into `docs/`.
- **Who:** readers of skaldanalytics.com, the GitHub page and the in-app Help. Nobody running
  Skald.
- **What to do:** nothing.
- **Checked:** both test suites (with and without PyYAML), `tools/build-about.py --check`,
  `tools/cli-reference.py --check`, the site build ("problems: none"), every sitemap page
  answering 200 from a local server, image pages seen at 1440 and 390 px, the public export
  check.

### Leads from your own server get their country: the lead files send the visitor's address

- **What:** the lead files (`skald-lead.php`, `skald-lead.cjs`, `skald_lead.py` and the
  WordPress plugin, now 1.1.0) send the visitor's address as `ip`. Skald looks the country up
  and drops the address at once, as it already did for an `ip` it was sent. PHP and WordPress
  read it by themselves (`REMOTE_ADDR`; behind a proxy on the same server, `X-Real-IP` or the
  first `X-Forwarded-For` entry; behind a CDN, the header named in `SKALD_LEAD_IP_HEADER`).
  Node and Python take `ip` from the caller; their README shows the line for Next.js on Vercel,
  Express, Flask, Django and FastAPI, and which header to trust on which host. Every file sends
  `ip` only when it is an IPv4 or IPv6 address; Skald reads a header's list as its first
  address. `vid` and `ip` work together: `vid` joins the lead to the pages read, `ip` gives the
  country, and a lead's country never comes from its visitor ID. When each of a site's last 3
  leads from its server came without a country, Skald says so with the fix: Settings › Leads &
  tools › Status ("Lead countries", also in `doctor`) and the set-up checklist's lead line,
  whose Set up gives the AI agent's `lead` job. The agent's job now passes the address and
  checks its test lead: the signed `GET .../leads` says `country_recorded` (true or false, never
  the country). A lead whose `ip` gave no country (a proxy's private address) says why in the
  answer and the delivery log.
- **Why:** on a site on Vercel with no script tag, Overview › Summary's "What converted today"
  showed "Country not recorded" for every lead, while its visits all had countries. Its leads
  came from its own server with neither a visitor ID nor the visitor's address, and none of the
  files Skald gives sites sent the address. The owner (27 Oct): "it should never happen".
- **Who:** every site that sends leads from its own server (the lead files, the WordPress
  plugin, or its own code on the `lead` or `json` hook). Sites whose leads come from the script
  tag's forms already had a country.
- **What to do:** sites that send leads from their own server download the lead file again
  (Settings › Leads & tools) or re-run the AI agent's `lead` job; Node and Python callers add
  `ip` as the README says. Leads already kept stay as they are: Skald never guesses their
  country afterwards (no matching by time to the log).
- **Checked:** `tests/test_lead_country.py` (the hook with `ip`, a list, a port, with and
  without `vid`, visitor IDs off, a private address, no country file, the address never on disk;
  the warning's states; the doctor's and the checklist's lines; the read-back; the Node file
  in node and the PHP file and WordPress plugin in php, posting to a stand-in Skald), the
  checklist's page-and-server parity case, both suites.

### An AI agent can add a site over MCP, within the plan

- **What:** four MCP tools and one token scope. `add_site` adds a site to the token's own
  organisation, with the people who will use it, and answers its page and the one-time set-up
  line for an AI agent; `site_progress` shows the live set-up step by step; `check_site` is
  Check now; `send_invites` mails the people before the first data. The scope **Add sites (AI
  agent)** (`add_sites`) is for the whole organisation, only with AI assistant (MCP), made by an
  owner or admin who sees every site, in Settings › AI & API › New token. The MCP server now has
  29 tools. The dashboard's Add a site and Who will use it now also check the plan's members for
  the new people they name (open invites included).
- **Why:** the owner (27 Oct): "yes, and depending on plan etc they are". Saying to Claude "add
  shop.example.com to Skald, invite these two people as viewers, and tell me when data arrives"
  needed the dashboard before.
- **Who:** owners and admins who connect an AI agent. Plans hold over MCP as in the dashboard: the
  plan's sites and members refuse in one sentence with what to do, a read-only organisation adds
  nothing, an organisation with no plan has no limit, a hosted site waits for its domain to be
  verified. A new organisation is never made over MCP. Each site added and each invite sent is in
  the audit log (`mcp.add_site`, `mcp.send_invites`), never a code, token or address.
- **What to do:** nothing. To use it, make a token with Add sites (AI agent) and connect your
  agent with it.
- **Checked:** `tests/test_mcp_add_site.py` (the scope's rules, the shared code path, the plan's
  sites and members with the dashboard's own words, read-only, no plan no limit, wrong scope,
  revoked and demoted makers, another organisation's site, the same answers as sites/live and
  sites/check, Check now per token, the audit rows), `tests/js/set-account.mjs` (the token
  maker), both suites.

### A short welcome on a new person's first load

- **What:** the first time a new person opens the dashboard, one line over the page says
  "Welcome to Skald, <first name>. You see <organisation>'s sites. Start with Overview." with
  links to Overview and Help, and a × to close it. It stays across reloads in that tab until
  closed, and never comes back.
- **Why:** the owner asked for a short welcome on first sign-in (27 Oct), for people invited to
  a new organisation of its own.
- **Who:** only accounts made from this release on. Everyone who has an account already never
  sees it.
- **What to do:** nothing.
- **Checked:** `tests/test_welcome.py` (once, then never; a second sign-in; an account from
  before; each person their own; the words), both suites; seen in the demo at 1440 px.

## Older versions

- 2.43.0 (27 October 2026): [docs/CHANGELOG-2.43.md](docs/CHANGELOG-2.43.md).
- 2.42.0 (26 October 2026): [docs/CHANGELOG-2.42.md](docs/CHANGELOG-2.42.md).
- Website changes, 24 to 27 October 2026: [docs/CHANGELOG-website-2026-10.md](docs/CHANGELOG-website-2026-10.md).
- 2.39.0 to 2.41.0 (26 October 2026): [docs/CHANGELOG-2.39-2.41.md](docs/CHANGELOG-2.39-2.41.md).
- 2.36.0 to 2.38.0 (25 and 26 October 2026): [docs/CHANGELOG-2.36-2.38.md](docs/CHANGELOG-2.36-2.38.md).
- 2.35.0 and 2.35.1 (25 October 2026): [docs/CHANGELOG-2.35.md](docs/CHANGELOG-2.35.md).
- 2.32.0 to 2.34.1 (24 and 25 October 2026): [docs/CHANGELOG-2.32-2.34.md](docs/CHANGELOG-2.32-2.34.md).
- 2.27.0 to 2.31.1 (22 to 24 October 2026): [docs/CHANGELOG-2.27-2.31.md](docs/CHANGELOG-2.27-2.31.md).
- 2.23.0 to 2.26.0 (22 October 2026): [docs/CHANGELOG-2.23-2.26.md](docs/CHANGELOG-2.23-2.26.md).
- 2.21.0 to 2.22.3 (21 and 22 October 2026): [docs/CHANGELOG-2.21-2.22.md](docs/CHANGELOG-2.21-2.22.md).
- 2.14.0 to 2.20.1 (18 to 21 October 2026): [docs/CHANGELOG-2.14-2.20.md](docs/CHANGELOG-2.14-2.20.md).
- 2.8.0 to 2.13.0 (18 October 2026): [docs/CHANGELOG-2.8-2.13.md](docs/CHANGELOG-2.8-2.13.md).
- 2.7.1 and earlier (8 to 12 October 2026): [docs/CHANGELOG-2.0-2.7.md](docs/CHANGELOG-2.0-2.7.md).
