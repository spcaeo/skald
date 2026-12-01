# Skald MCP server

Skald speaks the Model Context Protocol (MCP), so an AI agent - Claude Code,
Claude Desktop, ChatGPT, or any MCP client - can ask about your traffic in
plain words. "How did last week compare with the week before?" "Which pages
did ChatGPT fetch?" "Was any day withheld?"

It has 31 tools. It is **read-only**, with four exceptions: `setup_line` (2.39.0) makes a set-up
line for an AI agent, and `mark_todo_done` (Unreleased) keeps an agent's report on a
to-do and marks it done; both only with a token that has the `setup` scope for that one
site (below, "Setting a site up" and "Fixing the to-dos"). `add_site` and `send_invites`
(Unreleased) add a site within the plan and mail its people, only with a token that has
the `add_sites` scope (below, "Adding a site"). It reads the same data files the dashboard reads
(DATA-CONTRACT.md). It never counts anything again and never invents a
figure. An agent cannot get a figure the dashboard would not show.
What it can and cannot do with leads (no tool writes one):
[LEADS-REFERENCE.md](LEADS-REFERENCE.md).

Code: `skald/mcp/`. Protocol version `2025-06-18` (clients asking for
`2025-03-26` or `2024-11-05` are answered with `2025-06-18`).

## Honesty in every answer

- Each tool answers with a short plain-English text and the numbers as
  structured data.
- Visits are called "visits (an upper bound on people)". A browser's name can
  be faked, so a visit count is at most the number of people, never a count
  of them. Requests are never presented as people.
- Ranges are summed from whole, verified days only. Withheld, partial and
  missing days are named by date and left out, never counted as zero. A
  figure that was not recorded is null, never 0.
- A change against an earlier period is stated only when both periods are
  whole.

## Tools

Dates are `YYYY-MM-DD` in the site's own time zone. With no dates, a tool
uses the last 7 whole days (yesterday and the 6 days before it). `site` may
be left out when the token reads only one site. `view` is a part of a site
(a slug such as `us-english`).

