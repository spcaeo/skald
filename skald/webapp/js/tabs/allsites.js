// SKALD-110 Part B: one overview of every site, three tabs - Countries, Tokens &
// assistants, Set-up - drawn in two places with this same code: Settings › Organisation › Overview
// (settings-pages.js) and the All sites page at /traffic/ (js/allsites-page.js). The
// server sends only what the reader may see (skald/allsites_api.py): tokens to
// owners and admins (an admin's own sites only), set-up and countries to every member
// over the sites they see. The figures: js/tabs/allsites-data.js.
//
// The address keeps the tab and its filters, the same keys in both places
// (docs/ROUTES.md): sub (tokens | setup | countries), ovf (tokens: use | idle),
// ovk (tokens: mcp | api | ingest), ovs (set-up: open | nolead | failing),
// ovr (countries: today | 7d | 30d | 90d; 7d when none).
//
//   view(part, ctx) -> element; ctx = {call(path, body?), st: {ovf, ovk, ovs, ovr},
//                                     set(patch), siteHref(site)}
//
// An answer is kept a minute per tab (and period): a filter draws again from it; only a
// new period, a Revoke or a minute later asks the server again.

import { h, reduced } from "../ui.js";
import { code3, countryName } from "../countries.js";
import { purposeOf } from "./conn-words.js";
import * as D from "./allsites-data.js";
import { worldMap, drawable } from "./rt-map.js";
import { waitBox } from "../ui/loader.js";

export const PARTS = [["countries", "Countries"], ["tokens", "Tokens & assistants"], ["setup", "Set-up"]];
const PER = 20;                      // By country: countries a page (SKALD-112)
const RANGES = [["today", "Today"], ["7d", "7 days"], ["30d", "30 days"], ["90d", "90 days"]];
const fmt = (n) => (n == null ? "-" : Number(n).toLocaleString("en-US"));
const day = (v) => { const t = Date.parse(v || ""); return Number.isFinite(t) ? new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "never"; };
const chip = (words, kind) => h("span", { class: `ovw-chip ovw-${kind}` }, words);
const note = (...kids) => h("p", { class: "ovw-note" }, ...kids);

function pills(label, items, on, pick) {
  return h("div", { class: "ovw-pills", role: "group", "aria-label": label },
    h("span", { class: "ovw-pl" }, label),
    ...items.map(([k, words]) => h("button", { type: "button", class: "ovw-pill", "aria-pressed": String(k === on), onclick: () => pick(k) }, words)));
}

const KEPT = new Map();               // path -> {at, got}
const KEEP_MS = 60000;
export const forget = () => KEPT.clear();
function loading(part, ctx, draw) {
  const box = h("div", { class: "ovw", "data-part": part, "aria-busy": "true" }, waitBox("Loading…"));
  const q = part === "countries" ? `?range=${encodeURIComponent(ctx.st.ovr || "7d")}` : "";
  const path = `orgs/allsites/${part}${q}`;
  // After a change (a Revoke) the tab is read again from the server and drawn in place.
  ctx = { ...ctx, again: () => { KEPT.delete(path); box.replaceWith(loading(part, ctx, draw)); } };
  const kept = KEPT.get(path);
  const ask = kept && Date.now() - kept.at < KEEP_MS ? Promise.resolve(kept.got) : ctx.call(path);
  ask.then((got) => {
    box.removeAttribute("aria-busy");
    if (!got || !got.ok) { KEPT.delete(path); box.replaceChildren(note(got?.error || "This could not be read. Reload the page to try again.")); return; }
    KEPT.set(path, kept?.got === got ? kept : { at: Date.now(), got });
    box.replaceChildren(...[].concat(draw(got, ctx)));
  });
  return box;
}

// ------------------------------------------------------------------ tokens

