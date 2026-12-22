// Site > Not found: who asked for one missing address (SKALD-93). A drawer with each 404
// and 410 kept for it (skald/nf_kept.py, the helper's people/notfound): when, from
// which address and country, the browser or bot, the group and the rule that put it there,
// where it came from, the status. Scanner probes are never kept. Owners and admins only:
// it shows addresses; for anyone else the button is not drawn (canAsk) and the tab says why.
//
//   whoButton(path, span)   the "Who asked" button for a row; span: {first, last} (days)
//   canAsk()                whether this reader may open it
//   whoBody(ans, path, first)  the drawer's body from people/notfound's answer

import { h, n, short } from "../ui.js";
import { openDrawer } from "../drawer.js";
import { table } from "../table.js";
import { color } from "../data.js";
import { link } from "../drill.js";
import { time as tzTime, label as tzLabel } from "../tz.js";
import { mark } from "../icons.js";
import { call } from "./ipmanager.js";
import { mayFind } from "./person.js";
import { ipCopy, statusTone } from "./reqdetail.js";
import { waitBox } from "../ui/loader.js";

export const WHO_NAME = { people: "People", search_engines: "Search engines", ai_asked: "AI, for a live question",
  ai_training: "AI, to train or index", bots: "Bots", ours: "Our own traffic" };
const ORDER = ["people", "search_engines", "ai_asked", "ai_training", "bots", "ours"];
const hue = (g) => color(g === "ai_asked" || g === "ai_training" ? "answer_engines" : g);
const REMOVED = "(removed)";

export const canAsk = () => mayFind();

/* The words under a table whose rows have the button, for a reader who cannot open it. */
export const whoNote = () => (canAsk() ? null : h("p", { class: "note" }, "Owners and admins can open who asked for each address: it shows addresses."));

export function whoButton(path, span) {
  if (!canAsk() || !path) return null;
  const b = h("button", { type: "button", class: "btn sm nf-who-b", title: `Who asked for ${path}` }, "Who asked");
  b.addEventListener("click", (e) => { e.stopPropagation(); openWho(path, span); });
  return b;
}

export function openWho(path, { first, last }) {
  const body = h("div", { class: "nf-who" }, waitBox("Loading who asked…"));
  openDrawer({ title: `Who asked for ${path}`, subtitle: `Each 404 and 410 answer for this address, ${short(first)} to ${short(last)}. Scanner probes are left out.`,
    body, key: "nf-who", scope: "page" });
  const url = `people/notfound?first=${first}&last=${last}&path=${encodeURIComponent(path)}`;
  call(url).then((ans) => body.replaceChildren(...whoBody(ans, path, first))).catch((e) =>
    body.replaceChildren(h("p", { class: "empty" }, `Who asked could not be loaded: ${e?.message || e}.`)));
}

