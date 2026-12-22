// Traffic > Search (P1-6): what Google Search Console and Bing Webmaster Tools say
// about the site's search results: clicks, impressions, CTR and average position by
// day, query, page, country, device and search appearance; and, for Google, its
// clicks beside Skald's own people from Google search (the cross-check).
//
// From search.json (skald/search/data.py). These are the engines' figures,
// synced every few hours: never Skald's count, never added to one. A day the engine
// may still change is "provisional" and drawn dashed. The engine and the period
// (7 days, 28 days, 3 months, 16 months, up to the newest day the engine has) are
// this tab's own; the page's period bar does not apply.
//
// Search Console's figures come first (the tiles), then one section at a time
// (sesec_view): the trend and tables, Opportunities, New and lost, Positions
// (tabs/tr-search-reports.js, from search/reports.py) and the Cross-check.

import { h, n, esc, long, short, addDays, tip, untip, ICON } from "../ui.js";
import * as S from "../state.js";
import { table } from "../table.js";
import { lines, legend, scale } from "../charts.js";
import { openDrawer } from "../drawer.js";
import { time as tzTime } from "../tz.js";
import { ALPHA3 } from "../countries.js";
import { rove } from "../place.js";
import { countryWords } from "./readers.js";
import { info } from "./tiles.js";
import { head, notBuiltNote } from "./common.js";
import { figures, need, getJSON } from "../data.js";
import { subView } from "../tablestate.js";
import { withUrl, copyIf } from "../urlactions.js";
import * as R from "./tr-search-reports.js";
import * as P from "./tr-search-positions.js";
import * as D from "./tr-search-drill.js";
import { connectCard, sourceLink, mayConnect } from "../ui/connect.js";
import { poll, redraw, watchBuilt, arrivedBox } from "../ui/live.js";
import { pill } from "../ui/pill.js";
import { call } from "./ipmanager.js";
import { searchState, searchAhead, searchBusy } from "../live-words.js";
import { rowFor, datesLine, updateMarks, checkWords, redateWords } from "../page-dates.js";
import { spinF, waitBox } from "../ui/loader.js";

const PERIODS = [["7", "7 days"], ["28", "28 days"], ["90", "3 months"], ["480", "16 months"]];
const ENGINES = [["google", "Google"], ["bing", "Bing"]];
const COLOR = "var(--g-search_engines)";
const OURS = "var(--g-people)";
const KINDS = [
  ["query", "Queries", "Query"], ["page", "Pages", "Page"], ["country", "Countries", "Country"],
  ["device", "Devices", "Device"], ["appearance", "Search appearance", "Appearance"],
];
const DEVICES = { DESKTOP: "Desktop", MOBILE: "Phone", TABLET: "Tablet" };
const TO2 = Object.fromEntries(Object.entries(ALPHA3).map(([two, three]) => [three, two]));
const SETTINGS = "#settings/site/leads?tool=search";

// This tab's own choices, kept while the page is open.
let engine = "";
let per = "28";
let metric = "clicks";
// The engine, the period and the measure stay in the address (seeng_view, seper_view,
// semet_view: tablestate.js subView), so a link brings the same view back.
const KEPT = { engine: subView("seeng"), per: subView("seper"), metric: subView("semet"), sec: subView("sesec") };
const SECTIONS = ["figures", "opps", "changes", "positions", "cross"];

// The page's model, for the drawers' page dates (page_index.json, fetched when first needed).
let model = null;
const pct = (v) => (v == null ? "-" : `${(v * 100).toFixed(v < 0.1 ? 1 : 0)}%`);
const pos = (v) => (v == null ? "-" : v.toFixed(1));
// SKALD-66: a CTR under 1% with two decimals, so the tile, its "before" and the change in points agree.
export const ctrPct = (v) => (v == null ? "-" : `${(v * 100).toFixed(v < 0.01 ? 2 : v < 0.1 ? 1 : 0)}%`);
const ctrOf = (c, i) => (i ? c / i : null);
const nameOf = (e) => (e === "bing" ? "Bing" : "Google");
const toolOf = (e) => (e === "bing" ? "Bing Webmaster Tools" : "Search Console");

function seg(label, items, value, pick) {
  return h("div", { class: "seg plain", role: "group", "aria-label": label },
    items.map(([k, w]) => h("button", { type: "button", "aria-pressed": String(value === k), onclick: () => pick(k) }, w)));
}

function countryLabel(key) {
  const k = String(key || "").toUpperCase();
  if (k === "ZZZ" || !k) return h("span", null, "Not recorded by Google");
  const two = TO2[k];
  return two ? countryWords(two) : h("span", null, k);
}

function labelOf(kind, key) {
  if (kind === "country") return countryLabel(key);
  if (kind === "device") return DEVICES[String(key).toUpperCase()] || key;
  return key;
}

const textOf = (kind, key) => {
  const v = labelOf(kind, key);
  return v instanceof Node ? v.textContent : String(v);
};

function pagePath(url) {
  try { return new URL(url).pathname || "/"; } catch { return url; }
}

// ------------------------------------------------------------------ status