function tokenRow(o, site, t, ctx, now) {
  const idle = D.idle(t, now);
  const act = h("button", { type: "button", class: "ovw-btn" }, "Revoke");
  act.addEventListener("click", async () => {
    if (act.dataset.sure !== "1") { act.dataset.sure = "1"; act.textContent = "Revoke: sure?"; return; }
    act.disabled = true;
    const got = await ctx.call("orgs/token-revoke", { org: o.id, id: t.id });
    if (got && got.ok) ctx.again();      // drawn again from the server
    else { act.disabled = false; act.textContent = "Revoke"; act.dataset.sure = ""; act.title = got?.error || "Not revoked."; }
  });
  return h("tr", null,
    h("th", { scope: "row" }, t.name || t.id),
    h("td", null, D.KINDS[D.kindOf(t.scopes)]),
    h("td", { title: purposeOf(t.scopes) }, (t.scopes || []).join(", ")),
    h("td", null, D.sitesWords(t, site)),
    h("td", null, day(t.created_at), t.created_by ? h("small", null, ` by ${t.created_by}`) : ""),
    h("td", null, day(t.last_used)),
    h("td", null, idle ? chip(t.last_used ? "Idle" : "Idle, never used", "warn") : chip("In use", "good")),
    h("td", null, act));
}

function tokenTable(o, site, list, ctx, now) {
  return h("div", { class: "ovw-wrap" }, h("table", { class: "ovw-t" },
    h("thead", null, h("tr", null, ...["Name", "Kind", "Scopes", "Sites", "Made", "Last used", "State", ""].map((w) => h("th", { scope: "col" }, w)))),
    h("tbody", null, ...list.map((t) => tokenRow(o, site, t, ctx, now)))));
}

function tokens(got, ctx) {
  const now = Date.now(), show = ctx.st.ovf || "", kind = ctx.st.ovk || "";
  const sum = D.tokenTotals(got.orgs, now);
  const tile = (label, n, kindc) => h("div", { class: "ovw-tile" }, h("span", null, label), h("b", { class: kindc ? `ovw-${kindc}-t` : null }, fmt(n)));
  const out = [
    h("div", { class: "ovw-tiles" }, tile("Live tokens", sum.live), tile("Idle: never used in 2 weeks, or unused 90 days", sum.idle, "warn"),
      tile("For a whole organisation", sum.whole), tile("Sites with no token", sum.sitesWithout)),
    h("div", { class: "ovw-bar" },
      pills("Show", [["", "All"], ["use", "In use"], ["idle", `Idle ${sum.idle}`]], show, (k) => ctx.set({ ovf: k })),
      pills("Kind", [["", "Any"], ["mcp", "MCP"], ["api", "API"], ["ingest", "Ingest"]], kind, (k) => ctx.set({ ovk: k }))),
    note("Each site is one line; open it for its tokens. A token for two sites is under both, and revoking it in one place revokes it everywhere."),
  ];
  // A filter (a kind, In use or Idle) keeps only the sites with a token it matches;
  // with All and Any every site shows, a site with no token included.
  const filtered = Boolean(show || kind);
  for (const o of got.orgs) {
    const shown = o.sites.map((s) => [s, (s.tokens || []).filter((t) => D.keep(t, show, kind, now))])
      .filter(([, list]) => !filtered || list.length);
    const whole = (o.whole || []).filter((t) => D.keep(t, show, kind, now));
    const count = filtered ? `${shown.length} of ${o.sites.length} site${o.sites.length === 1 ? "" : "s"}` : `${o.sites.length} site${o.sites.length === 1 ? "" : "s"}`;
    const sec = h("section", { class: "ovw-org" }, h("h2", null, o.name, h("small", null, ` ${count}`)));
    if (filtered && !shown.length && !whole.length) sec.append(note("No site here has a token that matches the filter."));
    for (const [s, list] of shown) {
      const line = D.siteLine(s.tokens, now);
      const kinds = Object.entries(line.kinds).map(([k, n]) => `${n} ${D.KINDS[k]}`).join(" · ");
      const head = h("summary", null, h("b", null, s.site),
        h("span", null, `${line.count} token${line.count === 1 ? "" : "s"}${kinds ? ` · ${kinds}` : ""}`),
        line.idle ? chip(`${line.idle} idle`, "warn") : "");
      sec.append(h("details", { class: "ovw-site" }, head,
        list.length ? tokenTable(o, s.site, list, ctx, now) : note(line.count ? "No token here matches the filter." : "No token for this site.")));
    }
    if ((o.whole || []).length && (!filtered || whole.length))
      sec.append(h("details", { class: "ovw-site" }, h("summary", null, h("b", null, "For the whole organisation"), h("span", null, `${o.whole.length} token${o.whole.length === 1 ? "" : "s"}`)),
        whole.length ? tokenTable(o, null, whole, ctx, now) : note("No token here matches the filter.")));
    out.push(sec);
  }
  return out;
}

