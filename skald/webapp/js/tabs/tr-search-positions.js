// Traffic > Search › Positions (SKALD-74): the story of the site's positions, from
// search/reports.py's `positions` in search.json and GET api/search-find (search/drill.py).
//
//   1. "Is the site moving up?": per day (week, month), how many searches sat in the top 3,
//      4 to 10, 11 to 20 and past 20, stacked (`bands`), all or people only
//   2. Compare up to COMPARE lines: tick rows; the choice is in the address (secmp_view)
//   3. Biggest drops and climbs, judged on final days only (each row's `trend`)
//   4. Clicks as bars under the position line: in each row's drawer (tr-search-reports.js)
//   5. People only: the likely-automated searches (SKALD-75) marked, left out or alone
//      (sepeo_view)
//   6. Opening a page shows its searches' lines, a search its pages (tr-search-drill.js)
//   7. Every tracked row, not only the TRACK shown: "Search all" asks the helper (sefind_view)
//
// Every choice is in the address (tablestate.js subView), so a link brings the view back.

import { h, n, short } from "../ui.js";
import { table } from "../table.js";
import { help } from "../ui/help.js";
import { pill } from "../ui/pill.js";
import { subView } from "../tablestate.js";
import { getJSON } from "../data.js";
import { spark, moveWords, pathOf, pos, keepAll, KEPT as RK } from "./tr-search-reports.js";
import { linesChart, bandChart } from "./tr-search-lines.js";
import { autoPill, AUTO_LABEL, queryText } from "./tr-search-drill.js";
import { waitBox } from "../ui/loader.js";

export const KEPT = { people: subView("sepeo"), cmp: subView("secmp"), find: subView("sefind") };
export const COMPARE = 5;
const SEP = "\n";
const FLAGS = 5;
const PEOPLE = [["all", "All searches"], ["people", "People only"], ["auto", AUTO_LABEL]];

function seg(label, items, value, pick) {
  return h("div", { class: "seg plain", role: "group", "aria-label": label },
    items.map(([k, w]) => h("button", { type: "button", "aria-pressed": String(value === k), onclick: () => pick(k) }, w)));
}

export const picked = () => (KEPT.cmp.get() ? KEPT.cmp.get().split(SEP).filter(Boolean) : []);
export function toggle(key) {
  const now = picked();
  const next = now.includes(key) ? now.filter((k) => k !== key) : [...now, key].slice(-COMPARE);
  KEPT.cmp.set(next.join(SEP));
  return next;
}

/* A row's trend in words: "2.6 to 5.9, down 3.2" (first 3 final days against the last 3). */
export function trendWords(t) {
  if (!t) return "-";
  return `${pos(t.from)} to ${pos(t.to)}${t.flag ? `, ${t.flag === "drop" ? "down" : "up"} ${Math.abs(t.change).toFixed(1)}` : ""}`;
}

/* The flagged rows: the biggest drops and climbs, FLAGS of each. */
export function flagged(rows) {
  const drops = rows.filter((r) => r.trend?.flag === "drop").sort((a, b) => a.trend.change - b.trend.change);
  const climbs = rows.filter((r) => r.trend?.flag === "climb").sort((a, b) => b.trend.change - a.trend.change);
  return { drops, climbs };
}

/* The bands' story in one line: the first final bucket against the last. */
export function bandsLine(buckets, bands, per) {
  const final = buckets.map((b, i) => [b, bands[i]]).filter(([b, v]) => !b.provisional && v.some((x) => x));
  if (final.length < 2) return "";
  const [[b0, a], [b1, z]] = [final[0], final.at(-1)];
  const top10 = (v) => v[0] + v[1];
  const d = top10(z) - top10(a);
  return `In the top 10: ${n(top10(a))} searches ${per === "day" ? "on" : "in the stretch from"} ${short(b0.first)}, ${n(top10(z))} ${per === "day" ? "on" : "in the stretch from"} ${short(b1.first)} (${d === 0 ? "no change" : `${d > 0 ? "up" : "down"} ${n(Math.abs(d))}`}); in the top 3: ${n(a[0])}, then ${n(z[0])}. Final days only.`;
}

function rowsOf(block, kind, show) {
  return (block.rows || []).map((r) => ({ ...r, label: kind === "page" ? pathOf(r.key) : r.key, flag: r.trend?.flag || null }))
    .filter((r) => kind !== "query" || show === "all" || (show === "people" ? !r.auto : !!r.auto));
}

