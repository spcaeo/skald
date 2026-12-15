// Loading the JSON files written beside the page, and summing days into ranges.
//
// The honesty rules live here, so no tab can forget them:
//   * a range is summed from verified ("ok") days only; partial, withheld and
//     missing days are counted and named, never added in as zeros
//   * a change against the previous range is given only when both ranges are
//     complete - every day verified - otherwise "not comparable"
//   * "today" is the live snapshot: partial by nature, never compared
//   * breakdowns are stored each on its own, so a filter narrows the list it
//     belongs to and is never crossed with another (Canada AND Chrome)

import { addDays, dayDiff, long } from "./ui.js";
import { time as tzTime } from "./tz.js";
import { adapt } from "./adapt.js";
import { csrfHeaders } from "./tabs/ipmanager.js";
import { DEMO, DEMO_SAYS, setDemo, demoFile } from "./demo.js";
import { incOn, INC_RANGES } from "./period-dates.js";

export const GROUPS = [
  ["people", "People"], ["answer_engines", "AI assistants"], ["search_engines", "Search engines"],
  ["bots", "Bots and scanners"], ["ours", "Our own"],
];
export const color = (g) => `var(--g-${g})`;

const cache = new Map();
export async function getJSON(url, fresh, priority = "auto") {
  // The demo has no helper: its answers are files beside the page, or there is none to ask.
  // A page group's helper address (blog/api/compare, SKALD-63) is a helper address too.
  if (DEMO.on && /^(?:[a-z0-9-]+\/)?api\//.test(url)) { url = demoFile(url); if (!url) return null; }
  if (!fresh && cache.has(url)) return cache.get(url);
  // no-cache: the browser keeps the file and asks again each time (If-None-Match), so an
  // unchanged file costs a 304 and a changed one is never shown stale (DEPLOY.md, Cache-Control).
  const res = await fetch(url, { cache: "no-cache", credentials: "same-origin", priority });
  // A body nobody reads keeps the connection busy: let it go.
  if (res.status === 404) { res.body?.cancel(); return null; }
  if (!res.ok) { res.body?.cancel(); throw new Error(`${url} answered ${res.status}`); }
  const body = await res.json();
  cache.set(url, body);
  return body;
}

// Where a view's files are: the site's own beside this page, a view's in its folder.
export const base = (view) => (view && view !== "all" ? `${view}/data/` : "data/");

// Files the data layer writes beside app.json (DATA-CONTRACT.md). Each is
// optional: a tab whose file is not there yet says so instead of failing.
export const EXTRA = ["insights", "not_found", "ai_activity", "campaigns", "pages", "overview", "ours", "bots", "alerts", "quality", "markers", "leads", "favicons", "sites", "robots", "speed", "funnels", "page_index", "events", "conversions", "realtime", "search", "retention", "ai_answers", "page_trends",
  // 2.35: Overview > Insights' to-dos, Site > Not found's lost pages (todos.py, lost_pages.py)
  "todos", "lost_pages",
  // Traffic › Pages › a page: did my change work? (page_changes.py)
  "page_changes"];
// requests.json is today's whole request log: the Requests tab fetches it itself, only when it is open.

/* The big files no Overview figure stands on (2.41): fetched when a tab or a panel first needs
   one, never with the page, so a site opens on its key figures without waiting for megabytes
   of page lists. A tab names them (its `file`, its `needs`: sections.js tabFiles) and is drawn
   once they are here; an Overview panel waits on its own (lazy.js later). The two-minute
   refresh reads again the ones this page has already fetched. */
export const LAZY = ["not_found", "pages", "page_index", "page_trends"];

/* SKALD-101: the files asked for first, the moment the page starts (after app.json): what the
   Overview's figures and every tab's frame are drawn with (the bar's alerts bell, the markers
   on the charts, the site list and logos; leads and conversions: the Leads figures and All
   time's first day), and Right now's. The rest are asked for after them, at a low priority:
   over HTTP/1.1 a browser opens six connections to a server, so thirty files at once would
   queue these behind the others. */
export const FIRST = ["overview", "leads", "conversions", "alerts", "markers", "favicons", "sites", "realtime"];
const ORDER = [...FIRST, ...EXTRA.filter((n) => !FIRST.includes(n))];

/* SKALD-99: the stored days' visits. app.json holds today's visits (the live count's) and
   names each stored day's file and version (`visitDays`, {day: version}); a tab that lists
   visits of a past period names "visits" among its needs (sections.js), and the page
   fetches data/journeys/<day>.json for the days of that period only, once each (the
   address carries the version, so the browser keeps it for good). A day not fetched yet,
   or whose file could not be read, is simply not in m.journeys: flow.js keptFor and the
   lists then say its visits are not all kept, never 0. An app.json without visitDays (an
   older run, the demo) carries every visit itself: nothing to fetch. */
export const VISITS = "visits";

/* The lead marks (#31, app.json `won`) on a stored day's visits, as this model's app.json has
   them: put on when the day arrives, and again on a day the refresh keeps (a lead may have
   come since), never by an older model's fetch landing late. */
function markVisits(js, won) {
  for (const j of js || []) {
    const w = won?.[`${j.day}.${j.seq}`];
    if (w) j.won = w;
    else delete j.won;
  }
}

function visitState(raw, previous) {
  const days = raw.visitDays && typeof raw.visitDays === "object" ? raw.visitDays : null;
  const got = new Map();
  // The two-minute refresh keeps the days it already has whose version is unchanged (a day
  // stored again has a new one); one that failed is asked again.
  for (const [d, e] of previous?.visits?.got || []) {
    if (days && days[d] === e.v && e.js) { markVisits(e.js, raw.won); got.set(d, e); }
  }
  return { days, today: raw.journeys || [], got, wait: new Map() };
}

/* m.journeys: today's first, then each fetched day's, newest first (the order app.json kept). */
function joinVisits(m) {
  const V = m.visits;
  if (!V?.days) return;
  const stored = [...V.got.keys()].sort().reverse().flatMap((d) => V.got.get(d).js || []);
  m.journeys = [...V.today, ...stored];
}

/* The stored days of range r that have a visits file (today's visits are app.json's). */
export function visitDaysIn(m, r) {
  const days = m?.visits?.days;
  if (!days || !r || r.kind !== "history" || !r.first) return [];
  const last = m.anchor && r.last > m.anchor ? m.anchor : r.last;
  return Object.keys(days).filter((d) => d >= r.first && d <= last).sort();
}

/* Every stored day of range r is in m.journeys (or was asked for and could not be read). */
export function hasVisits(m, r) {
  return visitDaysIn(m, r).every((d) => m.visits.got.has(d));
}

async function fetchDay(m, day) {
  const url = `${base(m.view)}journeys/${day}.json?v=${encodeURIComponent(m.visits.days[day])}`;
  try {
    const res = await fetch(url, { credentials: "same-origin" });
    if (!res.ok) { res.body?.cancel(); return null; }
    const body = await res.json();
    return Array.isArray(body?.journeys) ? body.journeys.map((j) => (j.day ? j : { ...j, day })) : null;
  } catch {
    return null;
  }
}

/* Fetch the stored days of range r the page does not have yet (once, however many ask). */
export function needVisits(m, r) {
  const V = m?.visits;
  const want = visitDaysIn(m, r).filter((d) => !V.got.has(d));
  if (!want.length) return Promise.resolve();
  return Promise.all(want.map((d) => {
    if (!V.wait.has(d)) {
      V.wait.set(d, fetchDay(m, d).then((js) => {
        markVisits(js, m.won);
        V.got.set(d, { v: V.days[d], js });
        V.wait.delete(d);
        joinVisits(m);
      }));
    }
    return V.wait.get(d);
  })).then(() => undefined);
}

// A file into the model: its figures, or why its builder failed (kept apart: "could not be built").
function take(raw, n, got) {
  if (got?.state === "error") raw.failed[n] = got.error || "no reason given";
  else delete raw.failed[n];
  raw.x[n] = got && got.schema_version === 1 && got.state !== "error" ? got : null;
}

// A file still on its way: one the page start asked for and has not got (SKALD-101), or a
// big one (LAZY) nobody has fetched yet.
const coming = (m, n) => m.lazy.wait.has(n) && m.lazy.start?.has(n) || (LAZY.includes(n) && !m.lazy.done.has(n));

/* Every file in `names` is in the model (or was asked for and is not there): a big one
   (LAZY), or one the page start has not got yet (SKALD-101); with VISITS and a state, every
   stored day of the state's period too (SKALD-99). */
export function has(m, names, s) {
  if (s && names.includes(VISITS) && !hasVisits(m, rangeOf(m, s))) return false;
  return !m?.lazy || names.every((n) => n === VISITS || !coming(m, n));
}

/* Fetch the files in `names` the model does not have yet (once, however many ask), or wait
   for those the page start already asked for; with VISITS and a state, the stored days of
   the state's period too. */
export function need(m, names, s) {
  const visits = s && names.includes(VISITS) ? needVisits(m, rangeOf(m, s)) : Promise.resolve();
  if (!m?.lazy) return visits;
  const { done, wait, fetch: get } = m.lazy;
  return Promise.all([visits, ...names.filter((n) => coming(m, n)).map((n) => {
    if (!wait.has(n)) wait.set(n, get(n).then((got) => { take(m, n, got); done.add(n); wait.delete(n); }));
    return wait.get(n);
  })]).then(() => undefined);
}

/* SKALD-101: which files a page asked for last time (its address and view), kept by the
   browser (localStorage), so the next start asks for them beside app.json rather than
   after it. app.json still decides: a file it does not list is dropped when it comes, one
   it lists and the guess missed is asked for then. A page with no such note (a first
   visit, a private window) waits for app.json, as before. */
const PLANS = "skald.files";
function planKey(view) {
  return `${PLANS}:${globalThis.location?.pathname || ""}:${view || "all"}`;
}
export function rememberedPlan(view) {
  try {
    const got = JSON.parse(globalThis.localStorage?.getItem(planKey(view)) || "null");
    return got && typeof got === "object" && (got.files === null || Array.isArray(got.files)) ? got : null;
  } catch { return null; }
}
function remember(view, raw) {
  try {
    globalThis.localStorage?.setItem(planKey(view), JSON.stringify({
      files: Array.isArray(raw.files) ? raw.files : null, slim: Array.isArray(raw.slim) ? raw.slim : [], demo: !!raw.demo }));
  } catch { /* no room, or no storage: the next start waits for app.json */ }
}
// A plan: which files there are (app.json `files`; none listed: every one) and which have
// a slim copy. sites.json is written beside app.json by the site list (multisite.py), not
// by the data files app.json lists, so it is always asked for (2.6.0).
function planOf(p) {
  const files = Array.isArray(p?.files) ? new Set(p.files) : null;
  return { listed: (n) => n === "sites" || files === null || files.has(n), slim: new Set(Array.isArray(p?.slim) ? p.slim : []) };
}

/* Read the page's figures. app.json first, and every file it lists beside it (EXTRA) but the
   big ones (LAZY) this page has not had yet. With a plan from the page's last start
   (rememberedPlan, or `previous`), those files are asked for at once, beside app.json.

   `early` (the page start, SKALD-101): return as soon as app.json and overview.json are in;
   the other files come on their own. `m.x` notes every read of one still on its way
   (`m.missed`), so main.js draws a tab only when every file it read was in, and lazy.js
   `later` draws an Overview panel when its own files come: never a figure drawn from half
   the files. Without `early`, every file is in before it returns. */
export async function load(s, { fresh = false, previous = null, early = false } = {}) {
  const get = (name) => getJSON(base(s.view) + name, fresh);
  const view = s.view || "all";
  // favicons.json, sites.json and realtime.json (the whole site's, now) live in the site's own data folder only; a view's page reads those.
  // The biggest files have the app's slim copy (data/slim/, slim.py: every row and figure the
  // app draws, without the parts it never draws), when app.json lists it; else the file itself.
  const urlOf = (n, plan) => (n === "favicons" || n === "sites" || n === "realtime" ? `data/${n}.json`
    : plan.slim.has(n) ? `${base(s.view)}slim/${n}.json` : `${base(s.view)}${n}.json`);
  const priority = (n) => (FIRST.includes(n) ? "high" : "low");
  const fetchUrl = (n, url) => (url.startsWith(`${base(s.view)}slim/`)
    ? getJSON(url, fresh, priority(n)).then((got) => got ?? getJSON(`${base(s.view)}${n}.json`, fresh, priority(n)))
    : getJSON(url, fresh, priority(n)));
  // A big file comes now only when this page already had it (the refresh); else when asked (need).
  const had = new Set([...(previous?.lazy?.done || [])].filter((n) => LAZY.includes(n)));
  const now = (n) => !LAZY.includes(n) || had.has(n);
  // app.json first (nothing is drawn without it), then the files asked for before it says
  // which there are.
  const appJson = adapt(get);
  const guess = previous && previous.view === view ? previous : rememberedPlan(s.view);
  const started = new Map();
  if (guess) {
    const plan = planOf(guess);
    for (const n of ORDER) {
      if (!now(n) || !plan.listed(n)) continue;
      const url = urlOf(n, plan);
      started.set(n, { url, got: fetchUrl(n, url).catch(() => null) });
    }
  }
  const raw = await appJson;
  setDemo(raw.demo);
  remember(s.view, raw);
  raw.visits = visitState(raw, previous);
  // app.json lists the files written beside it; ask only for those, so a file not there yet is not a failed request.
  const plan = planOf(raw);
  const lazyOne = (n) => (plan.listed(n) ? fetchUrl(n, urlOf(n, plan)).catch(() => null) : Promise.resolve(null));
  const asked = new Map(ORDER.filter(now).map((n) => {
    const early_ = started.get(n);
    return [n, !plan.listed(n) ? Promise.resolve(null) : early_ && early_.url === urlOf(n, plan) ? early_.got : lazyOne(n)];
  }));
  // A file whose builder failed holds only {"state": "error", "error"}: kept apart, so a tab says
  // "could not be built" rather than showing it empty.
  raw.failed = {};
  raw.missed = new Set();
  const store = {};
  raw.x = new Proxy(store, {
    get(t, k) {
      if (typeof k === "string" && !(k in t) && raw.lazy?.start?.has(k) && raw.lazy.wait.has(k)) raw.missed.add(k);
      return t[k];
    },
  });
  for (const n of EXTRA) if (!asked.has(n)) store[n] = null;
  raw.lazy = { done: had, wait: new Map(), fetch: lazyOne, start: new Set(asked.keys()) };
  for (const [n, got] of asked) {
    raw.lazy.wait.set(n, got.then((body) => { take(raw, n, body); raw.lazy.done.add(n); raw.lazy.wait.delete(n); }));
  }
  // Returning readers come from overview.json; merge them into the days they belong to. Every
  // figure of a day carries them, so the model is not handed out before it is in.
  await (raw.lazy.wait.get("overview") || Promise.resolve());
  for (const d of raw.x.overview?.days || []) {
    const day = raw.byDay.get(d.day);
    if (day && d.returning) day.returning = d.returning;
  }
  if (!early) await Promise.all([...raw.lazy.wait.values()]);
  raw.view = view;
  joinVisits(raw);
  raw.options = options(raw);
  raw.stamp = stampOf(raw);
  raw.liveStamp = raw.live?.generated_at || "";
  return raw;
}

// Every file the page start asked for is in (SKALD-101): then load()'s model is whole.
export function whole(m) {
  return !m?.lazy?.start || [...m.lazy.start].every((n) => !m.lazy.wait.has(n));
}

// The bar's "last updated": the live count's time today, else the last day recorded.
function stampOf(m) {
  if (m.live?.generated_at && m.live.day === m.today) return `Updated ${tzTime(m.live.generated_at)}`;
  return `Recorded to ${long(m.anchor)}`;
}

export function viewList(m) {
  return [["all", "All pages"], ...(m.views || []).map((v) => [v.slug, v.name])];
}

// ---------------------------------------------------------------- ranges
export function rangeOf(m, s) {
  if (s.range === "today") return { kind: "today", first: m.today, last: m.today, length: 1, days: [] };
  // Yesterday is the calendar day before today, recorded or not: before the
  // morning run it shows as not recorded yet, never as an older day.
  if (s.range === "yesterday") {
    const d = addDays(m.today, -1);
    return { kind: "history", first: d, last: d, length: 1, days: daysBetween(m, d, d) };
  }
  if (s.range === "all") return allTime(m);
  if (incOn(s)) return withToday(m, INC_RANGES[s.range]);
  let first, last = m.anchor;
  if (s.range === "custom") { first = s.from; last = s.to; }
  else first = addDays(m.anchor, -(Number.parseInt(s.range, 10) - 1));
  if (last > m.anchor) last = m.anchor;
  if (first > last) first = last;
  const length = dayDiff(first, last) + 1;
  return { kind: "history", first, last, length, days: daysBetween(m, first, last) };
}

/* "Include today" (period-dates.js; Summary and Pages only): the k calendar days ending
   today. The whole days before today are history's, as in any range (a day after the last
   recorded one is "missing", never zero); today is the live snapshot, one more day marked
   `live`, "ok" only while the live count is whole and verified. It is summed like any
   other day; charts leave it out (chartDays), and Compare does not compare it. */
export function withToday(m, k) {
  const first = addDays(m.today, -(k - 1));
  const days = daysBetween(m, first, addDays(m.today, -1));
  const L = m.live && m.live.day === m.today ? m.live : null;
  days.push(L && L.state === "ok" && L.figures ? { ...L.figures, day: m.today, state: "ok", live: true }
    : { day: m.today, state: L?.state === "withheld" ? "withheld" : "missing", live: true });
  return { kind: "history", inc: true, first, last: m.today, length: k, days };
}

/* All time (2.23, range=all): from the first day this site has data (history's first day, or
   the leads' first day, conversions.json `since`, when that is earlier) to the last whole day,
   summed from the same days as every other range: nothing new is counted. The page holds a
   window of days (app.json: 180); when the site's data begins before it, the range starts at
   the window's first day and says so (cut: the day the data begins, held: the days held), so
   no total claims days it does not have. */
export function allTime(m) {
  const conv = m.x?.conversions;
  const since = conv && conv.available && /^\d{4}-\d\d-\d\d$/.test(conv.since || "") ? conv.since : null;
  const begins = [m.firstDay, since].filter(Boolean).sort()[0] || m.anchor;
  const held = [...(m.byDay?.keys?.() || [])].sort()[0] || begins;
  const first = begins < held ? held : begins > m.anchor ? m.anchor : begins;
  const length = dayDiff(first, m.anchor) + 1;
  return { kind: "history", all: true, first, last: m.anchor, length, days: daysBetween(m, first, m.anchor), begins, cut: begins < held ? begins : null };
}

export function previousOf(m, r) {
  if (r.kind !== "history") return null;
  const last = addDays(r.first, -1), first = addDays(last, -(r.length - 1));
  return { kind: "history", first, last, length: r.length, days: daysBetween(m, first, last) };
}

export function daysBetween(m, first, last) {
  const out = [];
  for (let d = first; d <= last; d = addDays(d, 1)) {
    const e = m.byDay.get(d);
    if (e) out.push(e);
    else out.push({ day: d, state: m.firstDay && d < m.firstDay ? "before" : "missing" });
  }
  return out;
}

// The days a chart draws: from the first day history holds, never a run of
// empty slots before it - but at least a week, so one day is not one wide bar.
export function chartDays(r) {
  if (r.inc) r = { ...r, days: r.days.filter((d) => !d.live) };
  const i = r.days.findIndex((d) => d.state !== "before");
  if (i < 0) return r.days;
  return r.days.slice(Math.max(0, Math.min(i, r.days.length - 7)));
}

export function coverage(r) {
  const c = { ok: 0, partial: [], withheld: [], missing: [], before: 0 };
  for (const d of r.days) {
    if (d.state === "ok") c.ok += 1;
    else if (d.state === "before") c.before += 1;
    else (c[d.state] || c.missing).push(d.day);
  }
  c.complete = c.ok === r.length;
  return c;
}

// ------------------------------------------------------------------- sums
const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);
function merge(into, from) {
  for (const [k, v] of Object.entries(from)) {
    if (typeof v === "number") into[k] = (into[k] || 0) + v;
    else if (isObj(v)) merge(into[k] || (into[k] = {}), v);
  }
  return into;
}

