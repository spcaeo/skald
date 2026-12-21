// SKALD-113: text columns are no longer squeezed on a window under ~1,400 px, run in node
// (no layout here; the widths themselves were measured in Chrome, see the PR):
//  - a path cell may wrap after "/", "?", "&", "=" (a <wbr>), its words unchanged
//  - the first column that holds words names the row (td.row-name, a least width in app.css)
//  - a figure's long header may take two lines: its least width is its best two-line split
//  - Events › By page: the event columns' headers are two-line headers
//  - Attack attempts: one address that used many user agents is said once, with the count;
//    more than five addresses: the first five, "and N more", the rest on hover and in the CSV
//  - Who is scanning us?: the user agent on one line cut with "…", the whole on hover;
//    a search hint short enough for its box
//
//   node tests/js/ui-widths-113.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { install } from "./dom-lite.mjs";

install();
const SITE = "example.com";
Object.assign(globalThis.location, { origin: "https://app.example.com", pathname: `/traffic/${SITE}/` });
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const T = await import(new URL("table.js", JS));
const A = await import(new URL("tabs/sec-attacks.js", JS));
const U = await import(new URL("urlactions.js", JS));
U.setSiteBase(SITE);

const all = (el, sel) => [...el.querySelectorAll(sel)];
const text = (el) => el.textContent.replace(/\s+/g, " ").trim();
const wbrs = (el) => {
  let k = 0;
  const walk = (x) => { if (x.tagName === "WBR") k += 1; for (const c of x.childNodes || []) walk(c); };
  walk(el);
  return k;
};

// ---- breakPaths: a <wbr> after each run of / ? & =, never before the first character
{
  const PATH = "/cleaning-business-software/house-cleaning-prices/";
  const td = document.createElement("td");
  td.append(PATH);
  T.breakPaths(td);
  assert.equal(td.textContent, PATH, "the words stay the same");
  assert.equal(wbrs(td), 1, "one break: after software/ (not after the leading /, not at the end)");
  const q = document.createElement("td");
  q.append("/pricing?plan=pro&seats=10");
  T.breakPaths(q);
  assert.equal(q.textContent, "/pricing?plan=pro&seats=10");
  assert.equal(wbrs(q), 4, "after ?, =, & and =");
  const short = document.createElement("td");
  short.append("/wp-login.php");
  T.breakPaths(short);
  assert.equal(wbrs(short), 0, "a path without an inner / is left alone");
  // Inside an element (a button, a link) too; a comment is left alone.
  const deep = document.createElement("td");
  const b = document.createElement("button");
  b.append("/blog/how-to-get-paid-faster/");
  deep.append(b);
  T.breakPaths(deep);
  assert.equal(wbrs(deep), 1);
  assert.equal(text(deep), "/blog/how-to-get-paid-faster/");
}

// ---- twoLines: the longer line of the best split at a space
{
  assert.equal(T.twoLines("Calendly time chosen"), 11, "Calendly / time chosen");
  assert.equal(T.twoLines("Form started"), 7);
  assert.equal(T.twoLines("Copied"), 6, "one word: its length");
  assert.equal(T.twoLines("Read ¾"), 4);
}

// ---- a table: path cells carry .path and their breaks; the row's name is td.row-name;
//      a two-line header gets .hd-2 and its least width
{
  const rows = [{ k: "/cleaning-business-software/house-cleaning-prices/", name: "Other bots and tools", a: 3, b: 4 },
    { k: "/es/blog/how-to-get-paid-faster-service-business/", name: "People", a: 1, b: 2 }];
  const pathTable = T.table([
    { key: "k", label: "Page", path: true },
    { key: "a", label: "Calendly time chosen", num: true, head2: true },
    { key: "b", label: "All", num: true },
    { key: "a", label: "Read ¾", num: true, head2: true },
  ], { caption: "Events by page", rows, ns: false });
  const tds = all(pathTable, "tbody td");
  const first = tds.filter((td) => td.classList.contains("path"));
  assert.equal(first.length, 2, "both page cells are path cells");
  assert.ok(first.every((td) => wbrs(td) >= 1), "and may wrap after a /");
  assert.ok(first.every((td) => !td.classList.contains("row-name")), "a path has its own least width (app.css td.path)");
  const th = all(pathTable, "thead th").find((x) => text(x).startsWith("Calendly"));
  assert.ok(th.classList.contains("hd-2"), "a two-line header");
  assert.equal(th.style.minWidth, "13ch", "11 characters and 2 for the arrow");
  const allTh = all(pathTable, "thead th").find((x) => text(x).startsWith("All"));
  assert.ok(!allTh.classList.contains("hd-2"));
  assert.equal(allTh.style.minWidth, undefined, "no least width of its own");
  const read = all(pathTable, "thead th").find((x) => text(x).startsWith("Read"));
  assert.ok(!read.classList.contains("hd-2"), "a short header keeps one line, head2 or not");
  assert.equal(read.style.minWidth, undefined);
  for (const td of tds.filter((x) => x.classList.contains("n"))) assert.ok(!td.classList.contains("row-name"), "a figure never names the row");

  const nameTable = T.table([
    { key: "name", label: "Name" },
    { key: "a", label: "Requests", num: true },
  ], { caption: "Who fetches them", rows, ns: false });
  const names = all(nameTable, "tbody td").filter((td) => td.classList.contains("row-name"));
  assert.equal(names.length, 2, "the first column of words names the row");
  // A first column that is a figure, a date or a tag is not a name.
  const dateFirst = T.table([{ key: "a", label: "When", type: "date" }, { key: "name", label: "Who" }], { caption: "Dated", rows, ns: false });
  assert.equal(all(dateFirst, "tbody td.row-name").length, 0);
}

