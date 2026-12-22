// Google Search for one page, in the page drawer (Traffic › Pages, dd=landing:<path> or
// path:<path>; SKALD-64): the page's published and last updated dates, Search Console's
// clicks, impressions, CTR and average position over Google's own days against the days
// before, a chart of impressions and position with a mark for each of the page's updates,
// the page's searches (each opening its Search drawer), section links, other addresses,
// before and after each update, Google's view of it (SKALD-73: the same parts as Traffic ›
// Search's page drawer, tabs/tr-search-drill.js), and its countries.
//
// From GET <page>/api/page-search?path=&days=&to= (search/page_panel.py: the MCP's audited
// per-page figures, never Skald's own count) and page_index.json (the dates).
//
// SKALD-77: the section follows the period bar. Its days are the period's, ending on its last
// day; Google has no "today" and is two or three days late, so when the period ends after
// Google's newest day the same number of Google's newest days are shown, and the words say
// so. A day the page was below that day's stored list of pages is "not known" (a hatched
// strip, never a 0), the position line bridges it dashed, and the KPIs say over how many
// days they are. The chart reads like Search › Cross-check: a legend, round axis ticks, a
// titled position axis and ◆ marks for the page's updates.

import { h, n, short, esc, tip, untip, addDays } from "../ui.js";
import { getJSON, need } from "../data.js";
import { table } from "../table.js";
import { rove } from "../place.js";
import { ALPHA3 } from "../countries.js";
import { countryWords, countryName } from "./readers.js";
import { legend, scale, hatchDef } from "../charts.js";
import { rowFor, datesLine, updateMarks, markerSvg, checkWords, markWords, redateWords } from "../page-dates.js";
import { pageParts } from "./tr-search-drill.js";
import { waitBox } from "../ui/loader.js";

const SETTINGS = "#settings/site/leads?tool=search";
const BAR = "var(--g-search_engines)";
const LINE = "var(--ink-2)";
const MARK = "var(--opp)";
const TO2 = Object.fromEntries(Object.entries(ALPHA3).map(([two, three]) => [three, two]));
const pct = (v) => (v == null ? "-" : `${(v * 100).toFixed(v < 0.1 ? 1 : 0)}%`);
const pos = (v) => (v == null ? "-" : Number(v).toFixed(1));
const span = (a, b) => (a === b ? short(a) : `${short(a)} to ${short(b)}`);
const plural = (k, one, many = `${one}s`) => `${n(k)} ${k === 1 ? one : many}`;
let hid = 0;

/* "+12%" / "-3" / "up 2.1": the change against the days before, or "". */
function delta(now, was, kind) {
  if (now == null || was == null) return "";
  if (kind === "position") {
    const d = was - now;                       // a lower position is better
    return Math.abs(d) < 0.05 ? "no move" : `${d > 0 ? "up" : "down"} ${Math.abs(d).toFixed(1)}`;
  }
  if (kind === "ctr") {
    const d = (now - was) * 100;
    return Math.abs(d) < 0.05 ? "same" : `${d > 0 ? "+" : ""}${d.toFixed(1)} pts`;
  }
  if (!was) return now ? "new" : "same";
  const d = Math.round(((now - was) / was) * 100);
  return d === 0 ? "same" : `${d > 0 ? "+" : ""}${d}%`;
}

function kpis(t, b, whole) {
  if (!whole) b = null;                        // the days before are not all known: no change shown
  const cells = [["Clicks", t?.clicks, b?.clicks, "count", n], ["Impressions", t?.impressions, b?.impressions, "count", n],
    ["CTR", t?.ctr, b?.ctr, "ctr", pct], ["Average position", t?.position, b?.position, "position", pos]];
  return h("div", { class: "dd-kpis" }, cells.map(([name, now, was, kind, fmt]) => h("div", null,
    h("b", null, now == null ? "-" : fmt(now)), h("span", null, name),
    delta(now, was, kind) ? h("small", { class: "muted" }, ` ${delta(now, was, kind)}`) : null)));
}

