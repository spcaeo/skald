// SKALD-55: Google Analytics' figures on Overview (js/tabs/ov-tools.js),
// against an answer shaped as yourtools/api.py gives it (no network):
//  - the card: a share reads as a percent, seconds as minutes, each figure's change against
//    the tool's own 28 days before ("previous"), a share's in points; Today's card says the
//    figures are the tool's own days, never today's; "All figures from Google Analytics" only
//    when the tool gave a table
//  - SKALD-111: "All figures" is a link to the tool's own page (#overview/tools?yt=ga4,
//    tests/js/tool-page.mjs), no longer a drawer; the drawer's old address opens that page
//
//   node tests/js/ga-figures.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
const SITE = "example.com";
Object.assign(globalThis.location, { origin: "https://app.example.com", pathname: `/traffic/${SITE}/` });
Element.prototype.showModal = function showModal() { this.open = true; };
Element.prototype.close = function close() { this.open = false; };
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
const tick = (ms = 20) => new Promise((r) => setTimeout(r, ms));

const fig = (name, label, value, dim = null, rank = null, unit) => ({ name, label, value, dim, rank, ...(unit ? { unit } : {}) });
const table = (title, rows, tot) => ({ title, start: "2026-10-27", end: "2026-11-23", flags: [], figures: [
  fig("sessions", "Sessions", tot[0]), fig("keyEvents", "Key events", tot[1]),
  ...rows.flatMap(([dim, s, k], i) => [fig("sessions", "Sessions", s, dim, i), fig("keyEvents", "Key events", k, dim, i)])] });
const GA = { id: "ga4", name: "Google Analytics", state: "answering", pill: "good", words: "Answering", ago: "2 h ago",
  counted_from: "Counted from: Google Analytics",
  period: { start: "2026-10-27", end: "2026-11-23", note: "the property's own days, America/New_York" },
  headline: [fig("sessions", "Sessions", 1234), fig("totalUsers", "Users", 980), fig("newUsers", "New users", 812),
    fig("engagementRate", "Engagement rate", 0.5680713128, null, null, "share"),
    fig("averageSessionDuration", "Average session", 94.27, null, null, "seconds"), fig("keyEvents", "Key events", 37)],
  before: { sessions: 1100, totalUsers: 980, newUsers: null, engagementRate: 0.5436363636, averageSessionDuration: 88.4, keyEvents: 0 },
  before_period: { start: "2026-09-29", end: "2026-10-26" },
  reports: {
    totals: { title: "Totals", start: "2026-10-27", end: "2026-11-23", flags: ["Thresholded: Google hid some small numbers"], figures: [
      fig("sessions", "Sessions", 1234), fig("engagementRate", "Engagement rate", 0.5680713128, null, null, "share"), fig("keyEvents", "Key events", 37)] },
    previous: { title: "The 28 days before", start: "2026-09-29", end: "2026-10-26", flags: [], figures: [
      fig("sessions", "Sessions", 1100), fig("engagementRate", "Engagement rate", 0.5436363636, null, null, "share"), fig("keyEvents", "Key events", 0)] },
    landing: table("Landing pages", [["/", 512, 9], ["/pricing/", 201, 14]], [1234, 37]),
    events: { title: "Events, key events first", start: "2026-10-27", end: "2026-11-23", flags: [], figures: [
      fig("keyEvents", "Key events", 37), fig("eventCount", "Events", 6420),
      fig("keyEvents", "Key events", 22, "generate_lead", 0), fig("eventCount", "Events", 22, "generate_lead", 0)] },
    channels: { ...table("Channels", [["Organic Search", 610, 21], ["Direct", 402, 9]], [1234, 37]), flags: ["Sampled: Google counted part of the data"] },
  } };
let figures = { ok: true, site: SITE, tools: [GA], connected: 1 };
let asked = 0, refuse = false;
globalThis.fetch = async (path) => {
  const answer = (data, st = 200) => ({ ok: st < 300, status: st, json: async () => structuredClone(data), headers: { get: () => null } });
  if (path === "integrations/yourtools/figures") { asked += 1; return refuse ? answer({ ok: false, error: "You are not a member here." }, 403) : answer(figures); }
  return answer({ ok: false, error: "not found" }, 404);
};

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const { ME } = await import(new URL("access.js", JS));
Object.assign(ME, { mode: "sessions", role: "viewer", user: "viewer@example.com" });
const T = await import(new URL("tabs/ov-tools.js", JS));
const { h } = await import(new URL("ui.js", JS));
const { read: readState } = await import(new URL("state.js", JS));
const dialog = () => document.body.querySelectorAll("dialog").filter((d) => d.open).pop();
history.replaceState(null, "", "#overview/summary");

