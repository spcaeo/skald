// Behaviour of skald/webapp/snippet/skald.js in a tiny fake DOM.
// Run: node tests/js/skald-snippet.mjs  (tests/test_snippet.py runs it too).
// Hosts are example.com / example.org; nothing here is real.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const FILE = fileURLToPath(new URL("../../skald/webapp/snippet/skald.js", import.meta.url));
const SOURCE = readFileSync(FILE, "utf8");
const VID = /^skv_[A-Za-z0-9_-]{22}$/;

class Store {
  constructor() { this.m = new Map(); }
  getItem(k) { return this.m.has(k) ? this.m.get(k) : null; }
  setItem(k, v) { this.m.set(k, String(v)); }
  removeItem(k) { this.m.delete(k); }
}

// One simple selector: "input", "textarea", "input[type=email]", "input[type='']" or "input:not([type])".
// The type matches whatever its case, as an HTML attribute selector does.
function matches(node, sel) {
  const m = /^([a-z]+)(?::not\(\[type\]\)|\[type=(?:([a-z-]+)|'')\])?$/.exec(sel.trim());
  if (!m || node.tagName !== m[1].toUpperCase()) return false;
  const type = node.getAttribute("type");
  if (sel.includes(":not(")) return type == null;
  if (sel.includes("''")) return type === "";
  return m[2] ? (type || "").toLowerCase() === m[2] : true;
}

function el(tag, attrs = {}, parent = null) {
  const node = {
    tagName: tag.toUpperCase(), attrs, parentNode: parent, nodeType: 1, kids: [],
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    // The first descendant matching any selector of a comma list (the tag's typed fields).
    querySelector(list) {
      const sels = list.split(",");
      const walk = (n) => { for (const k of n.kids) { if (sels.some((x) => matches(k, x))) return k; const got = walk(k); if (got) return got; } return null; };
      return walk(this);
    },
  };
  if (parent) parent.kids.push(node);
  return node;
}
// A form with one field a person types into (an email box), and that field.
function typed(attrs = {}) {
  const form = el("form", attrs);
  return { form, field: Object.assign(el("input", { type: "email", name: "email" }, form), { form }) };
}

function page(opts = {}) {
  const url = new URL(opts.url || "https://www.example.com/pricing/");
  const loc = {};
  const go = (u) => {
    const x = new URL(u, loc.href || url.href);
    Object.assign(loc, { href: x.href, hostname: x.hostname, pathname: x.pathname,
      search: x.search, hash: x.hash, protocol: x.protocol, origin: x.origin });
  };
  go(url.href);
  const sent = [], fetched = [], cookies = new Map(), cookieWrites = [];
  const listeners = { doc: {}, win: {} };
  const add = (where) => (type, fn) => { (listeners[where][type] ||= []).push(fn); };
  const embeds = opts.embeds || [];
  const script = el("script", { src: opts.src || "/traffic-js/skald.js", ...(opts.attrs || {}) });
  // As in a browser: the element's src property is the absolute address.
  script.src = new URL(script.attrs.src, url.href).href;
  const document = {
    currentScript: script, referrer: opts.referrer || "", readyState: "complete",
    prerendering: !!opts.prerendering,
    documentElement: Object.assign(el("html"), { scrollHeight: opts.height || 4000 }),
    addEventListener: add("doc"),
    querySelectorAll: () => embeds,
    // Only the not-found marker is asked for one at a time.
    querySelector: (sel) => (sel === '[data-skald="404"]' && opts.notFound ? el("body") : null),
    get cookie() { return [...cookies].map(([k, v]) => `${k}=${v}`).join("; "); },
    set cookie(text) {
      cookieWrites.push(text);
      const [pair] = text.split(";");
      const [k, v] = pair.split("=");
      if (/max-age=0(;|$)/.test(text)) cookies.delete(k); else cookies.set(k, v);
    },
  };
  for (const [k, v] of Object.entries(opts.cookies || {})) cookies.set(k, v);
  const navigator = {
    doNotTrack: opts.dnt ? "1" : undefined, globalPrivacyControl: !!opts.gpc,
    sendBeacon(u, blob) {
      if (opts.noBeacon) return false;
      sent.push({ url: u, type: blob.type, body: JSON.parse(blob.text) });
      return true;
    },
  };
  const replaced = [];
  const history = {
    state: null,
    pushState(_s, _t, u) { go(u); }, replaceState(_s, _t, u) { replaced.push(u); go(u); },
  };
  const ctx = {
    document, navigator, history, location: loc, innerWidth: 1200, innerHeight: 800, scrollY: 0,
    localStorage: new Store(), sessionStorage: new Store(),
    URL, URLSearchParams, btoa, crypto: globalThis.crypto,
    Blob: class { constructor(parts, o) { this.text = parts.join(""); this.type = o.type; } },
    // The beacon's answer: X-Skald-Sh as opts.answer says (null: not sent, as before 2.27).
    fetch: (u, init) => { fetched.push({ url: u, init, body: JSON.parse(init.body) });
      if (opts.fetchFails) return Promise.reject(new TypeError("blocked"));
      const said = "answer" in opts ? opts.answer : "0";
      return Promise.resolve({ ok: opts.status ? opts.status < 300 : true, status: opts.status || 204,
        headers: { get: (k) => (k.toLowerCase() === "x-skald-sh" ? said : null) } }); },
    MutationObserver: class { constructor(fn) { this.fn = fn; } observe() {} },
    setTimeout: (fn) => { fn(); return 1; }, clearTimeout: () => {},
    addEventListener: add("win"),
  };
  ctx.window = ctx;
  if (opts.queue) ctx.skald = Object.assign(() => {}, { q: opts.queue });
  // Microsoft Clarity's own snippet: its clarity() queue, the calls kept (SKALD-97).
  if (opts.clarity) ctx.clarity = (...args) => opts.clarity.push(args);
  // Sharing known off for a day unless a test says otherwise (opts.sh: a flag, or null for none).
  const flag = "sh" in opts ? opts.sh : `0|${Date.now()}`;
  if (flag != null) ctx.localStorage.setItem("skald.sh", flag);
  if (opts.storage) for (const [k, v] of Object.entries(opts.storage)) ctx.localStorage.setItem(k, v);
  vm.createContext(ctx);
  vm.runInContext(opts.source || SOURCE, ctx);
  const fire = (where, type, ev) => (listeners[where][type] || []).forEach((fn) => fn(ev));
  return {
    ctx, sent, fetched, cookies, cookieWrites, loc, replaced, listeners,
    names: () => sent.map((s) => s.body.e),
    last: () => sent[sent.length - 1].body,
    doc: (type, target) => fire("doc", type, { target }),
    message: (origin, data) => fire("win", "message", { origin, data }),
    scroll: (y) => { ctx.scrollY = y; fire("win", "scroll", {}); },
    copy: () => fire("doc", "copy", {}),
    popstate: () => fire("win", "popstate", {}),
    pageshow: (persisted) => fire("win", "pageshow", { persisted }),
    // A page loaded ahead (prerender) is shown: Chrome clears the flag, then fires the event.
    activate: () => { document.prerendering = false; fire("doc", "prerenderingchange", {}); },
  };
}

