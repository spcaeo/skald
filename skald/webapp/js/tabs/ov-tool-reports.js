// A tool's own page, its tables (SKALD-111, ov-tool-page.js): the totals, then each report the
// tool gave as the dashboard's standard grid (search, filters, columns, CSV, pages of
// PAGE_SIZE rows), in the tool's own order until a header is clicked. The grid's box scrolls
// inside itself, at most a window high, so its header row and its first column stay in view
// down and sideways (css/tools-page.css). Under each grid: the total the tool gave, never
// worked out from the rows shown. A report of addresses (Clarity's Pages) keeps the rows
// from other addresses apart (yourtools/tool_page.py OTHER HOSTS): a closed group under it.
//
// Every figure is the tool's, as GET integrations/yourtools/tool gives it; nothing here adds
// up anything but a row's share of the total the tool gave.

import { h, n } from "../ui.js";
import { grid } from "../grid.js";
import { writeKeys, HASH } from "../tablestate.js";
import { said, change } from "./ov-tools.js";

// The tables first people ask about, then the rest in the tool's own order.
export const ORDER = ["pages", "channels", "sources", "landing", "devices", "countries", "events"];
export const PAGE_SIZE = 50;
const TOTALS_SHOWN = 6;                 // the tool's totals named under a grid

const DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/* "Sat 20 Dec" for a UTC day. */
export function dayWords(iso) {
  const d = new Date(`${iso}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? String(iso) : `${DAY_NAMES[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
}

const totalsOf = (rep) => (rep?.figures || []).filter((f) => f.dim == null);
/* A Clarity figure's kind: the block it came from ("DeadClickCount.subTotal": DeadClickCount). */
export const kindOf = (name) => (String(name).includes(".") ? String(name).split(".")[0] : "");
/* A label without its kind's words ("Dead clicks: sessions count" in Dead clicks: "sessions count"). */
const bare = (label, kind) => { const i = String(label).indexOf(": "); return kind && i > 0 ? String(label).slice(i + 2) : label; };
const groupName = (label, name) => { const i = String(label).indexOf(": "); return i > 0 ? String(label).slice(0, i) : kindOf(name) === "Traffic" ? "Traffic" : kindOf(name) || "Figures"; };

/* A report's rows [{dim, rank, figs}] in the tool's own order, and its metrics. */
export function rowsOf(rep) {
  const rows = new Map(), metrics = [];
  for (const f of rep.figures || []) {
    if (!metrics.some((x) => x.name === f.name)) metrics.push({ name: f.name, label: f.label, unit: f.unit });
    if (f.dim == null) continue;
    if (!rows.has(f.dim)) rows.set(f.dim, { dim: f.dim, rank: f.rank ?? rows.size, figs: {} });
    rows.get(f.dim).figs[f.name] = f;
  }
  return { metrics, rows: [...rows.values()].sort((a, b) => a.rank - b.rank) };
}

/* The metrics in their kinds, in order: [{kind, name, metrics}] ("Traffic", "Dead clicks"...). */
export function kinds(metrics) {
  const out = [];
  for (const m of metrics) {
    const name = groupName(m.label, m.name);
    let k = out.find((x) => x.name === name);
    if (!k) out.push((k = { kind: kindOf(m.name), name, metrics: [] }));
    k.metrics.push(m);
  }
  return out;
}

const isAddress = (v) => /^(https?:\/\/|\/)/i.test(String(v || ""));
const hostOf = (a) => (String(a).match(/^[a-z][a-z0-9+.-]*:\/\/([^/?#]*)/i) || [])[1] || "";
const own = (a, hosts) => { const x = hostOf(a).toLowerCase().replace(/:\d+$/, ""); return !x || hosts.has(x); };
/* A site's own address as its path ("/pricing/"); another address in full. */
export const shownAddress = (a, hosts) => (own(a, hosts) ? String(a).replace(/^[a-z][a-z0-9+.-]*:\/\/[^/?#]*/i, "") || "/" : String(a));

const share = (v, total) => (v == null || !total ? null : v / total);
const pct = (x) => (x == null ? "" : `${(x * 100).toFixed(x < 0.1 ? 1 : 0)}%`);

/* The Totals section: against the days before when the tool gave them (Google Analytics),
   else each kind's figures in a small card of its own (Clarity's 37). */
export function totalsSection(t) {
  const now = totalsOf(t.reports?.totals);
  if (!now.length) return null;
  const head = (extra) => h("div", { class: "card-h" }, h("h2", null, "Totals", extra ? h("span", { class: "ytp-h-n" }, ` ${extra}`) : null));
  const prev = t.reports?.previous;
  if (prev) {
    const before = Object.fromEntries(totalsOf(prev).map((f) => [f.name, f]));
    const span = (r) => (r?.start ? `${r.start} to ${r.end}` : "");
    return h("section", { class: "s ytp-sec", id: "ytp-totals", "data-report": "totals" }, head(),
      h("div", { class: "scroll ytp-short" }, h("table", { class: "yt-tbl ytp-tbl" },
        h("thead", null, h("tr", null, h("th", { scope: "col" }, "Figure"), h("th", { scope: "col", class: "num" }, span(t.reports.totals) || "Its own days"),
          h("th", { scope: "col", class: "num" }, span(prev) || "The days before"), h("th", { scope: "col", class: "num" }, "Change"))),
        h("tbody", null, now.map((f) => {
          const was = before[f.name]?.value ?? null;
          const c = change(f.value, was, f.unit);
          return h("tr", null, h("th", { scope: "row" }, f.label), h("td", { class: "num" }, said(f.value, f.unit)),
            h("td", { class: "num" }, said(was, f.unit)), h("td", { class: `num yt-chg ${c ? c.dir : ""}` }, c ? c.text : "-"));
        })))));
  }
  const groups = kinds(now.map((f) => ({ name: f.name, label: f.label, unit: f.unit })));
  const by = Object.fromEntries(now.map((f) => [f.name, f]));
  return h("section", { class: "s ytp-sec", id: "ytp-totals", "data-report": "totals" },
    head(`${now.length} figures${t.day ? ` for ${dayWords(t.day)}` : ""}, by kind`),
    h("div", { class: "ytp-kinds" }, groups.map((g) => h("div", { class: "ytp-kind" }, h("h3", null, g.name),
      h("dl", null, g.metrics.flatMap((m) => [h("dt", null, bare(m.label, g.kind)), h("dd", null, said(by[m.name].value, m.unit))]))))),
    h("p", { class: "note" }, `Every total ${t.name} gave for these days, in its own words. Skald adds none of them up.`));
}

/* The grid's columns: the row, each metric, its share of the tool's first total. */
function columns(key, title, metrics, totals, t, hosts, addresses, main) {
  const first = metrics[0];
  const cols = [{ key: "dim", label: addresses ? "Address" : title, url: addresses || undefined,
    fmt: (v) => (addresses ? h("span", { title: v }, shownAddress(v, hosts)) : v), csv: (r) => r.dim, sort: (r) => r.dim }];
  for (const m of metrics) {
    cols.push({ key: m.name, label: m.label, num: true, hide: main ? !main.has(m.name) : false,
      fmt: (v, r) => said(r.figs[m.name]?.value ?? null, m.unit), csv: (r) => r.figs[m.name]?.value ?? "",
      sort: (r) => r.figs[m.name]?.value ?? null });
  }
  if (totals[first.name]) {
    cols.push({ key: "_share", label: "Share", num: true, title: `Each row's ${String(first.label).toLowerCase()} out of the total ${t.name} gave`,
      fmt: (v, r) => pct(share(r.figs[first.name]?.value ?? null, totals[first.name])),
      csv: (r) => share(r.figs[first.name]?.value ?? null, totals[first.name]) ?? "", sort: (r) => r.figs[first.name]?.value ?? null });
  }
  return cols;
}

/* "Total, as <tool> gave it": the totals of the columns shown, the first TOTALS_SHOWN. */
function totalLine(t, metrics, totals, hidden) {
  const shown = metrics.filter((m) => !hidden.has(m.name) && totals[m.name] !== undefined);
  if (!shown.length) return null;
  return h("div", { class: "ytp-total" }, h("b", null, `Total, as ${t.name} gave it:`),
    ...shown.slice(0, TOTALS_SHOWN).flatMap((m, i, all) => [" ", h("span", null, h("small", null, m.label), " ", said(totals[m.name], m.unit), i < all.length - 1 ? ";" : "")]),
    shown.length > TOTALS_SHOWN ? h("span", { class: "ytp-more" }, ` (+ ${shown.length - TOTALS_SHOWN} more in Totals)`) : null);
}

/* The figure chips of a wide report: Main figures, each kind, All. The grid's own hidden
   columns (<ns>_hide) are set by a chip; Columns still picks single ones. */
function chips(groups, metrics, main, ns, redraw) {
  const keys = metrics.map((m) => m.name);
  const hiddenNow = () => {
    const kept = HASH.read();
    if (!kept.has(`${ns}_hide`)) return keys.filter((k) => !main.has(k));
    const v = kept.get(`${ns}_hide`);
    return v === "-" ? [] : v.split(",").filter((k) => keys.includes(k));
  };
  const options = [["main", "Main figures", keys.filter((k) => !main.has(k))],
    ...groups.map((g) => [g.name, g.name, keys.filter((k) => !g.metrics.some((m) => m.name === k) && k !== keys[0])]),
    ["all", `All ${keys.length}`, []]];
  const same = (a, b) => a.length === b.length && a.every((k) => b.includes(k));
  const box = h("div", { class: "ytp-presets", role: "group", "aria-label": "Figures shown" }, h("span", { class: "ytp-pl" }, "Show:"));
  const draw = () => {
    const now = hiddenNow();
    box.replaceChildren(box.firstChild, ...options.map(([id, words, hide]) => h("button", { type: "button", class: "ytp-chip", "data-chip": id, "aria-pressed": String(same(now, hide)),
      onclick: () => { writeKeys({ [`${ns}_hide`]: id === "main" ? "" : hide.join(",") || "-" }); draw(); redraw(); } }, words)));
  };
  draw();
  return box;
}

/* One report as a grid, with its total, its chips when it is wide, and its note. */
export function reportSection(key, rep, t, hosts, { main = null } = {}) {
  const { metrics, rows: every } = rowsOf(rep);
  if (!every.length) return null;
  const title = rep.title || key;
  const ns = `yt${key.replace(/[^a-z0-9]/g, "").slice(0, 8)}`;
  const otherSet = new Set(rep.other_dims || []);
  const rows = every.filter((r) => !otherSet.has(r.dim));
  const others = every.filter((r) => otherSet.has(r.dim));
  const addresses = every.some((r) => isAddress(r.dim)) && every.filter((r) => isAddress(r.dim)).length >= every.length / 2;
  const totals = Object.fromEntries(totalsOf(rep).map((f) => [f.name, f.value]));
  const wide = metrics.length > 8 && main && main.size;
  const cols = columns(key, title, metrics, totals, t, hosts, addresses, wide ? main : null);
  const make = (list, nsx, caption) => grid({ ns: nsx, caption, file: `${t.id}-${key}${nsx === ns ? "" : "-other"}.csv`, columns: cols, rows: list,
    rowId: (r) => r.dim, rowDrill: false, pageSize: PAGE_SIZE, placeholder: addresses ? "Search by address" : `Search ${title.toLowerCase()}` });
  const slot = h("div", { class: "ytp-grid" });
  const foot = h("div", { class: "ytp-foot" });
  const hiddenSet = () => {
    const v = HASH.read().get(`${ns}_hide`);
    if (v == null) return new Set(cols.filter((c) => c.hide).map((c) => c.key));
    return new Set(v === "-" ? [] : v.split(","));
  };
  let g = null;
  const draw = () => {
    g?.destroy?.();
    g = make(rows, ns, title);
    slot.replaceChildren(g);
    foot.replaceChildren(...[totalLine(t, metrics, totals, hiddenSet())].filter(Boolean));
  };
  draw();
  const group = wide ? chips(kinds(metrics), metrics, main, ns, draw) : null;
  const note = `${rows.length === every.length ? `Every row ${t.name} gave` : `The site's own ${n(rows.length)} rows`}, in the order ${t.name} gave them until you sort${Object.keys(totals).length ? `; the total is the one ${t.name} gave, so the rows may add up to less` : ""}.`;
  const flags = rep.flags || [];
  const other = others.length ? otherGroup(others, rep.other, t, () => make(others, `${ns}o`, `${title} from other addresses`)) : null;
  return h("section", { class: "s ytp-sec", id: `ytp-${key}`, "data-report": key },
    h("div", { class: "card-h" }, h("h2", null, title, h("span", { class: "ytp-h-n" }, ` ${n(rows.length)} rows`))),
    group, slot, foot,
    h("p", { class: "note" }, note, flags.length ? ` As ${t.name} said: ${flags.join("; ")}.` : ""),
    other);
}

/* The rows from other addresses, folded: how many, their sessions, their hosts; the grid drawn
   when it is opened. */
function otherGroup(rows, info = {}, t, make) {
  const sessions = info.sessions == null ? "" : `, ${n(info.sessions)} session${info.sessions === 1 ? "" : "s"}`;
  const hosts = (info.hosts || []).join(", ") + (info.more_hosts ? `, and ${info.more_hosts} more` : "");
  const body = h("div", { class: "ytp-grid" });
  const box = h("details", { class: "ytp-other" },
    h("summary", null, h("b", null, "From other addresses, not this site: "), `${n(rows.length)} address${rows.length === 1 ? "" : "es"}${sessions}`,
      hosts ? h("small", null, ` (${hosts})`) : null),
    h("p", { class: "note" }, `${t.name} recorded these on addresses other than ${t.site || "this site"}: wherever the same ${t.name} project is loaded, such as a developer's computer (localhost), a local network, a preview build, or another part of the site on an address of its own (an app, for example). Skald does not count those addresses as this site, so they are kept apart here. ${t.name}'s own totals still include them: it gives no split by address, so Skald takes nothing off.`),
    body);
  box.addEventListener("toggle", () => { if (box.open && !body.firstChild) body.append(make()); });
  return box;
}

/* The tool's note on the card and the page: its totals include other addresses. */
export function otherLine(t) {
  const o = t.reports?.pages?.other;
  if (!o || !o.rows) return null;
  const hosts = (o.hosts || []).slice(0, 3).join(", ") + ((o.hosts || []).length > 3 || o.more_hosts ? ", …" : "");
  const what = o.sessions ? `${n(o.sessions)} session${o.sessions === 1 ? "" : "s"}` : `${n(o.rows)} row${o.rows === 1 ? "" : "s"}`;
  return `${t.name}'s figures include ${what} on other addresses (${hosts}): ${t.name} counts the whole project and gives no split by address, so Skald takes nothing off its totals.`;
}