/* The drawer's body from the helper's answer (exported for tests/js/nf-who.mjs). */
export function whoBody(ans, path, first) {
  if (!ans?.ok) return [h("p", { class: "empty" }, ans?.error || "Who asked could not be loaded.")];
  if (ans.mode === "off") return [h("p", { class: "empty" }, "This site does not keep addresses (Settings > Privacy), so who asked is not kept. The counts on Not found still hold.")];
  const out = [];
  const kept = ans.kept_from;
  if (!kept) return [h("p", { class: "empty" }, "Nothing kept yet. Skald keeps who asked for each missing address from its next run on; days before that have counts only.")];
  if (kept > first) out.push(h("p", { class: "note" }, `Kept from ${short(kept)}: the days before have counts only, so this list can be shorter than the figures on Not found.`));
  const cut = (ans.days || []).filter((d) => d.dropped);
  if (cut.length) out.push(h("p", { class: "note" }, `On ${cut.map((d) => `${short(d.day)} (${n(d.dropped)})`).join(", ")} more than ${n(20000)} missing-page requests came in: the rest were counted but not kept one by one.`));
  const rows = ans.rows || [];
  if (!rows.length) return [...out, h("p", { class: "empty" }, "No request for this address was kept in these days.")];
  const by = {};
  for (const r of rows) by[r.group] = (by[r.group] || 0) + 1;
  const addresses = new Set(rows.filter((r) => r.ip && r.ip !== REMOVED).map((r) => r.ip)).size;
  const groups = ORDER.filter((g) => by[g]);
  let pick = "";
  const holder = h("div", { class: "nf-who-t" });
  const seg = h("div", { class: "seg plain", role: "group", "aria-label": "Who asked" });
  const drawSeg = () => seg.replaceChildren(...[["", `All ${n(rows.length)}`], ...groups.map((g) => [g, `${WHO_NAME[g] || g} ${n(by[g])}`])]
    .map(([g, words]) => h("button", { type: "button", "aria-pressed": String(g === pick), onclick: () => { pick = g; drawSeg(); drawTable(); } }, words)));
  const drawTable = () => holder.replaceChildren(table(columns(), {
    caption: `Who asked for ${path}`, file: "who-asked.csv", ns: "nfw", limit: 25, sortKey: "at", dir: -1,
    rows: pick ? rows.filter((r) => r.group === pick) : rows, empty: "None in this group." }));
  drawSeg();
  drawTable();
  const more = ans.total > rows.length ? ` Showing the newest ${n(rows.length)} of ${n(ans.total)}.` : "";
  out.unshift(h("p", { class: "sub" }, `${n(ans.total)} request${ans.total === 1 ? "" : "s"} from ${n(addresses)} address${addresses === 1 ? "" : "es"}: ${groups.map((g) => `${n(by[g])} ${(WHO_NAME[g] || g).toLowerCase()}`).join(", ")}.${more} The rule says why each one counted where it did.`));
  return [...out, seg, holder];
}

const columns = () => [
  { key: "at", label: `Time (${tzLabel()})`, type: "date", csv: (r) => r.at, fmt: (_, r) => tzTime(r.at, { seconds: true, date: true, label: false }) },
  { key: "status", label: "Status", num: true, type: "badge", fmt: (v) => h("span", { class: `st ${statusTone(v)}` }, String(v)) },
  { key: "rule", label: "Counted as, and the rule", csv: (r) => `${WHO_NAME[r.group] || r.group}: ${r.rule || ""}`, sort: (r) => `${r.group}|${r.rule || ""}`,
    fmt: (_, r) => h("span", { class: "si-rq-g", style: { "--g": hue(r.group) }, title: WHO_NAME[r.group] || r.group }, h("span", { class: "rule" }, r.rule || WHO_NAME[r.group] || r.group)) },
  { key: "ip", label: "From", csv: (r) => r.ip,
    fmt: (_, r) => h("span", { class: "si-rq-ip" }, r.country ? h("span", { class: "cc", title: r.country_name || r.country }, link("country", r.country, { text: r.country })) : null,
      r.ip && r.ip !== REMOVED ? h("span", { class: "ip" }, ipCopy(r.ip, link("ip", r.ip, { bare: true }))) : h("span", { class: "muted" }, r.ip || "-")) },
  { key: "agent", label: "Browser or bot", copy: true, csv: (r) => [r.agent, r.os, r.device].filter(Boolean).join(", "),
    fmt: (_, r) => h("span", { class: "si-rq-d", title: r.user_agent || null }, h("span", { class: "named" }, mark(r.group === "people" || r.group === "ours" ? "browser" : "bot", r.agent), mark("os", r.os), mark("device", r.device),
      h("span", { class: "nm" }, [r.agent, r.os !== "Other" ? r.os : "", r.device].filter(Boolean).join(", ") || "-"))) },
  { key: "ref", label: "Came from", csv: (r) => (r.ref_host ? `${r.ref_host}${r.ref_path || ""}` : ""), sort: (r) => r.ref_host || "",
    fmt: (_, r) => (r.ref_host ? h("span", { class: "si-rq-r" }, h("span", { class: "ref" }, r.ref_host, r.ref_path && r.ref_path !== "/" ? h("small", null, r.ref_path) : null)) : h("span", { class: "muted" }, "no referrer")) },
  { key: "user_agent", label: "User agent", hide: true, csv: (r) => r.user_agent || "", fmt: (v) => (v ? h("code", { class: "ua" }, v) : h("span", { class: "muted" }, "-")) },
];
