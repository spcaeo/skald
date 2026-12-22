# Data contract: to-dos and lost pages (2.35)

Overview > Insights' to-do list and Site > Not found's lost pages. The rest of the data
files: [DATA-CONTRACT.md](../DATA-CONTRACT.md).

## todos.json

Overview > Insights' to-do list (`todos.py`), worst leak first: since 2.45.4 the to-dos people
met (`lost`, `errors` with `people` > 0, `leave`) come before those only machines met, then
by kind and visits (`todos.rank`). Built only from
what history already holds; nothing new is read from the log. The window: the
last 30 days with figures (verified, whole or partial) ending yesterday.

| field | type |
|---|---|
| `window` | `{"first","last","days","of": 30}` |
| `limits` | the thresholds (`todos.LIMITS`): `lost_min_asks` 10, `markdown_min_asks` 5, `sitemap_min_asks` 3, `errors_min` 5, `leave_min_visits` 20, `leave_share` 0.8, `leave_pages` 3 |
| `marks` | bool: the marks could be read (accounts); false without accounts |
| `todos[]` | see below; only those over their threshold, or marked done or not now |
| `withheld` | `[{"id","title","why"}]`: to-dos the second count disagreed with, left out |

Each to-do: `id` (`lost-pages`, `server-errors`, `ai-markdown`, `sitemap`, or
`leave-` and 8 hex, a hash of the site and the page), `kind` (`lost`, `errors`,
`markdown`, `sitemap`, `leave`), `subject` (the page, for `leave`; else null),
`tag`, `tone`, `title`, `proof` (words with the figure and the days), `todo`,
`check`, `figures` (the numbers in the proof), `qualifies`, `columns`
(`[{"key","label","path"?: true,"num"?: true}]`), `rows` (at most 1,000),
`rows_total`, `file` (the CSV's name), `open` (`{"tab", ...the filter, "name"}`),
`window`, `state` (`open`, `done`, `notnow`, and 2.43.0's `fixed`: a "Check again" found every
address fixed), `marked` (the mark, or null), `fixed_withheld` (2.43.0: why a `fixed` mark the
second count does not bear out is shown as `done`) and
`recheck` (for `done` and `fixed`: `{"marked_day","days","first","last","figures","verdict":
"waiting"/"fixed"/"not_yet","words","still","still_total"}`, the same measure over the whole
days after the day it was marked; `still` (#5, #6; not for `leave`): `[[path, asks or errors],
...]`, the addresses still failing on those days, most first, at most 100 (`todos.STILL_MOST`),
and `still_total` how many there are. SKALD-115: for every kind but `leave` the re-check counts only
the last `LIMITS["recheck_days"]` (7) whole days with figures after the mark (`first`..`last`, `days`;
withheld or missing days are skipped, so they can span more calendar days; `since_days`: every whole
day with figures since the mark that the page holds, at most `data_files.DAYS`), so an address that
answers again, or is no longer asked for, leaves the list after them. Each `still` entry is
`[path, asks or errors, last day]`: the last of those days it was asked for (old pages: people,
search engines and AI; `.md`: AI; sitemaps: search engines and AI) or had a 5xx. `earlier`: how many
addresses failed after the mark but not on those days. For `errors`, `figures` is
`{"errors", "people"}` (people: the 5xx people got on those days), and `still` never names the
folded tail (`(all others)`), whose errors are `other`. For `lost`, `bots_only` (#23): the still-failing addresses only bots ask for, no person on those days and no live page like them (`closest_page.closest`), sorted; they never fail the fix: `verdict` is `not_yet` only while another still-failing address is asked for). `status` (#5, #6) is what the Insights card says:
`open`, `notnow`, `checking` (marked, no whole day after yet), `failed` (the re-check still
finds the problem: `not_yet`, even when a live check made the state `fixed`) or `passed`
(`todos.status_of`). The second count recounts `still`, `still_total`; for every kind but `leave` the window (its own SQL
over the verified days after the mark, from the page's first day at the earliest), each address's last day,
`earlier` and for `errors` `other` (`audit_todos.check_window`, `last_asked_days`, `last_error_days`); `bots_only` (`audit_todos.bots_only_of`, its own SQL and live pages; it shares the `closest_page.closest` rule) and the status from its
own figures (`audit_todos.still_of`, `own_status`); a to-do it disagrees with is withheld. 2.41 adds `agent` (bool: an AI agent can fix this kind, `todos.AGENT_KINDS`:
all five) and `first_seen` (the first day this to-do was on the list, open; null for one
withheld or not open; a to-do that left the list and came back is new again).

**A stopped search sync (#40, `todos.search_todos`, `search/health.py`).** One to-do per
engine whose sync stopped: `id` `search-sync-google` or `search-sync-bing`, `kind` `search`,
`subject` the engine, `tone` `bad`, `figures` `{"engine", "since" (the last good sync),
"fails", "hours", "reason" (the engine's own words in one line)}`, `todo` what to do (for a
deleted or disabled Google Cloud project: restore it, or upload a new key), `open`
`{"tab": "settings/site/leads", "tool": "search", "name"}`; no rows, no window, `agent`
false, always `open` and never marked: it leaves the list after the next good sync. It is
not from the log: whole site, on a view's page too. It ranks with the to-dos only machines
met, first of them. Its second count is `audit_search_sync.check`, from the sync's kept
tries; one it does not bear out is in `withheld`.

**The agents' rows file (2.41, `todo_rows.py`).** `todos.json` holds at most 1,000 rows a
to-do. The same build writes every row (at most 20,000) beside the history, never in the
dashboard folder: `<history folder>/todo-rows/<site>.json`, mode 0600,
`{"site","generated_at","window","todos": [{id, kind, subject, tag, title, proof, todo,
check, figures, window, columns, rows, rows_total, file, open, first_seen}], "seen": {id: day}}`.
Only the to-dos the second count agreed with. It is read by the kit's
`GET /traffic-kit/<code>/todo/<id>`, by `settings/todo-rows` and by the MCP's `fix_todo`;
each scrubs an email or IPv4 address found inside a value to `[removed]` before handing
it out. A to-do new to `seen` queues the outgoing webhook `todo.new` (no code, no row).

Where each comes from: `lost` and `markdown` and `sitemap` from the day kind
`not_found` (as lost_pages.json below); `errors` from the counts
`server_error_page` (path, with its `(all others)` fold; since 2.45.4 every group but
`ours`, which is never traffic; days stored before 2.45.4 still hold ours' 5xx in the list) and `status_<group>` `5xx`.
SKALD-116: a short outage (the whole site failing for some minutes: `outages.py`, from the counts
`server_error_minute` and `server_error_minute_hits`; thresholds `LIMITS["outage_*"]`) is one line in
`outages` `[{"day","from","to","minutes","errors","paths"}]` (`from`/`to` "HH:MM" in the site's time,
earliest first), on the to-do and on its `recheck`. Times are the site's own as the day was stored: on
the night the clocks go back the repeated hour's minutes count together, and an outage over midnight is
two, one on each day (each judged on its own). The rows of a period read leave the minute kinds out
(store.MINUTE_KINDS), and the day audit checks they add up to the day's 5xx. Its errors stay in `errors` and in the verdict, but
not in the addresses: `rows`, `paths`, `still`, each address's last day and `earlier` count only the
errors outside the outages (an outage address folded into the day's `(all others)` comes off the tail).
The to-do's `figures` add `outages` (how many) and `outage_errors`. A day stored before SKALD-116 has no
minute rows: its errors stay listed by address. The second count (`audit_todos.outages_of`) finds the same
outages by its own SQL and scan, and a to-do whose outages it does not find the same is withheld. With `people` 0 the to-do
is tagged `Bots only` with tone `warn`, not `Broken`; `leave` from the stored journeys (landing, pages, posted), over the
days of the window they are kept for.

## lost_pages.json

Site > Not found's lost pages (`lost_pages.py`), over the same 30-day window.
SKALD-116: an address whose newest mark is `ignored` (todo_marks: `path:` items take `fixed`,
`ignored` or `open`; settings/todos also takes `{"items": [...], "state"}`, up to 200, all or none)
is left out of `lost`, `totals` and the lost-pages to-do and its re-check, and listed apart in
`ignored` (the same row shape plus `ignored`, the day it was marked; null when withheld). The
second count reads the marks by its own SQL (`audit_todos.ignored_of`) and checks the same split.
An address whose newest mark is `fixed` is left out of `lost`, `totals` and the lost-pages to-do too
(After the fix, `fixed`, lists it) unless people, a search engine or AI got a 404 there on a day
after the mark's day (`tally`'s `asked_last`, the second count's `asks` `asked`): then it is listed,
with `marked`. Both roads read the marks up to the same moment (`until`, `todo_marks.stamp_now`).
From the day kind `not_found` (404 and 410 by path, status, who asked, probe)
and the day kind `pages` (pages served). Who asked: `people`, `search`
(search engines), `ai` (`ai_asked` and `ai_training`); bots, probes and our own
traffic are left out, and so are Skald's own addresses on the site (#16, `lost_pages.OURS`:
`/traffic-beacon`, `/traffic-js`, `/traffic-hooks`, `/traffic-ingest`, as a whole first
segment, any case, with or without a trailing slash): never a lost page, a Markdown or sitemap
ask, or an address a re-check counts, on both roads. Live pages: the sitemap's paths for the last whole day,
and every path served as a page in the window (an address served on or after
the last day it failed counts as live). Since 2.38.0 only a 404 is an ask: a
410 is the site's own answer, so it is counted in `statuses` only, and an
address that answered 410 on or after the last day it answered 404 is handled
and not listed (lost pages and sitemap addresses alike). `first_day` and
`last_day` are the 404s'. A redirect, to the site or another one, leaves no
404, so the re-checks and `fixed` count it as fixed.

| field | type |
|---|---|
| `window` | `{"first","last","days","of","not_recorded"}` |
| `live` | `{"sitemap": int or null,"sitemap_day","served","pages"}` |
| `marks` | bool, as above |
| `totals` | `{"paths","people","search","ai","md_paths","md_live","md_asks","md_live_asks"}`, or null when withheld |
| `lost` | `[{"path","people","search","ai","bots","n","first_day","last_day","statuses","sources","target","match": "exact"/"likely"/"guess"/null,"why","nginx","apache","gone": {"nginx","apache"} or null,"marked": day or null}]`, most asked first; null when withheld. `nginx`/`apache` are the lines for the suggestion (301 to `target`, or 410 without one), null when the address has characters a server line cannot take as they are |
| `markdown` | `{"live": [...], "other": [...]}`: `.md`/`.mdx` addresses AI asked for, `{"path","ai","ai_asked","ai_training","people","search","page","nginx","apache","first_day","last_day"}`; `page` is the live page it copies (null in `other`) |
| `fixed` | `[{"path","marked_day","days","people","search","ai","bots","served","verdict": "waiting"/"not_yet"/"fixed","today": {"people","search","ai","served"} or null}]`: addresses marked fixed, counted on the whole days after the mark |
| `withheld` | `[why]`: the second count disagreed; `totals`, `lost` and `markdown` are then null |

The closest live page (`closest_page.py`): `exact` the same address written
another way (case, slash, `index.html`, a malformed tail, a copy suffix, a
moved slug of 3 or more words); `likely` a page sharing most of its words
(Dice 0.62 or more); `guess` its nearest live parent section (never `/`).

Second count for both files: `audit_todos.py`, by its own SQL over history and
its own path rules, sharing only the name lists (`MACHINE`, `PAGE_ENDINGS`,
`MARKDOWN_ENDINGS`, `WHO`) and `LIMITS`.

The marks (`todo_marks.py`): table `todo_marks` in accounts.sqlite,
append-only, `(site, item, state, day, at, by_user, kind, note)`; `item` is a to-do's id,
`path:/old/`, or `page:/path/` for a tracked page change; `state` `done`, `notnow`,
`fixed`, `changed` (a page change, with its `kind` and `note`) or `open` (undo). The newest
row is the mark (for a page change: the newest per page and day). Page changes:
[DATA-CONTRACT-PAGE-CHANGES.md](DATA-CONTRACT-PAGE-CHANGES.md). Read and written by the helper's `settings/todos`
(`todo_api.py`); every change and every mail sent is an audit-log row
(`todo.marked`, `todo.sent`). A to-do's `fixed` (kind `checked`) is written only by a check
(below), never by a person; a later check that fails writes back the state before it.

"Check again" (2.43.0, `todo_check.py`, `todo_checks.py`): table `todo_checks` in accounts.sqlite,
append-only, `(site, item, at, sweep, start, total, checked, ok, mode, verdict, words, rows, log,
by_user, by_who)`. One row per check; a to-do with more than 50 addresses is checked in pages of
one sweep (`sweep`: the first page's `at`; `start`: the page's first row). `mode` `live` (Skald
asked the addresses) or `log` (a visits to-do: not asked). `verdict` `fixed`, `partly`,
`not_fixed`, `more` (rows left to ask), `waiting` or `error` (the site did not answer: nothing
changed). `rows` JSON, one per address asked: `{"path","status","end","location","other_host",
"ok","why"}` (`end`: what the last same-host redirect answered; never a body). `log` JSON: the
newest log lines since the fix (`{"since","read","lines","failed","newest","partial"}`) or null.
`by_who` `person`, `ai-agent` or `mcp:<token id>`. Audit row `todo.checked` (the to-do, the
verdict and counts, never an address). Second count: `audit_todo_checks.py` re-derives each
`fixed` mark from the kept rows by its own reading of each answer.

The AI agents' reports (2.41): table `todo_fixes` in accounts.sqlite, append-only,
`(site, item, at, state, change, files, left_rows, notes, link_id, by_who)`; `state`
`done`, `partly` or `left`; `change` the exact change as text (at most 200,000
characters, anything shaped like a token removed); `files` and `left_rows` JSON
(`[path]`, `[{"row","why"}]`); `link_id` the to-do line's id (null from the MCP);
`by_who` `ai-agent` or `mcp:<token id>`. The newest row per to-do is shown. A `done`
report also writes a `done` mark (`by_user` null) unless the to-do is done already, so
the re-check runs as for a person's mark. Audit rows: `kit.todoline` (a line made: its id
and to-dos, never the code), `todo.fixed` (a kit report: the to-do, the state, the link
id), `mcp.todo_done` (an MCP report); never the change itself.

The helper's routes (sessions mode; 404 in basic mode), under `settings/`, which nginx already
passes:

| Method, path | Body -> answer |
| --- | --- |
| GET `settings/todos` | -> `{ok, marks: {item: {state, day, at, first_day}}, changes, role, can_mark, mail: {ready, why}, team: [{id, email, role}], fixes: {item: the newest report}, server: {server, platform, framework}, line, checks: {item: the newest check, as POST settings/todo-check's check}, checks_withheld: {item: why}}`; `team` (who a to-do can be sent to) and `line` (the site's newest to-do line's status, never its code) only for owners and admins |
| POST `settings/todos` | `{item, state}`: `done`, `notnow` or `open` for a to-do; `fixed` or `open` for `path:/old/`; `{item: "page:/x/", state: "changed", day, kind, note}` marks a page change, `{item, state: "open", day}` stops tracking it -> `{ok, ...the mark, marks}` (a page change: `changes` instead). Owners and admins; the CSRF value |
| POST `settings/todo-agent` | `{act: "make", items: [id, ...] or "all"}` -> `{ok, line, llms_url, steps_url, expires_at, link_id, cancelled, todos}`: one to-do line (kit/agent_todos.py), works once, 24 hours, ends the site's older to-do lines whose keys were not taken (never a set-up line); `"all"`: every open to-do an agent can fix. `{act: "status", link_id}` -> the line's state, `opened_at`, `keys_at`, `todos`, `fixes` and `reports` (its to-dos' kept reports). `{act: "cancel", link_id}` -> `{ok, state: "cancelled"}`. Owners and admins; read-only plans cannot make one (402) |
| POST `settings/todo-check` | `{item, start}` (`start` 0, or the `next` the last answer gave) -> `{ok, check, marked, page, marks, checks_withheld}`: the to-do's own check now (2.43.0). `check`: `{item, at, sweep, mode, verdict, words, log, checked, ok, total, next, bad: [the rows still failing, at most 200], bad_total, by, by_who}`. Owners and admins; the CSRF value; 30 checks an hour a site and one start a minute a to-do (429); a stale `start` 409 |
| GET `settings/todo-rows?item=<id>` | -> `{ok, todo}`: the to-do with every row from the rows file (Fix this > Me's lines and CSV). Anyone who may read the site |
| POST `settings/todo-send` | `{item, to}` (`to`: a confirmed member's account id) -> `{ok, sent_to, file}`: mails one to-do with its rows as a CSV file and the link to it, through the install's mail server; owners and admins; 10 an hour (429). Without a mail server the answer says why |

## Who asked for each missing address (conversions.sqlite, schema 12)

SKALD-93. History's `not_found` rows hold counts only. Each request behind them - every
404 and 410 of the site's hosts that is not a scanner probe - is kept one row each, only
while the site keeps addresses (`privacy.keep_ips` full or short), for the days inside
`privacy.keep_days`, written by the daily run (state `whole`) and every live run (today,
state `today`, replaced each run); pruned with the kept visits (a keep_everything site
loses nothing); deleted by `skald forget --ip`. At most 20,000 rows a day; past that the
day counts the rest in `dropped`. Module `skald/nf_kept.py`.

| table | columns |
|---|---|
| `nf_rows` | `site`, `day`, `seq` (log order), `at` (UTC), `path` (its first 100 characters, as `not_found` keys it), `status` (404/410), `grp` (`not_found`'s group: people, search_engines, ai_asked, ai_training, bots, ours), `rule` (requests_feed's rule in words), `ip` (in full; shortened with `keep_ips: short`; `(removed)` for a forgotten address), `user_agent`, `agent` (browser or bot name), `ref_host`, `ref_path` (the three null when removed), `country` |
| `nf_days` | `site`, `day`, `state` (`whole`/`today`), `rows`, `dropped`, `written_at` |

`GET <page>/people/notfound?first=D&last=D[&path=P]` (people/api.py): owners and admins
only, with the page's CSRF value (basic mode: a same-origin request), at most 400 days; one
audit row "not-found requests viewed" (the period, one address or every address, and the
row count; never the path or an address). Answer: `{"ok","mode" (full/short/off),"keep_days",
"path","total","kept_from","days": [{"day","state","rows","dropped"}],"rows": [{"day","seq",
"at","path","status","group","rule","ip","user_agent","agent","os","device","ref_host",
"ref_path","country","country_name"}]}`, newest first, at most 5,000 rows (`total` counts all).

Second count: `audit_nf_kept.py` (registered in audit_more.RECOUNTS). On a whole kept day it
recounts the raw 404 and 410 lines that are not probes (audit_extras' probe rule) and sets
the kept rows against it: the day's own row count, rows plus dropped against the total, the
rows per path, status and who asked (when nothing was dropped), and each kept address
against the recount's (in full, shortened by the documented rule, or `(removed)`, not
checked). A mismatch withholds the day; no address is written into a problem.
