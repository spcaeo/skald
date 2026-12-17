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

import { h } from "../ui.js";
import { code3, countryName } from "../countries.js";
import { purposeOf } from "./conn-words.js";
import * as D from "./allsites-data.js";

export const PARTS = [["countries", "Countries"], ["tokens", "Tokens & assistants"], ["setup", "Set-up"]];
const TOP = 15;                      // countries shown before "Show all"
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
  const box = h("div", { class: "ovw", "data-part": part, "aria-busy": "true" }, note("Loading…"));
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
  // By site first, then By country (owner review, 16 Dec).
  const byCountry = [h("h2", { class: "ovw-h" }, "By country"),
    h("div", { class: "ovw-wrap" }, h("table", { class: "ovw-t" },
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Country"), h("th", { scope: "col", class: "ovw-num" }, "Visitors"), h("th", { scope: "col", class: "ovw-num" }, "Share"), h("th", { scope: "col" }, "Most of it from"))),
      h("tbody", null, ...t.countries.map((c, i) => h("tr", { hidden: i >= TOP ? true : null, "data-more": i >= TOP ? "1" : null },
        h("th", { scope: "row", title: countryName(c.code) }, h("b", null, code3(c.code)), " ", h("small", null, countryName(c.code))),
        h("td", { class: "ovw-num" }, fmt(c.n)), h("td", { class: "ovw-num" }, t.total ? `${(100 * c.n / t.total).toFixed(1)}%` : "-"),
        h("td", null, c.sites.slice(0, 3).map((s) => (c.n ? `${s.site} ${Math.round(100 * s.n / c.n)}%` : s.site)).join(", "), c.sites.length > 3 ? h("small", null, ` +${c.sites.length - 3} sites`) : "")))),
      h("tfoot", null, h("tr", null, h("th", { scope: "row" }, "All countries"), h("td", { class: "ovw-num" }, fmt(t.total)), h("td", { class: "ovw-num" }, "100%"), h("td", null, `${sites.filter((s) => s.n != null).length} sites`)))))];
  if (t.countries.length > TOP) {
    const table = byCountry[byCountry.length - 1];
    const more = h("button", { type: "button", class: "ovw-btn ovw-more" }, `Show all ${t.countries.length} countries`);
    more.addEventListener("click", () => {
      table.querySelectorAll("tr[data-more]").forEach((r) => { r.hidden = false; });
      more.remove();
    });
    byCountry.push(more);
  }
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
        h("td", { class: "ovw-num" }, h("b", null, fmt(t.total))), h("td", null, ""))))), ...byCountry);
  return out;
}

const DRAW = { tokens, setup, countries };
export function view(part, ctx) {
  return loading(part, ctx, (got, c) => DRAW[part](got, c));
}
