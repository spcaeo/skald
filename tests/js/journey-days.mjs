// Each stored day's visits load when a period needs them (SKALD-99: data.js VISITS):
//   * a site opens with today's visits only (app.json), and no day file is asked for
//   * a tab that lists visits names "visits" (sections.js tabFiles); has/need with a state
//     fetch the period's days, once each, at an address that carries the day's version
//   * flow.js keptFor draws a day once its visits are all here; before, it is short, never 0
//   * the two-minute refresh keeps the days it has; a day stored again is fetched again
//   * the lead marks (app.json won) go on the stored days' visits
//   * the Filters list offers app.json's visitValues before any day is fetched
//   * a day file that cannot be read leaves the day short and the page drawn
//
//   node tests/js/journey-days.mjs <a site's folder from a dashboard run>
//   (tests/test_journey_files.py makes the folder and runs it)
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { install } from "./dom-lite.mjs";

const SITE = process.argv[2];
install();
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
globalThis.history = { state: null, pushState(_, __, hash) { location.hash = hash; }, replaceState(_, __, hash) { location.hash = hash; }, back() {}, go() {} };
location.hash = "#traffic/visitors?range=7d";

const asked = [];
let patchApp = null;
let fail = null;
globalThis.fetch = async (url) => {
  asked.push(url);
  if (fail && fail.test(url)) return { ok: false, status: 404, body: { cancel() {} } };
  const path = join(SITE, url.split("?")[0]);
  if (!existsSync(path)) return { ok: false, status: 404, body: { cancel() {} } };
  const text = readFileSync(path, "utf8");
  const parse = () => { const body = JSON.parse(text); return patchApp && /data\/app\.json$/.test(url.split("?")[0]) ? patchApp(body) : body; };
  return { ok: true, status: 200, json: async () => parse(), body: { cancel() {} } };
};
const dayUrls = () => asked.filter((u) => u.includes("journeys/"));
const file = (rel) => JSON.parse(readFileSync(join(SITE, "data", rel), "utf8"));

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const D = await import(new URL("data.js", JS));
const { tabFiles } = await import(new URL("sections.js", JS));
const { keptFor } = await import(new URL("flow.js", JS));

const app = file("app.json");
const DAY = "2026-10-06";
assert.deepEqual(Object.keys(app.visitDays), [DAY], "the run wrote one stored day");
const stored = file(`journeys/${DAY}.json`).journeys;

// ---- a site opens without any stored day's visits
const s = { view: "all", tab: "traffic/visitors", range: "7d" };
const m = await D.load(s);
assert.deepEqual(dayUrls(), [], "a day file was fetched with the page");
assert.deepEqual(m.journeys, [], "no live count in this run: no visit yet");
assert.equal(D.VISITS, "visits");

// ---- the tabs that list visits name them
assert.deepEqual(tabFiles("traffic/visitors", s), ["visits"]);
assert.deepEqual(tabFiles("sales/funnels", s).sort(), ["pages", "visits"]);
assert.deepEqual(tabFiles("overview/summary", s), []);
assert.deepEqual(tabFiles("traffic/sources", s), []);

// ---- has/need with a state: the period's days, once each
assert.equal(D.has(m, ["visits"], s), false);
assert.equal(D.has(m, ["visits"]), true, "without a state there is no period to ask for");
assert.equal(D.has(m, ["visits"], { ...s, range: "today" }), true, "today's visits are app.json's");
assert.deepEqual(D.visitDaysIn(m, D.rangeOf(m, { ...s, range: "custom", from: "2026-09-01", to: "2026-10-05" })), [], "a period without stored visits");
const short = keptFor(m, D.rangeOf(m, s));
assert.deepEqual(short.days, [], "a day not fetched yet is never drawn as no visits");
await Promise.all([D.need(m, ["visits"], s), D.need(m, ["visits"], s), D.needVisits(m, D.rangeOf(m, s))]);
assert.equal(dayUrls().length, 1, "asked once, however many ask");
assert.match(dayUrls()[0], new RegExp(`^data/journeys/${DAY}\\.json\\?v=${app.visitDays[DAY]}$`));
assert.equal(D.has(m, ["visits"], s), true);
assert.equal(m.journeys.length, stored.length);
assert.ok(m.journeys.every((j) => j.day === DAY));
const kept = keptFor(m, D.rangeOf(m, s));
assert.deepEqual(kept.days, [DAY], "the day's visits number its readers: drawn");
assert.equal(kept.journeys.length, m.byDay.get(DAY).readers);
await D.need(m, ["visits"], s);
assert.equal(dayUrls().length, 1, "fetched again");

// ---- the refresh keeps the days it has; a day stored again comes again
asked.length = 0;
const next = await D.load(s, { fresh: true, previous: m });
assert.deepEqual(dayUrls(), [], "the refresh fetched a day it had");
assert.equal(next.journeys.length, stored.length);
assert.equal(D.has(next, ["visits"], s), true);
patchApp = (body) => ({ ...body, visitDays: { [DAY]: "0123456789ab" } });
const moved = await D.load(s, { fresh: true, previous: next });
assert.equal(D.has(moved, ["visits"], s), false, "a new version is a new file");
await D.need(moved, ["visits"], s);
assert.match(dayUrls().at(-1), /\?v=0123456789ab$/);
patchApp = null;

// ---- the lead marks go on the stored days' visits
const seq = stored[0].seq;
patchApp = (body) => ({ ...body, won: { [`${DAY}.${seq}`]: "lead" } });
const marked = await D.load(s, { fresh: true });
await D.need(marked, ["visits"], s);
assert.equal(marked.journeys.find((j) => j.seq === seq).won, "lead");
assert.equal(marked.journeys.filter((j) => j.won).length, 1);
// the refresh keeps the day and puts the marks its own app.json has (here: none any more)
patchApp = (body) => ({ ...body, won: {} });
asked.length = 0;
const unmarked = await D.load(s, { fresh: true, previous: marked });
assert.deepEqual(dayUrls(), [], "the refresh fetched a day it had");
assert.equal(unmarked.journeys.filter((j) => j.won).length, 0);
patchApp = null;

// ---- the Filters list offers the stored days' values before any is fetched
patchApp = (body) => ({ ...body, visitValues: { ...body.visitValues, browser: ["Only In A Stored Day"] } });
const offered = await D.load(s, { fresh: true });
assert.ok(offered.options.browser.includes("Only In A Stored Day"));
assert.ok(app.visitValues.device.every((v) => offered.options.device.includes(v)));
patchApp = null;

// ---- a day file that cannot be read: the page is drawn, the day is short
fail = /journeys\//;
const broken = await D.load(s, { fresh: true });
await D.need(broken, ["visits"], s);
assert.equal(D.has(broken, ["visits"], s), true, "the page would wait for ever");
assert.deepEqual(broken.journeys, []);
assert.deepEqual(keptFor(broken, D.rangeOf(broken, s)).days, []);
fail = null;
asked.length = 0;
const again = await D.load(s, { fresh: true, previous: broken });
assert.equal(D.has(again, ["visits"], s), false, "the refresh asks again for a day that failed");

// ---- an app.json without visitDays (an older run, the demo) carries every visit itself
patchApp = (body) => { const b = { ...body, journeys: stored }; delete b.visitDays; return b; };
fail = /app_today/;     // nor its today's part beside it (SKALD-100)
const old = await D.load(s, { fresh: true });
fail = null;
assert.equal(D.has(old, ["visits"], s), true);
assert.equal(old.journeys.length, stored.length);
patchApp = null;

console.log("journey-days: all passed");