function statusBlock(part, e) {
  const st = part.status || {};
  const sum = part.summary || {};
  const out = [];
  const bits = [];
  if (st.last_sync) bits.push(`Last synced ${tzTime(st.last_sync, { date: true })}`);
  if (st.next_sync && part.connected) bits.push(`next ~${tzTime(st.next_sync, { date: true, label: false })}`);
  if (sum.days) bits.push(`${n(sum.days)} day${sum.days === 1 ? "" : "s"} stored, newest ${long(sum.last)}`);
  if (sum.provisional) bits.push(`${n(sum.provisional)} provisional`);
  if (bits.length) out.push(h("p", { class: "se-status" }, bits.join(" · "),
    sum.provisional ? info(`${toolOf(e)} may still change its newest days. Skald fetches them again on every sync until the engine says they are final.`, "Provisional days") : null));
  const hl = part.health || {};
  if (st.error && hl.stopped) out.push(h("div", { class: "state bad", role: "alert", html: ICON.info }, h("div", null,
    h("strong", null, `The ${toolOf(e)} sync stopped${hl.since ? `: no good sync since ${tzTime(hl.since, { date: true })}` : ""}. `), hl.reason ? `${hl.reason}. ` : "",
    hl.advice ? `${hl.advice} ` : "", "The figures already synced stay here.")));
  else if (st.error) out.push(h("div", { class: "state warn", role: "alert", html: ICON.info }, h("div", null,
    h("strong", null, `The ${toolOf(e)} sync is failing${st.error_since ? ` since ${tzTime(st.error_since, { date: true })}` : ""}. `), st.error,
    " The figures already synced stay here. ", h("a", { href: SETTINGS }, "Settings › Leads & tools › Search Console & Bing"))));
  const b = st.backfill;
  if (b && (b.state === "running" || b.state === "queued")) out.push(h("div", { class: "state" }, h("div", { class: "ui-wait-line" }, spinF("sm"), h("span", null,
    h("strong", null, "Syncing the history. "), b.of ? `${n(b.done || 0)} of ${n(b.of)} weeks done.` : "Starting…", " Figures appear as each week arrives."))));
  if (b && b.state === "failed") out.push(h("div", { class: "state warn" }, h("div", null, h("strong", null, "The history sync stopped. "), b.error || "")));
  const a = st.audit;
  if (a && a.ok === false) out.push(h("div", { class: "state warn", role: "alert" }, h("div", null,
    h("strong", null, "The second check found a difference. "), "Skald adds the stored figures up again and asks the engine for one day again; this did not agree: ",
    (a.problems || []).slice(0, 3).join("; "), ".")));
  else if (a && a.ok) out.push(h("p", { class: "note" }, `Checked a second way ${tzTime(a.at, { date: true })}: the stored figures add up and the newest final day matches what ${toolOf(e)} says now.`));
  if (st.note) out.push(h("p", { class: "note" }, st.note));
  return out;
}

/* Connected, but no day stored: why, in plain words. */
export function noFigures(part, e) {
  const st = part.status || {};
  const tool = toolOf(e);
  const b = st.backfill;
  if (b && (b.state === "queued" || b.state === "running")) return "Connected. The history is syncing now: the figures appear as each week arrives.";
  if (st.note) return `Connected. ${st.note} ${e === "google" ? "Google starts a new property's figures a few days after it is verified." : ""}`.trim();
  if (!st.last_sync) return "Connected. The first figures appear after the first sync, within 6 hours.";
  if (st.ok === false) return "Connected, but the sync is failing (above): nothing is stored yet.";
  return `Connected and synced, but ${tool} has no figures for this site yet.`;
}

// ------------------------------------------------------------------ setup

/* 2.43: the engine is not connected: the shared card (js/ui/connect.js), whose Connect opens
   Search Console's set-up (setup=search: Who will do it?). Bing's own keys stay in Leads &
   tools › Search Console & Bing (its Other ways). */
function setupBlock(m, s, e) {
  const google = e === "google";
  return connectCard(m, "search", { s, title: google ? "Search Console is not connected yet" : "Bing Webmaster Tools is not connected yet",
    line: google ? "The log cannot see a search: no query, no impression, no position. Only Google holds them. Connected, Skald keeps a copy here, beside its own figures, never mixed with them."
      : "Bing's queries, pages, clicks and impressions, from Bing Webmaster Tools, beside Skald's own figures." });
}

/* 2.44: the live answer says connected while the page's file does not yet (the owner,
   27 Oct: "Search Console is not connected yet" while its history synced); or Skald was
   asked to connect and waits for Google to show its robot on a property (search/auto.py, the
   owner's case, 27 Oct): it says so, with Check now, and connects by itself. */
const AUTO_WAIT = new Set(["waiting", "failed", "no_key"]);
export const autoWaits = (auto) => !!auto && AUTO_WAIT.has(auto.state);
function liveBlock(lv, e, auto, site) {
  if (!lv?.connected && autoWaits(auto)) {
    return h("section", { class: "ui-card lv-search", role: "status", "data-state": "asked" },
      h("div", { class: "ui-card-h" }, h("h2", null, toolOf(e))),
      arrivedBox(site, "search", { label: "Check now", intro: auto.words || "Waiting for Google." }),
      h("p", { class: "note" }, "Nothing to press: Skald connects by itself and starts the history."));
  }
  const st = searchState(lv, e);
  return h("section", { class: "ui-card lv-search", role: "status", "aria-live": "polite", "data-state": st.state },
    h("div", { class: "ui-card-h" }, h("h2", null, toolOf(e)), pill(st.pill[0], st.pill[1])),
    h("p", null, st.words),
    auto?.note ? h("p", null, auto.note) : null,
    h("p", { class: "note" }, `${lv.connected}. The figures appear on this page by themselves; there is no need to reload.`));
}

