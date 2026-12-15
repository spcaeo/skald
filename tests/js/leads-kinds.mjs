// SKALD-97: Leads & sales › Leads, Show (lkind): the rows that are no lead, each kind on its own
// (marketing forms, script tag only, started not sent), never in the default list, never counted;
// a booking no page saw says "booked outside the site" (js/tabs/sa-leads.js, sa-filters.js).
//
//   node tests/js/leads-kinds.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
globalThis.matchMedia = () => ({ matches: false, addEventListener() {}, addListener() {} });
const JS = new URL("../../skald/webapp/js/", import.meta.url);
await import(new URL("state.js", JS));
await import(new URL("sections.js", JS));
const L = await import(new URL("tabs/sa-leads.js", JS));
const F = await import(new URL("tabs/sa-filters.js", JS));
const { KEYS } = await import(new URL("routekeys.js", JS));

const R = { first: "2026-12-01", last: "2026-12-07" };
const row = (id, left_out = null, extra = {}) => ({ id, at: "2026-12-03T10:00:00+00:00", action: "contact", now: "completed", left_out, ...extra });
const ROWS = [row(1), row(2, "marketing", { label: "deliver" }), row(3, "tag_only", { tool: "beacon" }), row(4, "dropped", { now: "started", stage: "started", page: "/pricing/" }),
  row(5, "test"), row(6, null, { action: "demo", tool: "calendly", outside: true })];
const ids = (s) => L.keepRows(ROWS, s, R).map((x) => x.id);

// 1. the default list: the leads; Show left out adds only test, spam and duplicates
assert.deepEqual(ids({}), [1, 6], "no kind of not-a-lead row in the default list");
assert.deepEqual(ids({ lshow: "out" }), [1, 5, 6], "left out: test rows, not the kinds");
// 2. each kind on its own
assert.deepEqual(ids({ lkind: "marketing" }), [2]);
assert.deepEqual(ids({ lkind: "tag_only" }), [3]);
assert.deepEqual(ids({ lkind: "dropped" }), [4]);
assert.deepEqual(ids({ lkind: "marketing", lact: "demo" }), [], "the other filters still apply");
assert.deepEqual(Object.keys(L.KINDS), ["marketing", "tag_only", "dropped"]);

// 3. the chip, Clear all, and the count line counts rows (never the Leads figure)
const chip = F.activeFilters({ lkind: "dropped" }).find((x) => x.id === "lkind");
assert.equal(chip.field, "Show");
assert.equal(chip.value, "Started, not sent");
assert.deepEqual(chip.drop, { lkind: "" });
assert.equal(F.CLEAR_ALL.lkind, "");
assert.equal(F.listOnly({ lkind: "marketing" }), true, "a kind is counted as rows listed");
assert.ok(KEYS.has("lkind"), "lkind is a known address key");
const S = await import(new URL("state.js", JS));
location.hash = "#sales/leads?range=30d&lkind=marketing";
assert.equal(S.read().lkind, "marketing", "the Leads tab keeps lkind in its address (s-sales.js keep)");

// 4. the cells: the kind in Stage now, booked outside the site in What
const cols = L.columnsFor(false);
const cell = (key, x) => { const c = cols.find((y) => y.key === key); return c.csv ? c.csv(x) : String(c.fmt(x[key], x).textContent ?? c.fmt(x[key], x)); };
assert.equal(cell("now", ROWS[1]), "Marketing form (not a lead)");
assert.equal(cell("now", ROWS[2]), "Script tag only, not confirmed (not a lead)");
assert.equal(cell("now", ROWS[3]), "Started, not sent (not a lead)");
assert.match(cell("action", ROWS[5]), /booked outside the site/);
assert.doesNotMatch(cell("action", ROWS[0]), /outside/);

// 5. Clarity: the tag's value only when the row carries it (owners and admins)
const parts = (x) => L.clarityPart(x).map((n) => n.textContent).join(" ");
assert.match(parts({ clarity_vid: "skv_" + "A".repeat(22) }), /Custom tags › skald_vid/);
assert.doesNotMatch(parts({ clarity_vid: null }), /skald_vid/);

console.log("leads-kinds: all passed");
