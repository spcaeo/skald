// SKALD-109: the UI/UX sweep's fixes that live in JS, run in node (no network):
//  - a tool's "all its figures" drawer: a long report draws its first 50 rows, then
//    "Show all (N)" / "Show fewer"; the row's name is a th.yt-dim (wrapped by the CSS)
//  - the page drawer's Clarity days: an address on another host (a developer's localhost)
//    keeps its host, the site's own address shows short
//  - Events: the days left out, each reason said once, runs of days as "16–26 Nov"
//  - "Before: not measured": a period before that is only partly measured says so
//  - the loading outline: its words, role=status, a few bars
//
//   node tests/js/ui-sweep-109.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
const SITE = "example.com";
Object.assign(globalThis.location, { origin: "https://app.example.com", pathname: `/traffic/${SITE}/` });
Element.prototype.showModal = function showModal() { this.open = true; };
Element.prototype.close = function close() { this.open = false; };
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });

const APP = "../../skald/webapp/js";
const D = await import(`${APP}/tabs/ov-tools-drawer.js`);
const PC = await import(`${APP}/tabs/page-clarity.js`);
const EV = await import(`${APP}/tabs/events.js`);
const PD = await import(`${APP}/period-dates.js`);
const SK = await import(`${APP}/ui/skeleton.js`);

const all = (el, sel) => [...el.querySelectorAll(sel)];
const text = (el) => el.textContent.replace(/\s+/g, " ").trim();

// ---- the tool drawer: 120 rows → the first 50, then all, then back
{
  const fig = (name, label, value, dim = null, rank = null) => ({ name, label, value, dim, rank });
  const rows = Array.from({ length: 120 }, (_, i) => [`https://${SITE}/page-${i}/?cta=${"x".repeat(200)}`, 120 - i]);
  const t = { id: "clarity", name: "Microsoft Clarity", counted_from: "Counted from: Microsoft Clarity", pill: "good", words: "Answering", ago: "1 h ago",
    period: { start: "2026-12-13", end: "2026-12-14" },
    reports: { pages: { title: "Pages", flags: [], figures: [fig("views", "Views", 7000), ...rows.map(([dim, v], i) => fig("views", "Views", v, dim, i))] } } };
  const body = document.createElement("div");
  body.append(...D.toolFigures(t));
  const sec = body.querySelector('[data-report="pages"]');
  assert.equal(D.SHOWN, 50);
  assert.equal(all(sec, "tbody tr").length, 50, "the first 50 rows");
  assert.equal(all(sec, 'tbody th.yt-dim[scope="row"]').length, 50, "the row's name is a th.yt-dim");
  const btn = sec.querySelector("button.yt-more");
  assert.ok(btn, "a Show all button");
  assert.equal(text(btn), "Show all (120)");
  assert.equal(btn.getAttribute("aria-expanded"), "false");
  assert.equal(btn.getAttribute("aria-label"), "Show all 120 pages", "each report's button names its table");
  assert.match(text(sec.querySelector(".note")), /^The top 120 rows, in the order Microsoft Clarity gave them \(the first 50 until you show all\); the total is the one Microsoft Clarity gave/);
  btn.dispatchEvent(new Event("click"));
  assert.equal(all(sec, "tbody tr").length, 120, "all rows");
  assert.equal(text(btn), "Show fewer");
  assert.equal(btn.getAttribute("aria-expanded"), "true");
  assert.equal(btn.getAttribute("aria-label"), "Show fewer pages");
  assert.equal(text(sec.querySelector("tbody tr th")), rows[0][0], "the tool's own order");
  btn.dispatchEvent(new Event("click"));
  assert.equal(all(sec, "tbody tr").length, 50, "back to 50");
  assert.ok(sec.querySelector("tfoot"), "the tool's own total stays");
  // A short report: no button.
  const t2 = { ...t, reports: { pages: { title: "Pages", flags: [], figures: [fig("views", "Views", 3, "/a", 0)] } } };
  const b2 = document.createElement("div");
  b2.append(...D.toolFigures(t2));
  assert.equal(b2.querySelector("button.yt-more"), null);
  assert.doesNotMatch(text(b2.querySelector(".note")), /until you show all/);
}

