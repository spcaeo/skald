// Keyboard: "/" to search, "g" then a letter to switch tabs, "?" for the
// list, Ctrl or Cmd + K for the command palette. And the "What's new" note.
// Keys are ignored while typing in a field, so they never eat a letter.

import { h } from "./ui.js";
import * as S from "./state.js";
import { store, savedViews } from "./extras.js";
import { toolName } from "./build.js";
import GUIDES from "./help-index.js";
import { openDrawer } from "./drawer.js";
import { find, score, targetOf, personLike } from "./finder.js";

// The letters stay what they were before the five sections (2.7.0), each on the tab that
// holds its old page now; "," opens Settings.
export const GO = {
  o: "overview/summary", i: "overview/insights", l: "live", c: "compare",  // routes.js: the global Live and Compare modes
  v: "traffic/visitors", s: "traffic/sources", p: "traffic/pages", d: "traffic/places", t: "traffic/time",
  e: "sales/leads", x: "sales/bookings", f: "sales/funnels", n: "sales/events",
  b: "ai/assistants",
  y: "threats/exposed",
  h: "site/health", a: "site/alerts", r: "site/requests", k: "site/notfound", w: "site/speed", q: "site/quality",
  u: "settings/internal", ",": "settings",
};
const tabName = (k) => S.nameOf(k);
const keyOf = (tab) => Object.keys(GO).find((x) => GO[x] === tab);

