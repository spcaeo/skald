// Overview in Live mode ("Today · Live", the period Today). Since #43 one page (Summary and
// Real time were two tabs showing the same thing):
//
//   (a) Right now (ov-rightnow.js): the people on the site now, the page each is on, minute
//       bars, how old the count is and Refresh now (this site, at once)
//   (b) Visitors, Pages read, Leads and Visitors from AI, each against yesterday at this hour
//       (by-now.js); a tile opens its full tab
//   (c) the rest of Real time (realtime.js, merged): requests, the map, pages being read, the
//       newest visits, sources, devices and machines now; then how today's visits moved
//
// "What converted today" and "Where today's visitors came from" left the page in #43 (the
// owner found them confusing there); both answers stay on Leads & sales and Traffic › Sources.
// The set-up checklist is one line (ov-setup.js); the footnote is behind the "?".
// SKALD-55: last, "From your tools" (ov-tools.js, { today: true }): Google Analytics and the
// other tools of your own, each over its own days (never today's), as on a period.
//
// Nothing here counts anything new except "vs yesterday at this hour", which
// by_now.py and conversions_leads.by_now count and audit_by_now.py and
// audit_conversions_leads.py count again. Every other figure is one the page
// already shows elsewhere, from the same field.

import { h, n, long, counter, tip, untip, stateNote } from "../ui.js";
import { figures } from "../data.js";
import { head, nothing } from "./common.js";
import { leadsOn, convFile, NO_LEADS, noLeadsYet } from "./leadfigs.js";
import { realtimeBlock } from "./realtime.js";
import { rightNow } from "./ov-rightnow.js";
import { setupStrip } from "./ov-setup.js";
import { help } from "../ui/help.js";
import { comparisons, delta, running } from "../by-now.js";
import { time as tzTime, label as tzLabel } from "../tz.js";
import { flowCard } from "./ov-today-more.js";
import { dayOver, overWords } from "../day-over.js";
import { hrefTo } from "./ov-today-bits.js";
import { toolsCard } from "./ov-tools.js";

const TILE = {
  visitors: ["Visitors", "Visits that read at least one page today so far, counted only when the browser loaded the page's scripts and styles.", "traffic/visitors", "var(--g-people)"],
  pages: ["Pages read", "Page views by visitors today so far.", "traffic/pages", "var(--views)"],
  leads: ["Leads", "Forms sent and demos booked today so far, completed, from the lead store and the tools; test rows never counted.", "sales/leads", "var(--leads)"],
  ai: ["Visitors from AI", "Visitors who arrived by following a link in an AI assistant's answer today so far.", "ai/assistants", "var(--g-answer_engines)"],
};

// ------------------------------------------------------------- a tile's spark
const W = 240, H = 40;
function spark(c, colour) {
  const tp = running(c.hoursToday, c.at), yp = running(c.hoursYesterday, c.at);
  if (!tp) return h("div", { class: "td-spark none", "aria-hidden": "true" });
  const top = Math.max(1, ...tp.map((p) => p[1]), ...(yp || []).map((p) => p[1])) * 1.06;
  const X = (hr) => ((hr / 24) * W).toFixed(1), Y = (v) => (H - 1 - (v / top) * (H - 4)).toFixed(1);
  const path = (pts) => `M${pts.map(([a, b]) => `${X(a)} ${Y(b)}`).join("L")}`;
  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: "none", class: "td-svg", "aria-hidden": "true" });
  svg.append(el("line", { x1: 0, y1: H - 0.5, x2: W, y2: H - 0.5, class: "td-base" }));
  if (yp) svg.append(el("path", { d: path(yp), class: "td-yest" }));
  const last = tp[tp.length - 1];
  svg.append(el("path", { d: `${path(tp)}L${X(last[0])} ${H - 0.5}L0 ${H - 0.5}Z`, class: "td-area", style: `fill:${colour}` }));
  svg.append(el("path", { d: path(tp), class: "td-line", style: `stroke:${colour}` }));
  const dot = h("span", { class: "td-dot", style: { background: colour, left: `calc(${((last[0] / 24) * 100).toFixed(2)}% - 3.5px)`, top: `${Number(Y(last[1])) - 3.5}px` } });
  const box = h("div", { class: "td-spark" }, svg, dot);
  // Hover: the running totals at that hour, today and yesterday.
  const at = (pts, hr) => { let v = null; for (const [a, b] of pts || []) if (a <= hr) v = b; return v; };
  box.addEventListener("pointermove", (e) => {
    const r = box.getBoundingClientRect();
    const hr = Math.min(last[0], Math.max(0, ((e.clientX - r.left) / r.width) * 24));
    const shownAt = hr >= Math.floor(last[0]) ? last[0] : Math.round(hr);
    const label = shownAt === last[0] ? `By ${c.at}` : `By ${String(shownAt).padStart(2, "0")}:00`;
    tip(e.clientX, r.top, label, [{ color: colour, value: n(at(tp, shownAt)), label: "today" },
      ...(yp ? [{ color: "var(--hatch)", value: n(at(yp, shownAt)), label: "yesterday" }] : [])]);
  });
  box.addEventListener("pointerleave", untip);
  return box;
}

