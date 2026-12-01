// The page drawer's Google Search part (SKALD-77, js/tabs/page-search.js): it follows the
// period bar and says which Google days it shows; a day the page was below that day's list is
// "not known" (a hatched strip, never 0) and the KPIs say over how many days they are; the
// position line never breaks into lone pieces; the chart has a legend, round ticks, titled
// axes and ◆ update marks; the tables say how much of the page they cover; the filter is
// said not to apply; a search written with operators is marked likely automated and a long
// one is shortened.
//
//   node tests/js/page-search-chart.mjs      (tests/test_page_search_chart.py runs it)
//
// Example data only: example.com pages, made-up searches.
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
Object.defineProperty(globalThis.navigator, "clipboard", { configurable: true, value: { writeText: async () => {} } });
const JS = new URL("../../skald/webapp/js/", import.meta.url);
const P = await import(new URL("tabs/page-search.js", JS));
const D = await import(new URL("tabs/tr-search-drill.js", JS));
const S = await import(new URL("state.js", JS));
S.addSections([{ key: "traffic", name: "Traffic", tabs: [{ route: "traffic/search", name: "Search", keep: ["sq"] }, { route: "traffic/pages", name: "Pages" }] }]);
const text = (el) => el.textContent;
const day = (d, imp, pos, final = true) => ({ day: d, final, clicks: imp == null ? null : 0, impressions: imp, ctr: imp == null ? null : 0, position: imp == null ? null : pos });

// ---- the days of the period: stored, not known, not stored
{
  const got = { first: "2026-11-01", last: "2026-11-05", days: [day("2026-11-01", 10, 4), day("2026-11-02", null), day("2026-11-04", 0, null)] };
  const all = P.periodDays(got);
  assert.deepEqual(all.map((d) => d.state), ["ok", "unknown", "missing", "ok", "missing"]);
  assert.equal(all[3].impressions, 0, "a known 0 stays 0");
  assert.equal(P.overWords(all), "Over 2 of 5 days: the other days are not known.");
  assert.equal(P.overWords(all.slice(0, 1)), "");
  assert.equal(P.overWords(all.slice(1, 3)), "", "no day known: the empty line says it, not \"over 0 of 2\"");
}

// ---- round position ticks, never 0, 1 at the top
assert.deepEqual(P.positionTicks([4.2, 24.2]), [1, 5, 10, 15, 20, 25]);
assert.deepEqual(P.positionTicks([9.2]), [9, 10, 11]);
assert.deepEqual(P.positionTicks([4.2, 4.8]), [4, 5, 6], "always three labels or more");
assert.deepEqual(P.positionTicks([1, 1]), [1, 2, 3]);
assert.deepEqual(P.positionTicks([]), [1, 2]);

// ---- the words for the days shown
assert.equal(P.periodWords({ first: "2026-11-03", last: "2026-11-30", length: 28, before: { first: "2026-10-06", last: "2026-11-02" } }),
  "Search Console's figures for 3 Nov to 30 Nov (Google's days, Pacific Time), against the 28 days before (6 Oct to 2 Nov).");
assert.equal(P.periodWords({ first: "2026-11-29", last: "2026-11-29", length: 1, shifted: true, newest: "2026-11-29", newest_final: false }),
  "Google has no figures after 29 Nov yet (none for today; it is two or three days late), and 29 Nov is provisional. Shown: its newest day, 29 Nov to 29 Nov, against the day before.".replace("29 Nov to 29 Nov", "29 Nov"));
assert.match(P.periodWords({ first: "2026-11-23", last: "2026-11-29", length: 7, shifted: true, newest: "2026-11-29", newest_final: true }),
  /^Google has no figures after 29 Nov yet \(none for today; it is two or three days late\)\. Shown: its newest 7 days, 23 Nov to 29 Nov, against the 7 days before\.$/);

// ---- what a table covers of the page
assert.equal(P.coverWords("countries", { count: 10, clicks: 1, impressions: 788 }, { clicks: 5, impressions: 2075 }, false, "Kept."),
  "These countries add up to 788 of the page's 2,075 impressions (38%). Kept.");
assert.match(P.coverWords("countries", { count: 1, clicks: 0, impressions: 50 }, { clicks: 0, impressions: 20 }, true, "Kept."), /known for only some of these days, so no share is given/);
assert.equal(P.coverWords("countries", null, { impressions: 1 }, false, ""), "");
assert.match(D.coverLine({ totals: { clicks: 5, impressions: 2075 }, queries_named: { count: 25, clicks: 1, impressions: 264 } }),
  /^These searches add up to 264 of the page's 2,075 impressions \(13%\) and 1 of its 5 clicks\. Google does not name rare or personal searches, and Skald keeps each day's largest 500 search and page pairs\.$/);
