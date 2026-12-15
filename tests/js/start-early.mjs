// The page asks for everything at once and draws what has come (SKALD-101: data.js load
// `early`, rememberedPlan, has/need, the model's `missed`; lazy.js later):
//   * a first visit asks for app.json first; the next one asks for the files of last time
//     beside it (the browser's note, per page and view), and app.json still decides
//   * a file the note named and app.json no longer lists is dropped; one it lists and the
//     note missed is asked for then; a slim copy no longer listed: the file itself
//   * load({early}) is back once app.json (and overview.json) are in; the rest come on their
//     own, and a read of one still on its way is noted (`missed`), never taken for "none"
//   * a missing file is null when it comes; a failed one says why ("could not be built")
//   * an Overview panel waits for its own file: the Summary is drawn before realtime.json
//     comes, Right now says "Loading" and is drawn when it does
//
//   node tests/js/start-early.mjs <a site's folder from a dashboard run>
//   (tests/test_start_early.py makes the folder and runs it)
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { install } from "./dom-lite.mjs";

const SITE = process.argv[2];
install();
{
  // The charts write SVG with innerHTML; this DOM does not parse it.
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
globalThis.requestAnimationFrame = (f) => setTimeout(f, 0);
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
globalThis.history = { state: null, pushState(_, __, hash) { location.hash = hash; }, replaceState(_, __, hash) { location.hash = hash; }, back() {}, go() {} };
location.hash = "#overview/summary?range=7d";

// The server: each answer can be held back until released, and every ask is noted in order.
const asked = [];
const held = new Map();          // url -> [release]
let hold = () => false;
let change = (url, body) => body;
globalThis.fetch = async (url) => {
  asked.push(url);
  const path = join(SITE, url.split("?")[0]);
  const answer = () => {
    if (!existsSync(path)) return { ok: false, status: 404, body: { cancel() {} } };
    const body = change(url, JSON.parse(readFileSync(path, "utf8")));
    return body == null ? { ok: false, status: 404, body: { cancel() {} } }
      : { ok: true, status: 200, json: async () => body, body: { cancel() {} } };
  };
  if (!hold(url)) return answer();
  return new Promise((r) => held.set(url, [...(held.get(url) || []), () => r(answer())]));
};
const release = (test = () => true) => {
  for (const [url, fns] of [...held]) if (test(url)) { held.delete(url); fns.forEach((f) => f()); }
};
const tick = () => new Promise((r) => setTimeout(r, 0));
const nameOf = (u) => u.replace(/^data\//, "").replace(/^slim\//, "").replace(/\?.*$/, "").replace(/\.json$/, "");

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const D = await import(new URL("data.js", JS));
const { later } = await import(new URL("lazy.js", JS));
const { h } = await import(new URL("ui.js", JS));
const { TAB_RENDER } = await import(new URL("tabs/index.js", JS));

const app = JSON.parse(readFileSync(join(SITE, "data", "app.json"), "utf8"));
const s = { view: "all", tab: "overview/summary", range: "7d", tz: "", inc: "" };

// ---- a first visit: app.json first, nothing else until it is in
localStorage.removeItem?.(`skald.files:${location.pathname}:all`);
assert.equal(D.rememberedPlan("all"), null);
hold = (u) => /data\/app\.json$/.test(u);
const first = D.load(s, { early: true, fresh: true });
await tick();
assert.deepEqual(asked.map(nameOf).sort(), ["app", "app_today"], "a file asked for before app.json said which there are");
hold = () => false;
release();
const m1 = await first;
await Promise.all([...m1.lazy.wait.values()]);
const plan = D.rememberedPlan("all");
assert.deepEqual(plan.files, app.files, "the note is app.json's list");
assert.deepEqual(plan.slim, app.slim || []);
assert.equal(plan.demo, false);

// ---- the next visit: the files of last time go out beside app.json
asked.length = 0;
hold = (u) => /data\/app\.json$/.test(u);
// (fresh: a page start has nothing kept yet; this page loaded before)
const second = D.load(s, { early: true, fresh: true });
await tick();
const beside = asked.map(nameOf);
assert.deepEqual(beside.slice(0, 2).sort(), ["app", "app_today"], "app.json is not asked for first");
const firstListed = D.FIRST.filter((n) => n === "sites" || app.files.includes(n));
assert.deepEqual(beside.slice(2, 2 + firstListed.length), firstListed, "the files the Overview is drawn with are not next");
for (const n of ["overview", "leads", "conversions", "insights", "realtime", "sites"]) {
  assert.ok(beside.includes(n), `${n}.json waited for app.json`);
}
for (const n of D.LAZY) assert.ok(!beside.includes(n), `${n}.json (big) asked for with the page`);
hold = () => false;
release();
const m2 = await second;
await Promise.all([...m2.lazy.wait.values()]);
assert.equal(asked.filter((u) => /data\/insights\.json$/.test(u)).length, 1, "asked for twice");
assert.ok(D.whole(m2));
assert.ok(m2.x.insights && m2.x.leads, "a file asked for early is in the model");

// ---- app.json still decides: a file no longer listed is dropped, a new one is asked for
const listed = app.files.filter((n) => n !== "insights");
localStorage.setItem(`skald.files:${location.pathname}:all`, JSON.stringify({ files: app.files.filter((n) => n !== "campaigns"), slim: [], demo: false }));
change = (url, body) => (/data\/app\.json$/.test(url) ? { ...body, files: listed, slim: [] } : body);
asked.length = 0;
const m3 = await D.load(s, { fresh: true });
assert.ok(asked.some((u) => /data\/insights\.json$/.test(u)), "the note's file was asked for");
assert.equal(m3.x.insights, null, "a file app.json does not list is not shown");
assert.ok(asked.some((u) => /data\/campaigns\.json$/.test(u)), "a file app.json lists, the note missed");
assert.ok(m3.x.campaigns, "and it is in the model");
change = (url, body) => body;

// ---- a slim copy the last start had, no longer listed (the refresh): the file itself
// (slim copies are of big files only, which a start asks for again when the page had them)
assert.ok((app.slim || []).includes("pages"), "the run wrote no slim copy of pages.json");
const hadPages = await D.load(s, { fresh: true });
await D.need(hadPages, ["pages"]);
change = (url, body) => (/data\/app\.json$/.test(url) ? { ...body, slim: [] } : body);
asked.length = 0;
const m4 = await D.load(s, { fresh: true, previous: hadPages });
assert.ok(asked.includes("data/slim/pages.json"), "the last start's slim copy was not asked for at once");
assert.ok(asked.includes("data/pages.json"), "the file itself, as app.json says now");
assert.deepEqual(m4.x.pages, JSON.parse(readFileSync(join(SITE, "data", "pages.json"), "utf8")));
change = (url, body) => body;
localStorage.setItem(`skald.files:${location.pathname}:all`, JSON.stringify({ files: app.files, slim: app.slim || [], demo: false }));

// ---- early: back once app.json and overview.json are in; a read of the rest is noted
asked.length = 0;
hold = (u) => !/data\/(app|app_today|overview)\.json$/.test(u);
const m5 = await D.load(s, { early: true, fresh: true });
assert.ok(m5.byDay.size > 0, "app.json's days are in");
assert.ok(m5.x.overview, "overview.json is in before the model is handed out");
assert.equal(D.has(m5, ["leads"]), false);
assert.equal(D.whole(m5), false);
m5.missed.clear();
assert.equal(m5.x.leads, undefined);
assert.ok(m5.missed.has("leads"), "a read of a file on its way is noted");
assert.equal(m5.x.overview.schema_version, 1);
assert.ok(!m5.missed.has("overview"));
// need() waits for the one asked for already: no second ask.
const waited = D.need(m5, ["leads"]);
release((u) => /data\/leads\.json$/.test(u));
await waited;
assert.equal(D.has(m5, ["leads"]), true);
assert.ok(m5.x.leads);
assert.equal(asked.filter((u) => /data\/leads\.json$/.test(u)).length, 1);

// ---- a missing file, a failed file
const gone = D.need(m5, ["campaigns"]);
change = (url, body) => (/campaigns/.test(url) ? null : /insights/.test(url) ? { schema_version: 1, state: "error", error: "a test failure" } : body);
release((u) => /campaigns|insights/.test(u));
await gone;
await D.need(m5, ["insights"]);
assert.equal(m5.x.campaigns, null, "a file not there: null, never an empty one");
assert.equal(m5.failed.campaigns, undefined);
assert.equal(m5.x.insights, null);
assert.equal(m5.failed.insights, "a test failure", "a failed builder: why, for 'could not be built'");
change = (url, body) => body;

release();            // the files of the sections above
hold = () => false;

// ---- the Overview with only the files asked for first: drawn; Right now waits for its own
hold = (u) => !/data\/(app|app_today|overview)\.json$/.test(u);
const m8 = await D.load(s, { early: true, fresh: true });
const firstFiles = new RegExp(`data/(${D.FIRST.filter((n) => n !== "realtime").join("|")})\\.json$`);
release((u) => firstFiles.test(u));
await D.need(m8, D.FIRST.filter((n) => n !== "realtime"));
assert.equal(D.has(m8, ["realtime"]), false);
assert.equal(D.has(m8, ["insights"]), false, "a low file came though held");
m8.missed.clear();
const drawn = [TAB_RENDER["overview/summary"](m8, s, { first: true, changed: false })].flat(Infinity).filter(Boolean);
assert.deepEqual([...m8.missed], [], "the Summary read a file not asked for first, outside a panel that waits");
const page = h("div", null, ...drawn);
document.body.append(page);
const box = page.querySelector('[data-lazy="realtime"]');
assert.ok(box, "Right now does not wait on its own");
assert.equal(box.getAttribute("aria-busy"), "true");
assert.match(box.textContent, /Right now/);
assert.match(box.textContent, /Loading/);
assert.ok(page.querySelectorAll("section").length > 2, "the figures were not drawn meanwhile");
release((u) => /realtime/.test(u));
await D.need(m8, ["realtime"]);
for (let i = 0; i < 3; i += 1) await tick();
assert.equal(box.isConnected, false, "Right now stayed 'Loading' after its file came");
assert.equal(page.querySelector('[data-lazy="realtime"]'), null);
assert.equal(D.whole(m8), false, "the low files are still on their way");
// A model narrowed to one file (sa-pipeline.js withFile) still notes a read of one on its way.
const { withFile } = await import(new URL("tabs/sa-pipeline.js", JS));
const narrowed = withFile(m8, "leads", { schema_version: 1, narrowed: true });
m8.missed.clear();
assert.equal(narrowed.x.leads.narrowed, true);
assert.equal(narrowed.x.insights, undefined);
assert.ok(m8.missed.has("insights"), "withFile hid a read of a file on its way");
hold = () => false;
release();
await Promise.all([...m8.lazy.wait.values()]);
assert.ok(D.whole(m8));

// ---- without early, every file is in before it returns (the refresh, the export dialog)
asked.length = 0;
hold = (u) => /data\/bots\.json$/.test(u);
let done = false;
const full = D.load(s, { fresh: true }).then((m) => { done = true; return m; });
for (let i = 0; i < 5; i += 1) await tick();
assert.equal(done, false, "returned before every file was in");
hold = () => false;
release();
const m6 = await full;
assert.ok(D.whole(m6) && m6.x.bots);
m6.missed.clear();
for (const n of D.EXTRA) void m6.x[n];
assert.deepEqual([...m6.missed], []);

// ---- later() on a file the start asked for
hold = (u) => /data\/alerts\.json$/.test(u);
const m7 = await D.load(s, { early: true, fresh: true });
let built = 0;
const panel = later(m7, ["alerts"], () => { built += 1; return h("p", null, "alerts drawn"); }, "Alerts");
document.body.append(panel);
assert.equal(built, 0);
hold = () => false;
release();
await D.need(m7, ["alerts"]);
await tick();
assert.equal(built, 1);
assert.match(document.body.textContent, /alerts drawn/);

console.log("start-early: all passed");
// The Overview drawn above keeps its own timers (Right now, the clock): end here.
process.exit(0);
