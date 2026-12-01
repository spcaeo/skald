// A page's own dates in words (SKALD-64): published and last updated, where each
// came from, and every modified date Skald kept (page_index.json and the page story,
// lifecycle.py / page_dates.py). Shared by Page story, the Search drawers and the
// landing-page drawer, so each says the same thing the same way.
//
// A value is a date ("2024-11-05"), a UTC time ("2026-11-26T05:42:14Z", shown in the
// chosen zone) or a time the page gave without a zone (shown as written).

import { h, short, long } from "./ui.js";
import { stamp } from "./tz.js";
import { pageKey } from "./page-figs.js";

const FROM = { jsonld: "the page's structured data", meta: "the page's meta tags", time: "the page's date tag", sitemap: "your sitemap" };
export const fromWords = (src) => FROM[src] || src || "";

/* "26 Nov 05:42 EST" / "5 Nov 2024" / "26 Nov 2026, 05:42 (as the page wrote it)". */
export function whenWords(at, fmt = long) {
  const v = String(at || "");
  if (!v) return "";
  if (v.endsWith("Z")) return stamp(v);
  if (v.length > 10) return `${fmt(v.slice(0, 10))}, ${v.slice(11, 16)} (as the page wrote it)`;
  return fmt(v);
}

/* The page_index row of a path (every spelling of it), or null. */
export function rowFor(m, path) {
  const k = pageKey(path || "");
  return (m?.x?.page_index?.pages || []).find((p) => pageKey(p.path) === k) || null;
}

/* "Published 5 Nov 2024 · Last updated 26 Nov 05:42 EST", with where each came from, or "". */
export function datesLine(p, fmt = short) {
  if (!p) return "";
  const parts = [];
  if (p.published) {
    parts.push(p.date_source === "page" ? `Published ${p.published_at ? whenWords(p.published_at, fmt) : fmt(p.published)} (from ${fromWords(p.published_from)})`
      : p.date_source === "website" ? `Published ${fmt(p.published)} (from the website's page list)`
      : `First seen ${fmt(p.published)} (no publish date known)`);
  }
  if (p.updated) {
    parts.push(p.updated_source === "page" ? `Last updated ${p.updated_at ? whenWords(p.updated_at, fmt) : fmt(p.updated)} (from the page)`
      : p.updated_source === "sitemap" ? `Last changed ${fmt(p.updated)} (from your sitemap)` : `Last updated ${fmt(p.updated)}`);
  }
  return parts.join(" · ");
}

/* Each update day to mark on a chart: [{day, at, sources, others?}], oldest first. The page's
   own and the sitemap's (p.changes) when Skald reads the page; else the marks its sitemap
   dates make (p.lastmod_marks). Neither has the first sitemap date Skald saw (where the
   page's history starts) or a day the sitemap re-dated many pages at once (SKALD-82). */
export function updateMarks(p) {
  if (!p) return [];
  if (Array.isArray(p.changes) && p.changes.length) return p.changes;
  return Array.isArray(p.lastmod_marks) ? p.lastmod_marks : [];
}

/* A mark only the sitemap gives: a lighter mark, "the sitemap says it changed". */
export const sitemapOnly = (c) => c.sources.length === 1 && c.sources[0] === "sitemap";

export const markWords = (c) => (sitemapOnly(c)
  ? `Your sitemap says it changed ${whenWords(c.at)} (sitemap only${c.others ? `; ${c.others} other page${c.others === 1 ? "" : "s"} the same day` : ""})`
  : `Updated ${whenWords(c.at)} (from ${c.sources.map(fromWords).join(" and ")})`);

/* The re-dated days between first and last (the model's page_index meta.redates, SKALD-82; its
   callers ask for page_index first, as for rowFor) in one line, or "":
   up to three by name ("on 9 Nov (232 of 368 pages) and 25 Nov (216 of 368 pages)"), more as a
   count with the biggest ("on 13 days, the most 232 of 368 pages on 9 Nov"). */
export function redateWords(m, first, last, fmt = short) {
  const days = (m?.x?.page_index?.meta?.redates || []).filter((r) => (!first || r.day >= first) && (!last || r.day <= last));
  if (!days.length) return "";
  let when;
  if (days.length <= 3) {
    const each = days.map((r) => `${fmt(r.day)} (${r.pages} of ${r.dated} pages)`);
    when = each.length > 1 ? `${each.slice(0, -1).join(", ")} and ${each[each.length - 1]}` : each[0];
  } else {
    const top = days.reduce((a, r) => (r.pages > a.pages ? r : a));
    when = `${days.length} days, the most ${top.pages} of ${top.dated} pages on ${fmt(top.day)}`;
  }
  return `Your sitemap re-dated many pages at once on ${when}: not marked as page updates.`;
}

