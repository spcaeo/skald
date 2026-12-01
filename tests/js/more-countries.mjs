// Traffic's shared filter, "More countries" (SKALD-78): the chip wall of every country seen is
// one searchable list (js/pick-list.js) under the Country row.
//
// What is pinned: the countries with visits in the period come first, most visits first, then
// the ones with none, A to Z, apart; the button says how many have visits, not how many were
// ever seen; a search finds a name or a code by its start ("ger", "DEU", "United K") before
// any inside match; the keyboard works as ARIA's combobox (arrows, Enter, Esc, focus back);
// a screen reader hears each country with its visits; and a pick sets the address's country,
// as a chip does, so the four tabs follow it.
//
//   node tests/js/more-countries.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
globalThis.matchMedia = () => ({ matches: false, addEventListener() {}, addListener() {} });
globalThis.requestAnimationFrame = (f) => setTimeout(f, 0);
globalThis.fetch = async () => ({ status: 404, ok: false, body: { cancel() {} }, headers: { get: () => "" }, json: async () => null });
const JS = new URL("../../skald/webapp/js/", import.meta.url);
const S = await import(new URL("state.js", JS));
const { sharedBar, moreCountries, countryFinds, moreWords } = await import(new URL("tabs/tr-filter.js", JS));
const { matching, fold } = await import(new URL("pick-list.js", JS));
const { setContext } = await import(new URL("tabs/common.js", JS));

const go = (hash) => { location.hash = hash; return S.read(); };
const key = (el, k) => { const e = new KeyboardEvent("keydown", { key: k }); el.dispatchEvent(e); return e; };
const type = (el, v) => { el.value = v; el.dispatchEvent(new Event("input")); };

// ---- 1. the order: with visits by visits, then the zeros A to Z; counts unknown: A to Z
{
  const counts = { IN: 234, US: 193, CA: 82, SG: 33, GB: 29, BR: 24, FR: 13, DE: 11, BD: 11, PK: 8, "(all others)": 4, Unknown: 3 };
  const seen = ["AQ", "BD", "BR", "CA", "DE", "FR", "GB", "IN", "PK", "SG", "US", "ZW", "AF", "-"];
  const top = new Set(["IN", "US", "CA", "SG", "GB", "BR"]);
  const more = moreCountries(seen, counts, top);
  assert.equal(more.known, true);
  assert.deepEqual(more.visits, ["FR", "BD", "DE", "PK"], "most visits first; a tie by name (Bangladesh before Germany)");
  assert.deepEqual(more.none, ["AF", "AQ", "ZW"], "no visits: A to Z by name (Afghanistan, Antarctica, Zimbabwe)");
  assert.ok(![...more.visits, ...more.none].some((k) => ["(all others)", "Unknown", "-"].includes(k)), "the folded rest and a country not recorded are not countries to pick");
  assert.equal(moreWords(more), "More countries (4 with visits)", "the button says what it holds, not the 116 ever seen");
  assert.equal(moreWords(moreCountries(["AQ"], {}, new Set())), "More countries (none with visits)");
  const blind = moreCountries(seen, null, top);
  assert.equal(blind.known, false);
  assert.deepEqual(blind.visits, []);
  assert.equal(moreWords(blind), "More countries", "counts not known: no number at all");
  assert.ok(moreCountries([], { JP: 2 }, new Set()).visits.includes("JP"), "a country with visits is listed even before it is in the seen list");
}

