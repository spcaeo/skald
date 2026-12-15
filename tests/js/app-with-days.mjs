// A built page's app.json as the page holds it once every stored day is fetched (SKALD-99):
// today's visits from app.json, then each day's from data/journeys/<day>.json, newest first.
// For the checks that read a demo's app.json from disk (flow.mjs, visitorfigs.mjs).
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";

export function readApp(file) {
  const app = JSON.parse(readFileSync(file, "utf8"));
  // Today's part beside it (SKALD-100): the live count and today's visits.
  try {
    const today = JSON.parse(readFileSync(join(dirname(file), "app_today.json"), "utf8"));
    if ("live" in today) { app.live = today.live; app.journeys = today.journeys || []; }
  } catch { /* an older run: app.json holds both */ }
  if (!app.visitDays) return app;
  const stored = Object.keys(app.visitDays).sort().reverse().flatMap((day) =>
    JSON.parse(readFileSync(join(dirname(file), "journeys", `${day}.json`), "utf8")).journeys);
  for (const j of stored) {
    const w = app.won?.[`${j.day}.${j.seq}`];
    if (w) j.won = w;
  }
  return { ...app, journeys: [...(app.journeys || []), ...stored] };
}