const tests = {
  "SKALD-97: with data-clarity=\"true\" and Microsoft Clarity on the page, the visitor ID is its skald_vid tag, set once"() {
    const on = { "data-clarity": "true" };
    const calls = [];
    const p = page({ clarity: calls, attrs: on });
    const vid = p.ctx.skald("id");
    assert.match(vid, /^skv_/);
    assert.deepEqual(calls, [["set", "skald_vid", vid]]);
    p.ctx.skald("consent", true);
    assert.equal(calls.length, 1, "once per page");
    const none = [];
    page({ clarity: none, attrs: { ...on, "data-consent": "required" } });
    assert.deepEqual(none, [], "without consent: no ID, no tag");
    const later = [];
    const q = page({ clarity: later, attrs: { ...on, "data-consent": "required" } });
    q.ctx.skald("consent", true);
    assert.deepEqual(later, [["set", "skald_vid", q.ctx.skald("id")]], "set once consent is given");
    q.ctx.skald("consent", false);
    q.ctx.skald("consent", true);
    assert.equal(later.length, 2, "consent taken back and given again: the new ID goes too");
    assert.equal(later[1][2], q.ctx.skald("id"));
    page({ attrs: on });  // no Clarity: nothing to call, nothing breaks
  },
  "SKALD-97: without data-clarity=\"true\" the tag never calls Microsoft Clarity (opt-in per site)"() {
    const calls = [];
    const p = page({ clarity: calls });
    assert.match(p.ctx.skald("id"), /^skv_/);
    p.ctx.skald("consent", true);
    assert.deepEqual(calls, []);
    const off = [];
    page({ clarity: off, attrs: { "data-clarity": "false" } });
    assert.deepEqual(off, []);
  },
  "a page loaded ahead (prerender) sends nothing until it is shown, then one page view (#62)"() {
    const p = page({ prerendering: true, url: "https://www.example.com/implementation/",
      referrer: "https://www.example.com/pricing/" });
    // While Chrome prepares it: the framework's own replaceState, a scroll, a copy. Nothing goes.
    p.ctx.history.replaceState({}, "", "/implementation/?hydrated=1");
    p.scroll(5000);
    p.copy();
    assert.deepEqual(p.names(), [], "nothing sent while the page is only loaded ahead");
    p.activate();
    assert.deepEqual(p.names(), ["page_view"], "one page view once it is shown");
    assert.equal(p.last().p, "/implementation/");
    assert.equal(p.last().t, 0, "its clock starts when it is shown");
    p.activate();
    assert.deepEqual(p.names(), ["page_view"], "shown once, counted once");
  },
  "a page that is never shown sends nothing at all (#62)"() {
    const p = page({ prerendering: true });
    p.doc("submit", el("form", { id: "contact" }));
    assert.deepEqual(p.names(), []);
  },
  "page view on load, with the ID and the visit's source"() {
    const p = page({ url: "https://www.example.com/pricing/?utm_source=Newsletter&x=1",
      referrer: "https://www.google.com/search" });
    assert.deepEqual(p.names(), ["page_view"]);
    const b = p.last();
    assert.equal(p.sent[0].url, "/traffic-beacon");
    assert.equal(p.sent[0].type, "text/plain");
    assert.equal(b.p, "/pricing/");
    assert.equal(b.r, "google.com");
    assert.equal(b.u, "newsletter");
    assert.equal(b.vw, "lg");
    assert.match(b.v, VID);
    assert.equal(p.ctx.localStorage.getItem("skald.vid"), b.v);
    assert.equal(p.cookieWrites.length, 0);
    assert.equal(p.ctx.skald("id"), b.v);
  },
  "a page view carries the visit's campaign tags and ad click kind; events do not (2.45)"() {
    const p = page({ url: "https://www.example.com/?utm_source=News&utm_medium=CPC&utm_campaign=Spring%20Sale&gclid=Cj0-abc_1",
      referrer: "https://www.google.com/" });
    const b = p.last();
    assert.equal(b.u, "news");
    assert.equal(b.m, "cpc");
    assert.equal(b.c, "spring sale");
    assert.equal(b.k, "gclid");                      // the kind only: CK=0, the site keeps no IDs
    p.doc("click", Object.assign(el("a", { "data-skald-cta": "hero" }), { href: "" }));
    const cta = p.last();
    assert.equal(cta.e, "cta_click");
    assert.ok(!("m" in cta) && !("c" in cta) && !("k" in cta));
    assert.equal(cta.u, "news");
    p.ctx.history.pushState({}, "", "/pricing/");
    assert.equal(p.last().c, "spring sale");         // the visit's tags, from the session
    assert.equal(p.last().k, "gclid");
  },
  "with CK=1 the page view carries the click ID itself (2.45)"() {
    const p = page({ url: "https://www.example.com/?msclkid=4f2a9c", source: SOURCE.replace("CK=0", "CK=1") });
    assert.equal(p.last().k, "msclkid:4f2a9c");
    p.ctx.history.pushState({}, "", "/next/");
    assert.equal(p.last().k, "msclkid:4f2a9c");
  },
  "an existing ID is kept"() {
    const old = "skv_" + "Z".repeat(22);
    const p = page({ storage: { "skald.vid": old } });
    assert.equal(p.last().v, old);
  },
  "SPA navigation sends one page view per new path"() {
    const p = page({ referrer: "https://news.example.org/" });
    p.ctx.history.pushState({}, "", "/features/");
    p.ctx.history.replaceState({}, "", "/features/");
    p.ctx.history.pushState({}, "", "/features/?tab=2");
    p.loc.pathname = "/pricing/";
    p.popstate();
    assert.deepEqual(p.sent.map((s) => s.body.p), ["/pricing/", "/features/", "/pricing/"]);
    assert.ok(p.sent.every((s) => s.body.r === "news.example.org"));
    assert.equal(new Set(p.sent.map((s) => s.body.v)).size, 1);
  },
  "a page restored from the back-forward cache is a page opening again"() {
    const p = page();
    p.pageshow(false);                  // an ordinary load: already counted
    assert.deepEqual(p.names(), ["page_view"]);
    p.pageshow(true);                   // back to it from the cache: no load, no HTML request
    assert.deepEqual(p.names(), ["page_view", "page_view"]);
    assert.deepEqual(p.sent.map((s) => s.body.p), ["/pricing/", "/pricing/"]);
    assert.equal(p.last().t, 0);        // its time on the page starts again
    p.ctx.history.pushState({}, "", "/features/");
    p.pageshow(true);
    assert.deepEqual(p.sent.map((s) => s.body.p), ["/pricing/", "/pricing/", "/features/", "/features/"]);
  },
  "no page opening from the cache without consent or with Do Not Track"() {
    const p = page({ attrs: { "data-consent": "required" } });
    p.pageshow(true);
    assert.equal(p.sent.length, 0);
    const q = page({ dnt: true });
    q.pageshow(true);
    assert.equal(q.sent.length, 0);
  },
  "forms: start once per form per page, submit, never a value"() {
    const p = page();
    const form = el("form", { id: "Contact Us" });
    const input = Object.assign(el("input", { name: "email" }, form), { form,
      value: "person@example.com" });
    const signup = el("form", { name: "trial", "data-skald": "signup" });
    const search = el("form", { role: "search" });
    const off = el("form", { "data-skald": "off" });
    p.doc("focusin", input);
    p.doc("focusin", input);
    p.doc("submit", form);
    p.doc("focusin", el("input", {}, el("div", {}, signup)));
    p.doc("submit", signup);
    p.doc("focusin", el("input", {}, search));
    p.doc("focusin", el("input", {}, off));
    p.doc("focusin", el("input", {}, el("div")));
    p.ctx.history.pushState({}, "", "/other/");
    p.doc("focusin", input);
    assert.deepEqual(p.names(), ["page_view", "form_start", "form_submit", "signup_start",
      "signup_submit", "page_view", "form_start"]);
    assert.deepEqual(p.sent.slice(1, 5).map((s) => s.body.id),
      ["contact_us", "contact_us", "trial", "trial"]);
    const all = JSON.stringify(p.sent);
    assert.ok(!all.includes("person@example.com"));
    for (const s of p.sent) {
      for (const k of Object.keys(s.body)) assert.ok(["e", "p", "vw", "t", "id", "r", "u", "v"].includes(k), k);
    }
  },
  "clicks: tel, mailto, outbound, CTA, IDs on links"() {
    const p = page({ attrs: { "data-link-domains": "app.example.net, shop.example.org" } });
    const v = p.ctx.skald("id");
    const a = (href, attrs = {}, parent = null) => Object.assign(el("a", attrs, parent), { href });
    p.doc("click", a("tel:+15550100"));
    p.doc("click", a("mailto:hello@example.com"));
    const out = a("https://www.other.example.org/page");
    p.doc("click", out);
    const app = a("https://app.example.net/signup?plan=pro");
    p.doc("click", el("span", {}, app));
    const cal = a("https://calendly.com/acme/demo");
    p.doc("click", cal);
    const tagged = a("https://calendly.com/acme/demo?utm_content=spring");
    p.doc("click", tagged);
    p.doc("click", el("span", {}, el("button", { "data-skald-cta": "Book Demo Header" })));
    p.doc("click", a("https://www.example.com/pricing/"));
    assert.deepEqual(p.names(), ["page_view", "tel_click", "mailto_click", "outbound_click",
      "outbound_click", "outbound_click", "outbound_click", "cta_click"]);
    assert.equal(p.sent[1].body.id, undefined);
    assert.equal(p.sent[3].body.id, "other.example.org");
    assert.equal(p.sent[7].body.id, "book_demo_header");
    assert.equal(out.href, "https://www.other.example.org/page");
    assert.equal(new URL(app.href).searchParams.get("skv"), v);
    assert.equal(new URL(app.href).searchParams.get("plan"), "pro");
    assert.equal(new URL(cal.href).searchParams.get("utm_content"), v);
    assert.equal(new URL(tagged.href).searchParams.get("utm_content"), "spring");
  },
  "embed messages only from their own origins"() {
    const p = page();
    p.message("https://calendly.com", { event: "calendly.event_type_viewed" });
    p.message("https://calendly.com", { event: "calendly.date_and_time_selected" });
    p.message("https://calendly.com", { event: "calendly.event_scheduled", payload: {} });
    p.message("https://calendly.com", { event: "calendly.page_height" });
    p.message("https://calendly.com", "a string");
    p.message("https://evil.example.org", { event: "calendly.event_scheduled" });
    p.message("https://app.cal.com", { type: "linkReady" });
    p.message("https://app.cal.com", { type: "bookingSuccessfulV2", data: {} });
    p.message("https://app.cal.com", { type: "__dimensionChanged" });
    p.message("https://meetings.hubspot.com", { meetingBookSucceeded: true, meetingsPayload: {} });
    p.message("https://meetings.hubspot.com", { height: 600 });
    p.message("https://meetings.hubspot.com.evil.example.org", { meetingBookSucceeded: true });
    p.message("https://example.com", null);
    assert.deepEqual(p.names(), ["page_view", "calendly_open", "calendly_time_selected",
      "calendly_booked", "cal_open", "cal_booked", "hubspot_meeting_booked"]);
  },
  "NeetoCal (SKALD-54): its embed's messages from its own hosts only"() {
    const p = page();
    const o = "https://acme.neetocal.com";
    p.message(o, { source: "neetocal", type: "host_probe" });
    p.message(o, { type: "neeto-cal-height-change-event", height: 720 });
    p.message(o, { source: "neetocal", type: "slot_selected", payload: { date: "2026-10-12" } });
    p.message(o, { source: "neetocal", type: "booking_confirmed", payload: { form_data: {} } });
    p.message(o, { source: "neetocal", type: "analytics_event", name: "purchase" });
    p.message(o, { source: "neetocal", type: "toString" });
    p.message("https://acme.neetocal.com.evil.example.org", { source: "neetocal", type: "booking_confirmed" });
    p.message("https://notneetocal.com", { source: "neetocal", type: "booking_confirmed" });
    p.message("http://acme.neetocal.com", { source: "neetocal", type: "booking_confirmed" });
    assert.deepEqual(p.names(), ["page_view", "neetocal_open", "neetocal_time_selected", "neetocal_booked"],
      "opened once per page, then a time and the booking; nothing from a lookalike host");
  },
  "NeetoCal links and embeds get the ID as skv"() {
    const frame = el("iframe", { src: "https://acme.neetocal.com/demo?embedded=true" });
    const own = el("iframe", { src: "https://acme.neetocal.com/demo?skv=skv_" + "B".repeat(22) });
    const p = page({ embeds: [frame, own] });
    const v = p.ctx.skald("id");
    assert.equal(new URL(frame.attrs.src).searchParams.get("skv"), v);
    assert.equal(new URL(frame.attrs.src).searchParams.get("embedded"), "true");
    assert.equal(new URL(own.attrs.src).searchParams.get("skv"), "skv_" + "B".repeat(22), "its own is kept");
    const link = Object.assign(el("a", {}), { href: "https://acme.neetocal.com/demo" });
    p.doc("click", link);
    assert.equal(new URL(link.href).searchParams.get("skv"), v);
    assert.deepEqual(p.names().slice(-1), ["outbound_click"]);
  },
  "Calendly embeds get the ID as utm_content"() {
    const frame = el("iframe", { src: "https://calendly.com/acme/demo?hide_gdpr_banner=1" });
    const widget = el("div", { "data-url": "https://calendly.com/acme/demo" });
    const own = el("iframe", { src: "https://calendly.com/acme/demo?utm_content=spring" });
    const p = page({ embeds: [frame, widget, own] });
    const v = p.ctx.skald("id");
    assert.equal(new URL(frame.attrs.src).searchParams.get("utm_content"), v);
    assert.equal(new URL(frame.attrs.src).searchParams.get("hide_gdpr_banner"), "1");
    assert.equal(new URL(widget.attrs["data-url"]).searchParams.get("utm_content"), v);
    assert.equal(own.attrs.src, "https://calendly.com/acme/demo?utm_content=spring");
  },
  "SKALD-67: a dialog's close form, a close button, pickers and quizzes are not forms"() {
    const p = page();
    // <form method="dialog"><button>Close</button></form>: the pop-up's X (GitHub #116).
    const x = el("form", { method: "DIALOG", class: "exit__close-form" });
    const close = el("button", {}, x);
    p.doc("focusin", close);
    fireSubmit(p, x, close);
    // A real form whose own close button says formmethod="dialog": nothing on that button.
    const { form, field } = typed({ id: "contact" });
    const shut = el("button", { formmethod: "dialog" }, form);
    p.doc("focusin", shut);
    fireSubmit(p, form, shut);
    // A picker made of buttons only and a quiz of radio buttons: nothing.
    const pick = el("form", { class: "rm rm-pick", "data-rm-pick": "" });
    const btn = el("button", { type: "submit" }, pick);
    p.doc("focusin", btn);
    fireSubmit(p, pick, btn);
    const quiz = el("form", { id: "the-copier-check-form" });
    const radio = el("input", { type: "radio", name: "q1" }, el("label", {}, quiz));
    p.doc("focusin", radio);
    p.doc("submit", quiz);
    // A search box that is not marked role="search" is not a typed field either.
    const find = el("form", { action: "/search" });
    p.doc("focusin", el("input", { type: "search", name: "q" }, find));
    p.doc("submit", find);
    assert.deepEqual(p.names(), ["page_view"], "none of them counts");
    // The real form still counts, once started and once sent by its own send button.
    p.doc("focusin", field);
    fireSubmit(p, form, el("button", { type: "submit" }, form));
    assert.deepEqual(p.names(), ["page_view", "form_start", "form_submit"]);
    assert.deepEqual(p.sent.slice(1).map((s) => s.body.id), ["contact", "contact"]);
  },
  "SKALD-67: a picker or quiz counts when the site marks it with data-skald"() {
    const p = page();
    const pick = el("form", { id: "plan-picker", "data-skald": "picker" });
    const btn = el("button", {}, pick);
    p.doc("focusin", btn);
    fireSubmit(p, pick, btn);
    assert.deepEqual(p.names(), ["page_view", "form_start", "form_submit"]);
    assert.equal(p.last().id, "plan-picker");
    const bare = el("form", { "data-skald": "Plan Picker", action: "/pick" });
    fireSubmit(p, bare, el("button", {}, bare));
    assert.equal(p.last().id, "plan_picker", "no id or name: its mark names it, before the path");
    // data-skald="off" still leaves a real form out.
    const off = typed({ "data-skald": "off" });
    p.doc("focusin", off.field);
    p.doc("submit", off.form);
    assert.equal(p.sent.length, 4);
    // A dialog form the site marks (a pop-up form its own script sends) counts: the mark wins.
    const marked = typed({ method: "dialog", "data-skald": "contact", id: "pop-contact" });
    p.doc("focusin", marked.field);
    p.doc("submit", marked.form);
    assert.deepEqual(p.names().slice(-2), ["form_start", "contact_submit"]);
  },
  "SKALD-67: typed fields: no type, text, email, tel, number, url, password, date and time, textarea"() {
    for (const [tag, type] of [["input", null], ["input", ""], ["input", "text"], ["input", "EMAIL"], ["input", "tel"], ["input", "number"],
      ["input", "url"], ["input", "password"], ["input", "date"], ["input", "time"], ["input", "month"], ["input", "week"],
      ["input", "datetime-local"], ["textarea", null]]) {
      const p = page();
      const form = el("form", { id: "f" });
      const f = Object.assign(el(tag, type != null ? { type } : {}, el("div", {}, form)), { form });
      p.doc("focusin", f);
      assert.deepEqual(p.names(), ["page_view", "form_start"], `${tag} ${type}`);
    }
    for (const type of ["hidden", "checkbox", "radio", "submit", "button", "range", "file", "search"]) {
      const p = page();
      const form = el("form", { id: "f" });
      p.doc("focusin", Object.assign(el("input", { type }, form), { form }));
      p.doc("submit", form);
      assert.deepEqual(p.names(), ["page_view"], type);
    }
  },
  "SKALD-67: a control named \"form\" does not hide its form (form.form is that control)"() {
    const p = page();
    const { form, field } = typed({ id: "contact" });
    const hidden = Object.assign(el("input", { type: "hidden", name: "form" }, form), { form });
    form.form = hidden;                      // a browser's named access: <form>.form is the control
    p.doc("focusin", field);
    p.doc("submit", form);
    assert.deepEqual(p.names(), ["page_view", "form_start", "form_submit"]);
    assert.deepEqual(p.sent.slice(1).map((s) => s.body.id), ["contact", "contact"]);
  },
  "SKALD-67: a form with no id or name is named by aria-label, its post path, then its class"() {
    const p = page({ url: "https://www.example.com/contact-us/" });
    const named = (attrs) => { const t = typed(attrs); p.doc("submit", t.form); return p.last().id; };
    assert.equal(named({ "aria-label": "Talk to sales" }), "talk_to_sales");
    assert.equal(named({ "data-endpoint": "/forms/contact?ref=Top#x" }), "forms_contact", "the path only, never the query");
    assert.equal(named({ action: "https://forms.example.org/v2/Submit/" }), "form", "another site's address never names a form");
    assert.equal(named({ action: "https://formsubmit.example.org/owner@example.com" }), "form", "nor an address in it");
    assert.equal(named({ action: "/Contact-Us/send/" }), "contact-us_send", "this site's path, no slash at the end");
    // Privacy (review): a segment with a digit, @ or %, or of 25 characters or more, is left out:
    // a webhook's secret, an order or tracking number typed into the address, an email.
    assert.equal(named({ action: "/hooks/catch/123456/ab1cd2/" }), "hooks_catch");
    assert.equal(named({ action: "/track/1Z999AA10123456784" }), "track");
    assert.equal(named({ action: "/hooks/q7mxk2zpa9wvb3ncr8dlte5h" }), "hooks");
    assert.equal(named({ action: "/subscribe/abcdefghijklmnopqrstuvwxyz" }), "subscribe");
    assert.equal(named({ action: "/send/person%40example.com" }), "send");
    assert.equal(named({ action: "/u/person@example.com", class: "news" }), "u");
    assert.equal(named({ action: "/12345/abc@x/", class: "news" }), "news", "nothing left of the path: the class");
    assert.equal(named({ action: "/subscribe", class: "news" }), "subscribe");
    assert.equal(named({ class: "  wpcf7-form init " }), "wpcf7-form");
    assert.equal(named({ action: "/", class: "lead" }), "lead", "a path that names nothing gives way to the class");
    assert.equal(named({ action: "" , class: "lead" }), "lead", "an empty action is no path");
    assert.equal(named({}), "form");
    assert.equal(named({ id: "Contact", "aria-label": "x", action: "/y" }), "contact", "id first");
    assert.equal(named({ name: "trial", action: "/y" }), "trial", "then name");
    assert.equal(named({ "aria-label": "Sales", "data-skald": "contact" }), "sales", "aria-label before the mark");
    assert.equal(named({ "data-skald": "signup", action: "/y" }), "signup", "the mark before the path");
    assert.equal(named({ "aria-label": "A".repeat(90) }).length, 60);
    const t = typed({ action: "javascript:void(0)" });
    p.doc("submit", t.form);
    assert.equal(p.last().id, "form", "a javascript: action is not a path");
    for (const s of p.sent.slice(1)) assert.match(s.body.id, /^[a-z0-9][a-z0-9_.:-]{0,59}$/);
  },
  "contact and early-access forms send their own submit"() {
    const p = page();
    const contact = el("form", { id: "contact", "data-skald": "contact" });
    const wait = el("form", { id: "early", "data-skald": "waitlist" });
    p.doc("focusin", el("input", {}, contact));
    p.doc("submit", contact);
    p.doc("focusin", el("input", {}, wait));
    p.doc("submit", wait);
    assert.deepEqual(p.names(), ["page_view", "form_start", "contact_submit", "form_start",
      "waitlist_submit"]);
    assert.deepEqual(p.sent.slice(1).map((s) => s.body.id), ["contact", "contact", "early", "early"]);
  },
  "read three quarters and copied text: once per page, never the text"() {
    const p = page({ height: 4000 });
    p.scroll(1000);                        // 1000 + 800 < 3000
    p.scroll(2300);                        // 2300 + 800 >= 3000
    p.scroll(3200);
    p.copy();
    p.copy();
    assert.deepEqual(p.names(), ["page_view", "scroll_75", "copy_text"]);
    p.ctx.history.pushState({}, "", "/next/");
    p.scroll(3200);
    p.copy();
    assert.deepEqual(p.names().slice(3), ["page_view", "scroll_75", "copy_text"]);
    assert.ok(p.sent.every((s) => !("id" in s.body)));
  },
  "a page marked data-skald=404 sends 404_view once"() {
    const p = page({ notFound: true });
    assert.deepEqual(p.names(), ["page_view", "404_view"]);
    p.ctx.history.replaceState({}, "", "/pricing/");
    assert.deepEqual(p.names(), ["page_view", "404_view"]);
    assert.deepEqual(page().names(), ["page_view"]);
  },
  "an ID from another of your domains is adopted and taken out of the address"() {
    const theirs = "skv_" + "A".repeat(22);
    const old = "skv_" + "Z".repeat(22);
    // data-accept-id="true": adopted, even over an ID this browser had here.
    let p = page({ url: `https://app.example.net/signup?plan=pro&skv=${theirs}#top`,
      attrs: { "data-accept-id": "true" }, storage: { "skald.vid": old } });
    assert.equal(p.last().v, theirs);
    assert.equal(p.ctx.localStorage.getItem("skald.vid"), theirs);
    assert.equal(p.loc.href, "https://app.example.net/signup?plan=pro#top");
    assert.deepEqual(p.names(), ["page_view"]);
    // The referrer is one of the tag's own data-link-domains.
    p = page({ url: `https://app.example.net/?skv=${theirs}`, referrer: "https://www.example.com/pricing/",
      attrs: { "data-link-domains": "example.com" } });
    assert.equal(p.last().v, theirs);
    assert.equal(p.loc.href, "https://app.example.net/");
    // Neither: the ID is not taken, the address is left alone.
    p = page({ url: `https://app.example.net/?skv=${theirs}`, referrer: "https://news.example.org/" });
    assert.notEqual(p.last().v, theirs);
    assert.equal(p.replaced.length, 0);
    // Not an ID: ignored.
    p = page({ url: "https://app.example.net/?skv=skv_short", attrs: { "data-accept-id": "true" } });
    assert.notEqual(p.last().v, "skv_short");
    assert.equal(p.replaced.length, 0);
    // Waiting for consent: nothing kept until consent, then the adopted ID.
    p = page({ url: `https://app.example.net/?skv=${theirs}`,
      attrs: { "data-accept-id": "true", "data-consent": "required" } });
    assert.equal(p.sent.length + kept(p), 0);
    assert.equal(p.loc.search, "");
    p.ctx.skald("consent", true);
    assert.equal(p.last().v, theirs);
    p.ctx.skald("consent", false);
    p.ctx.skald("consent", true);
    assert.notEqual(p.last().v, theirs);
    // Visitor IDs off: the address is cleaned, nothing is kept.
    p = page({ source: SOURCE.replace("IDS=1", "IDS=0"), url: `https://app.example.net/?skv=${theirs}`,
      attrs: { "data-accept-id": "true" } });
    assert.ok(!("v" in p.last()));
    assert.equal(kept(p), 0);
  },
  "Do Not Track and GPC: no ID, no beacon"() {
    for (const o of [{ dnt: true }, { gpc: true }]) {
      const frame = el("iframe", { src: "https://calendly.com/acme/demo" });
      const p = page({ ...o, embeds: [frame] });
      p.ctx.skald("track", "cta_click", { id: "x" });
      p.ctx.skald("consent", true);
      p.message("https://calendly.com", { event: "calendly.event_scheduled" });
      assert.equal(p.sent.length, 0);
      assert.equal(p.ctx.skald("id"), null);
      assert.equal(kept(p), 0);
      assert.equal(p.ctx.sessionStorage.m.size, 0);
      assert.equal(p.cookieWrites.length, 0);
      assert.equal(frame.attrs.src, "https://calendly.com/acme/demo");
    }
  },
  "consent required: nothing until consent, everything gone on withdrawal"() {
    const a = (href) => Object.assign(el("a"), { href });
    const p = page({ attrs: { "data-consent": "required", "data-share-subdomains": "true" },
      referrer: "https://www.google.com/" });
    p.doc("focusin", el("input", {}, el("form", { id: "contact" })));
    const link = a("https://calendly.com/acme/demo");
    p.doc("click", link);
    assert.equal(p.sent.length, 0);
    assert.equal(p.ctx.skald("id"), null);
    assert.equal(link.href, "https://calendly.com/acme/demo");
    assert.equal(kept(p) + p.ctx.sessionStorage.m.size + p.cookies.size, 0);
    p.ctx.skald("consent", true);
    assert.deepEqual(p.names(), ["page_view"]);
    const v = p.ctx.skald("id");
    assert.match(v, VID);
    assert.equal(p.cookies.get("skald_vid"), v);
    p.ctx.skald("consent", false);
    assert.equal(p.ctx.localStorage.getItem("skald.vid"), null);
    assert.equal(p.cookies.has("skald_vid"), false);
    p.ctx.skald("track", "cta_click");
    assert.equal(p.sent.length, 1);
  },
  "shared cookie on the registrable domain"() {
    for (const [url, site, want] of [
      ["https://www.example.com/", "", "domain=example.com"],
      ["https://app.example.com/", "", "domain=example.com"],
      ["https://www.example.co.uk/", "", "domain=example.co.uk"],
      ["https://shop.example.com.au/", "", "domain=example.com.au"],
      ["https://a.b.example.org/", "b.example.org", "domain=b.example.org"],
      ["https://www.example.com/", "other.example.org", "domain=example.com"],
    ]) {
      const attrs = { "data-share-subdomains": "true" };
      if (site) attrs["data-site"] = site;
      const p = page({ url, attrs });
      assert.ok(p.cookieWrites[0].includes(";" + want + ";"), url + " " + p.cookieWrites[0]);
      assert.ok(p.cookieWrites[0].includes("samesite=lax"));
    }
    const shared = "skv_" + "S".repeat(22);
    const p = page({ url: "https://app.example.com/", attrs: { "data-share-subdomains": "true" },
      cookies: { skald_vid: shared }, storage: { "skald.vid": "skv_" + "L".repeat(22) } });
    assert.equal(p.last().v, shared);
    assert.equal(p.ctx.localStorage.getItem("skald.vid"), shared);
  },
  "queued calls, the public API, the older call form"() {
    const p = page({ queue: [["track", "signup_submit", { id: "Hero Form" }]] });
    p.ctx.skald("cta_click", "pricing_top");
    p.ctx.skald("track", "Calendly Booked");
    assert.deepEqual(p.names(), ["page_view", "signup_submit", "cta_click", "calendly_booked"]);
    assert.equal(p.sent[1].body.id, "hero_form");
    assert.equal(p.sent[2].body.id, "pricing_top");
    assert.equal(p.ctx.skald("consent", true), undefined);
  },
  "other endpoint, and fetch keepalive when sendBeacon says no"() {
    const p = page({ noBeacon: true, attrs: { "data-endpoint": "/stats/beacon" } });
    assert.equal(p.sent.length, 0);
    assert.equal(p.fetched.length, 1);
    assert.equal(p.fetched[0].url, "/stats/beacon");
    assert.equal(p.fetched[0].init.keepalive, true);
    assert.equal(p.fetched[0].body.e, "page_view");
  },
  "loaded from Skald's own address: posts there, beside the script"() {
    const p = page({ src: "https://skald.example.net/traffic-js/skald.js" });
    assert.deepEqual(p.sent.map((s) => [s.url, s.type]),
      [["https://skald.example.net/traffic-beacon", "text/plain"]]);
    // the ID stays the page's own: its storage, no cookie unless shared subdomains
    assert.match(p.last().v, VID);
    assert.equal(p.ctx.localStorage.getItem("skald.vid"), p.last().v);
    assert.equal(p.cookieWrites.length, 0);
    const q = page({ src: "https://skald.example.net/traffic-js/skald.js",
      attrs: { "data-share-subdomains": "true" } });
    assert.ok(q.cookieWrites[0].includes("domain=example.com"), "the cookie is the page's domain");
    // fetch, when sendBeacon says no: same address, a simple text body, no credentials asked for
    const f = page({ src: "https://skald.example.net/traffic-js/skald.js", noBeacon: true });
    assert.equal(f.fetched[0].url, "https://skald.example.net/traffic-beacon");
    assert.equal(f.fetched[0].init.credentials, undefined);
    assert.equal(f.fetched[0].init.headers, undefined);
  },
  "loaded from the page's own address: the same relative /traffic-beacon as always"() {
    for (const src of ["/traffic-js/skald.js", "https://www.example.com/traffic-js/skald.js?v=2"]) {
      assert.equal(page({ src }).sent[0].url, "/traffic-beacon", src);
    }
    // a proxy under a folder keeps it
    assert.equal(page({ src: "/stats/traffic-js/skald.js" }).sent[0].url, "/stats/traffic-beacon");
    assert.equal(page({ src: "https://skald.example.net/eu/traffic-js/skald.js" }).sent[0].url,
      "https://skald.example.net/eu/traffic-beacon");
    // a copy served from somewhere else (not .../traffic-js/): the page's own, as before
    assert.equal(page({ src: "https://cdn.example.net/js/skald.min.js" }).sent[0].url, "/traffic-beacon");
  },
  "data-endpoint still wins over the script's address"() {
    const p = page({ src: "https://skald.example.net/traffic-js/skald.js",
      attrs: { "data-endpoint": "/stats/beacon" } });
    assert.equal(p.sent[0].url, "/stats/beacon");
    const q = page({ attrs: { "data-endpoint": "https://skald.example.net/traffic-beacon" } });
    assert.equal(q.sent[0].url, "https://skald.example.net/traffic-beacon");
  },
  "the tag twice on a page (first-party and Skald's): one page view, not two"() {
    const p = page({ src: "https://skald.example.net/traffic-js/skald.js" });
    vm.runInContext(SOURCE, p.ctx);
    assert.deepEqual(p.names(), ["page_view"]);
    p.ctx.history.pushState({}, "", "/features/");
    assert.deepEqual(p.names(), ["page_view", "page_view"]);
  },
  "served with visitor IDs off: no ID anywhere"() {
    const p = page({ source: SOURCE.replace("IDS=1", "IDS=0"),
      attrs: { "data-share-subdomains": "true" },
      embeds: [el("iframe", { src: "https://calendly.com/acme/demo" })] });
    p.doc("submit", typed({ id: "contact" }).form);
    assert.deepEqual(p.names(), ["page_view", "form_submit"]);
    assert.ok(p.sent.every((s) => !("v" in s.body)));
    assert.equal(kept(p) + p.cookies.size, 0);
    assert.equal(p.ctx.skald("id"), null);
  },
  // Sharing across subdomains switched on in Skald (beacon.share_subdomains),
  // the tag unchanged: the beacon's answer says so (X-Skald-Sh), kept a day.
  async "no flag: the first page view asks, then the cookie is set on .example.com"() {
    const p = page({ url: "https://www.example.com/", attrs: { "data-site": "example.com" },
      sh: null, answer: "1", src: "https://skald.example.net/traffic-js/skald.js" });
    assert.equal(p.sent.length, 0, "the asking page view goes by fetch, not sendBeacon");
    assert.equal(p.fetched.length, 1);
    const f = p.fetched[0];
    assert.equal(f.url, "https://skald.example.net/traffic-beacon");
    assert.deepEqual([f.init.method, f.init.keepalive, f.init.credentials, f.init.headers],
      ["POST", true, "omit", undefined]);
    assert.equal(typeof f.init.body, "string", "the same text/plain body: a CORS-simple request");
    assert.equal(f.body.e, "page_view");
    assert.equal(p.cookieWrites.length, 0, "no cookie before the answer");
    await tick();
    assert.equal(p.cookieWrites.length, 1);
    assert.ok(p.cookieWrites[0].includes(";domain=example.com;"), p.cookieWrites[0]);
    assert.equal(p.cookies.get("skald_vid"), f.body.v);
    const [on, at] = p.ctx.localStorage.getItem("skald.sh").split("|");
    assert.equal(on, "1");
    assert.ok(Math.abs(Date.now() - Number(at)) < 5000);
    // the next page view of the same page load: sendBeacon again, no second ask
    p.ctx.history.pushState({}, "", "/features/");
    assert.deepEqual([p.fetched.length, p.sent.length], [1, 1]);
  },
  async "a fresh flag decides at once: no ask; 1 shares, 0 does not"() {
    const shared = "skv_" + "S".repeat(22);
    const p = page({ url: "https://app.example.com/", sh: `1|${Date.now() - 3600e3}`,
      cookies: { skald_vid: shared } });
    assert.equal(p.fetched.length, 0);
    assert.equal(p.last().v, shared, "the sibling subdomain's ID");
    assert.ok(p.cookieWrites[0].includes(";domain=example.com;"));
    const q = page({ url: "https://app.example.com/", sh: `0|${Date.now()}`,
      cookies: { skald_vid: shared } });
    assert.equal(q.fetched.length, 0);
    assert.notEqual(q.last().v, shared);
    assert.equal(q.cookieWrites.length, 0);
  },
  async "a flag older than a day asks again, adopting a sibling's shared ID"() {
    const shared = "skv_" + "S".repeat(22);
    const p = page({ url: "https://app.example.com/", sh: `1|${Date.now() - 25 * 3600e3}`,
      cookies: { skald_vid: shared }, answer: "1" });
    assert.equal(p.fetched.length, 1);
    assert.equal(p.fetched[0].body.v, shared);
    await tick();
    assert.equal(p.ctx.localStorage.getItem("skald.sh")[0], "1");
    assert.equal(p.cookies.get("skald_vid"), shared);
    // a flag from the future (the clock was moved back) is not fresh either
    const q = page({ sh: `0|${Date.now() + 3 * 864e5}`, answer: "1" });
    assert.equal(q.fetched.length, 1);
  },
  async "switched off: the answer 0 stops sharing and clears the cookie it wrote"() {
    const shared = "skv_" + "S".repeat(22);
    const p = page({ url: "https://app.example.com/", sh: `1|${Date.now() - 25 * 3600e3}`,
      cookies: { skald_vid: shared }, answer: "0" });
    await tick();
    assert.equal(p.ctx.localStorage.getItem("skald.sh")[0], "0");
    assert.equal(p.cookies.has("skald_vid"), false);
    assert.ok(/max-age=0;domain=example.com;/.test(p.cookieWrites.at(-1)), p.cookieWrites.at(-1));
    // never shared: 0 writes nothing
    const q = page({ sh: null, answer: "0" });
    await tick();
    assert.equal(q.cookieWrites.length, 0);
    assert.equal(q.ctx.localStorage.getItem("skald.sh")[0], "0");
  },
  async "an older Skald (no answer header), a refusal or a blocked post"() {
    const old = page({ sh: null, answer: null });
    await tick();
    assert.equal(old.ctx.localStorage.getItem("skald.sh")[0], "0", "no header: not shared");
    assert.equal(old.cookieWrites.length, 0);
    const busy = page({ sh: null, answer: "1", status: 429 });
    await tick();
    assert.equal(busy.ctx.localStorage.getItem("skald.sh"), null, "asked again next load");
    assert.equal(busy.cookieWrites.length, 0);
    const blocked = page({ sh: null, fetchFails: true });
    await tick();
    assert.equal(blocked.ctx.localStorage.getItem("skald.sh"), null);
  },
  async "the attribute still wins: no ask"() {
    const p = page({ sh: null, answer: "0", attrs: { "data-share-subdomains": "true" } });
    assert.equal(p.fetched.length, 0);
    assert.equal(p.sent.length, 1);
    assert.ok(p.cookieWrites[0].includes("domain=example.com"));
    await tick();
    assert.equal(p.cookies.has("skald_vid"), true);
  },
  async "Do Not Track, GPC, waiting for consent, IDs off: no ask, no ID, no cookie"() {
    for (const opts of [{ dnt: true }, { gpc: true }]) {
      const p = page({ ...opts, sh: null, answer: "1" });
      await tick();
      assert.equal(p.fetched.length + p.sent.length + p.cookieWrites.length, 0);
      assert.equal(p.ctx.localStorage.m.size, 0);
    }
    const c = page({ sh: null, answer: "1", attrs: { "data-consent": "required" } });
    await tick();
    assert.equal(c.fetched.length + c.cookieWrites.length, 0);
    assert.equal(c.ctx.localStorage.getItem("skald.vid"), null);
    c.ctx.skald("consent", true);                     // consent given: now it asks
    assert.equal(c.fetched.length, 1);
    await tick();
    assert.equal(c.cookies.get("skald_vid"), c.ctx.skald("id"));
    const off = page({ source: SOURCE.replace("IDS=1", "IDS=0"), sh: null, answer: "1" });
    await tick();
    assert.deepEqual([off.fetched.length, off.sent.length, off.cookieWrites.length], [0, 1, 0]);
  },
};

// A submit event with the button that sent it (event.submitter), as a browser fires it.
function fireSubmit(p, form, submitter) {
  for (const fn of p.listeners.doc.submit || []) fn({ target: form, submitter });
}
function tick() { return new Promise((resolve) => setTimeout(resolve, 0)); }
// What the script kept in local storage, leaving out the day's flag the harness put there.
function kept(p) { return [...p.ctx.localStorage.m.keys()].filter((k) => k !== "skald.sh").length; }

let failed = 0;
for (const [name, fn] of Object.entries(tests)) {
  try {
    await fn();
    console.log("ok   " + name);
  } catch (err) {
    failed++;
    console.log("FAIL " + name + "\n" + (err && err.stack || err));
  }
}
console.log(failed ? `${failed} failed` : `all ${Object.keys(tests).length} passed`);
process.exit(failed ? 1 : 0);
