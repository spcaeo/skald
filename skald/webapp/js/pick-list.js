// A searchable pick list (SKALD-78): one "More …" button that opens a panel with a search box
// and a list, in place of a wall of chips. Traffic's shared filter uses it for the countries
// outside the top few (tabs/tr-filter.js); any other long "More …" row can use it the same way.
//
// The pattern is ARIA's combobox with a listbox: the search box owns the list, the arrow keys
// move the active option (aria-activedescendant, so the focus stays in the box), Enter picks,
// Esc closes and gives the focus back to the button, Tab, Shift+Tab or a click elsewhere closes it. The
// panel lies over the page under its row (CSS .pl-panel, traffic.css): it never pushes the
// page down, and its list scrolls on its own.
//
//   const menu = pickList({ id, key, label, find, pick });
//   menu.update(groups, words)    the groups to list and the button's words; kept while open
//   menu.button, menu.panel       the button goes in the row, the panel beside the row
//
//   groups: [{ title, muted, items: [{ value, body: [nodes], label }] }]   label: what a
//           screen reader says for the option, for example "Germany: 11 visits".
//   find(value, q): 2 when q starts a word of the value's name or code, 1 when it is only
//           inside one, 0 otherwise. The list keeps the word starts when there are any, else
//           the insides, so "ger" finds Germany and not Algeria or Niger, and "erman" still
//           finds Germany. q comes trimmed, lower case, with accents folded.
//   pick(value): what a pick does; the panel is closed first.

import { h } from "./ui.js";

/* Lower case, accents folded, spaces folded: what a search compares. */
export const fold = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

/* The items of `groups` that match q, in their own order, each group kept apart (empty ones
   dropped). Word starts win: see find above. */
export function matching(groups, q, find) {
  const want = fold(q);
  if (!want) return groups.filter((g) => g.items.length);
  const scored = groups.map((g) => ({ ...g, items: g.items.map((it) => [find(it.value, want), it]).filter(([s]) => s > 0) }));
  const best = Math.max(0, ...scored.flatMap((g) => g.items.map(([s]) => s)));
  return scored.map((g) => ({ ...g, items: g.items.filter(([s]) => s === best).map(([, it]) => it) })).filter((g) => g.items.length);
}

