// Traffic > Search: the charts of more than one line (SKALD-73, SKALD-74), drawn from
// search/reports.py's buckets (one point per day, week or month of the period).
//
//   linesChart   up to five positions on one chart (compare, a page's searches, a search's
//                pages): 1 at the top, a gap where a line had no row, dashed into and hollow
//                on a provisional bucket, the page's updates as dashed marks. Each line has
//                its own colour and its own dash, so it reads without colour too.
//   bandChart    "Is the site moving up?": per bucket, how many searches sat in the top 3,
//                in 4 to 10, 11 to 20 and past 20, stacked (search/reports.py `bands`).
//
// Colours are the dashboard's own (app.css), light and dark.

import { h, n, esc, short, tip, untip } from "../ui.js";
import { rove } from "../place.js";
import { markerSvg } from "../page-dates.js";

export const COLORS = ["var(--g-people)", "var(--g-answer_engines)", "var(--g-search_engines)", "var(--g-bots)", "var(--leads)"];
const DASHES = ["", "6 3", "2 3", "8 3 2 3", "1 2"];
export const BAND_NAMES = ["Top 3", "4 to 10", "11 to 20", "Past 20"];
// Darkest for the top 3: the band that matters most reads first.
const BAND_FILL = [100, 70, 45, 22].map((k) => `color-mix(in srgb, var(--g-search_engines) ${k}%, var(--surface))`);
const fmtPos = (v) => (v == null ? "-" : Number(v).toFixed(1));
const W = 560;

function axisDays(buckets, x, H, B) {
  const k = buckets.length;
  const gap = k <= 10 ? 1 : k <= 31 ? 7 : 3;
  return buckets.map((b, i) => ((k - 1 - i) % gap === 0 ? `<text x="${x(i).toFixed(1)}" y="${H - B + 16}" text-anchor="middle">${esc(short(b.last))}</text>` : "")).join("");
}

/* series: [{name, points: [position|null per bucket], marks?: [{day}]}]; buckets as reports.py. */
export function linesChart(buckets, series, { label = "Average position", marks = [] } = {}) {
  const pts = series.flatMap((s) => s.points || []).filter((p) => p != null);
  if (!buckets?.length || !pts.length) return null;
  const H = 210, L = 36, R = 10, T = 12, B = 26;
  const top = Math.max(1, Math.floor(Math.min(...pts))), bottom = Math.max(top + 1, Math.ceil(Math.max(...pts)));
  const k = buckets.length, slot = (W - L - R) / Math.max(1, k);
  const x = (i) => L + slot * (i + 0.5);
  const y = (v) => T + ((v - top) / (bottom - top)) * (H - T - B);
  const out = [];
  const step = Math.max(1, Math.ceil((bottom - top) / 4));
  for (let v = top; v <= bottom; v += step) out.push(`<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text x="${L - 6}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${v}</text>`);
  out.push(axisDays(buckets, x, H, B));
  series.forEach((s, si) => {
    const color = COLORS[si % COLORS.length], dash = DASHES[si % DASHES.length];
    const p = s.points || [];
    for (let i = 1; i < k; i++) {
      if (p[i] == null || p[i - 1] == null) continue;
      const prov = buckets[i].provisional || buckets[i - 1].provisional;
      const d = prov ? "4 4" : dash;
      out.push(`<line x1="${x(i - 1).toFixed(1)}" y1="${y(p[i - 1]).toFixed(1)}" x2="${x(i).toFixed(1)}" y2="${y(p[i]).toFixed(1)}" stroke="${color}" stroke-width="2" stroke-linecap="round"${d ? ` stroke-dasharray="${d}"` : ""}/>`);
    }
    p.forEach((v, i) => {
      if (v == null) return;
      const lone = (i === 0 || p[i - 1] == null) && (i === k - 1 || p[i + 1] == null);
      if (buckets[i].provisional) out.push(`<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="3.5" fill="var(--surface)" stroke="${color}" stroke-width="2"/>`);
      else if (lone) out.push(`<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="3" fill="${color}"/>`);
    });
  });
  out.push(markerSvg(marks, buckets, x, T, H - B));
  buckets.forEach((b, i) => out.push(`<rect class="hit" data-i="${i}" x="${(L + slot * i).toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${H - T - B}" fill="transparent"/>`));
  const el = h("div", { class: "chart se-poschart" });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`${label}: ${series.map((s) => s.name).join(", ")}; 1 is the top`)}">${out.join("")}</svg>`;
  const hits = el.querySelectorAll(".hit");
  hits.forEach((hit) => {
    const i = Number(hit.dataset.i), b = buckets[i];
    const show = (cx, cy) => tip(cx, cy, `${b.first === b.last ? short(b.first) : `${short(b.first)} to ${short(b.last)}`}${b.provisional ? " (provisional)" : ""}`,
      series.map((s, si) => ({ color: COLORS[si % COLORS.length], value: fmtPos(s.points?.[i]), label: s.name })));
    hit.addEventListener("pointermove", (ev) => show(ev.clientX, ev.clientY));
    hit.addEventListener("pointerleave", untip);
    hit.addEventListener("focus", () => { const r = hit.getBoundingClientRect(); show(r.left + r.width / 2, r.top + 30); });
    hit.addEventListener("blur", untip);
  });
  rove(hits);
  return h("div", { class: "se-lines" }, el, legendOf(series));
}

