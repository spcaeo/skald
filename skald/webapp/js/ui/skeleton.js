// A page's outline while its answer loads (SKALD-109): the loading words, then grey bars where
// the panels will be, so a slow page shows its shape instead of one line of text. The caller
// replaces it with the answer, exactly as it replaced the old "Loading…" line.
//
//   skeleton("Loading your tools…", { rows: 4 })  -> <div class="ui-skel" role="status">

import { h } from "../ui.js";

export function skeleton(words, { rows = 3, className = "" } = {}) {
  const bars = Array.from({ length: Math.max(1, rows) }, (_, i) => h("span", { class: `ui-skel-bar${i === 0 ? " wide" : ""}`, "aria-hidden": "true" }));
  return h("div", { class: `ui-skel${className ? ` ${className}` : ""}`, role: "status", "aria-live": "polite", "aria-busy": "true" },
    h("p", { class: "empty ui-skel-w" }, words), ...bars);
}
