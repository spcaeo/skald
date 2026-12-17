// SKALD-110 Part B: the overview's figures, worked out from the server's answers
// (orgs/allsites/tokens, setup, countries; skald/allsites_api.py) and nothing
// else. No DOM here, so tests/js/allsites-110.mjs reads every rule directly.
//
// Idle is Settings › To do's rule (settings-todo.js): never used 14 days after it was
// made, or unused for 90 days. A token for two sites is listed under both and counted
// once. Countries are summed from each site's own verified days; a site with none is
// "not recorded", never 0.

const DAY = 86400000;
const time = (v) => { const t = Date.parse(v || ""); return Number.isFinite(t) ? t : null; };

export function idle(t, now = Date.now()) {
  if (!t || t.revoked_at) return false;
  const used = time(t.last_used), made = time(t.created_at);
  return used != null ? now - used >= 90 * DAY : made != null && now - made >= 14 * DAY;
}

export function kindOf(scopes) {
  const s = scopes || [];
  return s.includes("mcp") ? "mcp" : s.includes("ingest") ? "ingest" : "api";
}
export const KINDS = { mcp: "MCP", api: "API", ingest: "Ingest" };

// The tokens a filter keeps: show = all | use | idle; kind = "" | mcp | api | ingest.
export function keep(t, show, kind, now = Date.now()) {
  if (kind && kindOf(t.scopes) !== kind) return false;
  if (show === "idle") return idle(t, now);
  if (show === "use") return !idle(t, now);
  return true;
}

// Totals over every organisation: each token once, however many sites it is for.
export function tokenTotals(orgs, now = Date.now()) {
  const seen = new Map();
  let sitesWithout = 0, whole = 0;
  for (const o of orgs || []) {
    for (const s of o.sites || []) {
      if (!(s.tokens || []).length) sitesWithout += 1;
      for (const t of s.tokens || []) seen.set(t.id, t);
    }
    for (const t of o.whole || []) { seen.set(t.id, t); whole += 1; }
  }
  const all = [...seen.values()];
  return { live: all.length, idle: all.filter((t) => idle(t, now)).length, whole, sitesWithout };
}

// One site's line: how many tokens, of which kinds, how many idle.
export function siteLine(tokens, now = Date.now()) {
  const kinds = {};
  for (const t of tokens || []) kinds[kindOf(t.scopes)] = (kinds[kindOf(t.scopes)] || 0) + 1;
  return { count: (tokens || []).length, kinds, idle: (tokens || []).filter((t) => idle(t, now)).length };
}

// "this site", "this site, also b.example", "every site".
export function sitesWords(t, site) {
  if (!t.sites || !t.sites.length) return "every site";
  const others = t.sites.filter((x) => x !== site);
  return others.length ? `this site, also ${others.join(", ")}` : "this site";
}

// ---------------------------------------------------------------- set-up

// The grid's columns: every line id the sites have, tools apart (one "Your tools"
// column), in the order the lines come (setup_items' order).
export function setupColumns(orgs) {
  const cols = [], seen = new Set();
  for (const o of orgs || []) for (const s of o.sites || []) for (const l of s.lines || []) {
    if (l.id.startsWith("tool-") || seen.has(l.id)) continue;
    seen.add(l.id);
    cols.push({ id: l.id, title: l.title, optional: !!l.optional });
  }
  return cols;
}

export const FAILING = new Set(["failing", "stopped", "withheld"]);
// open: lines still to do (not optional), plus a failing tool; null when the site's
// lines could not be read.
export function openCount(s) {
  if (!s.lines) return null;
  const lines = s.lines.filter((l) => !l.optional && l.state !== "done").length;
  return lines + (s.tools || []).filter((t) => FAILING.has(t.state)).length;
}
export const noLead = (s) => !!s.lines && s.lines.some((l) => l.id === "leads" && l.state !== "done");
export const toolFailing = (s) => (s.tools || []).some((t) => FAILING.has(t.state));
// setup filter: "" (all) | open | nolead | failing
export function setupKeep(s, f) {
  if (f === "open") return openCount(s) !== 0;
  if (f === "nolead") return noLead(s);
  if (f === "failing") return toolFailing(s);
  return true;
}
export function setupCounts(orgs) {
  const all = (orgs || []).flatMap((o) => o.sites || []);
  return { all: all.length, open: all.filter((s) => setupKeep(s, "open")).length,
    nolead: all.filter(noLead).length, failing: all.filter(toolFailing).length };
}

// ---------------------------------------------------------------- countries

// A visit the log gave no country (countries.js code3: "Not recorded").
export const unknownCountry = (code) => !code || code === "Unknown" || code === "-";

// {total, countries: [{code, n, sites: [{site, n}]}], sites: [{site, org, n, countries,
// verified, withheld, missing, days}]}: by country (most first), by site (the orgs'
// order). A site with no verified day adds nothing and says so (n null).
export function countryTables(orgs) {
  const by = new Map(), sites = [];
  let total = 0;
  for (const o of orgs || []) for (const s of o.sites || []) {
    const c = s.countries;
    const n = c ? Object.values(c).reduce((a, b) => a + (Number(b) || 0), 0) : null;
    sites.push({ ...s, org: o.name, n });
    if (!c) continue;
    total += n;
    for (const [code, v] of Object.entries(c)) {
      const got = by.get(code) || { code, n: 0, sites: [] };
      got.n += Number(v) || 0;
      got.sites.push({ site: s.site, n: Number(v) || 0 });
      by.set(code, got);
    }
  }
  // Most first; the visits with no country last, whatever their number.
  const countries = [...by.values()].sort((a, b) => unknownCountry(a.code) - unknownCountry(b.code) || b.n - a.n || a.code.localeCompare(b.code));
  for (const c of countries) c.sites.sort((a, b) => b.n - a.n || a.site.localeCompare(b.site));
  return { total, countries, sites };
}

// A site's folder, as skald/files.py slug() makes it.
export const siteSlug = (site) => String(site).replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^[.-]+|[.-]+$/g, "") || "site";