export function pickList({ id, key, label, find, pick, placeholder = "Search by name or code" }) {
  let groups = [], at = 0, shown = [];
  const button = h("button", { type: "button", class: "vq-c tf-more pl-btn", "aria-haspopup": "dialog", "aria-expanded": "false",
    "aria-controls": `${id}-panel`, "data-f": key });
  const input = h("input", { type: "search", class: "pl-in", role: "combobox", "aria-expanded": "true", "aria-controls": `${id}-list`,
    "aria-autocomplete": "list", "aria-label": label, autocomplete: "off", spellcheck: "false", placeholder });
  // tabindex -1: a scrolling box is a Tab stop in Chrome and Firefox; the keys work in the search box.
  const list = h("div", { class: "pl-list", id: `${id}-list`, role: "listbox", "aria-label": label, tabindex: "-1" });
  const status = h("p", { class: "pl-status", role: "status" });
  const panel = h("div", { class: "pl-panel", id: `${id}-panel`, role: "dialog", "aria-label": label }, input, list, status);
  panel.hidden = true;
  input.value = "";

  const isOpen = () => !panel.hidden;
  const draw = () => {
    const got = matching(groups, input.value, find);
    shown = got.flatMap((g) => g.items);
    at = Math.min(at, Math.max(0, shown.length - 1));
    let i = 0;
    list.replaceChildren(...got.map((g, gi) => {
      const head = `${id}-g${gi}`;
      return h("div", { role: "group", class: `pl-grp${g.muted ? " pl-muted" : ""}`, "aria-labelledby": head },
        h("div", { class: "pl-grp-t", id: head, role: "presentation" }, g.title),
        g.items.map((it) => {
          const n = i++;
          return h("div", { role: "option", id: `${id}-o${n}`, class: "pl-opt", "aria-selected": String(n === at), "aria-label": it.label, "data-v": it.value,
            onclick: () => choose(n) }, it.body);
        }));
    }));
    if (!shown.length) list.append(h("p", { class: "pl-empty" }, `Nothing matches "${input.value.trim()}".`));
    const all = groups.reduce((t, g) => t + g.items.length, 0);
    status.textContent = input.value.trim() ? `${shown.length} of ${all} shown` : `${all} in all`;
    if (shown.length) input.setAttribute("aria-activedescendant", `${id}-o${at}`);
    else input.removeAttribute("aria-activedescendant");
    near();
  };
  // The active option in sight inside the list, never by scrolling the page.
  const near = () => {
    const el = list.querySelector(`[id="${id}-o${at}"]`);
    if (!el || !Number.isFinite(el.offsetTop) || !list.clientHeight) return;
    const head = el.parentNode?.querySelector?.(".pl-grp-t")?.offsetHeight || 0;   // sticky: it covers the top
    if (el.offsetTop - head < list.scrollTop) list.scrollTop = Math.max(0, el.offsetTop - head);
    else if (el.offsetTop + el.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = el.offsetTop + el.offsetHeight - list.clientHeight;
  };
  const move = (to) => {
    if (!shown.length) return;
    const was = list.querySelector(`[id="${id}-o${at}"]`);
    at = (to + shown.length) % shown.length;
    was?.setAttribute("aria-selected", "false");
    list.querySelector(`[id="${id}-o${at}"]`)?.setAttribute("aria-selected", "true");
    input.setAttribute("aria-activedescendant", `${id}-o${at}`);
    near();
  };
  // Under the button where it fits; CSS (--pl-x) uses it on a wide screen, a phone's panel is full width.
  const place = () => {
    const box = panel.offsetParent, w = panel.offsetWidth;
    if (!box || !Number.isFinite(button.offsetLeft) || !w) return;
    panel.style.setProperty("--pl-x", `${Math.max(0, Math.min(button.offsetLeft, box.clientWidth - w))}px`);
  };
  const open = () => {
    panel.hidden = false;
    place();
    button.setAttribute("aria-expanded", "true");
    input.value = "";
    at = 0;
    draw();
    input.focus({ preventScroll: true });
  };
  const close = (back) => {
    if (!isOpen()) return;
    panel.hidden = true;
    button.setAttribute("aria-expanded", "false");
    if (back) button.focus({ preventScroll: true });
  };
  function choose(n) {
    const it = shown[n];
    if (!it) return;
    close(false);
    pick(it.value);
  }

  // While open, a press on the button keeps the focus in the search box: Safari and Firefox do
  // not focus a pressed button, so the focus leaving would close the panel and the click open it.
  button.addEventListener("mousedown", (e) => { if (isOpen()) e.preventDefault(); });
  button.addEventListener("click", () => (isOpen() ? close(true) : open()));
  button.addEventListener("keydown", (e) => { if (e.key === "ArrowDown" && !isOpen()) { e.preventDefault(); open(); } });
  input.addEventListener("input", () => { at = 0; draw(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); move(at + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move(at - 1); }
    else if (e.key === "PageDown") { e.preventDefault(); move(Math.min(shown.length - 1, at + 8)); }
    else if (e.key === "PageUp") { e.preventDefault(); move(Math.max(0, at - 8)); }
    else if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); choose(at); }
    else if (e.key === "Tab") close(false);        // Tab and Shift+Tab leave it closed; the focus moves on as usual
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(true); }
  });
  // A press inside the panel keeps the focus in the search box (an option is not focusable);
  // the focus leaving the panel for anything but its own button closes it.
  panel.addEventListener("mousedown", (e) => { if (e.target !== input) e.preventDefault(); });
  panel.addEventListener("focusout", (e) => {
    const to = e.relatedTarget;
    if (to && (panel.contains(to) || to === button)) return;
    close(false);
  });

  return {
    button, panel,
    get open() { return isOpen(); },
    update(next, words) {
      groups = next;
      button.replaceChildren(h("span", null, words), h("span", { class: "pl-caret", "aria-hidden": "true" }, "▾"));
      if (!isOpen()) return;
      // Counts arriving while it is open re-sort the list: the same country stays the active one.
      const was = shown[at]?.value;
      draw();
      const now = shown.findIndex((it) => it.value === was);
      if (now >= 0 && now !== at) move(now);
    },
  };
}
