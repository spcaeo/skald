// The detail view a drill-down opens: one value (or a trail of them), with
// its trend over the chosen range, what the visits behind it did, and the
// recent requests behind it. Every value in here drills further.
//
// SKALD-81: Traffic's shared filter (country, source, device; narrow.js) holds in here too. The
// headline is the row's own figure from the row's own source (drillhead.js); the crossed
// period, the visits and the requests keep only the matching visits; a part that cannot be
// split (history's per-day lists, Google's and Clarity's figures) says so. A period with no
// counted day says the main view's "not counted yet", never 0.
//
// Three sources, each named where it is used, because they differ:
//   * history: whole verified days, one breakdown at a time - so a trend
//     exists for a single value, never for two crossed
//   * visits: anonymous journeys of the last few days - they can be crossed
//     (Canada AND /pricing/ AND Google), which is how deeper steps work
//   * requests: the last hours of the raw log - addresses, statuses, bots

import { time as tzTime, label as tzLabel } from "./tz.js";
import { h, n, short, duration, clock, reduced } from "./ui.js";
import { pagesWords } from "./visitpages.js";
import { rangeOf, chartDays, ranked, base, getJSON, color, GROUPS, total, latestFirst, hasVisits, needVisits } from "./data.js";
import { lines, band } from "./charts.js";
import * as S from "./state.js";
import { DIMS, chainOf, encode, label, link, said, titled, drillRow, close as closeDrill } from "./drill.js";
import { openVisitor } from "./tabs/visitor.js";
import { blist, panel } from "./tabs/common.js";
import { openDrawer } from "./drawer.js";
import { withUrl, copyIf } from "./urlactions.js";
import { encode as encodeRules } from "./rules.js";
import { botDetail } from "./tabs/crawlercost.js";
import { drillFlow } from "./tabs/flowview.js";
import { readsSection, foldReads, foldWords } from "./tabs/ai-reads.js";
import { pageSearch } from "./tabs/page-search.js";
import { pageClarity } from "./tabs/page-clarity.js";
import { rowFor, titleOf } from "./page-dates.js";
import { headline, spanWords, picksHere } from "./drillhead.js";
import { pickWords } from "./tabs/tr-narrowed.js";
import { nothing } from "./tabs/common.js";

const STATUS_CLASS = (code) => (code >= 500 ? "5xx" : code === 404 ? "404" : code >= 400 ? "4xx" : code >= 300 ? "3xx" : "2xx");
const landing = (j) => j.landing || j.trail?.[0]?.path || j.trail?.[0]?.[0] || "";
const trailPaths = (j) => (j.trail || []).map((p) => p.path ?? p[0]);
const campaignName = (j) => (j.campaign || "").split(" / ").pop() || j.utm?.campaign || "";

// Does a visit match a step? undefined: visits do not carry this kind of value.
/* The visits a drawer lists for period r: {has(journey), words}. Today: today's; a past
   period: its days, as far back as visits are kept (said when the period is longer). */
/* Today's visits are as of the last count (#53): say when, as Right now does. */
export function asOfWords(m, r) {
  return r.kind === "today" && m.live?.generated_at ? `, as of ${tzTime(m.live.generated_at, { label: false })}` : "";
}

export function visitSpan(m, r) {
  if (r.kind === "today") return { has: (j) => j.day === m.today, words: "today so far" };
  const has = (j) => j.day >= r.first && j.day <= r.last;
  const kept = [...new Set((m.journeys || []).filter(has).map((j) => j.day))].sort();
  const from = kept[0] || r.first, to = kept[kept.length - 1] || r.last;
  const words = from === to ? `on ${short(from)}` : `from ${short(from)} to ${short(to)}`;
  return { has, words, longer: !!kept.length && kept.length < (r.length || kept.length) };
}

function visitHas(j, dim, v) {
  switch (dim) {
    case "country": case "device": case "browser": case "os": case "source": return j[dim] === v;
    case "city": return (j.city || "Unknown") === v;
    case "path": return trailPaths(j).includes(v);
    case "landing": return landing(j) === v;
    case "assistant": return j.via === v;
    case "referrer": return j.ref_host === v || j.via === v;
    case "campaign": return j.campaign === v || campaignName(j) === v || j.utm?.campaign === v;
    case "hour": return String(j.start || "").slice(11, 13) === v;
    default: return undefined;
  }
}
function requestHas(r, dim, v) {
  switch (dim) {
    case "country": case "device": case "os": case "ip": case "source": return r[dim] === v;
    case "path": case "landing": return r.path === v;
    case "assistant": return r.assistant === v;
    case "referrer": return r.ref_host === v;
    case "campaign": return r.utm?.campaign === v || [r.utm?.source, r.utm?.medium, r.utm?.campaign].filter(Boolean).join(" / ") === v;
    case "browser": case "bot": return r.agent === v;
    case "hour": return String(r.at || "").slice(11, 13) === v;
    case "status": return String(r.status) === v || STATUS_CLASS(r.status) === v;
    default: return false;
  }
}

