// Overview › Your tools (SKALD-111): one page per tool connected with the site's own key
// (Microsoft Clarity, Google Analytics...), in place of the "All figures" drawer (SKALD-55),
// whose table headers scrolled away. Its address: #overview/tools?yt=<tool>[&yday=<day>]
// (#overview/tools/<tool> and the drawer's old ?ytool=<tool> open it, routes.js).
//
//   the head      the tool's name, "Counted from: <tool>" and the never-added note, its pill
//                 and last answer, links into the tool, a switch between the connected tools
//   the day       Clarity answers one day at a time and Skald keeps each day: a picker of
//                 the days kept (a day not asked is greyed: no figures, never 0). Google
//                 Analytics follows the days it answered for, against the days before
//   the tiles     the tool's main figures, each with its change: Google's against its own
//                 days before; Clarity's against the day before, when that day was asked
//                 (both are the tool's own answers). Clarity's changes are grey: a fall in
//                 dead or rage clicks is good news, so a colour would mislead
//   the contents  a bar of the sections, kept under the top bar, marking the one in view
//   the sections  Totals, then each report (ov-tool-reports.js)
//
// The period buttons do not apply (s-overview.js ranged: false): these are the tool's own
// days. GET integrations/yourtools/tool[?tool=&day=] (yourtools/tool_page.py), any member: the
// tool's figures and the connected tools, in one answer.

import { h, n, reduced } from "../ui.js";
import * as S from "../state.js";
import { call } from "./ipmanager.js";
import { writeKeys } from "../tablestate.js";
import { pill } from "../ui/pill.js";
import { help } from "../ui/help.js";
import { connectCard } from "../ui/connect.js";
import { said, change, toolHref } from "./ov-tools.js";
import { ORDER, totalsSection, reportSection, otherLine, kindOf, dayWords } from "./ov-tool-reports.js";
import { waitBox } from "../ui/loader.js";

export const TOOL_PATH = "integrations/yourtools/tool";
const ID = /^[a-z0-9_-]{1,30}$/;
// Clarity's tiles beyond its headline (sessions, users, pages per session), when it gave them.
const MORE_TILES = { clarity: ["ScrollDepth.averageScrollDepth", "DeadClickCount.sessionsWithMetricPercentage", "RageClickCount.sessionsWithMetricPercentage"] };
// A tool whose changes are not coloured (a fall can be good news).
const GREY = new Set(["clarity"]);
export { dayWords };

/* The tool's main figures for the tiles: its headline, then MORE_TILES it gave. */
export function tileFigures(t) {
  const out = [...(t.headline || [])];
  const totals = (t.reports?.totals?.figures || []).filter((f) => f.dim == null);
  for (const name of MORE_TILES[t.id] || []) {
    const f = totals.find((x) => x.name === name);
    if (f && !out.some((x) => x.name === name)) out.push(f);
  }
  return out;
}

function tile(t, f) {
  const was = t.before ? t.before[f.name] : null;
  const c = change(f.value, was ?? null, f.unit);
  const then = t.before_period ? (t.before_period.day ? dayWords(t.before_period.day) : `${t.before_period.start} to ${t.before_period.end}`) : "";
  return h("div", { class: "ytp-tile" }, h("small", null, f.label), h("b", null, said(f.value, f.unit)),
    c ? h("span", { class: `ytp-chg ${c.dir}`, title: `${f.label}: ${said(was, f.unit)} on ${then}, the tool's own` },
      c.dir === "up" ? "▲ " : c.dir === "down" ? "▼ " : "", c.text, then && t.before_period?.day ? ` on ${then}` : "") : null);
}

/* The day picker: ‹ the day › among the days kept; a day not asked is there but greyed. */
function dayBar(t) {
  const days = t.days || [];
  if (!days.length) return null;
  const asked = days.filter((d) => d.asked).map((d) => d.day);
  const at = asked.indexOf(t.day);
  const go = (day) => { if (day && day !== t.day) S.set({ yday: day === asked[0] ? "" : day }); };
  const older = asked[at + 1], newer = at > 0 ? asked[at - 1] : null;
  const missed = days.filter((d) => !d.asked).map((d) => dayWords(d.day));
  const sel = h("select", { class: "ytp-sel", "aria-label": `The day ${t.name} answered for`, onchange: (e) => go(e.target.value) },
    days.map((d) => h("option", { value: d.day, selected: d.day === t.day ? "" : null, disabled: d.asked ? null : "" },
      `${dayWords(d.day)}${d.asked ? "" : " (not asked)"}`)));
  return h("div", { class: "ytp-day" }, h("span", { class: "ytp-dl" }, "Day"),
    h("button", { type: "button", class: "btn ytp-step", "aria-label": "The day before", disabled: older ? null : "", onclick: () => go(older) }, "‹"),
    sel,
    h("button", { type: "button", class: "btn ytp-step", "aria-label": "The day after", disabled: newer ? null : "", onclick: () => go(newer) }, "›"),
    h("small", { class: "ytp-dn" }, `${t.name} answers one day at a time (the 24 hours before Skald asked, UTC): ${n(asked.length)} day${asked.length === 1 ? "" : "s"} kept since ${dayWords(days[days.length - 1].day)}`,
      missed.length ? `, ${n(missed.length)} not asked (${missed.slice(0, 3).join(", ")}${missed.length > 3 ? ", …" : ""}): no figures, never 0.` : "."));
}

