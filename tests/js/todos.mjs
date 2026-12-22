// Insights' cards and Not found's lost pages (2.35; #5, #6: only open problems; js/tabs/todos.js,
// todo-words.js, todo-marks.js, todo-send.js, nf-lost.js): the cards drawn from todos.json, three
// plain lines each with no counts, its pill, Fix this and Open; every open leaving page in one card
// (todo=leave); a failed fix (the log's re-check, not the live check) under "Fixes that failed";
// one link to the fixes being checked (show=checking); "Nothing to fix right now."; Open kept in
// the address (todo=<id>) with the list and the marks (none without accounts, said why); Copy
// link with its green tick, the CSV's words, Send to team only with a mail server and a team, a
// to-do the address names that is not on the list; the lost pages' three tabs (nfk) and the
// server switch (nfsrv); and the owner's copy rule: every path gets copy + open, every line to
// paste and every word value the copy icon.
//
//   node tests/js/todos.mjs
import assert from "node:assert/strict";
import { mock } from "node:test";
import { install } from "./dom-lite.mjs";

install();
Object.assign(globalThis.location, { origin: "https://app.example.com", pathname: "/traffic/example.com/", href: "https://app.example.com/traffic/example.com/" });
const copied = [];
Object.defineProperty(globalThis.navigator, "clipboard", { configurable: true, value: { writeText: async (t) => { copied.push(t); } } });
const posted = [];
let helper = null;            // what the helper answers to GET settings/todos (null: 404)
globalThis.fetch = async (path, opts = {}) => {
  if (opts.method === "POST") {
    const body = JSON.parse(opts.body);
    posted.push([path, body]);
    if (path === "settings/todos") {
      for (const item of body.items || [body.item]) helper.marks = { ...helper.marks, [item]: { state: body.state, day: "2026-10-25", at: "2026-10-25T10:00:00Z", first_day: "2026-10-25" } };
      return { ok: true, status: 200, json: async () => ({ ok: true, marks: helper.marks }) };
    }
    return { ok: true, status: 200, json: async () => ({ ok: true, sent_to: "dev@example.com", file: "old-pages.csv" }) };
  }
  if (!helper) return { ok: false, status: 404, json: async () => ({ ok: false, error: "not found" }) };
  return { ok: true, status: 200, json: async () => structuredClone({ ok: true, ...helper }) };
};
const tick = (ms = 5) => new Promise((r) => setTimeout(r, ms));

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const S = await import(new URL("state.js", JS));
await import(new URL("sections.js", JS));
const K = await import(new URL("routekeys.js", JS));
const U = await import(new URL("urlactions.js", JS));
const { ME } = await import(new URL("access.js", JS));
const T = await import(new URL("tabs/todos.js", JS));
const M = await import(new URL("tabs/todo-marks.js", JS));
const SEND = await import(new URL("tabs/todo-send.js", JS));
const L = await import(new URL("tabs/nf-lost.js", JS));
U.setSiteBase("example.com");
const text = (el) => el.textContent;
const go = (hash) => { history.replaceState(null, "", hash); };

// ---- a todos.json and a lost_pages.json as the data layer writes them
const cols = (...c) => c.map(([key, label, kind]) => ({ key, label, ...(kind === "path" ? { path: true } : kind ? {} : { num: true }) }));
const lostTodo = { id: "lost-pages", kind: "lost", subject: null, tag: "Lost traffic", tone: "bad", title: "Send old pages somewhere useful",
  proof: "2 old page addresses answered 'not found' from 1 Oct to 30 Oct: people asked 9 times, search engines 4 times, AI 2 times.",
  todo: "Redirect each to the closest live page.", check: "the not-found answers to the same addresses", figures: { paths: 2 }, qualifies: true,
  columns: cols(["path", "Old address", "path"], ["people", "People"], ["target", "Closest live page", "path"], ["match", "How close", "text"]),
  rows: [{ path: "/old-pricing/", people: 7, target: "/pricing/", match: "likely" }, { path: "/gone/", people: 2, target: null, match: null }],
  rows_total: 2, file: "old-pages.csv", open: { tab: "site/notfound", nfk: "lost", name: "Site > Not found" }, state: "open", marked: null, recheck: null,
  window: { first: "2026-10-01", last: "2026-10-30", days: 30 } };
const leaveTodo = { ...lostTodo, id: "leave-0a1b2c3d", kind: "leave", subject: "/our-focus/", tag: "Leaving", tone: "warn", title: "Make /our-focus/ lead somewhere",
  columns: cols(["source", "Came from", "text"], ["visits", "Visits"]), rows: [{ source: "google", visits: 18 }], file: "landing-visits.csv",
  open: { tab: "traffic/pages", page: "/our-focus/", name: "Traffic > Pages" } };
const doneTodo = { ...lostTodo, id: "server-errors", kind: "errors", title: "Fix the server errors", tag: "Broken", state: "done",
  marked: { state: "done", day: "2026-10-20", first_day: "2026-10-20" }, columns: cols(["path", "Address", "path"], ["errors", "Server errors"]),
  rows: [{ path: "/wp-json/", errors: 18 }], file: "server-errors.csv", open: { tab: "site/health", name: "Site > Health" },
  recheck: { verdict: "fixed", words: "Fixed: 0 server errors since 20 Oct.", days: 4 } };
const todos = { window: { first: "2026-10-01", last: "2026-10-30", days: 30, of: 30 }, marks: true, todos: [lostTodo, leaveTodo, doneTodo],
  withheld: [{ id: "ai-markdown", title: "Give AI the Markdown copies it asks for", why: "ai-markdown: pages 3 against 2" }] };
const lost = { window: { first: "2026-10-01", last: "2026-10-30", days: 30, of: 30 }, marks: true,
  totals: { paths: 2, people: 9, search: 4, ai: 2, md_paths: 2, md_live: 1, md_asks: 6, md_live_asks: 5 },
  lost: [{ path: "/old-pricing/", people: 7, search: 3, ai: 1, target: "/pricing/", match: "likely", marked: null,
    nginx: "location = /old-pricing/ { return 301 /pricing/; }", apache: "Redirect 301 /old-pricing/ /pricing/",
    gone: { nginx: "location = /old-pricing/ { return 410; }", apache: "Redirect gone /old-pricing/" } },
  { path: "/gone/", people: 2, search: 1, ai: 1, target: null, match: null, marked: "2026-10-24",
    nginx: "location = /gone/ { return 410; }", apache: "Redirect gone /gone/", gone: null }],
  markdown: { live: [{ path: "/pricing.md", ai: 5, page: "/pricing/", nginx: "location = /pricing.md { return 301 /pricing/; }", apache: "Redirect 301 /pricing.md /pricing/" }],
    other: [{ path: "/old.md", ai: 1, page: null, nginx: "location = /old.md { return 410; }", apache: "Redirect gone /old.md" }] },
  fixed: [{ path: "/gone/", marked_day: "2026-10-24", days: 1, people: 0, search: 0, ai: 0, bots: 0, served: 0, verdict: "fixed", today: null }],
  withheld: [] };
const m = { x: { todos, lost_pages: lost } };