/* One value's figure on one stored day, from history; null when that day
   does not keep this kind of value. Only for a single step: history keeps
   each breakdown on its own. */
const BY = ["country", "city", "device", "browser", "os", "source", "referrer", "campaign", "landing", "hour"];
function series(dim, v) {
  const sum = (...xs) => (xs.every((x) => x == null) ? null : xs.reduce((a, x) => a + (x || 0), 0));
  if (BY.includes(dim)) return [{ name: "Visitors", color: color("people"), get: (d) => (d.by ? d.by[dim]?.[v] || 0 : null), area: true }];
  if (dim === "path") return [
    { name: "Page views", color: color("people"), get: (d) => (d.pages ? d.pages[v] || 0 : null), area: true },
    { name: "AI fetches", color: color("answer_engines"), get: (d) => (d.ai_pages ? d.ai_pages[v] || 0 : null) },
    { name: "404s to people", color: "var(--warn)", get: (d) => (d.not_found ? d.not_found[v] || 0 : null) },
  ];
  if (dim === "assistant") return [
    { name: "Visitors it sent", color: color("people"), get: (d) => (d.cited_by ? d.cited_by[v] || 0 : null), area: true },
    { name: "Fetches", color: color("answer_engines"), get: (d) => (d.engines ? sum(d.engines.training?.[v], d.engines.asked?.[v]) || 0 : null) },
  ];
  if (dim === "bot") return [{ name: "Requests", color: color("bots"), get: (d) => (d.bot_agents || d.search_engines || d.engines
    ? sum(d.bot_agents?.[v], d.search_engines?.[v], d.engines?.training?.[v], d.engines?.asked?.[v]) || 0 : null), area: true },
    // An assistant's reads (ai_reads.py): only for a user fetcher, and only on days that kept them.
    { name: "Reads", color: color("answer_engines"), optional: true, get: (d) => (d.ai_reads ? d.ai_reads.by_name?.[v]?.reads ?? 0 : null) }];
  if (dim === "status") return [{ name: "Responses", color: "var(--warn)", get: (d) => (d.statuses ? Object.values(d.statuses).reduce((a, g) => a + (g[/x|^404$/.test(v) ? v : STATUS_CLASS(Number(v))] || 0), 0) : null), area: true }];
  return null;
}

// SKALD-49 (Palak): a crumb shows its whole name up to CRUMB_MAX characters; a longer one is
// cut there with "…", and the whole name is its hover title. Never cut by width.
export const CRUMB_MAX = 80;
export function crumbWords(text, max = CRUMB_MAX) {
  const t = String(text);
  return [...t].length > max ? { text: `${[...t].slice(0, max - 1).join("").trimEnd()}…`, title: t } : { text: t, title: null };
}

function crumbs(m, s, chain) {
  const tab = S.nameOf(s.tab);
  const nav = h("nav", { class: "crumbs", "aria-label": "Drill-down trail" },
    h("ol", null, h("li", null, h("button", { type: "button", class: "crumb", onclick: closeDrill }, tab)),
      chain.map(([d, v], i) => {
        const w = crumbWords(`${DIMS[d].name}: ${said(d, v)}`);
        return h("li", null, i === chain.length - 1
          // The current step keeps its icon and kind ("user fetcher") while it fits.
          ? h("span", { class: "crumb now", "aria-current": "page", title: w.title }, ...(w.title ? [w.text] : [`${DIMS[d].name}: `, label(d, v)]))
          : h("button", { type: "button", class: "crumb", title: w.title || (d === "country" ? titled(d, v) : null), onclick: () => S.set({ dd: encode(chain.slice(0, i + 1)) }) }, w.text));
      })));
  return nav;
}

