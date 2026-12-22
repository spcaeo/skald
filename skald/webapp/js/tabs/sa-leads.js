// Leads & sales > Leads (2.20), the section's first tab: "Who are my leads?" One row per
// lead of the period, newest first: when, name and email (admins and owners, on a site that
// keeps them), what they did, its label, its stage now, where it came from (the lead
// database, a booking tool, the page's script tag, the site's server), the source (last and
// first touch), the landing page and the country. A row opens the visitor drawer with that
// lead's steps and pages.
//
// The rows come from the helper (people/leads, people/leadlist.py): a listing, never a
// figure. The count beside them is the Leads figure itself (leadfigs.js leadsOn, the same
// sum as Overview's Leads tile and Summary), never a count of these rows; a list that
// holds more or fewer (a lead that came in after the last redraw) says so.
//
// One options row (kept in the address): What (lact), Label (llabel), Stage now (lnow),
// Source (lby), and under More, Show left out (lshow=out: test, spam and duplicate rows,
// listed, never counted). The same rows and filters in four shapes (viewswitch.js, lview):
// List (the table), Board (by stage now), Timeline (leads per day, split by what or by
// source: the figure's own days) and Map (leads by country: the figure's own breakdown).
//
// 2.23: the options row is the only filter row (the table has no Filter button of its own);
// the top bar's Filters a lead carries (source, country, device, campaign) narrow the leads
// too; every filter on is a chip in one "Filtered by" line with Clear all (sa-filters.js);
// the count line says what is applied; a period with no lead says where the leads are
// (the last 30 days, all time), with a button to each. Leads & sales opens on 7 days.
//
// 2.25: a Reference column (the sender's own ID for the lead, with a copy icon), hidden until
// Columns shows it, searched and in the CSV either way; the lead's drawer lists every step of
// that reference and, for owners and admins, Mark as test / Not a test (leadref.js).
//
// 2.27: 7, 30 and 90 days are today so far and the whole days before it (sa-period.js): the
// list holds today's leads, marked live; the change compares the period before to this hour.
//
// 2.32.0: a sale's drawer shows its value and currency, what was refunded on it, its customer
// reference (with a copy icon) and its tags (saleFacts); the sums are on Revenue (sa-revenue.js).
//
// #33: Calendar bookings is What: Demos here (its stage steps above the list, sa-steps.js), and
// Find a person is the search box at the right of the head (sa-find.js); Calendar bookings'
// Show left out (the tools' cancelled, removed and test conversions, sa-lists.js convList) is
// listed under the leads with Show left out, of the kind chosen. #32: the period is the
// section's one period (sa-period.js salesRange), checked against its second count
// (periodCheck): a figure that does not reconcile is withheld.

import { h, n, change, short, long } from "../ui.js";
import * as S from "../state.js";
import { time as tzTime } from "../tz.js";
import { DEMO } from "../demo.js";
import { grid } from "../grid.js";
import { call } from "./ipmanager.js";
import { mayFind } from "./person.js";
import { openVisitor } from "./visitor.js";
import { leadProfile } from "./leadprofile.js";
import { countryWords } from "./readers.js";
import { actionName, oneAction, toolName, labelTag, leadsOn, convFile } from "./leadfigs.js";
import { narrowConv, withFile, convLabels } from "./sa-pipeline.js";
import { tabHead, optionsRow, select, toggles, listOf, emptyState } from "./sa-options.js";
import { viewSwitch, viewOf } from "../viewswitch.js";
import { board, timeline, map } from "./sa-views.js";
import { withUrl, withCopy, copyFact } from "../urlactions.js";
import { money } from "./revfigs.js";
import { LEAD_DIMS, activeFilters, filteredBy, appliedWords, figureFile, listOnly, leadsWord, CLEAR_ALL, KIND_WORDS } from "./sa-filters.js";
import { refCell, afterMark } from "./leadref.js";
import { salesRange, periodDays, periodBefore, sentenceWords, versusLive, periodCheck, liveNote, csvName, daysWords, countedOn } from "./sa-period.js";
import { bookingSteps } from "./sa-steps.js";
import { convList, CONV_SHOW } from "./sa-lists.js";
import { findBox, findNote } from "./sa-find.js";
import { connectCard, partlyLine } from "../ui/connect.js";
import { pageClarity } from "./page-clarity.js";
import { noNameNote } from "./lead-noname.js";
import { waitBox, waitMark } from "../ui/loader.js";

