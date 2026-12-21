# The dashboard's addresses

Every state of the dashboard is in its address, so any view can be copied, shared,
bookmarked and reloaded (owner's rule, 2026-10-21: "a proper URL router ... so any
state is reachable and copy-pasteable"). This page lists every key the address can
hold. The same list is in code, `skald/webapp/js/routekeys.js`, and
`tests/js/routes.mjs` fails when state.js reads a key that list does not name.

```
https://app.skaldanalytics.com/traffic/<site>/#<section>/<tab>?<key>=<value>&...
https://app.skaldanalytics.com/traffic/example.com/#traffic/visitors?range=7d&vis=2026-10-20.14
```

The route (`#traffic/visitors`) names the section and the tab; older routes redirect
(`js/routes.js`, for example `#sources`, `#live` and `#security`, which opens Security). An
unknown address never shows another page under it (`js/state.js` `route`, SKALD-28): an
unknown tab of a section (`#threats/blocklist`) opens the section's first tab and the address
says so, an unknown settings page opens Settings, and anything else (`#nosuch`) shows "No such
page" with the address as typed and a link to Overview. The keys after `?` are of four
kinds.

## Rules

- **Opening adds a history entry.** A drawer or a dialog that opens writes its key with
  `history.pushState`, so **Back** closes it before it leaves the page. A change inside
  it (a step of a dialog, a sub-tab, a table's sort) replaces the entry instead.
- **Closing removes the key.** The reader's close takes the key out of the address
  (and steps Back over the entry the opening made, unless a link in the drawer has
  already moved the page on).
- **Going to another tab** drops the drill-down and every drawer and dialog key, unless
  the move carries them.
- **A link to something the reader may not see** opens the page with one plain line at
  the top, never an error and never "unknown": "That visitor is no longer kept (journeys
  are kept 7 days).", "That lead is not in the period on screen. ...", "Not available to
  your role.", "That request is no longer in the recent log (it keeps the last 6 hours)."
- **Opaque ids only.** A record is named by an id that says nothing about a person: a
  visit's day and number, a lead's row id, a code of a log line (`codeOf`, FNV-1a in
  base 36), a cohort's first day.
- **No address, email or person search in the address.** Such a value becomes a token,
  `~` and 10 letters or digits, that only the browser that made it reads back
  (`js/routemask.js`: kept in that browser's storage, at most 200 for 30 days, never
  sent). `ip` and `who` are always tokens; any other value has its IPv4 and IPv6
  addresses and anything holding an `@` replaced (`routekeys.js` `personalParts`). An
  older link that carries an address is rewritten with the token on load. A token from
  another browser opens the page with: "That link was made in another browser: ...".
  `tests/js/routes.mjs` checks every address the tests write: no value is an address or
  holds an `@`.
- **Copy link** on a saved view and the address bar carry the whole state. A link never
  bypasses sign-in: whoever opens it signs in first and sees only what their role may.

## Global keys (every tab)

| Key | Owner | Means |
| --- | --- | --- |
| `range` | state.js | the period: `today`, `yesterday`, `7d`, `30d`, `90d`, `all` (all time, from the first day the site has data), `custom`. Absent: the section's own default, `7d` on Leads & sales and `today` everywhere else (2.23). A period the address does not name is not carried into another section; one the reader picked is written and stays |
| `from`, `to` | state.js | a custom period's first and last day |
| `view` | state.js | the page group (a view's slug) |
| `country`, `path`, `source`, `device`, `browser`, `campaign`, `referrer` | filterpanel.js | the single filters |
| `pathmode` | filterpanel.js | `starts`: the page filter matches the start of paths |
| `rules` | rules.js | the advanced filters' rules |
| `cmp` | modes.js | Compare with: `prev`, `year`, `custom` |
| `inc` | period-line.js | `1`: Include today. On Overview > Summary and Traffic > Pages with `7d`, `30d` or `90d` only: the last N days end today (part of today, counted so far) instead of yesterday. Elsewhere it is kept but does nothing. While it is on, Compare does not compare (today is not complete), and says so: `#overview/summary?range=7d&inc=1` |
| `cb`, `cnorm`, `cgran`, `cm` | mode-compare.js | Compare's custom B, per day, the chart's grain and figure |
| `tz` | tz.js | `local` or `utc` (the site's zone when absent) |
| `dd` | drill.js | the drill-down trail, `dim:value` steps joined by a bar (an address as a token) |

## A tab's own keys

Kept while the tab is open (its `keep` list in `js/tabs/s-*.js`).

| Key | Owner | Means |
| --- | --- | --- |
| `page`, `pubfrom`, `pubto`, `chgfrom` | tabs/pagestory.js, tr-pages.js | Traffic > Pages: the page's story, published from, to, changed since (the website's or the sitemap's change date) |
| `yt`, `yday` | tabs/ov-tool-page.js | Overview › Your tools: the tool shown (`clarity`, `ga4`, `vercel`, `calendly`, `resend`; the first connected when absent) and, for Microsoft Clarity, the day shown (YYYY-MM-DD; the newest kept when absent). `#overview/tools/<tool>` opens the same (SKALD-111) | `#overview/tools?yt=clarity&yday=2026-12-20` |
| `psort` | tabs/tr-pages.js | Traffic > Pages: the sort chips, `visits` (absent), `rising`, `falling`, `changed` (newest change date first), `work` (needs work: many visits, most left at once, no forms). `rising` and `falling` need Compare (`cmp`); without it they say so and sort by visits. While a column header's own sort (`lp_sort`) is set, no chip is lit; a chip clears it: `#traffic/pages?range=30d&cmp=prev&psort=rising`. The filter panel's preset writes `chgfrom=<30 days ago>&psort=changed` |
| `net` | tabs/tr-social.js | Traffic > Sources: the social network open under the grid, by its id (`x`, `linkedin`, `facebook`, ...); with `src_seg=social`, the Social network segment: `#traffic/sources?src_seg=social&net=x` |
| `rg`, `rm`, `rs`, `rv` | tabs/tr-retention.js | Retention: grain, measure, split, value |
| `since` | tabs/insights.js | Insights: the window of What changed (no longer shown since #6: older links open the tab) |
| `show` | tabs/todos.js | Insights: `checking` lists the fixes being checked, the ones that worked and the page changes; absent: the open problems |
| `todo` | tabs/todos.js | Insights: the card whose list is open (Open), by its id (`lost-pages`, `server-errors`, `ai-markdown`, `sitemap`, `leave` for every open leaving page together, or `leave-` and 8 hex, a hash of the page, which opens that card): `#overview/insights?todo=lost-pages` (2.35). A to-do not on the list now opens the page with one plain line |
| `tdchk` | tabs/todo-check.js | Insights: the to-do whose Check again answer is open, with the addresses still failing and what each answers now, by its id: `#overview/insights?tdchk=lost-pages` (2.43.0). Without a check kept, nothing opens |
| `pchg` | tabs/pagechange.js | Traffic > Pages (with `page`) and Insights: one tracked change open, by its id (`c` and 8 hex, a hash of the site, the page and the day): `#traffic/pages?page=%2Fpricing%2F&pchg=c22e50cf9` (2.35). A change no longer tracked opens the page with one plain line |
| `nfk`, `nfsrv` | tabs/nf-lost.js | Not found's lost pages: the tab (`md` AI asks for Markdown, `fixed` After the fix; Lost pages when absent) and the server lines (`apache`; nginx when absent) (2.35) |
| `fn`, `fsrc`, `fstep`, `fmode` | tabs/funnels.js | Funnels: steps, starting source, step open, reached or left |
| `lact`, `llabel` | tabs/s-sales.js, sa-options.js | Leads & sales: the kind of lead (`demo` is the old Calendar bookings, with its steps), the label. `lsrc` and `lstage` (Summary's Count from and Status) are gone since #32: an old link opens Summary without them |
| `lpart` | tabs/sa-pipeline.js | Summary: `sources` opens the fold "Every source, touch and time to convert" (the old Sources tab, `#sales/sources`) (#33) |
| `lfind` | tabs/sa-find.js | Leads: `1` puts the focus in the Find a person box (the old `#sales/people`) (#33) |
| `lnow`, `lby`, `lshow`, `lkind`, `lview`, `lsplit` | tabs/sa-leads.js | Leads: stage now, source, show left out, show the rows that are no lead (`marketing`, `tag_only`, `dropped`; SKALD-97), the view, the split |
| `cur`, `rby`, `tag` | tabs/sa-revenue.js | Revenue: the currency (never converted), the breakdown (`by=` before 2.41; an old link is rewritten), one tag `key:value` |
| `bact`, `bshow` | routes.js | Calendar bookings (gone since #33): read once, `#sales/bookings?bact=paid&bshow=test` opens `#sales/leads?lact=paid&lshow=out` |
| `psec` | tabs/pagestory.js, aiready.js | Traffic > Pages: the part of a page's story to open at; `ai` scrolls to its AI readiness (a row of "Pages AI can't read well" writes it): `#traffic/pages?page=/guides/webhooks/&psec=ai`. Back from the story clears it |
| `arw` | tabs/aiready.js | AI & bots > Assistants: the filter of "Pages AI can't read well", `copy` (a Markdown copy that does not answer), `404`, `errors` (5xx and other 4xx), `robots` (robots.txt shuts a crawler out), `slow`; all when absent: `#ai/assistants?arw=copy` |
| `cw`, `chb`, `co` | tabs/crawlhealth.js | Crawl health: 7 or 30 days, crawler, only problems |
| `ap`, `aq` | tabs/ai-answers.js | AI answers: the profile and the question open |
| `ip` | tabs/si-requests.js | Requests: one address only (always a token) |
| `rq` | tabs/si-requests.js | Requests: the quick filters |
| `strat` | tabs/speed.js | Speed: desktop |
| `part` | tabs/help.js | Help: the guide or its part |
| `hs` | tabs/help.js | Help: the section of the guide open, by its heading's slug: a **?** popover's Read the guide (`guide: "<id>#<section>"` in ui/help.js), a search's Found in, the contents line (2.42) |
| `hq` | tabs/help.js | Help: the search words; a value that looks like an address or an email is masked like any other (2.42) |
| `note` | tabs/about.js | About: the note |
| `test` | tabs/sitesadmin.js | Add or remove sites: a site's wizard at its Test (read once, then `setup`) |
| `lt` | tabs/set-leads.js | Settings › Leads & tools: the group a data page's "Sources: Leads & tools" link opened (`leads`, `bookings`, `payments`, `search`, `tools`, `journeys`, `out`), scrolled to and marked; a group folded under More you can connect opens: `#settings/site/leads?lt=bookings` (2.43.0) |
| `ca`, `cdim` | routes.js | the old Compare page's period A and table: read once and rewritten into the period and `cmp` (`cb` for a custom B) |

## Drawers and dialogs (overlay keys)

| Key | Owner | Means | Example |
| --- | --- | --- | --- |
| `vis` | tabs/visitor.js | the visitor drawer, by its visit: day and number that day | `vis=2026-10-20.14` |
| `who` | tabs/visitor.js | Find a person's answer: the search as a token | `who=~k2f9a0x7qm` |
| `vall` | tabs/visitor.js | The visitor drawer (by `vis`, `who`, `lead` or `conv`): every visit drawn, after **Show all (N)**; without it the newest two. It leaves with the drawer (2.42) | `vis=2026-10-20.14&vall=1` |
| `rj` | tabs/recorded.js | Traffic > Visitors, Recorded by your site: one recorded session's drawer, by its opaque ref (`s` and 12 hex, a hash of the site and the session ID; never the visitor's or the session's own ID). A session no longer kept opens the page with one plain line (2.43) | `#traffic/visitors?rj=s3f9a0c2e7b1d` |
| `lead` | tabs/sa-leads.js | a lead's drawer, by its row id | `lead=1287` |
| `conv` | tabs/sa-lists.js | a cancelled, removed or test conversion: its list and a code | `conv=test.r1x2y3z` |
| `req` | tabs/si-requests.js | one request's detail, by a code of its log line | `req=r8k2m1x` |
| `cohort` | tabs/tr-retention.js | Retention: a cell's visitors, the cohort's first day and the step | `cohort=2026-10-05.2` |
| `sq` | tabs/tr-search.js | Search: a query's or a page's drawer | `sq=query.google:skald analytics` |
| `list` | tabs/person.js | a list drawer: `leftout`, `conv-cancelled`, `conv-removed`, `conv-test` | `list=leftout` |
| `scan` | tabs/sec-scanners.js | Security, Who is scanning us?: one scanner's detail, by its first row (never its address) | `scan=2026-10-20.3` |
| `ans` | tabs/ai-answers.js | AI answers: one stored answer in full | `ans=412` |
| `setup` | tabs/setup-dialogs.js | a Set up dialog: `logs`, `assets`, `rsc`, `countries`, `script`, `lead`, `mail`, `privacy`, `pack` (send set-up to someone, 2.30); `finish` (Finish set-up: Who will do it? for every open line) or `finish-<act>` (for one line, from its row) (2.42.0, Settings v2) | `setup=rsc&step=2`, `setup=finish&by=agent` |
| `afile` | tabs/agent-files-drawer.js | Traffic › Agent files: one file made for machines in a drawer, by its path: its requests over the tab's period, its answers, who fetched it, by day. A file not fetched in the period, or older than the 30 days files are kept, opens the page with one plain line (SKALD-56) | `#traffic/agentfiles?afile=/okf/index.md` |
| `ytool` | routes.js | old (SKALD-55's drawer): opens Overview › Your tools for that tool, on any tab (SKALD-111) | `#overview/summary?ytool=ga4` |
| `tool` | tabs/set-leads.js | Settings › Leads & tools: one tool's details in a drawer, by its id (`site`, `calendly`, `stripe`...), or `webhooks` (Send each lead out), `search` (Search Console & Bing), `checks` (every check). An id Skald does not know opens the page with one plain line (2.42.0, Settings v2) | `#settings/site/leads?tool=calendly` |
| `rjc` | tabs/recorded.js | Settings › Leads & tools: the Recorded journeys dialog, `connect`. "Who will do it?" is `by` (`me`, `dev`, `agent`) and leaves with it. The secret, the message and the agent's line never go in the address; a role that cannot connect opens the page with one plain line (2.43) | `#settings/site/leads?rjc=connect&by=agent` |
| `edit` | tabs/set-edit.js | Settings: the part of a page being changed, in its drawer: a card of settings (`people`, `leads`, `detail`, `backups`, `names`, `logfile`, `assets`, `notpages`, `script`, `goals`, `mail`, `smtp`, `pagespeed`, `signin`, `aikeys`), `logo`, `testmail`, `preview`, `ip-add` and `ip-<code>` (an internal address, by a code, never the address), `report-new`, `report-<id>`, `reportedit-<id>`, `branding`, `ailists`, `profile-new`, `profile-<id>`, Your account's `name`, `password`, `totp`, `sessions`, `token-new`, and Alerts' `alertmin` (the sale alert minimum). A part this page does not have opens it with one plain line (2.42.0, Settings v2) | `#settings/site/privacy?edit=people` |
| `aact` | tabs/auditlog.js | Settings › Audit log: the one kind of change shown (absent: every action) (2.42.0, Settings v2) | `#settings/org/audit?aact=settings.save` |
| `pack` | tabs/setup-pack.js | `1` while the set-up pack box is open inside the logs or leads dialog (2.30); the addresses and keys never go in the address | `pack=1` |
| `setup` (on `#settings/org/sites`) | tabs/sitesadmin.js | the Add a site wizard: `new`, then the site's name once step 1 made it (replaced in place, so a reload finds the site); a site's name (it has a dot) opens its wizard on any tab, as Set up with your AI agent does on the Set-up checklist (2.31). Two steps since 2.42 (`step=1` Your site, `step=2` Connect it, or 3 when the proof step shows), with `by=` for who connects it; an older `step=3`, `4` or `5` opens Connect it, and `agent=hand` is `by=me` | `setup=new&step=1`, `setup=example.com&step=2&by=agent&agent=codex` |
| `agent` | tabs/site-wizard.js | Add a site, Connect it on My AI agent (2.42; step 3 before): the AI agent chosen (`claude-code`, `codex`, `cursor`, `chat`, `other`) (2.31); an older `hand` is read as `by=me`. In the set-up and MCP dialogs (agent-first.js) the agent chosen under **My AI agent**; there Me is `by=me`, and an older `agent=hand` link is read as `by=me` (Settings v2) | `agent=claude-code` |
| `link` | tabs/agent-setup.js | Add a site, steps 4 and 5: the agent's line being watched, by its link id (the first 16 hex of the code's SHA-256). The line and its code never go in the address (2.31) | `link=0f3a9c2e7b1d4a58` |
| `lines` (on `#settings/org/sites`) | tabs/agent-many.js | Set up many sites with your AI agent: `all` (every site, each with its own line), `site.<site>` (that site's line and its watch open), `mcp.<site>` (its two lines: MCP, then "Set up Skald for this site") or `add` (the box that adds several sites at once) (2.41.0). The lines, their codes, the MCP token and the names typed never go in the address | `#settings/org/sites?lines=site.shop.example.com` |
| `sact` (on `#settings/org/sites`) | tabs/site-actions.js | a site's action dialog from its ⋯ menu: `<act>.<site>`, act one of `pause`, `resume`, `remove`, `restore`, `clear`, `delete` (2.40.0). The typed name and the tick never go in the address; a role or a site state that does not offer the action opens the page with one plain line | `sact=pause.shop.example.com` |
| `org` (on `#settings/org/orgs`) | tabs/orgs.js, tabs/org-drawer.js | one organisation's drawer, by its id (never its name), or `new` (New organisation, an install admin's). A link to an organisation not yours opens the page with "That organisation is not available to you." Elsewhere it is left alone: with `setup=new` on `#settings/org/sites` it is Add a site's organisation (the `org`, `ppl`, `sees` row below) | `#settings/org/orgs?org=3` |
| `otab` | tabs/org-drawer.js | the organisation drawer's tab: `sites`, `members`, `invites`, `settings`, `keys` or `audit` (absent: Overview); a tab the reader may not open shows Overview. It leaves with the drawer (2.43.0). The page's search and order are `orgs_q` and `orgs_sort` | `#settings/org/orgs?org=3&otab=members` |
| `conn` | tabs/connections.js | a connection dialog: `send` and `sample` (Test a sample of a log, 2.35) on Collect data, `api` on Read figures (API), `mcp` on AI assistant (MCP) | `conn=api&step=2` |
| `asst` | tabs/conn-read.js | the MCP dialog by hand: the assistant chosen, `claude-desktop`, `chatgpt` or `other` (absent: Claude Code). The token never goes in the address (2.40.0) | `conn=mcp&step=2&agent=hand&asst=claude-desktop` |
| `sub` | tabs/settings-frame.js | a settings page's in-page tab (absent: the first): Data `logs`, `script`, `counting`, `sample`; Site `details`, `internal`; Mail & reports `mail`, `reports`; AI assistants `mcp`, `api`, `tokens`; AI answers `profiles`, `keys`; People `team`, `security` (2.42.0). Leads & tools has no tabs: an older `sub=search` or `sub=webhooks` opens that drawer (`tool=`) | `#settings/site/data?sub=script` |
| `ovf` | tabs/allsites.js | Settings › Organisation › Overview and the All sites page, Tokens & assistants: which tokens show, `use` (in use) or `idle` (absent: all) (SKALD-110) | `#settings/org/allsites?ovf=idle` |
| `ovk` | tabs/allsites.js | the same tab: one kind of token, `mcp`, `api` or `ingest` (absent: every kind) | `ovk=mcp` |
| `ovs` | tabs/allsites.js | the same page, Set-up: which sites show, `open` (set-up not finished), `nolead` (no lead has ever arrived), `failing` (a tool failing) (absent: all) | `sub=setup&ovs=open` |
| `ovr` | tabs/allsites.js | the same page, Countries: the period, `today`, `7d`, `30d` or `90d` (absent: `7d`). On the All sites page (`/traffic/`) these keys and `sub` sit in the hash: `#sub=countries&ovr=30d` | `sub=countries&ovr=30d` |
| `lfmt` | tabs/conn-sample.js | Test a sample: the reader chosen (a format name; absent: Detect it). The pasted lines never go in the address, so a link or a reload opens step 1 to paste again | `conn=sample&step=1&lfmt=caddy_json` |
| `step` | tabs/conn-ui.js | the step of the dialog open, 1 first | `step=2` |
| `org`, `ppl`, `sees` | tabs/site-wizard-org.js | Add a site, step 1 (2.43): the organisation the site goes to, `same`, an organisation's id (another of yours) or `new`; the members of this organisation ticked to use it there, by user id joined by dots; and what the people invited see, `site` (this site only) or `all` (every site of the organisation), written once chosen (absent: this site only, or every site in a new organisation). Settings › Organisations' **Add a site** opens `setup=new&org=<id>`: one of your other organisations opens on **Another of mine**, chosen; this one (or one not yours) on **This organisation**. A typed email and a new organisation's name never go in the address: they stay in the page, then in the site's set-up row. All three leave with the dialog, `org` too (js/overlays.js) | `setup=new&org=new&by=agent` |
| `way` | tabs/setup-hook.js | Connect your leads (`setup=lead`): the way chosen first (`lead`, `wordpress`, `json`, `calendly`, `calcom`, `typeform`, `stripe`, `hubspot`), written by a page's Connect (js/ui/connect.js); it leaves with the dialog (2.43.0) | `#sales/bookings?setup=lead&way=calendly` |
| `share` | tabs/conn-share.js | the Share with your developer form is open (the link it makes never is in the address) | `share=1` |
| `token` | tabs/conn-install.js | a by-hand zip kit's "Include the access token in the zip" unticked, under "Other ways" in the send dialog or Add a site (absent: ticked, the default); never the token itself | `token=0` |
| `tdsend` | tabs/todo-send.js | Insights: Send to team, for a to-do, by its id (2.35). Who it goes to never goes in the address; without a mail server or a team the page says why instead | `tdsend=lost-pages` |
| `pcm`, `pcd`, `pck` | tabs/pagechange.js | Traffic > Pages > a page: the Mark a change dialog (`new`), its day (`YYYY-MM-DD`, today or before) and what changed (`content`, `title`, `backlink`, `redirect`, `other`); a pick replaces the entry. The note never goes in the address. Owners and admins only; elsewhere the page says why (2.35) | `pcm=new&pcd=2026-10-21&pck=title` |
| `fix` | tabs/todo-fix.js | Insights: the Fix this dialog, `1` for the to-do named by `todo=<id>`, or `all`. Its answer is `by` (below); links made before 2.41 said `fixby=agent\|me\|someone`, read as `by` (`someone` is `dev`) (2.41) | `#overview/insights?todo=lost-pages&fix=1&by=agent` |
| `alfix` | tabs/si-alerts.js | Site › Alerts: the Fix dialog for one kind of alert, by its kind (`security_exposure`, `stack_advisory`, `logging_stopped`…): a fixed word, never an id. `by`, `agent` and `link` leave with it. A kind that is not open says so in one line (2.41) | `#site/alerts?alfix=security_exposure&by=me` |
| `fixit` | tabs/fixit.js | A screen's one Fix (2.42), by a fixed word: `airead` (AI & bots › Assistants, Let AI read the site better), `exposed` (Security › Is anything exposed?), `block` (Security › Block list). "Who will do it?" (`by`) leaves with it. Nothing to fix says so in one line | `#ai/assistants?fixit=airead&by=me` |
| `by` | ui/who.js | Who will do it, inside a dialog that asks it: `me`, `dev` (my developer) or `agent` (my AI agent). It leaves with the dialog, and the last choice is remembered per person in this browser. Insights' older `fixby=someone` is read as `by=dev`. Not `who`: that is Find a person's (2.41) | `setup=logs&by=me` |
| `dlg` | main.js, keys.js, extras.js, export-dialog.js, filterpanel.js, tabs/person.js | an app dialog: `keys`, `new`, `views`, `export`, `filters`, `find`. `report` (the report builder before 2.42) opens Export on A PDF of this page with Change open, and the address becomes `dlg=export&kind=pdf&xch=1` | `dlg=views` |
| `kind` | export-dialog.js | Export (`dlg=export`): what you need: `pdf` (a PDF of this page), `csv` (the tables, as CSV), `monthly` (a report someone gets by mail; `client` is read as `monthly`) or `tools` (JSON, the API and MCP). It leaves with the dialog; without it, Export opens on the last choice made in this browser (2.42) | `dlg=export&kind=csv` |
| `xch` | export-dialog.js | Export: `1` while Change is open (the sections of the PDF, or the parts of the monthly report). It leaves with the dialog (2.42) | `dlg=export&kind=pdf&xch=1` |

## Settings' pages (2.42.0, Settings v2)

Settings is a menu on the left and the page on the right (`js/settings-menu.js`,
`tabs/settings-frame.js`). Each page has its own route, `#settings/<group>/<page>`;
`#settings` opens To do. Each page: one title with a "?" (what it is for, its guide and docs),
one primary button beside the title (or none), then rows with a status pill. A row opens what
it shows in a drawer: a tool (`tool=`), or the form that changes a part (`edit=`).

| Group | Page (tabs) | Route |
| --- | --- | --- |
| | To do | `#settings/todo` |
| This site | Data (Send logs, Script tag & goals, What counts, Test a sample) | `#settings/site/data` |
| This site | Leads & tools (no tabs: rows, each tool's drawer `tool=<id>`) | `#settings/site/leads` |
| This site | Site (Names & time, Internal traffic) | `#settings/site/details` |
| This site | Privacy | `#settings/site/privacy` |
| This site | Mail & reports (Mail, Client reports) | `#settings/site/mail` |
| This site | Alerts (which alerts are on, and whether they are mailed) | `#settings/site/alerts` |
| AI | AI assistants (MCP, API, Tokens & links) | `#settings/ai/assistants` |
| AI | AI answers (Questions & profiles, API keys) | `#settings/ai/answers` |
| Organisation | Sites | `#settings/org/sites` |
| Organisation | People (Team, Sign-in rules) | `#settings/org/people` |
| Organisation | Billing | `#settings/org/billing` |
| Organisation | Audit log | `#settings/org/audit` |
| Organisation | Organisations (cards; each one's drawer `org=<id>`, its tab `otab=`) | `#settings/org/orgs` |
| Organisation | Overview (Countries, Tokens & assistants, Set-up; the same tabs as the All sites page, SKALD-110) | `#settings/org/allsites` |
| You | Your account | `#settings/you/account` |

Every older address opens its new home with every parameter it carried
(`js/settings-menu.js` `OLD_SETTINGS`, `js/routes.js`; tested in `tests/test_routes.py`):

| Old address | Opens |
| --- | --- |
| `#settings/home` (All settings), `#settings/site/setup` (Set-up checklist) | `#settings/todo` |
| `#settings/site/collect` | `#settings/site/data` (its `sub=` kept) |
| `#settings/site/internal`, `#settings/internal`, `#internal`, `#ours` | `#settings/site/details?sub=internal` |
| `#settings/site/aianswers`, `#settings/aianswers` | `#settings/ai/answers` |
| `#settings/ai/mcp`, `#settings/mcp`, `#mcp` | `#settings/ai/assistants` |
| `#settings/ai/api` | `#settings/ai/assistants?sub=api` |
| `#settings/ai/tokens`, `#settings/tokens`, `#tokens` | `#settings/ai/assistants?sub=tokens` |
| `#settings/org/team`, `#settings/org/users`, `#settings/team`, `#team`, `#settings/users`, `#users` | `#settings/org/people` |
| `#settings/org/security`, `#settings/security` | `#settings/org/people?sub=security` (a bare `#security` opens Security, SKALD-28) |
| `#settings/site/leads?sub=search` / `?sub=webhooks` | `#settings/site/leads?tool=search` / `?tool=webhooks` |
| `#settings/site/leads?sub=hooks`, `#settings/integrations`, `#integrations` | `#settings/site/leads` |
| `#settings/account`, `#account` | `#settings/you/account` |
| `#settings/sites`, `#sites` | `#settings/site/details` |
| `#settings/retention`, `#retention`, `#settings/privacy` | `#settings/site/privacy` |
| `#settings/mail`, `#mail`; `#settings/reports`, `#reports` | `#settings/site/mail`; with `sub=reports` |
| `#site/alerts?alerts_view=switches` | `#settings/site/alerts` |
| `#settings/sitesadmin` | `#settings/org/sites` |
| `#settings/audit`, `#audit`; `#settings/billing`, `#billing` | `#settings/org/audit`; `#settings/org/billing` |
| `#settings/help` | `#help` |
| `#settings/api`, `#settings/connections`, `#connections`, `#api` | by the dialog it named: `conn=mcp` AI assistants, `conn=api` AI assistants' API tab, `conn=send` or `conn=sample` Data, anything else To do (`setup=example.com&step=3&agent=codex` still opens that site's wizard) |

A dialog opened from a link at a later step starts at the first step whose choice is
still missing (`wizard()` runs each earlier step's `check`). Who may open each: the Set
up and Connections dialogs and the Add a site wizard are for owners and admins; Find a
person (`who`) for owners and admins; everything else for whoever may open the tab.

## The breadcrumb line and Back (2.35)

Over every tab, a line shows the path taken in this browser tab: `← Back to <the step
before>`, then each step, the current one last with copy and open icons for this exact
view (`js/crumbs.js`, `css/crumbs.css`). The address stays the source of truth: a step is
the address it had (period, filters, sort, what was open), and a crumb goes to that address
as a new history entry.

- **A step** is a place: the tab and what is open in it (`page`, `todo`, Help's `part`, the
  drill-down's `dd` steps, a record drawer: `vis`, `lead`, `conv`, `req`, `cohort`, `sq`,
  `list`, `scan`, `ans`, `who`). A change in place (a period, a filter, a sort) keeps the
  step and takes its new address. A place already on the trail (Back, a crumb, a link to
  it) cuts the trail back to it. A move along one section's tabs with nothing open replaces
  the last step. At most 12 steps; past 5 the middle folds into `…`. A section or page picked
  in the left menu or the phone's tab bar starts a new trail there (`crumbs.fresh`, SKALD-27).
- **The trail** lives in the tab's `sessionStorage` (`ti-crumbs`), never sent and gone with
  the tab. A reload, or Back into the page, keeps it; a copied address opened in a new tab
  starts its own from the address alone: section › tab, then the item (`Traffic › Pages`,
  then `/pricing/`).
- **Scrolling.** Each step keeps where the page was scrolled, and the last 40 addresses
  too (`ti-crumbs-y`). Back, Forward, a crumb or a reload put it back once the tab is drawn
  (`history.scrollRestoration` is `manual`); a scroll made while it is being put back is
  not saved, and once the reader scrolls it is left alone.
- On a phone the line is `← Back to` and where you are; the steps between are Back's.

## Tables and sub-tabs

Each table and grid keeps its own state under its namespace, `<ns>_<suffix>`
(`js/tablestate.js`, the data grid's `url-state.js`), while the tab stays:

| Suffix | Means |
| --- | --- |
| `_q` | the search box (an address or an email typed there becomes a token) |
| `_sort` | the order, `column:asc` or `column:desc` |
| `_page`, `_size` | the page and rows per page (grids) |
| `_seg`, `_fx`, `_sel` | a grid's segment, filters and rows chosen |
| `_cf` | the column filters (not on Leads since 2.23: its options row is its filter row, so an older `ld_cf` is not applied) |
| `_hide` | the columns taken away |
| `_view` | a sub-tab or a switch inside a tab (`subView(ns)`) |

The sub-tabs kept this way: `alerts_view` (Site > Alerts: an older `switches` link opens `#settings/site/alerts`; `ai` from older links is ignored), `utm_view`
(Sources: the UTM tag), `seeng_view`, `seper_view`, `semet_view` (Traffic > Search: the
engine, the period, the measure), `sesec_view` (its section: `opps`, `changes`, `positions`,
`cross`; the trend and tables when absent), `seopr_view` (Opportunities' rule: `low_ctr`,
`near`), `senl_view` (`lost`), `sepk_view` (Positions: `page`), `seall_view` (the list shown
in full by Show all), `flow_view` (the visitor flow: start and pages),
`tsrc_view` (Overview in Live mode: the sources' order).

## Copy and open on every URL

Every site path and URL the dashboard draws has two icons at its end on hover or
keyboard focus (always on a touch screen): copy the full URL (a path joined with
`https://<site>`) and open it in a new tab (`js/urlactions.js`, `css/urlactions.css`).
A table or grid column gets them with `path: true` or `url: true` (or a drill by page
or landing page), `href(row)` when the cell's value is not the URL;
`tests/js/urlactions.mjs` fails on a page column in the code without the flag.

## Security (2.21)

| key | tab | means |
|---|---|---|
| `sxv` | Is anything exposed? | `possible`, `nosize` (can't tell: no size in the log), or both when absent |
| `item` | Is anything exposed?, Your stack | the item a security alert names, opened first: an opaque id, `x` or `a` and 12 hex characters (security_notify.py) |
| `sxc` | Who is scanning us? | what they looked for (a category) |
| `sxk` | Who is scanning us? | `all`: every suspect, not only scanners |
| `sxa` | Attack attempts | `injection`, `login` or `burst` |

Tables: `sx`, `sxh`, `sxs`, `sxi`, `sxl`, `sxb`, `sxf`, `sxn`, `sxd`, `sxr`, `sxo` (their sort, filters and columns, as every table's).