// ---- the address keys are listed, and kept on their own tab only
for (const k of ["todo", "nfk", "nfsrv", "tdsend"]) assert.ok(K.KEYS.has(k), `${k} in routekeys.js`);
assert.equal(K.KEYS.get("tdsend").kind, "overlay");
for (const k of S.KNOWN()) assert.ok(K.KEYS.has(k), `${k} is listed`);
assert.equal(S.hashFor({ ...S.read(), tab: "overview/insights", todo: "lost-pages" }), "#overview/insights?todo=lost-pages");
assert.equal(S.hashFor({ ...S.read(), tab: "site/notfound", nfk: "md", nfsrv: "apache" }), "#site/notfound?nfk=md&nfsrv=apache");
assert.equal(S.hashFor({ ...S.read(), tab: "traffic/pages", todo: "lost-pages", nfk: "md" }), "#traffic/pages", "another tab starts without them");

// ---- #5, #6: only open problems. Without accounts: the cards, three plain lines each,
// its pill, Fix this and Open; a withheld to-do named; the done one (passed) behind one link
const W = await import(new URL("tabs/todo-words.js", JS));
ME.mode = "basic";
go("#overview/insights");
let box = T.todoSection(m, S.read());
await tick();
const cards = () => box.querySelectorAll("article.td");
const cardOf = (id) => cards().find((a) => a.id === `td-${id}`);
assert.deepEqual(cards().map((a) => a.id), ["td-lost-pages", "td-leave"], "two open problems; the passed fix is not a card");
assert.ok(text(box).includes("To do this week") && !text(box).includes("Fixes that failed"));
const lostCard = cardOf("lost-pages");
assert.equal(text(lostCard.querySelector("h3")), "Old pages answer \"Page not found\"");
assert.ok(text(lostCard).includes("Do: Redirect each to the closest live page, or answer 410 gone."));
assert.equal(text(lostCard.querySelector(".td-tag")), "Needs fixing");
assert.ok(!/\d/.test(text(lostCard).replace("410", "")), "no counts, percentages or dates on the card");
assert.equal(text(cardOf("leave").querySelector("h3")), "1 page loses its readers");
const btnWords = (el) => el.querySelectorAll(".td-acts")[0].querySelectorAll("button").map(text);
assert.deepEqual(btnWords(lostCard), ["Fix this", "Open"], "one main button and Open, nothing else");
for (const gone of ["Download CSV", "Copy link", "Send to team", "Fix all", "Mark done", "Show the list", "Proof"]) assert.ok(!text(box).includes(gone), `${gone}: not on the overview`);
assert.ok(text(box).includes("left out: the second count disagreed"), "a withheld to-do is named");
assert.ok(box.querySelector(".note .ua-host button.ua-copy"), "its reason has the copy icon");
const link = box.querySelector(".td-checking a");
assert.equal(text(link), "1 fix passed");
link.click();
assert.equal(new URLSearchParams(location.hash.split("?")[1]).get("show"), "checking");
assert.equal(S.hashFor({ ...S.read(), tab: "overview/insights" }), "#overview/insights?show=checking", "kept in the address");
box = T.todoSection(m, S.read());
const passed = cardOf("server-errors");
assert.ok(passed && text(passed.querySelector(".td-verdict.v-fixed")) === "Passed" && text(passed).includes("Server errors: your fix worked"));
assert.deepEqual(btnWords(passed), ["Open"], "nothing to fix: no Fix this");
assert.ok(text(box).includes("Back to the open problems"));
go("#overview/insights");

// ---- Open: the address keeps it; the to-do's own table, its smaller actions and its tab;
// the rows' paths get copy + open, words copy alone
box = T.todoSection(m, S.read());
cardOf("lost-pages").querySelectorAll("button").find((b) => text(b) === "Open").click();
assert.equal(new URLSearchParams(location.hash.split("?")[1]).get("todo"), "lost-pages");
box = T.todoSection(m, S.read());
await tick();
const card = box.querySelector("article.td-on");
assert.ok(card && btnWords(card).includes("Close"));
assert.deepEqual(card.querySelectorAll(".td-more button").map(text), ["Mark done", "Not now"], "no accounts: no Check again (todo-check.mjs has it)");
const markBtn = card.querySelectorAll("button").find((b) => text(b) === "Mark done");
assert.ok(markBtn.hasAttribute("disabled") && markBtn.title === M.WHY.basic, "without accounts: says why on the button");
assert.ok(card.querySelector("a.td-open") && text(card.querySelector("a.td-open")).startsWith("See it in "), "where it shows: a quiet link");
const listed = card.querySelector(".td-list");
assert.ok(listed.querySelectorAll("a.ua-open").some((a) => a.getAttribute("href") === "https://example.com/old-pricing/"), "old address: open");
assert.ok(listed.querySelectorAll("a.ua-open").some((a) => a.getAttribute("href") === "https://example.com/pricing/"), "closest page: open");
assert.ok(text(listed).includes("Same topic") && text(listed).includes("none close"));
// Every open leaving page in one card: todo=leave, or a page's own id from a mail's link.
for (const id of ["leave", "leave-0a1b2c3d"]) {
  go(`#overview/insights?todo=${id}`);
  box = T.todoSection(m, S.read());
  const on = box.querySelector("article.td-on");
  assert.equal(on && on.id, "td-leave", id);
  assert.ok(on.querySelector(".td-list a.ua-open").getAttribute("href") === "https://example.com/our-focus/", "the page: copy and open");
  assert.ok(on.querySelector(".td-list a.td-open"), "each page's figures: its tab");
}

