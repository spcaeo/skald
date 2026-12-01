// The drawer follows Traffic's shared filter and never shows an uncounted day as 0 (SKALD-81):
// js/drillhead.js (the headline: the row's own figure from the row's own source), js/drillview.js
// (the filter on the crossed period, the visits and the requests; parts that cannot be split
// say so), js/tabs/tr-filter.js (a chip for an uncounted period) and the period words.
//
// What is pinned: the drawer's headline equals the Pages row for a page, with the filter off
// and on (the row and the headline drawn by the real tab and the real drawer); a value in a
// folded tail is not known, never 0; Yesterday not counted yet shows the main view's words
// and no 0 chart; a chip for it shows "-"; one-day periods read "Mon 30 Nov"; plurals.
//
//   node tests/js/drawer-filter.mjs      (tests/test_drawer_filter.py runs it)
//
// Example data only: example.com, made-up pages.
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
// charts.js draws its SVG as markup; dom-lite keeps markup as text. A stand-in <svg> child lets
// lines() wire its hover parts (the drawing itself is checked in Chrome, not here).
{
  const desc = Object.getOwnPropertyDescriptor(Element.prototype, "innerHTML");
  Object.defineProperty(Element.prototype, "innerHTML", { configurable: true, get: desc.get, set(v) {
    desc.set.call(this, v);
    if (String(v).startsWith("<svg")) {
      const svg = new Element("svg");
      svg.querySelector = () => new Element("g");
      svg.querySelectorAll = () => [];
      this.childNodes.push(svg);
      svg.parentNode = this;
    }
  } });
}
Element.prototype.showModal = function showModal() { this.open = true; };
Element.prototype.close = function close() { this.open = false; };
Element.prototype.focus = function focus() {};
globalThis.matchMedia = () => ({ matches: false, addEventListener() {}, addListener() {} });
globalThis.requestAnimationFrame = (f) => setTimeout(f, 0);
Object.defineProperty(globalThis.navigator, "clipboard", { configurable: true, value: { writeText: async () => {} } });
const JS = new URL("../../skald/webapp/js/", import.meta.url);
const S = await import(new URL("state.js", JS));
await import(new URL("sections.js", JS));
const { setContext } = await import(new URL("tabs/common.js", JS));
const pages = (await import(new URL("tabs/tr-pages.js", JS))).default;
const { sharedBar } = await import(new URL("tabs/tr-filter.js", JS));
const DV = await import(new URL("drillview.js", JS));
const H = await import(new URL("drillhead.js", JS));
const C = await import(new URL("tabs/common.js", JS));
const { REGISTRY } = await import(new URL("table.js", JS));

const go = (hash) => { location.hash = hash; return S.read(); };
const tick = (ms = 20) => new Promise((r) => setTimeout(r, ms));
const text = (x) => [x].flat(Infinity).filter(Boolean).map((e) => (typeof e === "string" ? e : e.textContent)).join(" ");

// ---- the server's compare and the page's files, stubbed
let reply = () => null;
globalThis.fetch = async (url) => {
  const body = reply(String(url));
  if (body == null) return { status: 404, ok: false, body: { cancel() {} }, headers: { get: () => "" }, json: async () => null };
  return { status: 200, ok: true, headers: { get: () => "application/json" }, json: async () => body };
};

// ---- a model: 24 to 30 Nov whole; /alternatives/ is small and in the tail on two days
const day = (d, landing, country) => ({ day: d, state: "ok", readers: 20, visits: 20, views: 30,
  by: { country, source: { Direct: 12, "Search engine": 8 }, device: { Desktop: 14, Mobile: 6 }, landing }, pages: { "/": 20, "/alternatives/": 2 }, cited_by: { ChatGPT: 1 } });