// ------------------------------------------------------------------ chart

const METRICS = {
  clicks: { name: "Clicks", get: (d) => d.clicks, fmt: n },
  impressions: { name: "Impressions", get: (d) => d.impressions, fmt: n },
  ctr: { name: "CTR", get: (d) => d.ctr, fmt: pct, unit: 100 },
  position: { name: "Average position", get: (d) => d.position, fmt: pos, invert: true },
};

/* One measure per day (one axis): a solid line for final days, dashed into and
   between provisional ones, a hollow ring on each provisional day. A day the engine
   has no row for breaks the line; it is never drawn as zero. Position runs top down:
   1 is the top result. */
function trend(daysIn, key) {
  const M = METRICS[key];
  const p = document.getElementById("panel");
  const W = Math.max(300, Math.min(1180, Math.round(p ? p.clientWidth - 80 : 720)));
  const H = 220, L = 52, R = 12, T = 14, B = 28;
  const pw = W - L - R, ph = H - T - B;
  const vals = daysIn.map((d) => { const v = M.get(d); return v == null ? null : v * (M.unit || 1); });
  const top = Math.max(0, ...vals.filter((v) => v != null));
  const [max, step] = top < 4 && key === "ctr" ? [Math.max(1, Math.ceil(top)), Math.max(0.25, Math.ceil(top) / 4)] : scale(Math.ceil(top));
  const lo = M.invert ? 1 : 0;
  const k = daysIn.length, slot = pw / Math.max(1, k);
  const y = (v) => (M.invert ? T + ((v - lo) / Math.max(1, max - lo)) * ph : T + ph - (v / max) * ph);
  const x = (i) => L + slot * (i + 0.5);
  const out = [];
  for (let v = M.invert ? lo : 0; v <= max + 1e-9; v += M.invert ? Math.max(1, step) : step) {
    out.push(`<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/>`,
      `<text x="${L - 8}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${esc(key === "ctr" ? `${+v.toFixed(2)}%` : n(v))}</text>`);
  }
  const gap = k <= 10 ? 1 : k <= 31 ? 7 : k <= 100 ? 14 : 60;
  daysIn.forEach((d, i) => {
    if ((k - 1 - i) % gap === 0) out.push(`<text x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${esc(short(d.day))}</text>`);
  });
  out.push(`<line class="axis" x1="${L}" x2="${W - R}" y1="${T + ph}" y2="${T + ph}"/>`);
  for (let i = 1; i < k; i++) {
    if (vals[i] == null || vals[i - 1] == null) continue;
    const dash = !daysIn[i].final || !daysIn[i - 1].final;
    out.push(`<line x1="${x(i - 1).toFixed(1)}" y1="${y(vals[i - 1]).toFixed(1)}" x2="${x(i).toFixed(1)}" y2="${y(vals[i]).toFixed(1)}" stroke="${COLOR}" stroke-width="2" stroke-linecap="round"${dash ? ' stroke-dasharray="4 4"' : ""}/>`);
  }
  daysIn.forEach((d, i) => {
    if (vals[i] == null) return;
    const lone = (i === 0 || vals[i - 1] == null) && (i === k - 1 || vals[i + 1] == null);
    if (!d.final) out.push(`<circle cx="${x(i).toFixed(1)}" cy="${y(vals[i]).toFixed(1)}" r="4" fill="var(--surface)" stroke="${COLOR}" stroke-width="2"/>`);
    else if (lone) out.push(`<circle cx="${x(i).toFixed(1)}" cy="${y(vals[i]).toFixed(1)}" r="4" fill="${COLOR}" stroke="var(--surface)" stroke-width="2"/>`);
  });
  out.push(`<line class="hair" x1="0" x2="0" y1="${T}" y2="${T + ph}" opacity="0"/><g class="dots"></g>`);
  daysIn.forEach((d, i) => out.push(`<rect class="hit" data-i="${i}" x="${(L + slot * i).toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${ph}" aria-label="${esc(`${long(d.day)}: ${M.name} ${M.fmt(M.get(d))}${d.final ? "" : ", provisional"}`)}"/>`));
  const el = h("div", { class: "chart" });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`${M.name} per day`)}">${out.join("")}</svg>`;
  const svg = el.querySelector("svg"), hair = svg.querySelector(".hair"), dots = svg.querySelector(".dots");
  const hits = el.querySelectorAll(".hit");
  hits.forEach((hit) => {
    const i = Number(hit.dataset.i), d = daysIn[i];
    const show = (cx, cy) => {
      hair.setAttribute("x1", x(i)); hair.setAttribute("x2", x(i)); hair.setAttribute("opacity", "1");
      dots.innerHTML = vals[i] == null ? "" : `<circle cx="${x(i)}" cy="${y(vals[i]).toFixed(1)}" r="4" fill="${COLOR}" stroke="var(--surface)" stroke-width="2"/>`;
      tip(cx, cy, long(d.day) + (d.final ? "" : " (provisional)"), d.clicks == null ? [{ value: "", label: "No row from the engine for this day" }] : [
        { color: COLOR, value: n(d.clicks), label: "Clicks" }, { value: n(d.impressions), label: "Impressions" },
        { value: pct(d.ctr), label: "CTR" }, { value: pos(d.position), label: "Average position" }]);
    };
    const hide = () => { hair.setAttribute("opacity", "0"); dots.innerHTML = ""; untip(); };
    hit.addEventListener("pointermove", (ev) => show(ev.clientX, ev.clientY));
    hit.addEventListener("pointerleave", hide);
    hit.addEventListener("focus", () => { const r = hit.getBoundingClientRect(); show(r.left + r.width / 2, r.top + 30); });
    hit.addEventListener("blur", hide);
  });
  rove(hits);
  return el;
}

