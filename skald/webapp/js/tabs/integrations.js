// Settings > Leads & tools (accounts, access.mode: sessions): the script tag
// to copy, each tool's incoming hook (its address, its secret made or
// rotated here and shown once, or, for a tool that makes its own signing
// secret (Stripe, HubSpot), pasted here write-only; a signed test event;
// Remove, which deletes the secret; the last 50 deliveries),
// and outgoing webhooks: Skald posts a signed summary of each conversion to
// the owner's CRM, Zapier or Slack. On top, the doctor's lines for the
// integrations (doctor.integration_checks): each road working, off, or what
// to fix; each hook's state in words; the Calendly, Cal.com and NeetoCal event types to
// keep. Search Console and Bing (search-connect.js): the keys and each site's
// connect wizard. For admins; install admins may pick any site of the install. GET/POST <page>/integrations (integrations_api.py).
//
// 2.44.1: one tool's drawer (tool=<id>) is hook-key-ui.js hookDrawer: the live line on top, the
// tool's own word for its key, the one question first (how=), what is saved and by whom, the
// paste's answer, and Test Skald's address, which says it proves the address only.

import { h } from "../ui.js";
import * as S from "../state.js";
import { call } from "./ipmanager.js";
import { isViewer, sessions, VIEWER } from "../access.js";
import { head1, copyable, field, input, status, confirmIn, when, why } from "./forms.js";
import { howTo } from "./help.js";
import { partOf } from "./prefs.js";
import { pill } from "./set-ui.js";
import { keyWord, realState, testWords as honestTest, checkWords } from "../hook-key.js";
import { hookDrawer } from "./hook-key-ui.js";

// AI answers: each assistant's API key (settings_store ai_answers.<provider>_key, install
// admins; write-only, kept in secrets.json, the environment wins). The questions of the
// tracking profiles are sent to the providers whose key is set (Settings › AI answers).
function aiKeys() {
  const box = h("div", { class: "set-cards" });
  call("settings").then((r) => box.replaceChildren(r.ok ? partOf("aikeys", r.settings, { site: r.site || "" }, r) || "" : ""));
  return box;
}
import { searchBox } from "./search-connect.js";
import { withUrl, copyIf } from "../urlactions.js";
import { waitBox } from "../ui/loader.js";

const EVENT_WORDS = {
  "conversion.started": "an action started (a form or booking opened)",
  "conversion.completed": "an action completed (a form sent, a demo booked, a payment)",
  "conversion.cancelled": "a booking cancelled",
  "conversion.rescheduled": "a booking moved",
  "conversion.no_show": "a booked call nobody came to",
  "conversion.abandoned": "started and not finished within the abandon window",
  "lead.won": "a lead marked won",
  "ai.reading_changed": "an AI assistant started or stopped reading a page, or its likely visits jumped or vanished",
  "lead.lost": "a lead marked lost",
  "alert.opened": "any alert opened (site down, AI citations, a crawler gone silent, ...): its text and figures; a Slack address gets Slack's text",
  "todo.new": "a new to-do on Overview > Insights: its title, proof and figures, and the link that opens Fix this (never a code, never its rows)",
};
const STATE = { OK: ["on", "OK"], "NEEDS ATTENTION": ["warn", "Needs attention"], OFF: ["off", "Off"] };
const OUTCOME = { recorded: "kept", duplicate: "already had it", ignored: "not a conversion", test: "test, read and not kept", test_failed: "test refused", bad_signature: "bad signature", unsigned: "refused: no signature", accepted: "kept", accepted_held: "taken in after the key was saved", bad_body: "not readable", too_large: "too large", no_length: "no length", rate_limited: "too many", error: "error", marked_test: "leads marked test by the site", unmarked_test: "test mark taken off by the site" };

// A secret just made: kept in this page's memory only, until it is copied.
let fresh = null;
let chosen = "";
// 2.44.1: the last paste's or make's answer (check) by tool, and the tool whose Replace is open,
// so a redraw after Save keeps saying what happened.
let checks = {};
let asking = "";
/* The site the hooks are for (an install admin may pick another; set-leads.js). */
export const integSite = () => chosen;
export function setIntegSite(site) { if (site !== chosen) { chosen = site || ""; fresh = null; checks = {}; asking = ""; } }
export const integPath = () => `integrations${chosen ? `?site=${encodeURIComponent(chosen)}` : ""}`;

