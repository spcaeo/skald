// The drawer's headline (SKALD-81): a value's figure over the period, taken from the same list
// the tab that lists it reads, so the drawer and its row never disagree.
//
//   no filter    the period's totals (data.js figures: the whole days' lists added up; today:
//                the live count). A value missing from a list that folded its tail
//                ("(all others)") or cut it (a day's top pages) is not known, never 0.
//   the filter   Traffic's shared filter (country, source, device; narrow.js), only on the four
//                tabs that share it (Visitors, Sources, Pages, Places & devices; not a page's
//                story): the same crossed figures those tabs show under it, Compare's B asked
//                in the same answer. A list the filter cannot split, or an answer that does
//                not add up, is said, never the whole site's figure.
//   not counted  no whole day of the period stored yet (Yesterday before it closes): the tab's
//                own "not counted yet" words (tabs/common.js nothing), never 0.
//
// "The same figure as its row" is said only where the tab lists this very figure (ROW_TABS);
// elsewhere the drawer says which tab lists it, since a tab's row can count something else
// (Visitors › Where visits ended counts exits, Sources › Tag problems counts tagged visits).

import { h, n, short, weekday } from "./ui.js";
import { figures } from "./data.js";
import { narrow, picksOf, sharedTab } from "./narrow.js";
import { compareOf } from "./mode-compare.js";
import { pickWords } from "./tabs/tr-narrowed.js";
import * as S from "./state.js";
import { waitBox } from "./ui/loader.js";

const OTHER = "(all others)";
const SECTION = { traffic: "Traffic", ai: "AI & bots" };
const VISITORS = ["visitor", "visitors"];
/* What the figure counts for each kind of value, where the totals keep it, and the tab that lists it. */
const ROWS = {
  landing: { unit: VISITORS, get: (t) => t.by?.landing, tab: "traffic/pages" },
  // A day keeps its top pages and cuts the rest (no "(all others)" row): one missing is not known.
  path: { unit: ["page view", "page views"], get: (t) => t.pages, unfiltered: "page views are not kept by country, source or device", cut: true, tab: "traffic/pages" },
  country: { unit: VISITORS, get: (t) => t.by?.country, tab: "traffic/places" },
  device: { unit: VISITORS, get: (t) => t.by?.device, tab: "traffic/places" },
  browser: { unit: VISITORS, get: (t) => t.by?.browser, tab: "traffic/places" },
  os: { unit: VISITORS, get: (t) => t.by?.os, tab: "traffic/places" },
  source: { unit: VISITORS, get: (t) => t.by?.source, tab: "traffic/sources" },
  campaign: { unit: VISITORS, get: (t) => t.by?.campaign, tab: "traffic/sources" },
  referrer: { unit: VISITORS, get: (t) => t.by?.referrer, unfiltered: "referring sites are not in the crossed figures", tab: "traffic/sources" },
  // AI & bots › Assistants lists the visits that followed an assistant's citation (cited_by).
  assistant: { unit: ["visit it sent", "visits it sent"], get: (t) => t.cited_by, unfiltered: "the visits an assistant sent are counted for every visitor only", tab: "ai/assistants" },
};
/* The tabs whose rows list each figure itself: there, the headline is "the same as its row". */
const ROW_TABS = { "traffic/pages": ["landing", "path"], "traffic/places": ["country", "device", "browser", "os"],
  "traffic/sources": ["source", "campaign", "referrer"], "ai/assistants": ["assistant"] };
export const headlineDims = Object.keys(ROWS);

/* The filter's picks where it holds: the four tabs that share it, not a page's story. */
export function picksHere(s) {
  return sharedTab(s.tab) && !(s.tab === "traffic/pages" && s.page) ? picksOf(s) : [];
}

/* "Mon 30 Nov" for one day, "24 Nov to 30 Nov" for more, "25 Nov to today (so far)" with today. */
export function spanWords(r) {
  if (r.kind === "today") return "today so far";
  if (r.inc) return `${short(r.first)} to today (so far)`;
  return r.first === r.last ? `${weekday(r.first)} ${short(r.first)}` : `${short(r.first)} to ${short(r.last)}`;
}

/* One figure from a list: the value's own, 0 when the list is whole and lacks it, else null
   (a list that folded its tail, or one that cuts it). */
