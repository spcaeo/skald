// SKALD-111: Overview › Your tools (js/tabs/ov-tool-page.js, ov-tool-reports.js), one tool's
// figures on a page of its own, against answers shaped as yourtools/tool_page.py gives them
// (no network):
//  - Google Analytics: the head (Counted from, never added), the switch between the connected
//    tools, six tiles with their changes (coloured), no day picker, Totals against the days
//    before, then the reports in order, each a grid in the tool's own order with each row's
//    share and the tool's own total under it, and the contents bar
//  - Microsoft Clarity: the day picker (a day not asked greyed, the newest has no "›"), the
//    tiles' changes against the day before (grey), the note on other addresses, Totals by kind,
//    Pages in pages of 50 with the site's rows as paths, the figure chips, and the rows from
//    other addresses folded apart with their own grid
//  - a tool not connected, none connected, withheld: one plain line each
//
//   node tests/js/tool-page.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
const SITE = "example.com";
Object.assign(globalThis.location, { origin: "https://app.example.com", pathname: `/traffic/${SITE}/` });
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
const tick = (ms = 5) => new Promise((r) => setTimeout(r, ms));
const settle = async () => { for (let i = 0; i < 30; i++) await tick(); };
const sec = (root, id) => root.querySelectorAll(".ytp-sec").find((x) => x.id === id);
const text = (el) => (el?.textContent || "").replace(/\s+/g, " ").trim();

const fig = (name, label, value, dim = null, rank = null, unit) => ({ name, label, value, dim, rank, ...(unit ? { unit } : {}) });
const table = (title, rows, tot) => ({ title, start: "2026-11-22", end: "2026-12-19", flags: [], figures: [
  fig("sessions", "Sessions", tot[0]), fig("keyEvents", "Key events", tot[1]),
  ...rows.flatMap(([dim, s, k], i) => [fig("sessions", "Sessions", s, dim, i), fig("keyEvents", "Key events", k, dim, i)])] });
const base = { state: "answering", pill: "good", words: "Answering", ago: "2 h ago", connected: true, own_hosts: ["example.com", "www.example.com"] };
const GA = { ...base, id: "ga4", name: "Google Analytics", counted_from: "Counted from: Google Analytics",
  period: { start: "2026-11-22", end: "2026-12-19", note: "" },
  headline: [fig("sessions", "Sessions", 1234), fig("totalUsers", "Users", 980), fig("newUsers", "New users", 812),
    fig("engagementRate", "Engagement rate", 0.568, null, null, "share"), fig("averageSessionDuration", "Average session", 94.27, null, null, "seconds"),
    fig("keyEvents", "Key events", 37)],
  before: { sessions: 1100, totalUsers: 980, engagementRate: 0.544, averageSessionDuration: 88.4, keyEvents: 30 },
  before_period: { start: "2026-10-25", end: "2026-11-21" },
  reports: {
    totals: { title: "Totals", start: "2026-11-22", end: "2026-12-19", flags: [], figures: [fig("sessions", "Sessions", 1234), fig("keyEvents", "Key events", 37)] },
    previous: { title: "The 28 days before", start: "2026-10-25", end: "2026-11-21", flags: [], figures: [fig("sessions", "Sessions", 1100), fig("keyEvents", "Key events", 30)] },
    events: { title: "Events, key events first", start: "2026-11-22", end: "2026-12-19", flags: [], figures: [fig("eventCount", "Events", 6420), fig("eventCount", "Events", 22, "generate_lead", 0)] },
    landing: table("Landing pages", [["/", 512, 9], ["/pricing/", 201, 14]], [1234, 37]),
    channels: { ...table("Channels", [["Organic Search", 610, 21], ["Direct", 402, 9]], [1234, 37]), flags: ["Sampled: Google counted part of the data"] },
  } };

