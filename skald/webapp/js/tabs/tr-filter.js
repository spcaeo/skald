// Traffic's shared filter bar (SKALD-62, Palak's approved mock-up, 26 Nov): Country, Source and
// Device, under the tab strip of the four tabs that share it (Visitors, Sources, Pages, Places &
// devices; s-traffic.js `shared`). Each value is a chip with its visits in the period; a chip
// picked is dark with ✕ and sets the address's own filter (country=, source=, device=, state.js),
// so it stays on from tab to tab, a link keeps it, and the top bar's Filters button edits the
// same filters.
//
// The counts follow the other rows' picks: with USA picked, Source and Device count only the
// visits from the USA (narrow.js), and Country counts every country, so another one can be
// picked. With nothing picked in the other rows, a row's counts are the period's own
// breakdown. While a filtered count is on its way a chip shows "…", never a whole-site figure.

import { h, n } from "../ui.js";
import * as S from "../state.js";
import { figures, ranked } from "../data.js";
import { shown } from "../labels.js";
import { mark } from "../icons.js";
import { country, countryName, flagEl } from "./readers.js";
import { picksOf, narrow, OTHER } from "../narrow.js";
import { pickList, fold } from "../pick-list.js";

const ROWS = [["country", "Country", 6], ["source", "Source", 0], ["device", "Device", 0]];
const HIDE = new Set([OTHER, "Unknown", ""]);   // a value nobody can pick: the rest, not recorded
// A pick redraws the page: the control picked takes the focus back in the new bar (data-f).
let refocus = "";
const pickTo = (key, patch) => { refocus = key; S.set(patch); };

function chip(dim, v, count, on) {
  const words = dim === "country" ? country(v) : shown(v);
  const icon = dim === "country" ? flagEl(v) : mark(dim, v);
  const b = h("button", { type: "button", class: "vq-c", "aria-pressed": String(on), "data-v": v, "data-f": `${dim}|${v}` },
    icon, h("span", null, words), h("span", { class: "vq-n" }, count === undefined ? "-" : count == null ? "…" : n(count)),
    on ? h("span", { class: "tf-x", "aria-hidden": "true" }, "✕") : null);
  const name = dim === "country" ? countryName(v) : words;
  b.setAttribute("aria-label", `${name}${count === undefined ? ": not counted yet" : count == null ? "" : `: ${n(count)} visits`}${on ? ", picked: select to remove" : ""}`);
  if (dim === "country") b.title = countryName(v);
  b.addEventListener("click", () => pickTo(`${dim}|${v}`, { [dim]: on ? "" : v }));
  return b;
}

/* The countries behind "More countries" (SKALD-78): every country this site has seen (`seen`,
   m.options.country) or that has visits in the period, less the chips already shown (`skip`).
   With the period's counts known: the ones with visits first, most visits first, then the ones
   with none, A to Z, apart. Counts not known (not split by the other filters, or still on their
   way): one list, A to Z, no counts. */
// A day keeps its top countries by name and folds the rest into "(all others)" (aggregate.py,
// 25 a day): with a folded rest, a country not named may still have a visit or two, so the
// second group is "not counted by name", never "no visits" (`folded`).
export function moreCountries(seen, counts, skip = new Set()) {
  const keep = (k) => k && !HIDE.has(k) && !skip.has(k) && country(k) !== "Not recorded";
  const all = [...new Set([...(seen || []), ...Object.keys(counts || {})])].filter(keep);
  const byName = (a, b) => countryName(a).localeCompare(countryName(b)) || a.localeCompare(b);
  if (!counts) return { known: false, folded: false, visits: [], none: all.sort(byName) };
  const visits = all.filter((k) => counts[k] > 0).sort((a, b) => counts[b] - counts[a] || byName(a, b));
  return { known: true, folded: counts[OTHER] > 0, visits, none: all.filter((k) => !(counts[k] > 0)).sort(byName) };
}

/* Does a search find a country? 2: it starts the code (DE, DEU) or a word of the name
   ("ger", "united k", "south ko"); 1: it is only inside the name ("erman"); 0: no.
   q comes folded (pick-list.js fold). */
export function countryFinds(code, q) {
  if (!q) return 2;
  const words = (x) => fold(x).replace(/[^a-z0-9]+/g, " ").trim();
  const name = ` ${words(countryName(code))}`, w = words(q);
  const c2 = String(code).toLowerCase(), c3 = fold(country(code));
  if (c2 === q || c3.startsWith(q) || (w && name.includes(` ${w}`))) return 2;
  return w && name.includes(w) ? 1 : 0;
}

/* The button's words: what the list holds, never the count of every country seen. */
export function moreWords(more) {
  if (!more.known) return "More countries";
  return more.visits.length ? `More countries (${n(more.visits.length)} with visits)` : "More countries (none with visits)";
}

function option(k, count, folded = false) {
  const name = countryName(k);
  const zero = folded ? "not counted by name in this period" : "no visits in this period";
  return {
    value: k,
    label: `${name}: ${count == null ? "visits not counted" : count ? `${n(count)} visit${count === 1 ? "" : "s"}` : zero}`,
    body: [flagEl(k), h("span", { class: "pl-code" }, country(k)), h("span", { class: "pl-name" }, name),
      count ? h("span", { class: "vq-n" }, n(count)) : null],
  };
}

/* A row's chips: the values with visits (the top few countries), the picked one always; for
   the countries, a "More countries" button that opens the searchable list of every other one
   (`menu`, pick-list.js). No figures for the period (SKALD-81): "-" and why, never 0. */
