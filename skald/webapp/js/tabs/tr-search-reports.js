// Traffic > Search: Search Console's reports, from the days Skald already synced
// (skald/search/reports.py, each period of search.json): where a page could win
// more clicks (opportunities), the queries that came and went (new and lost, on whole
// days only), the drawers' position chart (clicks as bars under it, SKALD-74), and how
// much of the period the history holds (coverage). Drawn by tabs/tr-search.js, one
// section at a time; Positions is tabs/tr-search-positions.js.
//
// The address keeps every choice (tablestate.js subView, <ns>_view): the rule shown
// (seopr), new or lost (senl), queries or pages (sepk), and which list is fully shown
// (seall, "Show all"). Each table keeps its sort, filters and search under its own name.
// Method, thresholds and caveats are behind each "?" (help()); the screen holds the
// figures and one line each.

import { markerSvg } from "../page-dates.js";
import { h, n, esc, short } from "../ui.js";
import { table } from "../table.js";
import { help } from "../ui/help.js";
import { pill } from "../ui/pill.js";
import { subView } from "../tablestate.js";
import { autoPill, queryText } from "./tr-search-drill.js";

export const KEPT = { rule: subView("seopr"), side: subView("senl"), kind: subView("sepk"), all: subView("seall") };
const COLOR = "var(--g-search_engines)";

const pct = (v) => (v == null ? "-" : `${(v * 100).toFixed(v < 0.1 ? 1 : 0)}%`);
// The stored CTR is rounded to 4 places (6 clicks in 500,000 is 0.0000): work it out again.
const rateOf = (x) => (x.impressions ? x.clicks / x.impressions : x.ctr);
// A click rate for an opportunity: a tiny one is "<0.01%", never "0.0%" beside its clicks (SKALD-66).
const ctrFine = (v) => (v == null ? "-" : v === 0 ? "0%" : v < 0.0001 ? "<0.01%" : v < 0.01 ? `${(v * 100).toFixed(2)}%` : pct(v));
export const pos = (v) => (v == null ? "-" : v.toFixed(1));
const plural = (k, one, many = `${one}s`) => `${n(k)} ${k === 1 ? one : many}`;
export const pathOf = (url) => { try { return new URL(url).pathname || "/"; } catch { return url; } };
const span = (a, b) => (a === b ? short(a) : `${short(a)} to ${short(b)}`);

// ------------------------------------------------------------------ words

/* The coverage of a period in plain lines (none when every day is there and final). */
export function coverageLines(cov, tool = "Search Console") {
  if (!cov) return [];
  const out = [];
  if (!cov.stored) return [`${tool} has no figures for these days.`];
  if (cov.before_history) out.push(`Only ${n(cov.stored)} of these ${n(cov.days)} days are in the history here: it starts ${short(cov.history_first)}.`);
  if ((cov.missing || []).length) out.push(`${plural(cov.missing.length, "day")} ${cov.missing.length === 1 ? "has" : "have"} no figures: ${cov.missing.slice(0, 5).map(short).join(", ")}${cov.missing.length > 5 ? ", ..." : ""}.`);
  const p = cov.provisional || [];
  if (p.length) out.push(`${p.length === 1 ? `${short(p[0])} is` : `The newest ${n(p.length)} days (${span(p[0], p.at(-1))}) are`} provisional: ${tool === "Search Console" ? "Google" : "Bing"} may still change ${p.length === 1 ? "it" : "them"}.`);
  if (cov.empty) out.push(`${tool} shows no impressions for the site in these days.`);
  return out;
}

export const RULE_WORDS = { low_ctr: "Rarely clicked", near: "Positions 8-20" };