function columns(kind, per, label, onPick) {
  const chosen = new Set(picked());
  return [
    { key: "cmp", label: "Compare", copy: false, filter: false, sort: (r) => (chosen.has(r.key) ? 1 : 0), csv: () => "",
      fmt: (_, r) => h("input", { type: "checkbox", class: "se-cmp", checked: chosen.has(r.key) || null, "aria-label": `Compare ${r.label}`,
        onclick: (e) => { e.stopPropagation(); onPick(r.key); } }) },
    kind === "page" ? { key: "label", label: "Page", path: true, href: (r) => r.key }
      : { key: "label", label: "Query", copy: "text", copyValue: (r) => r.key, csv: (r) => r.key, find: (r) => r.key, fmt: (v, r) => h("span", { class: "se-q" }, queryText(v), autoPill(r.auto)) },
    { key: "position", label: "Average", type: "num", fmt: pos, title: `Average position over ${label}` },
    { key: "first", label: "Start", type: "num", fmt: pos },
    { key: "last", label: "Latest", type: "num", fmt: pos },
    { key: "change", label: "Move", type: "num", fmt: moveWords, title: "Up: a better place (a smaller number). First point against the latest" },
    { key: "flag", label: "Trend", filter: "enum", sort: (r) => r.trend?.change ?? 0, title: "The first 3 final days against the last 3 (whole buckets for 3 and 16 months)",
      fmt: (v, r) => (v ? h("span", { class: "se-q" }, pill(v === "drop" ? "bad" : "good", v === "drop" ? "Drop" : "Climb"), h("span", { class: "muted" }, trendWords(r.trend))) : h("span", { class: "muted" }, trendWords(r.trend))),
      csv: (r) => (r.flag ? `${r.flag}: ${trendWords(r.trend)}` : trendWords(r.trend)) },
    { key: "impressions", label: "Impressions", num: true },
    { key: "clicks", label: "Clicks", num: true, hide: true },
    { key: "auto", label: "Likely automated", hide: true, filter: "enum", fmt: (v) => (v ? AUTO_LABEL : "No"), csv: (r) => (r.auto ? AUTO_LABEL : "") },
    { key: "points", label: `Per ${per}`, copy: false, filter: false, sort: (r) => r.change ?? -999, fmt: (v) => spark(v || []), csv: (r) => (r.points || []).map((x) => (x == null ? "" : x)).join(" ") },
  ].filter((c) => kind === "query" || c.key !== "auto");
}

function flagsBlock(rows, open, kind) {
  const { drops, climbs } = flagged(rows);
  if (!drops.length && !climbs.length) return h("p", { class: "note" }, "No drop or climb of 3 places or more (and a quarter or more of its position) over the final days.");
  const item = (r) => h("li", null, h("button", { type: "button", class: "linkish", onclick: () => open(kind, r.key) }, r.label), ` ${trendWords(r.trend)}`, r.auto ? h("span", null, " ", autoPill(r.auto)) : null);
  return h("div", { class: "cols se-flags" },
    h("div", null, h("h3", null, `Biggest drops (${n(drops.length)})`), drops.length ? h("ol", null, drops.slice(0, FLAGS).map(item)) : h("p", { class: "muted" }, "None.")),
    h("div", null, h("h3", null, `Biggest climbs (${n(climbs.length)})`), climbs.length ? h("ol", null, climbs.slice(0, FLAGS).map(item)) : h("p", { class: "muted" }, "None.")));
}

/* Search every row of the period (not only the tracked): the helper's answer as a table.
   One question is asked once (a redraw reuses its answer); an older answer that comes back
   after a newer question is dropped. */
const ANSWERS = new Map();
let asked = 0;
function findBlock(kind, perKey, per, block, open) {
  const box = h("div", { class: "se-find" });
  const input = h("input", { type: "search", value: KEPT.find.get(), placeholder: kind === "page" ? "Part of a page's address" : "Part of a search", "aria-label": `Search all ${n(block.keys)} tracked ${kind === "page" ? "pages" : "searches"}` });
  input.value = KEPT.find.get();
  const out = h("div", { role: "status", "aria-live": "polite" });
  const run = async () => {
    const q = input.value.trim();
    KEPT.find.set(q);
    if (!q) { out.replaceChildren(); return; }
    const url = `api/search-find?kind=${kind}&q=${encodeURIComponent(q)}&per=${perKey}`;
    const mine = ++asked;
    if (!ANSWERS.has(url)) out.replaceChildren(waitBox("Searching…"));
    const got = ANSWERS.has(url) ? ANSWERS.get(url) : await getJSON(url).catch(() => null);
    if (got?.ok) ANSWERS.set(url, got);
    if (mine !== asked) return;              // a newer question was asked meanwhile
    if (!got?.ok) { out.replaceChildren(h("p", { class: "note" }, "Search all is answered by Skald's server; it did not answer here.")); return; }
    const rows = (got.rows || []).map((r) => ({ ...r, label: kind === "page" ? pathOf(r.key) : r.key, flag: r.trend?.flag || null }));
    out.replaceChildren(h("p", { class: "se-line" }, `${n(got.matched)} of ${n(got.keys)} ${kind === "page" ? "pages" : "searches"} hold "${q}"${got.matched > rows.length ? `; the ${n(rows.length)} most shown are listed` : ""}.`),
      rows.length ? table(columns(kind, per, "these days", () => {}).filter((c) => c.key !== "cmp"), { caption: `Every ${kind} holding ${q}`, ns: kind === "page" ? "sefindp" : "sefindq", rows, sortKey: "impressions", limit: 10, search: false,
        file: `search-find-${kind}.csv`, rowDrill: false, onRow: (r) => open(kind, r.key) }) : "");
  };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") run(); });
  box.append(h("div", { class: "se-bar" }, input, h("button", { type: "button", class: "btn", onclick: run }, `Search all ${n(block.keys)}`)), out);
  if (input.value) run();
  return box;
}