// ---- the words: a share, seconds, a count; a change in percent, a share's in points
assert.equal(T.said(0.5680713128, "share"), "56.8%");
assert.equal(T.said(94.27, "seconds"), "1m 34s");
assert.equal(T.said(42, "seconds"), "42s");
assert.equal(T.said(null, "share"), "Not given");
assert.deepEqual(T.change(1234, 1100), { dir: "up", text: "+12%" });
assert.deepEqual(T.change(0.5680713128, 0.5436363636, "share"), { dir: "up", text: "+2.4 pts" });
assert.deepEqual(T.change(90, 100), { dir: "down", text: "−10%" });
assert.equal(T.change(37, 0), null, "nothing before: no percent");
assert.equal(T.change(812, null), null, "not given before: no change");

// ---- the card on a period: the units, the changes, the button
let card = T.toolsCard();
await tick(40);
let line = card.querySelector(".yt-line");
assert.deepEqual(line.querySelectorAll(".yt-fig b").map((b) => b.textContent), ["1,234", "980", "812", "56.8%", "1m 34s", "37"]);
assert.deepEqual(line.querySelectorAll(".yt-chg").map((c) => c.textContent), ["▲ +12%", "0%", "▲ +2.4 pts", "▲ +6.6%"]);
assert.ok(line.querySelector(".yt-chg.up").getAttribute("title").includes("2026-09-29 to 2026-10-26"), "the days compared, on hover");
assert.ok(line.textContent.includes("Changes: against its own 2026-09-29 to 2026-10-26"));
assert.ok(!card.classList.contains("yt-today"));
const open = line.querySelector(".yt-open");
assert.equal(open.textContent, "All figures from Google Analytics");

