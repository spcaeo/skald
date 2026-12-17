// Who is looking, and what they may change. The helper says (GET <page>/me):
// an admin may change internal addresses and funnels; a viewer reads only, and
// sees those controls disabled with a reason. A server without /me (no helper, or
// before release 3) answers 404, and everyone there keeps today's controls.
// SKALD-40: /me is asked whether or not the site's funnels file exists yet (a new or
// just-restored site has none before its first build), or no save there carried the value.
//
// With accounts (access.mode: sessions) /me also gives the name, the org, the
// mode and the CSRF value every POST must carry; Settings then shows Team and
// Your account instead of Users. In basic mode nothing changes.

import { call, setCsrf, csrfHeaders } from "./tabs/ipmanager.js";
import { HIDDEN, ACCOUNT_TABS } from "./state.js";
import { DEMO } from "./demo.js";

export const ME = { user: null, role: null, name: null, org: null, mode: "basic", install_admin: false, totp_on: false, saas: false, plan: null, update: null, welcome: false, manages: false };
export const VIEWER = "Only an admin can change this. You are signed in as a viewer.";
export const isViewer = () => ME.role === "viewer";
export const sessions = () => ME.mode === "sessions";

// "Who am I", asked before the figures are in (SKALD-101: beside app.json, not after it).
export const askMe = () => call("me");

export async function loadMe(model, asked = null) {
  // The demo has no helper to ask: every settings page is in the menu, each saying it needs one.
  if (DEMO.on) {
    HIDDEN.clear();
    HIDDEN.add("settings/org/billing");
    return ME;
  }
  const r = await (asked || call("me"));
  if (r.ok && r.role) {
    ME.user = r.user || null; ME.role = r.role;
    ME.name = r.name || null; ME.org = r.org || null;
    ME.mode = r.mode === "sessions" ? "sessions" : "basic";
    ME.install_admin = !!r.install_admin; ME.totp_on = !!r.totp_on;
    ME.saas = !!r.saas; ME.plan = r.plan || null;          // saas: the plan and its banner
    ME.update = r.update || null;                          // a newer release (owners, admins)
    ME.welcome = !!r.welcome;                              // a new person's first load (welcome.js)
    ME.manages = !!r.manages;                              // owner or admin anywhere (Overview's Tokens)
    setCsrf(r.csrf);
  }
  HIDDEN.clear();
  if (!sessions()) ACCOUNT_TABS.forEach((k) => HIDDEN.add(k));
  if (!ME.saas || !["owner", "admin"].includes(ME.role)) HIDDEN.add("settings/org/billing");   // admins read it
  // What the reader's role cannot open stays out of the menu, the palette and the reports.
  // (Sign-in rules is a tab of People: <route>#<sub>, settings-menu.js tabKey.)
  if (ME.role !== "owner") HIDDEN.add("settings/org/people#security");
  if (isViewer()) ["settings/site/leads", "settings/org/audit"].forEach((k) => HIDDEN.add(k));
  // Overview's Tokens: for an owner or admin of any organisation, whatever this site's role.
  if (!ME.manages && !ME.install_admin) HIDDEN.add("settings/org/allsites#tokens");
  return ME;
}

// Disable every control under `root` for a viewer, saying why on hover and to a screen reader.
export function lockForViewer(root) {
  if (!isViewer() || !root) return root;
  root.querySelectorAll("button, input, select, textarea").forEach((el) => {
    el.disabled = true;
    el.title = VIEWER;
  });
  if (!root.querySelector(".viewer-note")) root.prepend(Object.assign(document.createElement("p"), { className: "note viewer-note", textContent: VIEWER }));
  return root;
}

// Sign out of this browser: the helper ends the session and clears the cookie.
export async function signOut() {
  try {
    await fetch("/traffic-auth/logout", { method: "POST", credentials: "same-origin", cache: "no-store", redirect: "manual", headers: csrfHeaders() });
  } catch { /* the sign-in page is the next stop either way */ }
  location.assign("/traffic-auth/login");
}
