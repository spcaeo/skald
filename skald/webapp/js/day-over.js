// SKALD-80: the site's day is over, and its files still describe it.
//
// The files are written by each live count (app.json `today` is the site's day at that
// count). After the site's midnight they still hold yesterday until this site's first
// count of the new day, a few minutes later. Until then yesterday is never called
// "Today": the pages say "No count yet for today (1 Dec); yesterday's last count was at
// 23:56", and a period ending on that day is no longer "today, so far".
//
// Only for a site whose files carry a live count of that day: a site with no live count (paused,
// or an install drawn only by the morning run) has nothing coming within minutes. Never on the
// demo: its figures stay on the day it was built. GRACE: a reader's clock a few minutes fast
// must not end the site's day before its midnight.
import { siteDay, time as tzTime } from "./tz.js";

export const GRACE_MS = 5 * 60000;

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const dm = (iso) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;

/* null while the files are today's; else {was, today, last}: the files' day, the site's
   day now, and that day's last live count (its generated_at). */
export function dayOver(m, now = Date.now()) {
  const L = m?.live;
  if (!m?.today || m.demo || !L || L.day !== m.today || !L.generated_at) return null;
  if (!(siteDay(now - GRACE_MS) > m.today)) return null;
  return { was: m.today, today: siteDay(now), last: L.generated_at };
}

// The site's today: the files' one, or the new day once theirs is over.
export const todayOf = (m, now = Date.now()) => dayOver(m, now)?.today || m?.today || "";

/* "No count yet for today (1 Dec); yesterday's last count was at 23:56 EST". */
export function overWords(d) {
  return `No count yet for today (${dm(d.today)}); ${d.was < prior(d.today) ? dm(d.was) : "yesterday"}'s last count was at ${tzTime(d.last)}`;
}

function prior(iso) {
  const t = Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) - 86400000;
  return new Date(t).toISOString().slice(0, 10);
}