// ---- 2. the search: a word start or a code first, an inside match only when nothing starts
{
  assert.equal(countryFinds("DE", fold("ger")), 2);
  assert.equal(countryFinds("DZ", fold("ger")), 1, "Algeria has 'ger' inside, not at a word start");
  assert.equal(countryFinds("DE", fold("DEU")), 2, "alpha-3 code");
  assert.equal(countryFinds("DE", fold("de")), 2, "alpha-2 code");
  assert.equal(countryFinds("DE", fold("Germany")), 2);
  assert.equal(countryFinds("GB", fold("United K")), 2);
  assert.equal(countryFinds("KR", fold("south ko")), 2, "a later word of the name");
  assert.equal(countryFinds("CI", fold("Côte d'")), 2, "accents and punctuation folded");
  assert.equal(countryFinds("FR", fold("ger")), 0);
  const items = (ks) => ks.map((k) => ({ value: k }));
  const groups = [{ title: "With visits", items: items(["FR", "DE", "NG", "DZ"]) }, { title: "No visits", muted: true, items: items(["NE", "AQ"]) }];
  const got = matching(groups, "ger", countryFinds);
  assert.deepEqual(got.map((g) => g.items.map((i) => i.value)), [["DE"]], "'ger': Germany only, not Nigeria, Algeria or Niger");
  const inside = matching(groups, "erman", countryFinds);
  assert.deepEqual(inside.flatMap((g) => g.items.map((i) => i.value)), ["DE"], "nothing starts with 'erman': the inside match");
  const n = matching(groups, "ni", countryFinds);
  assert.deepEqual(n.map((g) => g.items.map((i) => i.value)), [["NG"], ["NE"]], "each group kept apart, in its own order");
  assert.equal(matching(groups, "", countryFinds).length, 2, "no search: everything");
}