const L = (alt) => (alt == null ? { "/": 18, "(all others)": 2 } : { "/": 20 - alt, "/alternatives/": alt });
const DAYS = [
  day("2026-11-24", L(null), { SG: 2, CA: 18 }), day("2026-11-25", L(1), { SG: 3, CA: 17 }), day("2026-11-26", L(1), { SG: 2, CA: 18 }),
  day("2026-11-27", L(null), { SG: 1, CA: 19 }), day("2026-11-28", L(1), { SG: 4, CA: 16 }), day("2026-11-29", L(1), { SG: 3, CA: 17 }),
  day("2026-11-30", L(0), { SG: 2, CA: 18 }),
];
const m = { site: "example.com", stamp: "d1", today: "2026-12-01", anchor: "2026-11-30", firstDay: "2026-11-01", byDay: new Map(DAYS.map((d) => [d.day, d])),
  live: { day: "2026-12-01", state: "ok", figures: { readers: 3, by: { country: { SG: 1, CA: 2 }, landing: { "/": 3 } } } },
  journeys: [["SG", "/"], ["CA", "/"], ["CA", "/"]].map(([country, landing], i) => ({ day: "2026-12-01", start: `2026-12-01T0${i}:00:00`, country, landing, source: "Direct", device: "Desktop", trail: [{ path: landing }], pages: 1, seconds: 5 })),
  files: ["cube"], x: {}, options: { country: ["CA", "SG"] }, view: "all" };
// The server's crossed figures for Singapore: /alternatives/ had 2 visitors from SG.
const compare = { ok: true, a: { used: 7, days: 7, excluded: [], unmeasured: [] }, b: { used: 7, days: 7, excluded: [], unmeasured: [] },
  metrics: [{ key: "visitors", a: 17, b: 17 }], reconciled: true, problems: [],
  dimensions: { countries: [{ name: "SG", a: 17, b: 17 }], sources: [{ name: "Direct", a: 17, b: 17 }], devices: [{ name: "Desktop", a: 17, b: 17 }],
    browsers: [], os: [], campaigns: [], landing_pages: [{ name: "/", a: 15, b: 15 }, { name: "/alternatives/", a: 2, b: 2 }], assistants: [], pages: [], continents: [] } };
// The page's daily cube: the same page, all countries 5 over the days (more than the folded lists' 4).
const cube = { dims: ["country", "landing", "source", "assistant", "device", "visits"], cap: 300, days_kept: 90,
  days: DAYS.map((d, i) => ({ day: d.day, state: "ok", folded: false, rows: [["CA", "/", "Direct", "", "Desktop", 17],
    ...(i < 2 ? [["SG", "/alternatives/", "Direct", "", "Desktop", 1]] : i === 4 ? [["CA", "/alternatives/", "Direct", "", "Desktop", 1], ["GB", "/alternatives/", "Search engine", "", "Mobile", 1]] : i === 5 ? [["VN", "/alternatives/", "Direct", "", "Mobile", 1]] : [])] })) };
reply = (url) => (url.startsWith("api/compare") ? compare : url.endsWith("cube.json") ? cube : url.endsWith("requests.json") ? { rows: [], window_hours: 6 } : null);

/* The Pages row's visitors for a page, as the tab lists it: the landing grid's own rows (the
   ones its table, CSV and search read; dom-lite does not draw the grid's markup). */
async function rowOf(hash, path) {
  const s = go(hash);
  setContext(m, s);
  REGISTRY.length = 0;
  [pages(m, s)].flat(Infinity).filter(Boolean);
  await tick(40);
  const grid = REGISTRY.find((x) => /^Landing pages/.test(x.caption));
  assert.ok(grid, `a landing grid for ${hash}: ${REGISTRY.map((x) => x.caption).join(", ")}`);
  const rows = typeof grid.rows === "function" ? grid.rows() : grid.rows;
  const row = rows.find((x) => x.k === path || x.key === path || x.label === path);
  return row ? row.v ?? row.visitors ?? null : null;
}
/* The drawer for a page: its headline number and its whole text. */
async function drawerOf(hash) {
  const s = go(hash);
  setContext(m, s);
  const el = DV.drillView(m, s);
  await tick(40);
  const b = el.querySelector(".dd-head b");
  return { el, head: b ? Number(b.textContent.replace(/[^\d]/g, "")) : null, words: text(el.querySelector(".dd-head") || ""), all: text(el) };
}

