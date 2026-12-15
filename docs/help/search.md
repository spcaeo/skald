# Search: queries, impressions and position from Google and Bing

Your server log cannot see a search. It never knows what someone typed, how often your page was shown, or where it ranked. Only the search engine knows. Skald syncs these figures from Google Search Console and Bing Webmaster Tools, every 6 hours, and shows them on **Traffic › Search**, beside the visits Skald counted itself. This guide covers connecting them, what the tab shows, and why Google's clicks and Skald's visits never quite match.

## Where to find it

- [Traffic › Search](#traffic/search): the figures first, then one section at a time: the trend and the tables (queries, pages, countries, devices and search appearance), **Opportunities**, **New and lost** queries, **Positions** over time, and the **Cross-check** with Skald's own visits.
- **Settings › This site › Leads & tools › Search Console & Bing**, or [Search Console & Bing](#settings/site/leads?tool=search): connect, test, sync now, and the sync's status.

Until a site is connected, the Search tab says what it needs and offers one **Connect**, which asks **Who will do it?** (Me, My developer or My AI agent). A viewer reads "Ask an admin to connect it" with a link to copy. Once it is connected, owners and admins see **Sources: Leads & tools** on the tab, which opens the group that feeds it.

## Connect Search Console

Skald reads Search Console with a **service account**: a robot Google account that can only read. You make it once for the whole Skald install.

**Once, by an install admin:**

1. In Google Cloud console, make a project (or pick one).
2. In APIs & Services › Library, find **Google Search Console API** and choose **Enable**.
3. In IAM & Admin › Service accounts, choose **Create service account**. Give it a name, such as skald-search. It needs no role.
4. Open it, then Keys › Add key › Create new key › **JSON**. A `.json` file downloads. Keep it safe: it is the robot's password.
5. In Skald, **Settings › This site › Leads & tools › Search Console & Bing › Upload service account key**, and pick the file. Skald checks it, keeps it on the server only, and from then on shows only the robot's email.

**For each site, by a site admin:**

1. **Give the robot access.** Copy the robot's email. In Search Console › Settings › Users and permissions, choose **Add user**, paste the email, set **Restricted** and choose **Add**. Restricted can only read: it cannot change anything.
2. **Find my properties.** Skald lists the Search Console properties the robot can see for this site. Pick one. Only a property that covers this site's host names is accepted.
3. **Test connection.** Skald reads the last 3 days and shows, for example, "OK: 412 rows, clicks 37". Nothing is saved yet.
4. **Connect.** Choose how much history to fetch: none, 3 months, or 16 months (all Search Console keeps). The history comes in the background, with its progress on the page.

   If the history stops part way (for example while another job writes the history file), the page says **History stopped** at how many weeks, with the reason. The next sync resumes it by itself and fetches only the weeks not stored yet; after 3 tries it waits for you to press **Resume**. The days already stored stay.

**A client's site:** your client does step 1 in their own Search Console. **Copy text to send** gives you a short message with the steps and the robot's email, ready to paste into an email.

## Connect Bing

1. In Bing Webmaster Tools, go to Settings › API access and make an **API key**.
2. An install admin types it in **Settings › This site › Leads & tools › Search Console & Bing › Bing API key**. Skald shows only its last 4 characters after that.
3. For each site: **Find my sites**, pick the site, **Test connection**, **Connect**.

## What the tab shows

| Figure | What it is |
|---|---|
| Clicks | Clicks on your site in the search results. |
| Impressions | How often a page of yours was shown in the results. |
| CTR | Clicks divided by impressions. |
| Position | Your average place in the results, weighted by impressions. 1 is the top. |

Pick **7 days**, **28 days**, **3 months** or **16 months**. Sort any table by a column; click a row for its detail.

**Up or down.** Under each figure, an arrow says how it moved against the same number of days just before (for 7 days, the 7 days before), and what it was then: clicks and impressions by %, CTR in points, average position in places (a smaller position is better, so a fall is green, "better"). A line under the figures names the earlier days. The change is shown only when both periods are whole in the history: **16 months** has none (Search Console keeps 16 months, so there is no earlier 16 months), and a period whose earlier days are not all stored says so instead of showing a change from part of it. When the newest days are provisional, the line says the newer figures may still change. Bing's figures are not compared.

- **Queries**: what people searched for. Google leaves out rare queries to protect searchers, so the queries add up to less than the total. The table shows that gap as **Not given by Google**, never hidden.
- **Pages**: your pages in the results. Google counts these per page, so this table has its own total. A page's **section links** (its address with `#section`, which Google sometimes shows under a result) are added to the page's row, as the page's drawer and Traffic › Pages always did, so section links never make a second row. The row says how many section links it has; its drawer lists them. Other spellings of one address (http and https, with and without www, with a `?query`) stay rows of their own in this table; the page's drawer adds them together, by its path. See [Section links](search.md#section-links).
- **Countries**, **Devices**, **Search appearance**: how and where you were shown, under Google's own names.
- **(all others)**: the rows past the top of each day's table, added together, so every table still adds up to its total. It is always the last row, whatever the sort.

**AI Overviews and AI Mode:** Google's API does not give them apart yet. If Google adds them, they appear under **Search appearance** with Google's own name. Skald never guesses them.

**Bing** gives fewer figures: clicks and impressions per day, and its top queries and pages, updated weekly. Bing gives no total beside its top tables, so a Bing table is only what Bing returned. Opportunities, new and lost queries and positions over time are Search Console's only.

**Likely automated searches.** Some searches in Search Console look like tools, not people: rank trackers, AI agents and scrapers running Google searches. They are shown a lot and almost never clicked, or written with search operators (`site:`, `-site:`, `inurl:`...), push real searches down the tables and make the CTR look worse. Skald marks them **Likely automated** wherever a search is listed, and under the CTR gives a second figure, **people only**, without them. Nothing is deleted or hidden. See [Likely automated searches](search.md#likely-automated-searches).

**Missing or partial days.** When the history does not cover the whole period, a line above the figures says so: how many of the days are there, the day the history starts, any day with no figures, and which newest days are still provisional. If Search Console is connected but has no figures yet, the tab says that too, and why (a new property, a history still syncing, a failing sync).

Every choice on the tab is in the page's address: the engine, the period, the section, each list's filter and "Show all". Copy the address to share exactly what you see.

## Opportunities

Queries where a page could win more clicks. Two simple rules, over the period you picked:

| Rule | A query is listed when | What usually helps |
|---|---|---|
| **Rarely clicked** | It was shown at least 100 times, or 5 times a day if that is more; under 1% of the people who saw it clicked; and its average position is better than 8. | It already ranks high. A clearer title and description for the page. |
| **Positions 8-20** | Its average position is from 8 to 20, and it was shown at least 30 times, or once a day if that is more. | It is at the foot of page one or the top of page two. More on the page about that query. |

**Why it is listed.** Each row says why, in its own numbers, for example *Shown 50,000 times (450 or more), already high at position 7.2 (better than 8), but clicked 6 times (0.01%, under 1%)*. The figures that met the rule are highlighted in the row: impressions, CTR and position for **Rarely clicked**, impressions and position for **Positions 8-20**. The two rules, with this period's own numbers, are listed above the table. So yes, many impressions are part of it, but never alone: a query must also rank high and be rarely clicked, or sit at positions 8 to 20.

Each query is linked to the **page** it showed most, by impressions. Skald keeps each query's page from this release on; for days synced before it, the page says **Not known** until the history is fetched again (Settings › This site › Leads & tools › Search Console & Bing, with 3 or 16 months). Choose **Rarely clicked** or **Positions 8-20** to see one rule; click a query for its detail.

The exact numbers are behind the **?** next to the heading.

When the page's dates are known (Settings › Sites › Page dates, see [The page's own dates](crawl-health.md#the-pages-own-dates)), the query's drawer shows the page's **published** and **last updated** dates under Average position, and its position chart marks each update of the page: hover a mark for the date and where it comes from. Without them, your sitemap's change dates are marked.

## A page's Google figures in its drawer

On [Traffic > Pages](#traffic/pages), select a page: its drawer has a **Google Search** section with Search Console's clicks, impressions, CTR and average position for that page, each against the same number of days before, a chart with a legend (bars: impressions, left axis; line: average position, right axis, 1 at the top; ◆ the page's updates), and the same parts as the page's drawer on Traffic › Search (below): its searches (click one for its drawer), section links, other addresses, before and after each update and Google's view of the page, and its countries.

- **It follows the period you picked.** Today, Yesterday, 7, 30 or 90 days, or your own dates: the section shows Google's days for that period, and its searches and countries are for the same days. Google has no figures for today and is two or three days late, so when the period ends after Google's newest day the section shows Google's newest days of the same length and says so ("Google has no figures after 29 Nov yet... Shown: its newest 7 days"). Google's days are Pacific Time.
- **A day not known is not 0.** On a day the page was below the list of pages Skald stored for that day, its figures are not known. The chart draws such a day as a hatched strip, the position line joins the known days with a thin dashed line, and the figures above say over how many days they are ("Over 13 of 28 days"). Skald now keeps every page Google gives each day; days synced before that kept the 300 most-clicked pages, so a small page can have such days among them.
- **How much its tables cover.** Under its searches and its countries a line says how much of the page they add up to ("These searches add up to 264 of the page's 2,075 impressions (13%)"). The rest are searches Google does not name (rare or personal ones), or pairs past the 500 search and page pairs (1,000 page and country pairs) Skald keeps each day.
- **One page, several addresses.** The drawer adds every address of the page together (http and https, www and none). When Google gave it under more than one, the drawer lists them; Traffic › Search lists each address as its own row, so its row for one address can be smaller.
- **The filter.** Search Console's per-page figures are kept for every country and device together, so the Country, Source and Device filter is not applied to them; the section says so. With a country picked, "Its countries" shows that country alone.
- Not connected yet? The section says so and links to Settings.

## Drill down: a page, its searches, and back

Click a page or a search on Traffic › Search to open its drawer. Each drawer leads to the next, both ways, like an analyst's drill-down:

- **page → its searches → one search → the pages Google showed for it → ...**
- **search → its pages → one page → that page's other searches → ...**

Every step is in the page's address (`sq=`), so **Back** walks back through the steps, closing the drawer leaves them all, and a link opens the same drawer. Every address has its copy and open icons; every search its copy icon.

**A page's drawer**, most useful first:

1. **Its top searches over time**: the positions of its 5 most shown searches, one line each, with the page's updates marked.
2. **Its searches**: every search Google named for this page, with clicks, impressions, CTR and position; click one for its drawer. Google names the search for only some of the clicks (it leaves rare and personal searches out); the line says how many.
3. **Section links Google showed**: see [Section links](search.md#section-links).
4. **Also shown for these searches**: see [Other addresses](search.md#other-addresses).
5. **Did my edits help?**: see [Did my edits help?](search.md#did-my-edits-help).
6. **After the click** (Skald's own count): the people who came from Google search and landed on the page, beside Search Console's clicks, and a link to what they did next (their visits, time on page, where they went). Form events count only real forms from 2.60.0 (28 Nov 2026) on.
7. **Google's view of the page**: its index status from URL Inspection (see below), Google's canonical against the page's own, and Googlebot's latest fetch from your server's log.
8. **Check the published date**: a warning when the date the page gives is more than 90 days from the first day Google showed it, or from the first day Skald saw it in your log. A date copied from an older page, or a page moved to a new address, often does this.

**A search's drawer**: its figures and position over time (clicks as bars under the line), every page Google showed for it with each one's share, **which page Google preferred over time** (one line per page, and the days Google switched from one page to another: two of your pages taking turns for one search, or a moved page handing over to its new address), and its likely-automated mark with the reason. Search Console gives country and device for one search only when asked for each search; Skald does not ask yet, so they are not in this drawer.

## Section links

Google sometimes shows a link to a part of a page (its address with `#section`) under the result, or alone. On both Traffic › Search and Traffic › Pages these are added to the page's own figures; its drawer lists them, so you can see which parts Google likes to point at. Google counts each address it shows: a result that shows the page and a section link of it counts as two impressions. Clicks are not doubled, since a click opens one address.

## Other addresses

Google can split one page's figures across several of your addresses. The drawer looks at the page's 50 most shown searches and lists the other addresses Google showed for them:

- a **language copy**: the same path under a language folder, such as `/en-us/...`;
- the **same page name in another folder**: often an old address that now redirects;
- **another of your pages** showing for the same searches.

Each has its figures for those searches and its own page figures. **Add them together** adds the page's figures and those of its language copies and same-name addresses.

## Did my edits help?

For each update of the page in the period (the page's own modified dates when Skald reads them, else your sitemap's change dates, the same marks as on the charts): Google's clicks, impressions and position over the **7 days before** the update day against the **7 days after** it. The update day itself is in neither. Days Google has not given yet are said ("3 of 7 days so far"), and provisional days are marked; they are never mixed into "after" silently. Another update inside the 14 days is said too. Google's days are Pacific Time, the update days the site's own.

## Likely automated searches

A search is marked **Likely automated** over the last 90 days, by three rules, from Search Console's stored rows only:

| Rule | A search is marked when |
|---|---|
| **Written with search operators** | It uses one of Google's search operators (`site:`, `-site:`, `inurl:`, `allinurl:`, `intitle:`, `allintitle:`, `intext:`, `allintext:`, `inanchor:`, `filetype:`, `ext:`, `related:`, and `before:` or `after:` with a date, written with no space after the colon) or two quoted phrases joined by "or", whatever its figures. People looking for your site do not search like that: it is an SEO check, a brand-monitoring tool or a scraper. Its words alone decide, so it is marked on any day Skald holds and wherever it is listed, even in a page's searches. A long one is shortened in the tables; point at it for the whole text. |
| **Shown in bursts, almost never clicked** | Its average position is 20 or better; its clicks are under half of what a deliberately low floor of people's click rate at that position expects (0.3% at positions 1 to 3, 0.15% to 6, 0.06% to 10, 0.015% to 20: well under the usual rates), with that floor expecting 5 clicks or more; and half or more of its showings came on its busiest tenth of the days (at least 3 days). |
| **Long and never clicked** | It has 9 words or more, was shown 20 times or more, and was never clicked: the phrasing of an AI agent's or a tool's search. |

A search people make every day and click elsewhere (another brand's name, say) is not bursty, so it is not marked. The mark is a hint, never a certainty: the word is "likely", and Google gives no way to know who searched.

- Every figure keeps them. **People only** is a second figure: the CTR under the tiles, and Positions' **People only** view and chart.
- On a day a marked search was below Google's top 500, it is in "(all others)" and cannot be taken out, so people only can still hold a little of it; the line says on how many days.
- Google does not give a country per search, so an odd country mix is not one of the rules.

## New and lost queries

**New**: a query that showed your site in the period and on no day of the same number of days before it: people started finding you with it. **Lost**: a query that showed your site in the earlier days and not since. Pick **New** or **Lost**. The section says this above the list, with its own days.

- **Whole days only.** Both stretches end at the newest **final** day, so the provisional days are left out, and every day of both must be in the history. When they are not, the section says which day it needs and where the history starts.
- **16 months** has no "before": Search Console keeps 16 months, so there is nothing to compare it with.
- **Its days differ from the figures above.** Because it ends at the newest final day, its period ends two or three days before the figures at the top of the tab, and the section says so.
- Google gives each day's top queries (Skald keeps 500 a day) and leaves rare and personal queries out. A query just below that line can look new or lost when it only moved across it; the section says on how many days that line was reached.

## Chart markers

A dashed line with a ◆ on a day chart marks something that happened that day: a release of your site, a Skald update, a change to the counting rules, a recount of past days. A line under the chart says so; point at the day to see what it was, for example *History recounted: Skald recounted 14 past days from the logs*. Settings can hide the markers.

## Position tracking

The average position of each query and page over the period: one point a day for 7 and 28 days, a week for 3 months, 30 days for 16 months. Pick **Queries** or **Pages**; **Move** compares the first point with the latest (up is better). Click a row for its chart: the position line with the **clicks as bars** under it, so a fall that cost visits stands apart from one that did not. A page's drawer also draws its 5 most shown searches; a search's drawer, its pages.

- **Is the site moving up?** The chart on top counts, for each day (week, month), how many searches sat in the **top 3**, in **4 to 10**, **11 to 20** and **past 20**. It counts every search with a row that day, not only the tracked ones. The line under it compares the first final day with the last.
- **Biggest drops and climbs.** **Trend** compares the average of the first 3 **final** points with the last 3, never a provisional day. A row is flagged **Drop** or **Climb** when it moved 3 places or more, and by a quarter or more of its position (so 40 to 43 is not flagged, 2.6 to 5.9 is). The 5 biggest of each are listed above the table; filter the table by **Trend** for all of them. With fewer than 6 final points (7 days, mostly) nothing is flagged.
- **Compare.** Tick up to 5 rows to draw their positions on one chart, each with its own colour and dash; a single page shows its updates. The choice is in the address.
- **People only.** Show **All searches**, **People only** (the likely-automated ones left out, the chart too) or only the **Likely automated** ones.
- **Search all.** The table holds the 100 queries and the 100 pages shown most; its search box looks through those. **Search all** looks through every query or page of the period.
- **Google's position is an average.** It is the site's best place in each result shown, added up and divided by the times it was shown (weighted by impressions). It is not a rank you can check by searching: it differs by place, device and person.
- **Gaps.** A point where the query or page had no row that day is empty, never 0.
- **The newest points are provisional.** Google may still change them. In the charts they are hollow and dashed, and hatched on the top chart.

## Is each page in Google? (index status)

After each good sync, Skald asks Search Console's **URL Inspection** about a few of your pages: the pages Google showed in the last 28 days, then the pages people read that Googlebot fetched. Pages never asked come first, then the ones asked longest ago; a page is asked at most once in 20 hours. When Google shows a link to one part of a page (an address ending in `#` and a section name), Skald asks about the page itself, once: Google never knows a section's address on its own. Skald keeps Google's answer as Google gives it:

- **Indexed**, **crawled but not indexed**, **discovered but not indexed**, **not seen by Google yet**, or **excluded**, with Google's own words for the reason (for example "Excluded by 'noindex' tag").
- **Last crawl**: Google's own time of its last visit.
- **Google's canonical**: the address Google treats as the original, and whether it is the page's own.

Restricted access in Search Console is enough for this. Google takes a few seconds per page, so Skald asks four at once and keeps the answers as they arrive: 200 pages take about 5 minutes. At most 200 pages a day are asked (Google allows 2,000 a day per property). An install admin can change that with `search_console.inspect_per_day` in the config; 0 turns it off. Each day's answer is kept for 16 months, so you can see when a page went in or out of the index. If Google refuses (the robot has no access, the day's quota is used up), the sync still works and the status says why.

You read it through the AI agent connection (MCP): the `search_performance` tool, below.

## For AI agents: search_performance

An AI agent connected to Skald (Settings › API & MCP) can ask the **search_performance** tool for Search Console's figures: clicks, impressions, CTR and position for each day, for the whole site or one page, with that page's top 10 queries, its top 10 countries and its index status. Without a page it gives the site's days, top pages, top queries and countries, and how many inspected pages are indexed. The figures are Google's own, labelled so, never added to Skald's visits. A day Skald has not stored is named. A page with no row on a day is 0 only when that day's page table is complete; otherwise it is "not known". `your_tools` also names Search Console's state: answering, last try failed, stopped answering (with the reason and what to do) or never answered.

## How fresh it is

- Skald syncs **every 6 hours** by itself. **Sync now** asks for a sync at once (admins, at most once in 10 minutes).
- Google's figures arrive **2 to 3 days late**. The newest days can still change: they are marked **provisional**, and each sync fetches the last 4 days again until Google says they are final.
- Google's days are **Pacific Time**. Skald keeps them as Google gives them.
- The status line says **Last synced 13:40 · next ~19:40**, the days stored, and any error.

## When something goes wrong

If a sync fails, the Search tab and Settings › This site › Leads & tools › Search Console & Bing say why, in plain words, and what to do. The most common cause: someone removed the robot from Search Console. Add it back (step 1 above); the next sync clears the error.

One failed try is often nothing: Google's quota, a slow answer. Skald tries again every 6 hours, and Settings shows **Last try failed**.

### When a sync stops

A sync that worked before counts as **stopped** when every try since its last good sync failed, for a whole day (24 hours) or 4 tries in a row (a day of the 6-hourly syncs). A site that is not connected is never "stopped"; one that never synced once is a connection to fix, not a stop. Then Skald says so in three places:

- **Overview › Insights** gets a to-do: which engine stopped, since when, Google's or Bing's own reason in one line, and what to do. Its one button opens the settings. It goes away by itself after the next good sync.
- **Settings › Leads & tools › Search Console & Bing** shows **Stopped**, since when, the reason and what to do. The **?** beside it has Google's or Bing's full answer and the rule.
- **One mail** goes to the site's mail recipients when it stops, and **one** when it works again. Never one per try.

What to do depends on the reason:

| Google or Bing says | What to do |
|---|---|
| the project was deleted, or the Search Console API is turned off | Check the Google Cloud project behind Skald's robot key: restore it, and turn the Search Console API back on. Or upload a new key. |
| the robot has no access to the property | In Search Console › Settings › Users and permissions, add the robot's email back with Restricted access. |
| the key was refused | Upload a new service-account key (Google) or check the API key (Bing). |
| anything else | Press **Sync now**; reconnect if it still fails. |

The figures already synced stay on the Search tab. After the next good sync, Skald fetches the days it missed.

A sync that never worked sends **one mail** at its first failure: the connection itself needs a look.

## Why Google's clicks and Skald's visits differ

The **Cross-check** panel puts Search Console's clicks beside Skald's visits from Google search, by day and by landing page. They never match exactly, and Skald never forces them to:

- A click is not a visit. Two clicks by one person can be one visit. A click closed before the page drew is no visit in Skald.
- Some browsers and apps send no referrer. Skald counts those visits as Direct, not Google.
- Google's days are Pacific Time; yours may not be. One day differs more than a week.
- Search Console here is web results only. Ad clicks are in neither side.

What matters is the ratio over time. When it moves sharply, the panel says so: that is usually a tracking break, such as a page that stopped loading or a redirect that drops the referrer.

## How Skald checks these figures

These figures are Google's and Bing's, not Skald's count, so Skald cannot recount them from the log. Instead, every day it adds up every stored table again by a separate road, checks the tables against the day's total, and asks Google again for one day's total. It also works the opportunities, the new and lost queries, the positions and the earlier days the figures are set against out again by that separate road, and compares them with what the tab shows, and does the same for each page's figures and the index status counts that search_performance gives. If they disagree, the tab says so. Skald's own side of the cross-check (visits from search) is counted twice, like every Skald figure.
