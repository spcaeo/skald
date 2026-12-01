// The Search drill-down, Positions' story and the likely-automated mark as the page draws
// them (SKALD-73, SKALD-74, SKALD-75): js/tabs/tr-search-drill.js (the page and search
// drawers' parts, shared with Traffic › Pages), tr-search-positions.js (the bands, the flags,
// people only, compare, search all) and tr-search-lines.js (the charts).
//
//   node tests/js/search-drill.mjs        (tests/test_search_drill.py runs it)
//
// Example data only: example.com pages, made-up searches.
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
Object.defineProperty(globalThis.navigator, "clipboard", { configurable: true, value: { writeText: async () => {} } });
const JS = new URL("../../skald/webapp/js/", import.meta.url);
const D = await import(new URL("tabs/tr-search-drill.js", JS));
const P = await import(new URL("tabs/tr-search-positions.js", JS));
const L = await import(new URL("tabs/tr-search-lines.js", JS));
const R = await import(new URL("tabs/tr-search-reports.js", JS));
const U = await import(new URL("urlactions.js", JS));
const S = await import(new URL("state.js", JS));
U.setSiteBase("example.com");
// The app's sections register their tabs as main.js loads them; here, the two this test moves between.
S.addSections([{ key: "traffic", name: "Traffic", tabs: [{ route: "traffic/search", name: "Search", keep: ["sq"] }, { route: "traffic/pages", name: "Pages" }] }]);

const go = (hash) => history.replaceState(null, "", hash);
const q = () => new URLSearchParams(location.hash.split("?")[1] || "");
const text = (el) => (Array.isArray(el) ? el.filter(Boolean).map((x) => x.textContent).join(" ") : el.textContent);
const rowsOf = (el) => el.querySelectorAll("tbody tr");
const press = (el, words) => { const b = el.querySelectorAll("button").find((x) => text(x).startsWith(words)); assert.ok(b, `a button "${words}"`); b.click(); return b; };
const RULES = { window: 90, floor: [[3, 0.003], [6, 0.0015], [10, 0.0006], [20, 0.00015]], long_words: 9 };

// ---- SKALD-75: why a search is marked, in its own numbers; "likely", never "bot"
{
  const burst = D.autoWhy(["burst", 5, 608640, 7.18, 365.2, 0.5434], RULES);
  assert.match(burst, /^Shown 608,640 times in the last 90 days at position 7\.2, where even 0\.06% of people would click \(a low floor\): about 365 clicks expected, 5 came\. 54% of its showings came on its busiest days/);
  const long = D.autoWhy(["long", 0, 220, 3.9, null, null], RULES);
  assert.match(long, /^9 words or more, shown 220 times in the last 90 days and never clicked/);
  assert.equal(text(D.autoPill("burst")), "Likely automated");
  assert.equal(D.autoPill(null), null);
  assert.doesNotMatch(burst + long, /\bbot\b/i);
  assert.match(D.autoWhy(["burst", 0, 40000, 15, 6, 0.9], RULES), /where even 0\.015% of people would click/, "the floor's own digits");
  assert.match(D.autoWhy(["burst", 0, 4000, 2, 12, 0.9], RULES), /where even 0\.3% of people/);
}