// Clarity: 10 figures a page (wide enough for the chips), 60 of the site's pages, 2 from other addresses.
const CM = [["Traffic.totalSessionCount", "Sessions"], ["Traffic.distantUserCount", "Distinct users"], ["Traffic.PagesPerSessionPercentage", "Pages per session"],
  ["ScrollDepth.averageScrollDepth", "Scroll depth: average scroll depth"], ["EngagementTime.activeTime", "Engagement time: active time"],
  ["DeadClickCount.sessionsWithMetricPercentage", "Dead clicks: sessions with metric percentage"], ["DeadClickCount.subTotal", "Dead clicks: sub total"],
  ["RageClickCount.sessionsWithMetricPercentage", "Rage clicks: sessions with metric percentage"], ["RageClickCount.subTotal", "Rage clicks: sub total"],
  ["ScriptErrorCount.sessionsWithMetricPercentage", "Script errors: sessions with metric percentage"]];
const TOT = [9554, 7120, 1.09, 54.2, 61, 3.1, 301, 0.4, 22, 1.2];
const pageRows = [...Array.from({ length: 60 }, (_, i) => `https://example.com/p/${i}/`), "http://localhost:3012/", "http://192.0.2.67:3012/p/1/"];
const CL = { ...base, id: "clarity", name: "Microsoft Clarity", counted_from: "Counted from: Microsoft Clarity",
  period: { start: "2026-12-19 06:02 UTC", end: "2026-12-20 06:02 UTC", note: "" },
  headline: CM.slice(0, 3).map(([n, l], i) => fig(n, l, TOT[i])),
  before: { "Traffic.totalSessionCount": 9000, "Traffic.distantUserCount": 7120, "DeadClickCount.sessionsWithMetricPercentage": 3.7 },
  before_period: { start: "2026-12-18 06:02 UTC", end: "2026-12-19 06:02 UTC", day: "2026-12-19" },
  days: [{ day: "2026-12-20", asked: true }, { day: "2026-12-19", asked: true }, { day: "2026-12-18", asked: false }, { day: "2026-12-17", asked: true }],
  day: "2026-12-20",
  links: { dashboard: "https://clarity.microsoft.com/projects/view/abcd1234ef/dashboard", heatmaps: "https://clarity.microsoft.com/projects/view/abcd1234ef/heatmaps",
    recordings: "https://clarity.microsoft.com/projects/view/abcd1234ef/recordings" },
  reports: {
    totals: { title: "Totals", flags: [], figures: CM.map(([n, l], i) => fig(n, l, TOT[i])) },
    devices: { title: "Devices", flags: [], figures: [fig("Traffic.totalSessionCount", "Sessions", 6100, "PC", 0), fig("Traffic.totalSessionCount", "Sessions", 3454, "Mobile", 1)] },
    pages: { title: "Pages", flags: [], other_dims: pageRows.slice(60), other: { rows: 2, sessions: 7, hosts: ["localhost:3012", "192.0.2.67:3012"], more_hosts: 0 },
      figures: [...CM.map(([n, l], i) => fig(n, l, TOT[i])),
        ...pageRows.flatMap((u, r) => CM.map(([n, l], i) => fig(n, l, i ? r + i : u.includes("localhost") ? 6 : u.includes("192.0.2") ? 1 : 900 - r, u, r)))] },
  } };

let figures = { ok: true, site: SITE, tools: [GA, CL], connected: 2 };
const answers = { ga4: GA, clarity: CL };
const asked = [];
globalThis.fetch = async (path) => {
  asked.push(String(path));
  const answer = (data, st = 200) => ({ ok: st < 300, status: st, json: async () => structuredClone(data), headers: { get: () => null } });
  // yourtools/tool_page.py: the tool asked for (else the first connected), with the connected tools.
  const m = /^integrations\/yourtools\/tool(?:\?tool=([a-z0-9_-]+))?/.exec(path);
  if (m) {
    const tools = figures.tools.map((x) => ({ id: x.id, name: x.name }));
    const id = m[1] || tools[0]?.id;
    if (!id) return answer({ ok: true, connected: false, tools });
    return answer(answers[id] && tools.some((x) => x.id === id) ? { ok: true, ...answers[id], tools } : { ok: true, id, name: id, connected: false, tools });
  }
  return answer({ ok: false, error: "not found" }, 404);
};

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const { ME } = await import(new URL("access.js", JS));
Object.assign(ME, { mode: "sessions", role: "viewer", user: "viewer@example.com" });
const P = await import(new URL("tabs/ov-tool-page.js", JS));
const R = await import(new URL("tabs/ov-tool-reports.js", JS));
history.replaceState(null, "", "#overview/tools?yt=ga4");