function deliveriesTable(rows, caption, cols) {
  if (!rows.length) return h("p", { class: "empty" }, "No deliveries yet.");
  return h("div", { class: "scroll" }, h("table", null, h("caption", { class: "vh" }, caption),
    h("thead", null, h("tr", null, cols.map(([t, , cls]) => h("th", { scope: "col", class: /\b[nc]\b/.exec(cls || "")?.[0] || null }, t)))),
    h("tbody", null, rows.map((r) => h("tr", null, cols.map(([, get, cls]) => h("td", { class: cls || null }, get(r))))))));
}

function scriptBox(r) {
  const sc = r.script || {};
  const consent = h("input", { type: "checkbox" });
  const share = h("input", { type: "checkbox" });
  const accept = h("input", { type: "checkbox" });
  const clarity = h("input", { type: "checkbox" });
  const links = input({ placeholder: "app.example.net, shop.example.org", maxlength: "300", autocomplete: "off" });
  const out = h("div");
  const draw = () => {
    const extra = [];
    if (consent.checked) extra.push('data-consent="required"');
    if (share.checked) extra.push('data-share-subdomains="true"');
    if (accept.checked) extra.push('data-accept-id="true"');
    if (clarity.checked) extra.push('data-clarity="true"');
    const domains = links.value.split(/[\s,]+/).filter((d) => /^[a-z0-9.-]+$/i.test(d));
    if (domains.length) extra.push(`data-link-domains="${domains.join(",")}"`);
    const tag = `<script src="${sc.src || "/traffic-js/skald.js"}" data-site="${r.site}"${extra.length ? ` ${extra.join(" ")}` : ""} defer></script>`;
    out.replaceChildren(copyable(tag, "the script tag"));
  };
  [consent, share, accept, clarity].forEach((c) => c.addEventListener("change", draw));
  links.addEventListener("input", draw);
  draw();
  return h("section", { class: "s" }, h("h2", null, "The script tag"),
    h("p", { class: "sub" }, "One line in every page's <head>: page views, form steps, phone and email clicks, and Calendly, Cal.com, NeetoCal and HubSpot booking embeds. It loads from your Skald server and posts there (or from your own site, if your server passes it on to Skald), never a third party."),
    out,
    h("div", { class: "af-col" },
      h("label", { class: "chk" }, consent, h("span", null, h("b", null, "Wait for consent"), h("small", null, "send nothing and keep no ID until the page calls skald('consent', true)"))),
      h("label", { class: "chk" }, share, h("span", null, h("b", null, "Share across subdomains"), h("small", null, "www. and app. see the same anonymous ID (a first-party cookie)"))),
      field("Other domains you own", links, "Links to them carry the anonymous ID (?skv=), so a visit there joins the journey."),
      h("label", { class: "chk" }, accept, h("span", null, h("b", null, "Accept the ID from your other domains"), h("small", null, "on this site, take a ?skv= ID a link brought, keep it and take it out of the address. Without this, it is taken only from a domain listed above"))),
      h("label", { class: "chk" }, clarity, h("span", null, h("b", null, "Give Microsoft Clarity the visitor ID"), h("small", null, "if Clarity runs on your pages, it gets the anonymous ID as its custom tag skald_vid, to find a lead's recordings. Off unless you tick it; say so in your privacy notice")))),
    howTo("tracking-script", "How do I add the script tag, and what does it track?"),
    h("p", { class: "note" }, sc.visitor_ids
      ? "Anonymous visitor IDs are on for this site: journeys and abandoned actions are counted."
      : "Anonymous visitor IDs are off for this site (Settings > Sites > Script tag): the tag sends events, but journeys and abandoned actions need the IDs on."),
    sc.share_subdomains ? h("p", { class: "note" }, "Sharing across subdomains is on for this site in Skald (Settings > Sites > Script tag): the tag above shares the ID without data-share-subdomains.") : null);
}

