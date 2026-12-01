// Traffic > Search's drawers, drilled both ways (SKALD-73): a page, its searches, one
// search, the pages Google showed for it, and back. Each step is its own entry in the
// history (sq=<kind>.google:<key>, counted in state.steps, so Back walks the steps and
// closing leaves them all; js/overlays.js). The same page parts are drawn in Traffic ›
// Pages' page drawer (tabs/page-search.js), so one page tells one story wherever it opens.
//
// From GET api/page-search?path=&per= and api/search-query?q=&per= (search/page_panel.py,
// search/drill.py): sums of Search Console's stored rows, never Skald's own count. The
// likely-automated mark (SKALD-75, search/automated.py) is drawn wherever a search is.

import { h, n, short } from "../ui.js";
import * as S from "../state.js";
import { table } from "../table.js";
import { pill } from "../ui/pill.js";
import { help } from "../ui/help.js";
import { withUrl, copyIf } from "../urlactions.js";
import { encode } from "../drill.js";
import { linesChart } from "./tr-search-lines.js";

const pct = (v) => (v == null ? "-" : v === 0 ? "0%" : v < 0.0001 ? "<0.01%" : `${(v * 100).toFixed(v < 0.01 ? 2 : v < 0.1 ? 1 : 0)}%`);
const pos = (v) => (v == null ? "-" : Number(v).toFixed(1));
const plural = (k, one, many = `${one}s`) => `${n(k)} ${k === 1 ? one : many}`;
const DAY = 864e5;
export const DATE_GAP = 90;          // days between a page's published date and Google's first showing

// ------------------------------------------------------------------ moving between drawers

/* Open a query or page drawer from inside another: one new step in the history. A page is
   its path (search/drill.py); from another tab the Search tab opens with it. */
export function drillTo(kind, key) {
  const value = `${kind}.google:${key}`;
  const s = S.read();
  if (s.tab !== "traffic/search") { S.set({ tab: "traffic/search", dd: "", sq: value }); return; }
  if (s.sq === value) return;
  // A drawer opened by a link has no entry of its own (state.ov): its steps start from it
  // (base), and closing then leaves the address in place rather than stepping into it again.
  const st = history.state;
  const mine = st?.ov === "sq";
  const steps = mine ? (Number(st.steps) || 1) + 1 : 1;
  const base = mine ? !!st.base : !!s.sq;
  S.set({ sq: value }, { mark: { ov: "sq", steps, ...(base ? { base: true } : {}) } });
}

// ------------------------------------------------------------------ likely automated (SKALD-75)

export const AUTO_LABEL = "Likely automated";
const AUTO_TITLE = { long: "A long, machine-like search never clicked", operator: "Written with search operators (site:, inurl: …): an SEO check or a monitoring tool",
  burst: "Shown in bursts, almost never clicked" };
export function autoPill(why) {
  return why ? pill("warn", AUTO_LABEL, { title: AUTO_TITLE[why] || AUTO_TITLE.burst }) : null;
}

/* A search as a cell: a long one (an operator query can run to 300 characters) shortened,
   its full text on hover and in the copy and CSV; the table search still reads it all (`find`). */
export const QUERY_SHOWN = 90;
export function queryText(q) {
  const t = String(q ?? "");
  if (t.length <= QUERY_SHOWN) return h("span", null, t);
  return h("span", { class: "se-long", title: t }, `${t.slice(0, QUERY_SHOWN - 1).trimEnd()}…`);
}

/* Why a search is marked, in its own numbers: mark = [why, clicks, shown, position, expect, busy]. */
export function autoWhy(mark, rules = {}) {
  if (!mark) return "";
  const [why, clicks, shown, position, expect, busy] = mark;
  const days = rules.window || 90;
  if (why === "operator") return "It is written with Google's search operators (such as site:, -site:, inurl:, intitle:, filetype:, or quoted phrases joined by \"or\"): an SEO check, a brand-monitoring tool or a scraper, not someone looking for the site. Marked whatever its figures.";
  if (why === "long") return `${n(rules.long_words || 9)} words or more, shown ${n(shown)} times in the last ${days} days and never clicked: the phrasing of an AI agent's or a tool's search, rare from people.`;
  const floor = (rules.floor || []).find(([edge]) => position <= edge)?.[1];
  return `Shown ${n(shown)} times in the last ${days} days at position ${pos(position)}${floor ? `, where even ${+(floor * 100).toFixed(3)}% of people would click (a low floor)` : ""}: about ${n(expect)} clicks expected, ${n(clicks)} came. ${Math.round((busy || 0) * 100)}% of its showings came on its busiest days, in bursts, as tools and agents search.`;
}

