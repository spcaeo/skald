// Microsoft Clarity for one page, in the page drawer (Traffic › Pages, dd=landing:<path> or
// path:<path>; SKALD-71): Clarity's own figures for the page, one row per day Skald asked
// (each day the 24 hours before it asked, UTC), and links to the project's heatmaps,
// recordings and dashboard in Clarity. The heatmap itself stays in Clarity: its API gives
// none.
//
// From GET integrations/yourtools/page?tool=clarity&path=&days= (yourtools/clarity_page.py:
// the stored answers' figures, rechecked by recount.py and audit_clarity_pages.py). Every
// figure is Clarity's, labelled so, never added to Skald's. A day not asked has no figures
// (never 0). More than ROWS rows: the first ROWS show and the table scrolls, its header on top. Not connected (or no accounts, or the demo): the section is not drawn at all.
// SKALD-111: each address has copy and open (urlactions.js); only the site's own rows are
// the page's (the server leaves out the same path on localhost, a LAN address or a preview
// build, and says how many: one note).

import { h, short } from "../ui.js";
import { call } from "./ipmanager.js";
import { DEMO } from "../demo.js";
import { said } from "./ov-tools.js";
import { withUrl } from "../urlactions.js";
import { waitBox } from "../ui/loader.js";

export const PAGE_PATH = "integrations/yourtools/page";
const DAYS = 14;
const SETTINGS = "#settings/site/leads?tool=clarity";
export const ROWS = 15;          // rows shown before the table scrolls (its header stays on top)

/* A long table shows exactly ROWS rows and scrolls for the rest: its height measured once it is
   drawn (the CSS's max-height is the fallback before then, or where nothing is measured). */
function fitRows(box) {
  requestAnimationFrame(() => {
    const rows = box.querySelectorAll("tbody tr");
    const last = rows[ROWS - 1];
    if (!last || !last.offsetHeight) return;
    box.style.maxHeight = `${last.offsetTop + last.offsetHeight + 2}px`;
  });
}