// ------------------------------------------------------------------ tables

const FACTS = (row) => [["Clicks", n(row.clicks)], ["Impressions", n(row.impressions)], ["CTR", pct(row.ctr)], ["Average position", pos(row.position)]];
const factsEl = (row) => h("dl", { class: "se-facts" }, FACTS(row).flatMap(([k, v]) => [h("dt", null, k), h("dd", null, v)]));

/* A page's or a search's drawer. Google's drawers drill down both ways (SKALD-73,
   tr-search-drill.js): a page's searches, section links, other addresses, before and after
   each update and Google's view of it; a search's pages and the page Google preferred.
   They come from the helper (api/page-search, api/search-query); a row the period's tables
   do not hold (opened from another drawer) gets its figures from there too. */
function rowDrawer(kind, row, part, period, s, file) {
  const e = engine;
  const google = e === "google";
  const key = String(row.key);
  const path = kind === "page" ? pagePath(key) : null;
  let facts = factsEl(row);
  // SKALD-64: the page's published and last updated dates, under Average position (page-dates.js).
  const datesP = h("p", { class: "se-dates", hidden: true });
  const body = [facts, datesP,
    h("p", { class: "note" }, `${toolOf(e)}'s figures, ${short(period.first)} to ${short(period.last)}${google ? " (Pacific Time days)" : ""}. Summed from each day's top rows: on a day this ${kind} was below the top list it counts in "(all others)" instead.${row.clicks == null ? " Not among this period's rows: the figures below come from the stored days." : ""}`)];
  let pageFor = path;
  if (kind === "query") {
    const opp = (period.opportunities?.rows || []).find((o) => String(o.query) === key);
    if (opp?.page) pageFor = R.pathOf(opp.page);
    if (opp?.page) body.push(h("p", null, "Shown most on ", withUrl(R.pathOf(opp.page), opp.page, { cls: "ua-after" }),
      opp.pages > 1 && opp.page_share != null ? ` (${Math.round(opp.page_share * 100)}% of its impressions, of ${n(opp.pages)} pages)` : "",
      `. ${R.RULE_WORDS[opp.rule]}: an opportunity.`));
    else if (!google) body.push(h("p", { class: "note" }, "The engine does not give, in this table, which page each query led to."));
  }
  // Its average position over time (clicks as bars under it), when it is among the tracked.
  const tracked = (period.positions?.[kind]?.rows || []).find((r) => String(r.key) === key);
  let chart = tracked && R.positionChart(period.positions, tracked);
  const chartNote = (t, size) => h("p", { class: "note" }, `Google's position is an average, weighted by impressions; 1 is the top. ${R.moveWords(t.change) === "-" ? "" : `Move: ${R.moveWords(t.change)}.`} Bars: clicks. A gap: no row that ${size === 1 ? "day" : "stretch"}. Hollow: provisional.`, markNote);
  const markNote = h("span");
  const chartBox = h("div");
  if (chart) chartBox.append(h("h3", null, "Average position over time"), chart, chartNote(tracked, period.positions.size));
  body.push(chartBox);
  const more = google && (kind === "page" || kind === "query") ? h("div", { class: "se-more" }, waitBox("Loading the drill-down…")) : null;
  if (more) body.push(more);
  if (kind === "page") body.push(h("p", null, h("a", { href: S.hashFor({ ...s, tab: "traffic/pages", page: path, dd: "", sq: "" }) }, `Open ${path}: its story since it was published`)));
  // The page's dates and its updates on the chart, once page_index.json is here.
  const datesReady = pageFor && model ? need(model, ["page_index"]).then(() => rowFor(model, pageFor)).catch(() => null) : Promise.resolve(null);
  datesReady.then((p) => {
    if (!p) return;
    const words = [datesLine(p) ? `${kind === "query" ? `The page it showed most, ${pageFor}: ` : ""}${datesLine(p)}.` : "", checkWords(p)].filter(Boolean).join(" ");
    if (words) { datesP.textContent = words; datesP.hidden = false; }
    const marks = updateMarks(p);
    const fresh = marks.length && chart && R.positionChart(period.positions, tracked, marks);
    if (fresh && chart.isConnected) {
      chart.replaceWith(fresh);
      chart = fresh;
      markNote.textContent = " Dashed marks: the page's updates (hover for the date and where it comes from; a lighter one: only your sitemap says so); Google's days are Pacific Time, the updates the site's own days.";
    }
    // The days the sitemap re-dated many pages (SKALD-82): said once, never marked.
    const redated = chart && redateWords(model, period.first, period.last);
    if (redated && chart.isConnected) markNote.textContent += ` ${redated}`;
  });
  if (more) {
    const url = kind === "page" ? `api/page-search?path=${encodeURIComponent(path)}&per=${per}` : `api/search-query?q=${encodeURIComponent(key)}&per=${per}`;
    Promise.all([getJSON(url).catch(() => null), datesReady]).then(([got, p]) => {
      if (!got?.ok || got.connected === false) { more.replaceChildren(h("p", { class: "note" }, "The drill-down (searches, pages, section links, before and after each update) is answered by Skald's server, which did not answer here.")); return; }
      if (row.clicks == null) {
        const t = kind === "page" ? got.totals : got.row;
        if (t) { const f = factsEl({ ...t, ctr: t.impressions ? t.clicks / t.impressions : null }); facts.replaceWith(f); facts = f; }
        if (!chart && kind === "query" && got.row) {
          chart = R.positionChart({ buckets: got.buckets, size: got.size }, got.row);
          if (chart) chartBox.append(h("h3", null, "Average position over time"), chart, chartNote(got.row, got.size));
        }
      }
      if (kind === "page") more.replaceChildren(...D.pageParts(got, { path, marks: updateMarks(p), dates: p }), ...D.afterClick(path, file.crosscheck));
      else more.replaceChildren(...D.queryParts(got));
    });
  }
  // In the address as sq=<kind>.<engine>:<key> (js/overlays.js): a link reopens it.
  const title = kind === "query" ? copyIf("text", textOf(kind, key), key, { label: "query" }) : kind === "page" ? withUrl(textOf(kind, key), key, { cls: "ua-after" }) : textOf(kind, key);
  return openDrawer({ title, subtitle: `${nameOf(e)} search, ${KINDS.find((x) => x[0] === kind)[2].toLowerCase()}`, body: h("div", null, body), size: "md", key: "search-row",
    route: { key: "sq", value: `${kind}.${e}:${row.key}` } });
}

