// SKALD-71: Microsoft Clarity in the page drawer (js/tabs/page-clarity.js), against answers
// shaped as yourtools/clarity_page.py gives them (no network):
//  - one row per day Skald asked and per address Clarity gave (the address column only when
//    the page has more than one address); a day not asked says so, never 0; a day Clarity did
//    not list the page says so, and that its list may be cut at 1,000 pages
//  - "Counted from: Microsoft Clarity", the heatmaps, recordings and dashboard links (new tab),
//    or, without the project's ID, where to add it
//  - withheld: the plain line only; not connected or a failed answer: no section at all
//  - more than 15 rows: the first 15 show and the table scrolls (its header stays on top)
//  - the page story (?page=) shows the same block, so a page opened from any list reaches it
//  - SKALD-111: each address has copy and open with the whole address; the same path on other
//    addresses (localhost, previews), left out by the server, is said in one note
//
//   node tests/js/page-clarity.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
const SITE = "example.com";
Object.assign(globalThis.location, { origin: "https://app.example.com", pathname: `/traffic/${SITE}/` });
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
const tick = (ms = 20) => new Promise((r) => setTimeout(r, ms));

const f = (name, label, value) => ({ name, label, value });
const PAGE = {
  ok: true, tool: "clarity", name: "Microsoft Clarity", counted_from: "Counted from: Microsoft Clarity",
  path: "/pricing", address: "/pricing/", connected: true, on: true, first: "2026-11-28", last: "2026-12-02",
  links: { dashboard: "https://clarity.microsoft.com/projects/view/abcd1234ef/dashboard",
    heatmaps: "https://clarity.microsoft.com/projects/view/abcd1234ef/heatmaps",
    recordings: "https://clarity.microsoft.com/projects/view/abcd1234ef/recordings" },
  days: [
    { day: "2026-12-02", asked: true, top_rows: false, not_listed: false, rows: [
      { address: "https://example.com/pricing/", figures: [f("Traffic.totalSessionCount", "Sessions", 1150), f("RageClickCount.subTotal", "Rage clicks: sub total", 12)] },
      { address: "https://example.com/pricing/?utm_source=news", figures: [f("Traffic.totalSessionCount", "Sessions", 50)] }] },
    { day: "2026-12-01", asked: false },
    { day: "2026-11-30", asked: true, top_rows: true, not_listed: true, rows: [] },
    { day: "2026-11-29", asked: true, top_rows: false, not_listed: true, rows: [] },
  ] };
let answer = PAGE;
const asked = [];
globalThis.fetch = async (path) => {
  asked.push(path);
  const reply = (data, st = 200) => ({ ok: st < 300, status: st, json: async () => structuredClone(data), headers: { get: () => null } });
  if (String(path).startsWith("integrations/yourtools/page?")) return reply(answer, answer.ok ? 200 : 400);
  return reply({ ok: false, error: "not found" }, 404);
};

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const { ME } = await import(new URL("access.js", JS));
Object.assign(ME, { mode: "sessions", role: "viewer", user: "viewer@example.com" });
const P = await import(new URL("tabs/page-clarity.js", JS));

const draw = async (path = "/pricing") => {
  const box = P.pageClarity({}, path);
  if (box) document.body.append(box);
  await tick(40);
  return box;
};

// ---- the asking: the page's path, the days
let box = await draw();
assert.equal(asked.at(-1), "integrations/yourtools/page?tool=clarity&path=%2Fpricing&days=14");
assert.ok(box.querySelector(".sub").textContent.startsWith("Counted from: Microsoft Clarity."));
assert.ok(box.querySelector(".sub").textContent.includes("Never added to Skald's figures"));
assert.ok(box.textContent.includes("Clarity lists this page as /pricing/."));

// ---- the table: each day and address; columns in Clarity's order; gaps said, never 0
const heads = box.querySelectorAll("thead th").map((th) => th.textContent);
assert.deepEqual(heads, ["Day", "Address", "Sessions", "Rage clicks: sub total"]);
const rows = box.querySelectorAll("tbody tr").map((tr) => tr.querySelectorAll("th, td").map((c) => c.textContent));
assert.deepEqual(rows[0], ["2 Dec", "/pricing/", "1,150", "12"]);
assert.deepEqual(rows[1], ["2 Dec", "/pricing/?utm_source=news", "50", "-"]);
assert.equal(box.querySelectorAll("tbody td.yt-dim")[1].getAttribute("title"), "https://example.com/pricing/?utm_source=news", "the whole address on hover");
assert.equal(P.local("https://example.com"), "/");
const cell = box.querySelectorAll("tbody td.yt-dim")[1];
assert.ok(cell.querySelector(".ua-copy") && cell.querySelector(".ua-open"), "copy and open on the address");
assert.equal(cell.querySelector(".ua-open").getAttribute("href"), "https://example.com/pricing/?utm_source=news");
assert.equal(box.querySelectorAll(".dd-clarity-other").length, 0, "nothing left out: no note");
assert.deepEqual(rows[2], ["1 Dec", "Not asked that day: no figures, never 0"]);
assert.ok(rows[3][1].includes("cut at 1,000 pages"), rows[3][1]);
assert.equal(rows[4][1], "Not in Clarity's list that day");