// What this release added, shown once in the rail until opened. Newest first;
// a third value names the Help guide (docs/help) the line links to.
const NEW = {
  id: "2026-12-22-2.67.0",
  items: [
    ["Fixes judged on the last 7 days", "Overview › Insights checks a fix on its last 7 whole days, so an address that works again leaves \"Fixes that failed\"; each one still failing shows its last day.", "what-to-fix"],
    ["An outage is one line", "when the whole site was down for some minutes, Insights shows the time and how many errors, not every address it hit.", "what-to-fix"],
    ["Lost pages, many at once", "on Site › Not found, tick addresses and Mark fixed together, or Ignore the ones that will never be pages; Ignored has Put back.", "what-to-fix"],
    ["One loading mark", "a ring around Skald's quill shows while something loads, in place of the loading texts."],
    ["Your tools, a page each", "Overview › Your tools shows one tool's figures on its own page: Clarity day by day, each report in pages of 50 with a search, headers that stay in view, and rows from other addresses kept apart.", "your-tools"],
    ["Your tools card comes at once", "Overview's \"From your tools\" card is drawn with the rest of the page, and a period click no longer fetches it again.", "your-tools"],
    ["A world map of your sites", "All sites › Countries opens on a world map shaded by visitors; By country shows 20 countries a page, with a search by code or name.", "organisations"],
    ["Tables fit smaller windows", "page addresses wrap at / ? & = instead of letter by letter, and the hammering list names each address once with how many user agents it used.", "security"],
    ["One overview of every site", "All sites (site menu) and Settings › Organisation › Overview show Countries, Tokens & assistants and Set-up across the sites you can see.", "organisations"],
    ["Each site's own tokens", "a site's AI assistants page lists only that site's tokens; the whole organisation's are apart, and you can revoke only a token whose sites are all yours.", "connections"],
    ["All sites follows your theme", "the All sites page uses the Light, Dark or System theme picked in the dashboard, with its own theme button and Sign out.", "sign-in-and-team"],
    ["Long addresses fit", "a tool's figures and a page's Clarity days wrap or cut long addresses instead of drawing them over the numbers; every Settings page has one width.", "getting-started"],
    ["Dashboards open faster", "a site's dashboard no longer downloads every stored visit: each day's visits come in their own file, only for the period you look at, and the files load together.", "getting-started"],
    ["One form, one lead", "a form seen by the script tag and by your server (or a booking tool) within 2 minutes is one lead; marketing forms you name in Leads & tools are listed, never counted.", "leads-and-conversions"],
    ["Leads arriving", "set-up is finished only once a real lead has reached Skald, and the lead dialog starts on the way that fits your site.", "getting-started"],
    ["Why a tool stopped", "Leads & tools shows each tool's own reason and fix, and a stopped Search Console history download can be resumed.", "getting-started"],
    ["Who asked for a missing address", "Site › Not found has a Who asked button on each address: every 404 with its time, browser or bot, the rule that counted it and where it came from.", "crawl-health"],
    ["Your own internal addresses", "an organisation's owners and admins add, pause and delete internal addresses for their organisation's sites, without an install admin.", "internal-traffic"],
    ["Each dashed line named", "with Compare on, Overview's day chart names each dashed line in its own colour: visitors and pages read for the compared period.", "getting-started"],
    ["Log posts keep coming in under load", "a burst of shipped log lines no longer fails with \"too many open files\" during the live count and the daily run.", "getting-started"],
    ["A drawer's figure equals its row", "a page, country, source or assistant opens on its figure, the same number as its row; with Traffic's filter on it counts only the matching visits, and a part that can't be split says so.", "getting-started"],
    ["Not counted yet is never 0", "Yesterday before its day is stored says so, in the drawer and on the filter's chips, instead of showing 0.", "getting-started"],
    ["A page's Google figures follow the period", "the drawer's Google Search part shows Google's days for the period you picked, draws a day not known as such, and has a legend and round axes.", "search"],
    ["Search operators marked", "a search written with site:, inurl:, filetype: and the like is marked Likely automated wherever it is listed.", "search"],
    ["More countries, one searchable list", "the filter's More countries opens one list you can type in, instead of a wall of chips.", "getting-started"],
    ["Faster live count", "the live count runs about three times faster, and Today never shows yesterday after midnight.", "real-time"],
    ["Microsoft Clarity, optional", "connect Clarity under Leads & tools: its sessions, users and clicks on Overview's From your tools, and each page's last 14 days in the page's drawer and story, with links to its heatmaps and recordings.", "your-tools"],
    ["Search drawers drill down", "a page's drawer lists its searches, section links, other addresses, before and after each update and Google's view of it; a search's drawer lists every page Google showed and which one it preferred.", "search"],
    ["Is the site moving up?", "Positions opens with how many searches sit in the top 3, 4 to 10, 11 to 20 and past 20, flags the biggest drops and climbs, and compares up to 5 rows on one chart.", "search"],
    ["Likely-automated searches marked", "searches shown in bursts and almost never clicked are marked Likely automated, and the CTR tile gives a figure for people only.", "search"],
    ["Index status fixed for section links", "an indexed page no longer reads \"not seen by Google yet\" because of its #section links.", "search"],
    ["Find a page by address or title", "the table search finds a page by its full address as copied from the browser, and Pages by its title too, shown under the path when Page dates is on.", "getting-started"],
    ["Hidden referral", "a click from a site that hid its address is split out of Direct when the log records the browser's Sec-Fetch-Site header.", "where-visitors-come-from"],
    ["Forms counted honestly", "Form started and Form sent count real forms only, not a pop-up's close button, pickers or quizzes; Events says Form sent counts presses, and shows forms received from your hooks beside it.", "tracking-script"],
    ["Fewer false exposures", "images, stylesheets, scripts, WordPress's own cron and a home page under another name are no possible exposure; an owner or admin can mark a checked one Not a problem.", "security"],
    ["Claude's fetches verified", "Claude-User fetches from Anthropic's published outbound addresses count as Claude again, not as a fake.", "ai-and-bots"],
    ["Gemini's live fetch named", "a bare \"Google\" agent from Google's fetch proxy is a named bot, Google fetch proxy (Gemini, Sheets, Apps Script), checked by reverse DNS.", "ai-and-bots"],
    ["RiverBot named", "River's crawler counts with the AI crawlers that collect for training, checked against River's published list.", "ai-and-bots"],
    ["Google AI Mode, said plainly", "Help says what Skald and Google Analytics can and cannot tell apart about AI Mode clicks.", "faq"],
    ["One filter for four Traffic tabs", "Visitors, Sources, Pages and Places & devices share one Country, Source and Device bar: pick the USA and all four show only visits from the USA.", "getting-started"],
    ["Search: up or down, and why", "each Search figure shows its change against the days before; each opportunity says why it is listed; New and lost say what they mean.", "search"],
    ["Why the Retention curve moves", "a line under the curve reads each step, and tells a real change apart from fewer weeks of visitors being counted.", "retention"],
    ["When to release", "Traffic › Time shows the busiest and quietest hours and the busiest day of the week, and says when one unusual day makes them.", "getting-started"],
    ["Every event on Events", "Events shows every event your site sends, forms and booking tools included, with what each means; what is not set up is one line.", "funnels-and-goals"],
    ["Each page's own dates", "with Page dates on, a page shows the dates it says it was published and updated, every update kept, and its Google figures in the drawer.", "crawl-health"],
    ["Yesterday next to Today", "Yesterday is a button beside Today, and shows yesterday from soon after midnight.", "getting-started"],
    ["Agent files", "Traffic › Agent files shows who reads the files a site made for AI: Markdown copies, OKF bundles, llms.txt, agent cards, robots.txt and sitemaps, by AI, search engines, other bots and people.", "ai-and-bots"],
    ["NeetoCal bookings", "NeetoCal joins Calendly and Cal.com under Leads & tools: its webhook brings each booking, move and cancellation, joined to the visitor's pages.", "demo-bookings"],
    ["Security alerts stay open overnight", "an exposure seen yesterday no longer closes at midnight and comes back after the morning run, so the 01:00 summary lists it.", "security"],
    ["Set-up steps name your site as added", "a site added as www.example.com is no longer told to route www.www.example.com; every step uses the name as added.", "connections"],
    ["\"Visits count as people\" fixed", "the set-up step reads the file paths saved under Settings › Data, so it turns done on sites that are not Next.js.", "getting-started"],
    ["Google Analytics on Today", "Overview › Today shows Google Analytics' own figures too, with new users, engagement, average session and key events, each against its 28 days before; All figures opens every table.", "your-tools"],
    ["AI training in pages", "AI collecting for training counts pages, with robots.txt, sitemaps, images, styles and scripts as files beside them; All AI activity lists pages only.", "ai-and-bots"],
    ["AI card split by why it came", "Overview's AI and crawlers now has two lists, AI reading for someone and AI collecting for training, as AI & bots names them.", "real-time"],
    ["A compact requests chart", "Requests per minute on Overview is drawn for its width again, in Right now's blue, with the busiest minute beside its title.", "real-time"],
    ["Fewer days held back by mistake", "a missing picture in a site's own asset folder no longer holds back the day, and a held-back day no longer sends a failure mail that says the run crashed.", "getting-started"],
    ["Worker bursts no longer lost", "a Cloudflare Worker's burst of posts is no longer refused in front of Skald; Data quality shows any posts refused at the log endpoint, and a day with lost records is worth a look.", "connections"],
    ["Logs with a CDN's addresses", "when a site's log holds Cloudflare's addresses instead of the visitors', Data quality says so with the fix; real crawlers are no longer called impostors and the block list never lists Cloudflare.", "connections"],
    ["Fewer scanners and checkers as people", "scanners hunting Next.js server actions and checkers asking for a page's images with HEAD count as bots, not people.", "ai-and-bots"],
    ["\"No such page\" for a mistyped link", "a typed or old link opens the page it names, its section's first tab, or says No such page, never another screen.", "getting-started"],
    ["Each browser-seen step's time", "the visitor drawer shows the time under every step seen only in the browser, and First seen no longer comes after First came from.", "getting-started"],
    ["Saves work on a brand-new site", "a site before its first dashboard build saves your settings like any other; a page left open after a new sign-in tries once more before saying it is out of date.", "settings-and-retention"],
    ["One invite for several new sites", "a person you name on several new sites' set-ups gets one invite for all of them, and every link works; People shows which sites each member sees, with Change.", "sign-in-and-team"],
    ["Google visitors keep their own country", "a visitor from Google Search joined through Chrome's prefetch proxy shows in their own country, also on a site whose log carries none.", "ai-and-bots"],
    ["Add a site says why, at once", "when an address can't be added, the first step says why and what to do while you type: one of your sites, removed (an owner gets Restore there), another organisation's, set up in the server's config, or held after a delete.", "connections"],
    ["Invited to some sites: you land on one", "a person invited to only some sites of an organisation opens one of them after joining; a site you may not open shows \"You don't have access to this site\" with a link to yours.", "sign-in-and-team"],
    ["Google visitors on Android counted", "a visit from Google Search that Chrome fetched through its prefetch proxy counts as a visitor again, not as a bot; from today on.", "ai-and-bots"],
    ["Recorded journeys in the drawer again", "an owner or admin opening a visit sees its Recorded journeys again (or the note that none is linked); since 2.49.0 the section was left out.", "recorded-journeys"],
    ["A new Back trail from the menu", "a section or page picked in the left menu starts a new trail, so \"Back to\" never points at an unrelated screen from before; links inside a page keep it.", "getting-started"],
    ["\"(all others)\" stays last", "the row that adds up what a day's list cut off stays the last row of every table, whatever the sort.", "search"],
    ["AI answers in plainer words", "an empty \"From an answer to a lead\" says it starts from Skald's own sample of answers, and the New profile form opens only when you ask for it.", "ai-answers"],
    ["How fresh Right now is", "\"Updated 4 min ago · counted every few minutes\": Refresh now counts this site at once.", "real-time"],
    ["Why Leads & sales opens on 7 days", "a short note says so while the 7 days are the section's own default; other sections open on Today.", "leads-and-conversions"],
    ["Every read in the weekly mail's Top pages", "the weekly mail lists each page by all its reads, not only the days it made the top 50; What changed says which window each line covers, and the empty uptime row is gone.", "settings-and-retention"],
    ["Find a site in the switcher", "the site switcher scrolls inside the window however many sites you have; with seven or more, type in Find a site to narrow it by site or organisation name.", "getting-started"],
    ["Long page addresses kept whole", "an address longer than 70 characters is no longer cut short: it is one row of its own and Open goes to the real page; older days say \"may be cut short\".", "where-visitors-come-from"],
    ["A short daily summary mail", "four counts, Act now one line each (New or Still open, one link) and an overview per site whose figures open their lists: no long lists, no raw addresses.", "security"],
    ["Pages loaded ahead are no moves back", "a page Chrome loads while the pointer rests on a link no longer shows as a visit going back and forth; the drawer says \"opened together\" instead of \"under 1 s\".", "getting-started"],
    ["One visit past midnight", "a visit still going at midnight shows as one visit in the visitor drawer, with its own source, tagged \"continued past midnight\".", "where-visitors-come-from"],
    ["A strange referrer can't stop a count", "a scanner's referrer like {[RootURL]}/admin no longer crashes the live count or the daily run; it counts as no source.", "where-visitors-come-from"],
    ["Leads & sales in four tabs", "Leads, Summary (with where they came from), Revenue and Funnels; Calendar bookings is Leads › What: Demos, Find a person the search box. Old links still work.", "leads-and-conversions"],
    ["One period on every Leads & sales tab", "7, 30 and 90 days include today so far on every tab, and Leads counts only leads, so the same click shows the same count.", "leads-and-conversions"],
    ["Ask your AI how people reach a page", "the MCP's page_journeys: how visits arrived, where they went next and who they were, for the pages you name.", "mcp"],
    ["Which page a demo was booked on", "the MCP's conversions by page and by path, tied to the visit by proven links only.", "mcp"],
    ["Newest first everywhere", "every list ordered by time shows the newest on top, and a list cut to a limit keeps the newest.", "getting-started"],
    ["Search Console stopped? Skald says so", "a to-do, a status in Settings and one mail when a Google or Bing sync stops, and one when it is back.", "search"],
    ["Returned from payment", "a visit back from Stripe Checkout or PayPal is never a new source; the lead keeps where it came from.", "where-visitors-come-from"],
    ["Right now never steps back", "a visitor you just saw no longer vanishes: a count that started earlier never replaces a newer one, on the page or on the server.", "getting-started"],
    ["Index status, faster", "Skald asks Google about four pages at once and keeps each answer as it arrives: 200 pages take about 5 minutes instead of 20.", "search"],
    ["Latest crawl", "a page’s story shows when Googlebot and Bingbot last fetched it, and the status they got: has Google seen the page since it changed?", "getting-started"],
    ["Time on page", "a page’s story gives its time on page per day, counted from your log (the median, and how many views it was measured on).", "getting-started"],
    ["Search Console for AI agents", "an agent connected over MCP gets Search Console’s clicks, impressions and position per page and day, the page’s queries and countries, and whether Google has it indexed.", "search"],
    ["Right now, on Overview", "who is on the site now, the page each person is on, New, Returning, Lead or Customer, and how long they have been here; Real time is now part of Overview.", "real-time"],
    ["Refresh now", "counts this site again at once (about 20 seconds), and Updated 40 s ago says how old the count is.", "real-time"],
    ["A lead’s profile", "a lead’s drawer shows who they are, everything they did and every visit in order, proven or likely (owners and admins); a visit that sent a lead shows a Lead or Customer pill.", "leads-and-conversions"],
    ["New version at once", "right after an upgrade, every dashboard page shows the new version at once, instead of the old screens for up to 2 minutes.", "getting-started"],
    ["A lead’s own visits", "Find a person lists a lead’s visits in order: where they first came from, every page, what each visit sent, and whether it is proven or likely theirs (owners and admins).", "leads-and-conversions"],
    ["Funnels count your leads", "on a site whose leads come from its own server, a funnel’s lead steps count them (each lead once); the default funnel has no pricing step; /sign-up counts as a form page.", "funnels-and-goals"],
    ["Sales on Summary", "Leads & sales › Summary shows the period’s sales and each action’s sales and value; columns a site never fills are left off, and a rate that mixes server and page counts says not comparable.", "leads-and-conversions"],
    ["A failed fix, plainly", "an opened failed fix lists only the real pages still not found, each with the page to send it to; addresses only bots ask for sit in one line and no longer fail it.", "what-to-fix"],
    ["Cards stay short", "an Insights card shows only what is wrong, why and what to do; the AI assistant's note and a check's answer sit behind Open.", "what-to-fix"],
    ["Insights: only what needs fixing", "one short card per problem: what is wrong, why it matters and what to do, with Fix this and Open; fixes still being checked sit behind one small link.", "what-to-fix"],
    ["A failed fix says Failed", "a fix that passed Check again but still fails in the log (visitors still get \"not found\") shows Failed, with the addresses still failing.", "what-to-fix"],
    ["Skald's own addresses are not lost pages", "the beacon and page script addresses no longer show up as old pages people asked for.", "what-to-fix"],
    ["Crawlers in a real browser", "a browser from a crawler's own published addresses counts as that crawler, and a cloud browser reading 20 pages at 10 s a page or faster counts as a bot.", "ai-and-bots"],
    ["Quieter Mondays", "a weekly mail that cannot go out (a week not complete) skips itself; the morning run goes on.", "client-reports"],
    ["Security days add up", "two equal rows in the security list no longer hold back a day.", "security"],
  ],
  // The earlier releases' notes, folded under the new ones.
  earlier: [
    // 2.45.1 to 2.45.7
    ["Events kept on a held-back day", "scrolls, form starts and clicks are stored even on a day whose log figures are held back, and an older day's events can be checked.", "tracking-script"],
    ["No 404 after an upgrade", "a dashboard keeps its pages through an upgrade; a site not ready yet says it is being prepared and opens by itself.", "docker-first-install"],
    ["Your own errors, fixed", "a day where your own server or monitor got a server error adds up again (2.45.4 could hold it back).", "what-to-fix"],
    ["To-dos people met first", "Insights lists what people met (pages they asked for, server errors they got, a page they leave) before what only bots met; a server-errors to-do no person met says Bots only.", "what-to-fix"],
    ["Your own errors are not the site's", "server errors your own server or monitor causes (a deploy check, say) no longer count in the Fix the server errors to-do.", "what-to-fix"],
    ["Booking journeys", "a Calendly or Cal.com booking that carries only the visitor ID gets its source and landing page from that visitor's pages, and its drawer shows each page before it booked.", "demo-bookings"],
    ["Quieter morning checks", "held webhook deliveries on a keep-everything site, and Search Console's last 3 days, no longer make the morning run report \"failed\".", "connections"],
    ["A refused POST is not a form", "a POST your site turned away (301, 404, 405...), as scanners send all day, no longer marks a visit \"sent a form\".", "settings-and-retention"],
    ["\"Sent a form\" means a form", "a POST your page's own script sends by itself (an event beacon) is no longer counted as a form; Settings › Data › What counts › Not forms lists them.", "settings-and-retention"],
    // 2.45.0
    ["Leads filled from their visits", "a lead with a visitor ID gets its first and last touch from that browser's page views, marked filled by Skald.", "leads-and-conversions"],
    ["Ad click IDs, if you want them", "keep a lead's gclid, fbclid and others; off by default, shown only to people who may see names.", "settings-and-retention"],
    // 2.44.1
    ["A webhook key that does not match loses nothing", "refused deliveries are held, and saving the right key takes them in with their own times.", "webhooks"],
    ["Each tool's own word, and the saved state stays", "Calendly's \"signing key\"; one question on how its webhook was made; \"Signing key saved … by …\" with Replace.", "webhooks"],
    ["An honest Test", "Test Skald's address checks Skald's side only; the last real delivery shows beside it, and Connected waits for a real one.", "troubleshooting-connections"],
    // 2.44.0
    ["Set-up shows when it worked", "every connect step checks by itself, with a Test button beside it; a failure says in plain words what went wrong.", "connections"],
    ["Search Console connects by itself", "once Google shows Skald's robot, on the property it can see; Traffic › Search fills in as the history arrives.", "search"],
    ["Shorter set-up steps", "one status line and the next thing to do; the details and the safety list are folded.", "connections"],
    ["Lead countries", "the lead files send the visitor's address, so each lead gets its country; Skald warns when leads come without one.", "leads-from-your-backend"],
    ["Add sites with your AI agent", "a token for adding sites over MCP, within your plan's site and member limits.", "mcp"],
    ["A short welcome", "a new person's first sign-in says whose sites they see and where to start.", "getting-started"],
    // 2.43.0
    ["From your tools", "Google Analytics 4, Vercel Web Analytics, Calendly and Resend, read with your own key and shown apart, labelled with the tool's name; never added to Skald's counts.", "your-tools"],
    ["Organisations", "Settings › Organisation › Organisations: every organisation, its sites and members; limit a person to some sites; archive deletes nothing.", "organisations"],
    ["Add a site, live", "choose the organisation and the people first; live progress and Check now show it working; invites go out when the first data arrives.", "connections"],
    ["Every empty page says how to connect it", "what it needs, what Skald found on your site, and one Connect button. Leads & tools starts with your next step.", "connections"],
    ["Check again", "after a fix, re-run an Insights to-do's own check at once; a fixed one is marked Fixed.", "what-to-fix"],
    ["AI reads, not requests", "an assistant reading a page counts once, its CSS and scripts fold under the page; NotebookLM is named as reading for someone.", "ai-and-bots"],
    ["Search opportunities", "Traffic › Search: queries shown a lot but rarely clicked, new and lost queries, positions over time.", "search"],
    ["Recorded journeys", "your site can send the sessions its visitors agreed to, shown beside the log's own visits.", "recorded-journeys"],
    // 2.42.0
    ["One button, one question", "every task with a doer asks first: who will do it? Me, My developer or My AI agent. Then it shows only that path.", "getting-started"],
    ["Short screens", "each screen shows its figures and one action; notes and method sit behind a ?. Site › Alerts groups 14 cards into 3, each with Fix.", "getting-started"],
    ["Settings by task", "a menu on the left, To do first, one row per setting; every Settings page fits one screen.", "settings-and-retention"],
    ["Fewer steps", "Add a site in 2 steps; Export asks what you need; Compare with the period before is on from the start.", null],
    ["Real time fixed", "On the site now no longer misses a visit that ended in the last seconds of the 30 minutes.", "real-time"],
    // 2.41.0
    ["Opens fast", "code and data are compressed, code is cached until the next release, and the big lists load only when you open their tab. A site switch takes well under a second.", null],
    ["Fix this, with your AI agent", "every Insights to-do has one Fix this button. Choose who: your AI agent gets the full list from Skald and reports back, or you get the exact server lines.", "what-to-fix"],
    ["One line per site", "Settings › Organisation › Sites › Set up many sites with your AI agent: a separate line for each site, so ten sessions can work at once.", "connections"],
    ["Search Console by your agent", "your AI agent can make the Google key and hand it to Skald; you add one user in Search Console.", "search"],
    // 2.40.0
    ["Settings, by what you came to do", "a menu in five groups (This site, AI & API, Organisation, You, Help & docs), a page per task, and Help and Docs under every title. Old links still work.", "settings-and-retention"],
    ["MCP and the API, easy to find", "Settings › AI & API: how it works first, then one button; the token is made inside the step that needs it.", "mcp"],
    ["Pause, remove or delete a site", "each site in Settings › Organisation › Sites has a ⋯ menu: Pause (nothing deleted), Remove and Restore, Clear data, Delete all data. An archive is written first.", "settings-and-retention"],
    ["A mail before your plan is full", "hosted plans mail owners and admins at 80%, 90% and 100% of the month's requests, with a banner from 80% and a usage bar in Billing & usage.", "settings-and-retention"],
    ["Keep everything", "on internal and enterprise sites Skald deletes nothing by itself; elsewhere, names and emails on leads follow the site's own People days.", "privacy"],
    // 2.39.0
    ["Your AI agent, in every set-up job", "each Set up dialog (logs, the script tag, leads, Next.js pages, page assets, privacy, MCP) asks: your AI agent, or by hand? The agent checks first and changes only what is missing.", "connections"],
    ["Set up everything left", "one line for your AI agent for every open set-up job, at the top of a site's Set up list.", "connections"],
    ["Its findings wait for you", "the page assets and privacy settings your agent finds show with Apply; Skald changes its own settings only when you press it.", "connections"],
    ["Ask your assistant what is left", "two MCP tools: setup_left lists what is left to set up; setup_line makes the line, with a token that has Set-up lines (AI agent).", "mcp"],
    ["Fewer false alarms", "a tie at a list's \"(all others)\" cut no longer withholds a day; a quiet site no longer shows \"no page assets\".", "connections"],
    // 2.38.0
    ["Sites grouped by organisation", "in two or more organisations, the site switcher and All sites list your sites under each organisation's name; Team says whose team it is and which sites it sees.", "sign-in-and-team"],
    ["410 gone counts as handled", "Site › Not found and the to-dos no longer list an address you answer 410 on purpose; a redirect, to your site or another, counts as fixed.", "what-to-fix"],
    ["Setup continues where you stopped", "All sites' bright Setup button opens the wizard at the step you reached, in the site's own organisation, and saves there.", "sign-in-and-team"],
    ["Moving a site keeps everything working", "a site given to another organisation takes its settings, its set-up progress and the tokens made for it alone along.", "sign-in-and-team"],
    ["Visitor IDs off means none from your tools either", "a booking, form or payment tool's own field for the visitor ID is no longer kept when the site has visitor IDs off.", "privacy"],
    // 2.37.0
    ["Ask your AI assistant what to fix", "the MCP server has six new read-only tools: what changed, the to-dos, lost pages, page changes and their verdict, AI readiness and changed pages.", "mcp"],
    ["The live count is readable again", "Overview's \"visitors on the site now\" shows its number full size (since 2.35.0 it was a small dot).", "getting-started"],
    // 2.36.0 and 2.36.1
    ["One summary mail a day", "one mail per person at 01:00 with every site's open security items, to-dos and set-up problems, instead of a mail per item; Security › Alerts can still send right away, one mail per run.", "security"],
    ["Mail links open the right site", "with several sites, every mail's links opened the first site's dashboard; each now opens the site it is about.", "security"],
    ["The sitemap page is not a page", "/sitemap/ and /sitemap.html leave the page views (crawlers and checkers walk them, people do not); Settings › Sites › Not pages can count them again.", "settings-and-retention"],
    // 2.35.0
    ["What changed: is it working?", "Overview › Summary compares the period with the one before, with the exact dates, an Include today switch, five key figures with their change, the sources and landing pages that rose or fell, and whether a page needs work or more traffic.", "getting-started"],
    ["New and updated pages", "pages your sitemap says changed lately, and whether people, search and Google have found them; Traffic › Pages sorts by Rising and Falling and shows when each page changed.", "getting-started"],
    ["A to-do list", "Overview › Insights lists what to fix, with the proof and what to do; mark one done and Skald re-checks it each day: did it work?", "what-to-fix"],
    ["Did my change work?", "in a page's story, mark the day you changed the page; Skald compares the same number of days before and after (visits, leads, search, AI) and says Up, Down, No clear change or too early to tell.", "what-to-fix"],
    ["A trail, and Back", "a line over every tab shows the way you came, each step a link to that exact view; the browser's Back and Forward return there, scroll included.", "getting-started"],
    ["Lost pages", "Site › Not found: old addresses people, search engines and AI still ask for, each with the closest live page and the nginx or Apache line to copy.", "what-to-fix"],
    ["AI readiness per page", "a page's story says whether robots.txt lets each AI crawler in, what AI got back, whether the page is in the sitemap and its Markdown copy works; AI & bots › Assistants lists the pages AI can't read well.", "ai-and-bots"],
    ["Test a log before you rely on it", "Settings › Connections › Test a sample, or skald try-log: Skald reads a sample of a log, says which format it is and what it would count, and stores nothing.", "connections"],
    ["Copy any value", "an address, user agent, email, search term, crawler name or ID shows a copy icon on hover, like links do.", "getting-started"],
    ["Truer counts", "link checkers, probe sweeps and scanners using a crawler's name are bots; feeds, WordPress's API and Markdown copies are not page views; Copilot, Meta AI, DeepSeek and Grok are AI assistants; crawler address checks are on in Docker.", "ai-and-bots"],
    // 2.34.0
    ["Social networks", "Traffic › Sources › Social network: X, LinkedIn, Facebook, Instagram, Reddit, YouTube and more, one row each, every address of a network added up (t.co, x.com and twitter.com are X). A row shows how its visitors were matched and where they landed.", "where-visitors-come-from"],
    ["All your sites side by side", "All sites has a table: Search, Social, X, LinkedIn, Facebook, Instagram, Reddit, YouTube, AI and Direct for each site, today, 7, 30 or 90 days; each figure opens that site's Sources.", "where-visitors-come-from"],
    // 2.33.0
    ["Direct, likely", "Sources shows which Direct visits were likely a payment return, an in-app browser or a shared link, as an estimate; nothing leaves the Direct row.", "where-visitors-come-from"],
    ["Sale alerts", "hear about each new sale (and, if you like, each refund) by mail, Slack or webhook, with a minimum per currency. Off until you turn it on in Site › Alerts.", "settings-and-retention"],
    // 2.32.0
    ["Revenue", "Leads & sales › Revenue: which sources (AI assistants among them), pages and campaigns made money, per currency, refunds taken off, never converted.", "revenue"],
    ["New customers, renewals, lifetime value", "a renewal joins its first sale by the customer's ID; lifetime value by first source.", "revenue"],
    ["Value from any payment tool", "send value and currency with a lead, or through Zapier, Make or n8n: recipes for Polar, Dodo, Paddle, Lemon Squeezy and Gumroad.", "revenue"],
    ["Stripe amounts", "Stripe sales keep their amount and customer; renewals and refunds are read too. Add invoice_payment.paid and charge.refunded to the endpoint's events.", "webhooks"],
    ["Your own tags", "up to five tags per sale, such as plan = pro, to split revenue your way.", "revenue"],
    // 2.31.x
    ["A page about WordPress is a page", "a site's own page such as /integrations/wordpress/ counted as a WordPress probe and set off a Security alert; now only scanners' /wordpress/ and /wp/ at the start of the path do.", "security"],
    ["One line for your AI agent", "Add a site: pick Claude Code, Codex or Cursor, copy one line into it, and watch it set up the site and report back. The line holds a one-time code, never a key; set it up by hand is one click away.", "connections"],
    // 2.30.0
    ["One command connects a server", "Set up › logs: \"My own server\", with or without Docker. Copy one command to the server; the token is made for you, the log is found by itself, and the Test starts on its own.", "connections"],
    ["Send set-up to someone", "one zip by mail (or download) with every way, the keys, and a CLAUDE.md: give the folder to Claude Code and say \"Set up Skald from CLAUDE.md\".", "connections"],
    ["Leads in one file", "download one file for PHP, Node or Python and call one function; a WordPress plugin with no code; or a plain key for Zapier and form tools.", "leads-from-your-backend"],
    ["Quieter logs, truer doctor", "no error printed when a visitor leaves early; the doctor says a new site is waiting for its first lines."],
    // 2.29.0
    ["Leads kept for good", "Settings › Data retention › Leads: keep leads and the pages they read for good, and the pages of visitors who have not signed up yet up to 400 days.", "settings-and-retention"],
    ["A new site waits quietly", "the live check says a site added today has no log lines yet, instead of a mismatch."],
    // 2.28.x
    ["Visitor IDs from hooks, fixed", "a lead sent by your app now keeps its visitor ID when visitor IDs are switched on in Settings, so its visits are linked."],
    ["Leads: 7 days include today", "today so far plus the 6 days before, with the exact dates from and to, and a comparison up to the same hour.", "leads-and-conversions"],
    // 2.27.0
    ["Share the visitor ID across subdomains from Skald", "Settings › Sites › Script tag: one setting links a sign-up on app.example.com to the visits on www.example.com, with no change to the tag.", "tracking-script"],
    ["The developer's set-up page, fixed", "the link you share with your developer draws properly again and says when it ends in words."],
    // 2.26.0
    ["Page groups with their past", "save a page group in Settings › Sites and its past days are counted from the raw log, audited, with the progress shown.", "settings-and-retention"],
    ["Find a lead by its reference", "the ID your app sent (an account number) finds the person in Find a person.", "leads-and-conversions"],
    ["One sign-up, one lead", "a sign-up that also reports its payment counts once."],
    ["Plain words for a lead with no visit", "its drawer says \"No visit linked\" and the stage it reached."],
    // 2.25.0
    ["A lead's own reference", "the sender's ID (an account number, a form id) as a Reference column, searchable, with a copy button, and in every lead drawer with all its steps.", "leads-and-conversions"],
    ["Mark as test from the screen", "owners and admins mark a lead as test, or not, from any drawer that shows it; it moves to Show left out and every count updates.", "leads-and-conversions"],
    ["Logos straight away", "a site added in the dashboard gets its logo at once, not the next morning."],
    // 2.24.0
    ["The script tag just works", "the tag posts its events straight to Skald, so nothing changes on your web server; serving it from your own domain stays an option.", "script-tag"],
    ["Test tells you what is wrong", "while nothing has arrived, Test checks your page and says what blocks the tag: missing, a wrong address, a redirect, a security policy.", "script-tag"],
    // 2.23.0
    ["Leads & sales opens on 7 days", "every Leads & sales tab opens on the last 7 days; a new All time period; \"Today so far: N new leads\" when today has some; a clear message instead of an empty list.", "leads-and-conversions"],
    ["One filter row on Leads", "every filter shows as a chip with Clear all, and the count says what is applied; five filter bugs fixed (Source now narrows the count, top-bar filters apply to Leads)."],
    ["Add a site: zip with or without the token", "step 4 has \"Include the access token in the zip\" (ticked by default); without it, the installer asks for the token.", "connections"],
    ["Morning run, sturdier", "one site's failure no longer skips the other sites, and two redraws at once no longer clash."],
    // 2.22.3
    ["Faster live updates", "the live run is about twice as fast; every figure is unchanged."],
    // 2.22.2
    ["Public site check: blocked sites explained", "when a site's firewall stops the check, it says so plainly and gives the command to run the same check from your own computer; summaries read naturally.", "security"],
    // 2.22.1
    ["Public site check: tidier results", "the same finding on two hosts is one card listing both, and the check tells how many checks are left this hour and when the next is free.", "security"],
    // 2.22.0
    ["A public site check (optional)", "an install can offer a free \"Is my site exposed?\" page: what a site shows the world (PHP, WordPress, Next.js, servers, firewalls), which advisories apply, every finding with its proof. Off unless you turn it on.", "security"],
    // 2.21.1
    ["Security counts fixed", "request bursts and login hammering are now counted the same way by both counts on real, out-of-order logs; the same harmless page sent compressed and uncompressed, or a normal page answering an attack in its address, is no longer a possible exposure.", "security"],
    // 2.21.0
    ["Security", "a new section: is anything exposed, who is scanning you, attack attempts, fake browsers and a block list to paste into nginx or Cloudflare. All from your server log, every figure counted twice.", "security"],
    ["Your stack and advisories", "what serves each site (PHP, WordPress, Next.js, nginx) and whether a known flaw applies, like the October 2026 PHP and Node.js ones, with what to do.", "security"],
    ["Security alerts to your team", "owners and admins hear about a possible exposure or an advisory for their stack right away; everyone chooses on or off, now or in the daily mail.", "security"],
    ["Every view has its own link", "an open visitor, lead, request, dialog or step is in the address: copy it and the same view opens. Back closes what is open.", "getting-started"],
    ["Copy and open on every URL", "hover any page or URL for a copy button (it turns into a tick) and an open-in-a-new-tab button.", "getting-started"],
    ["Set up this site, always there", "the setup list names the site, never ticks a lead hook whose last delivery was refused, and is always in Settings > Connections.", "connections"],
    // 2.20.1
    ["Scanners never count as visitors", "an address that asks for secret or config files (.env, cloud and Terraform files, keys) is a bot for the whole day: none of its requests count as people or show live.", "ai-and-bots"],
    ["Visitor drawer", "a page seen only in the browser is a normal step again, not a tall empty box."],
    ["A site still being set up", "its address shows how far setup got and a Continue setup button, instead of a page not found.", "connections"],
    // 2.20.0
    ["Leads, in one list", "Leads & sales opens on every lead of the period: who (name and email for owners and admins), what they did, stage, source, landing page. As a list, a board, a timeline or a map.", "leads-and-conversions"],
    ["Leads & sales, simpler", "one question per tab: Leads, Summary, Sources, Calendar bookings, Funnels, Events, Find a person; one options row; help behind the (i).", "leads-and-conversions"],
    ["What visitors are doing now", "on Overview, under the map: the newest visitors and the pages they read, live, beside the pages read in the last 30 minutes; it follows a country or source drill-down.", "real-time"],
    ["Tidier pages", "every table has one toolbar row, removable filter chips and a compact empty state; the same spacing everywhere."],
    ["Setting up a Next.js site", "the log line that counts clicks inside the site is now part of setup, with why it is safe, and a new site is checked end to end.", "connections"],
    // 2.19.0
    ["Your own test leads", "a site's server can send a lead with \"test\": true, or mark leads it already sent as test: kept and listed, never counted.", "leads-from-your-backend"],
    // 2.18.1
    ["Leads on every site", "a site added in the dashboard showed no leads in Pipeline or the Leads tile, though they were stored and counted. Every site now shows them.", "leads-and-conversions"],
    // 2.18.0
    ["Next.js pages counted", "on a Next.js site, pages opened by a click inside the site count, once its log records Next.js's prefetch header: one line in nginx, shown in Set up this site.", "troubleshooting-connections"],
    ["Lead labels", "a lead can carry a label, such as sales or support; Pipeline (Tools) filters by it.", "leads-from-your-backend"],
    ["Check every lead arrived", "a signed read-only address your server can ask for the leads Skald has, to resend any it missed.", "leads-from-your-backend"],
    ["Fixes", "Pipeline opens the leads from your tools when a site has no lead database; no stray \"null\" in setup dialogs; the script tag counts a page restored from the browser's cache."],
    // 2.17.0
    ["Skald checks your site", "type a site's address in Add a site: Skald looks at it like a browser and fills in its server, platform, framework, host names and page assets, and suggests the way in.", "connections"],
    ["Release line on the site list", "the site list shows the version and release time at the bottom, like every other page."],
    // 2.16.0
    ["Connections", "Settings > Connections: send a site's visits to Skald, read your figures (API) or connect an AI assistant, each in a few guided steps with a Test.", "connections"],
    ["Add a site, step by step", "five steps from the address to \"Connected\"; close it any time and continue where you left off.", "connections"],
    ["Install kit", "a zip with the installer, a check script that says what is wrong in plain words, and the uninstaller.", "connections"],
    ["Share with your developer", "a private link with one task's steps, filled in, that ends after 7 days or when you revoke it.", "connections"],
    ["Set up this site", "each open line on Overview now has a Set up button that walks you through it.", "connections"],
    ["Troubleshooting", "the common problems and their fixes, in Help.", "troubleshooting-connections"],
    // 2.15.0
    ["Shortened addresses", "keep each visit's IP address with its last part removed: country, city and counts still work, and no exact address is kept. Settings > Data retention > People.", "privacy"],
    ["Wording for your privacy notice", "a short text to paste into your privacy page, made from what this site really keeps, with a Copy button. Settings > Data retention.", "privacy"],
    ["FAQ", "does Skald count visitors who decline or ignore the cookie banner? Yes: the answer is in Help > FAQ.", "faq"],
    // 2.14.1
    ["Crawl health", "the table fits the screen: Kind and Fetches per page start hidden; Columns shows them again.", "crawl-health"],
    ["Leads won or lost", "a lead counts once, on the day it was completed or paid; a later won or lost is shown apart and changes no count.", "leads-and-conversions"],
    ["Audit", "first touch says \"not checkable (inputs expired)\" when the 30 days behind a day are no longer kept, instead of a mismatch."],
    // 2.14.0
    ["AI answers", "what ChatGPT, Perplexity, Gemini and Claude answer to your buyers' questions: whether they name you, the pages they cite, the competitors they name. AI & bots > AI answers.", "ai-answers"],
    ["Tracking profiles", "ask from a place and in a language (New York in English, Montréal in French), daily, weekly or monthly, with 1 to 5 tries a question. Settings > AI answers.", "ai-answers"],
    ["From an answer to a lead", "a page an assistant cited, beside what its fetcher then read, the visitors it sent and the leads: four counts from their own roads.", "ai-answers"],
    ["Cost first", "each profile shows its estimated cost before it runs, and stops at its daily cap. Each assistant needs your own API key, in Settings > Integrations.", "ai-answers"],
    ["A sample", "AI answers are a sample of API answers, labelled so: a direction over weeks, not what every user sees.", "ai-answers"],
    ["Fixes", "a stray \"null\" no longer shows in a table's column filter or on Real time's map legend."],
    // 2.13.0
    ["Overview, today", "today's Summary in Live mode: visitors now, arrivals minute by minute, and each tile against yesterday at this hour.", "real-time"],
    ["Visitors", "a new Traffic > Visitors: the flow, each visit with its city and where the visitor first came from, and real new and returning figures.", "getting-started"],
    ["Visitors cards", "New and returning, and How engaged, follow your filters when every kept visit checks out against the day's own figures; otherwise they say they cover all visits.", "getting-started"],
    ["Filters", "build rules with AND, OR and groups on any field a visit carries; save them as views, rename them or copy a link.", "getting-started"],
    ["Every table", "sort any column, filter columns, choose columns, and export just what you see.", "getting-started"],
    ["Search", "Google Search Console's and Bing's own queries, pages, clicks, impressions and position, under Traffic > Search; they sync every 6 hours.", "search"],
    ["Connect search", "connect Search Console and Bing from Settings > Integrations, no shell; a cross-check puts Google's clicks beside Skald's own visits."],
    ["Client reports", "branded reports for your clients, a mail with a PDF, weekly or monthly, from verified days only. Settings > Reports.", "client-reports"],
    ["Retention", "of the visitors first seen in a week, how many came back in each week after. Traffic > Retention.", "retention"],
    ["Crawl health", "which of your sitemap's pages Google, Bing and each AI crawler fetch, which they never do, and their errors. AI & bots > Crawl health.", "crawl-health"],
    ["First touch", "where a returning visitor first came from, under each Direct visit and on Sources; one visitor drawer with an animated journey.", "where-visitors-come-from"],
    ["Cities", "each visit's city from a free city file, a Cities table on Places & devices, and city dots on the live map.", "getting-started"],
    ["Search the dashboard", "the magnifier (Ctrl K) finds pages, countries, sources, assistants and crawlers in the period, and opens them.", "getting-started"],
    ["Whole rows", "every row opens its detail, not only its name; Insights shows the five biggest first."],
    ["Countries", "shown as a flag and a three-letter code everywhere; the full name on hover and in the CSV."],
    ["Honest counts", "places that show the same figure agree; something never set up says so instead of 0; a tab with its own period says which."],
    ["Too fast to be a person", "a visit that opens 6 or more pages within 2 seconds counts as a bot; a visit says \"3 pages (2 seen in the browser)\"."],
    ["Set up this site", "a checklist for owners and admins on a new site's Overview; Settings > Mail can preview the daily and weekly mail."],
    ["Alerts", "switch alerts, their mail and each rule on or off on Site > Alerts."],
    ["Fixes", "one Leads figure in the mails, reports and Overview; drill panels follow the period; phone tables stay in the page; and more in the changelog."],
    // 2.11.0-2.12.0
    ["Visitor flow", "see how visits moved, from where they came to each page and out; on Visitors, every drill-down and Funnels.", "visitor-flow"],
    ["Internal traffic", "pause, edit or delete an address on your own-traffic list; nothing is lost, past days keep their figures."],
    ["Real time", "who is on your site now: active visitors, minute by minute, a world map, the pages being read and the AI and crawlers now. Overview > Real time.", "real-time"],
    ["Alerts in Slack", "any alert can go to Slack or another tool: add a webhook for alert.opened in Settings > Integrations.", "webhooks"],
    ["AI alerts", "the first visit from an AI answer, a page's first, visits from AI answers against the usual for that weekday, and a crawler gone silent.", "faq"],
    ["Clearer words", "a visit with no referrer and no campaign tag reads \"Direct\"; a value the log did not have reads \"Not recorded\"."],
    // 2.10.0-2.10.1
    ["Today, live", "the dashboard now opens on Today with live figures on every page; pick another period any time."],
    ["Forms", "a visit is no longer marked \"form sent\" because the script tag reported an event."],
    ["Bots", "about 60 more crawlers, AI agents and monitors recognised; phone browsers that look like bots stay people."],
    ["Returning readers", "a returning visitor whose browser has your site's files cached now counts as a reader when your pages have the script tag."],
    ["Crawler cost", "what each crawler costs your server: requests, data sent, response time, errors and re-crawls. Open one for its detail by day.", "ai-and-bots"],
    ["Client sites", "page assets and the visitor IDs switch per site in Settings > Sites; settings and site commands from the shell."],
    ["Google AI Mode", "AI Mode clicks arrive as plain google.com or with no referrer, so they cannot be told apart. If Google ever sends udm=50, a visit reads \"google.com (AI Mode)\" under Search engine.", "faq"],
    ["What they fetch", "AI fetches by what they ask for: pages, llms.txt, Markdown, robots.txt, sitemaps.", "faq"],
    ["What the AI read", "the pages an assistant fetched just before it sent a visitor, in the visit and per assistant.", "faq"],
    // 2.9.0
    ["Script tag", "every site of your Skald can use the script tag now, not only the first. Each site's events go to that site."],
    ["Visitor IDs", "can be on for one site and off for another."],
    ["Google Ads on iPhone", "a lead from a Google Ads click on iOS (gbraid, wbraid) counts as paid search."],
    // 2.8.0-2.8.1
    ["Pages", "calls to a site's own API (/api/...) are no longer counted as pages or as steps between pages."],
    ["Countries", "a log with no country of its own (Caddy, a plain log) gets one from a GeoIP file your server admin sets. DB-IP's free file works.", "faq"],
    ["Caddy", "sites with a Caddy log no longer fail the daily check, so their days are stored."],
    ["More readers", "sites added from the dashboard no longer wait for the first site's files, so returning readers count as people again."],
    ["Cached pages", "a page shown from the browser's cache counts as a page view and keeps the visit's source."],
    ["Sources", "ChatGPT, Claude and other assistant phone apps count as AI; YouTube, WhatsApp and Telegram apps are social; utm_source decides before utm_medium; more ad click ids."],
    ["Our own traffic", "Skald's own robots.txt check is no longer counted as a bot."],
    // 2.7.0-2.7.1
    ["GitHub", "Skald's home on GitHub is linked from About, the footer and the account menu: star it, see releases, report a problem."],
    ["Five sections", "Overview, Traffic, Leads & sales, AI & bots and Site, with tabs inside. Old links still work.", "getting-started"],
    ["Live and Compare", "two switches in the top bar that work on every page.", "getting-started"],
    ["One place each", "landing pages, sources and countries each live in one place now.", "getting-started"],
    ["Leads & sales", "one row of options: count from, source, action, stage, show left out.", "leads-and-conversions"],
    ["Grids", "search, filter and sort long lists; the view is kept in the address to share.", "getting-started"],
    // 2.6.0-2.6.1
    ["Site logos", "each site shows its own logo in the menu, the switcher and the browser tab.", "settings-and-retention"],
    ["Choose a site", "after sign-in, a card per site with today's visitors, leads and demos booked."],
    ["Logo settings", "Settings > Sites > Logo: from the site, upload your own, or a letter on a colour.", "settings-and-retention"],
    // 2.5.0-2.5.2
    ["Spam caught sooner", "a lead your team marks spam leaves the figures within two minutes, not at the next daily run.", "leads-and-conversions"],
    ["Fixes", "lead tiles show 0, not a dash, when every lead was spam or test; Live no longer shows a date range; the top bar never overlaps."],
    ["Leads everywhere", "leads and demos booked on Overview, Sources, Pages, Locations, Insights and Compare, each counted twice.", "leads-and-conversions"],
    ["Live", "today's leads and bookings as they arrive, with source, page and country.", "leads-and-conversions"],
    ["Doctor", "names the step a daily run stopped at, and why."],
    // 2.4.0-2.4.1
    ["Find a person", "on narrower screens the search is an icon in the top bar, so nothing overlaps.", "privacy"],
    ["Person search", "find anyone by IP, email or lead (admins): every visit, page, lead and booking, across days.", "privacy"],
    ["Nothing hidden", "spam, duplicate and test leads, and cancelled, removed and test conversions, are listed with their rows.", "leads-and-conversions"],
    ["Doctor", "skald doctor and Settings > Integrations say what works, what is missing, and the exact fix.", "pick-your-road"],
    ["Calendly", "keep only your own event types when one Calendly account books for several businesses.", "demo-bookings"],
    ["Guides", "pick your road, leads from your backend in 5 minutes, demo bookings, Docker first install.", "pick-your-road"],
    // 2.3.0
    ["Flags", "a flag beside every country, everywhere in the dashboard, the plain page and the mails."],
    ["Visits", "coming back from ChatGPT, Perplexity, a search or a campaign link starts a new visit, so the assistant or campaign that brought someone back is shown as its source.", "getting-started"],
    // 2.2.1-2.2.3
    ["Abandoned", "a demo or form started and finished later by the same person, from another session or device, now counts as finished, not abandoned.", "leads-and-conversions"],
    ["Privacy", "with visitor IDs off, no visitor ID is kept from any source: the script tag, a webhook, or your lead database.", "privacy"],
    ["Webhooks", "Calendly, Stripe, HubSpot and the lead hook reach Skald on every install, with or without the tracking script. Before, they could fail until the script was switched on.", "webhooks"],
    ["Dashboard", "every install opens the full dashboard (menu, tabs, drawers), not the plain page.", "getting-started"],
    // 2.2.0
    ["New releases", "owners and admins see a line when a newer Skald is out, red for a security release; your server admin upgrades with one command, with a backup and a rollback.", "faq"],
    ["llms.txt", "Settings > AI crawlers suggests an llms.txt from the pages people and AI assistants read most. Copy or download it; Skald never writes to your site.", "settings-and-retention"],
    ["AI alerts", "an alert when an assistant starts or stops reading a page, or visits likely sent by AI jump or vanish. The AI filter on Alerts and AI reading changes on AI & crawlers.", "faq"],
    ["Cloudflare", "the Skald Worker now deploys with one button.", "faq"],
    ["Live demo", "the whole dashboard with sample data, no sign-up, at spcaeo.github.io/skald.", "getting-started"],
    ["Faster", "the live run and the dashboards take a third less time, a page's story less than half. No figure changed."],
    // 2.1.0
    ["Likely from AI", "a direct visit that lands on a page ChatGPT, Perplexity or another assistant fetched minutes before is shown as likely sent by it: on Sources, AI & crawlers, Leads, Conversions and a visitor's details. An estimate, marked \"likely\" with an (i), never added to any count.", "leads-and-conversions"],
    ["Cloudflare Worker", "a site behind Cloudflare on any plan can send each request to Skald, so pages served from Cloudflare's cache are counted too, and none twice.", "faq"],
    ["Vercel", "a step-by-step guide for a site on Vercel: where Skald runs, the log drain, and what each Vercel plan lets Skald see.", "getting-started"],
    // 2.0.0
    ["Help", "guides in plain words for every part, step by step: getting started, sign-in and team, internal traffic, leads and conversions, the tracking script, webhooks, funnels and goals, the API, MCP, settings, privacy, and questions. In Settings > Help, the round You button, the footer, Ctrl K (Help: …) and the ? list. Pages with a setup step link to their guide.", "getting-started"],
    ["Sign-in", "Show or hide a password as you type it, and Keep me signed in on a computer you trust.", "sign-in-and-team"],
    ["Footer", "Live · version · released, in your time zone and the site's; how fresh the figures are beside it. Theme and What's new sit in the sidebar's foot."],
    ["Menu", "grouped by what you came for: Home, Audience, Results, AI & bots, Site & server. Settings has its own menu (the gear): You, Team & access, This site, Organisation, Help. Old links still open the right page."],
    ["Settings", "your account, team, sites, internal traffic, AI crawlers, data retention, mail, integrations, security and the audit log, changed here instead of on the server.", "settings-and-retention"],
    ["Internal traffic", "Add my current address, or an address or range with a label, so your team's visits are not counted as visitors.", "internal-traffic"],
    ["Conversions", "bookings, forms and payments: started, completed and abandoned, where they came from, first, last and assisted touch, and time to convert.", "leads-and-conversions"],
    ["Webhooks", "Calendly, Cal.com, HubSpot, Typeform, Stripe, Zapier or Make, and your own site send signed events; a test button; webhooks out to your CRM or Slack.", "webhooks"],
    ["Tracking script", "skald.js: one line in your pages for clicks, form steps and bookings; consent mode, other domains, and the visitor ID on Calendly links.", "tracking-script"],
    ["Connections", "send a site's visits to Skald, read the figures with a token, connect an AI assistant; your tokens, made and revoked in Settings.", "api"],
    ["MCP", "ask Claude, ChatGPT or another assistant about your traffic in plain words. Read-only.", "mcp"],
    ["Yesterday", "a period of its own in the top bar."],
    ["Funnel history", "a saved funnel is counted every day, by source and device, with drop-off and time to go through.", "funnels-and-goals"],
    ["Goals", "chosen events per 100 visits, by source, on Events.", "funnels-and-goals"],
    ["Engagement", "pages per visit, one-page visits and visit length by source and device, and returning visitors by source, on Visitors."],
    ["Tag problems", "campaign links with a missing or unrecognised tag, on Sources."],
    ["Exit rate", "how many of a page's visits left from it, on each page in Pages."],
    ["Leads", "lead quality by source, and time from first visit to lead.", "leads-and-conversions"],
    ["Failure mail", "a failed morning run sends one short mail."],
    // before 2.0.0
    ["Events", "under Results: what readers did inside the pages, from the site's own beacon: button clicks, sign-up and demo steps, links out, reading three quarters, copying text, by page and by source. Funnels can end with event steps, and each page's story shows its events."],
    ["Broken links", "now under Site health, beside Alerts, Data quality and Page speed. Old links still open it."],
    ["Compare", "after Insights: any two periods side by side, A against B, with presets or a calendar, up to 12 months. The figures with their change, both periods on one chart, and tables of pages, sources, AI assistants, countries, devices, browsers, systems and campaigns with what is new or gone. The link keeps it all."],
    ["Page story", "select any page in Pages: when it was published, the first crawl, the first AI fetch, the first person and the first lead, every day since, and where its readers came from. Compare this page puts its last week against its first."],
    ["Published between", "Pages lists the pages published in any dates, this month or last, with their first crawl and first visitor."],
    ["Funnels", "under Results: choose pages in order, and from which source; see how many visits went through, where the rest left, and open each step's visits. Save a funnel to come back to it."],
    ["Leads by touch", "every source, assistant, campaign and landing page shows its first touch and its last touch side by side."],
    ["robots.txt", "AI & crawlers shows, for each crawler, whether the site's robots.txt lets it in and how often it fetched a page the rules keep it from, and the rules as written."],
    ["Page speed", "under Site health: the top pages' Core Web Vitals and Google's score, phone and desktop, the 30-day trend, and the server's own answer time."],
    ["Sites", "the switcher under the name lists every site this server reads."],
    ["API and users", "in Settings: every figure as JSON for a script, and who may look and who may change things."],
    ["About Skald", "why we built it, why the name, how it compares with the usual tools, and what each tab does: from the logo, the sidebar or the footer."],
    ["Navigation", "sections in groups; press [ or the button at the foot of the sidebar to shrink it to icons; on a phone, the sections open from the menu button and the bottom bar."],
    ["Skald", "the tool has its name and mark: Skald, every visit, truly told. The version and release are at the foot of every page."],
    ["Time zone", "times show in the site's zone by default; choose your own zone or UTC instead. Days are still counted midnight to midnight in the site's zone."],
    ["Live", "people first, the machines in their own units, the latest visits and AI activity side by side, and today's top lists."],
    ["One period", "every tab's figures follow the date range; a part kept for a fixed period of its own is folded at the bottom and says so."],
    ["Drill-down", "select any country, page, source, assistant, campaign, referrer, device, browser, system, hour, address or bot to see its trend, the visits and the requests behind it; keep selecting to narrow. Back and the trail at the top step out again, and the address bar keeps every step."],
    ["Export and reports", "Export in the top bar: every table on the tab as a ZIP of CSV files, the tab as JSON, a printable report, and a report builder for several tabs at once. Choose Save as PDF in the print dialog to keep a PDF."],
    ["Icons", "small marks beside assistants, crawlers, search engines, social networks, browsers, systems, devices, sources and kinds of page, and referring sites' own icons where the server has them."],
    ["Requests", "the last few hours of the request log, every line: who, what, and the rule that decided its group, with quick toggles, search and a detail panel."],
    ["Leads", "leads per day by kind, where they first came from, and a funnel from visitors to demos booked."],
    ["Alerts", "a bell in the top bar and a tab listing open and closed alerts, and which alerts are on."],
    ["Data quality", "per day: lines read, unreadable and duplicate lines, silent stretches, the audit, and when each job last ran."],
    ["Markers", "website releases, deploys, counting changes and internal-address changes on every day chart."],
    ["Compare", "the previous period beside each headline figure and as a dashed line on the charts, when both periods are whole."],
    ["Bots", "verified, not verifiable and spoofed crawlers, browsers with warning signs, and link previews from chats."],
    ["Saved views and shortcuts", "save the filters on screen under a name; press ? for the keyboard shortcuts."],
  ],
};

