// A page's own dates in words and marks (SKALD-64, js/page-dates.js): where each date
// comes from, the sitemap's dates when Skald does not read the page, a mark per update
// day in its chart slot, and the line for a page Skald could not read.
//
//   node tests/js/page-own-dates.mjs      (tests/test_page_dates_js.py runs it)
//
// Example data only: made-up paths and dates.
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
const JS = new URL("../../skald/webapp/js/", import.meta.url);
const tz = await import(new URL("tz.js", JS));
tz.setZone("site", "America/New_York");
const D = await import(new URL("page-dates.js", JS));

const page = {
  path: "/guide/", published: "2024-11-05", date_source: "page", published_at: "2024-11-05T06:42:00Z", published_from: "jsonld",
  updated: "2026-11-26", updated_source: "page", updated_at: "2026-11-26T05:42:14Z",
  changes: [{ day: "2026-11-20", at: "2026-11-20", sources: ["sitemap"], others: 2 }, { day: "2026-11-26", at: "2026-11-26T05:42:14Z", sources: ["jsonld", "sitemap"] }],
  check: { at: "2026-11-26T06:00:00Z", outcome: "dated", status: 200, error: null },
};

// ---- the dates line says where each date comes from
const line = D.datesLine(page);
assert.match(line, /^Published .*2024.* \(from the page's structured data\) · Last updated .* \(from the page\)$/);
assert.equal(D.datesLine({ published: "2026-10-29", date_source: "first seen", updated: "2026-11-25", updated_source: "sitemap" }),
  "First seen 29 Oct (no publish date known) · Last changed 25 Nov (from your sitemap)");
assert.equal(D.datesLine(null), "");

// ---- a value as the page gave it
assert.match(D.whenWords("2026-11-26T07:30:00"), /, 07:30 \(as the page wrote it\)$/);
assert.equal(D.whenWords("2024-11-05", (d) => `day ${d}`), "day 2024-11-05");

// ---- marks: the page's own and the sitemap's, else the marks its sitemap dates make (SKALD-82:
// lastmod_marks, never the raw lastmod_seen, whose first date is no update)
assert.deepEqual(D.updateMarks(page).map((c) => c.day), ["2026-11-20", "2026-11-26"]);
const mark = { day: "2026-11-01", at: "2026-11-01", sources: ["sitemap"], others: 0 };
assert.deepEqual(D.updateMarks({ lastmod_marks: [mark], lastmod_seen: [["2026-10-01", "2026-10-02"], ["2026-11-01", "2026-11-02"]] }), [mark]);
assert.deepEqual(D.updateMarks({ lastmod_seen: [["2026-11-01", "2026-11-02"]] }), []);
assert.deepEqual(D.updateMarks({ changes: [], lastmod_marks: [] }), []);
assert.deepEqual(D.updateMarks(null), []);

// ---- one mark per slot that holds an update: a day, or a stretch of days
const days = [{ day: "2026-11-19" }, { day: "2026-11-20" }, { day: "2026-11-21" }];
const svg = D.markerSvg(D.updateMarks(page), days, (i) => 10 + i * 10, 0, 100);
assert.equal((svg.match(/class="upd-mark[ "]/g) || []).length, 1);
assert.match(svg, /x1="20\.0"/);
// a mark only the sitemap gives is lighter and says so, with the other pages that day
assert.match(svg, /class="upd-mark upd-light" opacity="0\.55"/);
assert.match(svg, /<title>Your sitemap says it changed (?:Fri )?20 Nov 2026 \(sitemap only; 2 other pages the same day\)<\/title>/);
const own = D.markerSvg(D.updateMarks(page), [{ day: "2026-11-26" }], () => 5, 0, 100);
assert.match(own, /class="upd-mark"><title>Updated /);
assert.doesNotMatch(own, /upd-light/);
assert.equal(D.markWords({ day: "2026-11-01", at: "2026-11-01", sources: ["sitemap"], others: 1 }).endsWith("(sitemap only; 1 other page the same day)"), true);
assert.equal(D.markWords({ day: "2026-11-01", at: "2026-11-01", sources: ["sitemap"], others: 0 }).endsWith("(sitemap only)"), true);

// ---- the days the sitemap re-dated many pages: said once, never marked on a page
const index = { x: { page_index: { meta: { redates: [{ day: "2026-11-09", pages: 232, dated: 368 }, { day: "2026-11-25", pages: 216, dated: 368 }] } } } };
assert.equal(D.redateWords(index, "2026-11-01", "2026-11-30", (d) => d.slice(5)),
  "Your sitemap re-dated many pages at once on 11-09 (232 of 368 pages) and 11-25 (216 of 368 pages): not marked as page updates.");
assert.equal(D.redateWords(index, "2026-11-10", "2026-11-20"), "");
const many = { x: { page_index: { meta: { redates: ["01", "02", "09", "25"].map((d, i) => ({ day: `2026-11-${d}`, pages: [40, 30, 232, 216][i], dated: 368 })) } } } };
assert.equal(D.redateWords(many, null, null, (d) => d.slice(5)),
  "Your sitemap re-dated many pages at once on 4 days, the most 232 of 368 pages on 11-09: not marked as page updates.");
assert.equal(D.redateWords({ x: { page_index: { meta: {} } } }, null, null), "");
assert.equal(D.redateWords(null, null, null), "");
const buckets = [{ first: "2026-11-15", last: "2026-11-21" }, { first: "2026-11-22", last: "2026-11-28" }];
assert.equal((D.markerSvg(D.updateMarks(page), buckets, (i) => i, 0, 1).match(/upd-mark/g) || []).length, 2);
assert.equal(D.markerSvg([], days, (i) => i, 0, 1), "");

// ---- a page Skald could not read, and one that gives no date
assert.match(D.checkWords({ check: { at: "2026-11-26T06:00:00Z", outcome: "blocked", status: 403 } }), /a bot check stopped Skald's request/);
assert.match(D.checkWords({ check: { at: "2026-11-26T06:00:00Z", outcome: "not_given", status: 200 } }), /^The page gives no published or updated date/);
assert.equal(D.checkWords(page), "");

console.log("page-dates: all passed");