// Lists from a set of visits, each value drilling one step further.
function visitLists(js, chain) {
  const has = new Set(chain.map(([d]) => d));
  const count = (get) => { const o = {}; for (const j of js) for (const k of [].concat(get(j))) if (k) o[k] = (o[k] || 0) + 1; return o; };
  const lists = [
    ["path", "Pages they read", (j) => [...new Set(trailPaths(j))]],
    ["landing", "Where they landed", landing],
    ["source", "Sources", (j) => j.source],
    ["assistant", "AI assistants that sent them", (j) => (j.source === "AI assistant" ? j.via : "")],
    ["referrer", "Referring sites", (j) => j.ref_host || (j.source === "Other website" ? j.via : "")],
    ["campaign", "Campaigns", campaignName],
    ["country", "Countries", (j) => j.country],
    ["city", "Cities", (j) => j.city],
    ["device", "Devices", (j) => j.device],
    ["browser", "Browsers", (j) => j.browser],
    ["os", "Systems", (j) => j.os],
    ["hour", "Hour they started", (j) => String(j.start || "").slice(11, 13)],
  ].filter(([d]) => !has.has(d));
  return h("div", { class: "cols three" }, lists.map(([d, title, get]) => {
    const rows = ranked(count(get));
    if (!rows.length) return null;
    const p = panel(title, null, blist(rows, { drill: d, from: "drill", limit: 6, color: d === "path" || d === "landing" ? "var(--views)" : "var(--g-people)" }));
    p.id = `dd-list-${d}`;   // "Its sources" and the like jump here (jumpsFor below)
    return p;
  }));
}

// Each visit: the whole row opens the visitor drawer (tabs/visitor.js), the one drawer
// for a visit everywhere; its place and its pages keep their own links.
function visitList(js) {
  return h("ul", { class: "stream dd-visits" }, js.slice(0, 15).map((j) => visitRowOf(j, h("li", null,
    h("span", { class: "s-t" }, tzTime(j.start, { date: true, label: false })),
    h("span", { class: "s-d", style: { background: color("people") }, "aria-hidden": "true" }),
    h("span", { class: "s-w" }, j.city ? label("city", j.city) : label("country", j.country), ` ${[j.device, j.browser].filter((x) => x && x !== "Other").join(", ")}, ${j.source}${j.via ? ` (${j.via})` : ""}: ${pagesWords(j)}, ${duration(j.seconds)}`,
      // Each page of the visit opens that page's detail (a new trail, not a narrower one).
      h("small", { class: "dd-trail" }, trailPaths(j).map((p, i) => [i ? "  >  " : "", link("path", p, { bare: true })])))))));
}
const visitRowOf = (j, li) => { drillRow(li, () => openVisitor(j)); return li; };

// SKALD-49 (Palak): a rule reads "<kind>: <name>" ("AI training: GPTBot", "AI asked: Claude-User").
//   every listed rule the same -> said once above the list; rows say nothing more
//   the drawer is the bot's own (`bot`, its title names it) -> rows keep only their kind
//   ("AI asked", "AI page file"), the name is not repeated on each one
//   otherwise (or one row)      -> each row its whole rule
export function sharedRule(items, bot = "") {
  const rules = items.map((it) => it.row.rule || "");
  const kindOf = (r) => { const i = r.indexOf(": "); return i > 0 && r.slice(i + 2) === bot ? r.slice(0, i) : r; };
  if (items.length > 1 && rules.every(Boolean) && new Set(rules).size === 1) return { head: rules[0], row: () => "" };
  return { head: null, row: bot ? kindOf : (r) => r };
}