// ------------------------------------------------------------------ a page

function figsWords(x) {
  if (!x || x.clicks == null) return "not known";
  return `${n(x.clicks)} click${x.clicks === 1 ? "" : "s"} · ${n(x.impressions)} shown · position ${pos(x.position)}`;
}

/* How much of the page its searches cover (SKALD-77): every stored search-page pair of the
   period added up, against the page's own figures. */
export function coverLine(got) {
  const t = got.totals, named = got.queries_named || (got.named_clicks != null ? { clicks: got.named_clicks, impressions: null } : null);
  if (!t || !named) return "";
  const keeps = "Google does not name rare or personal searches, and Skald keeps each day's largest 500 search and page pairs.";
  if (named.impressions == null) return t.clicks > named.clicks ? `Google names the search for ${n(named.clicks)} of its ${n(t.clicks)} clicks. ${keeps}` : "";
  if (got.totals_partial) return `These searches add up to ${n(named.impressions)} impressions and ${n(named.clicks)} clicks; the page's own total is not known for every day, so no share is given. ${keeps}`;
  const share = t.impressions ? ` (${Math.round((named.impressions / t.impressions) * 100)}%)` : "";
  return `These searches add up to ${n(named.impressions)} of the page's ${n(t.impressions)} impressions${share} and ${n(named.clicks)} of its ${n(t.clicks)} clicks. ${keeps}`;
}

function searchesPart(got) {
  const auto = got.auto || {};
  const rows = (got.queries || []).map((q) => ({ ...q, auto: auto[q.query] || null }));
  if (!rows.length) return [h("h3", null, "Its searches"), h("p", { class: "empty" }, "No search named this page in these days: Google keeps each day's largest search and page pairs only.")];
  const t = table([
    { key: "query", label: "Search", copy: "text", copyValue: (r) => r.query, csv: (r) => r.query, find: (r) => r.query, fmt: (v, r) => h("span", { class: "se-q" }, queryText(v), autoPill(r.auto)) },
    { key: "clicks", label: "Clicks", num: true }, { key: "impressions", label: "Impressions", num: true },
    { key: "ctr", label: "CTR", type: "num", fmt: pct }, { key: "position", label: "Position", type: "num", fmt: pos },
    { key: "auto", label: "Likely automated", hide: true, copy: false, filter: "enum", fmt: (v) => (v ? AUTO_LABEL : "No"), csv: (r) => (r.auto ? AUTO_LABEL : "") },
  ], { caption: "The page's searches", ns: "sedq", rows, sortKey: "clicks", limit: 10, file: "page-searches.csv",
    placeholder: "Search its searches", rowDrill: false, rowClass: () => "go", onRow: (r) => drillTo("query", r.query) });
  const line = `${plural(got.queries_count || rows.length, "search", "searches")} named this page${(got.queries_count || 0) > rows.length ? `; the ${n(rows.length)} with the most clicks are listed` : ""}. ${coverLine(got)}`;
  return [h("h3", null, "Its searches"), h("p", { class: "note" }, line.trim(), " Open one to see every page Google showed for it."), t];
}