export const VIEWS = [["list", "List"], ["board", "Board: by stage now"], ["timeline", "Timeline: leads per day"], ["map", "Map: leads by country"]];
// A lead's stage now, in words, and the group it joins on the board and in the Stage filter.
export const NOW = { completed: "Completed", paid: "Paid", rescheduled: "Rescheduled", won: "Won", lost: "Lost", cancelled: "Cancelled", no_show: "No-show",
  spam: "Spam", duplicate: "Duplicate", test: "Test" };
// SKALD-97: the rows that are no lead, listed under Show (lkind), each kind on its own, never
// counted (people/leadlist.py `left_out`; conversions/not_leads.py): what each row is, and why.
export const KINDS = {
  marketing: { name: KIND_WORDS.marketing, row: "Marketing form", why: "a label set as a marketing form (Settings › Leads & tools › Marketing forms): a download or a sign-up, not a lead" },
  tag_only: { name: KIND_WORDS.tag_only, row: "Script tag only, not confirmed", why: "the page's script tag saw it, but the tool that reports this kind of lead (your site's server, your booking tool) did not send it" },
  dropped: { name: KIND_WORDS.dropped, row: "Started, not sent", why: "the form was started and nothing was sent by the same browser within 30 minutes" },
};
const OUTSIDE = "No page of your site saw this booking: booked outside the site (a direct booking link, an email, another site). It counts as a lead; it has no journey.";
export const GROUPS = [["open", "New or open"], ["won", "Won"], ["lost", "Lost"], ["cancelled", "Cancelled or no-show"]];
export const groupOf = (now) => (now === "won" ? "won" : now === "lost" ? "lost" : now === "cancelled" || now === "no_show" ? "cancelled" : "open");
const HELP = "#help?part=leads-and-conversions";
const at = (ts) => (ts ? tzTime(ts, { date: true, label: false }) : "-");
const dash = (v) => (v == null || v === "" ? "-" : String(v));

// One answer per address for a minute: a redraw does not ask again.
const asked = new Map();
afterMark(() => asked.clear());       // a lead marked test (or not): ask again, the row moves
export function fetchLeads(first, last, names) {
  const url = `people/leads?first=${first}&last=${last}${names ? "&names=1" : ""}`;
  const got = asked.get(url);
  if (got && Date.now() - got.at < 60000) return got.p;
  const p = call(url).catch((e) => ({ ok: false, error: String(e?.message || e) }));
  asked.set(url, { at: Date.now(), p });
  p.then((r) => { if (!r?.ok) asked.delete(url); });
  return p;
}

/* The rows the options keep: the period (the demo's one answer covers every period), the
   action, the label, the stage now, the source, and the dashboard's own filters a lead
   carries (source, country, device, campaign: a value not recorded matches none of them);
   left-out rows only when asked for (Show left out, or Stage now: Left out; 2.23: a link
   with lnow=out alone listed nothing). */
export function keepRows(rows, s, r) {
  const out = listOf(s.lshow, ["out"]).length > 0 || s.lnow === "out";
  const kind = KINDS[s.lkind] ? s.lkind : "";
  const dash = Object.entries(LEAD_DIMS).filter(([k]) => s[k]).map(([k, [field]]) => [field, k === "country" ? String(s[k]).toUpperCase() : s[k]]);
  return (rows || []).filter((x) => {
    for (const [field, v] of dash) if ((field === "country" ? String(x[field] || "").toUpperCase() : x[field]) !== v) return false;
    const day = String(x.at || "").slice(0, 10);
    if (day < r.first || day > r.last) return false;
    // SKALD-97: a kind of no-lead row only under its own Show, never with Left out.
    if (kind ? x.left_out !== kind : x.left_out && (KINDS[x.left_out] || !out)) return false;
    if (s.lact && x.action !== s.lact) return false;
    if (s.llabel && x.label !== s.llabel) return false;
    if (s.lnow && (x.left_out ? "out" : groupOf(x.now)) !== s.lnow) return false;
    if (s.lby && (x.source || "Unknown") !== s.lby) return false;
    return true;
  });
}

