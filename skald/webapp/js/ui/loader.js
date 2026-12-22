// The one loading mark (SKALD-117): a ring turning around Skald's quill.
// It takes the place of the old "Loading…" lines. The words stay for screen readers, in a
// hidden span, so a test or a reader still finds "Loading the figures"; with Reduce motion
// the mark stands still (css/ui.css .ui-f).
//
//   waitBox("Loading the leads…")        -> the mark, centred, the words read aloud only.
//                                           For a place that waits for its answer.
//   waitLine("Saving…")                  -> a small mark and the words, both shown.
//                                           For a longer step that says what it does.
//   waitWords("Sending…")                -> the same two pieces, to put in an element
//                                           that already exists (`said.replaceChildren(...)`).
//   waitMark("Counting the rows…")       -> a small mark, the words read aloud only, for a
//                                           spot inside a sentence.
//   busyButton(btn, true|false)          -> a button at work: its label stays, a small mark
//                                           goes in front of it, disabled and aria-busy.
// The same mark is drawn by hand in index.html (#boot) and in the sign-in pages.

import { h } from "../ui.js";

const QUILL = '<svg class="ui-f-q" viewBox="3 3 26 28" aria-hidden="true" focusable="false"><g>'
  + '<path d="M9.5 6.5 13.5 4.5v21l-4 2z"/><path d="M12 21C13.5 15 18.5 8.5 26 4.5c-1.5 7-6.5 13.5-12.5 17.5z"/>'
  + '<path d="M11.4 19.6l3 2.8L5 29z"/></g></svg>';

// The mark alone: "lg" (40 px, a page, card or drawer) or "sm" (14 px, a button or a line).
export function spinF(size = "lg") {
  return h("span", { class: `ui-f ${size === "sm" ? "sm" : "lg"}`, "aria-hidden": "true", html: `<span class="ui-f-ring"></span>${QUILL}` });
}

export function waitBox(words, { className = "", note = null } = {}) {
  return h("div", { class: `ui-wait${className ? ` ${className}` : ""}`, role: "status", "aria-live": "polite", "aria-busy": "true" },
    spinF("lg"), h("span", { class: "vh" }, words), note ? h("p", { class: "ui-wait-note" }, note) : null);
}

export const waitWords = (words) => [spinF("sm"), h("span", { class: "ui-wait-w" }, words)];

export function waitLine(words, { tag = "p", className = "" } = {}) {
  return h(tag, { class: `ui-wait-line${className ? ` ${className}` : ""}`, role: "status", "aria-live": "polite" }, ...waitWords(words));
}

export const waitMark = (words) => [spinF("sm"), h("span", { class: "vh" }, words)];

export function busyButton(btn, on) {
  if (!btn) return;
  btn.querySelector(":scope > .ui-f")?.remove();
  if (on) { btn.prepend(spinF("sm")); btn.setAttribute("aria-busy", "true"); }
  else btn.removeAttribute("aria-busy");
  btn.disabled = !!on;
}