function sectionsPart(got, path) {
  if (!got.sections?.length) return [];
  const t = table([
    { key: "section", label: "Section link", fmt: (v) => withUrl(`#${v}`, `${path}#${v}`, { cls: "ua-after" }), csv: (r) => `#${r.section}` },
    { key: "clicks", label: "Clicks", num: true }, { key: "impressions", label: "Impressions", num: true },
    { key: "ctr", label: "CTR", type: "num", fmt: pct }, { key: "position", label: "Position", type: "num", fmt: pos },
  ], { caption: "The page's section links", ns: "sedsec", rows: got.sections, sortKey: "impressions", limit: 5, file: "page-sections.csv", search: false, rowDrill: false });
  return [h("h3", null, "Section links Google showed", help("Section links", { guide: "search#section-links", text: [
    "Google sometimes shows a link to a part of the page (its address with #section) under the result or on its own.",
    "These are added to the page's own figures above, on Traffic › Search and Traffic › Pages alike.",
    "Google counts each address it shows, so a result that shows the page and one of its section links counts as two impressions. Clicks are not doubled: a click opens one address.",
  ] })), h("p", { class: "note" }, "Already in the page's figures above. Which parts Google likes to point at:"), t];
}

const RELATION = { language: "language copy of this page", same_name: "same page name in another folder: often an old or moved address", other: "another of your pages" };

function othersPart(got, path) {
  const rows = got.others || [];
  if (!rows.length) return [];
  const sum = h("p", { class: "se-together", hidden: true });
  const t = got.together;
  const add = t ? h("button", { type: "button", class: "btn", "aria-pressed": "false", onclick: (ev) => {
    const on = ev.currentTarget.getAttribute("aria-pressed") !== "true";
    ev.currentTarget.setAttribute("aria-pressed", String(on));
    sum.hidden = !on;
  } }, "Add them together") : null;
  if (t) sum.textContent = `This page and its ${plural(t.addresses - 1, "other address", "other addresses")} together: ${figsWords(t)} (CTR ${pct(t.ctr)}). Each address's own page figures, added up; the position weighted by impressions.`;
  const list = h("ul", { class: "se-others" }, rows.map((r) => h("li", null,
    withUrl(h("button", { type: "button", class: "linkish", onclick: () => drillTo("page", r.path) }, r.path), r.path, { cls: "ua-after" }),
    h("span", { class: "muted" }, ` ${RELATION[r.relation] || ""}`),
    h("div", { class: "se-sub" }, `For ${plural(r.shared, "of this page's searches", "of this page's searches")}: ${figsWords(r)}.${r.page ? ` All its showings: ${figsWords(r.page)}.` : ""}`))));
  return [h("h3", null, "Also shown for these searches", help("Other addresses", { guide: "search#other-addresses", text: [
    "Other addresses of your site Google showed for this page's most shown searches.",
    "A language copy (the same path under a language folder, such as /en-us/) or an address with the same page name in another folder (often an old address that now redirects) splits one page's figures across addresses.",
    "\"Add them together\" adds each such address's own figures to this page's. Another page that shows for the same searches is listed too: two of your pages may be taking turns for one search.",
  ] })), list, add ? h("div", { class: "se-bar" }, add) : null, sum];
}

function sideWords(x) {
  if (!x.known) return "not known";
  const short7 = x.stored < 7 ? ` (${x.stored} of 7 days so far)` : "";
  const prov = x.provisional ? ` (${plural(x.provisional, "day")} provisional)` : "";
  return `${figsWords(x)}${short7}${prov}`;
}

function editsPart(got) {
  const e = got.edits || [];
  if (!e.length) return [];
  const rows = e.map((x) => ({ ...x, before_w: sideWords(x.before), after_w: sideWords(x.after),
    move: x.before.position != null && x.after.position != null ? x.before.position - x.after.position : null }));
  const t = table([
    { key: "day", label: "Updated", type: "date", fmt: (v) => short(v) },
    { key: "before_w", label: "7 days before", sort: (r) => r.before.clicks ?? -1 },
    { key: "after_w", label: "7 days after", sort: (r) => r.after.clicks ?? -1 },
    { key: "move", label: "Position", type: "num", fmt: (v, r) => (v == null ? "-" : `${Math.abs(v) < 0.05 ? "no change" : `${v > 0 ? "up" : "down"} ${Math.abs(v).toFixed(1)}`}${r.overlap ? " · another update in these days" : ""}${r.after.provisional ? " · may change" : ""}`) },
  ], { caption: "Before and after each update", ns: "sededit", rows, sortKey: "day", dir: -1, limit: 10, search: false, file: "page-updates.csv", rowDrill: false });
  return [h("h3", null, "Did my edits help?", help("Before and after an update", { guide: "search#did-my-edits-help", text: [
    "For each update of the page: Google's clicks, impressions and position over the 7 days before the update day against the 7 days after it. The update day itself is in neither.",
    "Google's days are Pacific Time; the update days are the site's own. Days Google has not given yet are said (\"3 of 7 days so far\"), and provisional days, which Google may still change, are marked. They are never mixed into \"after\" silently.",
    "Another update inside the 14 days, a season or a change at Google moves the figures too: this shows what happened, not why.",
  ] })), t];
}