| Tool | Arguments | What it answers |
| --- | --- | --- |
| `list_sites` | | the sites you may read, their views and the days held |
| `overview` | site, from, to, view | visits, pages read, AI fetches, search fetches, 404s, server errors, the change against the period before |
| `breakdown` | site, dimension, from, to, view, limit | visits by `country`, `source`, `campaign`, `landing`, `device`, `browser`, `hour`, `os` or `referrer`; the rows add up to the visits |
| `top_pages` | site, from, to, view, limit | the pages people read most, with AI fetches of each |
| `ai_activity` | site, from, to, view | assistants and crawlers by name, the pages they fetched, visits that followed an assistant's link |
| `leads` | site, from, to | leads from the website's database by type, and by first-touch source (aggregates only) |
| `funnel` | site, name or steps, source, view | a saved funnel, or your own path steps, over the journeys of the last 7 days and today |
| `compare` | site, a_from, a_to, b_from, b_to, filters, view | two ranges side by side (up to 400 days), the same answer as the dashboard's compare |
| `page_story` | site, path | one page since it was published: first Googlebot, AI crawler, person, lead, and its days; `milestones.googlebot_latest` / `bingbot_latest` `{"at", "status"}` (null: never fetched since the logs began); `time_on_page` `{"median_s", "measured", "not_measured_last_page", "min_measured", "days"}` over the whole days and per day in `days[].time_on_page` (median null under 5 measured views) |
| `live_today` | site, view | today so far from the live snapshot, written every few minutes (partial; never compared) |
| `data_quality` | site, from, to | per day: verify, audit, log gaps, unreadable lines; files that failed to build |
| `site_health` | site | open alerts, heartbeat uptime, errors today, late scheduled runs (`runs_off`: optional jobs not set up), page-speed status |
| `conversions` | site, from, to, action, by | every action (demo, contact, signup, paid, ...) by stage: started, completed, abandoned, the completion rate (over 10 or more starts), cancelled, no-show, won, lost; completed ones by source (last touch), or `by` first_source, landing, country, campaign, device or tool, or (#52) `page` (the page it happened on: the last page of its visit at or before it) or `path` (that visit's pages up to it, the 20 most common), each tied to its visit by a proven link only (the visitor ID's page views, or the only server-log visit that sent a form within 10 seconds), with the count of each kind of link; for a server-log visit (#57) the page its form was sent from when that visit kept it (the form's referrer on the site, conversions.sqlite schema 11), exact even when the visit's page times are rounded together, with how many came that way (`page_from_form`); a form kept before schema 11 or sent without such a referrer keeps the last page seen before it, "page not known" when a page fell in the form's own rounded step; one without a link is "page not known" ("page not known (visit not kept)" when that day's server-log visits are not kept), never dropped; the leads (forms sent and demos booked) and demos booked, and the leads by the same breakdown (2.5.0); withheld and not-recorded days named. From conversions.json; no name or email; rows marked test are never counted |
| `what_changed` | site, from, to, view, limit | Overview > Summary's "What changed: is it working?": visits by source and by landing page, now against the same number of days just before, each Now, Before and the change (a gap of 3 or fewer is "about the same"), with the biggest rise and drop. Stated only when every day of both periods is whole and verified; otherwise the days are named and nothing is compared. From overview.json and breakdowns.json, the sums the `breakdown` tool makes |
| `todos` | site, id, limit | Overview > Insights' to-do list (todos.json): each to-do's title, proof, what to do, how Skald checks it, its tab, and its state: to do, marked done (with the re-check on the whole days after the mark, fixed or not yet) or not now; `id` gives one to-do's rows. To-dos the second count disagreed with are named as withheld. Marking stays on the dashboard |
| `lost_pages` | site, part, server, limit | Site > Not found (lost_pages.json): `part` `lost` (default) the old page addresses still asked for, by people, search engines and AI, with the closest live page (the same page, the same topic, a loose match, no good match) and the nginx or Apache line (`server`) to copy; `markdown` the Markdown copies AI asked for; `fixed` the addresses marked fixed and what came since. Withheld: null, never 0 |
| `page_changes` | site, path, id | the page changes marked on Traffic > Pages (page_changes.json): day, kind, note, status (waiting, too early, ready, and the day the verdict comes), and per measure (visits, leads, search, AI visits, AI reads, left at once) the before and after sides with the change and the verdict (up, down, no clear change, too few, not enough days, not recorded). `path` matches with or without the closing `/` |
| `ai_readiness` | site, path, need, limit | without `path`: AI & bots > Assistants' "Pages AI can't read well" (ai_ready.json `attention`), worst first, `need` `copy`, `404`, `errors`, `robots` or `slow`, and the crawlers robots.txt keeps out of the whole site; with `path`: that page's AI readiness: robots.txt for each of the 9 main AI crawlers with the deciding rule (`robots_match.decide`), what AI got back in the last 30 days (`ai_ready.needs`), the Markdown copy, the sitemap entry and lastmod, and the last AI read from page_trends.json. Not known stays not known |
| `changed_pages` | site, limit | Summary's "New and updated pages: are they getting found?" (page_trends.json `changed`): the pages changed in the last 30 days, the visits and search visits since, the first search visit, whether Google's verified crawler fetched them, and the note when sitemap dates look like build times |
| `setup_left` | site | (2.39.0) the site's set-up checklist lines that are not done, the same lines as Settings › Connections' "Set up <site>" (worked out by `setup_items.py`, held to `js/setup-items.js` by a test): each with its state (`todo`, `wait`, `unknown`), its plain sentence, `job` when an AI agent can do it (`logs`, `script`, `lead`, `rsc`, `assets`, `privacy`, and `search`, Unreleased; `countries` and `mail` are a person's) and `dialog`, the address of its Set up dialog (`.../traffic/<site>/#settings/api?setup=<act>`). Also `done`, `needed_left` of `needed`, and `jobs`: the open jobs, ready for `setup_line`. Any token that may read the site. A site just added (no dashboard folder yet) is answered too |
| `setup_line` | site, jobs | (2.39.0) **setup scope only; the one tool that writes.** `site` may be left out (Unreleased): a setup token is for one site, so it is that site. Makes the line for an AI agent for the given jobs exactly as POST `sites/agentlink` does (`kit_api.make_agent_line`): works once, for 24 hours, and ends the site's older lines whose keys were not taken. Answers `line`, `llms_url`, `steps_url`, `expires_at`, `link_id`, `cancelled`, `jobs`. Jobs are `setup_left`'s, at least one, given in any order (answered in the table's order, each once); `countries`, `mail` or an unknown id is refused. The sending token it makes is made as the setup token's maker. One audit row `mcp.setup_line` (the token's id, the jobs, the line's id), never the code. Over stdio (no token) it is refused |
| `fix_todo` | site, id?, offset, limit | (Unreleased) one of Overview › Insights' to-dos with EVERY row (`todo_rows.py`'s file beside the history, the same rows the kit's `GET /traffic-kit/<code>/todo/<id>` hands an agent; never the browser's `todos.json`, which carries at most 1,000), paged by `offset` and `limit` (at most 5,000), plus `steps`: the job text (`kit/agent_todos.guide`: check first, change only what is missing, never touch what the to-do does not list, ask before a server change, `nginx -t` before a reload, then `mark_todo_done`). Rows are paths and counts; an email or IPv4 address inside a value is `[removed]` (`scrubbed` says how many). Without `id`: the to-dos an agent can fix (`lost`, `errors`, `markdown`, `sitemap`, `leave`) with `rows_total` and `first_seen`. Any token that may read the site |
| `your_tools` | site | (Unreleased) the figures from the site's own tools, connected with the user's own keys (Google Analytics...: docs/TOOLS.md): each tool's state, last answer, the tool's own period, what it said about its answer (sampled, thresholded) and its figures, each labelled "Counted from: <tool>"; and (2.48) Search Console's and Bing's sync state (`search`: answering, last try failed, stopped answering, never answered, not connected, with the last answer; #40: "stopped answering" only after a day, or 4 tries in a row, of failures since it worked, with `stopped`, `reason` and `what_to_do`). The tool's counts, never Skald's: never added to them. A figure the tool did not give is null; a tool whose recheck failed shows none. Any token that may read the site; never a key |
| `search_performance` | site, path?, from?, to?, engine? | (2.48) Google Search Console's (or Bing's, `engine` bing) own figures as the search sync stored them (`search_days`): clicks, impressions, CTR and position per day (the engine's own days; Search Console's are Pacific time), at most 93 days, default the newest 28 stored. With `path`: that page (http and https, www and none added), its top 10 queries (from the stored query-page rows), its top 10 countries (from the page-country rows kept from 2.48; days fetched before are named in `countries_not_stored`), each address Google gave for it (`addresses`, SKALD-77), what all its stored query and country pairs add up to (`queries_named`, `countries_named`) and its index status from URL Inspection (`search_inspect`: indexed, crawled not indexed, discovered not indexed, not seen by Google yet, excluded, with Google's own words, last crawl, the canonical Google chose and whether it matches the page's own, and the status before when it changed). Without `path`: the site's days, totals, top 20 pages, top 10 queries and countries, and the inspected pages counted by status. A day not stored is in `missing_days`; the newest days are `provisional_days`; a page with no row is 0 only when that day's page table is complete, else null and named in `not_in_page_table`. The engine's counts, never Skald's visits. Second count: `audit_search_pages.py` |
| `mark_todo_done` | site?, id, state, change, files, left, notes | (Unreleased) **setup scope only, one site.** Keeps the report (`todo_marks.keep_fix`: state `done`/`partly`/`left`, the exact change as text at most 200,000 characters, files, rows left with why, notes; anything shaped like a token removed) and, for `done`, marks the to-do done (`todo_marks.agent_done`: once; the re-check then runs on every whole day after). For `done` and `partly`, Skald then runs the to-do's own Check again in the background (2.44, `todo_check.after_report`) and the dashboard shows its answer beside the report. Refused for a to-do not in the rows file, another organisation's site, a read-only plan. One audit row `mcp.todo_done` (token id, to-do, state, rows left), never the change |
| `add_site` | host, timezone?, people?, jobs? | (Unreleased) **add_sites scope only; writes.** Adds the site to the token's own organisation through the very code POST `sites/add` runs (`site_add.add`), so it is refused by exactly what refuses the dashboard: a read-only organisation, the log endpoint off, the plan's sites (`can_add_site`), a bad or taken host, more than 20 people, a person who is not a viewer or admin, and the plan's members for the new people it names (`can_add_people`, open invites included). An organisation with no plan has no limit. With saas on the site starts pending (verify the domain). `people`: `[{email or user, role viewer\|admin, sees site\|all}]`, invited once the first data arrives. Then makes the set-up line as `setup_line` does (`jobs`, default logs, script, lead). Answers `site`, `org`, `dashboard`, `state` (`pending` or `waiting`), `verify`, `people`, `jobs`, `line`, `llms_url`, `steps_url`, `expires_at`, `link_id`. No ingest token is made or shown (the line's keys are fetched into a file). Never a new organisation: that stays in the dashboard. One audit row `mcp.add_site` (the token's id, the site, the number of people, the jobs, the line's id), never a code, token or address |
| `site_progress` | site, link_id? | (Unreleased) the answer of POST `sites/live` (`setup_live.live_now`): `state` (waiting, receiving, done) and `steps` (opened, keys, road, data with `lines`, `recent` and `newest_at`, verified, done, invites), `refused`, the counts. Its tick marks a set-up done and sends its invites once data arrived, as the live run does. add_sites token for any site of its organisation, or a setup token for its one site; refused for a read-only plan |
| `check_site` | site, link_id? | (Unreleased) POST `sites/check`'s Check now (`setup_live.check_now`): `check` {`verdict` ok, wait or bad, `head`, `says`, `fix`, `tech`} and `live`. `CHECK_PER_HOUR` (60) counted per token. The same tokens as `site_progress` |
| `send_invites` | site | (Unreleased) **writes: mails people.** POST `sites/sendinvites` (`setup_live.send_now`): sends the set-up's invites now, before the data, once; then answers that they went already. The same tokens as `site_progress`. One audit row `mcp.send_invites` (the token's id, counts), never an address |
| `page_journeys` | site, paths, from?, to? | (Unreleased, #51) for 1 to 20 pages (paths): the visits that read each page over whole days (at most 93; default the 7 days to the newest counted one), how they arrived (`landed_here`, with `landed_from` by source and referring site, or `from_page`, the page read just before), `next` (the page read just after, or `(left the site)`) and `left`, `who` (new, returning, lead and customer when the visit is proven to have sent a form, countries, devices) and `latest`, the newest 20 visits newest first with their pages in order. From the stored journeys (anonymous: no address, no user agent); a page read twice in one visit counts that visit once. Days before the oldest kept journey are in `not_kept`, days not counted yet in `missing_days`, never 0. Second count: `audit_page_journeys.py` |
| `find_person` | site, q | **read_private only.** One IP address, email, visitor ID or lead id: every visit kept with the address, the last 6 hours of requests, the leads (spam, duplicates and test too), every conversion (test, cancelled and removed too), linked. The same lookup as the page's search (`people/lookup.py`); each call is written to the audit log by its kind and a hash, never the value. A listing, not a figure |

A site you may not read, a bad date or a missing file comes back as a tool
error (`isError: true`) in plain words, not as a protocol error.

**Addresses.** Two data files hold visitors' addresses: `requests` and
`ai_activity`. Only a token with the `read_private` scope reads them (today
that means `ai_activity`'s list of today's assistant events, with
addresses), and only such a token may call `find_person` (addresses, emails
and names). Without it, no answer carries an address.

## Setting a site up (2.39.0)

`setup_left` and `setup_line` let an agent finish a site's set-up the way the
dashboard's checklist does. The token for it has two scopes: `mcp` (to reach
the endpoint, and read the site for `setup_left`) and `setup` (to make a line).