/* Every day of the answer's period, in order: {day, final, state, clicks, impressions, ctr,
   position}. state: "ok" (a figure, 0 included), "unknown" (stored, but the page was below
   that day's list of pages) or "missing" (the day is not stored). */
export function periodDays(got) {
  const by = new Map((got.days || []).map((d) => [d.day, d]));
  const out = [];
  if (!got.first || !got.last) return out;
  for (let d = got.first; d <= got.last; d = addDays(d, 1)) {
    const x = by.get(d);
    out.push(!x ? { day: d, final: true, state: "missing", clicks: null, impressions: null, ctr: null, position: null }
      : { ...x, state: x.impressions == null ? "unknown" : "ok" });
  }
  return out;
}

/* Position axis ticks (1 is the top): round steps from scale(), never 0. */
export function positionTicks(values) {
  if (!values.length) return [1, 2];
  const lo = Math.min(...values), hi = Math.max(...values);
  const [, step] = scale(Math.max(1, hi - lo));
  const first = Math.max(1, Math.floor(lo / step) * step);
  const ticks = [first];
  let v = first === 1 && step > 1 ? step : first + step;
  while (ticks[ticks.length - 1] < hi) { ticks.push(v); v += step; }
  while (ticks.length < 3) ticks.push(ticks[ticks.length - 1] + step);
  return ticks;
}

/* Impressions as bars (left axis), average position as a line (right axis, 1 at the top),
   a ◆ for each update; a day not known is a hatched strip, a provisional one light. */