// ------------------------------------------------------------------ set-up

const STATE = { done: ["Done", "good"], wait: ["Waits", "mute"], unknown: ["Not known", "mute"] };
function lineCell(l) {
  if (!l) return h("td", { class: "ovw-dim" }, "-");
  const [words, kind] = STATE[l.state] || [l.optional ? "To do, optional" : (l.id === "leads" ? "No lead yet" : "To do"), l.optional ? "mute" : "warn"];
  return h("td", { title: l.says || "" }, chip(words, kind));
}
function toolsCell(s) {
  const on = (s.tools || []).filter((t) => t.state && t.state !== "off");
  if (!on.length) return h("td", { class: "ovw-dim" }, "none");
  return h("td", null, ...on.map((t) => chip(D.FAILING.has(t.state) ? `${t.name}: ${t.state}` : t.name, D.FAILING.has(t.state) ? "bad" : t.state === "answering" ? "good" : "mute")));
}

function setup(got, ctx) {
  const f = ctx.st.ovs || "";
  const cols = D.setupColumns(got.orgs), n = D.setupCounts(got.orgs);
  const out = [
    h("div", { class: "ovw-bar" }, pills("Show", [["", `All sites ${n.all}`], ["open", `Set-up not finished ${n.open}`], ["nolead", `No lead has ever arrived ${n.nolead}`], ["failing", `A tool failing ${n.failing}`]], f, (k) => ctx.set({ ovs: k }))),
    note("The same lines as each site's Settings › To do. Optional lines never keep a site open; a line that could not be read says Not known, never Done."),
  ];
  for (const o of got.orgs) {
    const rows = o.sites.filter((s) => D.setupKeep(s, f));
    const open = o.sites.filter((s) => D.openCount(s) !== 0).length;
    out.push(h("section", { class: "ovw-org" }, h("h2", null, o.name, h("small", null, ` ${open} of ${o.sites.length} open`)),
      rows.length ? h("div", { class: "ovw-wrap" }, h("table", { class: "ovw-t ovw-grid" },
        h("thead", null, h("tr", null, h("th", { scope: "col" }, "Site"), ...cols.map((c) => h("th", { scope: "col" }, c.title)), h("th", { scope: "col" }, "Your tools"), h("th", { scope: "col" }, "Open"))),
        h("tbody", null, ...rows.map((s) => {
          const left = D.openCount(s);
          const by = new Map((s.lines || []).map((l) => [l.id, l]));
          return h("tr", null, h("th", { scope: "row" }, h("a", { href: ctx.siteHref(s.site, "settings/todo") }, s.site)),
            ...(s.lines ? cols.map((c) => lineCell(by.get(c.id))) : cols.map(() => h("td", null, chip("Not known", "mute")))),
            toolsCell(s), h("td", { class: "ovw-num" }, left == null ? "-" : left === 0 ? chip("Finished", "good") : String(left)));
        })))) : note("No site here matches the filter.")));
  }
  return out;
}

// ------------------------------------------------------------------ countries