// ---- 3. the bar on a site like the ticket's: top 6 chips, the rest in the list
const day = (d, by) => ({ day: d, state: "ok", readers: 50, visits: 50, views: 50, by });
const byC = { IN: 20, US: 15, CA: 6, SG: 4, GB: 3, BR: 3, FR: 2, DE: 1, BD: 1 };
const DAYS = ["2026-11-24", "2026-11-25"].map((d) => day(d, { country: byC, source: { Direct: 52 }, device: { Desktop: 52 } }));
const m = { site: "example.com", stamp: "mc1", today: "2026-11-26", anchor: "2026-11-25", firstDay: "2026-11-01", byDay: new Map(DAYS.map((d) => [d.day, d])),
  live: null, journeys: [], files: [], x: {}, options: { country: [...Object.keys(byC), "AQ", "AF", "ZW", "JP"] }, view: "all" };
{
  const s = go("#traffic/visitors?range=7d");
  setContext(m, s);
  const bar = sharedBar(m, s);
  document.body.append(bar);
  const [row] = bar.querySelectorAll(".vq-g");
  const chips = row.querySelectorAll(".vq-c").filter((b) => !b.className.includes("tf-more"));
  assert.deepEqual(chips.map((c) => c.dataset.v), ["IN", "US", "CA", "SG", "BR", "GB"], "the top 6 stay chips (a tie by code, as before)");
  const more = row.querySelector(".tf-more");
  assert.equal(more.getAttribute("aria-haspopup"), "dialog", "the button opens a panel holding a search box and a list");
  assert.equal(more.getAttribute("aria-expanded"), "false");
  assert.match(more.textContent, /More countries \(3 with visits\)/);
  const panel = bar.querySelector(".pl-panel");
  assert.equal(more.getAttribute("aria-controls"), panel.id);
  assert.equal(panel.getAttribute("role"), "dialog");
  assert.ok(panel.getAttribute("aria-label"));
  more.click();
  assert.equal(more.getAttribute("aria-expanded"), "true");
  const input = panel.querySelector("input");
  assert.equal(document.activeElement, input, "the search box takes the focus");
  assert.equal(input.getAttribute("role"), "combobox");
  const list = panel.querySelector('[role="listbox"]');
  assert.equal(input.getAttribute("aria-controls"), list.id);
  assert.equal(list.getAttribute("tabindex"), "-1", "the scrolling list is no Tab stop: the keys work in the search box");
  const opts = () => list.querySelectorAll('[role="option"]');
  assert.deepEqual(opts().map((o) => o.dataset.v), ["FR", "BD", "DE", "AF", "AQ", "JP", "ZW"], "with visits by visits (a tie by name), then none A to Z");
  assert.equal(opts()[0].getAttribute("aria-label"), "France: 4 visits", "a screen reader hears the name and the visits");
  assert.equal(opts()[3].getAttribute("aria-label"), "Afghanistan: no visits in this period");
  assert.equal(list.querySelectorAll('[role="group"]').length, 2);
  assert.match(list.querySelectorAll('[role="group"]')[1].className, /pl-muted/, "the zeros are a muted group apart");
  assert.equal(opts()[0].getAttribute("aria-selected"), "true");
  assert.equal(input.getAttribute("aria-activedescendant"), opts()[0].id);
  // Arrows move, wrapping round; the active option is the one aria-activedescendant names.
  key(input, "ArrowDown"); key(input, "ArrowDown");
  assert.equal(input.getAttribute("aria-activedescendant"), opts()[2].id);
  assert.equal(opts()[2].getAttribute("aria-selected"), "true");
  assert.equal(opts().filter((o) => o.getAttribute("aria-selected") === "true").length, 1);
  key(input, "ArrowUp"); key(input, "ArrowUp"); key(input, "ArrowUp");
  assert.equal(input.getAttribute("aria-activedescendant"), opts().at(-1).id, "up from the first goes to the last");
  // Typing filters as you type; the first match is active.
  type(input, "jap");
  assert.deepEqual(opts().map((o) => o.dataset.v), ["JP"]);
  assert.equal(input.getAttribute("aria-activedescendant"), opts()[0].id);
  assert.match(panel.querySelector(".pl-status").textContent, /1 of 7 shown/);
  type(input, "zzz");
  assert.equal(opts().length, 0);
  assert.match(panel.textContent, /Nothing matches "zzz"/);
  assert.equal(input.getAttribute("aria-activedescendant"), null);
  // Esc closes and the focus goes back to the button.
  const esc = key(input, "Escape");
  assert.ok(esc.defaultPrevented);
  assert.ok(panel.hidden);
  assert.equal(more.getAttribute("aria-expanded"), "false");
  assert.equal(document.activeElement, more);
  // Opened again: a fresh search. ArrowDown on the button opens it too.
  key(more, "ArrowDown");
  assert.equal(panel.hidden, false);
  assert.equal(input.value, "");
  assert.equal(opts().length, 7);
  // Tab and Shift+Tab close it; the focus moves on as usual (the key is not stopped).
  for (const k of ["Tab", "Tab"]) {
    const t = key(input, k);
    assert.ok(panel.hidden, `${k} closes it`);
    assert.ok(!t.defaultPrevented, "Tab still moves the focus");
    more.click();
  }
  // An IME's Enter confirms a word, never picks.
  const ime = new KeyboardEvent("keydown", { key: "Enter" }); ime.isComposing = true; input.dispatchEvent(ime);
  assert.equal(panel.hidden, false, "Enter while composing does not pick");
  // A press on the open button keeps the focus in the box (Safari, Firefox): then its click closes.
  const down = new Event("mousedown"); more.dispatchEvent(down);
  assert.ok(down.defaultPrevented);
  // Focus leaving for something outside closes it; for its own button, not.
  panel.dispatchEvent(Object.assign(new Event("focusout"), { relatedTarget: more }));
  assert.equal(panel.hidden, false);
  panel.dispatchEvent(Object.assign(new Event("focusout"), { relatedTarget: document.body }));
  assert.ok(panel.hidden);
  // Enter picks: the address's country, as a chip; the panel closed.
  more.click();
  type(input, "DEU");
  key(input, "Enter");
  assert.ok(panel.hidden);
  assert.equal(S.read().country, "DE", "the pick sets country=, so the four tabs follow it");
  // The new bar shows it as the picked chip with its ✕, and the list no longer offers it.
  const picked = sharedBar({ ...m, stamp: "mc2" }, S.read());
  const [prow] = picked.querySelectorAll(".vq-g");
  const on = prow.querySelector('[aria-pressed="true"]');
  assert.equal(on.dataset.v, "DE");
  assert.ok(on.querySelector(".tf-x"));
  assert.match(on.getAttribute("aria-label"), /Germany: 2 visits, picked/);
  assert.match(prow.querySelector(".tf-more").textContent, /\(2 with visits\)/);
  // A click on an option picks too.
  const p2 = picked.querySelector(".pl-panel");
  prow.querySelector(".tf-more").click();
  p2.querySelectorAll('[role="option"]').find((o) => o.dataset.v === "AQ").click();
  assert.equal(S.read().country, "AQ", "a country with no visits can be set ahead");
  bar.remove();
}

