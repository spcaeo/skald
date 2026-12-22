# What to fix: to-dos and lost pages

Skald lists what to fix on your site this week, worst leak first (what people met before what only bots met), each in three plain lines with the full list behind it. It also finds the old addresses people, search engines and AI still ask for, suggests the closest live page for each, and gives you the server line to copy. Everything comes from your server log; Skald never changes your web server.

## Insights: only what needs fixing

Open [Overview > Insights](#overview/insights). It shows only the problems your site has now, and nothing else:

- **To do this week:** the problems over their threshold, not yet fixed. Pill: **Needs fixing**.
- **Fixes that failed:** problems you marked fixed where your log still shows the problem on the whole days since (on the last 7 whole days Skald has figures for: an address that answers fine, or that nobody asks for, for a week leaves the list; a page that loses its readers is judged on every day since). Pill: **Failed**. This holds even when Skald's live check passed on the day you fixed it: what visitors and crawlers still meet afterwards decides.
- **N fixes being checked:** one small link (`show=checking`). It lists the fixes Skald is still checking (pill **Checking**), the ones that worked (**Passed**) and the page changes you marked on Traffic > Pages.
- With nothing open, the page says **Nothing to fix right now.**

Each card has three plain lines: what is wrong, why it matters, and **Do:** what fixes it. There are no counts, percentages or dates on the card; a number shows only where it is the message, as in "1 of 3 sitemaps is still missing" or "3 pages lose their readers". The figures are one click away: **Open** shows the list behind the card, and each card's list links to the tab with its figures. Every open leaving page shares one card.

A problem shows only when its figure passes a threshold over the last whole days (up to 30, not today). The kinds:

- **Old pages answer "Page not found":** old page addresses that answered "not found" to people, search engines or AI. Skald's own addresses on your site (`/traffic-beacon`, `/traffic-js/`, `/traffic-hooks/`, `/traffic-ingest/`) are never counted as your pages.
- **Your server fails to answer some pages:** 5xx answers, by address. Your own traffic (the addresses and tools you marked as yours, like a deploy's test script) is never counted. When no person met an error, the card says only bots met them, and it comes after what people met. A short outage, when most requests failed for some minutes so every page asked for then answered an error, is one line (**Site down**, its times in the site's time, its errors and how many addresses it hit), not every address; the list under it is the addresses that failed on their own. When every error was in an outage, the card says **Your site went down for some minutes**: ask your host why. Days counted before this change list every address.
- **AI tools can't get the Markdown copies of your pages:** AI fetchers asked for the `.md` copy of pages you have.
- **A sitemap crawlers ask for is missing:** a sitemap file search engines or AI crawlers asked for that is not there.
- **Pages lose their readers:** pages many visits started on, where nearly every one left after that page and no form was sent (from the stored visits).

## Fix this: who will do it?

Each card has one main button, **Fix this**. It asks one question, **Who will do it?**, and shows only what your answer needs. The answers come in this order: **Me**, **My developer**, **My AI agent**, and Skald remembers your last one in this browser. On the leaving pages' card it covers every page on it (`todo=leave`). The address `fix=all` still asks the same for every open to-do an AI agent can fix. The address keeps your choice (`fix=1&by=me`, `dev` or `agent`), so a link or a reload opens the same dialog. Links made before 2.42 said `fixby=`; they still open the same answer.

- **My AI agent** (Claude Code, Codex, Cursor, or another agent that runs commands). Skald makes one line, for example `fix the Skald to-do "Send old pages somewhere useful" for example.com — read <address>/traffic-kit/llms.txt and use code <code> (works once, 24 hours)`. Press **Copy** and paste it into your agent, in the site's project folder or on its server. Your agent then:
  1. fetches every row of the to-do from Skald itself, with curl, into a locked file. Nothing to download, nothing to copy. It gets page paths and counts only, never a visitor's address or email;
  2. checks first: where does your site keep its redirects or rules (nginx, Apache, Next.js, `vercel.json`, Netlify, WordPress, Cloudflare)? What is already there?
  3. changes only what is missing, touches nothing the to-do does not list, asks you before any change on a server, and tests it (`nginx -t`) before a reload;
  4. reports back. The dialog shows each step as it happens, and the agent's report: **Done**, **Partly done** or **Left for you**, the exact change it made (with a copy icon), the files, and the rows it left for you and why.

  A **Done** report marks the to-do done, so Skald starts checking it on the days after. That changes no figure, and **Undo** is one click. The report also shows on the to-do itself, under **Open** › **History**.
- **Me.** The exact lines to paste for your web server, from every row (not only the 1,000 the page shows): the redirect lines for old pages, one rule for the Markdown copies, the sitemap line. Skald picks nginx or Apache from what its site check found; switch it if that is wrong. **Copy the lines** or **Download the lines**, and the CSV is a small link under them. When you are done, press **Mark done**.
- **My developer.** Send it to a member of the site's team: the mail has the to-do, its rows as a CSV and the link that opens it. It needs a mail server (Settings > This site > Mail & reports) and a confirmed teammate; otherwise the dialog says why and gives you the link to copy. Someone who opens the link without rights to the site sees "not available to you".

**Is the line safe to paste into a chat?** Yes. It holds a one-time code, not a password. The code gives your agent a key that can only read the paths and counts of the to-dos in that line, for that one site, and send back what it changed. Everything stops after 24 hours, or at once with **Cancel this line**. The worst a leaked line can do is mark one of those to-dos done, which changes no figure and is undone with one click. Skald never puts a code in a mail.

## Open: the list behind a card

- **Open** shows the card's list under it: the to-do's rows, or for a failed fix the addresses still failing since you marked it, most asked first. The address keeps it open (`todo=lost-pages`), so a link brings the same list back. **Close** folds it.
- **A failed fix, opened**, says **Still not found in the last 7 days** (your fix's day beside it; **since your fix** while fewer days have passed), lists each address with its **Last asked** day, and for old pages lists each address with **Send it to**: the closest live page to redirect it to. Addresses only bots ask for (no person since your fix, and no page like them, such as `/wp-/` or `/_astro/`) are folded into one line: they stay "not found", which is right for them, and they never make a fix fail. **Show** lists them. The addresses asked for after your fix but not in those 7 days are one line, not in the list. For server errors it says **Server errors in the last 7 days** (your fix's day beside it) and lists each address with its errors and its **Last error**; a short outage, when the whole site failed for some minutes, is one line above the list (**Site down 17 Dec, 04:49–04:56**, in the site's time, with its errors and addresses), and its addresses are not listed one by one; the addresses that had errors after your fix but none in those 7 days, and errors on addresses folded together ("all others"), are one line each, not in the list. The card says whether people got any of them, or only bots. Its actions are **Check again**, **Undo** and **History**.
- **History** shows what happened before: your AI assistant's report and earlier checks. A check you just made shows its answer straight away, above the list.
- **The copy icon by the title** copies the address of this card, with its list open. It turns into a green tick.
- **See it in** goes to the tab that shows it, with its figures.
- **Mark done** (also in **Fix this > Me**) moves it to the fixes being checked. From the next data update, Skald re-checks it on the whole days after the day you marked it, with the same measure: for a fix that names addresses, the last 7 of them decide. While the log still finds the problem, it is back on the page under **Fixes that failed**; when the log finds none, it **Passed**. **Undo** puts it back.
- **Not now** folds it away under **Not now** at the bottom. **Put back** brings it back.
- **Check again** asks now whether it is fixed. See below.

## Check again: is it fixed now?

Made a fix and want to know at once? Press **Check again** under **Open** (it is in **Fix this** too, under **Me**). Skald runs that to-do's own check now and shows the answer in place:

- **Fixed:** "Fixed: all 12 addresses now answer 301 to a live page". The to-do moves to the fixes being checked. Skald made that mark, not you, so there is no Undo: a later check that finds an address broken again puts the to-do back the way it was. The daily re-check of your log still decides: if visitors or crawlers keep getting "not found" on the whole days after, the card shows **Failed**.
- **Partly fixed:** "3 of 12 addresses still answer 404". **Show the 3 not fixed** lists them, each with what it answers now. The address keeps that list open (`tdchk=lost-pages`), so a link opens it.
- **Not fixed** or **Could not check** (your site did not answer): nothing changes.
- **Can't check yet:** the to-do comes from visits, not from an address Skald can ask. It is judged on whole days of visits after you mark it done.

How each kind is checked:

| To-do | Check again | Fixed when |
| --- | --- | --- |
| Send old pages somewhere useful | Skald asks each old address | it answers 410, it redirects to a page that answers, or the page is live again. A redirect to another site counts; Skald never follows it there |
| Give AI the Markdown copies | Skald asks each `.md` address | it answers with the copy, or redirects to the page |
| Fix the sitemap address | Skald asks each sitemap address | it answers, or redirects to a sitemap that does |
| Fix the server errors | Skald asks each address once | it answers without a server error. The daily re-check keeps counting the log, since an error can come and go: an address with no server error on the last 7 whole days counts as fixed |
| Make a page lead somewhere | not asked | judged on the whole days of visits after you mark it done |

Each check also reads your newest log lines since you marked the to-do done (at most a day back): "In the log since 14:10: none of these addresses answered 404". A fix made after the mark leaves older failures in the log, so the live answer decides.

Skald asks politely: at most 50 addresses a check (**Check the next 50** goes on), one at a time, with a short wait between them and a time limit; with its own user agent (`site-todo-check`), which Skald counts as its own, never as a visitor or a bot; HEAD requests, no cookies, and it reads no page. **Check all again**, above the fixes being checked, checks every to-do Skald can ask, one after the other, and shows how far it is. A site can have 30 checks an hour, and each to-do one a minute.

When your AI agent reports a to-do done, Skald runs the same check straight away and shows its answer beside the agent's report, under **Open** › **History**. A card's face never shows them: only its three lines.

Only owners and admins press **Check again**; a viewer sees the answers. Each check is a row in the audit log ("todo.checked"), without the addresses. A **Fixed** mark is counted twice too: a separate count reads the answers Skald kept and must find every address fixed, or the to-do shows as done, not fixed, with why.

**New to-dos.** A to-do that came onto the list in the last 7 days is new. The summary mail says so and links to that dialog (never with a code: you make the line when you press). A webhook can say it too: tick `todo.new` under **Send each lead out** in [Leads & tools](#settings/site/leads). It sends the to-do's title, proof, figures and link, never a code or a row.

With the fixes being checked, **Pages you changed: did it work?** lists every page change marked on [Traffic > Pages](#traffic/pages), with its visits a day before and after and what Skald says. Select one to open the page with that change. See [Did my change work?](getting-started.md#did-my-change-work).

Marks are kept by Skald, so the whole team sees the same list. Only owners and admins can mark, send, or make a line for an AI agent. Without accounts (signing in), the cards show but nothing can be marked or sent; **Fix this > Me** still gives the lines to paste.

## Lost pages

Open [Site > Not found](#site/notfound). At the top, **Old addresses still asked for** covers its own last 30 whole days, not the date range in the top bar. Scanner and hacking paths (`/.env`, `/wp-login.php`) are never listed. Three tabs:

- **Lost pages:** each old page address, most asked for first, with how many times people, search engines and AI asked, the **closest live page** Skald found and how close it is:
  - **Same page:** the same address written another way (a capital letter, a missing slash, `index.html`, a broken link with junk on the end).
  - **Same topic:** most of its words match a live page.
  - **Loose:** only its section is still live. Check it before you use it.
  - **No good match:** nothing close; answer 410 gone.
- **AI asks for Markdown:** the `.md` addresses AI asked for whose page is live, and the other `.md` copies of old pages.
- **After the fix:** each address you marked fixed, with what came for it on the whole days after the mark: not-found answers, and the times it was served as a page. Zero not-found answers after the mark: fixed.

**Who asked** (owners and admins): each row has a **Who asked** button. It opens every not-found answer for that address, newest first: the time, the visitor's address and country, the browser or bot, what Skald counted it as and the rule that decided it (for example "people: not found" or "bot: browser-like, never rendered the page"), and where it came from. A row at the top says how many requests came from how many addresses, split by who asked; select a group to see only its rows. Use it to tell a real visitor from a bot that looks like a browser, or from your own team testing. The same button is on **Each broken path** below. Skald keeps these rows only while the site keeps visitors' addresses (Settings > Privacy), for the same days as the visits, and never keeps scanner probes. Days before Skald started keeping them have counts only; the drawer says from which day it has rows.

A **410 gone** is your own answer, so it counts as dealt with: an address that answers 410 leaves the lists, and a 410 is never counted as a not-found answer. A **redirect** counts as fixed wherever it goes, to a page on your site or to another site, because it leaves no not-found answer behind. An address you redirected stays on **Lost pages** until its last not-found answer is older than the 30 days shown; the re-check and **After the fix** already say fixed.

## The line to copy

Pick **nginx** or **Apache**. Each row has the line to add: a 301 redirect to the closest live page, or 410 gone. When a redirect is suggested, the 410 line is under it, so you can choose. Point at a line to copy it; the icon turns into a green tick.

```
location = /old-page/ { return 301 /new-page/; }
Redirect 301 /old-page/ /new-page/
```

**Download the nginx lines** (or **Download the Apache lines**) saves every suggested line for your server as one file, with loose matches marked. Check each one before you add it. Once the lines are on your server, tick the box on each of their rows (the box in the header ticks the whole page) and select **Mark fixed**, before **Filter**: every address ticked is marked at once: it leaves Lost pages and its counts, and is on **After the fix**, which shows what came for it since. If people, search engines or AI still get "not found" there on a later day (the line is not on the server yet, or does not work), it comes back to Lost pages with **Marked fixed** and its day under it. **Undo** is on **After the fix**. An address that will never be a page (a typo, or an address nobody made) can be ticked and **Ignore**d instead: it leaves Lost pages, its counts (from the next data update) and the Insights to-do, and is listed on the **Ignored** tab, where **Put back** lists it again, not marked (an address marked fixed can be ignored too; put back, its fixed mark goes as well). Until the next data update the counts above still include what you just ignored or put back, and a note says how many. Its asks still count in the rest of Not found. The list comes in pages of 25 (Previous, Next, and how many rows a page shows). Ticks stay while you move between pages, so you can tick on several pages and mark them all at once; the count on **Mark fixed** is every page's, and **Clear** beside it unticks them all.

## How the figures are checked

Every to-do and every lost-page figure is counted twice: once by the page's own code and once by a separate count straight from the stored days. A figure the two counts disagree on is not shown; the page names what was left out.