function countries(got, ctx) {
  const t = D.countryTables(got.orgs);
  const sites = t.sites;
  const top = t.countries.filter((c) => !D.unknownCountry(c.code)).slice(0, 5).map((c) => c.code);
  const out = [h("div", { class: "ovw-bar" }, pills("Period", RANGES, got.range, (k) => ctx.set({ ovr: k })))];
  const held = sites.filter((s) => s.withheld || s.missing);
  out.push(note("Visitors, not people: one person who visited two of your sites counts on each. Each site's figures are its own Traffic › Places figures on its verified days, so every row and column adds up.",
    held.length ? ` ${held.length} site${held.length === 1 ? " has" : "s have"} days not verified in this period: those days are left out and named in the last column.` : ""));
  if (!t.countries.length) { out.push(note("No verified day of this period recorded countries on these sites.")); return out; }
  // The map, then By site, then By country (owner review, 16 Dec; SKALD-112, 21 Dec).
  const byCountry = countryList(t);
  const cell = (s, code) => h("td", { class: "ovw-num" }, s.countries ? fmt(s.countries[code] || 0) : "-");
  const others = (s) => (s.countries ? Object.entries(s.countries).filter(([k]) => !top.includes(k) && !D.unknownCountry(k)).reduce((a, [, v]) => a + (Number(v) || 0), 0) : null);
  const unknown = (s) => (s.countries ? Object.entries(s.countries).filter(([k]) => D.unknownCountry(k)).reduce((a, [, v]) => a + (Number(v) || 0), 0) : null);
  const sum = (codes) => t.countries.filter((c) => codes(c.code)).reduce((a, c) => a + c.n, 0);
  const covered = (s) => (s.verified === s.days ? "" : `${s.verified} of ${s.days} day${s.days === 1 ? "" : "s"} verified`);
  out.push(h("h2", { class: "ovw-h" }, "By site"),
    h("div", { class: "ovw-wrap" }, h("table", { class: "ovw-t" },
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Site"), ...top.map((c) => h("th", { scope: "col", class: "ovw-num", title: countryName(c) }, code3(c))), h("th", { scope: "col", class: "ovw-num" }, "Others"), h("th", { scope: "col", class: "ovw-num", title: "The log had no country for these visits" }, "Not known"), h("th", { scope: "col", class: "ovw-num" }, "Visitors"), h("th", { scope: "col" }, "Days"))),
      h("tbody", null, ...sites.map((s) => h("tr", null, h("th", { scope: "row" }, h("a", { href: ctx.siteHref(s.site, `traffic/places?range=${got.range}`) }, s.site)),
        ...top.map((c) => cell(s, c)), h("td", { class: "ovw-num" }, fmt(others(s))), h("td", { class: "ovw-num" }, fmt(unknown(s))), h("td", { class: "ovw-num" }, h("b", null, fmt(s.n))),
        h("td", { class: "ovw-dim" }, s.n == null ? "not recorded" : covered(s))))),
      h("tfoot", null, h("tr", null, h("th", { scope: "row" }, "All sites"),
        ...top.map((c) => h("td", { class: "ovw-num" }, fmt(t.countries.find((x) => x.code === c).n))),
        h("td", { class: "ovw-num" }, fmt(sum((k) => !top.includes(k) && !D.unknownCountry(k)))),
        h("td", { class: "ovw-num" }, fmt(sum(D.unknownCountry))),
        h("td", { class: "ovw-num" }, h("b", null, fmt(t.total))), h("td", null, ""))))), ...byCountry.el);
  out.splice(2, 0, ...countryMap(t, got.range, byCountry.open));
  return out;
}