// ---- Events › By page: the event columns are two-line headers (the code, read)
{
  const ev = readFileSync(new URL("tabs/events.js", JS), "utf8");
  assert.match(ev, /label: SHORT\[e\] \|\| eventLabel\(f, e\), num: true, head2: true/);
  const af = readFileSync(new URL("tabs/tr-agentfiles.js", JS), "utf8");
  assert.match(af, /key: "who", label: "Who", cls: "one-line"/, "Who fetches them: the kind stays on one line");
}

// ---- Attack attempts: each address once, with how many user agents it used
{
  const IP = "198.51.100.7";
  const day = "2026-12-10";
  // 153 suspects of the day, all one address (one per user agent), as security.py lists them.
  const map = new Map(Array.from({ length: 153 }, (_, q) => [`${day}|${q}`, { day, seq: q, ip: IP }]));
  const row = { day, who: Array.from({ length: 153 }, (_, q) => q), posts: 153, path: "/wp-login.php", start: `${day}T01:00:00Z`, end: `${day}T01:09:00Z`, status: { "2xx": 153 } };
  assert.deepEqual(A.addressesOf(row, map), [[IP, 153]]);
  assert.equal(A.whoOf(row, map), `${IP} (153 user agents)`);
  // Two addresses, one with one user agent; the row's order is kept.
  const map2 = new Map([[`${day}|0`, { ip: "203.0.113.9" }], [`${day}|1`, { ip: IP }], [`${day}|2`, { ip: IP }]]);
  assert.equal(A.whoOf({ day, who: [0, 1, 2] }, map2), `203.0.113.9, ${IP} (2 user agents)`);
  // Without the helper's addresses: the row numbers, each once.
  assert.equal(A.whoOf({ day, who: [4, 7] }, new Map()), "2 suspects", "without addresses: counted, not 153 row numbers");
  assert.equal(A.whoOf(row, new Map()), "153 suspects");
  assert.equal(A.whoCell(row, new Map()), "153 suspects");
  assert.equal(A.whoOf({ day, who: [4] }, new Map()), "#4", "one suspect keeps its row number");
  assert.equal(A.whoOf({ day, who: [] }, new Map()), "Not listed");
  assert.equal(A.whoOf({ day, who: 3 }, new Map()), "#3", "an injection row names one suspect");

  // The cell, in the table: one line of words, not 153 addresses; copy takes the address alone.
  const many = new Map(Array.from({ length: 7 }, (_, q) => [`${day}|${q}`, { ip: `192.0.2.${q + 1}` }]));
  const rows = [row, { ...row, who: [0, 1, 2, 3, 4, 5, 6], posts: 70, start: `${day}T02:00:00Z` }];
  const lookup = (r) => (r.who.length === 153 ? map : many);
  const cols = [
    { key: "start", label: "From", type: "date" },
    { key: "who", label: "Address", copy: true, fmt: (v, r) => A.whoCell(r, lookup(r)), sort: (r) => A.whoOf(r, lookup(r)), csv: (r) => A.whoOf(r, lookup(r)),
      copyValue: (r) => A.addressesOf(r, lookup(r)).map(([k]) => k).join(", ") },
    { key: "posts", label: "POSTs", num: true },
  ];
  const tbl = T.table(cols, { caption: "Login and form hammering", rows, ns: false, sortKey: "posts", dir: -1 });
  const cells = all(tbl, "tbody tr").map((tr) => tr.children[1]);
  assert.match(text(cells[0]), new RegExp(`^${IP.replace(/\./g, "\\.")} \\(153 user agents\\)`));
  assert.equal(cells[0].textContent.split(IP).length - 1, 1, "the address once");
  const seven = cells[1];
  assert.match(text(seven), /^192\.0\.2\.1, 192\.0\.2\.2, 192\.0\.2\.3, 192\.0\.2\.4, 192\.0\.2\.5 and 2 more/, "the first five, then and N more");
  assert.equal(seven.querySelector("span[title]").getAttribute("title"), Array.from({ length: 7 }, (_, q) => `192.0.2.${q + 1}`).join(", "), "every address on hover");
  assert.equal(seven.querySelector(".vh").textContent, ": 192.0.2.6, 192.0.2.7", "and for a screen reader");
  const csv = T.csv(cols, rows);
  assert.match(csv, /,198\.51\.100\.7 \(153 user agents\),153\r\n/, "the CSV: every address with its count, never row numbers");
  assert.match(csv, /"192\.0\.2\.1, 192\.0\.2\.2, 192\.0\.2\.3, 192\.0\.2\.4, 192\.0\.2\.5, 192\.0\.2\.6, 192\.0\.2\.7"/);
  assert.equal(A.SHOWN_ADDRESSES, 5);
  // The three tables of the tab use the one column (the code, read).
  const src = readFileSync(new URL("tabs/sec-attacks.js", JS), "utf8");
  assert.equal(src.match(/whoColumn\(map\),/g).length, 3, "injection, hammering and bursts");
  assert.ok(!/fmt: \(v, row\) => whoOf\(row, map\)/.test(src), "no cell lists one address per user agent");
}

// ---- Who is scanning us?: the user agent one line, a short search hint
{
  const sc = readFileSync(new URL("tabs/sec-scanners.js", JS), "utf8");
  assert.match(sc, /h\("span", \{ class: "cell-cut", title: String\(ua\) \}, String\(ua\)\)/);
  for (const label of ["Looked for", "Answered", "Signs"]) assert.match(sc, new RegExp(`label: "${label}", cls: "words"`), `${label}: never squeezed`);
  const hint = sc.match(/placeholder: "([^"]+)"/)[1];
  assert.ok(hint.length <= 32, `the search hint fits its 260 px box: "${hint}"`);
}

console.log("ui-widths-113: all passed");