// ---- 1. no filter: the headline is the row's own figure
{
  const row = await rowOf("#traffic/pages?range=7d", "/alternatives/");
  const d = await drawerOf("#traffic/pages?range=7d&dd=landing:%2Falternatives%2F");
  assert.equal(row, 4, "the folded day lists: 1 on 25, 26, 28 and 29 Nov");
  assert.equal(d.head, row, "the drawer's headline = the row");
  assert.match(d.words, /4\s*visitors, 24 Nov to 30 Nov/);
  assert.match(d.words, /The same figure as its row on the tab\./);
  assert.match(d.all, /Per day, 24 Nov to 30 Nov/);
  assert.match(d.all, /a trend, not the total/);
  assert.match(d.all, /The crossed figures count 5 here and the headline 4/, "the cube's other count is said, never hidden");
  assert.ok(!/can't be split/.test(d.all), "no filter: no filter notes");
}

// ---- 2. the filter on (Singapore): the headline is the filtered row's figure
{
  const row = await rowOf("#traffic/pages?range=7d&country=SG", "/alternatives/");
  const d = await drawerOf("#traffic/pages?range=7d&country=SG&dd=landing:%2Falternatives%2F");
  assert.equal(row, 2, "the server's crossed figures for Singapore");
  assert.equal(d.head, row, "the drawer's headline = the filtered row");
  assert.match(d.words, /2\s*visitors from Singapore, 24 Nov to 30 Nov/);
  assert.match(d.words, /The same figure as its row, with the filter on/);
  assert.match(d.all, /Every visitor, whatever the filter: history keeps each breakdown on its own, so this part can't be split by country, source or device/);
  assert.match(d.all, /Microsoft Clarity below gives each page's own figures for every visitor/);
  assert.match(d.all, /Over the period: 24 Nov to 30 Nov.*only the visits from Singapore/s);
  assert.match(d.all, /2\s*visits over 7 whole days/, "the crossed period keeps Singapore only (the cube's SG rows)");
  // A page read (path) has no filtered figure: said, never the whole site's.
  const p = await drawerOf("#traffic/pages?range=7d&country=SG&dd=path:%2Falternatives%2F");
  assert.equal(p.head, null);
  assert.match(p.words, /Not split by the filter: page views are not kept by country, source or device/);
}

// ---- 3. a value in a folded tail, and in a cut list: not known, never 0
{
  const keep = DAYS.map((d) => d.by.landing);
  DAYS.forEach((d) => { d.by.landing = { "/": 18, "(all others)": 2 }; });
  const d = await drawerOf("#traffic/pages?range=7d&dd=landing:%2Fquiet%2F");
  assert.equal(d.head, null);
  assert.match(d.words, /Not known for 24 Nov to 30 Nov: it is below the lists the days keep/);
  DAYS.forEach((d, i) => { d.by.landing = keep[i]; });
  const cut = await drawerOf("#traffic/pages?range=7d&dd=path:%2Fquiet%2F");
  assert.match(cut.words, /Not known/, "page views cut their tail: a page missing is not known");
  const whole = await drawerOf("#traffic/pages?range=7d&dd=country:JP");
  assert.equal(whole.head, 0, "a whole list without the value: a real 0");
}

// ---- 4. Yesterday not counted yet: the main view's words, no 0, no empty chart; the chip "-"
{
  m.today = "2026-12-02"; m.live = { ...m.live, day: "2026-12-02" };      // 1 Dec: not stored
  const d = await drawerOf("#traffic/pages?range=yesterday&dd=landing:%2Falternatives%2F");
  assert.equal(d.head, null, "no number");
  assert.match(d.words, /Yesterday, Tue 1 Dec 2026, is not counted yet\. .*no figures are shown rather than zeros/);
  assert.match(d.words, /Show today so far/);
  assert.ok(!/Per day/.test(d.all), "no per-day chart of zeros");
  const bar = sharedBar(m, go("#traffic/pages?range=yesterday&country=SG"));
  const chip = bar.querySelector('[data-f="country|SG"]');
  assert.equal(chip.querySelector(".vq-n").textContent, "-", "not 0");
  assert.match(chip.getAttribute("aria-label"), /not counted yet/);
  assert.match(text(bar), /not counted yet for this period/);
  assert.ok(!/SG\s*0|Singapore\s*0/.test(text(bar)));
  m.today = "2026-12-01"; m.live = { ...m.live, day: "2026-12-01" };
}

// ---- 4b. where the filter does not hold, and where a tab's row counts something else
{
  // A tab that does not share the filter (AI & bots): the figure for every visitor, and which tab lists it.
  const ai = await drawerOf("#ai/assistants?range=7d&country=SG&dd=landing:%2Falternatives%2F");
  assert.equal(ai.head, 4, "the filter in the address is not this tab's");
  assert.match(ai.words, /As Traffic › Pages lists it\. A row on this tab can count something else\./);
  assert.ok(!/from Singapore/.test(ai.all), "no filtered part anywhere in it");
  // A page's story is not one of the filter's views either.
  const story = await drawerOf("#traffic/pages?range=7d&country=SG&page=%2Falternatives%2F&dd=landing:%2Falternatives%2F");
  assert.equal(story.head, 4);
  // Visitors › Where visits ended counts exits: no "same as its row" there.
  const vis = await drawerOf("#traffic/visitors?range=7d&dd=path:%2Falternatives%2F");
  assert.match(vis.words, /As Traffic › Pages lists it/);
  // An assistant: the visits it sent (cited_by), as AI & bots › Assistants lists them.
  const as = await drawerOf("#ai/assistants?range=7d&dd=assistant:ChatGPT");
  assert.equal(as.head, 7, "cited_by, 1 a day");
  assert.match(as.words, /7\s*visits it sent, 24 Nov to 30 Nov.*The same figure as its row on the tab/s);
  // Places & devices: a country's row and its drawer.
  const pl = await drawerOf("#traffic/places?range=7d&dd=country:SG");
  assert.equal(pl.head, 17, "2+3+2+1+4+3+2");
  assert.match(pl.words, /The same figure as its row on the tab/);
}

// ---- 4c. Today with the filter on: the matching visits only, and no second, unfiltered line
{
  const d = await drawerOf("#traffic/pages?range=today&country=SG&dd=landing:%2F");
  assert.equal(d.head, 1, "one visit from Singapore today");
  assert.match(d.words, /1\s*visitor from Singapore, today so far/);
  assert.ok(!/Visitors, today so far/.test(d.all), "the old unfiltered today line is gone");
  const all = await drawerOf("#traffic/pages?range=today&dd=landing:%2F");
  assert.equal(all.head, 3);
  assert.equal((all.all.match(/today so far/g) || []).length >= 1, true);
  assert.ok(!/Visitors, today so far/.test(all.all), "said once, in the headline");
}

// ---- 5. words: one day, plurals
{
  assert.equal(H.spanWords({ kind: "history", first: "2026-11-30", last: "2026-11-30" }), "Mon 30 Nov");
  assert.equal(H.spanWords({ kind: "history", first: "2026-11-24", last: "2026-11-30" }), "24 Nov to 30 Nov");
  assert.equal(H.spanWords({ kind: "today" }), "today so far");
  assert.equal(H.spanWords({ kind: "history", inc: true, first: "2026-11-25", last: "2026-12-01" }), "25 Nov to today (so far)");
  const one = await drawerOf("#traffic/pages?range=yesterday&dd=landing:%2Falternatives%2F");
  assert.match(one.words, /^\s*0\s*visitors, Mon 30 Nov|^\s*0\s*visitors, Mon 30 Nov/, "30 Nov: a real 0 (the day's whole list has the page at 0)");
  assert.match(one.all, /Per day, Mon 30 Nov/);
  assert.ok(!/30 Nov to 30 Nov/.test(one.all));
  setContext(m, go("#traffic/pages?range=yesterday"));
  m.today = "2026-12-02";
  assert.match(C.periodWords({ kind: "history", first: "2026-12-01", last: "2026-12-01", length: 1, days: [] }, { complete: false, ok: 0 }), /not counted yet/);
  assert.match(C.periodWords({ kind: "history", first: "2026-11-24", last: "2026-11-30", length: 7, days: [] }, { complete: false, ok: 0 }), /no whole day recorded yet/);
  assert.match(C.periodWords({ kind: "history", first: "2026-11-24", last: "2026-11-30", length: 7, days: [] }, { complete: false, ok: 1 }), /1 whole day recorded, 6 not/);
  m.today = "2026-12-01";
}
console.log("drawer filter: all passed");