// SKALD-112: the world map, Real time's (rt-map.js) without the "active now" bubbles, shaded
// by the very figures of By country. Visitors with no country, the files' folded "(all
// others)" and places too small for the shapes are not drawn: the line under it says how
// many. A click (Enter or Space) opens the country's row in By country.
const RANGE_WORDS = { today: "today", "7d": "the last 7 days", "30d": "the last 30 days", "90d": "the last 90 days" };
export function mapFigures(t) {
  const can = drawable(), on = {}, off = [];
  for (const c of t.countries) {
    if (!c.n) continue;
    if (!D.unknownCountry(c.code) && can.has(c.code)) on[c.code] = { visits: c.n };
    else off.push(c);
  }
  return { on, off, offTotal: off.reduce((a, c) => a + c.n, 0) };
}
function countryMap(t, range, open) {
  const f = mapFigures(t);
  const share = (n) => (t.total ? `${(100 * n / t.total).toFixed(1)}%` : "-");
  const map = worldMap({ live: false, unit: "visitors", onPick: (cc) => open(cc, true),
    label: `World map of your sites' visitors by country, ${RANGE_WORDS[range] || range}. The By country table below holds the same figures.`,
    more: (cc, row) => [{ value: share(row.visits || 0), label: "of all visitors" }] });
  map.update(f.on);
  const none = f.off.filter((c) => D.unknownCountry(c.code)).reduce((a, c) => a + c.n, 0);
  const off = [...(none ? [`${fmt(none)} with no country in the log`] : []),
    ...f.off.filter((c) => !D.unknownCountry(c.code)).map((c) => (c.code === "(all others)" ? `${fmt(c.n)} folded into "(all others)" by a site's own files` : `${code3(c.code)} ${fmt(c.n)}`))];
  return [h("h2", { class: "ovw-h" }, "World map"),
    h("div", { class: "ovw-map" }, map.el,
      note(f.offTotal ? `Not on the map: ${fmt(f.offTotal)} visitors (${share(f.offTotal)}): ${off.slice(0, 6).join(", ")}${off.length > 6 ? `, and ${off.length - 6} more` : ""}. By country holds them.`
        : "Every visitor of the period is on the map. Click a country for its split by site."))];
}