// Every check, with the server's own words (Leads & tools › Every check).
function checksList(r) {
  const list = r.status || [];
  if (!list.length) return h("p", { class: "empty" }, "No checks for this site yet.");
  return h("ul", { class: "doc-list" }, list.map((x) => {
    const [kind, word] = { OK: ["good", "OK"], "NEEDS ATTENTION": ["bad", "Needs you"], OFF: ["off", "Off"] }[x.state] || ["off", x.state];
    return h("li", null, pill(kind, word), h("p", null, h("strong", null, `${x.part}: `), x.says),
      x.fix && x.state !== "OK" ? h("p", { class: "doc-fix" }, "Fix: ", ...codeSpans(x.fix)) : null);
  }));
}
/* A tool's state as a pill (v2: Leads & tools' rows and its drawer). */
export function toolKind(t) {
  if (t.problem || ["missing", "exposed"].includes(t.state) || (t.attention && t.state === "received")) return ["bad", "Not working"];
  // 2.44.1: what the real deliveries since the key was saved say wins (connect_check agrees):
  // never Working while only refused or unsigned ones came, and never green on a test alone.
  const real = t.set ? realState(t) : null;
  if (real === "bad") return ["bad", "Not working"];
  if (real === "good") return ["good", "Working"];
  if (real === "wait") return ["warn", "Waiting"];
  if (t.state === "never") return ["warn", "Nothing yet"];
  if (t.state === "received") return ["good", "Working"];
  if (t.state === "ready") return ["warn", "Waiting"];
  return ["off", "Not set up"];
}
const toolPill = (t) => pill(...toolKind(t));

// The doctor's lines for this site's roads in: OK, needs attention (with the fix) or off.
function statusBox(r) {
  const list = r.status || [];
  if (!list.length) return null;
  // v2: only what needs fixing is on the page; every line, with the server's own words, folds.
  const bad = list.filter((x) => x.state === "NEEDS ATTENTION");
  const item = (x) => {
    const [cls, word] = STATE[x.state] || ["off", x.state];
    return h("li", null, h("span", { class: `tf ${cls}` }, word), h("p", null, h("strong", null, `${x.part}: `), x.says),
      x.fix && x.state !== "OK" ? h("p", { class: "doc-fix" }, "Fix: ", ...codeSpans(x.fix)) : null);
  };
  return h("section", { class: "s" }, h("h2", null, "Status"),
    bad.length ? h("ul", { class: "doc-list" }, bad.map(item)) : h("p", { class: "set-state" }, pill("good", "Working"), " Every road that is set up works."),
    h("details", { class: "fold set-more" }, h("summary", null, `Every check (${list.length})`), h("ul", { class: "doc-list" }, list.map(item))));
}

/* The doctor writes a command between backticks: those parts as <code> (text nodes, never
   HTML), the rest as text, so "`sudo systemctl ...`" reads as a command and wraps. */
export function codeSpans(text) {
  return String(text).split("`").map((part, i) => (i % 2 ? h("code", null, part) : part)).filter((x) => x !== "");
}

// Test Skald's address, in words (2.44.1: it proves the address, never the tool's key).
function testWords(t, r) {
  const [, head, more] = honestTest(r, t);
  return `${t.name}: ${head}${more ? ` ${more}` : ""}`;
}

/* 2.40: Settings shows one part per place (settings-pages.js): "hooks" (Status and the incoming
   hooks: Leads & tools), "webhooks" (outgoing), "search" (Search Console and Bing),
   "script" (the tag to copy: Data › Script tag & goals), "aikeys" (AI answers › API
   keys), or "all" (every part, as the page was). */