// What the row says in its Stage cell: the stage now, and "left out" when it is.
const stageWords = (x) => (KINDS[x.left_out] ? `${KINDS[x.left_out].row} (not a lead)` : x.left_out ? `${NOW[x.left_out] || x.left_out} (left out)` : NOW[x.now] || dash(x.now));
// SKALD-97: a booking no page of the site saw says so beside what it is.
const outsideTag = (x) => (x.outside ? h("span", { class: "lbl-tag", title: OUTSIDE }, "booked outside the site") : null);

/* The list's columns: Name and Email only when the answer holds them (an admin or an owner,
   on a site that keeps them); for everyone else the columns are not there at all. */
export function columnsFor(names, today = "") {
  // Today's rows (2.27: in a period that ends today) carry the live mark: still being counted.
  const live = (v) => (today && String(v || "").slice(0, 10) === today
    ? h("span", null, at(v), h("span", { class: "live-dot", title: "Today, live: still being counted" }, h("span", { class: "vh" }, ", today, live"))) : at(v));
  return [
    { key: "at", label: "When", type: "date", fmt: live, csv: (x) => x.at || "" },
    ...(names ? [{ key: "name", label: "Name", fmt: dash }, { key: "email", label: "Email", fmt: dash, cls: "path nm" }] : []),
    { key: "action", label: "What", fmt: (v, x) => h("span", null, oneAction(v || ""), labelTag(x.label), outsideTag(x)), csv: (x) => `${oneAction(x.action || "")}${x.label ? ` (${x.label})` : ""}${x.outside ? " (booked outside the site)" : ""}` },
    { key: "now", label: "Stage now", fmt: (_, x) => (x.left_out ? h("b", { class: "pp-bad" }, stageWords(x)) : stageWords(x)), csv: stageWords, sort: stageWords },
    { key: "tool", label: "From", fmt: (v) => toolName(v || ""), csv: (x) => toolName(x.tool || "") },
    // The sender's own ID for the lead (2.25: e.g. an app's account id, u-1001), to find it in its admin.
    // Hidden until Columns shows it; the search finds it either way; always in the CSV.
    // A booking tool's reference is a long address: its end shown, the whole on hover, in the copy and the CSV.
    { key: "ref", label: "Reference", hide: true, csvAlways: true,
      fmt: (v) => refCell(v, v && String(v).length > 28 ? `…${String(v).slice(-26)}` : v), csv: (x) => x.ref || "", sortable: false },
    { key: "source", label: "Source", fmt: (v, x) => filledCell(v, x, "source_type"), csv: (x) => x.source || "" },
    { key: "first_source", label: "First touch", fmt: (v, x) => filledCell(v, x, "first_source"), csv: (x) => x.first_source || "" },
    { key: "landing", label: "Landing page", fmt: dash, path: true },
    { key: "country", label: "Country", fmt: (v) => (v ? countryWords(v) : "-"), country: (x) => x.country || "" },
  ];
}

/* 2.45: a touch Skald filled from the browser's own page views, because the sender gave none
   (conversions/fill.py: `filled` names the columns), says so beside its value. */
const FILLED = "Filled by Skald from this browser's own page views (its visitor ID): the lead came with no touch.";
export function filledCell(v, x, col) {
  return v && (x.filled || []).includes(col) ? h("span", null, dash(v), " ", h("span", { class: "lbl-tag", title: FILLED }, "filled by Skald")) : dash(v);
}

/* A sale's own facts (2.32.0), only those it carries: its value and currency, what was refunded
   on it, the customer reference your tool sent (an opaque ID, with its copy icon) and its tags. */