// ---- the links: Clarity's own pages, in a new tab
const links = box.querySelectorAll(".dd-clarity-links a");
assert.deepEqual(links.map((a) => a.textContent), ["Open heatmaps in Clarity", "Recordings", "Clarity dashboard"]);
assert.equal(links[0].getAttribute("href"), PAGE.links.heatmaps);
assert.ok(links.every((a) => a.getAttribute("target") === "_blank" && a.getAttribute("rel").includes("noopener")));
assert.ok(box.textContent.includes("pick /pricing/"));
box.remove();

assert.ok(!box.querySelector(".dd-clarity-scroll").classList.contains("long"), "5 rows: no scrolling");
assert.equal(box.querySelectorAll(".dd-clarity-more").length, 0);
box.remove();

// ---- more than 15 rows: the first 15 show and the table scrolls, its header on top; all rows kept
const many = Array.from({ length: 20 }, (_, i) => ({ day: `2026-11-${String(30 - i).padStart(2, "0")}`, asked: true, top_rows: false, not_listed: false,
  rows: [{ address: "https://example.com/pricing/", figures: [f("Traffic.totalSessionCount", "Sessions", 100 + i)] }] }));
answer = { ...PAGE, path: "/pricing/", days: many };
box = await draw("/pricing/");
assert.equal(P.ROWS, 15);
assert.ok(box.querySelector(".dd-clarity-scroll").classList.contains("long"), "20 rows: the table scrolls");
assert.equal(box.querySelectorAll("tbody tr").length, 20, "every row is there, the rest a scroll away");
assert.equal(box.querySelector(".dd-clarity-more").textContent, "20 rows: the first 15 show; scroll the table for the rest. The column names stay on top.");
box.remove();

// ---- one address only: no address column
answer = { ...PAGE, address: "/pricing/", path: "/pricing/", days: [PAGE.days[0]].map((d) => ({ ...d, rows: [d.rows[0]] })) };
box = await draw("/pricing/");
assert.deepEqual(box.querySelectorAll("thead th").map((th) => th.textContent), ["Day", "Sessions", "Rage clicks: sub total"]);
box.remove();

// ---- without the project's ID: where to add it
answer = { ...PAGE, links: { dashboard: null, heatmaps: null, recordings: null } };
box = await draw();
assert.equal(box.querySelectorAll(".dd-clarity-links a").length, 0);
assert.deepEqual(box.querySelectorAll("a").filter((a) => !a.classList.contains("ua-open")).map((a) => [a.getAttribute("href"), a.textContent]), [["#settings/site/leads?tool=clarity", "Settings › Leads & tools"]]);
box.remove();

// ---- SKALD-111: rows from other addresses, left out by the server: one note naming them
answer = { ...PAGE, left_out: { rows: 2, hosts: ["192.0.2.67:3012", "localhost:3012"] } };
box = P.pageClarity({ site: SITE }, "/pricing");
document.body.append(box);
await tick(40);
assert.equal(box.querySelector(".dd-clarity-other").textContent,
  "2 rows from other addresses (192.0.2.67:3012, localhost:3012) left out: Clarity recorded them on addresses other than example.com.");
box.remove();

// ---- nothing answered yet
answer = { ...PAGE, days: [{ day: "2026-12-02", asked: false }] };
box = await draw();
assert.ok(box.textContent.includes("Clarity has not answered yet: Skald asks once a day."));
box.remove();

// ---- withheld: the plain line only
answer = { ...PAGE, withheld: "Withheld: Skald's recheck did not match.", days: undefined };
box = await draw();
assert.equal(box.querySelector(".msg.err").textContent, "Withheld: Skald's recheck did not match.");
assert.equal(box.querySelectorAll("table").length, 0);
box.remove();

// ---- not connected, or a failed answer: no section
answer = { ok: true, path: "/pricing", connected: false };
box = await draw();
assert.equal(box.parentNode, null, "not connected: not drawn");
answer = { ok: false, error: "nope" };
box = await draw();
assert.equal(box.parentNode, null, "a failed answer: not drawn");
assert.equal(P.pageClarity({}, "not-a-path"), null);

// ---- the page story (?page=, from Pages by publish date) has the same block, even when the
//      stored days hold nothing for the page
answer = PAGE;
const St = await import(new URL("tabs/pagestory.js", JS));
const parts = St.pageStory({ files: [], days: [], byDay: new Map(), anchor: "2026-12-02", x: {} }, { page: "/pricing" });
const story = parts[parts.length - 1];
document.body.append(story);
await tick(60);
assert.ok(story.textContent.includes("Nothing was recorded for /pricing"), story.textContent.slice(0, 200));
assert.equal(story.querySelectorAll(".dd-clarity").length, 1, "the Clarity block on the page story");
assert.equal(story.querySelectorAll(".dd-clarity-links a")[0].getAttribute("href"), PAGE.links.heatmaps);
story.remove();

console.log("page-clarity: all passed");
process.exit(0);