/* sq=<kind>.<engine>:<key>, from a link: the row in the period on screen; for Google a page
   or a search the tables do not hold is opened all the same (its drill-down has the figures). */
export function openSearchKey(m, s, value) {
  model = m;
  const [, kind, e, key] = /^([a-z]+)\.(google|bing):(.*)$/s.exec(String(value)) || [];
  const file = m?.x?.search;
  const part = file?.engines?.[e];
  if (!kind || !part?.connected) return "That search row is not in the figures on this page: the engine is not connected here.";
  engine = e;
  // The period the address names (a link, or Back across a period change), not the last one drawn.
  if (PERIODS.some(([k]) => k === KEPT.per.get())) per = KEPT.per.get();
  const period = part.periods?.[per];
  const found = rowOf(period, kind, key);
  if (found) return rowDrawer(kind, found, part, period, s, file);
  if (e === "google" && period && (kind === "query" || kind === "page")) {
    return rowDrawer(kind, { key, label: textOf(kind, key), clicks: null, impressions: null, ctr: null, position: null }, part, period, s, file);
  }
  return `That search row is not in the ${PERIODS.find(([k]) => k === per)?.[1] || "period"} on screen. Choose a longer period, or it is no longer among the engine's rows.`;
}

/* A row of the period's own table, else one the reports hold (tr-search-reports.js). A page
   opened by its path (from a drawer) is its most shown address of that path. */
function rowOf(period, kind, key) {
  const all = period?.[kind]?.rows || [];
  const row = all.find((x) => String(x[0]) === String(key))
    || (kind === "page" && String(key).startsWith("/") ? all.filter((x) => pagePath(x[0]) === key).sort((a, b) => b[2] - a[2])[0] : null);
  if (row) {
    const [k2, clicks, impressions, ctr, position] = row;
    return { key: k2, label: textOf(kind, k2), clicks, impressions, ctr, position };
  }
  const got = R.findRow(period, kind, key);
  return got ? { ...got, label: textOf(kind, got.key) } : null;
}

