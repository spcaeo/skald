// SKALD-110 Part A in the page (js/tabs/tokens.js): a site's Tokens & links and MCP list only
// the tokens the server gives for this site, a token for several sites says "this site, also …",
// the whole organisation's tokens sit apart under their own heading, and the count of the
// reader's other sites' tokens is said once (not on the MCP page).
//
//   node tests/js/site-tokens-110.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
const SITE = "a.example";
Object.assign(globalThis.location, { origin: "https://www.example.com", pathname: `/traffic/${SITE}/` });
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });

const tok = (id, name, sites, scopes, extra = {}) => ({ id, name, sites, scopes, created_by: "cli", created_at: "2026-12-01T10:00:00Z", last_used: null, revoked_at: null, ...extra });
let answer = {};
globalThis.fetch = async (path) => {
  const body = String(path).endsWith("tokens") ? answer : { ok: false, error: "not here" };
  return { ok: true, status: 200, json: async () => structuredClone(body), headers: { get: () => null } };
};

const { ME } = await import("../../skald/webapp/js/access.js");
Object.assign(ME, { mode: "sessions", role: "owner", user: "owner@example.com" });
const mod = await import("../../skald/webapp/js/tabs/tokens.js");
const { default: tokens, sitesWords, tokenGroups } = mod;
const settle = () => new Promise((r) => setTimeout(r, 0));
const text = (n) => (Array.isArray(n) ? n.map(text).join(" ") : n?.textContent || "");

// The words for a token's sites, seen from one site's page.
assert.equal(sitesWords({ sites: [SITE] }, SITE), "this site");
assert.equal(sitesWords({ sites: [SITE, "b.example"] }, SITE), "this site, also b.example");
assert.equal(sitesWords({ sites: null }, SITE), "every site");
assert.equal(sitesWords({ sites: ["b.example"] }, SITE), "b.example");

// The groups: revoked left out, the MCP page keeps only mcp and says no count of the others.
const r = { ok: true, tokens: [tok("a1", "Sheet", [SITE], ["read"]), tok("a2", "Claude", [SITE, "b.example"], ["read", "mcp"]),
  tok("a3", "Old", [SITE], ["read"], { revoked_at: "2026-12-02T00:00:00Z" })],
  org_tokens: [tok("o1", "Agent adds sites", null, ["mcp", "add_sites"])], elsewhere: 3 };
let g = tokenGroups(r);
assert.deepEqual([g.here.map((t) => t.id), g.whole.map((t) => t.id), g.elsewhere], [["a1", "a2"], ["o1"], 3]);
g = tokenGroups(r, "mcp");
assert.deepEqual([g.here.map((t) => t.id), g.whole.map((t) => t.id), g.elsewhere], [["a2"], ["o1"], 0]);
assert.deepEqual(tokenGroups({ ok: true, tokens: [] }), { here: [], whole: [], elsewhere: 0 }, "an older answer without the new fields");

// Drawn: this site's, then "For the whole organisation", then the count of the others.
answer = r;
const host = document.createElement("div");
host.append(...[].concat(tokens({ site: SITE })));
await settle(); await settle();
const all = text(host);
assert.match(all, /The tokens for this site/);
assert.match(all, /this site, also b\.example/);
assert.match(all, /For the whole organisation/);
assert.match(all, /3 more tokens are for your other sites only/);
assert.ok(!all.includes("Old"), "a revoked token is not listed");
assert.ok(all.indexOf("Claude") < all.indexOf("For the whole organisation") && all.indexOf("For the whole organisation") < all.indexOf("Agent adds sites"));

// Nothing for this site, nothing for the organisation: the empty line, and the count still said.
answer = { ok: true, tokens: [], org_tokens: [], elsewhere: 1 };
const host2 = document.createElement("div");
host2.append(...[].concat(tokens({ site: SITE })));
await settle(); await settle();
assert.match(text(host2), /No tokens for this site yet/);
assert.match(text(host2), /1 more token is for your other sites only/);
assert.ok(!text(host2).includes("For the whole organisation"));

// Nothing for this site but an organisation-wide one: the empty line says the ones below work everywhere.
answer = { ok: true, tokens: [], org_tokens: [tok("o1", "Agent adds sites", null, ["mcp", "add_sites"])], elsewhere: 0 };
const host4 = document.createElement("div");
host4.append(...[].concat(tokens({ site: SITE }, { only: "mcp", title: "Assistants connected" })));
await settle(); await settle();
assert.match(text(host4), /No assistant is connected to this site alone; the ones below work for every site/);
assert.ok(!text(host4).includes("Connect one above"));

// The MCP page: only assistants, and no count of the other sites' tokens.
answer = r;
const host3 = document.createElement("div");
host3.append(...[].concat(tokens({ site: SITE }, { only: "mcp", title: "Assistants connected" })));
await settle(); await settle();
const mcp = text(host3);
assert.match(mcp, /The assistants connected to this site/);
assert.ok(mcp.includes("Claude") && !mcp.includes("Sheet") && !mcp.includes("more token"));

console.log("site-tokens-110: all passed");
