// SKALD-110 Part B in the page (js/tabs/allsites.js, allsites-data.js): the idle rule (To do's),
// a token for two sites listed under both and counted once, the set-up grid's columns and filters,
// and the countries summed from each site's own figures, a site with no verified day never 0.
//
//   node tests/js/allsites-110.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
const D = await import("../../skald/webapp/js/tabs/allsites-data.js");
const { view, forget } = await import("../../skald/webapp/js/tabs/allsites.js");
const settle = () => new Promise((r) => setTimeout(r, 0));
const text = (n) => n?.textContent || "";

const NOW = Date.parse("2026-12-16T12:00:00Z");
const tok = (id, sites, scopes, made, used = null) => ({ id, name: `T ${id}`, sites, scopes, created_at: made, last_used: used, revoked_at: null });

// Idle: never used 14 days after it was made, or unused for 90 days (Settings › To do's rule).
assert.equal(D.idle(tok("a", ["x"], ["read"], "2026-12-10T00:00:00Z"), NOW), false, "new and unused: not yet");
assert.equal(D.idle(tok("a", ["x"], ["read"], "2026-11-20T00:00:00Z"), NOW), true, "never used in 2 weeks");
assert.equal(D.idle(tok("a", ["x"], ["read"], "2026-01-01T00:00:00Z", "2026-09-01T00:00:00Z"), NOW), true, "unused 90 days");
assert.equal(D.idle(tok("a", ["x"], ["read"], "2026-01-01T00:00:00Z", "2026-12-01T00:00:00Z"), NOW), false);
assert.equal(D.idle({ ...tok("a", ["x"], ["read"], "2026-01-01T00:00:00Z"), revoked_at: "2026-02-01T00:00:00Z" }, NOW), false);
assert.deepEqual(["mcp", "ingest", "api"], [D.kindOf(["read", "mcp"]), D.kindOf(["ingest"]), D.kindOf(["read"])]);

// A token for two sites: under both, counted once; the whole organisation's apart.
const both = tok("both", ["a.example", "b.example"], ["read", "mcp"], "2026-12-01T00:00:00Z", "2026-12-15T00:00:00Z");
const tokens = { ok: true, orgs: [{ id: 1, name: "Alpha", role: "owner", sites: [
  { site: "a.example", tokens: [tok("a", ["a.example"], ["ingest"], "2026-10-01T00:00:00Z"), both] },
  { site: "b.example", tokens: [both] }, { site: "c.example", tokens: [] }],
  whole: [tok("org", null, ["mcp", "add_sites"], "2026-12-01T00:00:00Z", "2026-12-16T00:00:00Z")] }] };
assert.deepEqual(D.tokenTotals(tokens.orgs, NOW), { live: 3, idle: 1, whole: 1, sitesWithout: 1 });
assert.deepEqual(D.siteLine(tokens.orgs[0].sites[0].tokens, NOW), { count: 2, kinds: { ingest: 1, mcp: 1 }, idle: 1 });
assert.equal(D.sitesWords(both, "b.example"), "this site, also a.example");
assert.equal(D.keep(tokens.orgs[0].sites[0].tokens[0], "idle", "", NOW), true);
assert.equal(D.keep(both, "idle", "", NOW), false);
assert.equal(D.keep(both, "", "ingest", NOW), false);
assert.equal(D.siteSlug("www.example.com"), "www.example.com");

// Set-up: the columns in the lines' order, tools apart; open lines, no lead, a failing tool.
const L = (id, state, optional = false) => ({ id, title: id, state, says: "", optional });
const setup = { ok: true, orgs: [{ id: 1, name: "Alpha", role: "viewer", sites: [
  { site: "a.example", done: true, lines: [L("logs", "done"), L("leads", "done"), L("search", "todo", true), L("tool-ga4", "done", true)], tools: [{ name: "GA4", state: "answering" }] },
  { site: "b.example", done: false, lines: [L("logs", "done"), L("leads", "todo"), L("privacy", "todo")], tools: [{ name: "Calendly", state: "failing" }, { name: "GA4", state: "off" }] },
  { site: "c.example", done: false, lines: null, tools: null }] }] };
assert.deepEqual(D.setupColumns(setup.orgs).map((c) => c.id), ["logs", "leads", "search", "privacy"]);
assert.deepEqual(setup.orgs[0].sites.map(D.openCount), [0, 3, null], "a failing tool keeps a site open; unread: not known");
assert.deepEqual(D.setupCounts(setup.orgs), { all: 3, open: 2, nolead: 1, failing: 1 });