/* The last read of the page, when it could not read the dates: a short line, else "". */
export function checkWords(p) {
  const c = p?.check;
  if (!c || ["dated", "not_given", "not_html"].includes(c.outcome)) {
    return c?.outcome === "not_given" ? `The page gives no published or updated date (read ${stamp(c.at)}).` : "";
  }
  if (c.outcome === "redirected") return `Skald could not read the page's own dates on ${stamp(c.at)}: it redirects to another site. It looks again in a month, or when your sitemap says the page changed.`;
  const why = c.outcome === "blocked" ? "a bot check stopped Skald's request" : c.error || "it did not answer";
  return `Skald could not read the page's own dates on ${stamp(c.at)}: ${why}. It tries again within a day; until then the other dates Skald has are shown.`;
}

/* SVG for update markers on a chart drawn with x(i) over `days` (each {day} or a bucket
   {first, last}): a dashed line and a dot per marked slot, a <title> for the hover. With
   `diamond` (SKALD-77, the page drawer's Google chart) the handle is a ◆ above the plot,
   as Cross-check's markers, so it never reads as a data point of 0. */
export function markerSvg(marks, slots, x, top, bottom, color = "var(--ink-3)", { diamond = false } = {}) {
  if (!marks.length || !slots.length) return "";
  const slotOf = (day) => slots.findIndex((s) => (s.first ? day >= s.first && day <= s.last : s.day === day));
  const at = new Map();
  for (const c of marks) {
    const i = slotOf(c.day);
    if (i >= 0) at.set(i, [...(at.get(i) || []), c]);
  }
  const esc = (t) => String(t).replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
  return [...at].map(([i, list]) => {
    const cx = x(i).toFixed(1);
    // Only the sitemap says so: a lighter mark (SKALD-82). The page drawer's Google chart
    // draws its handle as a ◆ above the plot (SKALD-77), never a dot on the zero line.
    const light = list.every(sitemapOnly);
    return `<g class="upd-mark${light ? " upd-light" : ""}"${light ? ' opacity="0.55"' : ""}><title>${esc(list.map(markWords).join("\n"))}</title>`
      + `<line x1="${cx}" x2="${cx}" y1="${top}" y2="${bottom}" stroke="${color}" stroke-width="1" stroke-dasharray="${light ? "1 4" : "2 3"}"/>`
      + (diamond ? `<path d="M${cx},${top - 12}l5,5-5,5-5-5z" fill="${color}"/>`
        : `<circle cx="${cx}" cy="${bottom}" r="${light ? 3 : 4.5}" fill="var(--surface)" stroke="${color}" stroke-width="${light ? 1.2 : 1.6}"/>`) + "</g>";
  }).join("");
}

// ---- titles (SKALD-70) ---------------------------------------------------------------
// Each page's title from page_index.json (the website's page list's, else the one Skald read
// from the page with Page dates on). The Pages tables draw it under the path, so their search
// finds a page by its title too.
let TITLES = new Map();

/* The titles of a page index (Traffic › Pages sets them as it draws). */
export function setTitles(index) {
  TITLES = new Map((index?.pages || []).filter((p) => p.title).map((p) => [pageKey(p.path), p.title]));
}
export const titleOf = (path) => TITLES.get(pageKey(path || "")) || null;
export const hasTitles = () => TITLES.size > 0;

/* A page cell with its title under the path, when one is known; else the cell as given. The
   title is drawn from data-title (css: .pg-titled::after), so a cell's words stay its path: the
   column filters, their saved values and the CSV read the path alone. The search finds the
   title through the column's `find` (titleFind). */
export function titled(path, cell = path) {
  const t = titleOf(path);
  if (!t) return cell;
  return h("span", { class: "pg-titled", "data-title": t, title: t }, cell instanceof Node ? cell : h("span", null, String(cell)));
}

/* For a page column's `find`: the extra words the table search reads (the title). */
export const titleFind = (path) => titleOf(path) || "";

/* The search box's hint on the Pages tables. */
export const searchHint = () => (hasTitles() ? "Search by path, address or title" : "Search by path or address");