// ---- the words: one map, from the to-do's own fields; a number only where it is the message
{
  const failedSitemap = { id: "sitemap", kind: "sitemap", figures: { paths: 3 }, rows: [], recheck: { verdict: "not_yet", still: [["/news_sitemap.xml", 8]], still_total: 1 } };
  assert.deepEqual(W.cardWords([failedSitemap], "failed"), { title: "1 of 3 sitemaps is still missing",
    why: "Crawlers keep asking for /news_sitemap.xml and find nothing.", act: "Publish it, or redirect it to your sitemap." });
  const failedLost = { ...lostTodo, recheck: { verdict: "not_yet", still: [["/old-pricing/", 6], ["/gone/", 1]], still_total: 2 } };
  assert.equal(W.cardWords([failedLost], "failed").act, "Redirect /old-pricing/ to /pricing/ first: it is asked for most since your fix.");
  assert.equal(W.cardWords([{ ...failedLost, recheck: { still: [["/gone/", 1]], still_total: 1 } }], "failed").title, "An old page still answers \"Page not found\"");
  const leaves = [1, 2, 3].map((i) => ({ ...leaveTodo, id: `leave-${i}`, rows: [{ source: "Search engine", visits: 9 }, { source: "Direct or unknown", visits: 3 }] }));
  assert.deepEqual(W.cardWords(leaves, "open"), { title: "3 pages lose their readers", why: "People land here from search and leave without a next step.", act: "Add a clear next step on each page." });
  assert.equal(W.cardWords([leaveTodo], "open").why, "People land here and leave without a next step.", "not from search: not said");
  assert.equal(W.cardWords([doneTodo], "checking").title, "Server errors: checking your fix");
  for (const st of ["open", "failed", "checking", "passed"]) {
    for (const t of [lostTodo, doneTodo, failedSitemap, { ...lostTodo, kind: "markdown" }]) {
      const w = W.cardWords([t], st);
      assert.ok(w.title && w.why && w.act, `${t.kind} ${st}: three lines`);
    }
  }
  // The status: the log's re-check decides, even after a passing live check (state fixed).
  const fixedMark = { state: "fixed", day: "2026-11-02" };
  const sm = { ...failedSitemap, state: "fixed", marked: fixedMark, status: "failed" };
  assert.equal(T.statusOf(sm, fixedMark), "failed");
  assert.equal(T.statusOf({ ...sm, status: undefined }, fixedMark), "failed", "from the verdict when the file has no status");
  assert.equal(T.statusOf(sm, { state: "done", day: "2026-11-09" }), "checking", "a mark made since the update: checking");
  assert.equal(T.statusOf(lostTodo, null), "open");
  assert.equal(T.statusOf(lostTodo, { state: "notnow", day: "2026-11-09" }), "notnow");
  // A failed fix is a card under "Fixes that failed" with its still-failing list.
  const fm = { x: { todos: { ...todos, withheld: [], todos: [sm] } } };
  go("#overview/insights");
  box = T.todoSection(fm, S.read());
  assert.ok(text(box).includes("Fixes that failed") && text(cardOf("sitemap").querySelector(".td-verdict")) === "Failed");
  assert.equal(text(cardOf("sitemap").querySelector("h3")), "1 of 3 sitemaps is still missing");
  go("#overview/insights?todo=sitemap");
  box = T.todoSection({ x: { todos: { ...todos, withheld: [], todos: [{ ...sm, columns: [], file: "sitemap-asks.csv", open: { tab: "site/notfound", name: "Site > Not found" } }] } } }, S.read());
  assert.ok(text(box.querySelector("article.td-on .td-list")).includes("/news_sitemap.xml"), "Open: the addresses still failing");
  // #23: a failed lost-pages fix, opened: where to send each page still failing; the
  // addresses only bots ask for in one quiet line; Check again, Undo and History only.
  const lostMark = { state: "done", day: "2026-11-02", first_day: "2026-11-02" };
  const botsLost = { ...lostTodo, state: "done", marked: lostMark, status: "failed",
    rows: [...lostTodo.rows, { path: "/wp-/", people: 0, target: null, match: null }],
    recheck: { marked_day: "2026-11-02", days: 7, verdict: "not_yet", figures: { asked: 9 },
      still: [["/old-pricing/", 6], ["/wp-/", 2], ["/_astro/", 1]], still_total: 3, bots_only: ["/_astro/", "/wp-/"] } };
  const lm = { x: { todos: { ...todos, withheld: [], todos: [botsLost] } } };
  go("#overview/insights");
  box = T.todoSection(lm, S.read());
  const face = cardOf("lost-pages");
  assert.ok(text(face).includes("Redirect /old-pricing/ to /pricing/") && !text(face).includes("/wp-/"), "the message names a real page");
  go("#overview/insights?todo=lost-pages");
  box = T.todoSection(lm, S.read());
  const op = cardOf("lost-pages");
  assert.equal(text(op.querySelector(".td-sub")), "Still not found since your fix on 2 Nov");
  const trs = op.querySelectorAll(".td-list tbody tr");
  assert.equal(trs.length, 1, "only the real page");
  assert.ok(text(trs[0]).includes("/old-pricing/") && text(trs[0]).includes("/pricing/"), "and where to send it");
  assert.ok(!op.querySelector(".td-list input[type=search]"), "no search box on a short list");
  assert.ok(text(op.querySelector(".td-bots")).startsWith('2 addresses only bots ask for stay "not found". That is right for them.'));
  assert.ok(!text(op.querySelector(".td-bots")).includes("/wp-/"), "folded");
  const acts = op.querySelectorAll(".td-more button").map(text);
  assert.ok(acts.includes("Undo") && acts.every((w) => ["Check again", "Undo"].includes(w)), `only Check again and Undo: ${acts}`);
  assert.ok(!op.querySelector("a.td-open:not(.td-hist)"), "no See it in: the list is here");
  op.querySelector(".td-bots a").click();
  assert.equal(new URLSearchParams(location.hash.split("?")[1] || "").get("tdbots"), "lost-pages", "shown in the address");
  box = T.todoSection(lm, S.read());
  assert.ok(text(cardOf("lost-pages").querySelector(".td-bots")).includes("/wp-/"), "the bot-only addresses, shown");
  // SKALD-115: a failed server-errors fix is judged on its last 7 days: each address with its
  // errors and its last error; the addresses with errors only before them, and the folded tail,
  // in a quiet line each; the card's words say who got them, from the re-check's own figures.
  const errMark = { state: "done", day: "2026-10-29", first_day: "2026-10-29" };
  const failedErr = { ...doneTodo, marked: errMark, status: "failed", figures: { errors: 90, paths: 4, people: 12 },
    recheck: { marked_day: "2026-10-29", days: 7, since_days: 52, first: "2026-12-14", last: "2026-12-20",
      verdict: "not_yet", figures: { errors: 60, people: 0 }, still: [["/book-demo/", 40, "2026-12-17"], ["/", 18, "2026-12-15"]],
      still_total: 2, other: 2, earlier: 451 } };
  const ew = W.cardWords([failedErr], "failed");
  assert.deepEqual(ew, { title: "Server errors came back after your fix", why: "Only bots got them in the last 7 days; no person did.",
    act: "Send these addresses to your developer or host." });
  assert.equal(W.cardWords([{ ...failedErr, recheck: { ...failedErr.recheck, figures: { errors: 60, people: 3 } } }], "failed").why,
    "People got some of them in the last 7 days.");
  assert.equal(W.cardWords([{ ...failedErr, recheck: { ...failedErr.recheck, since_days: 5, days: 5 } }], "failed").why,
    "Only bots got them since your fix; no person did.");
  assert.equal(W.cardWords([{ ...failedErr, recheck: { ...failedErr.recheck, figures: { errors: 60 } } }], "failed").why,
    "Your log still finds server errors in the last 7 days.", "a file from before SKALD-115: people not known");
  assert.equal(W.cardWords([{ ...failedErr, recheck: { ...failedErr.recheck, still: [], still_total: 0 } }], "failed").act,
    "Ask your developer or host: the errors are spread over many addresses.");
  go("#overview/insights?todo=server-errors");
  box = T.todoSection({ x: { todos: { ...todos, withheld: [], todos: [failedErr] } } }, S.read());
  const ev = cardOf("server-errors");
  assert.equal(text(ev.querySelector(".td-sub")), "Server errors in the last 7 days (your fix: 29 Oct)");
  assert.deepEqual(ev.querySelectorAll(".td-list thead th").map((x) => text(x).replace(/[↕↑↓▲▼]/g, "").trim()), ["Address", "Server errors", "Last error"]);
  const er = ev.querySelectorAll(".td-list tbody tr").map(text);
  assert.ok(er[0].includes("/book-demo/") && er[0].includes("40") && er[0].includes("17 Dec"), er[0]);
  assert.ok(er[1].includes("15 Dec"), er[1]);
  assert.equal(text(ev.querySelector(".td-earlier")), "451 other addresses had server errors after your fix, but none in the last 7 days.");
  assert.equal(text(ev.querySelector(".td-other")), '2 more errors on addresses folded together ("all others"): not one address to send.');
  assert.ok(!text(ev).includes("Still failing"), "no longer says still failing");
  assert.ok(!ev.querySelector(".td-outages"), "no outage: no outage line");
  // SKALD-116: a short outage is one line above the addresses, in the site's own time; when it
  // holds every error, the card asks for the host, not for a list of addresses.
  const TZ = await import(new URL("tz.js", JS));
  TZ.setZone("site", "America/New_York");
  const outage = { day: "2026-12-17", from: "04:49", to: "04:56", minutes: 8, errors: 160, paths: 32 };
  box = T.todoSection({ x: { todos: { ...todos, withheld: [], todos: [{ ...failedErr, recheck: { ...failedErr.recheck, outages: [outage] } }] } } }, S.read());
  const eo = cardOf("server-errors").querySelector(".td-outages");
  assert.equal(text(eo.querySelector("li")), "Site down 17 Dec, 04:49–04:56 New York time (8 minutes): 160 server errors on 32 addresses.");
  assert.equal(text(eo.querySelector(".note")), "These addresses failed because the whole site did, so they are not listed one by one.");
  const onlyOutage = { ...failedErr, recheck: { ...failedErr.recheck, still: [], still_total: 0, other: 0, earlier: 0, figures: { errors: 161, people: 0 }, outages: [outage, { ...outage, day: "2026-12-18", paths: 1, errors: 1, minutes: 1 }] } };
  assert.equal(W.cardWords([{ ...onlyOutage, recheck: { ...onlyOutage.recheck, other: 9, figures: { errors: 170, people: 0 } } }], "failed").act,
    "Ask your developer or host: the errors are spread over many addresses.", "errors left outside the outages, in the folded tail");
  assert.equal(W.cardWords([onlyOutage], "failed").act, "Ask your host why the whole site stopped answering for some minutes.");
  box = T.todoSection({ x: { todos: { ...todos, withheld: [], todos: [onlyOutage] } } }, S.read());
  const two = cardOf("server-errors").querySelectorAll(".td-outages li").map(text);
  assert.equal(two[1], "Site down 18 Dec, 04:49–04:56 New York time (1 minute): 1 server error on 1 address.");
  assert.equal(text(cardOf("server-errors").querySelector(".td-outages .note")), "Their addresses failed because the whole site did, so they are not listed one by one.");
  const openOutage = { ...doneTodo, state: "open", marked: null, recheck: null, status: "open", figures: { errors: 160, paths: 0, people: 2, outages: 1, outage_errors: 160 },
    outages: [outage], rows: [], rows_total: 0 };
  assert.equal(W.cardWords([{ ...openOutage, figures: { ...openOutage.figures, errors: 170 } }], "open").title,
    "Your server fails to answer some pages", "some errors outside the outages, even with no address named");
  assert.deepEqual(W.cardWords([openOutage], "open"), { title: "Your site went down for some minutes",
    why: "People who ask for them get an error page.", act: "Ask your host why the whole site stopped answering." });
  assert.ok(text(T.list(openOutage).querySelector(".td-outages li")).startsWith("Site down 17 Dec, 04:49–04:56"));
  assert.ok(!T.list({ ...openOutage, kind: "lost" }).querySelector(".td-outages"), "only server errors have outages");
  TZ.setZone("site", "UTC");
  go("#overview/insights?todo=server-errors");
  // The same window for old pages (and .md copies, sitemaps): their last day asked, the earlier ones apart.
  const lostWin = { ...botsLost, recheck: { ...botsLost.recheck, since_days: 52, days: 7, earlier: 3,
    still: [["/old-pricing/", 6, "2026-12-19"], ["/wp-/", 2, "2026-12-18"], ["/_astro/", 1, "2026-12-14"]] } };
  assert.equal(W.cardWords([lostWin], "failed").act, "Redirect /old-pricing/ to /pricing/.", "one real page left: no 'first'");
  assert.equal(W.cardWords([{ ...lostWin, recheck: { ...lostWin.recheck, bots_only: [] } }], "failed").act,
    "Redirect /old-pricing/ to /pricing/ first: it is asked for most in the last 7 days.");
  go("#overview/insights?todo=lost-pages");
  box = T.todoSection({ x: { todos: { ...todos, withheld: [], todos: [lostWin] } } }, S.read());
  const lv = cardOf("lost-pages");
  assert.equal(text(lv.querySelector(".td-sub")), "Still not found in the last 7 days (your fix: 2 Nov)");
  assert.deepEqual(lv.querySelectorAll(".td-list thead th").map((x) => text(x).replace(/[↕↑↓▲▼]/g, "").trim()), ["Old address", "Send it to", "Last asked"]);
  assert.ok(text(lv.querySelector(".td-list tbody tr")).includes("19 Dec"));
  assert.equal(text(lv.querySelector(".td-earlier")), "3 other addresses were still asked for after your fix, but not in the last 7 days.");
  go("#overview/insights?todo=server-errors");
  // Fewer days since the mark than the window: since the fix, and no earlier line.
  box = T.todoSection({ x: { todos: { ...todos, withheld: [], todos: [{ ...failedErr, recheck: { ...failedErr.recheck, since_days: 5, days: 5, earlier: 0, other: 0 } }] } } }, S.read());
  assert.equal(text(cardOf("server-errors").querySelector(".td-sub")), "Server errors since your fix on 29 Oct");
  assert.ok(!cardOf("server-errors").querySelector(".td-earlier") && !cardOf("server-errors").querySelector(".td-other"));
  // Nothing open: one line.
  go("#overview/insights");
  box = T.todoSection({ x: { todos: { ...todos, withheld: [], todos: [doneTodo] } } }, S.read());
  assert.ok(text(box).includes("Nothing to fix right now.") && !box.querySelector("article.td"));
}