function requestPart(m, s, chain, holder, picks = []) {
  if (chain.some(([d]) => d === "city")) { holder.replaceChildren(h("p", { class: "empty" }, "The request log carries no city; the visits above do.")); return; }
  holder.replaceChildren(h("p", { class: "empty" }, "Loading the recent requests…"));
  if (Array.isArray(m.files) && !m.files.includes("requests")) { holder.replaceChildren(h("p", { class: "empty" }, "The recent request log is not written beside this page yet.")); return; }
  getJSON(`${base(s.view)}requests.json`, true).then((f) => {     // fresh: rewritten by every count (#53)
    const rows = (f?.rows || []).filter((r) => [...chain, ...picks].every(([d, v]) => requestHas(r, d, v)));
    const only = picks.length ? ` ${pickWords({ ...Object.fromEntries(picks) })}${picks.some(([k]) => k === "source") ? " (only people's requests carry a source, so bots and files are left out)" : ""}` : "";
    if (!rows.length) { holder.replaceChildren(h("p", { class: "empty" }, `No request${only} in the last ${f?.window_hours || "few"} hours matches.`)); return; }
    const by = {};
    for (const r of rows) by[r.group] = (by[r.group] || 0) + 1;
    const parts = [...GROUPS, ["excluded", "Other hosts"]].map(([g, name]) => ({ g, name, value: by[g] || 0, color: color(g) })).filter((x) => x.value);
    const count = (get) => { const o = {}; for (const r of rows) { const k = get(r); if (k) o[k] = (o[k] || 0) + 1; } return ranked(o); };
    const has = new Set(chain.map(([d]) => d));
    const lists = [["status", "Statuses", (r) => String(r.status)], ["path", "Paths", (r) => r.path], ["ip", "Addresses", (r) => (r.ip !== "(removed)" ? r.ip : "")],
      ["bot", "Agents", (r) => (r.group !== "people" && r.group !== "ours" ? r.agent : "")], ["country", "Countries", (r) => r.country]].filter(([d]) => !has.has(d));
    const toTab = { ip: "ip", path: "path", country: "country", device: "device", browser: "browser", referrer: "referrer", campaign: "campaign", source: "source" };
    const patch = { tab: "site/requests", dd: "", ...Object.fromEntries(chain.filter(([d]) => toTab[d]).map(([d, v]) => [toTab[d], v])) };
    const shown = foldReads(rows.map((x) => ({ ...x, role: x.ai_role, of: x.ai_of })), (x) => x.agent).slice(0, 12);
    const same = sharedRule(shown, (chain.find(([d]) => d === "bot") || [])[1] || "");
    holder.replaceChildren(
      h("p", { class: "sub" }, `${n(rows.length)} of the ${n(f.rows.length)} requests kept from ${tzTime(f.from, { label: false })} to ${tzTime(f.until)}${only ? `, only those${only}` : ""}.`),
      band(parts, rows.length, false),
      h("ul", { class: "legend", style: { marginTop: "8px" } }, parts.map((x) => h("li", null, h("span", { class: "sw", style: { background: x.color } }), `${x.name} ${n(x.value)}`))),
      h("div", { class: "cols three", style: { marginTop: "14px" } }, lists.map(([d, title, get]) => { const r = count(get); return r.length ? panel(title, null, blist(r, { drill: d, from: "drill", limit: 6, color: "var(--g-bots)" })) : null; })),
      ...(same.head ? [h("p", { class: "dd-rule" }, "Every request below: ", h("b", null, same.head))] : []),
      // An assistant's repeat requests and the files its page loaded fold under the read (ai-reads.js).
      h("ul", { class: "stream" }, shown.map((it) => { const r = it.row; return h("li", null, h("span", { class: "s-t" }, tzTime(r.at, { seconds: true, label: false })),
        h("span", { class: "s-d", style: { background: color(r.group) }, "aria-hidden": "true" }),
        h("span", { class: "s-w" }, `${r.status} ${r.method || ""} `, link("path", r.path, { from: "drill" }), same.row(r.rule || "") ? ` ${same.row(r.rule || "")}` : "", foldWords(it),
          it.files.length ? h("small", { class: "dd-files" }, it.files.map((f, i) => [i ? ", " : "", `${f.status} ${f.path}`])) : null,
          h("small", null, r.ip && r.ip !== "(removed)" ? copyIf("ip", link("ip", r.ip, { from: "drill" }), r.ip, { label: "address" }) : "", r.country ? [" ", label("country", r.country)] : ""))); })),
      h("button", { type: "button", class: "btn", onclick: () => S.set(patch) }, "Open these in the Requests tab"));
  }).catch((e) => holder.replaceChildren(h("p", { class: "empty" }, `The recent requests could not be loaded: ${e.message || e}.`)));
}

/* The daily cube (cube.json): visits per day by country, landing page,
   source, assistant and device - crossed, for 90 days. A trail made only of
   those five gets its trend and lists over the whole period from here. */