/* A figure next to its rule's line, never rounded onto it: 7.96 is "7.96", not "8.0 (better than 8)". */
const edge = (v, line, fmt, fine, scale = 1) => (v != null && v !== line && Number.parseFloat(fmt(v).replace(/[<%]/g, "")) === line * scale ? fine(v) : fmt(v));
/* Why a query is an opportunity, in this period's own numbers (reports.py rule_of). */
export function whyOpp(x, r = {}) {
  const near = r.near || [8, 20];
  if (x.rule === "low_ctr") return `Shown ${n(x.impressions)} times (${n(r.many)} or more), already high at position ${edge(x.position, r.high ?? 8, pos, (v) => v.toFixed(2))} (better than ${r.high ?? 8}), but clicked ${n(x.clicks)} ${x.clicks === 1 ? "time" : "times"} (${edge(rateOf(x), r.low_ctr ?? 0.01, ctrFine, (v) => `${(v * 100).toFixed(3)}%`, 100)}, under ${(r.low_ctr ?? 0.01) * 100}%): a clearer title and description can win the clicks.`;
  if (x.rule === "near") return `At position ${edge(x.position, x.position < 14 ? near[0] : near[1], pos, (v) => v.toFixed(2))} (${near[0]} to ${near[1]}: the foot of page one or page two) and shown ${n(x.impressions)} times (${n(r.some)} or more): a stronger page can lift it to the top.`;
  return "";
}
/* The cells that met the query's rule. */
export const HITS = { low_ctr: ["impressions", "ctr", "position"], near: ["impressions", "position"] };
const hit = (x, key, text) => (HITS[x.rule]?.includes(key) ? h("span", { class: "se-hit", title: "This met the rule" }, text) : text);
const RULE_KIND = { low_ctr: "warn", near: "info" };

/* A move in position: positive is up (a smaller number is a better place). */
export function moveWords(change) {
  if (change == null) return "-";
  if (Math.abs(change) < 0.05) return "no change";
  return `${change > 0 ? "up" : "down"} ${Math.abs(change).toFixed(1)}`;
}

/* Why new and lost queries are not listed, in plain words; null when they are. */
export function changesWhy(ch, label) {
  if (!ch) return "No figures yet.";
  if (ch.state === "ok") return null;
  if (ch.state === "too_long") return `Not for ${label}: the period and the one before it are longer than the 16 months Search Console keeps. Pick a shorter period.`;
  if (ch.state === "no_final") return "Not yet: Search Console has no final day yet. Its newest days are provisional, and only whole days are compared.";
  if (ch.state === "short") {
    const from = ch.need_from ? short(ch.need_from) : "";
    return `Not yet: this needs whole days from ${from}${ch.history_first ? `, and the history here starts ${short(ch.history_first)}` : ""}${ch.not_whole ? ` (${plural(ch.not_whole, "day")} missing or still provisional)` : ""}. Pick a shorter period, or fetch more history in Settings.`;
  }
  return "Not available.";
}

// ------------------------------------------------------------------ the tiles' change (SKALD-66)

/* A tile's change against the N days just before (reports.py `earlier`), or null when the
   earlier period is not whole. Clicks and impressions by %, CTR in points, position in
   places: a smaller position is better, so a fall is drawn "up" (green) with "better". */
export function changeOf(kind, now, before) {
  if (now == null || before == null) return null;
  if (kind === "clicks" || kind === "impressions") {
    if (!before) return now ? { dir: "up", arrow: "▲", text: "new: none before", words: `up from none` } : { dir: "same", arrow: "", text: "no change", words: "no change" };
    const p = ((now - before) / before) * 100;
    if (Math.abs(p) < 0.5) return { dir: "same", arrow: "", text: "no change", words: "no change" };
    const big = Math.abs(p) >= 10 ? Math.round(Math.abs(p)) : Math.abs(p).toFixed(1).replace(/\.0$/, "");
    return { dir: p > 0 ? "up" : "down", arrow: p > 0 ? "▲" : "▼", text: `${big}%`, words: `${p > 0 ? "up" : "down"} ${big}%` };
  }
  if (kind === "ctr") {
    const d = (now - before) * 100;
    if (Math.abs(d) < 0.005) return { dir: "same", arrow: "", text: "no change", words: "no change" };
    const v = Math.abs(d) < 0.1 ? Math.abs(d).toFixed(2) : Math.abs(d).toFixed(1);
    return { dir: d > 0 ? "up" : "down", arrow: d > 0 ? "▲" : "▼", text: `${v} pts`, words: `${d > 0 ? "up" : "down"} ${v} percentage points` };
  }
  const d = now - before;                      // position: lower is better
  if (Math.abs(d) < 0.05) return { dir: "same", arrow: "", text: "no change", words: "no change" };
  const v = Math.abs(d).toFixed(1);
  return d < 0 ? { dir: "up", arrow: "▼", text: `${v} better`, words: `${v} places better` }
    : { dir: "down", arrow: "▲", text: `${v} worse`, words: `${v} places worse` };
}