export function saleFacts(x) {
  const out = [];
  if (x.value_minor != null && x.currency) out.push(["Value", h("span", { class: "mono" }, money(x.value_minor, x.currency), ` ${x.currency}`)]);
  const back = x.refunded_currency || x.currency;
  if (x.refunded_minor != null && back) out.push(["Refunded", money(x.refunded_minor, back)]);
  if (x.customer_ref) out.push(["Customer", withCopy(h("span", { class: "mono lr-id" }, x.customer_ref), x.customer_ref, { label: `customer ${x.customer_ref}`, cls: "ua-after" })]);
  const tags = Object.entries(x.tags && typeof x.tags === "object" ? x.tags : {});
  if (tags.length) out.push(["Tags", h("span", null, tags.map(([k, v]) => withCopy(h("span", { class: "lbl-tag", title: `Tag: ${k} = ${v}` }, `${k}: ${v}`), String(v), { label: `tag ${k}`, cls: "ua-after" })))]);
  return out;
}

/* A lead in the visitor drawer: its steps (every stage the tools and the lead database
   reported), its pages up to the moment (the page script's, by its visitor ID), its facts;
   for owners and admins, its profile too (#31, leadprofile.js). */
export function openLead(x) {
  const noName = noNameNote(x, mayFind());     // SKALD-108: why a tag-made lead has no name
  const facts = [["When", at(x.at)], ...(x.name || x.email ? [["Name", dash(x.name)], ["Email", dash(x.email)]] : noName ? [["Name and email", noName]] : []), ["What", h("span", null, oneAction(x.action || ""), labelTag(x.label))],
    ...saleFacts(x), ["Stage now", stageWords(x)],
    // SKALD-97: where a form was started and left (the last page its browser read by then).
    ...(x.left_out === "dropped" ? [["Page", x.page ? withUrl(h("span", { class: "mono" }, x.page), x.page, { cls: "ua-after" }) : "-", x.page]] : []),
    ...(x.outside ? [["Booked", "Outside the site", OUTSIDE]] : []),
    ["From", toolName(x.tool || "")], ["Source (last touch)", filledCell(x.source, x, "source_type"), x.source], ["First touch", filledCell(x.first_source, x, "first_source"), x.first_source],
    ["Campaign", filledCell(x.campaign, x, "campaign"), x.campaign], ["Landing page", x.landing ? withUrl(h("span", { class: "mono" }, x.landing), x.landing, { cls: "ua-after" }) : "-"], ["Country", x.country ? countryWords(x.country) : "-"], ["Device", dash(x.device)],
    // 2.45: the ad click ID (conversions.click_ids), only in an owner's or an admin's answer.
    ...(x.click_id ? [["Ad click", withCopy(h("span", { class: "mono lr-id" }, `${x.click_kind}: ${x.click_id}`), x.click_id, { label: `${x.click_kind} click ID`, cls: "ua-after" })]] : [])];
  // In the address by its row id (lead=1287: js/overlays.js), never a name or an email.
  // id, ref and test (2.25): its reference, every step of it and Mark as test (leadref.js).
  const opened = openVisitor({ conversion: { action: x.action, at: x.at, tool: x.tool, browser: x.browser, journey: x.journey || [], steps: x.steps || [],
    id: x.id, ref: x.ref || null, test: x.left_out === "test" },
    facts: [h("dl", { class: "dw-dl" }, facts.flatMap(([t, v, raw]) => [h("dt", null, t), h("dd", null, copyFact(t, v, raw || null))]))],
    route: x.id != null ? { key: "lead", value: String(x.id) } : null });
  // #31: owners and admins also get the lead's profile (who, every step, their visits in order).
  if (x.ref && mayFind()) opened.then((d) => leadProfile(d, x)).catch(() => {});
  // SKALD-97: Microsoft Clarity for the page (when connected), and how to find this browser's
  // recordings there (owners and admins: the value of the skald_vid tag the script tag sets).
  opened.then((d) => { if (d?.body) d.body.append(...clarityPart(x)); }).catch(() => {});
  return opened;
}