// ---- 3b. a day's folded rest: the countries not named are "not counted by name", never "no visits"
{
  const foldedDays = DAYS.map((d) => ({ ...d, by: { ...d.by, country: { ...byC, "(all others)": 5 } } }));
  const mf = { ...m, stamp: "mcf", byDay: new Map(foldedDays.map((d) => [d.day, d])) };
  const s = go("#traffic/visitors?range=7d");
  setContext(mf, s);
  const bar = sharedBar(mf, s);
  bar.querySelector(".tf-more").click();
  const muted = bar.querySelector(".pl-muted");
  assert.match(muted.textContent, /Not counted by name in this period/);
  assert.doesNotMatch(muted.textContent, /No visits/);
  assert.match(muted.querySelector('[role="option"]').getAttribute("aria-label"), /: not counted by name in this period$/);
  assert.equal(moreCountries(["KE"], { US: 3, "(all others)": 2 }).folded, true);
  assert.equal(moreCountries(["KE"], { US: 3 }).folded, false);
}

// ---- 3c. counts arriving while the list is open: the same country stays active
{
  const { pickList } = await import(new URL("pick-list.js", JS));
  const it = (v) => ({ value: v, label: v, body: [v] });
  const menu = pickList({ id: "t3c", key: "t|more", label: "Test", find: countryFinds, pick() {} });
  document.body.append(menu.button, menu.panel);
  menu.update([{ title: "A to Z", items: ["AF", "AQ", "FR", "ZW"].map(it) }], "More");
  menu.button.click();
  const input = menu.panel.querySelector("input");
  key(input, "ArrowDown"); key(input, "ArrowDown");
  const active = () => menu.panel.querySelector(`[id="${input.getAttribute("aria-activedescendant")}"]`).dataset.v;
  assert.equal(active(), "FR");
  menu.update([{ title: "With visits", items: ["FR", "ZW"].map(it) }, { title: "None", muted: true, items: ["AF", "AQ"].map(it) }], "More (2 with visits)");
  assert.equal(active(), "FR", "re-sorted under the cursor: France is still the one Enter picks");
  assert.equal(menu.panel.querySelectorAll('[aria-selected="true"]').length, 1);
  menu.button.remove(); menu.panel.remove();
}

// ---- 4. counts not split by the other filters: one list A to Z, no numbers
{
  const s = go("#traffic/visitors?range=7d&device=Desktop");
  setContext(m, s);
  const bar = sharedBar({ ...m, stamp: "mc3" }, s);
  const more = bar.querySelector(".tf-more");
  assert.equal(more.textContent.replace("▾", "").trim(), "More countries", "counts on their way: no number");
  more.click();
  const opts = bar.querySelectorAll('[role="option"]');
  assert.equal(opts.length, 7, "every other country seen (13 less the 6 chips), while the counts are not known");
  assert.match(bar.querySelector(".pl-grp-t").textContent, /A to Z/);
  assert.match(opts[0].getAttribute("aria-label"), /visits not counted/);
  // No server and no cube here: the filtered counts never come, and the row says it is not split.
  await new Promise((r) => setTimeout(r, 50));
  assert.match(bar.textContent, /not split by the other filters/);
  assert.equal(more.textContent.replace("▾", "").trim(), "More countries");
  const head = bar.querySelector(".pl-grp-t").textContent;
  assert.equal(head, "Every other country, A to Z", "not split: no 'counting…' left behind");
}

console.log("more-countries: all passed");