function tile(c, first) {
  const [label, def, route, colour] = TILE[c.key];
  const d = delta(c.today, c.yesterday);
  const value = c.today == null ? "-" : first ? counter(c.today) : n(c.today);
  const was = c.yesterday != null ? (c.key === "leads" ? `vs ${n(c.yesterday)} yesterday by ${c.at}` : `vs ${n(c.yesterday)} yesterday at this hour`) : null;
  const line = d ? h("span", { class: "td-kc" }, h("span", { class: `td-chip ${d.dir}` }, d.dir === "up" ? "▲ " : d.dir === "down" ? "▼ " : "", d.text), h("span", null, was))
    : h("span", { class: "td-kc", title: c.why ? `Not compared: ${c.why}.` : null }, c.today == null ? (c.never ? NO_LEADS : "Not counted yet today") : "vs yesterday at this hour: not recorded");
  return h("a", { class: "td-k", role: "listitem", href: hrefTo(route), title: `${def} Compared with yesterday from midnight to the same time of day${c.at ? ` (${c.at})` : ""}, counted by the same rules.` },
    h("span", { class: "td-kl" }, label), h("span", { class: "td-kv" }, value), line, spark(c, colour),
    h("span", { class: "td-key", "aria-hidden": "true" }, h("span", null, h("i", { class: "td-sw", style: { background: colour } }), "Today"),
      h("span", null, h("i", { class: "td-sw dash" }), "Yesterday")));
}

// ------------------------------------------------------------- the page
export default function today(m, s, o = {}) {
  const { r, t } = figures(m, s);
  const until = m.live?.generated_at;
  // The head's "?": what "today so far" covers and how often each part is counted.
  const over = dayOver(m);              // SKALD-80: past the site's midnight, before its first count
  const foot = [over ? `${overWords(over)}. Until it comes, the figures are ${long(over.was)}'s, 00:00 to ${tzTime(until, { label: false })} ${tzLabel()}.`
    : `Today so far, ${long(m.today)}, 00:00 to ${until ? tzTime(until, { label: false }) : "now"} ${tzLabel()}.`,
    "Right now is asked for every 15 seconds; Refresh now counts this site at once. The tiles come from each live count. Yesterday at this hour is yesterday counted again from the log to the same time of day, by the same rules, and recounted by the audit."];
  const out = [...head("Overview", r, null)];
  const h1 = out[0]?.querySelector?.("h1");
  if (h1) out[0].insertBefore(help("Today so far", { text: foot, guide: "real-time" }), h1.nextSibling || null);
  if (over) out.push(stateNote(`${overWords(over)}. Until it comes, the tiles below are ${long(over.was)}'s, to that count. The next live count comes within a few minutes; Refresh now counts this site at once.`));
  const setup = setupStrip(m);
  if (setup) out.push(setup);
  // #43: one page. Right now on top (who is here, the page each is on, Refresh now), then
  // today's four tiles, then the rest of Real time (requests, the map, pages being read,
  // the newest visits, sources and devices now) and how today's visits moved.
  out.push(rightNow(m, s, o));
  const first = !!o.first;
  const lf = t ? leadsOn(m, [m.today]) : null;
  const cs = comparisons(m.live, convFile(m), {
    visitors: t && !t.unmeasured?.readers ? t.readers ?? null : null, pages: t?.views ?? null,
    leads: lf?.ok ? lf.leads : null, ai: t?.cited ?? null,
  });
  const shownKeys = convFile(m) ? cs : cs.filter((c) => c.key !== "leads");
  if (noLeadsYet(convFile(m))) for (const c of shownKeys) if (c.key === "leads" && c.today == null) c.never = true;
  out.push(h("section", { class: "td-strip td-today", "aria-label": "Today so far" },
    h("div", { class: "td-kpis", role: "list", "data-n": String(shownKeys.length) }, shownKeys.map((c) => tile(c, first)))));
  const tools = toolsCard(m, { today: true });
  if (!t) return [...out, nothing(m, r), tools].filter(Boolean);
  out.push(realtimeBlock(m, s, { merged: true }));
  if (m.live) out.push(flowCard(m));
  if (tools) out.push(tools);
  return out;
}
