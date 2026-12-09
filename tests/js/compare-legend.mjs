// The compare legend on day charts (SKALD-91): lines() draws one dashed line per series, each
// in that series' colour, so its legend names each one ("Visitors, previous period" in blue,
// "Pages read, previous period" in green), with the same words as the tooltip. One grey
// "Previous period" entry stays for columns(), which draws a single dashed line (the total).
//
// What is pinned: compareFor(...).ghosts(series) entries and words (previous period, last year,
// a custom B with its capital); none when compare is off or not possible; legend() colours a
// ghost by its entry and keeps grey without one; Overview › Summary draws both entries and
// names B's dates in its "?" help.
//
//   node tests/js/compare-legend.mjs      (tests/test_compare_legend.py runs it)
//
// Example data only: example.com, made-up days and figures.
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
{
  const desc = Object.getOwnPropertyDescriptor(Element.prototype, "innerHTML");
  Object.defineProperty(Element.prototype, "innerHTML", { configurable: true, get: desc.get, set(v) {
    desc.set.call(this, v);
    if (String(v).startsWith("<svg")) {
      const svg = new Element("svg");
      svg.querySelector = () => new Element("g");
      svg.querySelectorAll = () => [];
      this.childNodes.push(svg);
      svg.parentNode = this;
    }
  } });
}
Element.prototype.showModal = function showModal() { this.open = true; };
Element.prototype.close = function close() { this.open = false; };
Element.prototype.focus = function focus() {};
globalThis.matchMedia = () => ({ matches: false, addEventListener() {}, addListener() {} });
globalThis.requestAnimationFrame = (f) => setTimeout(f, 0);

const JS = new URL("../../skald/webapp/js/", import.meta.url);
const C = await import(new URL("mode-compare.js", JS));
const Ch = await import(new URL("charts.js", JS));

// ---- a model: 21 whole days, 4–24 Oct 2026; yesterday is 24 Oct -------------------------
const pad = (i) => String(i).padStart(2, "0");
const days = Array.from({ length: 21 }, (_, i) => ({ day: `2026-10-${pad(i + 4)}`, state: "ok", readers: 10 + i, views: 20 + i, visits: 10 + i, by: {} }));
const m = { today: "2026-10-25", anchor: "2026-10-24", firstDay: "2026-10-04", byDay: new Map(days.map((d) => [d.day, d])), site: "example.com", x: {} };
const st = (o) => ({ tab: "overview/summary", range: "7d", inc: "", cmp: "", ...o });
const series = [{ name: "Visitors", color: "var(--g-people)" }, { name: "Pages read", color: "var(--views)" }];

{
  // Previous period: one entry per series, its colour, the tooltip's words.
  const cmp = C.compareFor(m, st({ cmp: "prev" }));
  assert.equal(cmp.ok, true);
  assert.deepEqual(cmp.ghosts(series), [
    ["Visitors, previous period", "var(--g-people)", "ghost"],
    ["Pages read, previous period", "var(--views)", "ghost"],
  ]);
  assert.equal(cmp.prev.label, "previous period");
  // columns() keeps its single grey entry.
  assert.deepEqual(cmp.legend, [["Previous period", "var(--ink-3)", "ghost"]]);
  // B lines up day by day: 18 Oct (A's first day) over 11 Oct (B's first day).
  assert.equal(cmp.prev({ day: "2026-10-18" }).day, "2026-10-11");
  assert.equal(`${cmp.b.first}..${cmp.b.last}`, "2026-10-11..2026-10-17");
}
{
  // A custom B keeps its capital: "Visitors, B (4 Oct to 10 Oct 2026)", never "b (…)".
  const cmp = C.compareFor(m, st({ cmp: "custom", cb: "2026-10-04..2026-10-10" }));
  assert.equal(cmp.ok, true, cmp.why);
  assert.equal(cmp.prev.label, "B (4 Oct to 10 Oct 2026)");
  assert.equal(cmp.ghosts(series)[0][0], "Visitors, B (4 Oct to 10 Oct 2026)");
}
{
  // Off, or not possible (today is never compared): no entries, no dashed line.
  for (const s of [st({}), st({ range: "today", cmp: "prev" })]) {
    const cmp = C.compareFor(m, s);
    assert.equal(cmp.prev, null);
    assert.deepEqual(cmp.ghosts(series), []);
    assert.deepEqual(cmp.legend, []);
  }
}
{
  // legend(): a ghost takes its entry's colour as a dashed border; without one it stays grey (CSS).
  const ul = Ch.legend([["Visitors", "red"], ["Visitors, previous period", "red", "ghost"], ["Previous period", "", "ghost"]], true);
  const sw = ul.querySelectorAll("span");
  assert.equal(sw.length, 3);
  assert.match(sw[1].className, /\bghost\b/);
  assert.equal(sw[1].style.borderTopColor, "red");
  assert.ok(!sw[1].style.background, "a ghost is a dashed border, not a filled swatch");
  assert.ok(!sw[2].style.borderTopColor, "no colour: the CSS grey");
  assert.equal(sw[0].style.background, "red");
}
{
  // Overview › Summary: the legend lists both dashed lines; the "?" help names B's dates.
  const O = await import(new URL("tabs/overview.js", JS));
  const text = (el) => (el.textContent ?? "");
  const find = (el, pred, out = []) => { if (pred(el)) out.push(el); for (const c of el.childNodes || []) find(c, pred, out); return out; };
  const render = (s) => { const root = new Element("div"); for (const x of O.default(m, s).flat()) if (x) root.append(x); return root; };
  const on = render(st({ cmp: "prev" }));
  const items = find(on, (e) => e.tagName === "UL" && /\blegend\b/.test(e.className || ""))[0];
  assert.ok(items, "the chart has a legend");
  const words = items.childNodes.map(text);
  assert.ok(words.includes("Visitors, previous period"), words.join(" | "));
  assert.ok(words.includes("Pages read, previous period"), words.join(" | "));
  assert.ok(!words.includes("Previous period"), "no lone grey entry on a two-line chart");
  assert.match(text(on), /Dashed lines are the same figures for the period compared \(11 Oct to 17 Oct 2026\)/);
  const off = render(st({}));
  const offItems = find(off, (e) => e.tagName === "UL" && /\blegend\b/.test(e.className || ""))[0];
  assert.ok(!offItems.childNodes.map(text).some((w) => /previous period/i.test(w)), "compare off: no dashed entries");
}

console.log("compare legend: all passed");