/* The tile's own change element: arrow, change, and what it was before. */
export function changeEl(kind, now, e, fmt) {
  if (!e || e.state !== "ok") return null;
  // CTR from the clicks and impressions: the stored one is rounded to 4 places (SKALD-66 review).
  const was = kind === "ctr" ? (e.impressions ? e.clicks / e.impressions : null) : e[kind];
  const c = changeOf(kind, now, was);
  if (!c) return null;
  return h("span", { class: `se-chg ${c.dir}`, title: `${c.words}; ${short(e.first)} to ${short(e.last)}: ${fmt(was)}` },
    c.arrow ? h("span", { "aria-hidden": "true" }, `${c.arrow} `) : null, h("span", { class: "vh" }, `${c.words}. `), h("span", { "aria-hidden": "true" }, c.text),
    h("span", { class: "was" }, ` · before ${fmt(was)}`));
}

/* One line under the tiles: what the change is against, or why there is none. */
export function earlierLine(e, label, provisional, engine = "google") {
  if (!e) return engine === "bing" ? "Bing's figures are not set against an earlier period." : null;
  if (e.state === "ok") {
    const prov = provisional ? ` The newest ${provisional === 1 ? "day is" : `${n(provisional)} days are`} provisional, so the newer figures may still change.` : "";
    return `Each change is against the ${label} just before: ${short(e.first)} to ${short(e.last)}.${prov}`;
  }
  if (e.state === "too_long") return `No change for ${label}: Search Console keeps 16 months, so there is no earlier ${label} to set them against.`;
  if (e.state === "now_short") return "No change: these days are not all in the history, so they are not set against the days before.";
  if (e.state === "short") return `No change: the ${label} before (${short(e.first)} to ${short(e.last)}) are not all in the history (${plural(e.missing, "day")} missing). A change is never worked out from part of a period.`;
  return null;
}

// ------------------------------------------------------------------ the shared bits

/* "Show all" kept in the address (seall=<id>): the table's own button, remembered. */
export function keepAll(t, id) {
  const more = t.querySelector?.(".more-rows");
  if (!more) return t;
  let restoring = false;
  more.addEventListener("click", () => { if (!restoring) KEPT.all.set(KEPT.all.get() === id ? "" : id); });
  if (KEPT.all.get() === id && !more.hidden) { restoring = true; more.click(); restoring = false; }
  return t;
}

function seg(label, items, value, pick) {
  return h("div", { class: "seg plain", role: "group", "aria-label": label },
    items.map(([k, w]) => h("button", { type: "button", "aria-pressed": String(value === k), onclick: () => pick(k) }, w)));
}

function headOf(title, helpEl, tools) {
  return h("div", { class: "card-h start" }, h("h2", null, title), helpEl, tools || null);
}

