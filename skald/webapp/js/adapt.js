// The one place that knows the file layout written by the data layer.
// Everything after this works on the app's own shape:
//
//   model = { site, tz, today, anchor, firstDay, views: [{slug, name}],
//             canRefresh, refreshUrl, credit: {text, url} | null,
//             byDay: Map(day -> Day), live: Live | null, journeys: [Journey],
//             visitDays: {day: version} | absent, visitValues: {field: [value]}, won: {"day.seq": mark} }
//   journeys: today's visits from app.json, then each stored day's once fetched
//   (data.js needVisits, data/journeys/<day>.json, SKALD-99); an app.json without
//   visitDays (an older run, the demo) carries every visit itself.
//   Day   = { day, state: ok|partial|withheld|missing, partial: "data from 14:05",
//             hits: {people, answer_engines, search_engines, bots, ours},
//             readers, visits, views, cited, tiers: {training, asked},
//             search, probes, nf, err,
//             by: {country, device, browser, os, source, referrer, campaign, landing, hour} | null,
//             pages, ai_pages, cited_by, engines: {training, asked}, search_engines, bot_agents,
//             statuses: {group: {class: n}} | null, not_found, server_errors, speeds, slow_pages,
//             posts: {group: {total, pages}}, visit: {pages, seconds, exits, steps, flags} | null,
//             ours_by: {label: n} }
//   Live  = { state, day, generated_at, from, problems, figures: Day-shaped, events: [...] }
//   Journey = { start, day, country, device, browser, os, source, via, trail: [{path, page, at?}],
//               pages, seconds, exit, flags: [], seen?, in_app? (steps seen only in the browser) }

// Today's part (the live count and today's journeys) is app_today.json beside app.json
// (SKALD-100): asked for at the same time, and put back where app.json held it. app.json then
// changes only with the history, so the two-minute refresh gets a 304 for it. An older run
// has no app_today.json: its app.json holds both. Only a matching pair is put together (the
// same day; not older than a live count app.json holds itself): a pair caught between the
// two writes has no live count until the refresh, never another day's
// (dashboard_webapp.today_matches, the same rule).
export function todayMatches(raw, today) {
  if (!today || typeof today !== "object" || !("live" in today) || today.today !== raw.today) return false;
  const own = raw.live?.generated_at, next = today.live?.generated_at;
  return !own || (!!next && String(next) >= String(own));
}

export async function adapt(get) {
  const [raw, today] = await Promise.all([get("app.json"), get("app_today.json").catch(() => null)]);
  if (!raw) throw new Error("no figures have been written beside this page yet");
  if (todayMatches(raw, today)) {
    raw.live = today.live ?? null;
    raw.journeys = today.journeys || [];
  } else if (today && !("live" in raw)) {
    raw.live = null;            // a pair from two rounds: no live count until the next refresh
    raw.journeys = [];
  }
  const byDay = new Map((raw.days || []).map((d) => [d.day, d]));
  return { ...raw, byDay, journeys: raw.journeys || [] };
}