/* A range's totals: every number and every nested {label: count} summed over
   its verified days only. `unmeasured` counts the verified days that lack a
   figure because they were collected before it existed; a tab that shows such
   a figure says so instead of summing some of the days. */
export function total(days) {
  const ok = days.filter((d) => d.state === "ok");
  if (!ok.length) return null;
  const out = {};
  for (const d of ok) merge(out, d);
  out.days = ok.length;
  out.unmeasured = {
    by: ok.filter((d) => !d.by).length,
    readers: ok.filter((d) => d.readers == null).length,
    visit: ok.filter((d) => !d.visit).length,
    health: ok.filter((d) => !d.statuses).length,
    returning: ok.filter((d) => !d.returning).length,
    ai_formats: ok.filter((d) => !d.ai_formats).length,
    ai_reads: ok.filter((d) => !d.ai_reads).length,
    first_touch: ok.filter((d) => !d.first_touch).length,
  };
  return out;
}

// The figures a tab reads for the chosen range: totals of the days, or today's snapshot.
export function figures(m, s) {
  const r = rangeOf(m, s);
  if (r.kind === "today") return { r, t: m.live && m.live.state === "ok" && m.live.day === m.today ? m.live.figures : null, live: true };
  return { r, t: total(r.days), cov: coverage(r) };
}