function kindTable(kind, title, colName, blob, part, period, s, file) {
  const e = engine;
  // SKALD-75: a likely-automated search is marked (and can be filtered); SKALD-73: a page's
  // section links are in its row, said beside it.
  const marked = kind === "query" && e === "google" ? part.automated?.queries || {} : {};
  const secs = kind === "page" ? blob.sections || {} : {};
  const rows = (blob.rows || []).map(([key, clicks, impressions, ctr, position]) => ({ key, label: textOf(kind, key), clicks, impressions, ctr, position, auto: marked[key]?.[0] || null, secs: secs[key]?.length || 0 }));
  const t = table([
    { key: "label", label: colName, path: kind === "page", href: (r) => r.key, ...(kind === "query" ? { csv: (r) => r.key, find: (r) => r.key } : {}),
      fmt: (v, r) => (r.auto || r.secs ? h("span", { class: "se-q" }, kind === "query" ? D.queryText(r.key) : h("span", null, labelOf(kind, r.key)), D.autoPill(r.auto),
        r.secs ? h("span", { class: "muted" }, `+ ${r.secs} section link${r.secs === 1 ? "" : "s"}`) : null) : kind === "query" ? D.queryText(r.key) : labelOf(kind, r.key)) },
    { key: "clicks", label: "Clicks", num: true },
    { key: "impressions", label: "Impressions", num: true },
    { key: "ctr", label: "CTR", type: "num", fmt: pct },
    { key: "position", label: "Position", type: "num", fmt: pos, title: "Average position: 1 is the top result" },
    ...(kind === "query" && e === "google" ? [{ key: "auto", label: "Likely automated", hide: true, filter: "enum", fmt: (v) => (v ? D.AUTO_LABEL : "No"), csv: (r) => (r.auto ? D.AUTO_LABEL : "") }] : []),
  ], { caption: `${nameOf(e)} search, ${title.toLowerCase()}`, rows, file: `search-${e}-${kind}-${per}d.csv`, sortKey: "clicks",
    placeholder: `Search ${title.toLowerCase()}`, empty: `No ${title.toLowerCase()} in these days.`, rowDrill: false,
    onRow: (r) => rowDrawer(kind, r, part, period, s, file) });
  const foot = [];
  const o = blob.others || {};
  if (o.rows) foot.push(h("li", null, h("b", null, "(all others) "), `${n(o.rows)} more rows: ${n(o.clicks)} clicks, ${n(o.impressions)} impressions, position ${pos(o.position)}`,
    info("Rows past the top of each day's list, summed. They are real clicks and impressions; they cannot be split further.", "(all others)")));
  const u = blob.unattributed || {};
  if (u.clicks > 0 || u.impressions > 0) foot.push(h("li", null, h("b", null, `Not given by ${nameOf(e)} `), `${n(u.clicks)} clicks, ${n(u.impressions)} impressions`,
    info(kind === "query" ? "Google counts these in its totals but leaves the queries out of its query table (rare or personal searches it anonymises). Shown, never hidden." : `${nameOf(e)} counts these in its total but gives no ${colName.toLowerCase()} for them.`, `Not given by ${nameOf(e)}`)));
  if (u.clicks < 0 || u.impressions < 0) foot.push(h("li", null, h("b", null, "Counted under more than one row "), `${n(-Math.min(0, u.clicks))} clicks, ${n(-Math.min(0, u.impressions))} impressions`,
    info("One result can show in more than one way (say, a rich result and a video), so these rows add up to more than the total.", "Counted under more than one row")));
  // SKALD-77: one page, two counts? Here each address is its own row; a page's drawer adds them.
  if (kind === "page") foot.push(h("li", { class: "muted" }, "Each row is one address as Google gives it (a #section link counts in its address). A page's drawer on Traffic › Pages adds its http and https, www and non-www addresses together, and lists them."));
  if (blob.folded_days) foot.push(h("li", { class: "muted" }, `On ${n(blob.folded_days)} of these days some rows were below the day's top list and are in (all others) for those days, so a row's sum here can be short.`));
  const tot = blob.total || {};
  const head = h("div", { class: "card-h start" }, h("h2", null, title),
    kind === "appearance" ? info("Google's own names, as its API gives them. Its API names no AI Overview or AI Mode figure today; if Google adds one, it appears here under Google's own name.", "Search appearance") : null,
    h("span", { class: "tbl-count" }, `${n(tot.clicks)} clicks · ${n(tot.impressions)} impressions in all`));
  return h("section", { class: "s" }, head, t, foot.length ? h("ul", { class: "se-foot" }, foot) : null);
}

// ------------------------------------------------------------------ cross-check

function crossBlock(x, s) {
  const head = [h("h2", null, "Search Console clicks beside Skald's people from Google"),
    h("p", { class: "sub" }, "Two different counts, side by side: Google's clicks on its results, and the visits Skald saw arrive from Google search and draw a page. They are not expected to match; the difference is shown and explained, never hidden or forced.")];
  if (!x || x.state || !(x.days || []).length) {
    return h("section", { class: "s" }, ...head, h("p", { class: "empty" }, x?.state ? `Not yet: ${x.state}.` : "No day both sides have yet."));
  }
  const t = x.totals || {};
  const out = [...head];
  if (x.flag) out.push(h("div", { class: "state warn", role: "alert" }, h("div", null, x.flag)));
  out.push(h("p", { class: "se-cross-sum" }, `Over ${n(x.days.length)} days: Search Console ${n(t.search_console_clicks)} clicks, Skald ${n(t.skald_visits)} people from Google search; difference ${t.difference > 0 ? "+" : ""}${n(t.difference)}${t.ratio != null ? ` (${t.ratio.toFixed(2)} visits per click)` : ""}.`));
  const days = x.days.map((d) => ({ ...d, state: "ok" }));
  const series = [
    { name: "Search Console clicks", color: COLOR, get: (d) => d.search_console_clicks },
    { name: "Skald: people from Google", color: OURS, get: (d) => d.skald_visits },
  ];
  out.push(h("div", { class: "sheet" }, legend(series.map((z) => [z.name, z.color]), true), lines(days, series, { label: "Search Console clicks and Skald's people from Google search, per day", H: 200 })));
  const diff = (v) => `${v > 0 ? "+" : ""}${n(v)}`;
  out.push(h("div", { class: "cols tr-one" },
    h("div", null, h("h3", null, "Per day"), table([
      { key: "day", label: "Day", type: "date", fmt: (v) => short(v) },
      { key: "search_console_clicks", label: "Search Console clicks", num: true },
      { key: "skald_visits", label: "Skald visits", num: true },
      { key: "difference", label: "Difference", type: "num", fmt: diff },
    ], { caption: "Cross-check per day", rows: x.days, file: "search-crosscheck-days.csv", sortKey: "day", dir: -1, search: false, limit: 10, rowDrill: false })),
    h("div", null, h("h3", null, "Per landing page"), table([
      { key: "path", label: "Page", path: true, fmt: (v) => h("a", { href: S.hashFor({ ...s, tab: "traffic/pages", page: v, dd: "" }) }, v) },
      { key: "search_console_clicks", label: "Search Console clicks", num: true },
      { key: "skald_visits", label: "Skald visits", num: true },
      { key: "difference", label: "Difference", type: "num", fmt: diff },
    ], { caption: "Cross-check per landing page", rows: x.pages || [], file: "search-crosscheck-pages.csv", sortKey: "search_console_clicks", limit: 10, rowDrill: false }))));
  out.push(h("h3", null, "Why they differ"), h("ul", { class: "se-notes" }, (x.notes || []).map((z) => h("li", null, z))));
  if ((x.left_out || []).length) out.push(h("p", { class: "note" }, `Left out: ${x.left_out.map((d) => `${short(d.day)} (${d.why})`).join(", ")}.`));
  return h("section", { class: "s" }, out);
}

