// The All sites page (/traffic/, skald/site_picker.py; SKALD-110 Part B): its tabs
// Sites (the page as the server drew it), Countries, Tokens & assistants and Set-up. The
// three last are Settings › Organisation › Overview's own (js/tabs/allsites.js), read
// through the first site the page lists (`data-page`): the routes live under a site's
// page, orgs/allsites/..., so nginx needs no new line.
//
// The address: #sub=tokens|setup|countries and the tab's own keys (ovf, ovk, ovs, ovr),
// the very keys Settings' page uses (docs/ROUTES.md). No sub, or the Sites tab's own
// #sources-<range>: the Sites tab.

import { view } from "./tabs/allsites.js";
import { siteSlug } from "./tabs/allsites-data.js";

const root = document.getElementById("ovw-root");
const sites = document.getElementById("pk-sites");
const strip = document.querySelectorAll("[data-ovw-tab]");
const PAGE = root ? root.dataset.page || "" : "";
const KEYS = ["sub", "ovf", "ovk", "ovs", "ovr"];
const PARTS = new Set([...strip].map((a) => a.dataset.ovwTab).filter((k) => k !== "sites"));
let csrf = "";

function read() {
  const raw = location.hash.slice(1);
  if (!raw.startsWith("sub=")) return { sub: "" };
  const p = new URLSearchParams(raw);
  return Object.fromEntries(KEYS.map((k) => [k, p.get(k) || ""]));
}
function write(st) {
  const p = new URLSearchParams();
  for (const k of KEYS) if (st[k]) p.set(k, st[k]);
  location.hash = p.toString();
}

async function send(path, body) {
  const headers = csrf ? { "X-Skald-CSRF": csrf } : {};
  const init = body ? { method: "POST", credentials: "same-origin", cache: "no-store", headers: { ...headers, "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : { credentials: "same-origin", cache: "no-store", headers };
  try {
    const res = await fetch(PAGE + path, init);
    const got = await res.json().catch(() => null);
    return got && typeof got === "object" ? got : { ok: false, error: `The server answered ${res.status}.` };
  } catch {
    return { ok: false, error: "Skald could not be reached. Check the connection and try again." };
  }
}
async function call(path, body) {
  if (body && !csrf) {
    const me = await send("me");
    csrf = typeof me.csrf === "string" ? me.csrf : "";
  }
  return send(path, body);
}

function draw() {
  if (!root || !sites) return;
  const st = read();
  const sub = PARTS.has(st.sub) ? st.sub : "";
  for (const a of strip) {
    if ((a.dataset.ovwTab === "sites" && !sub) || a.dataset.ovwTab === sub) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  sites.hidden = !!sub;
  root.hidden = !sub;
  if (!sub) { root.replaceChildren(); return; }
  root.replaceChildren(view(sub, {
    call, st,
    set: (patch) => write({ ...st, ...patch, sub }),
    siteHref: (site, route) => `${siteSlug(site)}/#${route}`,
  }));
}

addEventListener("hashchange", draw);
draw();