// ---------------------------------------------------------------- filters
// Which global filters each tab can apply is its `filters` option (js/tabs/s-*.js); the rest
// are shown greyed, with a reason.

export function pathMatch(s) {
  if (!s.path) return () => true;
  const p = s.path.toLowerCase();
  return s.pathmode === "starts" ? (x) => String(x).toLowerCase().startsWith(p) : (x) => String(x).toLowerCase().includes(p);
}

// {label: n} -> [[label, n]], biggest first, keeping only labels the filter lets through.
export function ranked(obj, keep = () => true) {
  return Object.entries(obj || {}).filter(([k, v]) => v && keep(k)).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

function options(m) {
  const seen = { country: new Set(), source: new Set(), device: new Set(), browser: new Set(), campaign: new Set(), referrer: new Set() };
  const add = (by) => { if (!by) return; for (const k of Object.keys(seen)) for (const v of Object.keys(by[k] || {})) seen[k].add(v); };
  for (const d of m.byDay.values()) add(d.by);
  add(m.live?.figures?.by);
  for (const j of m.journeys || []) for (const k of Object.keys(seen)) if (j[k]) seen[k].add(j[k]);
  // The stored days' visits are not all on the page (SKALD-99): their values come with app.json.
  for (const [k, list] of Object.entries(m.visitValues || {})) if (seen[k] && Array.isArray(list)) for (const v of list) if (v) seen[k].add(v);
  for (const k of Object.keys(seen)) seen[k].delete("(all others)");
  const out = {};
  for (const [k, set] of Object.entries(seen)) out[k] = [...set].sort();
  return out;
}

// ---------------------------------------------------------------- refresh
// POST <page>/refresh: the helper runs `live` for this site only (#43) and answers JSON
// {ok, result: ran|recent|busy|failed} when asked for it; an older helper answers 303 back
// to the page, which is a plain ok.
export async function refresh(m) {
  if (DEMO.on) return { ok: false, message: `${DEMO_SAYS} The figures here are a fixed sample.` };
  try {
    const res = await fetch(m.refreshUrl || "refresh", { method: "POST", credentials: "same-origin", redirect: "follow", cache: "no-store", headers: { ...csrfHeaders(), Accept: "application/json" } });
    if (res.ok && /json/.test(res.headers.get("Content-Type") || "")) {
      const body = await res.json().catch(() => null);
      if (body?.result === "failed" || body?.ok === false) return { ok: false, result: "failed", message: "The count did not finish; figures update by themselves anyway." };
      return { ok: true, result: body?.result || "ran", recent: body?.result === "recent" };
    }
    if (res.ok) return { ok: true, result: "ran" };
    if (res.status === 403) return { ok: false, message: "Refresh refused: it only works from this page." };
    if (res.status === 502 || res.status === 504) return { ok: false, message: "The refresh helper is not running; figures still update every few minutes." };
    return { ok: false, message: `Refresh failed (${res.status}); figures still update every few minutes.` };
  } catch {
    return { ok: false, message: "Refresh failed: the server could not be reached." };
  }
}

// ---------------------------------------------------------------- compare
/* "Compare to previous period": the range against the one just before it,
   of the same length. Given only when both are whole - every day verified -
   otherwise `why` says what stands in the way, in words a tab can show. */
export function comparison(m, s) {
  const r = rangeOf(m, s);
  if (!s.cmp) return { on: false };
  if (r.kind === "today") return { on: true, ok: false, why: "Today is live and partial, so it is never compared. Pick Yesterday or longer to compare." };
  const prev = previousOf(m, r);
  const cov = coverage(r), pcov = coverage(prev);
  if (!cov.complete) return { on: true, ok: false, prev, why: `Not compared: only ${cov.ok} of this range's ${r.length} days are whole and verified.` };
  if (!pcov.complete) {
    const held = pcov.ok ? `only ${pcov.ok} of its ${r.length} days are whole and verified` : "history does not reach back that far yet";
    return { on: true, ok: false, prev, why: `Not compared: the ${r.length} days before (${prev.first} to ${prev.last}) are not complete; ${held}.` };
  }
  return { on: true, ok: true, prev, prevT: total(prev.days), shift: r.length };
}

// The day a period earlier, for a chart's ghost series: same position in the previous range.
export function ghostDay(m, shift) {
  return (d) => {
    const e = m.byDay.get(addDays(d.day, -shift));
    return e && e.state === "ok" ? e : null;
  };
}

// Markers (deploys, rule changes, internal-address changes, notes) by day, for the charts.
export function markersByDay(m) {
  const out = new Map();
  for (const k of m.x?.markers?.markers || []) {
    const day = k.day || String(k.at || "").slice(0, 10);
    if (!day) continue;
    (out.get(day) || out.set(day, []).get(day)).push(k);
  }
  return out;
}

/* Only a later count replaces the one on screen (#50): a file drawn from an older
   count (an overlapping run) never takes the page back in time. */
export function newerStamp(next, have) {
  if (!next || next === have) return false;
  const a = Date.parse(next), b = Date.parse(have);
  return Number.isNaN(a) || Number.isNaN(b) ? true : a > b;
}

/* The footer's "next": the live count comes every_s seconds after the last one (the measured
   gap between rounds, runs.py; 120 s when unknown). A round of many sites takes minutes,
   so "any moment" only once that time has passed (#54). */
export function nextWords(L, now = Date.now()) {
  const every = Number(L?.every_s) > 0 ? Number(L.every_s) : 120;
  const left = Date.parse(L?.generated_at) + every * 1000 - now;
  return left > 0 ? `next in about ${Math.max(1, Math.round(left / 60000))} min` : "next any moment";
}

/* Latest first: by start, and visits that started in the same minute by their order
   in the count (seq), so the one that came last is on top (#53). */
export const latestFirst = (a, b) => String(b.start).localeCompare(String(a.start)) || (Number(b.seq) || 0) - (Number(a.seq) || 0);