const LEDE = {
  all: "The script tag, incoming hooks, outgoing webhooks, and Search Console and Bing.",
  hooks: "Your site's server and the tools you use tell Skald about each lead: a booking, a payment, a form.",
  webhooks: "Skald posts a signed summary of each conversion to your CRM, Zapier or Slack.",
  search: "Queries, impressions, clicks and position from Google and Bing, synced every 6 hours.",
  script: "One line in every page's head: page views, form steps, clicks and booking embeds.",
  aikeys: "Each assistant's API key, so Skald can ask it the tracking profiles' questions.",
};
export function integrationsPart(part = "all") {
  // v2: "tool:<id>" (one tool's details, Leads & tools' drawer), "checks" (every check): no lede.
  const inDrawer = part.startsWith("tool:") || part === "checks";
  const title = inDrawer ? null : head1(part === "all" ? "Integrations" : "", LEDE[part] || LEDE.all);
  if (part === "aikeys") return [title, aiKeys()];
  if (!sessions()) return [title, h("div", { class: "state" }, h("div", null, "Integrations are set up here with accounts. On this server, use skald hooks secret, skald doctor and docs/INTEGRATIONS.md."))];
  if (isViewer()) return [title, h("div", { class: "state" }, h("div", null, `${VIEWER} Integrations are for admins.`))];
  const body = h("div", null, waitBox("Loading the integrations…"));
  const msg = status();
  const shown = h("div");
  let last = null;               // the last answer drawn (a choice redraws it, with no call)
  const reload = () => call(integPath()).then(draw);

  function showFresh() {
    if (!fresh || inDrawer) { shown.replaceChildren(); return; }   // a drawer shows it in its key's block
    const done = h("button", { type: "button", class: "btn" }, "I have copied it");
    done.addEventListener("click", () => { fresh = null; shown.replaceChildren(); });
    shown.replaceChildren(h("div", { class: "state ok acct-link", role: "status" }, h("div", null,
      h("p", null, h("strong", null, `${fresh.what}. `), "Copy it now: it is shown only this once. A new secret replaces the old one at once."),
      copyable(fresh.secret, "the secret"), fresh.url ? copyable(fresh.url, "the address") : null, h("div", { class: "acts" }, done))));
    shown.scrollIntoView({ block: "nearest" });
  }

  async function act(path, payload, done) {
    const r = await call(`integrations/${path}`, { site: chosen, ...payload });
    if (!r.ok) { msg.say(why(r)); return r; }
    // 2.44.1: the paste's or the make's answer stays with its tool, and the drawer stays open on it.
    // A key that still does not match keeps its question open; a webhook that sends no signature
    // goes to the way that makes it again (Calendly) or to Skald's own key (Cal.com, Typeform).
    const verdict = r.check?.verdict || "";
    if (payload.tool) {
      checks[payload.tool] = r.check || null;
      if (r.check || r.secret) asking = verdict === "no_match" || verdict === "unsigned" ? payload.tool : "";
      if (inDrawer && verdict === "unsigned") S.set({ how: payload.tool === "calendly" ? "remake" : "make" }, { replace: true });
      // A pasted key that matches: done, so the question folds away (Replace opens it again).
      if (inDrawer && verdict === "matches") S.set({ how: "" }, { replace: true });
    }
    if (r.secret) {
      fresh = { secret: r.secret, url: r.url, what: done, tool: payload.tool || "" };
      if (inDrawer) msg.say(""); else { showFresh(); msg.say(""); }
    } else msg.say(inDrawer && r.check ? "" : done, true);
    reload();
    return r;
  }

  function toolRow(t, one = false) {
    const acts = h("div", { class: "acts" });
    const k = keyWord(t);
    const drawActs = () => {
      let make = null;
      if (t.make !== false) {
        make = h("button", { type: "button", class: "btn", disabled: !t.rotatable }, t.set ? `Rotate ${k}` : `Make ${k}`);
        if (!t.rotatable) make.title = `This ${k} is set in the server's environment.`;
        make.addEventListener("click", () => {
          if (!t.set) { act("secret", { tool: t.tool }, `The ${k} for ${t.name}`); return; }
          confirmIn(acts, `Rotate the ${k} for ${t.name}? ${t.name} must be given the new one.`, "Yes, rotate", () => act("secret", { tool: t.tool }, `The new ${k} for ${t.name}`), drawActs);
        });
      }
      // Remove: the secret goes, so the address refuses further deliveries; the log stays.
      let rm = null;
      if (t.set && t.rotatable) {
        rm = h("button", { type: "button", class: "btn danger" }, "Remove");
        rm.addEventListener("click", () => confirmIn(acts, `Remove the ${t.name} hook? Its secret is deleted and further deliveries are refused. Past deliveries and conversions stay.`, "Yes, remove", () => act("hooks/remove", { tool: t.tool }, `${t.name}: removed. Its address now refuses deliveries.`), drawActs));
      }
      const test = h("button", { type: "button", class: "btn", disabled: !t.set }, "Test Skald's address");
      test.addEventListener("click", async () => {
        test.disabled = true;
        const r = await call("integrations/test", { site: chosen, tool: t.tool });
        test.disabled = false;
        if (!r.ok) { msg.say(why(r)); return; }
        msg.say(testWords(t, r), r.status === 200);
        reload();
      });
      acts.replaceChildren(...[one ? null : make, one ? null : test, rm].filter(Boolean));
    };
    drawActs();
    const badge = h("span", { class: `tf ${t.attention ? "warn" : t.set ? "on" : "off"}` }, t.set ? (t.where === "env" ? `set (environment ${t.env})` : `${k} saved`) : `no ${k}`);
    const state = t.words ? h("p", { class: t.attention ? "msg err" : "muted" }, `${t.words.replace(/^./, (c) => c.toUpperCase())}.${t.attention && t.fix ? ` ${t.fix}` : ""}`) : null;
    const log = h("details", null, h("summary", null, `Last deliveries (${t.deliveries.length})`),
      deliveriesTable(t.deliveries, `Deliveries from ${t.name}`, [
        ["When", (d) => when(d.received_at, ""), "muted n"], ["Answer", (d) => String(d.http_status), "c"],
        ["Outcome", (d) => OUTCOME[d.outcome] || d.outcome], ["Detail", (d) => copyIf("text", d.error || "", null, { label: "detail", cls: "" }), "muted"]]));
    // v2: one tool's details in Leads & tools' drawer (tool=<id>); 2.44.1: hook-key-ui.js.
    if (one) {
      const again = () => (last ? draw(last) : reload());
      return hookDrawer(t, {
        site: chosen, fresh: fresh?.tool === t.tool ? fresh : null, check: checks[t.tool] || null,
        how: S.read().how || "", asking: asking === t.tool,
        onHow: (id) => { asking = t.tool; S.set({ how: id }, { replace: true }); again(); },
        onAsk: () => { asking = t.tool; again(); },
        onCopied: () => { fresh = null; again(); },
        make: () => act("secret", { tool: t.tool }, `The ${k} for ${t.name}`),
        paste: (value) => act("hooks/paste", { tool: t.tool, secret: value }, `${t.name}: the ${k} is saved. It is not shown again.`),
        // The agent kit's lead job knows each tool (kit/agent/jobs/lead.md): Who will do it?, My AI agent.
        agent: () => S.set({ tool: "", how: "", setup: "lead", way: t.tool, by: "agent" }, { mark: { ov: "setup" } }),
        types: t.event_types ? typesForm(t) : null,
        more: [toolPill(t), " ", badge, state, acts, log],
      });
    }
    return h("details", { class: "sheet integ integ-d", open: !!t.attention || !!t.problem || null },
      h("summary", null, h("b", null, t.name), toolPill(t), h("span", { class: "grow" }), h("span", { class: "integ-go" }, t.set ? "Open" : "Set up")),
      badge, t.problem ? h("p", { class: "msg err" }, t.problem) : null, state, copyable(t.url, `the address for ${t.name}`),
      t.paste && t.rotatable ? pasteForm(t) : null, t.event_types ? typesForm(t) : null, acts, log);
  }

  // Calendly, Cal.com and NeetoCal: keep only this site's event types (one account often books for several businesses).
  function typesForm(t) {
    const e = t.event_types;
    const cal = t.tool === "calendly", neeto = t.tool === "neetocal";
    const box = h("textarea", { rows: "2", maxlength: "4000", autocomplete: "off", spellcheck: "false", disabled: !e.editable, placeholder: cal ? "https://api.calendly.com/event_types/..., or a booking-page slug such as demo" : neeto ? "a scheduling link's slug such as demo, or its address" : "an event type id such as 1234, or a slug such as 30min" });
    box.value = (e.value || []).join("\n");
    const save = h("button", { type: "submit", class: "btn", disabled: !e.editable }, "Save event types");
    const hint = `${e.value?.length ? `Keeps only these ${e.value.length}; any other event type is answered and not kept.` : "Empty: every event is kept."} One per line. ${cal ? "Calendly sends the event type's URI and its name, not the page's slug: a slug is compared with the name written as a slug (\u201cProduct demo\u201d is product-demo). The delivery log names each event type it left out." : neeto ? "NeetoCal names the scheduling link by its id, slug and SID; its name written as a slug matches too." : "Cal.com sends the event type's id and slug."}${e.source === "config" ? " Now set in the server's config; saving here wins over it." : ""}${e.editable ? "" : ` ${e.reason}`}`;
    const form = h("form", { class: "af-col", novalidate: true }, field(neeto ? "Only these NeetoCal scheduling links" : `Only these ${t.name} event types`, box, hint), h("div", null, save));
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      save.disabled = true;
      const types = box.value.split(/[\s,]+/).map((x) => x.trim()).filter(Boolean);
      const r = await call("integrations/hooks/types", { site: chosen, tool: t.tool, types });
      save.disabled = false;
      if (!r.ok) { msg.say(why(r)); return; }
      msg.say(types.length ? `${t.name}: only ${types.length} event type${types.length === 1 ? "" : "s"} kept from now on.` : `${t.name}: every event type is kept.`, true);
      reload();
    });
    return form;
  }

  // A signing secret the tool made (Stripe, HubSpot; Calendly, Cal.com and Typeform
  // may give their own): typed in once, sent to the server, never shown again.
  function pasteForm(t) {
    const k = keyWord(t);
    const box = input({ type: "password", autocomplete: "off", maxlength: "500", placeholder: t.set ? "saved: paste to replace" : "not saved yet" });
    const save = h("button", { type: "submit", class: "btn" }, `Save ${k}`);
    const hint = t.make === false ? `${t.name} makes its own ${k}; Skald cannot make one for it. Write-only: it is never shown again.` : `Or use Make ${k} and give that to ${t.name}. Write-only: it is never shown again.`;
    const form = h("form", { class: "af-row", novalidate: true }, field(`Paste the ${k} from ${t.secret_from || t.name}`, box, hint), save);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!box.value.trim()) { msg.say(`Paste the ${k} from ${t.secret_from || t.name} first.`); box.focus(); return; }
      save.disabled = true;
      const r = await act("hooks/paste", { tool: t.tool, secret: box.value }, `${t.name}: the ${k} is saved. It is not shown again.`);
      save.disabled = false;
      if (r.ok) {
        box.value = "";
        const said = checkWords(r.check, t);
        if (said) msg.say(`${t.name}: ${said.words}`, said.kind !== "bad");
      }
    });
    return form;
  }

  function hookRow(w) {
    const acts = h("div", { class: "acts" });
    const drawActs = () => {
      const test = h("button", { type: "button", class: "btn" }, "Send a test");
      test.addEventListener("click", async () => {
        test.disabled = true;
        const r = await call("integrations/webhooks/test", { site: chosen, id: w.id });
        test.disabled = false;
        if (!r.ok) { msg.say(why(r)); return; }
        const res = r.result || {};
        msg.say(res.state === "sent" ? `Sent: the address answered ${res.http_status}.` : `Not delivered: ${String(res.error || "refused").replace(/\.+$/, "")}.`, res.state === "sent");
        reload();
      });
      const rot = h("button", { type: "button", class: "btn" }, "Rotate secret");
      rot.addEventListener("click", () => confirmIn(acts, "Rotate this webhook's secret? Your receiver must check the new one.", "Yes, rotate", () => act("webhooks/rotate", { id: w.id }, "The webhook's new secret"), drawActs));
      const rm = h("button", { type: "button", class: "btn danger" }, "Remove");
      rm.addEventListener("click", () => confirmIn(acts, "Remove this webhook? Nothing more is sent to it.", "Yes, remove", () => act("webhooks/remove", { id: w.id }, "Removed."), drawActs));
      acts.replaceChildren(test, rot, rm);
    };
    drawActs();
    const log = h("details", null, h("summary", null, `Last deliveries (${w.deliveries.length})`),
      deliveriesTable(w.deliveries, "Outgoing deliveries", [
        ["Made", (d) => when(d.created_at, ""), "muted n"], ["Event", (d) => copyIf("text", d.event || "", null, { label: "event", cls: "" })],
        ["State", (d) => (d.state === "pending" ? `waiting, try ${d.attempts + 1} at ${when(d.next_at, "")}` : d.state)],
        ["Answer", (d) => (d.http_status == null ? "" : String(d.http_status)), "c"], ["Detail", (d) => copyIf("text", d.error || "", null, { label: "detail", cls: "" }), "muted"]]));
    return h("div", { class: "sheet integ" }, h("h3", { class: "path" }, withUrl(h("span", null, w.url), w.url, { cls: "ua-after" })),
      h("p", { class: "muted" }, `${w.events.join(", ")}. Added ${when(w.created_at, "")}${w.created_by ? ` by ${w.created_by}` : ""}.`), acts, log);
  }

  function addForm(r) {
    const url = input({ type: "url", placeholder: "https://hooks.example.com/skald", maxlength: "500", autocomplete: "off", inputmode: "url" });
    const boxes = (r.events || []).map((e) => h("label", { class: "chk" }, h("input", { type: "checkbox", value: e, checked: e === "conversion.completed" || e === "lead.won" }), h("span", null, h("b", null, e), h("small", null, EVENT_WORDS[e] || ""))));
    const add = h("button", { type: "submit", class: "btn primary" }, "Add webhook");
    const form = h("form", { class: "af-col", novalidate: true }, field("Address", url, "https only. Skald signs each POST: X-Skald-Signature: t=<time>,v1=<HMAC-SHA256 of \"<t>.<body>\">."),
      h("fieldset", { class: "af-set" }, h("legend", null, "Events"), boxes), h("div", null, add));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const events = boxes.map((l) => l.querySelector("input")).filter((c) => c.checked).map((c) => c.value);
      if (!url.value.trim()) { msg.say("Give the address first."); url.focus(); return; }
      if (!events.length) { msg.say("Choose at least one event."); return; }
      add.disabled = true;
      const got = await act("webhooks/add", { url: url.value.trim(), events }, "The new webhook's secret");
      add.disabled = false;
      if (got.ok) url.value = "";
    });
    return h("details", { class: "fold set-more", open: !(r.webhooks || []).length || null }, h("summary", null, "Add an outgoing webhook"), form);
  }

  function draw(r) {
    if (!r.ok) { body.replaceChildren(h("p", { class: "empty" }, why(r, "The integrations could not be loaded."))); return; }
    chosen = r.site;
    last = r;
    if (part.startsWith("tool:")) {
      const t = (r.tools || []).find((x) => x.tool === part.slice(5));
      body.replaceChildren(t ? toolRow(t, true) : h("p", { class: "empty" }, "That tool is not one Skald knows."));
      return;
    }
    if (part === "checks") { body.replaceChildren(checksList(r)); return; }
    const pick = (r.sites || []).length > 1 ? h("select", { "aria-label": "Site" }, r.sites.map((s) => h("option", { value: s, selected: s === r.site }, s))) : null;
    if (pick) pick.addEventListener("change", () => { chosen = pick.value; fresh = null; showFresh(); msg.say(""); reload(); });
    const want = (k) => part === "all" || part === k;
    body.replaceChildren(
      pick ? h("section", { class: "s" }, field("Site", pick, r.install_admin ? "As an install admin you may set up any site." : "The sites of your organisation.")) : "",
      r.locked ? h("p", { class: "msg err" }, r.locked) : "",
      want("hooks") ? statusBox(r) || "" : "",
      want("script") ? scriptBox(r) : "",
      !want("hooks") ? "" : h("section", { class: "s" }, h("h2", null, "Incoming hooks"),
        h("p", { class: "sub" }, "Your site's server and the tools you use tell Skald what happened: a booking, a payment, a form. Give each tool its address and its secret; Stripe and HubSpot make their own secret, which you paste here. The Webhooks guide says where in each tool."),
        r.takes_hooks ? null : h("p", { class: "msg err" }, "This install does not report on this site yet, so its hooks are not answered."),
        h("div", { class: "integ-list" }, (r.tools || []).map(toolRow))),
      !want("webhooks") ? "" : h("section", { class: "s" }, h("h2", null, "Outgoing webhooks"),
        h("p", { class: "sub" }, "Skald posts a signed summary of each conversion to your CRM, Zapier or Slack: the action, its source, campaign, landing page, country, device, visits and time before converting, and the anonymous journey. Never a name or an email. A failed delivery is tried again for about 15 hours."),
        (r.webhooks || []).length ? r.webhooks.map(hookRow) : h("p", { class: "empty" }, "No outgoing webhooks yet."),
        addForm(r)),
      // v2: the AI agent's way is Finish set-up's (Who will do it?, settings-pages.js).
      part === "all" ? agentSearch(r.site) : "",
      want("search") ? searchBox(r.site) : "");
  }

  showFresh();
  reload();
  return [title, shown, body, part === "all" ? aiKeys() : null, msg];
}
export default function integrations() { return integrationsPart("all"); }

// 2.40: the Search Console & Bing tab's way to hand it to an AI agent: the checklist's
// "search" Set up dialog (setup-search.js, agent-first.js), opened here with setup=search.
function agentSearch(site) {
  const go = h("button", { type: "button", class: "btn" }, "Let your AI agent do it");
  go.addEventListener("click", async () => (await import("./setup-dialogs.js")).openSetup("search", site, {}));
  return h("p", { class: "sub" }, "Your AI agent can find the property and make Skald's robot account, and tells you the one click left. ", go);
}