// Countries: summed from each site's own figures; a site with no verified day adds nothing.
const countries = { ok: true, range: "7d", orgs: [{ id: 1, name: "Alpha", sites: [
  { site: "a.example", days: 7, verified: 6, withheld: 1, missing: 0, countries: { US: 5, IN: 2 } },
  { site: "b.example", days: 7, verified: 7, withheld: 0, missing: 0, countries: { IN: 4, DE: 1 } },
  { site: "c.example", days: 7, verified: 0, withheld: 0, missing: 7, countries: null }] }] };
const t = D.countryTables(countries.orgs);
assert.equal(t.total, 12);
assert.deepEqual(t.countries.map((c) => [c.code, c.n]), [["IN", 6], ["US", 5], ["DE", 1]]);
assert.deepEqual(t.countries[0].sites, [{ site: "b.example", n: 4 }, { site: "a.example", n: 2 }]);
assert.deepEqual(t.sites.map((s) => s.n), [7, 5, null]);

// Drawn from the server's answers, through the given call.
const answers = { tokens, setup, countries };
const asked = [];
const ctx = (st = {}) => ({ st, viewer: false, set() {}, siteHref: (s, r) => `${s}/#${r}`,
  call: async (path, body) => { asked.push([path, body]); if (body) return { ok: true }; const k = path.split("/")[2].split("?")[0]; return structuredClone(answers[k]); } });

let host = view("tokens", ctx());
await settle(); await settle();
let all = text(host);
for (const want of ["Live tokens", "a.example", "b.example", "c.example", "No token for this site.", "For the whole organisation", "this site, also b.example", "Idle, never used", "1 idle"])
  assert.ok(all.includes(want), want);
// Revoke asks once more, then sends org and id.
const btn = host.querySelectorAll("button").find((b) => b.textContent === "Revoke");
btn.click(); assert.equal(btn.textContent, "Revoke: sure?");
btn.click(); await settle(); await settle();
assert.deepEqual(asked.at(-2), ["orgs/token-revoke", { org: 1, id: "a" }]);
assert.equal(asked.at(-1)[0], "orgs/allsites/tokens", "then read again and drawn in place");

// A kind keeps only the sites with a token of that kind; Any keeps every site.
host = view("tokens", ctx({ ovk: "mcp" }));
await settle(); await settle();
all = text(host);
assert.ok(all.includes("a.example") && all.includes("b.example"), "both have the MCP token");
assert.ok(!all.includes("c.example"), "a site with no MCP token is not listed");
assert.ok(all.includes("2 of 3 sites") && all.includes("For the whole organisation"));
host = view("tokens", ctx({ ovk: "ingest" }));
await settle(); await settle();
all = text(host);
assert.ok(all.includes("a.example") && !all.includes("b.example") && !all.includes("c.example"), "ingest: a.example only");
assert.ok(!all.includes("For the whole organisation") && all.includes("1 of 3 sites"), "the organisation's MCP token is not ingest");
host = view("tokens", ctx({ ovk: "api" }));
await settle(); await settle();
assert.ok(text(host).includes("No site here has a token that matches the filter."));
host = view("tokens", ctx({ ovf: "idle" }));
await settle(); await settle();
all = text(host);
assert.ok(all.includes("a.example") && !all.includes("b.example"), "Idle: only the site with an idle token");

host = view("setup", ctx({ ovs: "failing" }));
await settle(); await settle();
all = text(host);
assert.ok(all.includes("b.example") && !all.includes("a.example"), "the filter keeps the failing one");
assert.ok(all.includes("Calendly: failing") && all.includes("No lead yet"));

host = view("countries", ctx({ ovr: "7d" }));
await settle(); await settle();
all = text(host);
assert.equal(asked.at(-1)[0], "orgs/allsites/countries?range=7d");
assert.ok(all.includes("By country") && all.includes("By site") && all.includes("12"));
assert.ok(all.indexOf("By site") < all.indexOf("By country"), "By site comes first");
assert.ok(all.includes("not recorded"), "a site with no verified day says so");
assert.ok(all.includes("6 of 7 days verified"));

