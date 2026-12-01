// After the site's midnight, before its first count of the new day (SKALD-80,
// js/day-over.js): yesterday is never called "Today", the heading and Leads' period say
// so, and the demo (figures fixed on the day it was built) never does.
//
//   node tests/js/day-over.mjs      (tests/test_day_over_js.py runs it)
//
// Example data only.
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
const JS = new URL("../../skald/webapp/js/", import.meta.url);
const tz = await import(new URL("tz.js", JS));
tz.setZone("site", "America/New_York");
const D = await import(new URL("day-over.js", JS));
const P = await import(new URL("tabs/sa-period.js", JS));
const C = await import(new URL("tabs/common.js", JS));

// 1 Dec 2026 00:12 in New York (05:12 UTC); 30 Nov 23:58 in New York.
const AFTER = Date.parse("2026-12-01T05:12:00Z");
const BEFORE = Date.parse("2026-12-01T04:58:00Z");
const live = { state: "ok", day: "2026-11-30", from: "2026-11-30T00:00:00-05:00", generated_at: "2026-11-30T23:56:03-05:00" };
const m = { today: "2026-11-30", live, views: [] };

// ---- the site's day, in its own zone
assert.equal(tz.siteDay(AFTER), "2026-12-01");
assert.equal(tz.siteDay(BEFORE), "2026-11-30");

// ---- the files' day is over only after the site's midnight
assert.equal(D.dayOver(m, BEFORE), null);
const over = D.dayOver(m, AFTER);
assert.deepEqual(over, { was: "2026-11-30", today: "2026-12-01", last: live.generated_at });
assert.equal(D.overWords(over), "No count yet for today (1 Dec); yesterday's last count was at 23:56 EST");
assert.equal(D.todayOf(m, AFTER), "2026-12-01");
assert.equal(D.todayOf(m, BEFORE), "2026-11-30");

// ---- a reader's clock a few minutes fast does not end the day before the site's midnight
assert.equal(D.dayOver(m, Date.parse("2026-12-01T05:03:00Z")), null, "00:03: within the grace");
assert.ok(D.dayOver(m, Date.parse("2026-12-01T05:06:00Z")), "00:06: over");

// ---- no live count of that day (a paused site, an install drawn by the morning run only):
// nothing comes within minutes, so nothing is said; an older day is named
assert.equal(D.dayOver({ today: "2026-11-30", live: null }, AFTER), null);
assert.equal(D.dayOver({ today: "2026-11-30", live: { ...live, day: "2026-11-29" } }, AFTER), null);
assert.equal(D.overWords(D.dayOver({ today: "2026-11-29", live: { ...live, day: "2026-11-29", generated_at: "2026-11-29T23:58:00-05:00" } }, AFTER)),
  "No count yet for today (1 Dec); 29 Nov's last count was at 23:58 EST");

// ---- never on the demo, never without a day
assert.equal(D.dayOver({ ...m, demo: { text: "demo" } }, AFTER), null);
assert.equal(D.dayOver({}, AFTER), null);
assert.equal(D.dayOver(null, AFTER), null);

// ---- the page's own clock: these use Date.now(), so pin it past midnight
const realNow = Date.now;
Date.now = () => AFTER;
try {
  // Leads' period: 30 Nov is no longer "today, so far"
  const r = { first: "2026-11-24", last: "2026-11-30", length: 7, live: true };
  assert.equal(P.headWords(r, m), "Last 7 days: Tue 24 Nov to Mon 30 Nov");
  assert.equal(P.sentenceWords(r, m), "the last 7 days, Tue 24 Nov to Mon 30 Nov");
  const note = P.liveNote(m, {}, r, { ok: true, leads: 2 });
  assert.match(note.textContent, /No count yet for today \(1 Dec\); yesterday's last count was at 23:56 EST\. Until it comes, the period ends with Mon 30 Nov\./);
  assert.doesNotMatch(note.textContent, /Today so far/);

  // the heading of a Today page
  C.setContext(m, { view: "all" });
  assert.match(C.periodWords({ kind: "today" }), /^No count yet for today \(1 Dec\); yesterday's last count was at 23:56 EST · All pages/);
  assert.equal(C.rangeWords({ kind: "today" }), "Mon 30 Nov 2026, to its last live count");
} finally {
  Date.now = realNow;
}

// ---- before midnight, as before
Date.now = () => BEFORE;
try {
  const r = { first: "2026-11-24", last: "2026-11-30", length: 7, live: true };
  assert.equal(P.headWords(r, m), "Last 7 days: Tue 24 Nov to Mon 30 Nov (today, so far)");
  assert.match(P.liveNote(m, {}, r, { ok: true, leads: 2 }).textContent, /Today so far: 2 new leads/);
  C.setContext(m, { view: "all" });
  assert.match(C.periodWords({ kind: "today" }), /^Today, 30 Nov, 00:00 to 23:56 EST · All pages/);
  assert.equal(C.rangeWords({ kind: "today" }), "Today so far");
} finally {
  Date.now = realNow;
}

console.log("day-over: all passed");