function modal(title, body, { wide = false } = {}) {
  document.querySelectorAll("dialog.modal").forEach((d) => d.remove());
  const dlg = h("dialog", { class: `modal${wide ? " wide" : ""}`, "aria-labelledby": "modal-title" });
  const close = h("button", { type: "button", class: "btn", onclick: () => dlg.close() }, "Close");
  dlg.append(h("div", { class: "modal-head" }, h("h2", { id: "modal-title" }, title), close), h("div", { class: "modal-body" }, body));
  dlg.addEventListener("close", () => dlg.remove());
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
  document.body.append(dlg);
  dlg.showModal();
  return dlg;
}

// Shortcuts and What's new open in the drawer (drawer.js); the palette stays a small centred box.
let sheet = null;
// In the address as dlg=keys or dlg=new (js/overlays.js): a link or a reload opens it again.
const drawer = (title, subtitle, body, className, dlg) => { sheet = openDrawer({ title, subtitle, body, size: "md", className, key: "keys", route: dlg ? { key: "dlg", value: dlg } : null }); return sheet; };
const closeModal = () => { document.querySelectorAll("dialog.modal").forEach((d) => d.close()); sheet?.close({ focusBack: false }); };

export function help() {
  const row = (keys, what) => h("tr", null, h("td", null, keys.map((k) => h("kbd", null, k))), h("td", null, what));
  const sec = (title, ...kids) => h("section", { class: "dw-sec" }, h("h3", null, title), ...kids);
  drawer(`${toolName()} keyboard shortcuts`, "Keys work anywhere except while you type in a field.", [h("div", { class: "dw-cols" },
    sec("Anywhere", h("table", { class: "keys" }, h("tbody", null,
      row(["/"], "Search: the list on this tab"),
      row(["Ctrl", "K"], "Command palette: go anywhere, run anything (Cmd K on a Mac)"),
      row(["?"], "This list"),
      row(["["], "Sidebar: shrink to icons, or open it again"),
      row(["Esc"], "Close a panel or a menu"),
      row(["Enter"], "On a value, a bar or an hour: open its detail"),
      row(["↑", "↓"], "Next or previous section, when the menu has focus")))),
    sec("Go to a section: press g, then",
      // In the menu's groups, so the letters read like the sidebar.
      h("div", { class: "keys-groups" }, [...S.MENU, ["Settings", ["settings", "settings/internal"]]].map(([group, keys]) => {
        const rows = Object.entries(GO).filter(([, tab]) => keys.includes(tab) && (tab === "settings" || S.shown(tab)));
        return rows.length ? h("div", { class: "keys-g" }, h("h4", null, group), h("table", { class: "keys" }, h("tbody", null, rows.map(([k, tab]) => row(["g", k], tabName(tab)))))) : null;
      })))),
    // The guides, one click away: the drawer closes as a link is followed.
    sec("Help guides",
      h("ul", { class: "keys-help" }, h("li", null, h("a", { href: "#help", onclick: closeModal }, "All guides")),
        GUIDES.map((g) => h("li", null, h("a", { href: `#help?part=${g.id}`, onclick: closeModal }, g.title)))))], "dw-keys", "keys");
}

