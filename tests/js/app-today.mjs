// Today's part is a file of its own (SKALD-100: app_today.json beside app.json):
//   * the page asks for app.json and app_today.json at once, and puts today's live count and
//     visits back where app.json held them
//   * an older run, without app_today.json, keeps app.json's own
//   * the two-minute refresh asks for both again: app.json (unchanged: a 304) and today's
//
//   node tests/js/app-today.mjs <a site's folder from a dashboard run with a live count>
//   (tests/test_unchanged_files.py makes the folder and runs it)
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { install } from "./dom-lite.mjs";

const SITE = process.argv[2];
install();
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
globalThis.history = { state: null, pushState(_, __, hash) { location.hash = hash; }, replaceState(_, __, hash) { location.hash = hash; }, back() {}, go() {} };
location.hash = "#overview/summary?range=today";

const asked = [];
let hide = null;
globalThis.fetch = async (url) => {
  asked.push(url);
  const path = join(SITE, url.split("?")[0]);
  if ((hide && hide.test(url)) || !existsSync(path)) return { ok: false, status: 404, body: { cancel() {} } };
  const text = readFileSync(path, "utf8");
  return { ok: true, status: 200, json: async () => JSON.parse(text), body: { cancel() {} } };
};
const file = (rel) => JSON.parse(readFileSync(join(SITE, "data", rel), "utf8"));

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const D = await import(new URL("data.js", JS));

const app = file("app.json"), part = file("app_today.json");
assert.equal(app.live, undefined, "app.json holds no live count");
assert.equal(app.journeys, undefined, "app.json holds no visit");
assert.equal(part.live.state, "ok");

// ---- both asked for at once, today's put back
const s = { view: "all", tab: "overview/summary", range: "today" };
const m = await D.load(s);
const first = asked.indexOf("data/app.json"), second = asked.indexOf("data/app_today.json");
assert.ok(first >= 0 && second >= 0, "both asked for");
assert.ok(second < asked.findIndex((u) => /overview\.json/.test(u)), "today's comes with app.json, not after the other files");
assert.deepEqual(m.live, part.live);
assert.deepEqual(m.journeys, part.journeys);
assert.equal(m.liveStamp, part.live.generated_at);
assert.ok(m.byDay.size >= 1, "the days are app.json's");

// ---- the refresh asks for both again
asked.length = 0;
const next = await D.load(s, { fresh: true, previous: m });
assert.ok(asked.includes("data/app.json") && asked.includes("data/app_today.json"));
assert.deepEqual(next.live, part.live);

// ---- a pair caught between the two writes (today's part of another day): no live count
let swap = null;
const real = globalThis.fetch;
globalThis.fetch = async (url) => {
  const got = await real(url);
  if (!swap || !/app_today/.test(url) || !got.ok) return got;
  const body = await got.json();
  return { ...got, json: async () => swap(body) };
};
swap = (body) => ({ ...body, today: "2099-01-01" });
const mixed = await D.load(s, { fresh: true });
assert.equal(mixed.live, null, "another day's live count was put in");
assert.deepEqual(mixed.journeys, []);
assert.equal(D.newerStamp(m.liveStamp, mixed.liveStamp), true, "the next refresh takes the whole pair");
swap = null;

// ---- an older run: app.json's own
hide = /app_today/;
const old = await D.load(s, { fresh: true });
assert.ok(old.live == null, "no live count without its file");
assert.deepEqual(old.journeys, []);
hide = null;

console.log("app-today: all passed");