// ---- the CSV says the words, not the codes
const { csv } = await import(new URL("table.js", JS));
const written = csv(T.columnsOf(lostTodo), lostTodo.rows);
assert.ok(written.startsWith("Old address,People,Closest live page,How close"));
assert.ok(written.includes("/old-pricing/,7,/pricing/,Same topic") && written.includes("/gone/,2,,No good match"));

// ---- 2.41, one button: Fix this; the link is the copy icon beside the title (green tick for 1.5 s)
go("#overview/insights");
box = T.todoSection(m, S.read());
mock.timers.enable({ apis: ["setTimeout"] });
const copyLink = cardOf("lost-pages").querySelector(".td-title button.ua-copy");
assert.equal(copyLink.getAttribute("aria-label"), 'Copy the link to "Old pages answer "Page not found""');
copyLink.click();
await Promise.resolve(); await Promise.resolve();
assert.ok(copied.at(-1).endsWith("#overview/insights?todo=lost-pages") && copied.at(-1).startsWith("https://app.example.com/traffic/example.com/"), copied.at(-1));
assert.ok(cardOf("lost-pages").querySelector(".td-title .ua").classList.contains("ua-ok"), "the green tick");
mock.timers.tick(U.TIMING.tick);
assert.ok(!cardOf("lost-pages").querySelector(".td-title .ua").classList.contains("ua-ok"));
mock.timers.reset();
cardOf("lost-pages").querySelectorAll("button").find((b) => text(b) === "Fix this").click();
let q = new URLSearchParams(location.hash.split("?")[1]);
assert.deepEqual([q.get("todo"), q.get("fix")], ["lost-pages", "1"]);
go("#overview/insights");
cardOf("leave").querySelectorAll("button").find((b) => text(b) === "Fix this").click();
q = new URLSearchParams(location.hash.split("?")[1]);
assert.deepEqual([q.get("todo"), q.get("fix")], ["leave", "1"], "the leaving pages' card: all of them");
// New to-dos (first_seen in the window's last 7 days): still worked out for the mail and the agent.
assert.deepEqual(T.newOnes([{ id: "a", first_seen: "2026-10-24" }, { id: "b", first_seen: "2026-10-23" }, { id: "c" }], { last: "2026-10-30" }).map((t) => t.id), ["a"]);
go("#overview/insights");