export function whatsNew(dot) {
  store.set("ti-seen-new", NEW.id);
  if (dot) dot.hidden = true;
  drawer(`What's new in ${toolName()}`, "A tab whose data is not written yet says so and why; nothing is shown as zero.", [
    h("ul", { class: "dw-news" }, NEW.items.map(([name, what, guide]) => h("li", null, h("b", null, name), " ", what,
      guide ? [" ", h("a", { href: `#help?part=${guide}`, onclick: closeModal }, "Read the guide")] : null))),
    h("details", { class: "news-old" }, h("summary", null, "Earlier changes"),
      h("ul", { class: "dw-news" }, NEW.earlier.map(([name, what]) => h("li", null, h("b", null, name), " ", what))))], "dw-new", "new");
}
export const newUnseen = () => store.get("ti-seen-new", "") !== NEW.id;

/* The command palette, and the search behind the top bar's magnifier. actions:
   [{label, hint, run}] from main.js (theme, refresh...); the tabs, ranges and saved
   views are added here. finds(): what it searches in the figures (main.js, finder.js):
   {entries, earlier, period, person(q) or null}. A typed word finds the commands
   first, then the pages, countries, sources, referring sites, campaigns, assistants
   and crawlers seen in the period (each opens its tab with its detail), then, for an
   admin, a person by IP address, email or lead. */