/* SKALD-97: Clarity's figures for the row's page (page-clarity.js, drawn only when Clarity is
   connected) and, with the tag's value, where its recordings are. Clarity has no documented
   address for recordings filtered by a tag: the steps are said, the value is copied. */
export function clarityPart(x) {
  const path = x.page || x.landing;
  const fig = path ? pageClarity(null, path) : null;
  const tag = x.clarity_vid ? h("section", { class: "s dd-clarity-tag" }, h("h3", null, "This browser in Microsoft Clarity"),
    h("p", { class: "note" }, "If Clarity runs on your pages and your script tag has data-clarity=\"true\", the tag gives Clarity this browser's visitor ID as the custom tag skald_vid. In Clarity: Recordings › Filters › Custom tags › skald_vid, then this value (Clarity keeps recordings 30 days, and shows a new tag within 2 hours):"),
    withCopy(h("span", { class: "mono lr-id" }, x.clarity_vid), x.clarity_vid, { label: "the skald_vid value", cls: "ua-after" })) : null;
  return [fig, tag].filter(Boolean);
}

/* lead=<id>, from a link: the row in the period on screen (the same answer the list asked
   for), else the plain line. */
export async function openLeadKey(m, s, value) {
  const r = salesRange(m, s);
  const first = r.kind === "today" ? m.today : r.first, last = r.kind === "today" ? m.today : r.last;
  const ans = await fetchLeads(first, last, mayFind());
  if (!ans?.ok) return ans?.status === 403 ? "Not available to your role." : "The leads could not be loaded just now, so that lead cannot be shown. Open this page again in a minute.";
  const x = (ans.rows || []).find((row) => String(row.id) === String(value));
  return x ? openLead(x) : "That lead is not in the period on screen. Choose a longer period, or it is no longer kept.";
}

// The source choices: the figure's own breakdown of the period (last touch), most first.
function sourceChoices(f, m, r) {
  const days = new Set(daysOf(m, r)), lead = new Set(f?.lead_actions || []), by = {};
  for (const e of f?.days || []) if (e.state === "ok" && days.has(e.day)) for (const [a, per] of Object.entries(e.by?.source_type || {})) if (lead.has(a)) for (const [k, v] of Object.entries(per)) by[k] = (by[k] || 0) + v;
  return Object.keys(by).sort((a, b) => by[b] - by[a]).map((k) => [k, k === "Unknown" ? "Not recorded" : k]);
}

// The period's days, as the figure counts them (sa-period.js periodDays: one place).
export const daysOf = periodDays;

/* The period in words, inside a sentence: "today so far", "the last 7 days", "all time". */
export function periodName(r, s, m = null) {
  if (r.kind === "today") return "today so far";
  if (r.live && m) return sentenceWords(r, m);
  if (r.all) return "all time";
  if (s.range === "yesterday") return "yesterday";
  if (r.length === 1) return long(r.first);
  return s.range && s.range !== "custom" ? `the last ${n(r.length)} days` : `${short(r.first)} to ${short(r.last)}`;
}

// "12% more than the 7 days before (30)", when both periods are whole.
function versus(fm, m, r, got) {
  const p = periodBefore(m, r);
  if (!p || r.all) return "";
  const was = leadsOn(fm, p.days.map((d) => d.day));
  // None in either: nothing to compare (the empty state below says where the leads are).
  const cmp = was && was.whole && got.whole && (got.leads || was.leads) ? change(got.leads, was.leads) : null;
  if (!cmp) return "";
  return cmp[0] ? `${cmp[1]} ${cmp[0] === "▲" ? "more" : "fewer"} than the ${n(p.length)} days before (${n(was.leads)})` : `${cmp[1]} as the ${n(p.length)} days before`;
}

/* The count line. With filters the Leads figure can be split by (What, Label, one breakdown):
   the figure itself, "5 leads · filtered: Source = Search engine". With filters it cannot
   (Stage now, Show left out, two breakdowns at once): the rows listed, said as rows listed,
   beside the figure before those filters, and why. Never a figure that is not counted. */