// ---- Me's lines: the same rules as closest_page.rules
const FX = await import(new URL("tabs/todo-fix.js", JS));
assert.deepEqual(FX.rules("/old-pricing/", "/pricing/"), { nginx: "location = /old-pricing/ { return 301 /pricing/; }", apache: "Redirect 301 /old-pricing/ /pricing/" });
assert.deepEqual(FX.rules("/gone/", null), { nginx: "location = /gone/ { return 410; }", apache: "Redirect gone /gone/" });
assert.deepEqual(FX.rules("/caf%C3%A9 x/", "/"), { nginx: null, apache: null }, "a space: written by hand");
assert.deepEqual(FX.rules("/a/?utm=1", "/b/"), FX.rules("/a/", "/b/"), "the query is not part of the rule");
assert.equal(FX.serverOf({ server: "Apache/2.4" }), "apache");
assert.equal(FX.serverOf({ server: "LiteSpeed" }), "apache");
assert.equal(FX.serverOf({}), "nginx");
const lines = FX.linesFor(lostTodo, lostTodo.rows, "nginx");
assert.ok(lines.text.includes("location = /old-pricing/ { return 301 /pricing/; }") && lines.text.includes("location = /gone/ { return 410; }   # no live page close to it"));
assert.equal(lines.count, 2);
assert.ok(FX.linesFor({ kind: "markdown" }, [{ path: "/pricing.md", page: "/pricing/" }], "apache").text.includes("RewriteCond %{REQUEST_FILENAME} !-f"));

// ---- a to-do the address names that is not on the list
go("#overview/insights?todo=sitemap");
box = T.todoSection(m, S.read());
assert.ok(text(box).includes("That to-do is not on the list now"));
assert.equal(await SEND.openSendKey("sitemap", m), SEND.GONE);
assert.ok((await SEND.openSendKey("lost-pages", m)).startsWith("Send to team is not offered here"), "no accounts: the reason");

// ---- with accounts, an admin, a mail server and a team: marks and Send to team
ME.mode = "sessions";
helper = { marks: {}, role: "admin", can_mark: true, mail: { ready: true, why: "" }, team: [{ id: 2, email: "dev@example.com", role: "viewer" }] };
await M.loadMarks(true);
go("#overview/insights");
box = T.todoSection(m, S.read());
assert.ok(!box.querySelectorAll("button").some((b) => text(b) === "Send to team"), "inside Fix this, not on the card");
assert.equal(text(cardOf("server-errors").querySelector(".td-tag")), "Needs fixing", "the helper's marks win: the done to-do is open again");