/* The key under a lines chart: each line's colour and dash, and its name. */
export function legendOf(series) {
  return h("ul", { class: "se-legend" }, series.map((s, si) => {
    const sw = h("span", { class: "se-sw", "aria-hidden": "true" });
    sw.innerHTML = `<svg viewBox="0 0 24 8" width="24" height="8"><line x1="1" y1="4" x2="23" y2="4" stroke="${COLORS[si % COLORS.length]}" stroke-width="2.4"${DASHES[si % DASHES.length] ? ` stroke-dasharray="${DASHES[si % DASHES.length]}"` : ""}/></svg>`;
    return h("li", null, sw, h("span", null, s.name));
  }));
}

/* bands: [[top3, to10, to20, past] per bucket]. */
export function bandChart(buckets, bands, { label = "Searches by position" } = {}) {
  if (!buckets?.length || !bands?.length || !bands.some((b) => b.some((v) => v))) return null;
  const H = 220, L = 44, R = 10, T = 12, B = 26;
  const totals = bands.map((b) => b.reduce((a, v) => a + v, 0));
  const max = Math.max(1, ...totals);
  const k = buckets.length, slot = (W - L - R) / Math.max(1, k);
  const x = (i) => L + slot * (i + 0.5);
  const y = (v) => T + (1 - v / max) * (H - T - B);
  const out = [];
  for (const v of [0, Math.round(max / 2), max]) out.push(`<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text x="${L - 6}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${esc(n(v))}</text>`);
  out.push(axisDays(buckets, x, H, B));
  // Bottom up: the top 3 on the floor, so its rise or fall is read against a straight line.
  const base = bands.map(() => 0);
  BAND_NAMES.forEach((_, j) => {
    const tops = bands.map((b, i) => base[i] + (b[j] || 0));
    const edge = (vals) => vals.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`);
    const shape = k === 1
      ? `<rect x="${(x(0) - slot * 0.35).toFixed(1)}" y="${y(tops[0]).toFixed(1)}" width="${(slot * 0.7).toFixed(1)}" height="${(y(base[0]) - y(tops[0])).toFixed(1)}" fill="${BAND_FILL[j]}"/>`
      : `<polygon points="${[...edge(tops), ...edge(base).reverse()].join(" ")}" fill="${BAND_FILL[j]}" stroke="var(--surface)" stroke-width="0.6"/>`;
    out.push(shape);
    tops.forEach((v, i) => { base[i] = v; });
  });
  buckets.forEach((b, i) => { if (b.provisional) out.push(`<rect x="${(L + slot * i).toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${H - T - B}" fill="url(#se-hatch)" opacity="0.5"/>`); });
  buckets.forEach((b, i) => out.push(`<rect class="hit" data-i="${i}" x="${(L + slot * i).toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${H - T - B}" fill="transparent"/>`));
  const el = h("div", { class: "chart se-bands" });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}"><defs><pattern id="se-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="var(--hatch)" stroke-width="2"/></pattern></defs>${out.join("")}</svg>`;
  const hits = el.querySelectorAll(".hit");
  hits.forEach((hit) => {
    const i = Number(hit.dataset.i), b = buckets[i];
    const show = (cx, cy) => tip(cx, cy, `${b.first === b.last ? short(b.first) : `${short(b.first)} to ${short(b.last)}`}${b.provisional ? " (provisional)" : ""}`,
      [...BAND_NAMES.map((name, j) => ({ color: BAND_FILL[j], value: n(bands[i][j]), label: name })).reverse(), { value: n(totals[i]), label: "Searches in all" }]);
    hit.addEventListener("pointermove", (ev) => show(ev.clientX, ev.clientY));
    hit.addEventListener("pointerleave", untip);
    hit.addEventListener("focus", () => { const r = hit.getBoundingClientRect(); show(r.left + r.width / 2, r.top + 30); });
    hit.addEventListener("blur", untip);
  });
  rove(hits);
  const key = h("ul", { class: "se-legend" }, BAND_NAMES.map((name, j) => h("li", null, h("span", { class: "se-box", style: { background: BAND_FILL[j] }, "aria-hidden": "true" }), h("span", null, name))).reverse());
  return h("div", { class: "se-lines" }, el, key);
}