const CUBE = ["country", "landing", "source", "assistant", "device"];
const CUBE_NAMES = { country: "Countries", landing: "Where they landed", source: "Sources", assistant: "AI assistants that sent them", device: "Devices" };
function cubePart(m, s, chain, r, holder, picks = [], figure = null) {
  if (![...chain, ...picks].every(([d]) => CUBE.includes(d))) return false;
  if (Array.isArray(m.files) && !m.files.includes("cube")) return false;
  holder.replaceChildren(h("p", { class: "empty" }, "Loading the period's visits…"));
  getJSON(`${base(s.view)}cube.json`, true).then((f) => {         // fresh: today's part changes (#53)
    if (!f || !Array.isArray(f.dims)) { holder.replaceChildren(h("p", { class: "empty" }, "The period's crossed figures are not written beside this page yet.")); return; }
    const at = Object.fromEntries(f.dims.map((d, i) => [d, i]));
    const match = (row) => [...chain, ...picks].every(([d, v]) => row[at[d]] === v);
    const byDay = new Map((f.days || []).map((d) => [d.day, d]));
    const days = r.kind === "today" ? (f.today?.rows ? [{ ...f.today, day: m.today, state: "ok" }] : [])
      : chartDays(r).map((d) => { const e = byDay.get(d.day); return e && e.state === "ok" && e.rows ? e : { day: d.day, state: d.state === "before" ? "before" : "missing" }; });
    const counted = days.filter((d) => d.rows);
    if (!counted.length) { holder.replaceChildren(h("p", { class: "empty" }, "No whole day of this period is in the cube yet.")); return; }
    let folded = 0, total = 0;
    const lists = Object.fromEntries(CUBE.map((d) => [d, {}]));
    for (const d of counted) for (const row of d.rows) {
      const v = row[at.visits] || 0;
      if (row[0] === "(all others)") { folded += v; continue; }
      if (!match(row)) continue;
      total += v;
      for (const dim of CUBE) { const k = row[at[dim]]; if (k) lists[dim][k] = (lists[dim][k] || 0) + v; }
    }
    const has = new Set([...chain, ...picks].map(([d]) => d));
    const per = days.map((d) => (d.rows ? { ...d, v: d.rows.filter((row) => row[0] !== "(all others)" && match(row)).reduce((a, row) => a + (row[at.visits] || 0), 0) } : d));
    // The headline is the row's own figure; the cube keeps each day's combinations to a cap and
    // folds the rest, so the two can differ by a few visits: said, never hidden.
    const differ = h("p", { class: "note dd-differ", hidden: true });
    figure?.then((f) => {
      if (f?.state !== "ok" || f.value === total || f.unit?.[1] !== "visitors") return;
      const lacks = r.kind !== "today" && counted.length < days.length
        ? `the crossed figures cover ${n(counted.length)} of the period's ${n(days.length)} days (the cube keeps 90), and they `
        : "the crossed figures ";
      differ.textContent = `The crossed figures count ${n(total)} here and the headline ${n(f.value)}: the headline is the period's own list; ${lacks}keep each day's combinations to a cap and fold the rest, so the two can differ.`;
      differ.hidden = false;
    }).catch(() => {});
    holder.replaceChildren(...[
      h("div", { class: "dd-kpis" }, h("div", null, h("b", null, n(total)), h("span", null, r.kind === "today" ? "visits today so far" : `visits over ${counted.length} whole day${counted.length === 1 ? "" : "s"}`)),
        folded ? h("div", null, h("b", null, n(folded)), h("span", null, "more could not be sliced (a busy day's long tail)")) : null),
      (chain.length > 1 || picks.length) && per.length > 1 ? h("div", { class: "sheet" }, lines(per, [{ name: "Visits", color: color("people"), get: (d) => d.v ?? null, area: true }], { label: "Visits per day", H: 150, width: chartWidth() })) : null,
      h("div", { class: "cols three", style: { marginTop: "12px" } }, CUBE.filter((d) => !has.has(d)).map((d) => {
        const rows = ranked(lists[d]);
        return rows.length ? panel(CUBE_NAMES[d], null, blist(rows, { drill: d, from: "drill", limit: 6, color: d === "landing" ? "var(--views)" : "var(--g-people)" })) : null;
      })), differ].filter(Boolean));
  }).catch((e) => holder.replaceChildren(h("p", { class: "empty" }, `The period's crossed figures could not be loaded: ${e.message || e}.`)));
  return true;
}

// The charts are drawn for the drawer's width (drawer.css: 80% of the screen, capped; the whole width on a phone).
const chartWidth = () => (innerWidth < 640 ? innerWidth - 32 : Math.min(innerWidth * 0.8, 1360) - 56) - 30;

/* Where else this value is: its visits and their flow below, a page's sources and
   its story, the tab that lists it and the visitor list narrowed to it (2.13). */