export function palette(actions = [], finds = null) {
  const cmds = [
    // Every section, then every page this reader may open, in the menu's order, with its section or group beside it.
    ...S.SECTIONS.map((x) => ({ label: `Go to ${x.name}`, group: "Section", hint: "", run: () => S.set({ tab: x.key }) })),
    ...S.TABS.filter(([k]) => S.shown(k)).map(([k, name]) => ({ label: `Go to ${name}`, group: S.inSettings(k) ? `Settings, ${S.groupOf(k)}` : S.groupOf(k), hint: keyOf(k) ? `g ${keyOf(k)}` : "", run: () => S.set({ tab: k }) })),
    ...S.RANGES.filter(([k]) => k !== "custom").map(([k, name]) => ({ label: `Range: ${name}`, hint: "", run: () => S.set({ range: k }) })),
    // Every Help guide by its name: "Help: Webhooks".
    ...GUIDES.map((g) => ({ label: `Help: ${g.title}`, group: "Help", hint: "", run: () => S.set({ tab: "help", part: g.id }) })),
    ...savedViews().map((v) => ({ label: `Saved view: ${v.name}`, hint: "", run: () => { location.hash = v.hash; } })),
    ...actions,
  ];
  const data = finds ? finds() : null;
  const input = h("input", { type: "text", class: "pal-in", placeholder: data ? "Search pages, sources, countries… or a tab or an action" : "Type a tab, a range, a saved view or an action",
    "aria-label": "Search or command", role: "combobox", "aria-expanded": "true", "aria-controls": "pal-list", autocomplete: "off", spellcheck: "false" });
  const list = h("ul", { class: "pal-list", id: "pal-list", role: "listbox", "aria-label": "Results" });
  // A found name: its words, its kind and period beside them; it opens its tab with its detail.
  // Two steps in the history, the tab then its detail (one drill step): closing the
  // drawer leaves the tab open, and Back then returns to where the search began.
  const open = (e) => { const t = targetOf(e); S.set({ tab: t.tab }); S.set({ dd: t.dd }, { mark: { drill: 1 } }); };
  // A country or a city is said in full already ("🇨🇦 CAN · Canada"): its stored code is not repeated.
  const named = (e, when) => ({ label: e.words, value: e.words !== e.value && e.dim !== "country" && e.dim !== "city" ? e.value : "", group: `${e.group} · ${when}`, hint: "", found: true, path: e.dim === "path", run: () => open(e) });
  let shown = cmds, at = 0;
  const draw = () => {
    const q = input.value.trim().toLowerCase();
    if (!q) shown = cmds;
    else {
      const ranked = cmds.map((c) => [score(`${c.label} ${c.group || ""}`, q), c]).filter(([r]) => r != null);
      // Commands keep their menu order, the closest first; at most 8, so the figures show too.
      shown = ranked.sort((a, b) => a[0] - b[0]).slice(0, 8).map(([, c]) => c);
      if (data) {
        let got = find(data.entries, q, 30).map((e) => named(e, data.period));
        // Nothing in the period: the days kept before it, said so.
        if (!got.length && data.earlier) got = find(data.earlier(), q, 15).map((e) => named(e, "earlier days, not this period"));
        const person = personLike(q) && data.person ? [{ label: `Find a person: ${input.value.trim()}`, group: "People · every visit kept", hint: "", run: () => data.person(input.value.trim()) }] : [];
        shown = [...person, ...shown, ...got];
      }
    }
    at = Math.min(at, Math.max(0, shown.length - 1));
    list.replaceChildren(...shown.map((c, i) => h("li", { role: "option", id: `pal-${i}`, class: c.found ? `pal-found${c.path ? " pal-path" : ""}` : null, "aria-selected": String(i === at), onclick: () => go(i) },
      h("span", null, c.label, c.value ? h("small", { class: "pal-v" }, c.value) : null, c.group ? h("small", { class: "pal-g" }, c.group) : null), c.hint ? h("kbd", null, c.hint) : null)));
    if (!shown.length) list.append(h("li", { class: "empty" }, data ? `Nothing matches. Pages, sources, countries, campaigns, assistants and crawlers are searched in ${data.period}.` : "Nothing matches."));
    input.setAttribute("aria-activedescendant", shown.length ? `pal-${at}` : "");
    list.children[at]?.scrollIntoView({ block: "nearest" });
  };
  const dlg = modal(data ? "Search, go to, or do" : "Go to, or do", h("div", null, input, list));
  dlg.classList.add("pal");
  const go = (i) => { const c = shown[i]; if (!c) return; dlg.close(); c.run(); };
  input.addEventListener("input", () => { at = 0; draw(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); at = (at + 1) % Math.max(1, shown.length); draw(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); at = (at - 1 + shown.length) % Math.max(1, shown.length); draw(); }
    else if (e.key === "Enter") { e.preventDefault(); go(at); }
  });
  draw();
  input.focus();
}

const typing = (el) => el && (el.isContentEditable || /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName));

export function keys(actions, finds = null) {
  let pending = 0;
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && !e.altKey && e.key.toLowerCase() === "k") {
      e.preventDefault();
      palette(actions(), finds);
      return;
    }
    if (e.metaKey || e.ctrlKey || e.altKey || typing(e.target) || document.querySelector("dialog[open]")) return;
    if (pending && Date.now() - pending < 1500 && GO[e.key.toLowerCase()]) {
      pending = 0;
      e.preventDefault();
      S.set({ tab: GO[e.key.toLowerCase()] });
      return;
    }
    pending = 0;
    if (e.key === "g") { pending = Date.now(); return; }
    if (e.key === "?") { e.preventDefault(); help(); return; }
    if (e.key === "/") {
      const field = document.querySelector('#panel input[type="search"], #panel .rq-search');
      e.preventDefault();
      if (field) { field.focus(); field.select?.(); } else palette(actions(), finds);
    }
  });
}