function chart(days, marks, width) {
  if (!days.some((d) => d.state === "ok")) return null;
  const W = Math.max(300, Math.min(width || 640, 900)), H = 230, L = 46, R = 44, T = 34, B = 26;
  const k = days.length, slot = (W - L - R) / Math.max(1, k), ph = H - T - B;
  const x = (i) => L + slot * (i + 0.5);
  const [top, step] = scale(Math.max(1, ...days.map((d) => d.impressions || 0)));
  const yi = (v) => T + (1 - v / top) * ph;
  const ticks = positionTicks(days.filter((d) => d.state === "ok" && d.position != null).map((d) => d.position));
  const pTop = ticks[0], pBot = ticks[ticks.length - 1];
  const yp = (v) => T + ((v - pTop) / (pBot - pTop)) * ph;
  const id = `psh${++hid}`;
  const out = [hatchDef(id),
    `<text x="0" y="12" class="ax-t">Impressions</text>`,
    `<text x="${W}" y="12" text-anchor="end" class="ax-t">Position</text>`];
  for (let v = 0; v <= top; v += step) out.push(`<line class="grid" x1="${L}" x2="${W - R}" y1="${yi(v).toFixed(1)}" y2="${yi(v).toFixed(1)}"/><text x="${L - 6}" y="${(yi(v) + 4).toFixed(1)}" text-anchor="end">${esc(n(v))}</text>`);
  for (const v of ticks) out.push(`<text x="${W - R + 6}" y="${(yp(v) + 4).toFixed(1)}">${v}</text>`);
  out.push(`<line class="axis" x1="${L}" x2="${W - R}" y1="${T + ph}" y2="${T + ph}"/>`);
  const gap = k <= 10 ? 1 : k <= 31 ? 7 : k <= 93 ? 14 : 30;
  days.forEach((d, i) => { if ((k - 1 - i) % gap === 0) out.push(`<text x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${esc(short(d.day))}</text>`); });
  days.forEach((d, i) => {
    if (d.state !== "ok") {
      out.push(`<rect x="${(L + slot * i).toFixed(1)}" y="${T + ph - 6}" width="${Math.max(1, slot - 1).toFixed(1)}" height="6" fill="url(#${id})"><title>${esc(`${short(d.day)}: not known`)}</title></rect>`);
      return;
    }
    const y = yi(d.impressions), bw = Math.max(1, slot * 0.7);
    out.push(`<rect x="${(x(i) - bw / 2).toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(0, T + ph - y).toFixed(1)}" fill="${BAR}" opacity="${d.final ? 0.6 : 0.3}"/>`);
  });
  // The position line: solid between known days next to each other (dashed while provisional),
  // a thin dashed bridge over days not known, a dot on a day with no known neighbour.
  const known = days.map((d, i) => (d.state === "ok" && d.position != null ? i : -1)).filter((i) => i >= 0);
  known.forEach((i, j) => {
    const prev = j ? known[j - 1] : null, next = known[j + 1];
    if (prev != null) {
      const a = days[prev], b = days[i], bridge = i - prev > 1;
      const dash = bridge ? ' stroke-dasharray="2 4" stroke-width="1.25" opacity=".7"' : !a.final || !b.final ? ' stroke-dasharray="4 4" stroke-width="2"' : ' stroke-width="2"';
      out.push(`<line class="${bridge ? "pos-bridge" : "pos-line"}" x1="${x(prev).toFixed(1)}" y1="${yp(a.position).toFixed(1)}" x2="${x(i).toFixed(1)}" y2="${yp(b.position).toFixed(1)}" stroke="${LINE}"${dash}/>`);
    }
    if ((prev == null || i - prev > 1) && (next == null || next - i > 1)) out.push(`<circle class="pos-dot" cx="${x(i).toFixed(1)}" cy="${yp(days[i].position).toFixed(1)}" r="3" fill="${LINE}"/>`);
  });
  out.push(markerSvg(marks, days, x, T, T + ph, MARK, { diamond: true }));
  const marksOn = (day) => marks.filter((c) => c.day === day);
  const rowsOf = (d) => {
    const ups = marksOn(d.day).map((c) => ({ color: MARK, value: "◆", label: markWords(c) }));
    if (d.state !== "ok") return [{ value: "", label: d.state === "missing" ? "Not stored: not known" : "Below that day's list of pages: not known" }, ...ups];
    return [{ color: BAR, value: n(d.impressions), label: "Impressions" }, { value: n(d.clicks), label: "Clicks" },
      { value: pct(d.ctr), label: "CTR" }, { color: LINE, value: pos(d.position), label: "Average position" }, ...ups];
  };
  days.forEach((d, i) => {
    const words = rowsOf(d).map((r) => `${r.label} ${r.value}`.trim()).join(", ");
    out.push(`<rect class="hit" role="img" data-i="${i}" tabindex="0" x="${(L + slot * i).toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${ph}" fill="transparent" aria-label="${esc(`${short(d.day)}${d.final ? "" : " (provisional)"}: ${words}`)}"/>`);
  });
  const el = h("div", { class: "chart" });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc("Impressions per day as bars, average position as a line; 1 is the top")}">${out.join("")}</svg>`;
  const hits = el.querySelectorAll(".hit");
  hits.forEach((hit) => {
    const d = days[Number(hit.dataset.i)];
    const show = (cx, cy) => tip(cx, cy, `${short(d.day)}${d.final ? "" : " (provisional)"}`, rowsOf(d));
    hit.addEventListener("pointermove", (ev) => show(ev.clientX, ev.clientY));
    hit.addEventListener("pointerleave", untip);
    hit.addEventListener("focus", () => { const r = hit.getBoundingClientRect(); show(r.left + r.width / 2, r.top + 30); });
    hit.addEventListener("blur", untip);
  });
  rove(hits);
  return el;
}

function key(days, marks) {
  const items = [["Impressions", BAR], ["Average position (1 is the top)", LINE, "line"]];
  if (days.some((d) => d.state === "ok" && !d.final)) items.push(["Provisional: Google may still change it", "color-mix(in srgb, var(--g-search_engines) 40%, transparent)"]);
  if (days.some((d) => d.state !== "ok")) items.push(["Not known", "", "hatch"]);
  if (marks.some((c) => days.some((d) => d.day === c.day))) items.push(["Page updated", MARK, "mark"]);
  return legend(items);
}