/* A small line of positions (1 at the top); a bucket with no position breaks the line. */
export function spark(points, { W = 84, H = 22 } = {}) {
  const have = points.filter((p) => p != null);
  if (!have.length) return h("span", { class: "muted" }, "-");
  const lo = Math.min(...have), hi = Math.max(...have);
  const k = points.length;
  const x = (i) => (k === 1 ? W / 2 : 2 + (i * (W - 4)) / (k - 1));
  const y = (v) => (hi === lo ? H / 2 : 2 + ((v - lo) / (hi - lo)) * (H - 4));
  let d = "";
  points.forEach((v, i) => { if (v == null) return; d += `${i && points[i - 1] != null ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; });
  const dots = points.map((v, i) => (v != null && (i === 0 || points[i - 1] == null) && (i === k - 1 || points[i + 1] == null)
    ? `<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="1.8" fill="${COLOR}"/>` : "")).join("");
  const el = h("span", { class: "se-spark", role: "img", "aria-label": `Position from ${pos(have[0])} to ${pos(have.at(-1))}` });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true"><path d="${d}" fill="none" stroke="${COLOR}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>${dots}</svg>`;
  return el;
}

/* A query's or a page's position per bucket, for its drawer: 1 at the top, dashed into a
   provisional bucket, a hollow ring on it, a gap where it had no row; and (SKALD-74) its
   clicks as bars under the line, so a fall that cost visits stands apart from one that did
   not. Each bucket says its figures on hover (a <title>). */
export function positionChart(posBlock, row, marks = []) {
  const b = posBlock?.buckets || [];
  const pts = row?.points || [];
  if (!b.length || !pts.some((p) => p != null)) return null;
  const clicked = row?.clicked || [];
  const hasClicks = clicked.some((c) => c);
  const W = 520, L = 36, R = 10, T = 12, B = 26, BAR = hasClicks ? 40 : 0;
  const H = 180 + (BAR ? BAR + 10 : 0);
  const lineBottom = H - B - (BAR ? BAR + 18 : 0);
  const have = pts.filter((p) => p != null);
  const top = Math.max(1, Math.floor(Math.min(...have))), bottom = Math.max(top + 1, Math.ceil(Math.max(...have)));
  const k = b.length, slot = (W - L - R) / Math.max(1, k);
  const x = (i) => L + slot * (i + 0.5);
  const y = (v) => T + ((v - top) / (bottom - top)) * (lineBottom - T);
  const out = [];
  const step = Math.max(1, Math.ceil((bottom - top) / 4));
  for (let v = top; v <= bottom; v += step) out.push(`<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text x="${L - 6}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${v}</text>`);
  const gap = k <= 10 ? 1 : k <= 31 ? 7 : 3;
  b.forEach((bk, i) => { if ((k - 1 - i) % gap === 0) out.push(`<text x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${esc(short(bk.last))}</text>`); });
  for (let i = 1; i < k; i++) {
    if (pts[i] == null || pts[i - 1] == null) continue;
    const dash = b[i].provisional || b[i - 1].provisional;
    out.push(`<line x1="${x(i - 1).toFixed(1)}" y1="${y(pts[i - 1]).toFixed(1)}" x2="${x(i).toFixed(1)}" y2="${y(pts[i]).toFixed(1)}" stroke="${COLOR}" stroke-width="2" stroke-linecap="round"${dash ? ' stroke-dasharray="4 4"' : ""}/>`);
  }
  pts.forEach((v, i) => {
    if (v == null) return;
    const lone = (i === 0 || pts[i - 1] == null) && (i === k - 1 || pts[i + 1] == null);
    if (b[i].provisional) out.push(`<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="4" fill="var(--surface)" stroke="${COLOR}" stroke-width="2"/>`);
    else if (lone) out.push(`<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="3.5" fill="${COLOR}"/>`);
  });
  if (BAR) {
    const most = Math.max(1, ...clicked.map((c) => c || 0));
    const floor = H - B;
    out.push(`<line class="axis" x1="${L}" x2="${W - R}" y1="${floor}" y2="${floor}"/><text x="${L - 6}" y="${floor - BAR + 9}" text-anchor="end">${esc(n(most))}</text><text x="${L - 6}" y="${floor}" text-anchor="end">0</text>`);
    clicked.forEach((c, i) => {
      if (!c) return;
      const hgt = (c / most) * BAR, bw = Math.max(1, slot * 0.6);
      out.push(`<rect class="se-clk" x="${(x(i) - bw / 2).toFixed(1)}" y="${(floor - hgt).toFixed(1)}" width="${bw.toFixed(1)}" height="${hgt.toFixed(1)}" fill="var(--g-people)" opacity="${b[i].provisional ? 0.35 : 0.7}"/>`);
    });
  }
  // SKALD-64: the page's updates, a dashed mark in their day's slot (page-dates.js).
  out.push(markerSvg(marks, b, x, T, lineBottom));
  b.forEach((bk, i) => {
    const when = bk.first === bk.last ? short(bk.first) : `${short(bk.first)} to ${short(bk.last)}`;
    const words = `${when}${bk.provisional ? " (provisional)" : ""}: position ${pos(pts[i])}, ${n(clicked[i] ?? 0)} clicks, ${n(row.shown?.[i] ?? 0)} impressions`;
    out.push(`<rect x="${(L + slot * i).toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${H - T - B}" fill="transparent"><title>${esc(pts[i] == null ? `${when}: no row` : words)}</title></rect>`);
  });
  const el = h("div", { class: "chart se-poschart" });
  const per = posBlock.size === 1 ? "day" : `${posBlock.size} days`;
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`Average position per ${per}, from ${pos(have[0])} to ${pos(have.at(-1))}; 1 is the top${BAR ? "; clicks as bars below" : ""}`)}">${out.join("")}</svg>`;
  return el;
}