// ---- moving between drawers: each step a new entry, counted; another tab opens Search
{
  go("#traffic/search?sq=page.google:%2Fa%2F");
  history.state = { ov: "sq" };
  D.drillTo("query", "clickup review");
  assert.equal(q().get("sq"), "query.google:clickup review");
  assert.deepEqual(history.state, { ov: "sq", steps: 2 });
  D.drillTo("page", "/b/");
  assert.equal(history.state.steps, 3);
  // a drawer a link opened (no entry of its own): the steps carry base, so closing stays put
  go("#traffic/search?sq=page.google:%2Fa%2F");
  history.state = null;
  D.drillTo("query", "y");
  assert.deepEqual(history.state, { ov: "sq", steps: 1, base: true });
  D.drillTo("page", "/c/");
  assert.deepEqual(history.state, { ov: "sq", steps: 2, base: true });
  go("#traffic/pages?dd=landing:%2Fb%2F");
  D.drillTo("query", "x");
  assert.match(location.hash, /^#traffic\/search/);
  assert.equal(q().get("sq"), "query.google:x");
  assert.equal(q().get("dd"), null, "the Pages drawer is left behind");
}

// ---- a page's parts (GitHub #124 A.1 to A.8)
const PAGE = {
  ok: true, connected: true, path: "/review/", address: "/review/", first: "2026-10-30", last: "2026-11-26",
  totals: { clicks: 43, impressions: 21851, ctr: 0.002, position: 6.4 },
  queries: [{ query: "clickup reviews", clicks: 10, impressions: 963, ctr: 0.0104, position: 3.8 },
    { query: "evaluate the b2b buyer company clickup on digital workplace", clicks: 0, impressions: 220, ctr: 0, position: 3.9 }],
  queries_count: 129, named_clicks: 27, auto: { "evaluate the b2b buyer company clickup on digital workplace": "long" },
  sections: [{ section: "what-is", clicks: 0, impressions: 879, ctr: 0, position: 4.1 }],
  others: [{ path: "/blog/review/", relation: "same_name", shared: 19, clicks: 2, impressions: 3841, ctr: 0.0005, position: 7.1, page: { clicks: 4, impressions: 5574, ctr: 0.0007, position: 7.4 } },
    { path: "/en-us/review/", relation: "language", shared: 10, clicks: 1, impressions: 249, ctr: 0.004, position: 9, page: null }],
  together: { clicks: 53, impressions: 28746, ctr: 0.0018, position: 5.9, addresses: 3 },
  edits: [{ day: "2026-11-24", overlap: false,
    before: { first: "2026-11-17", last: "2026-11-23", stored: 7, known: 7, provisional: 0, clicks: 12, impressions: 5000, ctr: 0.0024, position: 5.5 },
    after: { first: "2026-11-25", last: "2026-12-01", stored: 2, known: 2, provisional: 2, clicks: 1, impressions: 900, ctr: 0.001, position: 10.1 } }],
  index: { inspected_at: "2026-11-25T10:00:00Z", verdict_words: "Indexed", coverage: "Submitted and indexed", last_crawl: "2026-11-20T01:00:00Z", google_canonical: "https://example.com/review/", canonical_match: true },
  googlebot: { at: "2026-11-24T12:48:35+00:00", status: 200 },
  first_shown: "2026-10-30", history_first: "2026-05-05",
  lines: { size: 1, buckets: [{ first: "2026-11-25", last: "2026-11-25", provisional: false }, { first: "2026-11-26", last: "2026-11-26", provisional: true }],
    rows: [{ key: "clickup", points: [7.8, 3.0] }, { key: "clickup review", points: [2.4, null] }] },
};
{
  go("#traffic/search?sq=page.google:%2Freview%2F");
  const dates = { path: "/review/", published: "2024-11-05", date_source: "page", first_seen: "2026-10-29" };
  const parts = D.pageParts(PAGE, { path: "/review/", marks: [], dates });
  const all = text(parts);
  assert.match(all, /Check the published date\. The page says it was published 5 Nov \(2024\), but Google first showed it 30 Oct and Skald first saw it in your log 29 Oct/);
  assert.match(all, /Its top 2 searches over time/);
  assert.match(all, /129 searches named this page; the 2 with the most clicks are listed\. Google names the search for 27 of its 43 clicks/);
  assert.match(all, /Likely automated/);
  assert.match(all, /Section links Google showed.*#what-is/s);
  assert.match(all, /same page name in another folder: often an old or moved address/);
  assert.match(all, /language copy of this page/);
  assert.match(all, /For 19 of this page's searches: 2 clicks · 3,841 shown · position 7\.1\. All its showings: 4 clicks · 5,574 shown/);
  assert.match(all, /Did my edits help\?/);
  assert.match(all, /2 of 7 days so far.*2 days provisional/s);
  assert.match(all, /down 4\.6 · may change/);
  assert.match(all, /Indexed \(Submitted and indexed\)\. Last crawl 20 Nov\..*Google's canonical: https:\/\/example\.com\/review\/ \(the page's own\)/s);
  assert.match(all, /Googlebot last fetched it 24 Nov \(status 200\)/);
  // add them together: hidden until asked
  const wrap = document.createElement("div");
  wrap.append(...parts);
  const sum = wrap.querySelector(".se-together");
  assert.equal(sum.hidden, true);
  press(wrap, "Add them together");
  assert.equal(sum.hidden, false);
  assert.match(text(sum), /This page and its 2 other addresses together: 53 clicks · 28,746 shown · position 5\.9/);
  // a search row opens its drawer, one step on
  history.state = { ov: "sq" };
  const row = rowsOf(wrap)[0];
  row.dispatchEvent(new Event("click"));
  assert.equal(q().get("sq"), "query.google:clickup reviews");
  // no dates far apart: no warning; a date not the page's own: no warning
  assert.equal(D.dateWarning({ ...PAGE, first_shown: "2026-05-05" }, { ...dates, first_seen: "2024-11-06" }), null);
  assert.equal(D.dateWarning(PAGE, { ...dates, date_source: "first seen" }), null);
  // nothing named: said plainly
  assert.match(text(D.pageParts({ ...PAGE, queries: [], sections: [], others: [], edits: [], lines: null, index: null, googlebot: null }, { path: "/review/" })),
    /No search named this page in these days.*Not inspected yet.*No Googlebot fetch of it/s);
}

// ---- after the click: Skald's own count and the way to what they did
{
  const parts = D.afterClick("/review/", { days: [1, 2, 3], pages: [{ path: "/review/", skald_visits: 83, search_console_clicks: 45 }] });
  assert.match(text(parts), /People from Google search who landed on this page, over the cross-check's 3 days: 83 \(Search Console: 45 clicks\)/);
  const a = parts.find((x) => x.querySelector?.("a"))?.querySelector("a");
  assert.match(a.getAttribute("href"), /dd=landing:%2Freview%2F%7Csource:Google|dd=landing:\/review\/\|source:Google|dd=landing/);
  assert.match(text(parts), /Form events count only real forms from 2\.60\.0/);
}

// ---- a search's parts (GitHub #124 B)
{
  const QA = {
    ok: true, query: "monday vs asana", first: "2026-08-29", last: "2026-11-26", size: 7, auto: ["burst", 5, 608640, 7.18, 365.2, 0.54], rules: RULES,
    buckets: [{ first: "2026-11-13", last: "2026-11-19", provisional: false }, { first: "2026-11-20", last: "2026-11-26", provisional: true }],
    pages: [{ path: "/compare/monday-vs-asana/", clicks: 1, impressions: 259786, ctr: 0, position: 6, share: 0.6, sections: [{ section: "x", clicks: 0, impressions: 5 }] },
      { path: "/blog/monday-vs-asana/", clicks: 4, impressions: 86254, ctr: 0, position: 7, share: 0.4, sections: [] }],
    pages_count: 2, pages_from: "2026-08-29", handovers: [{ first: "2026-11-20", from: "/blog/monday-vs-asana/", to: "/compare/monday-vs-asana/" }],
    page_lines: [{ key: "/compare/monday-vs-asana/", points: [8, 5] }, { key: "/blog/monday-vs-asana/", points: [6, null] }],
  };
  const opened = [];
  const wrap = document.createElement("div");
  wrap.append(...D.queryParts(QA, { open: (p) => opened.push(p) }));
  const all = text(wrap);
  assert.match(all, /^Likely automated\. Shown 608,640 times/);
  assert.match(all, /Every page Google showed for it/);
  assert.match(all, /\/compare\/monday-vs-asana\/ \+ 1 section link/);
  assert.match(all, /60%/);
  assert.match(all, /Which page Google preferred, over time/);
  assert.match(all, /From 20 Nov: Google showed \/compare\/monday-vs-asana\/ most, instead of \/blog\/monday-vs-asana\/\./);
  assert.match(all, /Country and device for one search: Search Console gives them only when asked/);
  rowsOf(wrap)[1].dispatchEvent(new Event("click"));
  assert.deepEqual(opened, ["/blog/monday-vs-asana/"]);
  const none = text(D.queryParts({ ...QA, auto: null, pages: [], pages_count: 0, handovers: [], page_lines: [] }));
  assert.match(none, /No page is known for it in these days/);
  assert.doesNotMatch(none, /Likely automated/);
}

// ---- the charts: lines with a key each (colour and dash), bands stacked; nothing is nothing
{
  const b = [{ first: "2026-11-24", last: "2026-11-24", provisional: false }, { first: "2026-11-25", last: "2026-11-25", provisional: false }, { first: "2026-11-26", last: "2026-11-26", provisional: true }];
  const el = L.linesChart(b, [{ name: "a", points: [3, 2, 1] }, { name: "b", points: [9, null, 7] }]);
  assert.equal(el.querySelectorAll(".se-legend li").length, 2);
  const svg = el.querySelector(".chart")._html;
  assert.ok(svg.includes('stroke-dasharray="4 4"'), "dashed into the provisional day");
  assert.ok(svg.includes('stroke-dasharray="6 3"') || svg.includes("var(--g-answer_engines)"), "the second line has its own look");
  assert.equal(L.linesChart(b, [{ name: "a", points: [null, null, null] }]), null);
  const bands = L.bandChart(b, [[10, 20, 5, 1], [12, 18, 6, 2], [3, 4, 1, 0]]);
  assert.ok(bands.querySelector(".chart")._html.includes("<polygon"));
  assert.ok(bands.querySelector(".chart")._html.includes("se-hatch"), "the provisional day is hatched");
  assert.deepEqual(bands.querySelectorAll(".se-legend li").map((x) => text(x)), ["Past 20", "11 to 20", "4 to 10", "Top 3"]);
  assert.equal(L.bandChart(b, [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]), null);
}

// ---- clicks as bars under the position line (#125 item 4)
{
  const block = { size: 1, buckets: [{ first: "2026-11-24", last: "2026-11-24", provisional: false }, { first: "2026-11-25", last: "2026-11-25", provisional: true }] };
  const el = R.positionChart(block, { points: [4, 9], clicked: [6, 0], shown: [100, 90] });
  assert.equal((el._html.match(/class="se-clk"/g) || []).length, 1, "one bar: a day with no click has none");
  assert.match(el._html, /clicks as bars below/);
  assert.match(el._html, /24 Nov: position 4\.0, 6 clicks, 100 impressions/);
  assert.doesNotMatch(R.positionChart(block, { points: [4, 9], clicked: [0, 0] })._html, /se-clk/);
}

// ---- Positions (#125): bands, flags, people only, compare, search all
{
  const bk = (d, prov = false) => ({ first: d, last: d, days: 1, provisional: prov });
  const buckets = ["2026-11-20", "2026-11-21", "2026-11-22", "2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26"].map((d, i) => bk(d, i === 6));
  const row = (key, extra) => ({ key, clicks: 1, impressions: 100, position: 5, points: [5, 5, 5, 5, 5, 5, 5], shown: [], clicked: [], first: 5, last: 5, change: 0, trend: null, auto: null, ...extra });
  const period = { positions: { size: 1, buckets,
    bands: { all: buckets.map(() => [5, 10, 3, 2]), people: buckets.map((_, i) => [4, i < 3 ? 8 : 9, 3, 2]) },
    query: { keys: 2947, rows: [
      row("monday vs asana", { impressions: 551108, auto: "burst" }),
      row("best project management tool", { impressions: 7248, trend: { from: 2.64, to: 5.88, change: -3.24, flag: "drop" } }),
      row("asana alternatives", { impressions: 18480, trend: { from: 3.0, to: 21.9, change: -18.9, flag: "drop" } }),
      row("climber", { impressions: 50, trend: { from: 20, to: 9, change: 11, flag: "climb" } }),
      row("small move", { impressions: 40, trend: { from: 40, to: 43, change: -3, flag: null } })] },
    page: { keys: 3, rows: [row("https://example.com/review/")] } } };
  go("#traffic/search?sesec_view=positions");
  const opened = [];
  const el = P.positions(period, { open: (k, key) => opened.push([k, key]), label: "28 days", perKey: "28" });
  const all = text(el);
  assert.match(all, /Is the site moving up\?/);
  assert.match(all, /In the top 10: 15 searches on 20 Nov, 15 on 25 Nov \(no change\); in the top 3: 5, then 5\. Final days only\./);
  assert.match(all, /Biggest drops \(2\).*asana alternatives 3\.0 to 21\.9, down 18\.9.*best project management tool 2\.6 to 5\.9, down 3\.2/s);
  assert.match(all, /Biggest climbs \(1\).*climber 20\.0 to 9\.0, up 11\.0/s);
  assert.match(all, /The 5 shown most of 2,947 are tracked; Search all looks through every one\./);
  assert.ok(el.querySelectorAll("button").some((b) => text(b) === "Search all 2,947"));
  // the flag's list opens the row
  press(el, "asana alternatives");
  assert.deepEqual(opened.at(-1), ["query", "asana alternatives"]);
  // people only: the marked search leaves the table and the chart counts without it
  press(el, "People only");
  assert.equal(q().get("sepeo_view"), "people");
  assert.ok(!rowsOf(el).some((r) => text(r).includes("monday vs asana")));
  assert.match(text(el), /In the top 10: 12 searches on 20 Nov, 13 on 25 Nov \(up 1\)/);
  press(el, "Likely automated");
  assert.equal(rowsOf(el).length, 1);
  assert.match(text(rowsOf(el)[0]), /monday vs asana/);
  press(el, "All searches");
  assert.equal(q().get("sepeo_view"), null);
  // compare: a tick draws the line, kept in the address; ticking never opens the drawer
  const before = opened.length;
  const box = rowsOf(el)[1].querySelector("input");
  box.dispatchEvent(new Event("click"));
  assert.equal(opened.length, before, "the tick does not open the row");
  assert.equal(P.picked().length, 1);
  assert.match(text(el), /Compared \(1 of 5\)/);
  for (const r of period.positions.query.rows) P.toggle(r.key);
  assert.equal(P.picked().length, 4, "toggling the first off again and four on");
  P.toggle("x6"); P.toggle("x7");
  assert.equal(P.picked().length, 5, "never more than 5");
  P.KEPT.cmp.set("");
  // flags and words
  assert.equal(P.trendWords(null), "-");
  assert.equal(P.trendWords({ from: 40, to: 43, change: -3, flag: null }), "40.0 to 43.0");
  assert.equal(P.flagged(period.positions.query.rows.map((r) => ({ ...r, label: r.key }))).drops[0].key, "asana alternatives");
  assert.equal(P.bandsLine(buckets.slice(0, 1), [[1, 1, 1, 1]], "day"), "", "one final bucket: no story");
}

// ---- Search all: asked once per question, the answer kept across redraws, a late answer dropped
{
  const calls = [];
  const answer = (q) => ({ ok: true, kind: "query", q, keys: 2947, matched: 2, size: 7, buckets: [],
    rows: [{ key: `${q} one`, clicks: 1, impressions: 10, position: 3, points: [], trend: null, auto: null }, { key: `${q} two`, clicks: 0, impressions: 5, position: 9, points: [], trend: null, auto: null }] });
  globalThis.fetch = async (url) => { calls.push(url); const q = new URLSearchParams(url.split("?")[1]).get("q"); return { ok: true, status: 200, json: async () => answer(q) }; };
  const period = { positions: { size: 7, buckets: [{ first: "2026-11-01", last: "2026-11-07", provisional: false }], query: { keys: 2947, rows: [] }, page: { keys: 1, rows: [] } } };
  go("#traffic/search?sesec_view=positions&sefind_view=clickup");
  const el = P.positions(period, { open: () => {}, label: "3 months", perKey: "90" });
  await new Promise((r) => setTimeout(r, 20));
  assert.match(text(el), /2 of 2,947 searches hold "clickup"/);
  assert.match(text(el), /Per 7 days/, "the period's own buckets");
  press(el, "People only");
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(calls.filter((u) => u.includes("q=clickup")).length, 1, "a redraw asks nothing again");
  assert.match(calls[0], /api\/search-find\?kind=query&q=clickup&per=90/);
}

console.log("search drill: all passed");