// ---- the page drawer's Clarity days: another host keeps its host
{
  const days = [{ day: "2026-12-14", asked: true, rows: [
    { address: "http://localhost:3012/", figures: [] },
    { address: `https://${SITE}/`, figures: [] },
    { address: `https://${SITE}/?utm_source=news`, figures: [] }] }];
  assert.equal(PC.ownHost(days), SITE);
  // A tie (one row each, the developer's first): the site's name decides, www. or not.
  const tie = [{ day: "2026-12-14", asked: true, rows: [{ address: "http://localhost:3012/", figures: [] }, { address: `https://www.${SITE}/`, figures: [] }] }];
  assert.equal(PC.ownHost(tie, SITE), `www.${SITE}`);
  assert.equal(PC.ownHost(tie, `www.${SITE}`), `www.${SITE}`);
  assert.equal(PC.ownHost(tie), "localhost:3012", "no site name: the majority, first on a tie");
  assert.equal(PC.shown("http://localhost:3012/", SITE), "localhost:3012/");
  assert.equal(PC.shown(`https://${SITE}/?utm_source=news`, SITE), "/?utm_source=news");
  assert.equal(PC.shown(`https://${SITE}/`, ""), "/", "no host known: the short address");
  const trs = PC.dayRows(days, [{ name: "views", label: "Views" }], true, SITE);
  assert.deepEqual(trs.map((tr) => text(tr.querySelector("td.yt-dim"))), ["localhost:3012/", "/", "/?utm_source=news"]);
  assert.equal(trs[0].querySelector("td.yt-dim").getAttribute("title"), "http://localhost:3012/", "the whole address on hover");
}

// ---- Events: the days left out, each reason once
{
  const d = (day, state) => ({ day, state });
  const days = [...Array.from({ length: 11 }, (_, i) => d(`2026-11-${String(16 + i).padStart(2, "0")}`, "withheld")),
    d("2026-12-13", "withheld"), d("2026-12-01", "ok"), d("2026-12-05", "missing"), d("2026-11-30", "withheld"), d("2026-12-01", "ok")];
  assert.deepEqual(EV.dayRuns(["2026-11-30", "2026-12-01", "2026-12-02"]), ["30 Nov–2 Dec"]);
  assert.deepEqual(EV.dayRuns(["2026-12-13", "2026-11-17", "2026-11-16"]), ["16–17 Nov", "13 Dec"]);
  assert.deepEqual(EV.dayRuns(["2026-12-30", "2026-12-31", "2027-01-01"]), ["30 Dec 2026–1 Jan 2027"], "across a year");
  assert.deepEqual(EV.dayRuns(["2026-12-13", "2026-12-13"]), ["13 Dec"], "a day twice is said once");
  const words = EV.leftOutWords(days);
  assert.equal(words, "Left out (did not pass the checks): 16–26 Nov, 30 Nov, 13 Dec; left out (not collected): 5 Dec.");
  assert.equal((words.match(/did not pass the checks/g) || []).length, 1, "the reason once");
  assert.equal(EV.leftOutWords([d("2026-12-01", "ok")]), null);
}

// ---- "Before: not measured": partly measured says so
{
  const s = { range: "30d" };
  const r = { first: "2026-11-15", last: "2026-12-14", kind: "history", length: 30 };
  const partly = PD.notMeasuredWords(r, s, { firstWhole: "2026-10-27", site: SITE, firstDay: "2026-10-27" });
  assert.match(partly, /^Before: not measured\. 16 Oct–14 Nov is only partly measured \(example\.com is measured from 27 Oct\), so there is nothing to compare with yet\./);
  assert.doesNotMatch(partly, /was before/);
  const before = PD.notMeasuredWords(r, s, { firstWhole: "2026-11-20", site: SITE, firstDay: "2026-11-20" });
  assert.match(before, /16 Oct–14 Nov was before example\.com was measured \(measured from 20 Nov\)/);
  // The site measured from the first day of B, or earlier, with a day not collected in B.
  for (const fd of ["2026-10-16", "2026-10-01"]) {
    const gap = PD.notMeasuredWords(r, s, { firstWhole: fd, site: SITE, firstDay: fd });
    assert.match(gap, /^Before: not measured\. 16 Oct–14 Nov has days that were not collected, so there is nothing to compare with yet\./, fd);
    assert.doesNotMatch(gap, /was before|partly/, fd);
  }
  // The site measured from the last day of B: partly.
  assert.match(PD.notMeasuredWords(r, s, { firstWhole: "2026-11-14", site: SITE, firstDay: "2026-11-14" }), /only partly measured/);
  const custom = PD.notMeasuredWords({ ...r, kind: "custom" }, { range: "custom" }, { firstWhole: "2026-10-27", site: SITE, firstDay: "2026-10-27" });
  assert.match(custom, /The days before that period were not all measured \(measured from 27 Oct\)/);
}

// ---- the loading outline
{
  const el = SK.skeleton("Loading your tools…", { rows: 4 });
  assert.equal(el.getAttribute("role"), "status");
  assert.equal(el.getAttribute("aria-busy"), "true");
  assert.equal(text(el.querySelector(".ui-skel-w")), "Loading your tools…");
  assert.equal(all(el, ".ui-skel-bar").length, 4);
  assert.equal(all(el, ".ui-skel-bar.wide").length, 1);
}

console.log("ui-sweep-109: all passed");