function countLine(m, s, r, fig, list, view) {
  const words = appliedWords(list);
  // SKALD-97: a kind of no-lead row: its rows listed, never the Leads figure, and why.
  if (KINDS[s.lkind] && view !== "timeline" && view !== "map") {
    const k = h("b", null, ...waitMark("Counting the rows listed…"));
    const node = h("p", { class: "sa-figure", title: "Rows listed, never counted as leads." }, k, ` · not leads: ${KINDS[s.lkind].why}`);
    node.say = (rows) => { k.textContent = `${n(rows)} listed`; };
    node.fail = () => { k.textContent = "Rows not counted"; };
    return { node, got: null, rowsOnly: true };
  }
  const said = words ? ` · filtered: ${words}` : "";
  const TITLE = "The Leads figure: forms sent and demos booked, completed, test rows never counted. The same as Overview's Leads tile.";
  const rowsOnly = !fig.f || (view !== "timeline" && view !== "map" && listOnly(s));
  if (!rowsOnly) {
    const fm = withFile(m, "conversions", fig.f);
    const got = leadsOn(fm, daysOf(m, r));
    if (!got || !got.ok) return { node: null, got };
    // #32: the period's figure against its second count; withheld when they differ.
    const check = periodCheck(m, r, got, s, fig);
    if (!check.ok) return { node: h("div", { class: "state bad", role: "alert" }, h("div", null, check.why)), got: null };
    const vs = r.live ? versusLive(fm, m, r, got, s, fig) : versus(fm, m, r, got);
    const node = h("p", { class: "sa-figure", title: TITLE },
      h("b", null, leadsWord(got.leads)), said, vs ? ` · ${vs}` : "", got.demos ? ` · ${n(got.demos)} demo${got.demos === 1 ? "" : "s"} booked` : "",
      got.whole ? "" : ` · ${daysWords(got)}`);
    return { node, got, today: r.live ? leadsOn(fm, [m.today]) : null };
  }
  // The figure before the list's own filters and the breakdowns (What and Label only).
  const base = convFile(m) ? leadsOn(withFile(m, "conversions", narrowConv(convFile(m), s)), daysOf(m, r)) : null;
  const k = h("b", null, ...waitMark("Counting the rows listed…"));
  const node = h("p", { class: "sa-figure", title: "A count of the rows listed, not the Leads figure: the figure cannot be split by these filters." },
    k, said, base && base.ok ? ` · of ${leadsWord(base.leads)} in the period (the Leads figure, before these filters)` : "", fig.why ? `. ${fig.why}` : "");
  node.say = (rows) => { k.textContent = `${n(rows)} listed`; };
  node.fail = () => { k.textContent = "Rows not counted"; };
  return { node, got: null, rowsOnly: true };
}

/* The period has no lead: say so, and where the leads are (the same figure over the last 30
   days, then all time), with a button to each; none at all: "No leads yet" and the hint. */
export function emptyLeads(m, s, r, fig, list) {
  const fm = withFile(m, "conversions", fig.f);
  const count = (range) => { const w = salesRange(m, { ...s, range }); return { w, got: leadsOn(fm, daysOf(m, w)) }; };
  const btn = (words, range) => h("button", { type: "button", class: "btn", onclick: () => S.set({ range }) }, words);
  const filtered = list.some((x) => x.applied);
  const none = filtered ? "No new leads match these filters" : "No new leads";
  const where = `${none} in ${periodName(r, s, m)}.`;
  const d30 = ["30d", "90d", "all"].includes(s.range) ? null : count("30d");
  if (d30?.got?.leads) {
    return h("div", { class: "sa-empty sa-wider", role: "status" }, h("p", null, `${where} `, h("b", null, leadsWord(d30.got.leads)), ` in ${d30.w.live ? sentenceWords(d30.w, m, true) : "the last 30 days"}${countedOn(d30.got)}.`),
      btn("Show last 30 days", "30d"), btn("All time", "all"));
  }
  const all = s.range === "all" ? null : count("all");
  if (all?.got?.leads) {
    const since = daysOf(m, all.w)[0] || all.w.first;
    return h("div", { class: "sa-empty sa-wider", role: "status" }, h("p", null, `${where} `, h("b", null, leadsWord(all.got.leads)), ` since ${long(since)}${all.w.cut ? `, in the ${n(all.w.length)} days the dashboard holds` : ""}${countedOn(all.got)}.`),
      btn("All time", "all"));
  }
  if (filtered) return h("div", { class: "sa-empty", role: "status" }, h("p", null, `No lead matches these filters, in any period the dashboard holds.`),
    h("button", { type: "button", class: "btn", onclick: () => S.set(CLEAR_ALL) }, "Clear all filters"));
  // 2.43: nothing has ever reported a lead: what this page needs, and how to connect it.
  return connectCard(m, "leads", { s });
}