// ---- 2.41: Fix this, "Who will do it?" (js/tabs/todo-fix.js): every choice in the address,
// the line and its code never; a reload watches the same line; closing takes it all away.
{
  const CODE = "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-abcd";
  const LINK = "0f3a9c2e7b1d4a58";
  const fullRows = [...lostTodo.rows, { path: "/older/", people: 1, target: "/new/", match: "exact" }];
  let reports = {};
  const base = globalThis.fetch;
  globalThis.fetch = async (path, opts = {}) => {
    const body = opts.body ? JSON.parse(opts.body) : null;
    if (path === "settings/todo-agent") {
      posted.push([path, body]);
      if (body.act === "make") return { ok: true, status: 200, json: async () => ({ ok: true, line: `fix the Skald to-do "${lostTodo.title}" for example.com — read https://app.example.com/traffic-kit/llms.txt and use code ${CODE} (works once, 24 hours)`,
        steps_url: `https://app.example.com/traffic-kit/${CODE}/steps`, link_id: LINK, expires_at: new Date(Date.now() + 864e5).toISOString(), todos: body.items }) };
      if (body.act === "status") return { ok: true, status: 200, json: async () => ({ ok: true, state: "opened", opened_at: "2026-10-26T10:00:00Z", keys_at: "2026-10-26T10:00:05Z", reports }) };
      return { ok: true, status: 200, json: async () => ({ ok: true, state: "cancelled" }) };
    }
    if (String(path).startsWith("settings/todo-rows")) {
      posted.push([path, null]);
      return { ok: true, status: 200, json: async () => ({ ok: true, todo: { ...lostTodo, rows: fullRows, rows_total: 3 } }) };
    }
    return base(path, opts);
  };
  FX.setPoll({ every: 5, slow: 5 });
  const realCreate = document.createElement;
  document.createElement = (t) => { const el = realCreate(t); if (t === "dialog") Object.assign(el, { open: false, showModal() { this.open = true; }, close() { this.open = false; } }); return el; };
  const qs = () => new URLSearchParams(location.hash.split("?")[1]);
  const tile = (d, who) => d.el.querySelectorAll("button.ui-who-c").find((b) => b.dataset.who === who);

  // A to-do the address names that is not on the list.
  go("#overview/insights?todo=sitemap&fix=1");
  assert.equal(await FX.openFixKey("1", m, S.read()), FX.GONE);

  // Fix this: the shared question (ui/who.js), three answers in the approved order, nothing chosen yet.
  go("#overview/insights?todo=lost-pages");
  let d = FX.fixDialog([lostTodo], "1");
  assert.equal(qs().get("fix"), "1");
  assert.ok(text(d.el).includes("Who will do it?"));
  assert.deepEqual(d.el.querySelectorAll("button.ui-who-c").map((b) => b.querySelector("b").textContent), ["Me", "My developer", "My AI agent"]);
  assert.equal(d.el.querySelectorAll('.ui-who-c[aria-checked="true"]').length, 0);

  // Me: every row from Skald (not the browser's cut-down file), the server's lines, the CSV as a link.
  tile(d, "me").click();
  assert.equal(qs().get("by"), "me");
  await tick();
  assert.ok(posted.some(([p]) => p === "settings/todo-rows?item=lost-pages"), "every row asked for");
  const pre = d.el.querySelector("pre.fx-lines");
  assert.ok(text(pre).includes("location = /older/ { return 301 /new/; }"), "the row the browser file did not have");
  assert.ok(pre.parentNode.querySelector("button.ua-copy"), "the lines: copy icon");
  assert.ok(d.el.querySelectorAll("button").some((b) => text(b) === "Copy the lines"));
  assert.ok(d.el.querySelector("a.fx-csv") && text(d.el.querySelector("a.fx-csv")) === "Download CSV", "the CSV: a small link");
  assert.ok(text(d.el).includes("3 rows"));
  d.el.querySelectorAll(".fx-me .seg button").find((b) => text(b) === "Apache").click();
  assert.ok(text(d.el.querySelector("pre.fx-lines")).includes("Redirect 301 /older/ /new/"));
  assert.ok(text(d.el).includes(FX.UNDO_WORDS), "marking done changes no figure: said");

  // My developer: Send to team inside the same dialog.
  tile(d, "dev").click();
  assert.equal(qs().get("by"), "dev");
  await d.who.ready;
  d.el.querySelector("select.td-to").value = "2";
  d.el.querySelectorAll("button").find((b) => text(b) === "Send").click();
  await tick();
  assert.deepEqual(posted.at(-1), ["settings/todo-send", { item: "lost-pages", to: "2" }]);

  // My AI agent: pressed, the line is made at once; the address gets its link id, never the code.
  tile(d, "agent").click();
  await tick();
  assert.deepEqual(posted.filter(([p, b]) => p === "settings/todo-agent" && b.act === "make").at(-1)[1], { act: "make", items: ["lost-pages"] });
  assert.equal(qs().get("by"), "agent");
  assert.equal(qs().get("link"), LINK);
  assert.ok(!location.hash.includes(CODE), "the code is never in the address");
  assert.ok(!text(d.el.querySelector(".ag-line pre")).includes(CODE), "the code is hidden until Show code");
  d.el.querySelectorAll("button").find((b) => text(b) === "Copy").click();
  await tick();
  assert.ok(copied.at(-1).includes(`use code ${CODE}`) && copied.at(-1).startsWith('fix the Skald to-do "Send old pages somewhere useful" for example.com'));
  assert.ok(text(d.el).includes("Is it safe to paste this into a chat?") && text(d.el).includes("The worst a leaked line can do is mark one of these to-dos done"));
  // The watch: the agent's report shows, with the exact change and the rows it left.
  reports = { "lost-pages": { state: "done", at: "2026-10-26T10:05:00Z", change: "location = /old-pricing/ { return 301 /pricing/; }", files: ["deploy/nginx/site.conf"],
    left: [{ row: "/gone/", why: "no live page close to it; asked before a 410" }], notes: "Tested with nginx -t and reloaded after your yes.", link_id: LINK } };
  await tick(40);
  const watch = d.el.querySelector(".fx-watch");
  assert.ok(text(watch).includes("It read Skald's steps") && text(watch).includes("Send old pages somewhere useful: Done"), text(watch));
  assert.ok(watch.querySelector(".fx-change pre") && text(watch.querySelector(".fx-change pre")).includes("return 301 /pricing/"));
  assert.ok(watch.querySelector(".fx-change button.ua-copy"), "the change: copy icon");
  assert.ok(text(watch).includes("Left for you (1)") && text(watch).includes("/gone/"));
  const polls = posted.filter(([p, b]) => p === "settings/todo-agent" && b.act === "status").length;
  await tick(40);
  assert.equal(posted.filter(([p, b]) => p === "settings/todo-agent" && b.act === "status").length, polls, "every to-do reported: the watch stops");
  d.close({ instant: true });
  await tick();
  assert.ok(!qs().get("fix") && !qs().get("by") && !qs().get("fixby") && !qs().get("link"), "closed: the choice leaves the address");

  // A reload (or a link in a mail made before 2.41) with fixby=agent&link=…: no new line, the same line watched.
  FX.forgetLines();
  go(`#overview/insights?todo=lost-pages&fix=1&fixby=agent&link=${LINK}`);
  const makes = posted.filter(([p, b]) => p === "settings/todo-agent" && b.act === "make").length;
  d = await FX.openFixKey("1", m, S.read());
  await tick(20);
  assert.equal(posted.filter(([p, b]) => p === "settings/todo-agent" && b.act === "make").length, makes, "an address never makes a line");
  assert.equal(tile(d, "agent").getAttribute("aria-checked"), "true");
  assert.ok(text(d.el).includes("reported every to-do in this line") && text(d.el).includes("Send old pages somewhere useful: Done"), "all reported: said, no Make the line");
  assert.ok(!d.el.querySelectorAll("button").some((b) => text(b) === "Make the line"));
  // Cancel this line: it stops, and the link leaves the address.
  d.el.querySelectorAll("button").find((b) => text(b) === "Cancel this line").click();
  await tick();
  assert.deepEqual(posted.at(-1), ["settings/todo-agent", { act: "cancel", link_id: LINK }]);
  assert.ok(!qs().get("link") && text(d.el).includes("Cancelled. This line no longer works."));
  d.close({ instant: true });

  // The older someone (links made before 2.41) opens My developer.
  go("#overview/insights?todo=lost-pages&fix=1&fixby=someone");
  d = await FX.openFixKey("1", m, S.read());
  assert.equal(tile(d, "dev").getAttribute("aria-checked"), "true");
  d.close({ instant: true });

  // The leaving pages' card: Fix this for all of them (todo=leave).
  go("#overview/insights?todo=leave&fix=1");
  d = await FX.openFixKey("1", m, S.read());
  assert.ok(text(d.el).includes("Make /our-focus/ lead somewhere"), "the leaving pages, named");
  d.close({ instant: true });

  // Fix all (N): one line for every open to-do an agent can fix.
  go("#overview/insights");
  d = await FX.openFixKey("all", m, { ...S.read(), fixby: "agent" });
  await tick();
  assert.ok(text(d.el.querySelector(".dw-title")).includes("Fix all (3)"), "the helper's marks: the errors to-do is open again");
  assert.ok(!posted.slice(-3).some(([p, b]) => p === "settings/todo-agent" && b.act === "make"), "from an address: only on Make the line");
  d.el.querySelectorAll("button").find((b) => text(b) === "Make the line").click();
  await tick();
  assert.deepEqual(posted.filter(([p, b]) => p === "settings/todo-agent" && b.act === "make").at(-1)[1], { act: "make", items: ["lost-pages", "leave-0a1b2c3d", "server-errors"] });
  d.close({ instant: true });

  // A viewer: no line, said why.
  helper.can_mark = false;
  await M.loadMarks(true);
  go("#overview/insights?todo=lost-pages");
  d = FX.fixDialog([lostTodo], "1", { ...S.read(), fixby: "agent" });
  await d.who.ready;
  assert.ok(text(d.el).includes("Only an owner or an admin can make the line for an AI agent."));
  d.close({ instant: true });
  helper.can_mark = true;

  // The agent's report sits behind Open, never on the card's face (#21).
  helper.fixes = { "lost-pages": reports["lost-pages"] };
  await M.loadMarks(true);
  go("#overview/insights");
  box = T.todoSection(m, S.read());
  const face = box.querySelectorAll("article.td").find((a) => a.id === "td-lost-pages");
  assert.ok(face && !face.querySelector(".fx-card"), "the card's face: three lines and its buttons only");
  go("#overview/insights?todo=lost-pages");
  box = T.todoSection(m, S.read());
  const opened = box.querySelectorAll("article.td").find((a) => a.id === "td-lost-pages");
  assert.ok(!opened.querySelector(".fx-card") && opened.querySelector("a.td-hist"), "opened: behind History (#23)");
  go("#overview/insights?todo=lost-pages&tdhist=lost-pages");
  box = T.todoSection(m, S.read());
  const note = box.querySelectorAll("article.td").find((a) => a.id === "td-lost-pages").querySelector(".td-history .fx-card");
  assert.ok(note && text(note).includes("Your AI agent: Done") && text(note).includes("Tested with nginx -t"));
  delete helper.fixes;
  document.createElement = realCreate;
  globalThis.fetch = base;
}

// Open's smaller actions: Mark done moves the card to the fixes being checked; Not now folds it.
go("#overview/insights?todo=lost-pages");
box = T.todoSection(m, S.read());
const doIt = box.querySelectorAll(".td-more button").find((b) => text(b) === "Mark done" && !b.hasAttribute("disabled"));
doIt.click();
await tick();
assert.deepEqual(posted.at(-1), ["settings/todos", { item: "lost-pages", state: "done" }]);
assert.ok(!cardOf("lost-pages") && text(box.querySelector(".td-checking a")) === "1 fix being checked", "marked: out of the problems, being checked");
go("#overview/insights?show=checking");
box = T.todoSection(m, S.read());
assert.ok(text(cardOf("lost-pages")).includes("Old pages: checking your fix") && text(cardOf("lost-pages").querySelector(".td-verdict")) === "Checking");
go("#overview/insights?todo=server-errors");
box = T.todoSection(m, S.read());
const notNow = box.querySelectorAll(".td-more button").find((b) => text(b) === "Not now" && !b.hasAttribute("disabled"));
notNow.click();
await tick();
assert.ok(text(box).includes("Not now (1)"));
// Send to team: an older link with tdsend still opens it; who it goes to never goes in the address.
const HTMLDialog = { open: false, showModal() { this.open = true; }, close() { this.open = false; } };
const realCreate = document.createElement;
document.createElement = (t) => { const el = realCreate(t); if (t === "dialog") Object.assign(el, HTMLDialog); return el; };
const d = await SEND.openSendKey("server-errors", m);
assert.ok(d && d.el, "the dialog opened");
assert.ok(text(d.el).includes("A teammate without rights to this site sees \"not available to you\""));
d.el.querySelector("select").value = "2";
d.el.querySelectorAll("button").find((b) => text(b) === "Send").click();
await tick();
assert.deepEqual(posted.at(-1), ["settings/todo-send", { item: "server-errors", to: "2" }]);
assert.ok(text(d.el).includes("Sent to dev@example.com"));
assert.ok(!/example\.com%40|dev%40|@/.test(location.hash), "no email in the address");
d.close({ instant: true });
document.createElement = realCreate;