const TAB_OF = { country: "traffic/places", city: "traffic/places", device: "traffic/places", browser: "traffic/places", os: "traffic/places", source: "traffic/sources",
  referrer: "traffic/sources", campaign: "traffic/sources", path: "traffic/pages", landing: "traffic/pages", assistant: "ai/assistants",
  bot: "ai/crawlers", status: "site/requests", ip: "site/requests", hour: "traffic/time" };
const FILTER_OF = { country: "country", device: "device", browser: "browser", source: "source", referrer: "referrer", path: "path", landing: "path" };
export function jumpsFor(dim, value, chain, has = {}) {
  const out = [];
  if (has.visits) out.push({ words: "Its visits", to: "dd-visits" }, { words: "How they moved", to: "dd-flow" });
  if ((dim === "path" || dim === "landing") && has.sources) out.push({ words: "Its sources", to: "dd-list-source" });
  if (dim === "path" || dim === "landing") out.push({ words: "Page story", go: { tab: "traffic/pages", page: value, dd: "" } });
  const f = FILTER_OF[dim];
  // A filter narrows a whole tab: only for one step, so the tab shows what the drawer shows.
  // ("/" as a path filter would keep every page: no link then.)
  if (f && chain.length === 1 && !(f === "path" && value === "/")) {
    out.push({ words: "Visitors tab, filtered to it", go: { tab: "traffic/visitors", [f]: value, ...(f === "path" ? { pathmode: "contains" } : {}), dd: "" } });
  }
  // A city has no single filter: the advanced rules say it ("city is Toronto, Ontario, CA").
  if (dim === "city" && chain.length === 1) {
    out.push({ words: "Visitors tab, filtered to it", go: { tab: "traffic/visitors", rules: encodeRules({ mode: "all", items: [{ dim: "city", op: "is", vals: [value] }] }), dd: "" } });
  }
  if (TAB_OF[dim] && chain.length === 1) out.push({ words: `Open in ${S.nameOf(TAB_OF[dim])}`, go: { tab: TAB_OF[dim], ...(f && TAB_OF[dim] !== "traffic/pages" ? { [f]: value } : {}), dd: "" } });
  return out;
}
function jumps(list) {
  if (!list.length) return null;
  const to = (id) => document.getElementById(id)?.scrollIntoView({ behavior: reduced() ? "auto" : "smooth", block: "start" });
  return h("nav", { class: "dd-jumps", "aria-label": "Go to" }, list.map((j) => (j.to
    ? h("button", { type: "button", class: "btn dd-jump", onclick: () => to(j.to) }, j.words)
    : h("button", { type: "button", class: "btn dd-jump out", onclick: () => S.set(j.go) }, j.words))));
}

/* Opened from Crawl health: its row counts the whole days and today together, so say both
   parts and their sum (today only when today's live count adds up; else not recorded). */
function ownWindow(m, r, ser, totals) {
  const live = m.live?.state === "ok" && m.live.day === m.today ? m.live.figures : null;
  const today = live ? ser[0].get(live) : null;
  const words = today == null
    ? `Crawl health's window: the last ${r.length} whole days, ${short(r.first)} to ${short(r.last)}, and today. ${n(totals[0])} ${ser[0].name.toLowerCase()} on those days; today so far is not recorded.`
    : `Crawl health's window: the last ${r.length} whole days and today. ${n(totals[0])} ${ser[0].name.toLowerCase()} from ${short(r.first)} to ${short(r.last)}, and ${n(today)} today so far: ${n(totals[0] + today)} in all.`;
  return h("p", { class: "note dd-own" }, words);
}