function indexPart(got) {
  const ix = got.index, gb = got.googlebot;
  const lines = [];
  if (ix?.inspected_at) {
    lines.push(`${ix.verdict_words || "Not known"}${ix.coverage ? ` (${ix.coverage})` : ""}. Last crawl ${ix.last_crawl ? short(String(ix.last_crawl).slice(0, 10)) : "not given"}.`);
    if (ix.google_canonical) lines.push(`Google's canonical: ${ix.google_canonical}${ix.canonical_match == null ? "" : ix.canonical_match ? " (the page's own)" : " (not the page's own)"}.`);
    lines.push(`Asked of URL Inspection ${short(String(ix.inspected_at).slice(0, 10))}.`);
  } else lines.push("Not inspected yet: URL Inspection runs with the daily sync, a few hundred pages a day.");
  lines.push(gb ? `Googlebot last fetched it ${short(String(gb.at).slice(0, 10))}${gb.status ? ` (status ${gb.status})` : ""}, from your server's log.` : "No Googlebot fetch of it in your server's log yet.");
  return [h("h3", null, "Google's view of the page"), h("ul", { class: "se-notes" }, lines.map((w) => h("li", null, w)))];
}

/* A.8: a published date far from the first time Google showed the page, or from Skald's first
   sight of it in the log: one of them is likely wrong (a copied date, a moved page). */
export function dateWarning(got, p) {
  const pub = p?.date_source === "page" ? p.published : null;
  if (!pub) return null;
  const far = (a, b) => a && Math.abs(Date.parse(a) - Date.parse(b)) / DAY > DATE_GAP;
  const out = [];
  if (got.first_shown && got.first_shown !== got.history_first && far(got.first_shown, pub)) out.push(`Google first showed it ${short(got.first_shown)}`);
  if (p.first_seen && far(p.first_seen, pub)) out.push(`Skald first saw it in your log ${short(p.first_seen)}`);
  if (!out.length) return null;
  return h("div", { class: "state warn" }, h("div", null, h("strong", null, "Check the published date. "),
    `The page says it was published ${short(pub)} (${pub.slice(0, 4)}), but ${out.join(" and ")}. A date copied from an older page, or a page moved to a new address, often does this; search engines and AI answers show the date the page gives.`));
}

function linesPart(got, marks) {
  const l = got.lines;
  if (!l?.rows?.length) return [];
  const chart = linesChart(l.buckets, l.rows.map((r) => ({ name: r.key, points: r.points })), { label: "Position of the page's top searches", marks });
  return chart ? [h("h3", null, `Its top ${plural(l.rows.length, "search", "searches")} over time`), chart,
    h("p", { class: "note" }, `Each line is one search's average position on this page per ${l.size === 1 ? "day" : `${l.size} days`}; 1 is the top. A gap: no row then. Hollow and dashed: provisional.${marks.length ? " Dashed marks: the page's updates." : ""}`)] : [];
}

/* The page parts, in order of importance (GitHub #124 A.1 to A.8). */
export function pageParts(got, { path, marks = [], dates = null } = {}) {
  return [dateWarning(got, dates), ...linesPart(got, marks), ...searchesPart(got), ...sectionsPart(got, path),
    ...othersPart(got, path), ...editsPart(got), ...indexPart(got)].filter(Boolean);
}

/* A.5: after the click, Skald's own road: its people from Google on this page, and the way to
   what they did (the landing page's drawer, narrowed to Google: their visits, where they went next). */