/* A row for the search drawer (tr-search.js rowDrawer) from the reports, when the period's
   own table does not hold it (a query below its top 300, a new one, an opportunity). */
export function findRow(period, kind, key) {
  const k = String(key);
  const tracked = (period?.positions?.[kind]?.rows || []).find((r) => String(r.key) === k);
  if (tracked) return { key: tracked.key, clicks: tracked.clicks, impressions: tracked.impressions, ctr: tracked.impressions ? tracked.clicks / tracked.impressions : null, position: tracked.position };
  if (kind !== "query") return null;
  const opp = (period?.opportunities?.rows || []).find((r) => String(r.query) === k);
  if (opp) return { key: opp.query, clicks: opp.clicks, impressions: opp.impressions, ctr: opp.ctr, position: opp.position };
  const ch = period?.changes;
  const got = ch?.state === "ok" && [...(ch.new?.rows || [])].find((r) => String(r[0]) === k);
  return got ? { key: got[0], clicks: got[1], impressions: got[2], ctr: got[3], position: got[4] } : null;
}

// ------------------------------------------------------------------ opportunities

export function opportunities(period, { open, label }) {
  const o = period.opportunities;
  if (!o) return null;
  const r = o.rules || {};
  const helpEl = help("Opportunities", { guide: "search#opportunities", text: [
    `Queries a page could win more clicks from, over ${label}, by two simple rules:`,
    `Rarely clicked: shown at least ${n(r.many)} times (the larger of 100 and 5 a day), clicked by under ${(r.low_ctr ?? 0.01) * 100}% of the people who saw it, and on average above position ${r.high ?? 8}. It already ranks high: a clearer title and description is the usual fix.`,
    `Positions ${r.near?.[0] ?? 8}-${r.near?.[1] ?? 20}: on average at position ${r.near?.[0] ?? 8} to ${r.near?.[1] ?? 20} and shown at least ${n(r.some)} times (the larger of 30 and 1 a day): the foot of page one or the top of page two. More on the page about the query can lift it.`,
    "Page: the page the query showed most, by impressions." + (o.pages_from ? ` Known from ${short(o.pages_from)}: days synced before Skald kept each query's page have none.` : " Not known yet: Skald keeps each query's page from its next sync on."),
    "Search Console's figures, summed from each day's top 500 queries. Its position is an average, weighted by impressions.",
  ] });
  const by = o.by_rule || {};
  const wrap = h("section", { class: "s se-rep" });
  const paint = () => {
    const pick = ["low_ctr", "near"].includes(KEPT.rule.get()) ? KEPT.rule.get() : "all";
    const rows = (o.rows || []).filter((x) => pick === "all" || x.rule === pick)
      .map((x) => ({ ...x, path: x.page ? pathOf(x.page) : null }));
    const tools = seg("Rule", [["all", `All (${n(o.count)})`], ["low_ctr", `${RULE_WORDS.low_ctr} (${n(by.low_ctr || 0)})`], ["near", `${RULE_WORDS.near} (${n(by.near || 0)})`]], pick,
      (k) => { KEPT.rule.set(k, "all"); KEPT.all.set(""); paint(); });
    const t = table([
      // The rule's pill under the query (the switch above picks a rule); the copy is the query alone.
      { key: "query", label: "Query", copy: "text", copyValue: (x) => x.query, csv: (x) => x.query, find: (x) => x.query, fmt: (v, x) => h("span", { class: "se-q" }, queryText(v), pill(RULE_KIND[x.rule], RULE_WORDS[x.rule]), autoPill(x.auto)) },
      { key: "rule", label: "Rule", hide: true, copy: false, filter: "enum", fmt: (v) => RULE_WORDS[v] },
      { key: "path", label: "Page", path: true, href: (x) => x.page, fmt: (v) => v ?? h("span", { class: "muted" }, "Not known"), csv: (x) => x.page || "" },
      { key: "impressions", label: "Impressions", num: true, fmt: (v, x) => hit(x, "impressions", n(v)) },
      { key: "clicks", label: "Clicks", num: true },
      { key: "ctr", label: "CTR", type: "num", fmt: (v, x) => hit(x, "ctr", ctrFine(rateOf(x))) },
      { key: "position", label: "Position", type: "num", fmt: (v, x) => hit(x, "position", pos(v)), title: "Average position: 1 is the top result" },
      { key: "why", label: "Why it is listed", cls: "se-why-c", copy: false, filter: false, sort: (x) => x.rule, fmt: (_, x) => h("span", { class: "se-why" }, whyOpp(x, r)), csv: (x) => whyOpp(x, r) },
    ], { caption: "Search opportunities", ns: "seopp", rows, file: `search-opportunities-${label.replace(/\s+/g, "")}.csv`, sortKey: "impressions", limit: 10,
      placeholder: "Search opportunities", empty: o.days ? "No query meets either rule in these days." : "No query figures in these days.", rowDrill: false,
      onRow: (x) => open("query", x.query) });
    const line = o.count ? `${plural(o.count, "query", "queries")}: ${n(by.low_ctr || 0)} shown a lot but rarely clicked, ${n(by.near || 0)} at positions 8-20.` : null;
    const near = r.near || [8, 20];
    const rules = h("ul", { class: "se-rules" },
      h("li", null, h("b", null, `${RULE_WORDS.low_ctr}: `), `shown ${n(r.many)} times or more in ${label}, at position better than ${r.high ?? 8}, and clicked by under ${(r.low_ctr ?? 0.01) * 100}% of the people who saw it. Fix: a clearer title and description.`),
      h("li", null, h("b", null, `${RULE_WORDS.near}: `), `at position ${near[0]} to ${near[1]} and shown ${n(r.some)} times or more. Fix: more on the page about the query, to reach the top of page one.`),
      h("li", { class: "muted" }, "The figures that put a query on the list are highlighted in its row."));
    wrap.replaceChildren(...[headOf("Opportunities", helpEl, tools), line ? h("p", { class: "se-line" }, line) : null, o.count ? rules : null, keepAll(t, `opp-${pick}`)].filter(Boolean));
  };
  paint();
  return wrap;
}