// By country: 20 a page, a search by code or name (owner's review, 21 Dec). Search and page live in
// the page only, not the address. A row opens its split by site; open(cc) does it from the map:
// the search is cleared, the page that holds the country shown, the row opened and scrolled to.
export const countryHit = (c, q) => {
  const k = String(q || "").trim().toLowerCase();
  return !k || [c.code, code3(c.code), countryName(c.code)].some((w) => String(w).toLowerCase().includes(k));
};
function countryList(t) {
  let q = "", page = 0, opened = null;
  const body = h("tbody"), pager = h("nav", { class: "ovw-pager", "aria-label": "By country pages" });
  const count = h("span", { class: "ovw-count", role: "status" });
  const search = h("input", { type: "search", id: "ovw-cq", class: "ovw-search", placeholder: "Code or name, e.g. IND or India", autocomplete: "off" });
  const none = note("");
  const pct = (n) => (t.total ? `${(100 * n / t.total).toFixed(1)}%` : "-");
  const row = (c) => {
    const isOpen = opened === c.code;
    const name = h("button", { type: "button", class: "ovw-cbtn", "aria-expanded": String(isOpen), title: countryName(c.code),
      onclick: () => { opened = isOpen ? null : c.code; draw(); keep(`tr[data-cc="${c.code}"] button`); } }, h("b", null, code3(c.code)), " ", h("small", null, countryName(c.code)));
    const rows = [h("tr", { "data-cc": c.code, class: isOpen ? "ovw-open" : null },
      h("th", { scope: "row" }, name),
      h("td", { class: "ovw-num" }, fmt(c.n)), h("td", { class: "ovw-num" }, pct(c.n)),
      h("td", null, c.sites.slice(0, 3).map((s) => (c.n ? `${s.site} ${Math.round(100 * s.n / c.n)}%` : s.site)).join(", "), c.sites.length > 3 ? h("small", null, ` +${c.sites.length - 3} sites`) : ""))];
    if (isOpen) rows.push(h("tr", { class: "ovw-open ovw-split" }, h("td", { colspan: "4" },
      h("span", { class: "ovw-pl" }, "Split by site: "), c.sites.map((s) => `${s.site} ${fmt(s.n)}`).join(" · "))));
    return rows;
  };
  // A button pressed is drawn again: focus goes to its new copy, not back to the page's top.
  const keep = (sel) => (body.querySelector(sel) || pager.querySelector(sel))?.focus?.();
  const turn = (p, key) => {
    page = p; opened = null; draw();
    const again = pager.querySelector(`[data-pg="${key}"]`);
    (again && !again.hasAttribute("disabled") ? again : pager.querySelector('[aria-current="page"]'))?.focus?.();
  };
  function draw() {
    const hits = t.countries.filter((c) => countryHit(c, q));
    const pages = Math.max(1, Math.ceil(hits.length / PER));
    page = Math.min(Math.max(0, page), pages - 1);
    body.replaceChildren(...hits.slice(page * PER, page * PER + PER).flatMap(row));
    count.textContent = q ? `${hits.length} of ${t.countries.length} countries match` : `${t.countries.length} countr${t.countries.length === 1 ? "y" : "ies"}`;
    none.hidden = !(q && !hits.length);
    none.textContent = `No country matches "${q.trim()}". Clear the search to see all ${t.countries.length}.`;
    const go = (p) => h("button", { type: "button", class: "ovw-btn ovw-pg", "data-pg": String(p), "aria-label": `Page ${p + 1}`, "aria-current": p === page ? "page" : null,
      onclick: () => turn(p, String(p)) }, String(p + 1));
    const nums = [...new Set([0, page - 1, page, page + 1, pages - 1])].filter((p) => p >= 0 && p < pages).sort((a, b) => a - b);
    const btns = [];
    nums.forEach((p, i) => { if (i && p - nums[i - 1] > 1) btns.push(h("span", { class: "ovw-dim", "aria-hidden": "true" }, "…")); btns.push(go(p)); });
    pager.hidden = hits.length <= PER;
    pager.replaceChildren(
      h("button", { type: "button", class: "ovw-btn", "data-pg": "prev", disabled: page === 0 ? true : null, onclick: () => turn(page - 1, "prev") }, "‹ Previous"),
      ...btns,
      h("button", { type: "button", class: "ovw-btn", "data-pg": "next", disabled: page >= pages - 1 ? true : null, onclick: () => turn(page + 1, "next") }, "Next ›"),
      h("span", { class: "ovw-dim" }, `Showing ${fmt(page * PER + 1)}–${fmt(Math.min(hits.length, page * PER + PER))} of ${fmt(hits.length)}`));
  }
  search.addEventListener("input", () => { q = search.value; page = 0; opened = null; draw(); });
  draw();
  const el = [
    h("div", { class: "ovw-chead" }, h("h2", { class: "ovw-h" }, "By country ", count),
      h("div", { class: "ovw-pills" }, h("label", { class: "ovw-pl", for: "ovw-cq" }, "Search countries"), search)),
    h("div", { class: "ovw-wrap" }, h("table", { class: "ovw-t" },
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Country"), h("th", { scope: "col", class: "ovw-num" }, "Visitors"), h("th", { scope: "col", class: "ovw-num" }, "Share"), h("th", { scope: "col" }, "Most of it from"))),
      body,
      h("tfoot", null, h("tr", null, h("th", { scope: "row" }, "All countries"), h("td", { class: "ovw-num" }, fmt(t.total)), h("td", { class: "ovw-num" }, "100%"), h("td", null, `${t.sites.filter((s) => s.n != null).length} sites`))))),
    none, pager];
  // From the map: clear the search, show the country's page, open its row and bring it into view.
  const open = (cc, scroll) => {
    const i = t.countries.findIndex((c) => c.code === cc);
    if (i < 0) return;
    q = ""; search.value = ""; page = Math.floor(i / PER); opened = cc;
    draw();
    const tr = body.querySelector(`tr[data-cc="${cc}"]`);
    if (scroll && tr) { tr.scrollIntoView?.({ block: "center", behavior: reduced() ? "auto" : "smooth" }); tr.querySelector("button")?.focus({ preventScroll: true }); }
  };
  return { el, open };
}

const DRAW = { tokens, setup, countries };
export function view(part, ctx) {
  return loading(part, ctx, (got, c) => DRAW[part](got, c));
}
