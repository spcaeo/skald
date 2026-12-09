// SKALD-93: Site > Not found's "Who asked" drawer (js/tabs/nf-who.js): the button only for
// owners and admins, the body from the helper's people/notfound answer - its summary by who
// asked, the note when rows are kept from a later day or past a day's cap, and the words when
// the site keeps no address or nothing is kept yet. Sample data only (documentation addresses).
//
//   node tests/js/nf-who.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
Element.prototype.showModal = function showModal() { this.open = true; };
Element.prototype.close = function close() { this.open = false; };
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
Object.assign(globalThis.location, { origin: "https://app.example.com", pathname: "/traffic/example.com/", href: "https://app.example.com/traffic/example.com/" });
globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ ok: true }) });
const JS = new URL("../../skald/webapp/js/", import.meta.url);
await import(new URL("state.js", JS));
await import(new URL("sections.js", JS));
const { ME } = await import(new URL("access.js", JS));
const W = await import(new URL("tabs/nf-who.js", JS));
const text = (out) => { const box = document.createElement("div"); box.append(...[out].flat(Infinity).filter((x) => x instanceof Node)); document.body.replaceChildren(box); return box.textContent; };
const span = { first: "2026-11-13", last: "2026-12-08" };

// ---- who may open it
ME.role = "viewer";
assert.equal(W.canAsk(), false);
assert.equal(W.whoButton("/contact", span), null, "no button for a viewer");
assert.match(W.whoNote().textContent, /Owners and admins can open who asked/);
ME.role = "admin";
assert.equal(W.canAsk(), true);
assert.equal(W.whoButton("/contact", span).textContent, "Who asked");
assert.equal(W.whoNote(), null);

// ---- the body
const row = (at, group, ip, rule, extra = {}) => ({ day: at.slice(0, 10), seq: 1, at, path: "/contact", status: 404, group, rule, ip,
  user_agent: "Mozilla/5.0", agent: group === "people" ? "Chrome" : "Scrapy", os: "macOS", device: "Desktop", ref_host: null, ref_path: null, country: "IN", country_name: "India", ...extra });
const ans = { ok: true, mode: "full", kept_from: "2026-11-13", total: 4, days: [{ day: "2026-12-07", state: "whole", rows: 4, dropped: 0 }],
  rows: [row("2026-12-08T09:30:00Z", "people", "203.0.113.5", "people: not found", { ref_host: "news.example.net", ref_path: "/post/1" }),
    row("2026-12-07T05:00:00Z", "bots", "198.51.100.20", "bot: browser-like, never rendered the page"),
    row("2026-12-07T04:00:00Z", "bots", "198.51.100.20", "bot: browser-like, never rendered the page"),
    row("2026-12-06T04:00:00Z", "bots", "(removed)", "bot: Scrapy", { user_agent: null })] };
let t = text(W.whoBody(ans, "/contact", span.first));
assert.match(t, /4 requests from 2 addresses: 1 people, 3 bots\./, "a forgotten address is not counted as one");
assert.match(t, /All 4/);
assert.match(t, /People 1/);
assert.match(t, /Bots 3/);
assert.match(t, /people: not found/);
assert.match(t, /bot: browser-like, never rendered the page/);
assert.match(t, /203\.0\.113\.5/);
assert.match(t, /news\.example\.net/);
assert.doesNotMatch(t, /Kept from/, "kept since the period's first day: no note");

t = text(W.whoBody({ ...ans, kept_from: "2026-12-06", total: 9000 }, "/contact", span.first));
assert.match(t, /Kept from 6 Dec: the days before have counts only/);
assert.match(t, /Showing the newest 4 of 9,000\./);

t = text(W.whoBody({ ...ans, days: [{ day: "2026-12-07", state: "whole", rows: 20000, dropped: 312 }] }, "/contact", span.first));
assert.match(t, /On 7 Dec \(312\) more than 20,000 missing-page requests came in/);

assert.match(text(W.whoBody({ ok: true, mode: "off", rows: [] }, "/contact", span.first)), /does not keep addresses \(Settings > Privacy\)/);
assert.match(text(W.whoBody({ ok: true, mode: "full", rows: [], kept_from: null, days: [] }, "/contact", span.first)), /Nothing kept yet/);
assert.match(text(W.whoBody({ ...ans, rows: [], total: 0 }, "/contact", span.first)), /No request for this address was kept in these days\./);
assert.match(text(W.whoBody({ ok: false, error: "Only an admin or an owner sees who asked" }, "/contact", span.first)), /Only an admin or an owner/);

console.log("nf who: all passed");