// ---- Not found: the lost pages, their three tabs and the server switch
go("#site/notfound");
M.MARKS.marks = { ...M.MARKS.marks, "path:/gone/": { state: "fixed", day: "2026-10-24", at: "2026-10-24T09:00:00Z", first_day: "2026-10-24" } };
let lp = L.lostPages(m, S.read());
await tick(30);
assert.ok(text(lp).includes("Old addresses still asked for") && text(lp).includes("People asked"));
const rowsOf = (el) => el.querySelectorAll("tbody tr");
// SKALD-116: the lost pages are the standard grid, in pages of 25: no "Show all" under them.
// (dom-lite draws no grid rows: the grid's own rows and its columns are read, as tool-page.mjs does.)
const lg = lp.querySelector(".sk-grid");
assert.ok(lg, "the lost pages are a grid with pages");
assert.ok(!text(lp).includes("Show all"), "no Show all");
assert.deepEqual(lg.filtered().map((r) => r.path), ["/old-pricing/", "/gone/"], "most asked for first");
const { REGISTRY } = await import(new URL("table.js", JS));
const reg = REGISTRY.filter((x) => x.ns === "lp").at(-1);
assert.ok(!reg.columns.some((c) => c.label === "Fixed?"), "no Fixed? column");
const markedCol = reg.columns.find((c) => c.key === "marked");
assert.ok(markedCol.hide && markedCol.csvAlways, "the marked day: in the CSV only");
assert.equal(markedCol.csv(lost.lost[1]), "2026-10-24");
const addr = reg.columns[0];
assert.equal(text(addr.fmt("/gone/", lost.lost[1])), "/gone/Marked fixed 24 Oct", "a marked address says so under it");
assert.equal(addr.fmt("/old-pricing/", lost.lost[0]), "/old-pricing/");
const nginxCol = reg.columns.find((c) => c.key === "nginx");
const lineCells = nginxCol.fmt(lost.lost[0].nginx, lost.lost[0]).querySelectorAll("code.lp-line");
assert.equal(text(lineCells[0]), "location = /old-pricing/ { return 301 /pricing/; }");
assert.equal(text(lineCells[1]), "location = /old-pricing/ { return 410; }", "or gone");
for (const c of lineCells) assert.ok(c.parentNode.classList.contains("ua-host") && c.parentNode.querySelector("button.ua-copy") && !c.parentNode.querySelector("a.ua-open"), "a line: copy alone");
// One Mark fixed for the rows chosen, before Filter; nothing chosen: it waits.
const tb = [...lp.querySelectorAll(".dg-toolbar-end button")].map((b) => text(b));
assert.ok(tb.indexOf("Ignore") >= 0 && tb.indexOf("Ignore") < tb.indexOf("Mark fixed") && tb.indexOf("Mark fixed") < tb.findIndex((t) => t.includes("Filter")), `Ignore, Mark fixed, then Filter: ${tb}`);
assert.ok(lp.querySelector("button.lp-ignore").disabled, "nothing chosen yet");
assert.ok(lp.querySelector("button.lp-mark").disabled, "nothing chosen yet");
// Of the rows chosen, only those not marked yet are marked.
assert.deepEqual(L.unmarked(lost.lost)(["/old-pricing/", "/gone/"]), ["/old-pricing/"]);
let redrawn = 0;
const mk = L.markChosen(() => { redrawn += 1; });
const mb = mk.el.querySelector("button.lp-mark");
mk.say([]);
assert.ok(mb.disabled && text(mb) === "Mark fixed" && mk.el.querySelector(".lp-clear").hidden);
mk.say(["/old-pricing/", "/another/"]);
assert.ok(!mb.disabled && text(mb) === "Mark fixed (2)");
assert.equal(text(mk.el.querySelector(".vh")), "2 addresses chosen, on any page", "said for a screen reader");
assert.equal(text(mk.el.querySelector(".lp-ignore")), "Ignore (2)", "the same ticks: Ignore too");
assert.ok(!mk.el.querySelector(".lp-clear").hidden, "Clear, while something is ticked");
mb.click();
// At work: the label stays, with the one small loading mark in front of it (SKALD-117).
assert.ok(mb.querySelector(".ui-f") && mb.getAttribute("aria-busy") === "true" && mb.disabled && text(mb) === "Mark fixed (2)", "a busy button keeps its label, with the mark");
await tick();
assert.ok(!mb.querySelector(".ui-f") && !mb.hasAttribute("aria-busy"), "the mark goes with the answer");
assert.deepEqual(posted.at(-1), ["settings/todos", { items: ["path:/old-pricing/", "path:/another/"], state: "fixed" }], "one request for every row chosen");
assert.equal(redrawn, 1, "drawn again with the marks");
// Not saved: said beside the button, which can be pressed again.
const realFetch = globalThis.fetch;
globalThis.fetch = async () => ({ ok: false, status: 400, json: async () => ({ ok: false, error: "Up to 200 site addresses, each marked fixed." }) });
mb.click();
await tick();
assert.equal(text(mk.el.querySelector(".lp-said")), "Not saved: Up to 200 site addresses, each marked fixed.");
assert.ok(!mb.disabled && redrawn === 1);
globalThis.fetch = realFetch;
// SKALD-116: Ignore: one request, said once on the next draw; the address leaves Lost pages at
// once and is on Ignored, where Put back undoes it.
// A row marked fixed can still be ignored; Mark fixed counts only the ones not marked yet.
const both = L.markChosen(() => {}, (paths) => paths.filter((x) => x !== "/gone/"));
both.say(["/gone/", "/x/"]);
assert.deepEqual([text(both.el.querySelector(".lp-ignore")), text(both.el.querySelector(".lp-mark"))], ["Ignore (2)", "Mark fixed (1)"]);
const ig = L.markChosen(() => { redrawn += 1; }, (p) => p, { tab: "lost", f: lost });
ig.say(["/old-pricing/"]);
ig.el.querySelector("button.lp-ignore").click();
await tick();
assert.deepEqual(posted.at(-1), ["settings/todos", { items: ["path:/old-pricing/"], state: "ignored" }]);
go("#site/notfound");
lp = L.lostPages(m, S.read());
await tick(30);
const lr = () => REGISTRY.filter((x) => x.ns === "lp").at(-1).rows().map((r) => r.path);
assert.deepEqual(lr(), ["/gone/"], "ignored: off Lost pages at once (/gone/, marked fixed, stays)");
assert.ok(text(lp.querySelector(".lp-done")).startsWith("1 address ignored: listed on Ignored"), "said once");
assert.ok(!L.lostPages(m, S.read()).querySelector(".lp-done"), "and only once");
assert.equal(text(lp.querySelector(".lp-waiting")), "1 address ignored, marked fixed or put back since the last data update: the counts above change with the next one.");
// Said only on its own tab of its own site's data.
const other = L.markChosen(() => {}, (p) => p, { tab: "lost", f: { ...lost } });
other.say(["/gone/"]);
other.el.querySelector("button.lp-ignore").click();
await tick();
assert.ok(!L.lostPages(m, S.read()).querySelector(".lp-done"), "another site's note: never here");
M.MARKS.marks["path:/gone/"] = { state: "fixed", day: "2026-10-24", at: "2026-10-24T09:00:00Z", first_day: "2026-10-24" };
go("#site/notfound?nfk=ignored");
lp = L.lostPages(m, S.read());
await tick(30);
const ir = REGISTRY.filter((x) => x.ns === "lpi").at(-1);
assert.deepEqual(ir.rows().map((r) => [r.path, r.ignored_day, r.people]), [["/old-pricing/", "2026-10-25", 7]]);
assert.ok(lp.querySelector("button.lp-back").disabled, "Put back waits for a tick");
const pb = L.bulkBar([{ label: "Put back", state: "open", cls: "lp-back" }], () => {});
pb.say(["/old-pricing/"]);
pb.el.querySelector("button.lp-back").click();
await tick();
assert.deepEqual(posted.at(-1), ["settings/todos", { items: ["path:/old-pricing/"], state: "open" }]);
go("#site/notfound");
lp = L.lostPages(m, S.read());
await tick(30);
assert.deepEqual(lr(), ["/old-pricing/", "/gone/"], "put back: on Lost pages again");
// Ignored in the file (before the helper's marks are read): never on Lost pages.
const fromFile = { ...lost, lost: [lost.lost[0]], ignored: [{ ...lost.lost[1], marked: null, ignored: "2026-10-20" }] };
const realOk = M.MARKS.ok;
M.MARKS.ok = false;
L.lostPages({ x: { lost_pages: fromFile } }, S.read());
await tick(30);
assert.deepEqual(lr(), ["/old-pricing/"], "the file's ignored address stays off");
M.MARKS.ok = realOk;
// Marked fixed since the data update: off Lost pages at once; one the data lists with its mark
// (asked for again after it) stays, marked.
M.MARKS.marks["path:/old-pricing/"] = { state: "fixed", day: "2026-10-25", at: "2026-10-25T10:00:00Z", first_day: "2026-10-25" };
go("#site/notfound");
lp = L.lostPages(m, S.read());
await tick(30);
assert.deepEqual(lr(), ["/gone/"], "/old-pricing/, fixed since the data: off; /gone/, fixed in the data and asked again: on");
assert.ok(text(lp.querySelector(".lp-waiting")).startsWith("1 address ignored, marked fixed or put back"));
const fixedDone = L.markChosen(() => {}, (p) => p, { tab: "lost", f: lost });
fixedDone.say(["/x/"]);
fixedDone.el.querySelector("button.lp-mark").click();
await tick();
assert.ok(text(L.lostPages(m, S.read()).querySelector(".lp-done")).startsWith("1 address marked fixed: off Lost pages, on After the fix."));
// As the earlier Mark fixed left it, for After the fix below.
M.MARKS.marks["path:/old-pricing/"] = { state: "fixed", day: "2026-10-25", at: "2026-10-25T10:00:00Z", first_day: "2026-10-25" };
// A viewer (cannot mark): no checkboxes' button.
const realCan = M.MARKS.can_mark;
M.MARKS.can_mark = false;
assert.ok(!L.lostPages(m, S.read()).querySelector("button.lp-mark"), "no Mark fixed without the right to mark");
M.MARKS.can_mark = realCan;
// Apache.
lp.querySelectorAll("button").find((b) => text(b) === "Apache").click();
assert.equal(new URLSearchParams(location.hash.split("?")[1]).get("nfsrv"), "apache");
lp = L.lostPages(m, S.read());
const apacheCol = REGISTRY.filter((x) => x.ns === "lp").at(-1).columns.find((c) => c.key === "apache");
assert.equal(text(apacheCol.fmt(lost.lost[0].apache, lost.lost[0]).querySelector("code.lp-line")), "Redirect 301 /old-pricing/ /pricing/");
assert.ok(L.redirectMap(lost.lost, "apache").includes("Redirect gone /gone/   # no live page close to it"));
assert.ok(L.redirectMap(lost.lost, "nginx").includes("location = /old-pricing/ { return 301 /pricing/; }"));
// AI asks for Markdown.
lp.querySelectorAll("button").find((b) => text(b) === "AI asks for Markdown").click();
assert.equal(new URLSearchParams(location.hash.split("?")[1]).get("nfk"), "md");
lp = L.lostPages(m, S.read());
assert.ok(text(lp).includes("asked for .md versions of 1 live page, 5 times"));
assert.ok(lp.querySelectorAll("a.ua-open").some((a) => a.getAttribute("href") === "https://example.com/pricing.md"));
// After the fix.
go("#site/notfound?nfk=fixed");
lp = L.lostPages(m, S.read());
assert.ok(text(lp).includes("After the fix") && rowsOf(lp).length >= 1);
assert.ok(rowsOf(lp).some((r) => text(r).includes("/old-pricing/") && text(r).includes("Waiting")), "marked since the update: waiting");
// Withheld: no figure at all.
const held = L.lostPages({ x: { lost_pages: { ...lost, totals: null, lost: null, markdown: null, withheld: ["lost: people 9 against 8"] } } }, S.read());
assert.ok(text(held).includes("Withheld") && !held.querySelector(".tiles"));
assert.equal(L.lostPages({ x: {} }, S.read()), null, "no file: nothing drawn here");