/* The first line: the Google days shown, said plainly (SKALD-77). */
export function periodWords(got) {
  const length = got.length || 0;
  const days = length === 1 ? "day" : `${n(length)} days`;
  const b = got.before?.first && got.before?.last ? ` (${span(got.before.first, got.before.last)})` : "";
  const said = `against the ${length === 1 ? "day" : days} before${b}`;
  if (got.shifted) {
    return `Google has no figures after ${short(got.newest)} yet (none for today; it is two or three days late)${got.newest_final ? "" : `, and ${short(got.newest)} is provisional`}. Shown: its newest ${days}, ${span(got.first, got.last)}, ${said}.`;
  }
  return `Search Console's figures for ${span(got.first, got.last)} (Google's days, Pacific Time), ${said}.`;
}

/* "Over 13 of 28 days" when some days are not known, else "". */
export function overWords(days) {
  const ok = days.filter((d) => d.state === "ok").length;
  return ok && ok < days.length ? `Over ${n(ok)} of ${plural(days.length, "day")}: the other ${ok === days.length - 1 ? "day is" : "days are"} not known.` : "";
}

/* The page's addresses, when Google gave it under more than one (SKALD-77). */
function addressWords(got) {
  const a = got.addresses || [];
  if (a.length < 2) return "";
  return `Google gave this page under ${n(a.length)} addresses, added together here: ${a.map((r) => `${r.address} (${n(r.impressions)} impressions, ${plural(r.clicks, "click")})`).join(", ")}. Traffic › Search lists each address as its own row.`;
}

/* What a table covers of the page: "These add up to 264 of the page's 2,075 impressions (13%)". */
export function coverWords(what, named, totals, partial, keeps) {
  if (!named || !totals) return "";
  const all = totals.impressions;
  const share = !partial && all ? ` (${Math.round((named.impressions / all) * 100)}%)` : "";
  const of = partial ? ` impressions; the page's own total is known for only some of these days, so no share is given` : ` of the page's ${n(all)} impressions${share}`;
  return `These ${what} add up to ${n(named.impressions)}${of}. ${keeps}`;
}

/* The shared filter is not applied to Google's figures: say so, plainly. */
function filterWords(filter) {
  const on = Object.entries(filter || {}).filter(([, v]) => v);
  if (!on.length) return "";
  const country = filter.country && ALPHA3[String(filter.country).toUpperCase()] ? countryName(String(filter.country).toUpperCase()) : "";
  return `The filter is not applied to Google's figures: Search Console's per-page figures are kept for every country and device together${filter.source ? ", and they are all Google search" : ""}.${country ? ` "Its countries" shows ${country} alone; "Its searches" are all countries, as Google's per-search figures are not kept by country.` : ""}`;
}

function countries(got, filter) {
  let rows = got.countries || [];
  const pick = filter?.country ? ALPHA3[String(filter.country).toUpperCase()] : null;
  if (pick) rows = rows.filter((r) => String(r.country).toUpperCase() === String(pick).toUpperCase());
  if (!rows.length) return pick ? h("p", { class: "empty" }, "Google showed this page in that country on none of these days, or it was below that day's list of page and country pairs.") : null;
  return table([
    { key: "country", label: "Country", fmt: (v) => { const k = String(v || "").toUpperCase(); return k === "ZZZ" ? "Not recorded by Google" : TO2[k] ? countryWords(TO2[k]) : k; } },
    { key: "clicks", label: "Clicks", num: true }, { key: "impressions", label: "Impressions", num: true },
    { key: "position", label: "Position", num: true, fmt: pos },
  ], { caption: "The page's countries", rows, sortKey: "impressions", dir: -1, limit: 5, file: "page-countries.csv", search: false });
}