export function afterClick(path, cross) {
  const ours = (cross?.pages || []).find((p) => p.path === path);
  const dd = encode([["landing", path], ["source", "Google"]]);
  return [h("h3", null, "After the click (Skald's own count)"),
    ours ? h("p", null, `People from Google search who landed on this page, over the cross-check's ${n(cross.days?.length || 0)} days: ${n(ours.skald_visits)} (Search Console: ${n(ours.search_console_clicks)} clicks). They are counted differently: see Cross-check.`)
      : h("p", { class: "note" }, "This page is not among the cross-check's pages."),
    h("p", null, h("a", { href: S.hashFor({ ...S.read(), tab: "traffic/pages", dd, sq: "" }) }, "What they did after the click: their visits, time on page and where they went next")),
    h("p", { class: "note" }, "Form events count only real forms from 2.60.0 (28 Nov 2026) on; days before that also count some pop-up buttons.")];
}

// ------------------------------------------------------------------ a search

export function queryParts(q, { open = (path) => drillTo("page", path) } = {}) {
  const out = [];
  if (q.auto) out.push(h("div", { class: "state warn" }, h("div", null, h("strong", null, `${AUTO_LABEL}. `), autoWhy(q.auto, q.rules),
    " Its figures stay in every total; the Search tab also gives them without it (people only).")));
  const pages = q.pages || [];
  out.push(h("h3", null, "Every page Google showed for it"));
  if (!pages.length) out.push(h("p", { class: "empty" }, q.pages_from ? "No page is known for it in these days: Google keeps each day's largest search and page pairs only." : "Not known yet: Skald keeps each search's page from its next sync on."));
  else {
    out.push(table([
      { key: "path", label: "Page", path: true, href: (r) => r.path, fmt: (v, r) => h("span", null, v, r.sections?.length ? h("span", { class: "muted" }, ` + ${plural(r.sections.length, "section link")}`) : "") },
      { key: "clicks", label: "Clicks", num: true }, { key: "impressions", label: "Impressions", num: true },
      { key: "ctr", label: "CTR", type: "num", fmt: pct }, { key: "position", label: "Position", type: "num", fmt: pos },
      { key: "share", label: "Share", type: "num", fmt: (v) => (v == null ? "-" : `${Math.round(v * 100)}%`), title: "Its share of this search's impressions" },
    ], { caption: "The search's pages", ns: "sedqp", rows: pages, sortKey: "impressions", limit: 10, file: "search-pages.csv", search: pages.length > 10, rowDrill: false,
      rowClass: () => "go", onRow: (r) => open(r.path) }));
    if ((q.pages_count || 0) > pages.length) out.push(h("p", { class: "note" }, `The ${n(pages.length)} most shown of ${n(q.pages_count)} pages.`));
  }
  if ((q.page_lines || []).length > 1) {
    const chart = linesChart(q.buckets, q.page_lines.map((r) => ({ name: r.key, points: r.points })), { label: "Each page's position for this search" });
    if (chart) out.push(h("h3", null, "Which page Google preferred, over time"), chart);
  }
  const ho = q.handovers || [];
  if (ho.length) out.push(h("ul", { class: "se-notes" }, ho.map((x) => h("li", null, `From ${short(x.first)}: Google showed `, withUrl(x.to, x.to, { cls: "ua-after" }), " most, instead of ", withUrl(x.from, x.from, { cls: "ua-after" }), "."))),
    h("p", { class: "note" }, "Two of your pages taking turns for one search (cannibalisation) splits its clicks; a moved page hands over to its new address."));
  else if (pages.length > 1) out.push(h("p", { class: "note" }, `Google showed ${pages[0].path} most in every ${q.size === 1 ? "day" : "stretch"} of these days.`));
  if (q.pages_from && q.pages_from > q.first) out.push(h("p", { class: "note" }, `Pages are known from ${short(q.pages_from)}: days synced before Skald kept each search's page have none.`));
  out.push(h("p", { class: "note" }, "Country and device for one search: Search Console gives them only when asked for each search, and Skald does not ask yet, so they are not here. The site's and each page's countries are."));
  return out;
}

export const searchCopy = (query) => copyIf("text", query, query, { label: "search" });