// ---- "All figures": a link to the tool's own page (SKALD-111); the drawer's old link opens it
assert.equal(open.tagName, "A");
assert.match(open.getAttribute("href"), /^#overview\/tools\?(.*&)?yt=ga4/);
const { resolve } = await import(new URL("routes.js", JS));
assert.deepEqual(resolve("overview/summary", {}, new URLSearchParams("range=7d&ytool=ga4")),
  { tab: "overview/tools", patch: { yt: "ga4", ytool: "" }, moved: true }, "the old drawer link opens the page");
assert.deepEqual(resolve("overview/tools/clarity", {}, new URLSearchParams("")), { tab: "overview/tools", patch: { yt: "clarity" }, moved: true });
assert.deepEqual(resolve("overview/tools", {}, new URLSearchParams("yt=ga4")), { tab: "overview/tools", patch: {}, moved: false });
history.replaceState(null, "", "#overview/summary");

// ---- Overview › Today: the same card, saying whose days these are (the kept answer, SKALD-114)
card = T.toolsCard(null, { today: true });
assert.ok(card.classList.contains("yt-today"));
assert.ok(card.querySelector(".td-sub").textContent.includes("never today's"));
assert.ok(card.classList.contains("td-card"), "a card as Today's others");
assert.equal(card.querySelectorAll(".sheet").length, 0, "no card inside the card");
assert.ok(card.querySelector(".yt-t .ui-help"), "the ? beside the title");
assert.ok(card.querySelector("a.yt-open"));

// ---- no table beyond the totals (an older answer): no button; withheld: no figure, no button
figures = { ok: true, site: SITE, tools: [{ ...GA, before: undefined, before_period: undefined, reports: { totals: GA.reports.totals } }] };
T.forgetFigures();
card = T.toolsCard();
await tick(40);
assert.equal(card.querySelectorAll(".yt-open").length, 0);
assert.equal(card.querySelectorAll(".yt-chg").length, 0, "no days before: no change");
figures = { ok: true, site: SITE, tools: [{ ...GA, withheld: "Withheld: Skald's recheck did not match.", headline: [] }] };
T.forgetFigures();
card = T.toolsCard();
await tick(40);
assert.equal(card.querySelectorAll(".yt-open").length, 0);

// ---- SKALD-114: the card's answer has each table without its rows (yourtools/api.py light())
const light = (t) => ({ ...t, reports: Object.fromEntries(Object.entries(t.reports).map(([k, r]) => {
  const { figures: rows, ...rest } = r;
  return [k, { ...rest, rows: rows.length }];
})) });
figures = { ok: true, site: SITE, tools: [light(GA)], connected: 1 };
T.forgetFigures();
asked = 0;
card = T.toolsCard();
assert.equal(card.children.length, 0, "nothing kept yet: the card waits for its answer");
await tick(40);
assert.equal(asked, 1);
line = card.querySelector(".yt-line");
assert.deepEqual(line.querySelectorAll(".yt-fig b").map((b) => b.textContent), ["1,234", "980", "812", "56.8%", "1m 34s", "37"], "the headline, as before");
assert.deepEqual(line.querySelectorAll(".yt-chg").map((c) => c.textContent), ["▲ +12%", "0%", "▲ +2.4 pts", "▲ +6.6%"], "the changes, as before");
assert.ok(line.textContent.includes("Sampled: Google counted part of the data"), "what the tool said about a table, without its rows");
assert.equal(line.querySelector(".yt-open").textContent, "All figures from Google Analytics", "rows: still more to see");
assert.equal(T.hasMore({ reports: { totals: { rows: 9 }, pages: { rows: 0 } } }), false, "no rows beyond the totals: nothing more");
assert.equal(T.hasMore({ reports: { totals: { rows: 9 }, pages: { rows: 3 } } }), true);

// a period click: the kept answer, drawn at once with the page, nothing asked
card = T.toolsCard();
assert.deepEqual(card.querySelectorAll(".yt-fig b").map((b) => b.textContent).slice(0, 2), ["1,234", "980"], "drawn at once");
await tick(40);
assert.equal(asked, 1, "not asked again within KEEP_MS");
card = T.toolsCard(null, { today: true });
assert.ok(card.classList.contains("yt-today") && card.querySelector(".yt-line"), "Today draws it at once too");

// older than KEEP_MS: drawn at once, asked again quietly; a new answer redraws, the same one does not
const realNow = Date.now;
Date.now = () => realNow() + T.KEEP_MS + 1000;
card = T.toolsCard();
const first = card.querySelector(".yt-line");
await tick(40);
assert.equal(asked, 2, "asked again once old");
assert.equal(card.querySelector(".yt-line"), first, "the same answer: left as drawn");
figures = { ok: true, site: SITE, tools: [light({ ...GA, headline: [{ name: "sessions", label: "Sessions", value: 1300 }] })], connected: 1 };
Date.now = () => realNow() + 3 * T.KEEP_MS;
card = T.toolsCard();
assert.equal(card.querySelector(".yt-fig b").textContent, "1,234", "the kept answer first");
await tick(40);
assert.equal(card.querySelector(".yt-fig b").textContent, "1,300", "then the newer one");

// a refusal (signed out, no longer a member): the card goes, and nothing is kept
refuse = true;
Date.now = () => realNow() + 5 * T.KEEP_MS;
const box = h("div", null, card = T.toolsCard());
await tick(40);
assert.equal(box.children.length, 0, "the card goes");
refuse = false;
card = T.toolsCard();
assert.equal(card.children.length, 0, "nothing kept after a refusal");
await tick(40);
assert.ok(card.querySelector(".yt-line"));

// a failed re-ask (the network, a deploy's 502): the drawn card stays, the next draw asks again
let fail = false;
const realFetch = globalThis.fetch;
globalThis.fetch = async (path, o) => (fail && path === "integrations/yourtools/figures"
  ? (asked += 1, { ok: false, status: 502, json: async () => { throw new Error("not JSON"); }, headers: { get: () => null } })
  : realFetch(path, o));
fail = true;
Date.now = () => realNow() + 7 * T.KEEP_MS;
const stays = h("div", null, card = T.toolsCard());
await tick(40);
assert.equal(stays.children.length, 1, "a drawn card stays when a re-ask fails");
assert.ok(card.querySelector(".yt-line"));
const n = asked;
card = T.toolsCard();
assert.ok(card.querySelector(".yt-line"), "still drawn at once");
await tick(40);
assert.equal(asked, n + 1, "and asked again");
fail = false;
globalThis.fetch = realFetch;

// quick clicks before the first answer share one question
T.forgetFigures();
const shared = asked;
const cards = [T.toolsCard(), T.toolsCard(), T.toolsCard(null, { today: true })];
await tick(40);
assert.equal(asked, shared + 1, "one question for three draws");
assert.ok(cards.every((c) => c.querySelector(".yt-line")), "each card filled");

// forgotten while a question is on its way (a POST in Settings): that answer is not kept
T.forgetFigures();
const slow = asked;
card = T.toolsCard();
T.forgetFigures();
await tick(40);
assert.equal(asked, slow + 2, "asked again after the forget");
card = T.toolsCard();
assert.ok(card.querySelector(".yt-line"), "the newer answer is kept");

// another site's page: its own answer, never this one's
Date.now = realNow;
const before = asked;
location.pathname = "/traffic/other.example.com/";
card = T.toolsCard();
assert.equal(card.children.length, 0, "another site: nothing kept for it");
await tick(40);
assert.equal(asked, before + 1);
location.pathname = `/traffic/${SITE}/`;

console.log("ga-figures: all passed");
process.exit(0);