function fill(body, make) {
  let tries = 0;
  const go = () => {
    if (!body.isConnected) { if (++tries < 30) requestAnimationFrame(go); return; }
    body.replaceChildren(...[make()].flat(Infinity).filter(Boolean));
  };
  go();
}

export default function leadsTab(m, s) {
  const r = salesRange(m, s);
  const f = convFile(m);
  const view = viewOf(s.lview, VIEWS);
  const top = tabHead("Leads", "Who are my leads? One row per lead: who, what they did, and where they came from.", r,
    { help: "Every lead of the period from every road: the lead database, the booking tools, the page's script tag and your site's server, each row saying which. The count is the Leads figure, the same as Summary's and Overview's.", more: HELP, source: s.lact === "demo" ? "bookings" : "leads",
      action: findBox(s) });
  const told = s.lfind && findNote() ? h("p", { class: "note" }, findNote()) : null;
  if (told) top.push(told);
  if (!f) {
    const raw = m.x.conversions;
    if (raw?.state === "error") return [...top, emptyState(`The leads could not be built: ${raw.error || "no reason given"}.`, null, { bad: true })];
    // What: Demos (the old Calendar bookings, #33) with nothing connected: the bookings card.
    return [...top, connectCard(m, s.lact === "demo" ? "bookings" : "leads", { s })];
  }
  const acts = (f.lead_actions || []).map((a) => [a, actionName(a)]);
  const labels = convLabels(f, s.lact);
  const notList = view === "timeline" || view === "map" ? "The figures are counted when the lead came in, not by its stage now." : "";
  const row = optionsRow("Leads options", [
    select("What", s.lact, acts, (v) => S.set({ lact: v }), { all: "Every kind" }),
    labels.length || s.llabel ? select("Label", s.llabel, labels, (v) => S.set({ llabel: v }), { all: "Every label" }) : null,
    select("Stage now", s.lnow, [...GROUPS, ["out", "Left out"]], (v) => S.set({ lnow: v, lshow: v === "out" ? "out" : s.lshow }), { all: "Every stage", off: notList }),
    select("Source", s.lby, sourceChoices(f, m, r), (v) => S.set({ lby: v }), { all: "Every source", off: view === "map" ? "Leads by country are not split by source." : "" }),
    // SKALD-97: the rows that are no lead, one kind at a time (listed, never counted).
    select("Show", KINDS[s.lkind] ? s.lkind : "", Object.entries(KINDS).map(([k, x]) => [k, x.name]), (v) => S.set({ lkind: v }),
      { all: "Leads (counted)", off: view === "timeline" || view === "map" ? "The timeline and the map count leads only." : "" }),
  ], {
    more: [toggles("Show", listOf(s.lshow, ["out"]), [["out", "Left out: test, spam, duplicates, cancelled and removed"]], (list) => S.set({ lshow: list.join(",") }))],
    end: viewSwitch("Show leads as", view, VIEWS, (k) => S.set({ lview: k === "list" ? "" : k })),
  });
  // Every filter on, from the row and from the top bar's Filters, in one line (sa-filters.js).
  const list = activeFilters(s, view);
  // The map counts by country: the other breakdowns are not applied there (their chips say so).
  const fig = figureFile(m, view === "map" ? { ...s, lby: "", source: "", device: "", campaign: "" } : s);
  const { node: line, got, rowsOnly, today } = countLine(m, s, r, fig, list, view);
  const body = h("div", { class: "sa-view" });
  // 2.27: under the count, today's part of the period and what is verified ("Today so far" was above).
  const live = r.live ? liveNote(m, s, r, today || (rowsOnly ? null : leadsOn(m, [m.today])), today && got ? got.leads : null) : null;
  // 2.43: a site partly connected says what is still missing (an admin's, js/ui/connect.js).
  // #33: a booking action (What: Demos) shows each step of it above the list (sa-steps.js).
  const steps = s.lact && !s.llabel ? bookingSteps(fig.f ? withFile(m, "conversions", fig.f) : m, s, r, s.lact) : null;
  // Show left out: the tools' cancelled, removed and test conversions too, listed under the
  // leads (Calendar bookings' lists until #33), of the chosen kind of lead and label.
  const keep = new Set(f.lead_actions || []);
  const tools = listOf(s.lshow, ["out"]).length && (view === "list" || view === "board")
    ? convList(CONV_SHOW.map(([k]) => k), { ns: "lo", only: (a) => (s.lact ? a === s.lact : keep.has(a)), label: s.llabel,
      title: s.lact ? `Cancelled, removed and test: ${actionName(s.lact).toLowerCase()}` : "Cancelled, removed and test conversions" }) : null;
  const out = [...top, partlyLine(m, "leads"), ...row, filteredBy(list), line, live, steps, body, tools].filter(Boolean);
  // The period has no lead (the figure says 0 on checked days, and no day is withheld): where
  // the leads are instead. SKALD-96: a withheld day holds rows the figure does not count yet,
  // so the list is drawn (one client site, 10 Dec: 66 rows behind "No new leads").
  if (got && got.ok && !got.leads && !got.held.length) { body.append(emptyLeads(m, s, r, fig, list)); return out; }
  const m2 = fig.f ? withFile(m, "conversions", fig.f) : m;
  if (view === "timeline" || view === "map") {
    if (!fig.f) body.append(h("p", { class: "empty" }, `${fig.why} Remove a filter to see the ${view === "map" ? "map" : "timeline"}.`));
    else body.append(...[view === "map" ? map(m2, s, r, fig) : timeline(m2, s, r, fig)].flat().filter(Boolean));
    return out;
  }

  body.append(waitBox("Loading the leads…"));
  const first = r.kind === "today" ? m.today : r.first, last = r.kind === "today" ? m.today : r.last;
  fetchLeads(first, last, mayFind()).then((ans) => fill(body, () => {
    if (!ans?.ok) { if (rowsOnly) line.fail(); return h("div", { class: "state bad", role: "alert" }, h("div", null, ans?.error || "The leads could not be loaded.")); }
    const rows = keepRows(ans.rows, s, r);
    if (rowsOnly) line.say(rows.length);
    const names = !!ans.names;
    const parts = [];
    if (view === "board") parts.push(board(rows, names, openLead));
    else {
      // The table's own Filter button is not here (2.23): the options row is the filter row.
      parts.push(grid({ ns: "ld", caption: "Leads", file: csvName(r, m), rows, columns: columnsFor(names, r.live ? m.today : ""), sortKey: "at", dir: "desc", onRow: openLead, columnFilters: false,
        placeholder: names ? "Search names, emails, references, sources, pages" : "Search references, sources, pages, countries",
        empty: list.length ? "No lead matches these filters." : "No lead in this period." }));
    }
    const notes = [];
    // The rows the figure counts, as known now, against the figure of the last redraw.
    const counted = keepRows(ans.rows, { ...s, lnow: "", lshow: "" }, r).length;
    if (got && counted !== got.leads) notes.push(`The list holds ${leadsWord(counted)} as known now; the figure above counts ${n(got.leads)} (the days checked at the last redraw).`);
    if (!names) notes.push(DEMO.on ? "In the demo, names and emails are hidden: on your own install, admins and owners see them here."
      : ans.why || "Names and emails show to admins and owners, on a site that keeps them (Settings > Privacy).");
    parts.push(...notes.map((t) => h("p", { class: "note" }, t)));
    return parts;
  }));
  return out;
}