async function draw(yt, yday = "") {
  document.body.replaceChildren();
  const root = P.default({ site: SITE }, { tab: "overview/tools", yt, yday });
  document.body.append(root);
  await settle();
  return root;
}

// ---- small parts
assert.equal(P.dayWords("2026-12-20"), "Sun 20 Dec");
assert.equal(R.shownAddress("https://example.com/a/?x=1", new Set(["example.com"])), "/a/?x=1");
assert.equal(R.shownAddress("http://localhost:3012/a/", new Set(["example.com"])), "http://localhost:3012/a/");
assert.deepEqual(R.kinds(CM.slice(3, 7).map(([name, label]) => ({ name, label }))).map((k) => k.name), ["Scroll depth", "Engagement time", "Dead clicks"]);

// ---- Google Analytics
let root = await draw("ga4");
assert.deepEqual(asked, ["integrations/yourtools/tool?tool=ga4"], "one request: the figures and the connected tools");
assert.equal(text(root.querySelector(".ytp-name h2")), "Google Analytics");
assert.ok(text(root.querySelector(".ytp-sub")).startsWith("Counted from: Google Analytics."));
assert.ok(text(root.querySelector(".ytp-sub")).includes("never added to Skald's figures"));
const sw = root.querySelectorAll(".ytp-switch a");
assert.deepEqual(sw.map((a) => [text(a), a.getAttribute("href"), a.getAttribute("aria-current")]),
  [["Google Analytics", "#overview/tools?yt=ga4", "page"], ["Microsoft Clarity", "#overview/tools?yt=clarity", null]]);
assert.ok(text(root.querySelector(".ytp-meta")).includes("Its own 2026-11-22 to 2026-12-19; changes against its own 2026-10-25 to 2026-11-21"));
assert.equal(root.querySelectorAll(".ytp-day").length, 0, "GA: no day picker");
const gtiles = root.querySelectorAll(".ytp-tile");
assert.equal(gtiles.length, 6);
assert.deepEqual(gtiles.map((t) => text(t.querySelector("b"))), ["1,234", "980", "812", "56.8%", "1m 34s", "37"]);
assert.equal(text(gtiles[0].querySelector(".ytp-chg")), "▲ +12%");
assert.ok(!root.querySelector(".ytp-tiles").classList.contains("ytp-grey"), "GA's changes are coloured");
assert.deepEqual(root.querySelectorAll(".ytp-sec").map((s) => s.id), ["ytp-totals", "ytp-channels", "ytp-landing", "ytp-events"],
  "Totals, then channels, landing pages, events");
assert.deepEqual(root.querySelectorAll(".ytp-toc a").map((a) => a.getAttribute("href")), ["#ytp-totals", "#ytp-channels", "#ytp-landing", "#ytp-events"]);
const gtot = sec(root, "ytp-totals");
assert.deepEqual(gtot.querySelectorAll("thead th").map(text), ["Figure", "2026-11-22 to 2026-12-19", "2026-10-25 to 2026-11-21", "Change"]);
assert.deepEqual(gtot.querySelectorAll("tbody tr")[1].querySelectorAll("td").map(text), ["37", "30", "+23%"]);
const ch = sec(root, "ytp-channels");
assert.ok(ch.querySelector(".sk-grid"), "a report is the standard grid");
// (dom-lite draws no grid rows: the grid's own list of rows is read, as tests/js/leads-period.mjs does.)
assert.deepEqual(ch.querySelector(".sk-grid").filtered().map((r) => r.dim), ["Organic Search", "Direct"], "the tool's own order");
assert.equal(ch.querySelectorAll(".tt-opt").length, 4, "the channel, each figure, its share");
assert.equal(text(ch.querySelector(".ytp-total")), "Total, as Google Analytics gave it: Sessions 1,234; Key events 37");
assert.ok(text(ch).includes("As Google Analytics said: Sampled: Google counted part of the data."));
assert.equal(ch.querySelectorAll(".ytp-presets").length, 0, "two figures: no chips");

