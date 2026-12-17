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

// More than 15 countries: the first 15, then a button that shows the rest.
const many = Object.fromEntries(Array.from({ length: 20 }, (_, i) => [String.fromCharCode(65 + i) + "Q", 20 - i]));
answers.countries = { ok: true, range: "30d", orgs: [{ id: 1, name: "Alpha", sites: [{ site: "a.example", days: 30, verified: 30, withheld: 0, missing: 0, countries: many }] }] };
host = view("countries", ctx({ ovr: "30d" }));
await settle(); await settle();
const rows = () => host.querySelectorAll("tr[data-more]");
assert.equal(rows().length, 5);
assert.ok(rows().every((r) => r.hidden), "the rest wait for the button");
const more = host.querySelectorAll("button").find((b) => b.textContent === "Show all 20 countries");
more.click();
assert.ok(rows().every((r) => !r.hidden));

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