- **The `setup` scope** (accounts/apitokens.py, docs/ACCOUNTS.md): only an owner or
  admin of the organisation may make it (or the server, `skald token create
  NAME --scope mcp --scope setup --site <site>`), only for exactly one site,
  and only together with `mcp`. A viewer, a second site or no `mcp` is
  refused. It reads nothing by itself (it is not `read`). In the page:
  Settings › Connections, **Make a token by hand**, tick the one site,
  **AI assistant (MCP)** and **Set-up lines (AI agent)** ("can make set-up
  lines for an AI agent"). Like every token made in the page, it stops at
  once when its maker is disabled, removed or no longer an owner or admin.
- **The line** is the same line the dashboard's "Your AI agent" choice
  makes, with the same safety: the agent fetches its keys once with curl or
  Wget into a file (never in a chat, a commit or a log), checks first and
  changes only what is missing, and asks the user before any server or
  web-server change. Skald's own settings change only by the user's Apply.

**Example: "finish setting up kiwi.example".** The agent calls:

1. `setup_left {"site": "kiwi.example"}` on a site just added: "kiwi.example: 5 of 5
   needed set-up lines left, and 2 optional." Logs arriving (to do, job `logs`),
   Visits count as people and Countries shown (waiting for the first visitor),
   Script tag events and Lead hook tested (optional, jobs `script` and `lead`),
   Mail recipient confirmed (to do, a person's: its dialog's address), Privacy
   settings chosen (to do, job `privacy`); `jobs: ["logs", "script", "lead",
   "privacy"]`.
2. `setup_line {"site": "kiwi.example", "jobs": ["logs", "script", "lead",
   "privacy"]}`: answers the line, `finish setting up Skald for kiwi.example
   (...) — read https://stats.example.com/traffic-kit/llms.txt and use code
   <code> (works once, 24 hours)`.
3. It follows the line: reads llms.txt and the steps, takes the keys with curl
   into a file, connects the log, puts the tag in the shared `<head>`, wires the
   form backend, reads the privacy notice, and reports back. The privacy
   recommendation waits for the owner's Apply.
4. `setup_left` again: the lines Skald sees working have ticked themselves.
   The mail line stays for the owner (the dialog's address is in the answer).

## Adding a site (Unreleased)

The owner (2026-10-27): an AI agent may "Add a site", within what the plan allows. "Add
shop.example.com to Skald, invite these two people as viewers, and tell me when data arrives"
works with one token:

- **The `add_sites` scope** (accounts/apitokens.py, `check_org`): for the whole
  organisation, never a site list; only together with `mcp`; made only by an owner or an
  admin who sees every site (or the server, `skald token create NAME --scope mcp --scope
  add_sites`). Checked at every use: a revoked token, or a maker who is disabled, removed,
  no longer an owner or admin, or limited to some sites since, stops it at once. In the
  page: Settings › AI & API, **New token**, tick **Add sites (AI agent)** (the site list
  goes, AI assistant (MCP) is ticked with it).
- **What the plan allows, over MCP.** The same as the dashboard, by the same code
  (`site_add.py`): the plan's sites ("The tiny plan allows 1 site. Choose a bigger plan in
  Settings > Billing to add another."); the plan's members, for the people the site names
  who are not members or invited yet ("The team plan allows 4 members, open invites
  included; this organisation has 3 and the site names 2 new. Name fewer people, or choose
  a bigger plan in Settings > Billing."); a read-only organisation (cancelled, long unpaid)
  refuses every tool here with the billing words; an organisation with no plan (the family
  projects) has no limit; saas's pending verification (the answer gives the DNS TXT record
  and the meta tag). The dashboard's sites/add and sites/whofor check the members now too.
- **Not over MCP:** a new organisation (made in the dashboard or by signing up), an ingest
  token shown in a chat, removing or pausing a site.

**Example.** The agent calls `add_site {"host": "shop.example.com", "people":
[{"email": "ana@example.com"}, {"email": "ben@example.com"}]}`, follows the line it answers
(or hands it to the agent in the site's own folder), then calls `site_progress` every 30
seconds or so until `state` is `done`, and `check_site` when nothing comes. The invites go
by themselves once the first data arrives (`send_invites` sends them sooner).

## Fixing the to-dos (Unreleased)

"Fix my Skald to-dos" works with the MCP token alone: `fix_todo` (no id) lists what an
agent can fix; `fix_todo {"site", "id"}` gives every row and the steps; the agent fixes it
in the site's own code or server; `mark_todo_done {"id", "state": "done", "change": ...}`
keeps the report and marks it done. Without MCP, the dashboard's **Fix this > My AI agent**
makes a to-do line (`fix the Skald to-do "<title>" for <site> — read <llms> and use code
<code>`) whose steps do the same through `/traffic-kit/<code>/todo/<id>` and
`/traffic-kit/<code>/fix` (kit/agent_todos.py). Plan:
[plans/2026-10-26-todos-to-agents.md](plans/2026-10-26-todos-to-agents.md).

## Two lines for one site (Unreleased)

A user who works on each site in its own folder, with its own Claude Code or
Codex session, connects each session to Skald once and then says one sentence.
Each site has its own token and its own line; ten sites can be set up at the
same time by ten sessions, and no line ends another site's line (one live line
per site stays the rule: a new line for a site ends that site's older line
whose keys were not taken).

**Make the token.** Settings › Organisation › Sites (`#settings/org/sites`) ›
**Set up many sites with your AI agent** › the site's **Two lines (MCP)** › **Make the token for
<site>**. It makes a token named `AI agent (MCP + set-up): <site>` with the
`mcp` and `setup` scopes for that one site (an owner or admin only), shows it
once, and writes line 1 with it, ready to paste. The address keeps
`lines=mcp.<site>`, never the token. (On the server: `skald token create NAME
--scope mcp --scope setup --site <site>`.)

**Line 1, in a terminal in the site's own folder.**

Claude Code (its default `local` scope keeps the server to that folder, so ten
folders keep ten tokens apart):

```sh
claude mcp add --transport http skald https://stats.example.com/traffic-mcp \
  --header "Authorization: Bearer skald_<id>_<secret>"
```

Codex (a server of its own per site in `~/.codex/config.toml`, named after the
site; Codex's MCP settings are `url` and `http_headers` for a Streamable HTTP
server, as OpenAI's Codex MCP page says:
https://developers.openai.com/codex/mcp):

```sh
printf '\n[mcp_servers.skald-shop-example-com]\nurl = "https://stats.example.com/traffic-mcp"\nhttp_headers = { Authorization = "Bearer skald_<id>_<secret>" }\n' >> ~/.codex/config.toml
```

**Line 2, to the assistant:** `Set up Skald for this site`. The server's
instructions tell it what to do: `setup_left`, then `setup_line` with the open
jobs (no site needed), then it follows the line in that folder: reads
llms.txt and the steps, takes the keys with curl into a file, does the jobs,
and reports back.

**Without MCP**, the plain form is one line per site: the site's **Make its
line** (or **Make a line for each site**) gives `finish setting up Skald for
<site> (...) — read https://stats.example.com/traffic-kit/llms.txt and use code
<code> (works once, 24 hours)`, pasted into that site's session.

**Safety.** The token goes only into the assistant's settings, never into a
chat message, a commit or a ticket. It reads that one site and makes lines for
it; it cannot add a site, read another one, or change Skald's settings (the
recommendations wait for the user's Apply). Remove it in Settings › AI &
API › Tokens & links (`#settings/ai/tokens`); it also stops at once when its maker is disabled,
removed or no longer an owner or admin.

## Resources and prompt

| URI | What |
| --- | --- |
| `skald://docs/api` | docs/API.md: the data files and the read-only API |
| `skald://docs/counting` | CLASSIFICATION.md: the five groups and what the figures cannot know |
| `skald://sites/<site>/overview` | the site's latest overview.json |
| `skald://sites/<site>/llms.txt` | a suggested `/llms.txt` for the site, from its latest llms_txt.json (`skald llms-txt`) |

Prompt `weekly_report(site)`: asks the model for a short weekly report
written with the tools, under the rules above.

## Switching it on (server)

It is off until the config says so, and it needs accounts:

```yaml
access:
  mode: sessions        # organisation tokens in accounts.sqlite
mcp:
  enabled: true
```

**Docker** (a config made from the `SKALD_*` environment): add `SKALD_MCP=true` to the
container's environment (`-e`, `--env-file` or Compose) and start the container again
(2.26). The image's nginx already passes `/traffic-mcp` to the helper; before 2.26 a
Docker install without its own mounted config had no way to say `mcp.enabled`, so the
path answered 404 `{"error": "MCP is not switched on here"}`. A mounted config
(`/etc/skald/config.yml`) keeps using its own `mcp:` key. A front proxy in front
of the container must pass `POST /traffic-mcp` too (DEPLOY.md has the nginx location).
Check from the server: `curl -s -X POST http://127.0.0.1:8080/traffic-mcp -d '{}'` answers
401 (on, no token) instead of 404 (off).

Make a token with the `mcp` scope in Settings > Connections (called API & tokens before):
the card "Connect an AI assistant (MCP)" makes one for the current site, shows the Claude Code
and Claude Desktop set-up, and tests it with `initialize` and `tools/list`; "Make a token by
hand" takes several sites (or on the server: `skald token create NAME --scope mcp`). Add `read_private` only
if the agent must see addresses, `setup` only for an agent that should make set-up lines
(one site, above), and `add_sites` only for an agent that should add sites (the whole
organisation, above). The token is shown once; keep it where you
keep other secrets, never in a repository.

The endpoint is `POST https://<your host>/traffic-mcp` on the refresh helper,
behind nginx:

- `Authorization: Bearer skald_<id>_<secret>` on every request (401 with
  `WWW-Authenticate: Bearer` without a valid token that has the `mcp` scope);
  each tool call checks the token again for the site it reads.
- JSON-RPC in the body (at most 64 KiB), one JSON answer back
  (`Content-Type: application/json`); no event stream, so `GET` is 405.
- A browser's `Origin` header must be the dashboard's own origin (the helper's
  `--origin`), else 403. Agents send none.
- `MCP-Protocol-Version` is accepted for the three versions above.

OAuth is not offered yet: clients connect with the bearer token.

## Connecting

Replace `stats.example.com` with your dashboard's host and the token with
your own.

**Claude Code**

```sh
claude mcp add --transport http skald https://stats.example.com/traffic-mcp \
  --header "Authorization: Bearer skald_<id>_<secret>"
```

**Claude Desktop** - either through a remote connector to the same URL with
the token, or locally over stdio by running the command on the server
through SSH, in `claude_desktop_config.json`:

```json
{"mcpServers": {"skald": {
  "command": "ssh",
  "args": ["stats.example.com", "python3", "/opt/skald/bin/skald",
           "--config", "/etc/skald/config.yml", "mcp", "--site", "example.com"]}}}
```

**ChatGPT / OpenAI** - add a remote MCP server (a connector, or the Responses
API's `mcp` tool) with the server URL `https://stats.example.com/traffic-mcp`
and the header `Authorization: Bearer skald_<id>_<secret>`. OAuth sign-in is
not offered yet, so use a client that lets you set the header.

**Any MCP client** - Streamable HTTP at the URL above with the bearer
header, or stdio with the command below.

## Local use (stdio)

```sh
skald --config /etc/skald/config.yml mcp [--site example.com] [--private]
```

Newline-delimited JSON-RPC on stdin and stdout; logs on stderr only. No token:
whoever can run this on the server can already read the data files. `--site`
limits it to one site. Addresses are read only with `--private`.

## Checked by

`tests/test_mcp_protocol.py` (JSON-RPC, lifecycle, errors, batches),
`tests/test_mcp_tools.py` (every tool against a dashboard folder made by the
real commands, the withheld day named, honesty words, site isolation,
addresses), `tests/test_mcp_transport.py` (the HTTP endpoint with real
organisation tokens, and stdio in a subprocess), `tests/test_mcp_conversions.py`,
`tests/test_mcp_withheld.py`, `tests/test_mcp_support.py` and `tests/test_mcp_insights.py`
(the six 2.35 tools: compared only over whole periods, withheld and not-recorded figures
named and null, a path with or without its slash, robots.txt not known without a copy, and
every one refusing a site the caller may not read), `tests/test_setup_items.py` (the
server's checklist lines against `js/setup-items.js` in node, on the same answers) and
`tests/test_mcp_setup.py` (`setup_left` on a real helper equals the page's own lines, a
finished site has none left; `setup_line`'s scope, site and job refusals, its audit row,
and who may make a `setup` token), and `tests/test_agent_many.py` (Unreleased: ten sites' lines
used at once from one address, the two lines' token making its site's line without naming
it, and two sites' tokens never ending each other's lines), and `tests/test_todo_agent.py`
(Unreleased: `fix_todo` hands every row and the steps, refuses another site; `mark_todo_done`'s
scope refusals, its mark and its audit row without the change), and
`tests/test_mcp_add_site.py` (Unreleased: the `add_sites` scope's rules; `add_site` into the
token's own organisation through `site_add.add`, the plan's sites and members refusing with
the dashboard's words, a read-only organisation, no limit without a plan; wrong scope,
revoked, demoted and limited makers; another organisation's site refused;
`site_progress` and `check_site` equal to sites/live and sites/check; Check now's limit per
token; the audit rows without a code, token or address).