// ---- Microsoft Clarity
root = await draw("clarity");
assert.equal(asked.at(-1), "integrations/yourtools/tool?tool=clarity");
const day = root.querySelector(".ytp-day");
const opts = day.querySelectorAll("option");
assert.deepEqual(opts.map((o) => [o.getAttribute("value"), text(o), o.hasAttribute("disabled")]),
  [["2026-12-20", "Sun 20 Dec", false], ["2026-12-19", "Sat 19 Dec", false], ["2026-12-18", "Fri 18 Dec (not asked)", true], ["2026-12-17", "Thu 17 Dec", false]]);
assert.ok(opts[0].hasAttribute("selected"));
const [prev, next] = day.querySelectorAll("button");
assert.ok(!prev.hasAttribute("disabled") && next.hasAttribute("disabled"), "the newest day: no day after");
assert.ok(text(day).includes("3 days kept since Thu 17 Dec, 1 not asked (Fri 18 Dec): no figures, never 0."));
const ctiles = root.querySelectorAll(".ytp-tile");
assert.deepEqual(ctiles.map((t) => text(t.querySelector("small"))),
  ["Sessions", "Distinct users", "Pages per session", "Scroll depth: average scroll depth", "Dead clicks: sessions with metric percentage", "Rage clicks: sessions with metric percentage"]);
assert.equal(text(ctiles[0].querySelector(".ytp-chg")), "▲ +6.2% on Sat 19 Dec");
assert.equal(ctiles[2].querySelectorAll(".ytp-chg").length, 0, "not given the day before: no change");
assert.ok(root.querySelector(".ytp-tiles").classList.contains("ytp-grey"), "Clarity's changes are grey");
assert.equal(text(root.querySelector(".ytp-note")),
  "Microsoft Clarity's figures include 7 sessions on other addresses (localhost:3012, 192.0.2.67:3012): Microsoft Clarity counts the whole project and gives no split by address, so Skald takes nothing off its totals.");
assert.deepEqual(root.querySelectorAll(".ytp-links a").map((a) => a.getAttribute("href")), [CL.links.dashboard, CL.links.heatmaps, CL.links.recordings]);
assert.deepEqual(root.querySelectorAll(".ytp-sec").map((s) => s.id), ["ytp-totals", "ytp-pages", "ytp-devices"], "Pages first of the reports");
assert.deepEqual(root.querySelectorAll(".ytp-toc a").map(text), ["Totals", "Pages60", "Devices2"]);
assert.deepEqual(sec(root, "ytp-totals").querySelectorAll(".ytp-kind h3").map(text), ["Traffic", "Scroll depth", "Engagement time", "Dead clicks", "Rage clicks", "Script errors"]);
const pages = sec(root, "ytp-pages");
assert.equal(text(pages.querySelector("h2")), "Pages 60 rows", "the site's own rows");
const pgrid = () => pages.querySelectorAll(".ytp-grid")[0].querySelector(".sk-grid");
assert.equal(pgrid().filtered().length, 60, "the site's own rows only");
assert.equal(pgrid().filtered()[0].dim, "https://example.com/p/0/", "Clarity's own order");
assert.equal(text(pages.querySelector(".dg-count")), "1–50 of 60", "pages of 50 rows");
const chips = pages.querySelectorAll(".ytp-chip");
assert.deepEqual(chips.map(text), ["Main figures", "Traffic", "Scroll depth", "Engagement time", "Dead clicks", "Rage clicks", "Script errors", "All 10"]);
assert.equal(chips[0].getAttribute("aria-pressed"), "true");
// The columns shown: the Columns button's "N of M", which says nothing when all are shown.
const heads = () => { const g = pages.querySelectorAll(".ytp-grid")[0]; return Number(text(g.querySelector(".tt-meta")).split(" ")[0]) || g.querySelectorAll(".tt-opt").length; };
const mainCols = heads();
assert.ok(mainCols < 12, `Main figures hide some of the 10 (${mainCols} columns)`);
chips[7].click();
await settle();
assert.equal(heads(), 12, "All: the address, the 10 figures and the share");
assert.equal(pages.querySelectorAll(".ytp-chip")[7].getAttribute("aria-pressed"), "true");
assert.ok(new URLSearchParams(location.hash.split("?")[1]).has("ytpages_hide"), "the choice is in the address");
pages.querySelectorAll(".ytp-chip")[0].click();
await settle();
assert.equal(heads(), mainCols, "Main figures again");
assert.ok(!new URLSearchParams(location.hash.split("?")[1]).has("ytpages_hide"), "the default leaves the address clean");
const other = pages.querySelector(".ytp-other");
assert.equal(text(other.querySelector("summary")), "From other addresses, not this site: 2 addresses, 7 sessions (localhost:3012, 192.0.2.67:3012)");
assert.ok(text(other).includes("Microsoft Clarity's own totals still include them"));
assert.equal(other.querySelectorAll(".sk-grid").length, 0, "its grid waits until it is opened");
other.open = true;
other.dispatchEvent(new Event("toggle"));
await settle();
assert.deepEqual(other.querySelector(".sk-grid").filtered().map((r) => r.dim), ["http://localhost:3012/", "http://192.0.2.67:3012/p/1/"],
  "the other addresses, in their own grid");