function switcher(tools, id) {
  if (tools.length < 2) return null;
  return h("nav", { class: "ytp-switch", "aria-label": "Your tools" }, tools.map((x) =>
    h("a", { class: "ytp-sw", href: toolHref(x.id), "aria-current": x.id === id ? "page" : null }, x.name)));
}

function links(t) {
  const l = t.links || {};
  const list = [["dashboard", "Dashboard"], ["heatmaps", "Heatmaps"], ["recordings", "Recordings"]].filter(([k]) => l[k]);
  if (!list.length) return null;
  return h("span", { class: "ytp-links" }, `Open in ${t.name}: `, ...list.flatMap(([k, w], i) => [i ? " · " : "",
    h("a", { href: l[k], target: "_blank", rel: "noopener noreferrer", class: "ytp-ext" }, w, " ↗")]));
}

/* The contents bar: one link per section; the one in view is marked as the page scrolls. */
function contents(sections) {
  const items = sections.map((s) => [s.id, s.querySelector("h2")?.firstChild?.textContent || s.id, s.dataset.count]);
  const bar = h("nav", { class: "ytp-toc", "aria-label": "Sections on this page" }, items.map(([id, w, c], i) =>
    h("a", { href: `#${id}`, class: "ytp-toc-a", "data-to": id, "aria-current": i === 0 ? "true" : null,
      onclick: (e) => { e.preventDefault(); go(id); } },
    w, c ? h("span", { class: "ytp-toc-n" }, c) : null)));
  // A link scrolls its section to just under this bar (measured: the page's own scroll-padding
  // is for the top bar alone), and marks it at once.
  // Where this bar's bottom is once it sticks: under the top bar (it is lower before that).
  const line = () => (document.getElementById("bar")?.offsetHeight || 0) + bar.offsetHeight + 8;
  const go = (id) => {
    const el = document.getElementById(id);
    if (!el) return;
    const top = scrollY + el.getBoundingClientRect().top - line();
    scrollTo({ top: Math.max(0, top), behavior: reduced() ? "auto" : "smooth" });
    mark(id);
  };
  // The section marked is the last whose top has passed the line under the bar and this bar
  // (both measured: the top bar is two rows on a narrow window); the first before any has.
  const mark = (id) => { for (const a of bar.querySelectorAll("a")) a.setAttribute("aria-current", String(a.dataset.to === id)); };
  let queued = false;
  const spy = () => {
    queued = false;
    if (!bar.isConnected) { removeEventListener("scroll", onScroll); return; }
    // At the very bottom the last sections cannot reach the line: the last one is marked.
    const bottom = scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
    const at = line() + 1;
    const past = sections.filter((x) => x.getBoundingClientRect().top <= at);
    mark((bottom ? sections[sections.length - 1] : past[past.length - 1] || sections[0]).id);
  };
  const onScroll = () => { if (!queued) { queued = true; requestAnimationFrame(spy); } };
  if (typeof addEventListener === "function" && typeof requestAnimationFrame === "function") addEventListener("scroll", onScroll, { passive: true });
  return bar;
}

/* The top bar's height, for what stays under it (it is two rows on a narrow window). */
function followBar(root) {
  const bar = typeof document !== "undefined" ? document.getElementById("bar") : null;
  if (!bar) return;
  const set = () => root.style.setProperty("--ytp-top", `${bar.offsetHeight || 0}px`);
  set();
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(set);
    ro.observe(bar);
    const mo = new MutationObserver(() => { if (!root.isConnected) { ro.disconnect(); mo.disconnect(); } });
    mo.observe(document.getElementById("panel") || document.body, { childList: true });
  }
}