// SKALD-112: By country, 20 countries a page and a search by code or name (owner's review, 21 Dec).
const many = Object.fromEntries(Array.from({ length: 45 }, (_, i) => [`${String.fromCharCode(65 + Math.floor(i / 26))}${String.fromCharCode(65 + (i % 26))}`, 100 - i]));
many.IN = 1; many.US = 200; many.Unknown = 7; many["(all others)"] = 3;
answers.countries = { ok: true, range: "30d", orgs: [{ id: 1, name: "Alpha", sites: [{ site: "a.example", days: 30, verified: 30, withheld: 0, missing: 0, countries: many }] }] };
forget();
host = view("countries", ctx({ ovr: "30d" }));
await settle(); await settle();
const bodyRows = () => host.querySelectorAll("tbody tr[data-cc]");
const tables = () => host.querySelectorAll("table");
const byCountryRows = () => tables().at(-1).querySelectorAll("tbody tr[data-cc]");
const nCountries = Object.keys(many).length;            // 49, the US and IN included
assert.equal(byCountryRows().length, 20, "one page: 20 countries");
assert.equal(byCountryRows()[0].dataset.cc, "US", "most first");
all = text(host);
assert.ok(all.includes(`${nCountries} countries`) && all.includes(`Showing 1–20 of ${nCountries}`));
assert.ok(!all.includes("Show all"), "no more 'Show all' button");
const pagerBtn = (w) => host.querySelectorAll("nav.ovw-pager button").find((b) => b.textContent === w);
assert.ok(pagerBtn("‹ Previous").hasAttribute("disabled"));
pagerBtn("Next ›").click();
assert.equal(byCountryRows().length, 20);
assert.equal(document.activeElement, pagerBtn("Next ›"), "focus stays on Next, drawn again");
assert.ok(text(host).includes(`Showing 21–40 of ${nCountries}`));
pagerBtn("3").click();
assert.equal(byCountryRows().length, nCountries - 40, "the last page holds the rest");
assert.ok(pagerBtn("Next ›").hasAttribute("disabled"));
assert.equal(document.activeElement, pagerBtn("3"), "the page's own button, as it is the one pressed");
assert.equal(byCountryRows().at(-1).dataset.cc, "Unknown", "no country: last, whatever its number");
pagerBtn("‹ Previous").click(); pagerBtn("‹ Previous").click();
assert.equal(document.activeElement.getAttribute("aria-current"), "page", "Previous now off: focus on page 1");
assert.equal(document.activeElement.textContent, "1");
// The search: a code (alpha-2 or alpha-3) or a name, case ignored; the pages start again.
const search = host.querySelector("input.ovw-search");
const typed = (v) => { search.value = v; search.dispatchEvent(new Event("input")); };
typed("ind");
assert.deepEqual(byCountryRows().map((r) => r.dataset.cc), ["IN"], "India by its alpha-3 code");
assert.ok(text(host).includes(`1 of ${nCountries} countries match`));
assert.ok(host.querySelector("nav.ovw-pager").hidden, "one page: no pager");
typed("UNITED STATES");
assert.deepEqual(byCountryRows().map((r) => r.dataset.cc), ["US"]);
typed("zz-none");
assert.equal(byCountryRows().length, 0);
assert.ok(text(host).includes('No country matches "zz-none"'));
typed("");
assert.equal(byCountryRows().length, 20);
// A row opens its split by site.
const usBtn = byCountryRows()[0].querySelector("button");
usBtn.click();
assert.equal(byCountryRows()[0].querySelector("button").getAttribute("aria-expanded"), "true");
assert.equal(document.activeElement, byCountryRows()[0].querySelector("button"), "focus stays on the row opened");
assert.ok(text(host).includes("Split by site: a.example 200"));

// The world map: shaded from the very figures of By country, no "active now" bubbles; not
// drawn: no country, the folded tail, a code with no shape. Hover: name, visitors, share.
const { mapFigures } = await import("../../skald/webapp/js/tabs/allsites.js");
const mf = mapFigures(D.countryTables(answers.countries.orgs));
assert.equal(mf.on.US.visits, 200);
assert.equal(mf.on.IN.visits, 1);
assert.ok(!("Unknown" in mf.on) && !("(all others)" in mf.on));
const tableTotal = D.countryTables(answers.countries.orgs).total;
assert.equal(Object.values(mf.on).reduce((a, r) => a + r.visits, 0) + mf.offTotal, tableTotal, "map + not on the map = the table's total");
assert.ok(text(host).includes("World map") && text(host).indexOf("World map") < text(host).indexOf("By site"), "the map comes first");
assert.ok(text(host).includes(`Not on the map: ${mf.offTotal.toLocaleString("en-US")} visitors`));
const land = host.querySelector("g.rt-land");
const shape = (cc) => land.querySelectorAll(`[data-cc="${cc}"]`)[0];
assert.ok(shape("US").getAttribute("class").includes("s5"), "the top country, darkest");
assert.ok(shape("IN").getAttribute("class").match(/ s[1-5]$/), "a country with visitors is shaded");
assert.ok(shape("FR").getAttribute("class").endsWith(" s0"), "no visitors: not shaded");
assert.equal(host.querySelectorAll("circle.rt-bub").length, 0, "not live: no bubbles");
assert.match(shape("US").getAttribute("aria-label"), /USA, United States, 200 visitors, .*% of all visitors/);
// A click on India (on page 3, behind a search) clears the search, shows its page, opens its row.
typed("united");
land.dispatchEvent(Object.assign(new Event("click"), { target: shape("IN") }));
assert.equal(search.value, "", "the search is cleared");
const inRow = byCountryRows().find((r) => r.dataset.cc === "IN");
assert.ok(inRow, "India's page is shown");
assert.equal(inRow.querySelector("button").getAttribute("aria-expanded"), "true");
assert.equal(document.activeElement, inRow.querySelector("button"), "focus on the opened row");
// A country with no visitors does nothing.
land.dispatchEvent(Object.assign(new Event("click"), { target: shape("FR") }));
assert.ok(byCountryRows().find((r) => r.dataset.cc === "IN"), "still on India's page");