export function positions(period, { open, label, perKey = "28", marksFor = () => [] }) {
  const p = period.positions;
  if (!p) return null;
  const per = p.size === 1 ? "day" : `${p.size} days`;
  const prov = (p.buckets || []).filter((b) => b.provisional).length;
  const helpEl = help("Position tracking", { guide: "search#position-tracking", text: [
    "Google's position is an average: the site's best place in each result shown, weighted by impressions. It is not a rank you can check by searching: it differs by place, device and person.",
    `Each point is one ${per}. Lower is better: 1 is the top result. Move compares the first point with the latest; Trend compares the first 3 final ${p.size === 1 ? "days" : "points"} with the last 3, never a provisional one, and flags a drop or climb of 3 places or more that is also a quarter or more of the position.`,
    "The chart on top counts every search with a row in each day (not only the tracked): how many were in the top 3, 4 to 10, 11 to 20 and past 20.",
    `Likely automated: a search written with search operators (site:, inurl: …), one shown in bursts and almost never clicked, or a long machine-like one never clicked (SEO checks, monitoring tools, rank trackers, AI agents). People only leaves them out; they are never deleted.`,
    prov ? `The newest ${prov === 1 ? "point is" : `${prov} points are`} provisional: Google may still change ${prov === 1 ? "it" : "them"}. Hatched in the chart, hollow and dashed in the lines.` : "Every point here is from final days.",
    "The 100 queries and the 100 pages shown most are tracked; Search all looks through every one.",
  ] });
  const wrap = h("section", { class: "s se-rep" });
  const paint = () => {
    const kind = RK.kind.get() === "page" ? "page" : "query";
    const show = ["people", "auto"].includes(KEPT.people.get()) ? KEPT.people.get() : "all";
    const block = p[kind] || { rows: [], keys: 0 };
    const rows = rowsOf(block, kind, show);
    const onPick = (key) => { toggle(key); paint(); };
    const tools = h("div", { class: "se-bar" },
      seg("Queries or pages", [["query", "Queries"], ["page", "Pages"]], kind, (k) => { RK.kind.set(k, "query"); RK.all.set(""); KEPT.cmp.set(""); paint(); }),
      kind === "query" ? seg("Which searches", PEOPLE, show, (k) => { KEPT.people.set(k, "all"); RK.all.set(""); paint(); }) : null);
    const bands = p.bands?.[show === "people" ? "people" : "all"];
    const chart = show !== "auto" && bands ? bandChart(p.buckets, bands, { label: "Searches by position band, per bucket" }) : null;
    const keys = picked();
    const chosen = keys.map((k) => (block.rows || []).find((r) => r.key === k)).filter(Boolean);
    const cmp = chosen.length ? linesChart(p.buckets, chosen.map((r) => ({ name: kind === "page" ? pathOf(r.key) : r.key, points: r.points })),
      { label: "Positions compared", marks: kind === "page" && chosen.length === 1 ? marksFor(pathOf(chosen[0].key)) : [] }) : null;
    const t = table(columns(kind, per, label, onPick), { caption: kind === "page" ? "Position of pages" : "Position of queries", ns: kind === "page" ? "sepospg" : "seposq", rows, file: `search-positions-${kind}.csv`,
      sortKey: "impressions", limit: 10, placeholder: `Search the ${n(rows.length)} shown`, empty: show === "auto" ? "No search here is marked likely automated." : "No position in these days.", rowDrill: false,
      onRow: (r) => open(kind, r.key) });
    const tracked = block.keys > (block.rows || []).length ? ` The ${n(block.rows.length)} shown most of ${n(block.keys)} are tracked; Search all looks through every one.` : "";
    wrap.replaceChildren(...[h("div", { class: "card-h start" }, h("h2", null, "Position tracking"), helpEl), tools,
      chart ? h("h3", null, "Is the site moving up?") : null, chart,
      chart ? h("p", { class: "note" }, bandsLine(p.buckets, bands, per) || `How many searches sat in each band per ${per}.`, prov ? " Hatched: provisional." : "") : null,
      h("h3", null, "Biggest drops and climbs"), flagsBlock(rowsOf(block, kind, show), open, kind),
      cmp ? h("h3", null, `Compared (${chosen.length} of ${COMPARE})`) : null, cmp,
      cmp ? h("div", { class: "se-bar" }, h("button", { type: "button", class: "btn", onclick: () => { KEPT.cmp.set(""); paint(); } }, "Clear the comparison")) : null,
      h("p", { class: "se-line" }, `Google's position is an average, weighted by impressions; 1 is the top. One point per ${per}.${tracked} Tick up to ${COMPARE} rows to compare them.`),
      keepAll(t, `pos-${kind}`), findBlock(kind, perKey, per, block, open)].filter(Boolean));
  };
  paint();
  return wrap;
}