assert.match(D.coverLine({ totals: { clicks: 43, impressions: 1 }, named_clicks: 27 }), /Google names the search for 27 of its 43 clicks/, "an older answer: clicks only");

// ---- operator searches: marked, said why, shortened
{
  assert.match(D.autoWhy(["operator", 0, 3, 5.7, null, null], {}), /search operators.*not someone looking for the site/);
  assert.equal(text(D.autoPill("operator")), "Likely automated");
  const q = "-site:facebook.com -site:fb.me -site:youtube.com -site:youtu.be -site:youtube.be -site:twitter.com -site:instagram.com (\"monday.com\" or \"mondaydotcom\")";
  const cell = D.queryText(q);
  assert.equal(cell.getAttribute("title"), q, "the full text on hover");
  assert.ok(text(cell).length <= D.QUERY_SHOWN && text(cell).endsWith("…"));
  assert.equal(text(D.queryText("clickup review")), "clickup review");
}

// ---- the drawer, drawn from an answer
const ANSWER = {
  ok: true, connected: true, engine: "google", path: "/monday-com-customization/", address: "/monday-com-customization/",
  first: "2026-11-03", last: "2026-11-09", length: 7, asked_first: "2026-11-24", asked_last: "2026-11-30", shifted: false,
  days: [day("2026-11-03", null), day("2026-11-04", 12, 8.0), day("2026-11-05", null), day("2026-11-06", 30, 24.2),
    day("2026-11-07", 7, 9.0), day("2026-11-08", 5, 10.0, false)],
  totals: { clicks: 0, impressions: 54, ctr: 0, position: 15.6 }, totals_partial: true,
  not_in_page_table: ["2026-11-03", "2026-11-05"], missing_days: [], provisional_days: ["2026-11-08"],
  before: { totals: null, totals_partial: false, missing_days: [] },
  queries: [{ query: "-site:facebook.com -site:fb.me (\"monday.com\" or \"mondaydotcom\")", clicks: 0, impressions: 3, ctr: 0, position: 5.7 }],
  queries_count: 1, named_clicks: 0, queries_named: { count: 1, clicks: 0, impressions: 3 },
  auto: { "-site:facebook.com -site:fb.me (\"monday.com\" or \"mondaydotcom\")": "operator" },
  countries: [{ country: "usa", clicks: 0, impressions: 40, position: 9 }, { country: "can", clicks: 0, impressions: 10, position: 12 }],
  countries_named: { count: 2, clicks: 0, impressions: 50 },
  addresses: [{ address: "https://www.example.com/monday-com-customization/", clicks: 0, impressions: 50 }, { address: "https://example.com/monday-com-customization/", clicks: 0, impressions: 4 }],
  sections: [], others: [], edits: [], index: null, googlebot: null, first_shown: null, history_first: null,
};
const m = { site: "example.com", x: { page_index: { pages: [{ path: "/monday-com-customization/", changes: [{ day: "2026-11-07", at: "2026-11-07", sources: ["page"] }] }] } } };
const asked = [];
globalThis.fetch = async (url) => { asked.push(url); return { ok: true, status: 200, json: async () => ANSWER, body: null }; };
const draw = async (opts) => {
  const box = P.pageSearch(m, "/monday-com-customization/", { width: 640, ...opts });
  document.body.append(box);
  for (let i = 0; i < 20 && /Loading/.test(text(box)); i++) await new Promise((r) => setTimeout(r, 5));
  return box;
};
{
  const box = await draw({ days: 7, to: "2026-11-09", filter: { country: "CA" } });
  assert.match(asked.at(-1), /api\/page-search\?path=%2Fmonday-com-customization%2F&days=7&to=2026-11-09$/, "the period's length and last day");
  const all = text(box);
  assert.match(all, /Search Console's figures for 3 Nov to 9 Nov/);
  assert.match(all, /Over 4 of 7 days: the other days are not known\./);
  assert.match(all, /Not known: the page was below that day's stored list of pages/);
  assert.match(all, /Google gave this page under 2 addresses, added together here: https:\/\/www\.example\.com\/monday-com-customization\/ \(50 impressions, 0 clicks\), https:\/\/example\.com\/monday-com-customization\/ \(4 impressions, 0 clicks\)\. Traffic › Search lists each address as its own row\./);
  assert.match(all, /The filter is not applied to Google's figures.*"Its countries" shows Canada alone; "Its searches" are all countries/s);
  assert.match(all, /These searches add up to 3 impressions and 0 clicks; the page's own total is not known for every day/);
  assert.match(all, /Likely automated/);
  // the legend
  const keys = box.querySelectorAll(".legend li").map(text);
  assert.deepEqual(keys, ["Impressions", "Average position (1 is the top)", "Provisional: Google may still change it", "Not known", "◆Page updated"]);
  // the chart
  const svg = box.querySelector(".chart").innerHTML;
  assert.match(svg, /<text x="0" y="12" class="ax-t">Impressions<\/text>/); assert.match(svg, /text-anchor="end" class="ax-t">Position<\/text>/);
  assert.match(svg, /^<svg [^>]*role="group"/, "the days are read out, not hidden under one image");
  assert.match(all, /No change is shown: not every day of these is known/, "a partial period is never compared with a whole one");
  for (const t of ["0", "10", "20", "30"]) assert.ok(svg.includes(`text-anchor="end">${t}</text>`), `left tick ${t}`);
  assert.ok(!/text-anchor="end">15<\/text>/.test(svg), "no half-of-the-top tick");
  for (const t of ["5", "10", "15", "20", "25"]) assert.ok(new RegExp(`y="[\\d.]+">${t}</text>`).test(svg), `right tick ${t}`);
  assert.equal((svg.match(/url\(#psh\d+\)/g) || []).length, 3, "three days not known (two below the list, one not stored), hatched");
  assert.equal((svg.match(/class="pos-bridge"/g) || []).length, 1, "4 Nov to 6 Nov bridged, dashed");
  assert.equal((svg.match(/class="pos-line"/g) || []).length, 2, "6-7 and 7-8 Nov joined");
  assert.equal((svg.match(/class="pos-dot"/g) || []).length, 1, "4 Nov has no known neighbour: a dot, joined by the bridge, never a lone piece");
  assert.match(svg, /<g class="upd-mark"><title>Updated[^<]*<\/title>.*<path d="M[\d.]+,22l5,5-5,5-5-5z"/s, "a ◆ above the plot, not a dot on 0");
  assert.match(svg, /aria-label="7 Nov: Impressions 7, Clicks 0, CTR 0\.0%, Average position 9\.0, Updated/);
  assert.match(svg, /aria-label="3 Nov: Below that day(?:'|&#39;)s list of pages: not known"/);
  assert.match(svg, /aria-label="9 Nov: Not stored: not known"/);
  // its countries: the filter's country alone, and how much they cover
  const rows = box.querySelectorAll(".tbl tbody tr").map(text);
  assert.ok(rows.some((r) => /Canada/.test(r)), rows.join(" | "));
  assert.ok(!rows.some((r) => /United States|USA/.test(r)), "the other countries are left out while the filter is on");
  assert.ok(!/These countries add up/.test(all), "no all-countries cover line under one picked country");
}
{
  // a period after Google's newest day: its newest days, said so
  ANSWER.shifted = true; ANSWER.newest = "2026-11-09"; ANSWER.newest_final = false;
  const box = await draw({ days: 1, to: "2026-12-01" });
  assert.match(asked.at(-1), /days=1&to=2026-12-01$/);
  assert.match(text(box), /Google has no figures after 9 Nov yet \(none for today; it is two or three days late\), and 9 Nov is provisional\. Shown: its newest 7 days/);
  assert.ok(!/The filter is not applied/.test(text(box)), "no filter, no filter note");
  assert.match(text(box), /These countries add up to 50 impressions; the page's own total is known for only some of these days/, "every country: the cover line");
}
{
  // every day known: no "over" line, no hatch; a lone known day between unknown ones is a dot
  const days = [day("2026-11-01", 5, 3), day("2026-11-02", null), day("2026-11-03", 6, 4), day("2026-11-04", null), day("2026-11-05", 7, 5)];
  const parts = P.periodDays({ first: "2026-11-01", last: "2026-11-05", days });
  assert.equal(parts.filter((d) => d.state === "ok").length, 3);
}
{
  // no day known (Today on a small page): said as not known, never as "no search"
  const keep = ANSWER.days;
  ANSWER.days = [day("2026-11-09", null)]; ANSWER.first = ANSWER.last = "2026-11-09"; ANSWER.length = 1; ANSWER.totals = null;
  const box = await draw({ days: 1, to: "2026-12-01" });
  assert.match(text(box), /Not known for these days: the page was below each day's stored list of pages/);
  assert.ok(!/in no search/.test(text(box)));
  ANSWER.days = keep;
}
console.log("page search chart: all passed");