// ------------------------------------------------------------------ the tab

export default function search(m, s) {
  model = m;
  const file = m.x.search;
  const root = h("div", { class: "se" });
  const { r } = figures(m, s);
  const top = head("Search", r, "What people searched for, how often the site showed and was clicked, and where it ranked: Google Search Console's and Bing Webmaster Tools' own figures, synced here every 6 hours. Never Skald's own count, and never added to one.",
    { banner: false, period: "The engines' own days, up to the newest they have" });
  // 2.43: the way back to Search Console & Bing in Settings › Leads & tools.
  const back = sourceLink("search");
  if (back && top[0]) top[0].insertBefore(back, top[0].querySelector(".period"));
  if (!file) {
    return [...top, notBuiltNote(m, "search", "Search") || h("div", { class: "state" }, h("div", null, "The search figures appear after the next redraw."))];
  }
  const parts = file.engines || {};
  if (["google", "bing"].includes(KEPT.engine.get())) engine = KEPT.engine.get();
  if (PERIODS.some(([k]) => k === KEPT.per.get())) per = KEPT.per.get();
  if (METRICS[KEPT.metric.get()]) metric = KEPT.metric.get();
  if (!engine) engine = parts.google?.connected || !parts.bing?.connected ? "google" : "bing";

  // 2.44: the live state. An admin asks GET integrations/search (every 5 s, then 30 s) and the
  // page reads search.json again once the live state is ahead of it; a viewer reads the file
  // again once a minute while it says the history is syncing.
  let live = null;
  let auto = null;
  const paint = () => {
    const part = parts[engine] || {};
    const out = [];
    out.push(h("div", { class: "se-bar" }, seg("Search engine", ENGINES, engine, (k) => { engine = k; KEPT.engine.set(k); paint(); }),
      part.connected && part.summary?.days ? seg("Period", PERIODS, per, (k) => { per = k; KEPT.per.set(k, "28"); paint(); }) : null,
      part.connected ? h("span", { class: "se-src" }, `${toolOf(engine)}: ${part.connected}`) : null));
    if (file.view_note) out.push(h("p", { class: "note" }, file.view_note));
    const lv = live?.[engine];
    if (!part.connected && (lv?.connected || (engine === "google" && autoWaits(auto)))) {
      out.push(liveBlock(lv, engine, auto, m.site));
      root.replaceChildren(...out);
      return;
    }
    if (!part.connected) {
      out.push(setupBlock(m, s, engine));
      if (part.summary?.days) out.push(h("p", { class: "note" }, `Not connected now. ${n(part.summary.days)} days synced before stay in history.`));
      root.replaceChildren(...out);
      return;
    }
    // The live sync state (backfill, last sync, error) is newer than the file's.
    const now = lv?.connected ? { ...part, status: lv.status || part.status } : part;
    out.push(...statusBlock(now, engine));
    const period = part.periods?.[per];
    if (!period || !part.summary?.days) {
      out.push(h("p", { class: "empty" }, noFigures(now, engine)));
      root.replaceChildren(...out);
      return;
    }
    const t = period.totals || {};
    const google = engine === "google";
    // How much of the period the history holds, plainly: days before it, gaps, provisional.
    const cov = R.coverageLines(period.coverage, toolOf(engine));
    if (cov.length) out.push(h("div", { class: "se-cov" }, cov.map((line) => h("p", null, line))));
    // SKALD-66: each tile against the N days just before (reports.py `earlier`, whole or nothing).
    const e = period.earlier;
    const tile = (label, value, line, about, kind, fmt) => h("div", { class: "kpi" }, h("div", { class: "k-l" }, label, info(about, label)), h("div", { class: "k-n" }, line), h("div", { class: "k-v" }, value),
      h("div", { class: "k-c" }, R.changeEl(kind, kind === "ctr" ? ctrNow : t[kind], e, fmt)));
    const when = `${short(period.first)} to ${short(period.last)}${google ? ", Pacific Time days" : ""}`;
    const label = PERIODS.find(([k]) => k === per)?.[1] || "days";
    const against = R.earlierLine(e, label, period.provisional_days?.length || 0, engine);
    const ctrNow = t.impressions ? t.clicks / t.impressions : t.ctr;     // not the stored CTR, rounded to 4 places
    const people = google ? period.people : null;                          // SKALD-75
    out.push(h("section", { class: "s" }, h("div", { class: "kpis" },
      tile("Clicks", n(t.clicks), when, `Clicks on the site in ${nameOf(engine)}'s results. A click is not a visit${google ? ": see Cross-check" : ""}.`, "clicks", n),
      tile("Impressions", n(t.impressions), period.provisional_days?.length ? `${period.provisional_days.length} provisional day${period.provisional_days.length === 1 ? "" : "s"}` : "every day final",
        `How often a result of the site was shown in ${nameOf(engine)}'s results.`, "impressions", n),
      tile("CTR", ctrPct(ctrNow), people?.marked ? `people only: ${ctrPct(people.people_ctr)}` : "clicks per impression",
        people?.marked ? `Clicks divided by impressions over these days. People only leaves out the ${n(people.marked)} searches marked likely automated (${n(people.marked_impressions)} impressions, ${n(people.marked_clicks)} clicks): ${ctrPct(people.people_ctr)}.` : "Clicks divided by impressions over these days.", "ctr", ctrPct),
      tile("Average position", pos(t.position), "1 is the top result", "The average of the site's best position in each result shown, weighted by impressions. Lower is better.", "position", pos)),
      against ? h("p", { class: "note se-against" }, against) : null,
      people?.marked ? h("p", { class: "note se-people" }, `${n(people.marked)} search${people.marked === 1 ? " is" : "es are"} marked likely automated (written with search operators, shown in bursts and almost never clicked, or long machine-like searches never clicked): ${n(people.marked_impressions)} of the ${n(people.impressions)} impressions. They stay in every figure; without them the CTR is ${ctrPct(people.people_ctr)}.${people.folded_days ? ` On ${n(people.folded_days)} days some searches were below Google's top list and cannot be taken out, so people only can still hold a little of them.` : ""}`) : null));
    // Search Console: one section at a time, in the address (sesec_view); Bing has only the figures.
    const sec = google && SECTIONS.includes(KEPT.sec.get()) ? KEPT.sec.get() : "figures";
    if (google) {
      const ch = period.changes;
      const open = (kind, key) => { const r = rowOf(period, kind, key); if (r) rowDrawer(kind, r, part, period, s, file); };
      const label = PERIODS.find(([k]) => k === per)?.[1] || "these days";
      out.push(h("div", { class: "se-tabs" }, seg("Show", [["figures", "Trend and tables"],
        ["opps", `Opportunities (${n(period.opportunities?.count || 0)})`],
        ["changes", ch?.state === "ok" ? `New and lost (${n(ch.new.count + ch.lost.count)})` : "New and lost"],
        ["positions", "Positions"], ["cross", "Cross-check"]], sec,
      (k) => { KEPT.sec.set(k, "figures"); R.KEPT.all.set(""); P.KEPT.cmp.set(""); P.KEPT.find.set(""); paint(); })));
      const ctx = { open, label };
      if (sec === "opps") out.push(R.opportunities(period, ctx));
      if (sec === "changes") out.push(R.changes(period, ctx));
      if (sec === "positions") out.push(P.positions(period, { ...ctx, perKey: per, marksFor: (path) => (model ? updateMarks(rowFor(model, path)) : []) }));
      if (sec === "cross") out.push(crossBlock(file.crosscheck, s));
      if (sec !== "figures") { root.replaceChildren(...out.filter(Boolean)); return; }
    }
    const inRange = (part.days || []).filter((d) => d.day >= period.first && d.day <= period.last);
    if (inRange.length) {
      const byDay = new Map(inRange.map((d) => [d.day, d]));
      const all = [];
      for (let d = period.first; d <= period.last; d = addDays(d, 1)) all.push(byDay.get(d) || { day: d, final: true, clicks: null, impressions: null, ctr: null, position: null });
      out.push(h("section", { class: "s" }, h("div", { class: "card-h start" }, h("h2", null, `${METRICS[metric].name} per day`),
        seg("Measure", Object.entries(METRICS).map(([k, v]) => [k, v.name]), metric, (k) => { metric = k; KEPT.metric.set(k, "clicks"); paint(); })),
      h("div", { class: "sheet" }, legend([["Final", COLOR], ["Provisional: may still change", "", "ghost"]], true), trend(all, metric))));
    }
    for (const [kind, title, col] of KINDS) {
      const blob = period[kind];
      if (blob) out.push(kindTable(kind, title, col, blob, part, period, s, file));
    }
    if (!google) out.push(h("p", { class: "note" }, "Bing gives its top queries and pages only, updated weekly, each under the date Bing gives; their sum is not the site's whole Bing traffic. Bing's Copilot citations have no API yet, so they are not here. Opportunities, new and lost queries and position tracking are Search Console's."));
    root.replaceChildren(...out);
  };
  paint();
  if (mayConnect()) {
    poll(root, () => call(`integrations/search?site=${encodeURIComponent(m.site)}`), {
      onAnswer: (r) => {
        if (!r?.ok || !r.engines) return;
        const before = JSON.stringify([live, auto?.state]);
        live = r.engines;
        auto = r.auto || null;
        if (JSON.stringify([live, auto?.state]) !== before) paint();
        if (ENGINES.some(([e]) => searchAhead(parts[e], live[e]))) redraw(["search"]);
      },
      // Done once every connected engine is synced, not busy, and the file has caught up.
      until: (r) => !autoWaits(r.auto) && ENGINES.every(([e]) => !searchAhead(parts[e], r.engines?.[e]) && !searchState(r.engines?.[e], e).busy),
    });
  } else watchBuilt(root, () => searchBusy(file), ["search"]);
  return [...top, root];
}