/* The page for one tool's answer. */
export function toolPage(t, tools, site) {
  t = { ...t, site };
  const hosts = new Set((t.own_hosts || []).map((x) => String(x).toLowerCase()));
  const head = h("header", { class: "ytp-head" },
    h("div", { class: "ytp-title" }, h("div", null, h("p", { class: "ytp-kicker" }, "From your tools"),
      h("div", { class: "ytp-name" }, h("h2", null, t.name),
        help(`${t.name} on Skald`, { text: "Figures from one of your own tools, read with your own key. They are the tool's own counts, over the tool's own days, kept apart from Skald's: never added to them.", guide: "your-tools" }))),
    switcher(tools, t.id)),
    h("p", { class: "ytp-sub" }, `${t.counted_from}. These are its counts, from its own script in visitors' browsers, over its own days. Never Skald's, and never added to Skald's figures.`),
    h("p", { class: "ytp-meta" }, pill(t.pill, t.words), h("small", null, ` Last answer ${t.ago}.`),
      t.period && !t.days ? h("small", null, ` Its own ${t.period.start} to ${t.period.end}${t.period.note ? ` (${t.period.note})` : ""}${t.before_period ? `; changes against its own ${t.before_period.start} to ${t.before_period.end}` : ""}.`) : null,
      links(t)));
  if (t.withheld) return [head, h("p", { class: "msg err" }, t.withheld)];
  const keys = Object.keys(t.reports || {}).filter((k) => k !== "totals" && k !== "previous");
  keys.sort((a, b) => (ORDER.includes(a) ? ORDER.indexOf(a) : 99) - (ORDER.includes(b) ? ORDER.indexOf(b) : 99));
  const figs = tileFigures(t);
  const main = new Set([...figs.map((f) => f.name), ...figs.map((f) => `${kindOf(f.name)}.sessionsWithMetricPercentage`)]);
  for (const k of ["EngagementTime.activeTime", "QuickbackClick.sessionsWithMetricPercentage", "ScriptErrorCount.sessionsWithMetricPercentage"]) main.add(k);
  const sections = [totalsSection(t), ...keys.map((k) => reportSection(k, t.reports[k], t, hosts, { main }))].filter(Boolean);
  for (const s of sections) {
    const k = s.dataset.report;
    const rep = t.reports[k];
    if (k !== "totals" && rep) s.dataset.count = n(new Set((rep.figures || []).filter((f) => f.dim != null && !(rep.other_dims || []).includes(f.dim)).map((f) => f.dim)).size);
  }
  const other = otherLine(t);
  const empty = !sections.length ? h("p", { class: "empty" }, `${t.name} has not answered yet. Skald asks it on its own schedule; the first answer shows here.`) : null;
  return [head, t.days ? dayBar(t) : null,
    figs.length ? h("div", { class: `ytp-tiles${GREY.has(t.id) ? " ytp-grey" : ""}` }, figs.map((f) => tile(t, f))) : null,
    other ? h("p", { class: "msg info ytp-note" }, other) : null,
    sections.length > 1 ? contents(sections) : null, ...sections, empty].filter(Boolean);
}

/* The tab (s-overview.js): the tool asked for (yt), else the one the server picks (the first
   connected with an answer), whose id then goes in the address. One request: the answer also
   lists the connected tools, for the switch. */
export default function toolsTab(m, s) {
  const root = h("div", { class: "ytp", "aria-busy": "true" }, waitBox("Loading your tools' figures…"));
  followBar(root);
  const asked = ID.test(s.yt || "") ? s.yt : "";
  const day = asked && /^\d{4}-\d\d-\d\d$/.test(s.yday || "") ? `&day=${s.yday}` : "";
  call(`${TOOL_PATH}${asked ? `?tool=${encodeURIComponent(asked)}${day}` : ""}`).then((t) => {
    if (!root.isConnected) return;     // another page was opened meanwhile: its address stays
    const done = (...kids) => { root.replaceChildren(...kids); root.removeAttribute("aria-busy"); };
    if (!t.ok) { done(h("p", { class: "msg err" }, t.error || "Your tools' figures could not be read.")); return; }
    const tools = t.tools || [];
    if (!tools.length) {
      done(connectCard(m || { site: "" }, "tools", { mode: "line", title: "From your tools: none connected",
        line: "Google Analytics, Microsoft Clarity and your other tools can show their own figures here, never mixed into Skald's." }));
      return;
    }
    // The tool the server picked goes in the address without a redraw (no second request).
    if (!asked && t.id) writeKeys({ yt: t.id });
    // A day the server did not show (not kept, or past the days listed): out of the address.
    if (s.yday && t.day && t.day !== s.yday) writeKeys({ yday: "" });
    if (!t.connected) {
      done(h("p", { class: "msg" }, "That tool is not connected on this site, or its figures are not kept. ",
        h("a", { href: toolHref(tools[0].id) }, `Open ${tools[0].name}`), "."));
      return;
    }
    done(...toolPage(t, tools, m?.site || ""));
  });
  return root;
}