// A filter draws from the answer kept, without asking again.
forget();
let asks = asked.length;
host = view("setup", ctx({ ovs: "" }));
await settle(); await settle();
host = view("setup", ctx({ ovs: "open" }));
await settle(); await settle();
assert.equal(asked.length, asks + 1, "the second draw used the kept answer");

// Visits with no country: their own column, never a top country, last in the country list.
answers.countries = { ok: true, range: "7d", orgs: [{ id: 1, name: "Alpha", sites: [
  { site: "a.example", days: 7, verified: 7, withheld: 0, missing: 0, countries: { Unknown: 50, US: 5 } }] }] };
forget();
host = view("countries", ctx({ ovr: "7d" }));
await settle(); await settle();
const heads = host.querySelectorAll("th").map((x) => x.textContent);
assert.ok(heads.includes("Not known") && heads.includes("USA") && !heads.includes("Not recorded"));
assert.equal(D.countryTables(answers.countries.orgs).countries.at(-1).code, "Unknown");

// A refusal is said, not drawn as empty figures.
forget();
answers.tokens = { ok: false, error: "Only an owner or an admin sees the tokens." };
host = view("tokens", ctx());
await settle(); await settle();
assert.match(text(host), /Only an owner or an admin/);

// The All sites page's theme (js/picker-theme.js, a plain script): read from the
// dashboard's "ti-theme", and its button steps System -> Light -> Dark and keeps it.
{
  const { readFileSync } = await import("node:fs");
  const vm = await import("node:vm");
  const store = new Map([["ti-theme", "light"]]);
  const attrs = new Map(), on = {}, docOn = {}, win = {};
  const summary = { focused: false, focus() { this.focused = true; } };
  const menu = { open: false, contains: (t) => t === "inside", querySelector: () => summary };
  const btn = { hidden: true, innerHTML: "", title: "", attr: {}, setAttribute(k, v) { this.attr[k] = v; }, addEventListener(e, f) { this.click = f; } };
  const document = {
    documentElement: { setAttribute: (k, v) => attrs.set(k, v), removeAttribute: (k) => attrs.delete(k) },
    getElementById: (id) => (id === "pk-theme" ? btn : null),
    addEventListener: (e, f) => { if (e === "DOMContentLoaded") on[e] = f; else docOn[e] = f; },
    querySelector: (q) => (q === ".pk-menu" ? menu : null),
  };
  const localStorage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
  vm.runInNewContext(readFileSync(new URL("../../skald/webapp/js/picker-theme.js", import.meta.url), "utf8"), { document, localStorage, addEventListener: (e, f) => { win[e] = f; } });
  assert.equal(attrs.get("data-theme"), "light", "the dashboard's choice, before the page paints");
  on.DOMContentLoaded();
  assert.equal(btn.hidden, false);
  assert.match(btn.title, /Theme: Light/);
  btn.click();
  assert.equal(attrs.get("data-theme"), "dark"); assert.equal(store.get("ti-theme"), "dark");
  btn.click();
  assert.equal(attrs.has("data-theme"), false, "System: no attribute"); assert.equal(store.get("ti-theme"), "system");
  btn.click();
  assert.equal(attrs.get("data-theme"), "light"); assert.match(btn.attr["aria-label"], /Light/);
  // Picked in the dashboard's tab: followed here, not written back.
  win.storage({ key: "ti-theme", newValue: "dark" });
  assert.equal(attrs.get("data-theme"), "dark"); assert.equal(store.get("ti-theme"), "light");
  // The address menu closes on Escape (focus back on it) and on a click outside, not inside.
  menu.open = true; docOn.keydown({ key: "Escape" });
  assert.equal(menu.open, false); assert.ok(summary.focused);
  menu.open = true; docOn.click({ target: "inside" }); assert.equal(menu.open, true);
  docOn.click({ target: "outside" }); assert.equal(menu.open, false);
}

console.log("allsites-110: all passed");