/* An address without its scheme and host ("/pricing/?utm_source=news"); the whole one on hover. */
export const local = (a) => String(a).replace(/^[a-z][a-z0-9+.-]*:\/\/[^/?#]*/i, "") || "/";
const hostOf = (a) => (String(a).match(/^[a-z][a-z0-9+.-]*:\/\/([^/?#]*)/i) || [])[1] || "";
/* SKALD-109: the short address, with its host kept when it is not the page's own
   (Clarity also lists a developer's http://localhost:3012/, which must not read as "/"). */
/* The site's own host: the site's name (or www. before it) when a row carries it, else the
   host most of Clarity's rows carry. */
export function ownHost(days, site = "") {
  const n = new Map();
  for (const d of days) for (const r of d.rows || []) { const k = hostOf(r.address); if (k) n.set(k, (n.get(k) || 0) + 1); }
  const bare = String(site).replace(/^www\./, "");
  const named = bare ? [...n.keys()].find((k) => k.replace(/^www\./, "") === bare) : null;
  return named || [...n.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] || "";
}
export const shown = (a, own) => (own && hostOf(a) && hostOf(a) !== own ? `${hostOf(a)}${local(a)}` : local(a));

/* The figure names of every row, in the order Clarity gave them first. */
export function columns(days) {
  const out = [];
  for (const d of days) for (const r of d.rows || []) for (const f of r.figures) {
    if (!out.some((c) => c.name === f.name)) out.push({ name: f.name, label: f.label });
  }
  return out;
}

/* One table row per day and address; a day not asked, or without the page, says so. */
export function dayRows(days, cols, multi, own = "") {
  const span = cols.length + (multi ? 1 : 0);
  const rows = [];
  for (const d of days) {
    const head = () => h("th", { scope: "row" }, short(d.day));
    if (!d.asked) { rows.push(h("tr", { class: "yt-gap" }, head(), h("td", { colspan: span, class: "muted" }, "Not asked that day: no figures, never 0"))); continue; }
    if (d.not_listed) {
      rows.push(h("tr", { class: "yt-gap" }, head(), h("td", { colspan: span, class: "muted" },
        d.top_rows ? "Not in Clarity's list that day: the list was cut at 1,000 pages, so it may be past the cut" : "Not in Clarity's list that day")));
      continue;
    }
    for (const r of d.rows) {
      const by = Object.fromEntries(r.figures.map((f) => [f.name, f.value]));
      rows.push(h("tr", null, head(), multi ? h("td", { class: "yt-dim", title: r.address }, withUrl(shown(r.address, own), r.address)) : null,
        ...cols.map((c) => h("td", { class: "num" }, c.name in by ? said(by[c.name]) : "-"))));
    }
  }
  return rows;
}

function links(got) {
  const l = got.links || {};
  if (!l.heatmaps) {
    return h("p", { class: "note" }, "Heatmaps and recordings are in Clarity. Add the project's ID to the Clarity connection to link to them from here: ",
      h("a", { href: SETTINGS }, "Settings › Leads & tools"), ".");
  }
  const a = (href, text) => h("a", { class: "btn", href, target: "_blank", rel: "noopener noreferrer" }, text);
  return h("div", { class: "dd-clarity-links" },
    h("p", null, a(l.heatmaps, "Open heatmaps in Clarity"), " ", a(l.recordings, "Recordings"), " ", a(l.dashboard, "Clarity dashboard")),
    h("p", { class: "note" }, `Clarity has no link to one page's heatmap: on its heatmaps page, pick ${got.address || got.path}.`));
}

/* SKALD-111: the same path on other addresses, left out: one note, or null. */
export function leftOut(got, site) {
  const o = got.left_out;
  if (!o || !o.rows) return null;
  return h("p", { class: "note dd-clarity-other" }, `${o.rows} row${o.rows === 1 ? "" : "s"} from other addresses (${(o.hosts || []).join(", ")}) left out: Clarity recorded ${o.rows === 1 ? "it" : "them"} on addresses other than ${site || "this site"}.`);
}

/* The section, drawn when its answer comes; null in the demo or without a path. */
export function pageClarity(m, path) {
  if (DEMO.on || !path || !path.startsWith("/")) return null;
  const box = h("section", { class: "s dd-clarity" }, h("h3", null, "Microsoft Clarity"), waitBox("Loading Clarity's figures…"));
  call(`${PAGE_PATH}?tool=clarity&path=${encodeURIComponent(path)}&days=${DAYS}`).then((got) => {
    if (!got || !got.ok || !got.connected) { box.remove(); return; }
    const head = [h("h3", null, "Microsoft Clarity"), h("p", { class: "sub" }, `${got.counted_from}. Clarity's own figures for this page, from its script in visitors' browsers; each day is the 24 hours before Skald asked (UTC). Never added to Skald's figures.`)];
    if (got.withheld) { box.replaceChildren(...head, h("p", { class: "msg err" }, got.withheld)); return; }
    const days = got.days || [];
    const cols = columns(days);
    const multi = days.some((d) => (d.rows || []).length > 1 || (d.rows || []).some((r) => !String(r.address).endsWith(got.address)));
    const trs = cols.length ? dayRows(days, cols, multi, ownHost(days, m.site)) : [];
    const long = trs.length > ROWS;
    const box2 = h("div", { class: `scroll dd-clarity-scroll${long ? " long" : ""}` }, h("table", { class: "yt-tbl dd-clarity-days" },
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Day"), multi ? h("th", { scope: "col" }, "Address") : null,
        ...cols.map((c) => h("th", { scope: "col", class: "num" }, c.label)))),
      h("tbody", null, ...trs)));
    const body = cols.length
      ? [box2, long ? h("p", { class: "note dd-clarity-more" }, `${trs.length} rows: the first ${ROWS} show; scroll the table for the rest. The column names stay on top.`) : null]
      : [h("p", { class: "empty" }, days.some((d) => d.asked) ? "Clarity listed this page on none of these days." : "Clarity has not answered yet: Skald asks once a day.")];
    box.replaceChildren(...[...head,
      got.on ? null : h("p", { class: "note" }, "Clarity is paused for this site: these are the days kept before."),
      got.address && got.address !== got.path ? h("p", { class: "note" }, `Clarity lists this page as ${got.address}.`) : null,
      leftOut(got, m.site),
      ...body, links(got)].filter(Boolean));
    if (long) fitRows(box2);
  }).catch(() => box.remove());
  return box;
}