// ------------------------------------------------------------------ new and lost

/* What new and lost mean, in this period's own days (SKALD-66). */
export function changesWords(ch, period) {
  if (!ch || ch.state !== "ok") return [];
  const out = [`New: a query that showed the site from ${span(ch.now.first, ch.now.last)} and on no day from ${span(ch.before.first, ch.before.last)}. Lost: a query that showed it in the earlier days and not since.`];
  if (period?.last && period.last !== ch.now.last) out.push(`Whole days only: this ends ${short(ch.now.last)}, the newest final day, so it differs from the figures above (to ${short(period.last)}).`);
  if (ch.folded_days) out.push(`Skald keeps Google's top 500 queries a day, and on ${plural(ch.folded_days, "day")} of these some queries were below that line: a query can look new or lost when it only moved across it.`);
  return out;
}

export function changes(period, { open, label }) {
  const ch = period.changes;
  const helpEl = help("New and lost queries", { guide: "search#new-and-lost-queries", text: [
    "New: a query in Search Console's query rows in these days and on no day of the same number of days before. Lost: the other way round.",
    "Whole days only: both stretches end at the newest final day, so the provisional days are left out, and every day of both must be in the history.",
    "Google gives each day's top queries (Skald keeps 500 a day) and leaves rare and personal queries out. A query just below that line can look new or lost when it only moved across it.",
  ] });
  const why = changesWhy(ch, label);
  if (why) return h("section", { class: "s se-rep" }, headOf("New and lost queries", helpEl), h("p", { class: "empty" }, why));
  const wrap = h("section", { class: "s se-rep" });
  const paint = () => {
    const s = KEPT.side.get() === "lost" ? "lost" : "new";
    const part = ch[s];
    const rows = (part.rows || []).map(([query, clicks, impressions, ctr, position]) => ({ query, clicks, impressions, ctr, position }));
    const tools = seg("New or lost", [["new", `New (${n(ch.new.count)})`], ["lost", `Lost (${n(ch.lost.count)})`]], s, (k) => { KEPT.side.set(k, "new"); KEPT.all.set(""); paint(); });
    const t = table([
      { key: "query", label: "Query" },
      { key: "impressions", label: s === "lost" ? "Impressions before" : "Impressions", num: true },
      { key: "clicks", label: s === "lost" ? "Clicks before" : "Clicks", num: true },
      { key: "ctr", label: "CTR", type: "num", fmt: pct },
      { key: "position", label: s === "lost" ? "Position before" : "Position", type: "num", fmt: pos },
    ], { caption: s === "lost" ? "Lost search queries" : "New search queries", ns: s === "lost" ? "selost" : "senew", rows, file: `search-${s}-queries.csv`, sortKey: "impressions", limit: 10,
      placeholder: `Search ${s} queries`, empty: s === "lost" ? "No query was lost." : "No new query.", rowDrill: false,
      onRow: s === "new" ? (x) => open("query", x.query) : undefined });
    const shownCount = part.count > (part.rows || []).length ? ` The ${n(part.rows.length)} most shown are listed.` : "";
    const line = `${span(ch.now.first, ch.now.last)} against ${span(ch.before.first, ch.before.last)}: ${plural(part.count, s === "new" ? "new query" : "lost query", s === "new" ? "new queries" : "lost queries")}, ${n(part.clicks)} clicks, ${n(part.impressions)} impressions${s === "lost" ? " before" : ""}.${shownCount}`;
    wrap.replaceChildren(...[headOf("New and lost queries", helpEl, tools), h("p", { class: "se-line" }, line),
      h("ul", { class: "se-rules" }, changesWords(ch, period).map((w) => h("li", null, w))),
      keepAll(t, s)].filter(Boolean));
  };
  paint();
  return wrap;
}

// Positions: tabs/tr-search-positions.js (SKALD-74).