function chips(m, s, dim, counts, top, pending, menu, why = "not counted yet for this period") {
  const picked = s[dim] || "";
  // SKALD-81: no figures for the period (Yesterday before it closes, today's count withheld):
  // no count, never 0, and why.
  if (counts === undefined) {
    return [...(picked ? [chip(dim, picked, undefined, true)] : []), h("span", { class: "tf-none" }, why)];
  }
  let vals = ranked(counts || {}, (k) => !HIDE.has(k)).map(([k, v]) => [k, v]);
  if (top) vals = vals.slice(0, top);
  if (picked && !vals.some(([k]) => k === picked)) vals.push([picked, counts ? counts[picked] || 0 : null]);
  const out = vals.map(([k, v]) => chip(dim, k, pending ? null : v, k === picked));
  if (counts === null && !pending) out.push(h("span", { class: "tf-none" }, "not split by the other filters for this period"));
  else if (!vals.length) out.push(h("span", { class: "tf-none" }, "no visits in this period"));
  if (dim === "country" && top && menu) {
    const more = moreCountries(m.options?.country, pending ? null : counts, new Set(vals.map(([k]) => k)));
    const groups = more.known
      ? [{ title: "With visits in this period", items: more.visits.map((k) => option(k, counts[k])) },
        { title: more.folded ? "Not counted by name in this period (a few visits may be among the others)" : "No visits in this period",
          muted: true, items: more.none.map((k) => option(k, 0, more.folded)) }]
      : [{ title: pending ? "Every other country, A to Z (counting…)" : "Every other country, A to Z", items: more.none.map((k) => option(k, null)) }];
    menu.update(groups, moreWords(more));
    if (more.visits.length || more.none.length) out.push(menu.button);
  }
  return out;
}

/* Why a period has no figures, in a chip row's words. */
function noneWords(m, r) {
  if (r.kind === "today") return m.live?.day === m.today && m.live?.state === "withheld" ? "withheld for today so far: it did not add up" : "not counted yet today";
  const states = new Set((r.days || []).map((d) => d.state));
  return states.size === 1 && states.has("withheld") ? "withheld for this period: it did not add up" : "not counted yet for this period";
}

export function sharedBar(m, s) {
  if (s.tab === "traffic/pages" && s.page) return null;    // a page's story has a period of its own
  const { r, t } = figures(m, s);
  const picks = picksOf(s);
  const rows = h("div", { class: "vq tf-rows" });
  const menu = pickList({ id: "tf-more-countries", key: "country|more", label: "Every other country: search by name or code",
    find: countryFinds, pick: (v) => pickTo(`country|${v}`, { country: v }) });
  for (const [dim, title, top] of ROWS) {
    const label = h("span", { class: "vq-l" }, title);
    const row = h("div", { class: "vq-g", role: "group", "aria-label": title });
    // The country list's panel sits beside its row, not in it: a phone's row scrolls sideways
    // and would cut it off.
    rows.append(dim === "country" ? h("div", { class: "tf-crow" }, row, menu.panel) : row);
    const fill = (counts, pending, why) => {
      const had = globalThis.document?.activeElement === menu.button;   // a second fill moves the button: keep its focus
      row.replaceChildren(label, ...chips(m, s, dim, counts, top, pending, dim === "country" ? menu : null, why));
      if (had && dim === "country" && menu.button.isConnected) menu.button.focus({ preventScroll: true });
      focusBack(rows);
    };
    const others = picks.filter(([k]) => k !== dim);
    if (!t) { fill(undefined, false, noneWords(m, r)); continue; }
    const own = t.by?.[dim] || {};
    if (!others.length) { fill(own, false); continue; }
    fill(own, true);
    // A filtered count not known (today's visits not yet today's count) is said, never 0.
    narrow(m, s, r, { picks: others }).then((got) => fill(got.a && got.a.readers != null ? got.a.by[dim] : null, false)).catch(() => fill(null, false));
  }
  const words = picks.length
    ? `Showing ${picks.map(([k, v]) => (k === "country" ? countryName(v) : shown(v))).join(", ")} only, on these four tabs. It stays on as you move between them.`
    : "Pick a country, source or device: Visitors, Sources, Pages and Places & devices then show only those visits. It stays on as you move between them.";
  const side = h("div", { class: "tf-side" }, h("p", null, words, " Counts are visits in the period above."),
    picks.length ? h("button", { type: "button", class: "btn", "data-f": "clear", onclick: () => pickTo("country|first", { country: "", source: "", device: "" }) }, "Clear filter") : null);
  const bar = h("section", { class: `tf${picks.length ? " on" : ""}`, "aria-label": "Filter for Visitors, Sources, Pages and Places & devices" },
    h("div", null, h("p", { class: "tf-tag" }, "Filter for Visitors, Sources, Pages and Places & devices"), rows), side);
  focusBack(bar);
  return bar;
}

/* After a pick, the control picked (or, after Clear, the first chip) takes the focus again. */
function focusBack(root) {
  if (!refocus) return;
  const want = refocus;
  setTimeout(() => {
    if (!root.isConnected || refocus !== want) return;
    const el = want === "country|first" ? root.querySelector(".vq-c") : root.querySelector(`[data-f="${globalThis.CSS?.escape ? globalThis.CSS.escape(want) : want}"]`);
    if (el) { el.focus({ preventScroll: true }); refocus = ""; }
  }, 0);
}