function from(list, value, cut = false) {
  if (!list) return { value: null, why: "not recorded" };
  if (Object.prototype.hasOwnProperty.call(list, value)) return { value: list[value] };
  return list[OTHER] || cut ? { value: null, why: "folded" } : { value: 0 };
}

/* Promise of {state, value, unit, why, filtered, r, row}. state: "ok", "uncounted", "not_split",
   "withheld", "folded" or "not_recorded". null when the value has no figure of its own. */
export function rowFigure(m, s, dim, value, picks = picksHere(s)) {
  const row = ROWS[dim];
  if (!row) return null;
  const { r, t } = figures(m, s);
  const base = { unit: row.unit, filtered: picks.length > 0, r, row: (ROW_TABS[s.tab] || []).includes(dim), tab: row.tab };
  if (!t) return Promise.resolve({ ...base, state: "uncounted", value: null });
  if (!picks.length) {
    const got = from(row.get(t), value, row.cut);
    return Promise.resolve({ ...base, state: got.value == null ? (got.why === "folded" ? "folded" : "not_recorded") : "ok", value: got.value });
  }
  if (row.unfiltered) return Promise.resolve({ ...base, state: "not_split", value: null, why: row.unfiltered });
  // The tab asks with Compare's B when Compare is on: the same answer, asked once (narrow.js).
  const c = compareOf(m, s);
  return narrow(m, s, r, { picks, b: c?.ok ? c.b : null }).then((N) => {
    if (!N.a || N.a.readers == null) return { ...base, state: "withheld", value: null, why: (N.problems || []).join(" ") || "The filtered figures did not add up." };
    const list = N.a.by?.[dim];
    if (list == null) return { ...base, state: "not_split", value: null, why: "this list is not in the crossed figures this page has for the period" };
    // Worked out on this page from its daily cube, a busy day's smallest combinations are left
    // out (versuslocal.js): one missing there is not known, never 0.
    const got = from(list, value, String(N.how || "").startsWith("page"));
    return { ...base, state: got.value == null ? "folded" : "ok", value: got.value };
  });
}

/* The headline's words for a figure: "2 visitors from Singapore, 24 Nov to 30 Nov". */
export function headlineWords(f, s) {
  const unit = f.value === 1 ? f.unit[0] : f.unit[1];
  const who = f.filtered ? ` ${pickWords(s)}` : "";
  return `${unit}${who}, ${spanWords(f.r)}`;
}

/* The line under the figure: the same as its row where the tab lists it, else which tab does. */
export function sourceWords(f) {
  if (f.row) return f.filtered ? "The same figure as its row, with the filter on: only the matching visits." : "The same figure as its row on the tab.";
  const where = `${SECTION[f.tab.split("/")[0]] || ""} › ${S.nameOf(f.tab) || "its tab"}`.replace(/^ › /, "");
  return `As ${where} lists it${f.filtered ? ", with the filter on" : ""}. A row on this tab can count something else.`;
}

/* The headline section, filled when the figure comes; `notCounted` draws the tab's note. */
export function headline(m, s, dim, value, notCounted, picks = picksHere(s)) {
  const got = rowFigure(m, s, dim, value, picks);
  if (!got) return null;
  const box = h("section", { class: "s dd-head", "aria-live": "polite" }, waitBox("Counting…"));
  got.then((f) => {
    if (f.state === "uncounted") { box.replaceChildren(notCounted()); return; }
    const say = (words) => box.replaceChildren(h("p", { class: "empty" }, words));
    if (f.state === "withheld") return say(`Not shown for the visits ${pickWords(s)}: ${f.why} Clear the filter to see every visit.`);
    if (f.state === "not_split") return say(`Not split by the filter: ${f.why}. Clear the filter to see its figure for every visit.`);
    if (f.state === "folded") return say(`Not known for ${spanWords(f.r)}: it is below the lists the days keep (their tail is folded or cut), so its own figure is not kept. Never 0.`);
    if (f.state === "not_recorded") return say(`Not recorded for ${spanWords(f.r)}.`);
    box.replaceChildren(h("div", { class: "dd-kpis" }, h("div", null, h("b", null, n(f.value)), h("span", null, headlineWords(f, s)))),
      h("p", { class: "note" }, sourceWords(f)));
  }).catch((e) => box.replaceChildren(h("p", { class: "empty" }, `The figure could not be worked out: ${e.message || e}.`)));
  box.figure = got;
  return box;
}