assert.equal(sec(root, "ytp-devices").querySelectorAll(".ytp-presets").length, 0);

// ---- no tool named: the server's pick, put in the address without a second request
asked.length = 0;
root = await draw("");
assert.deepEqual(asked, ["integrations/yourtools/tool"]);
assert.equal(text(root.querySelector(".ytp-name h2")), "Google Analytics");
assert.equal(new URLSearchParams(location.hash.split("?")[1]).get("yt"), "ga4");

// ---- an older day, as asked
root = await draw("clarity", "2026-12-17");
assert.equal(asked.at(-1), "integrations/yourtools/tool?tool=clarity&day=2026-12-17");

// ---- a day the server did not show leaves the address
history.replaceState(null, "", "#overview/tools?yt=clarity&yday=2026-10-01");
root = await draw("clarity", "2026-10-01");
assert.ok(!new URLSearchParams(location.hash.split("?")[1]).has("yday"), "the newest was shown: no yday");

// ---- an answer that comes after another page was opened writes nothing in its address
history.replaceState(null, "", "#overview/summary");
document.body.replaceChildren();
const gone = P.default({ site: SITE }, { tab: "overview/tools", yt: "", yday: "" });
document.body.append(gone);
gone.remove();
await settle();
assert.ok(!location.hash.includes("yt="), "no yt on another page");

// ---- the grid's page size of the caller's own (grid.js sizedParams): 50 unless chosen
{
  const { sizedParams } = await import(new URL("grid.js", JS));
  const q = () => new URLSearchParams(location.hash.split("?")[1] || "");
  history.replaceState(null, "", "#overview/tools?yt=clarity");
  const sp = sizedParams("zz", 50);
  assert.equal(sp.read().get("zz_size"), "50", "read as 50 when the address names none");
  sp.write(new URLSearchParams("yt=clarity&zz_size=50"));
  assert.ok(!q().has("zz_size"), "50 stays out of the address");
  sp.write(new URLSearchParams("yt=clarity"));            // the vendor's write for 25 (its own default)
  assert.equal(q().get("zz_size"), "25", "25 chosen is written");
  sp.write(new URLSearchParams("yt=clarity&zz_q=pest"));
  sp.write(new URLSearchParams("yt=clarity"));            // the search cleared: still 25
  assert.equal(q().get("zz_size"), "25", "clearing the search keeps 25");
  sp.resetting();
  sp.write(new URLSearchParams("yt=clarity"));            // Reset: back to the caller's 50
  assert.ok(!q().has("zz_size"));
  assert.equal(sp.read().get("zz_size"), "50");
  assert.equal(sizedParams("zz", 25), (await import(new URL("tablestate.js", JS))).HASH, "25 or none: the plain address");
}

// ---- not connected, none connected, withheld
root = await draw("vercel");
assert.ok(text(root).includes("That tool is not connected on this site"));
answers.clarity = { ...CL, withheld: "Withheld: Skald's recheck did not match.", reports: {} };
root = await draw("clarity");
assert.equal(text(root.querySelector(".msg.err")), "Withheld: Skald's recheck did not match.");
assert.equal(root.querySelectorAll(".ytp-sec").length, 0);
figures = { ok: true, site: SITE, tools: [] };
root = await draw("ga4");
assert.ok(text(root).includes("none connected"), text(root));

console.log("tool-page: all passed");
process.exit(0);