// ---- #40: a stopped search sync is a card: the engine, the day, the engine's own reason,
// what to do, and one button to its settings (no Fix this, no Open, no marks)
const stoppedSync = { id: "search-sync-google", kind: "search", subject: "google", tag: "Search", tone: "bad",
  title: "Search Console stopped syncing", proof: "No good Search Console sync since 1 Nov 2026 12:40 UTC.",
  todo: "Check the Google Cloud project behind Skald's robot key: restore it if it was deleted.",
  figures: { engine: "google", since: "2026-11-01T12:40:00+00:00", fails: 4, hours: 24, reason: "Google said: Project #0 has been deleted" },
  columns: [], rows: [], file: null, state: "open", status: "open", marked: null, recheck: null, agent: false,
  open: { tab: "settings/site/leads", tool: "search", name: "Settings > Leads & tools > Search Console & Bing" } };
assert.deepEqual(W.cardWords([stoppedSync], "open"), { title: "Search Console stopped syncing on 1 Nov",
  why: "Google said: Project #0 has been deleted. Your search figures stop there.", act: stoppedSync.todo });
assert.equal(W.cardWords([{ ...stoppedSync, figures: { ...stoppedSync.figures, engine: "bing" } }], "open").title, "Bing Webmaster Tools stopped syncing on 1 Nov");
go("#overview/insights");
box = T.todoSection({ x: { todos: { ...todos, withheld: [], todos: [stoppedSync] } } }, S.read());
const syncCard = cardOf("search-sync-google");
assert.ok(syncCard && text(syncCard.querySelector(".td-tag")) === "Needs fixing");
assert.deepEqual(btnWords(syncCard), ["Open the settings"], "one action: its settings");
assert.ok(!syncCard.querySelector(".td-view") && !text(syncCard).includes("Mark done"), "no list, no marks");
console.log("todos: all passed");
