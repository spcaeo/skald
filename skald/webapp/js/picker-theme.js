// The All sites page (/traffic/, skald/site_picker.py): the theme, shared with the
// dashboard (its menu and its foot button: System, Light, Dark; localStorage "ti-theme").
// A plain script in <head>, so the page never shows the other theme first; with storage
// blocked, the system's theme. The header's theme button (hidden until this script shows
// it) steps System -> Light -> Dark with the dashboard's icons, as its foot button does.
(() => {
  const ORDER = ["system", "light", "dark"];
  const NAMES = { system: "System", light: "Light", dark: "Dark" };
  const ICON = {
    light: '<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><circle cx="8" cy="8" r="3"/><path d="M8 1.5v1.6M8 12.9v1.6M1.5 8h1.6M12.9 8h1.6M3.4 3.4l1.1 1.1M11.5 11.5l1.1 1.1M3.4 12.6l1.1-1.1M11.5 4.5l1.1-1.1"/></svg>',
    dark: '<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"><path d="M13.5 9.6A5.6 5.6 0 0 1 6.4 2.5a5.6 5.6 0 1 0 7.1 7.1z"/></svg>',
    system: '<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="8" cy="8" r="5.6"/><path d="M8 2.4v11.2A5.6 5.6 0 0 0 8 2.4z" fill="currentColor"/></svg>',
  };
  let now = "system";
  try { now = localStorage.getItem("ti-theme") || "system"; } catch { /* storage blocked */ }
  if (!ORDER.includes(now)) now = "system";
  function apply(t, keep) {
    now = t;
    if (t === "system") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", t);
    if (keep) try { localStorage.setItem("ti-theme", t); } catch { /* storage blocked */ }
    const btn = document.getElementById("pk-theme");
    if (!btn) return;
    btn.innerHTML = ICON[t];
    btn.title = `Theme: ${NAMES[t]}. Click to change.`;
    btn.setAttribute("aria-label", `Theme: ${NAMES[t]}. Change theme`);
  }
  apply(now, false);
  document.addEventListener("DOMContentLoaded", () => {
    const btn = document.getElementById("pk-theme");
    if (!btn) return;
    apply(now, false);
    btn.hidden = false;
    btn.addEventListener("click", () => apply(ORDER[(ORDER.indexOf(now) + 1) % ORDER.length], true));
    // The address menu (a <details>) closes on Escape and on a click outside it.
    const menu = document.querySelector(".pk-menu");
    if (menu) {
      document.addEventListener("keydown", (e) => { if (e.key === "Escape" && menu.open) { menu.open = false; menu.querySelector("summary")?.focus(); } });
      document.addEventListener("click", (e) => { if (menu.open && !menu.contains(e.target)) menu.open = false; });
    }
  });
  // A theme picked in another tab (the dashboard's) follows here at once.
  addEventListener("storage", (e) => { if (e.key === "ti-theme") apply(ORDER.includes(e.newValue) ? e.newValue : "system", false); });
})();