/* The section, drawn when its answer comes; null when this page has no helper to ask.
   days and to: the period bar's length and last day (SKALD-77); filter: the shared filter. */
export function pageSearch(m, path, { days = 28, to = null, width = 640, filter = null } = {}) {
  if (!path || !path.startsWith("/")) return null;
  const box = h("section", { class: "s dd-search" }, h("h3", null, "Google Search"), waitBox("Loading Search Console's figures…"));
  const wanted = Math.max(1, Math.min(480, days || 28));
  const ask = `api/page-search?path=${encodeURIComponent(path)}&days=${wanted}${to ? `&to=${encodeURIComponent(to)}` : ""}`;
  Promise.all([getJSON(ask).catch(() => null), need(m, ["page_index"]).catch(() => null)]).then(([got]) => {
    if (!box.isConnected && !box.parentNode) return;
    if (!got || !got.ok) { box.remove(); return; }
    const p = rowFor(m, path);
    const dates = [datesLine(p), checkWords(p)].filter(Boolean).join(" ");
    const head = [h("h3", null, "Google Search"), dates ? h("p", { class: "se-dates" }, dates) : ""].filter(Boolean);
    if (!got.connected) {
      box.replaceChildren(...head, h("p", { class: "note" }, "Search Console is not connected for this site, so Google's clicks, impressions and positions for this page are not here. ", h("a", { href: SETTINGS }, "Connect it in Settings")));
      return;
    }
    const marks = updateMarks(p);
    const redated = redateWords(m, got.first, got.last);           // SKALD-82: a sitemap re-dating many pages at once
    const all = periodDays(got);
    const over = overWords(all);
    const where = countries(got, filter);
    const fw = filterWords(filter);
    const picked = filter?.country && ALPHA3[String(filter.country).toUpperCase()];
    const cover = picked ? "" : coverWords("countries", got.countries_named, got.totals, got.totals_partial, "Skald keeps each day's largest 1,000 page and country pairs.");
    const drawn = chart(all, marks, width);
    const notes = [
      over ? "Not known: the page was below that day's stored list of pages (Skald used to keep each day's 300 most-clicked pages; it now keeps them all), or the day is not stored. Not known is never 0 and is not in the sums; the thin dashed line only joins the known days." : "",
      marks.length ? "◆ The page's updates: hover or focus a day for the date and where it comes from; a lighter one: only your sitemap says so." : "",
      redated || "",
      got.before?.totals_partial || got.before?.missing_days?.length ? "No change is shown: Skald does not know every day of the days before."
        : got.totals_partial || got.missing_days?.length ? "No change is shown: not every day of these is known, so a change would count the days not known as 0." : ""].filter(Boolean).join(" ");
    box.replaceChildren(...[...head,
      h("p", { class: "sub" }, periodWords(got), got.address !== got.path ? ` Google lists this page as ${got.address}.` : ""),
      fw ? h("p", { class: "note" }, fw) : "",
      over ? h("p", { class: "se-over" }, over) : "",
      kpis(got.totals, got.before?.totals, !got.totals_partial && !got.missing_days?.length && !got.before?.totals_partial && !got.before?.missing_days?.length),
      drawn ? h("div", { class: "sheet" }, key(all, marks), drawn) : h("p", { class: "empty" }, all.some((d) => d.state !== "ok")
        ? "Not known for these days: the page was below each day's stored list of pages, or the days are not stored. Not known is not 0; pick a longer period to see its days."
        : "Google showed this page in no search in these days."),
      notes ? h("p", { class: "note" }, notes) : "",
      addressWords(got) ? h("p", { class: "note" }, addressWords(got)) : "",
      ...pageParts(got, { path: got.address, marks, dates: p }),
      where ? h("h3", null, "Its countries") : "", where || "", where && cover ? h("p", { class: "note" }, cover) : ""].filter(Boolean));
  }).catch(() => box.remove());
  return box;
}