let wasOpen = false;
export function drillView(m, s) {
  const chain = chainOf(s);
  if (!chain.length) { wasOpen = false; return null; }
  const [dim, value] = chain[chain.length - 1];
  // Crawl health has its own window (cw: the last 7 or 30 whole days, and today), not the
  // bar's period: a crawler opened from there is shown over that window, today said apart.
  const own = s.tab === "ai/crawl";
  const r = own ? rangeOf(m, { ...s, range: s.cw === "7" ? "7d" : "30d" }) : rangeOf(m, s);
  // The period's stored days' visits (SKALD-99): fetched now when the page does not have
  // them and this drawer lists visits (not a bot, a status or an address: they carry none),
  // and the drawer drawn again once they are here (the same drill-down still open).
  const applies = chain.map(([d, v]) => visitHas({}, d, v) !== undefined).every(Boolean);
  const visitsHere = !applies || hasVisits(m, r);
  if (!visitsHere) {
    const dd = s.dd;
    needVisits(m, r).then(() => { if (wasOpen && S.read().dd === dd) drillView(m, S.read()); }).catch(() => null);
  }
  const body = document.createDocumentFragment();
  // The filter holds only on the four tabs that share it (not a page's story, not Crawl health).
  const picks = own ? [] : picksHere(s);
  const only = picks.length ? pickWords(s) : "";
  const notCounted = () => nothing(m, r, "figures");
  // ---- the headline: the row's own figure (drillhead.js)
  const head = chain.length === 1 && !own ? headline(m, s, dim, value, notCounted, picks) : null;
  if (head) body.append(head);
  const back = h("button", { type: "button", class: "btn", html: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3.5L5.5 8l4.5 4.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>' }, "Back");
  back.addEventListener("click", () => (history.state?.drill > 1 ? history.back() : chain.length > 1 ? S.set({ dd: encode(chain.slice(0, -1)) }) : closeDrill()));
  // ---- trend, from history (one step only)
  const ser = chain.length === 1 ? series(dim, value) : null;
  if (ser && r.kind === "history" && !chartDays(r).some((d) => d.state === "ok")) {
    // No counted day: the main view's words (in the headline when there is one), never 0.
    if (!head) body.append(notCounted());
  } else if (ser && r.kind === "history") {
    const days = chartDays(r);
    // An optional series no day of the range has (a crawler's reads) is left out.
    for (let i = ser.length - 1; i >= 0; i -= 1) {
      if (ser[i].optional && !days.some((d) => d.state === "ok" && d.ai_reads?.by_name?.[value])) ser.splice(i, 1);
    }
    const totals = ser.map((x) => days.reduce((a, d) => a + (d.state === "ok" ? x.get(d) || 0 : 0), 0));
    const ok = days.filter((d) => d.state === "ok").length;
    const over = ok < days.length ? `, over ${n(ok)} of ${n(days.length)} days` : "";
    body.append(h("section", { class: "s" }, h("h3", null, `Per day, ${spanWords(r)}`),
      picks.length ? h("p", { class: "note dd-all" }, "Every visitor, whatever the filter: history keeps each breakdown on its own, so this part can't be split by country, source or device. The headline above and the period below are.") : null,
      h("div", { class: "dd-kpis" }, ser.map((x, i) => h("div", null, h("b", null, n(totals[i])), h("span", null, `${x.name}${over}`)))),
      h("div", { class: "sheet" }, lines(days, ser, { label: `${DIMS[dim].name} ${value} per day`, H: 170, width: chartWidth() })),
      h("p", { class: "note" }, "From whole, verified days. Each day keeps its longest lists in full and folds the tail, so a rare value can read 0 on a day it was in the tail: a trend, not the total.")));
    if (own) body.prepend(ownWindow(m, r, ser, totals));
  } else if (ser && r.kind === "today" && m.live?.state === "ok" && !head) {
    const t = m.live.figures;
    for (let i = ser.length - 1; i >= 0; i -= 1) if (ser[i].optional && !t.ai_reads?.by_name?.[value]) ser.splice(i, 1);
    body.append(h("div", { class: "dd-kpis" }, ser.map((x) => h("div", null, h("b", null, n(x.get(t))), h("span", null, `${x.name}, today so far`)))));
  }

  // ---- a page's Google Search figures, dates and updates (SKALD-64; tabs/page-search.js)
  if ((dim === "path" || dim === "landing") && chain.length === 1) {
    // SKALD-81: Clarity's figures are each page's for every visitor; Google's part says so itself.
    if (picks.length) body.append(h("p", { class: "note dd-all" }, "Microsoft Clarity below gives each page's own figures for every visitor: they can't be split by the filter."));
    // SKALD-77: Google's figures follow the period bar (its length and last day; today is one day).
    const gs = pageSearch(m, value, { days: r.length || 1, to: r.last || m.today, width: chartWidth(),
      filter: picks.length ? Object.fromEntries(picks) : null });
    if (gs) body.append(gs);
    // Microsoft Clarity's own figures and heatmap links (SKALD-71; tabs/page-clarity.js)
    const cl = pageClarity(m, value);
    if (cl) body.append(cl);
  }

  // ---- a crawler's cost and what it fetched (crawler_cost.json)
  if (dim === "bot" && chain.length === 1) {
    // An assistant's user fetcher: what it read, each page with the files it loaded (ai-reads.js).
    const rt = r.kind === "today" ? (m.live?.state === "ok" ? m.live.figures : null) : total(r.days);
    const reads = readsSection(m, rt, r, value);
    if (reads) body.append(reads);
    body.append(botDetail(m, s, r, value));
  }

  // ---- the whole period, crossed, from the daily cube
  const cube = h("div");
  const cubeSec = h("section", { class: "s" }, h("h3", null, `Over the period: ${spanWords(r)}`),
    h("p", { class: "sub" }, `Visits by country, landing page, source, assistant and device, crossed, ${r.kind === "today" ? "today so far" : "from the whole days of the period"}${only ? `: only the visits ${only}` : ""}.`), cube);
  if (cubePart(m, s, chain, r, cube, picks, head?.figure)) body.append(cubeSec);
  else if (chain.length > 1) body.append(h("p", { class: "note" }, "History keeps most breakdowns on their own, so this trail is shown from the recent visits below."));

  // ---- visits (anonymous journeys), which can be crossed (`applies`: above)
  const vs = h("section", { class: "s", id: "dd-visits" }, h("h3", null, "The visits behind it"));
  const has = {};
  if (!applies) vs.append(h("p", { class: "empty" }, "Visits are anonymous: they carry no address, status or bot name. The requests below show those."));
  else if (!visitsHere) vs.append(h("p", { class: "muted", role: "status", "aria-busy": "true" }, "Loading the visits of this period…"));
  else {
    // The period's visits only (2.13): Today is today's; a longer period reaches back as far
    // as visits are kept, and says so when the period is longer than that.
    const span = visitSpan(m, r);
    const js = (m.journeys || []).filter((j) => span.has(j) && [...chain, ...picks].every(([d, v]) => visitHas(j, d, v))).sort(latestFirst);
    const asOf = asOfWords(m, r);
    if (!js.length) vs.append(h("p", { class: "empty" }, `No visit ${only ? `${only} ` : ""}${span.words}${asOf} matches.`));
    else {
      const secs = js.map((j) => j.seconds).filter((x) => x != null).sort((a, b) => a - b);
      vs.append(h("p", { class: "sub" }, `${n(js.length)} visit${js.length === 1 ? "" : "s"}${only ? ` ${only}` : ""} ${span.words}${asOf} (anonymous; kept ${m.journey_days || 7} days, then deleted${span.longer ? ", so the period above reaches past them" : ""}).`),
        h("div", { class: "dd-kpis" },
          h("div", null, h("b", null, n(js.length)), h("span", null, "visits")),
          h("div", null, h("b", null, (js.reduce((a, j) => a + (j.pages || 0), 0) / js.length).toFixed(1)), h("span", null, "pages per visit")),
          h("div", null, h("b", null, secs.length ? duration(secs[Math.floor(secs.length / 2)]) : "-"), h("span", null, "median length"))),
        h("div", { id: "dd-flow" }, drillFlow(js, chain, chartWidth())), visitLists(js, chain), h("h3", { style: { marginTop: "6px" } }, "Latest visits"), visitList(js));
      has.visits = true;
      has.sources = !!vs.querySelector("#dd-list-source");
    }
  }
  body.append(vs);
  const goTo = jumps(jumpsFor(dim, value, chain, has));
  if (goTo) body.prepend(goTo);

  // ---- requests, the last few hours of the raw log
  const rq = h("div");
  body.append(h("section", { class: "s" }, h("h3", null, "Recent requests behind it"), rq));
  requestPart(m, s, chain, rq, picks);
  // A page's title (SKALD-70), when the page index knows it: under the path, in the subtitle.
  const pageTitle = (dim === "path" || dim === "landing") && chain.length === 1 ? rowFor(m, value)?.title || titleOf(value) : null;
  const d = openDrawer({
    // A page: copy and open in a new tab beside its name (urlactions.js).
    title: dim === "path" || dim === "landing" ? withUrl(label(dim, value), value, { cls: "ua-after" }) : label(dim, value), head: [back, crumbs(m, s, chain)], className: "dd", key: "drill", scope: "page", still: wasOpen,
    subtitle: chain.length > 1 ? `${chain.map(([d, v]) => `${DIMS[d].name.toLowerCase()} ${said(d, v)}`).join(", and ")}. Select any value below to narrow further.`
      : `${pageTitle ? `“${pageTitle}”. ` : ""}${DIMS[dim].name}. Select any value below to narrow further.`,
    body, onClose: () => { wasOpen = false; if (S.read().dd) closeDrill(); },
  });
  wasOpen = true;
  return d.el;
}

