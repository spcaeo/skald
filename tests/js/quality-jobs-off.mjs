// SKALD-79: Site › Data quality's scheduled jobs without false alarms. An optional job the
// config does not ask for (quality.json runs.<job>.set_up false: PageSpeed, the heartbeat)
// reads "off: not set up" in grey, with how to turn it on, and is not counted in the verdict's
// "late, failed or never ran"; one that is set up and never ran keeps "never ran". A daily
// job whose measured gap is a day and a few seconds still reads "daily".
//
//   node tests/js/quality-jobs-off.mjs        (tests/test_quality_jobs_off.py runs it)
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
const JS = new URL("../../skald/webapp/js/", import.meta.url);
const Q = await import(new URL("tabs/quality.js", JS));

const now = Date.parse("2026-12-01T12:00:00Z");
const ago = (min) => new Date(now - min * 60000).toISOString();

// Off, whatever its times say; never ran only when set up.
assert.equal(Q.jobState({ set_up: false, last_ok: null, last_fail: null }, now), "off");
assert.equal(Q.jobState({ set_up: false, last_ok: ago(9000), expected_every_min: 1440 }, now), "off", "turned off since: not late");
assert.equal(Q.jobState({ set_up: true, last_ok: null, last_fail: null }, now), "never");
assert.equal(Q.jobState({ last_ok: null }, now), "never", "an older file without set_up");
assert.equal(Q.jobState({ set_up: true, last_ok: ago(10), expected_every_min: 1440 }, now), "ok");

// The live sites on 1 Dec: everything on time, PageSpeed and the heartbeat not set up.
const site = {
  live: { set_up: true, last_ok: ago(3), expected_every_min: 12 },
  "run-daily": { set_up: true, last_ok: ago(300), expected_every_min: 1440 },
  backup: { set_up: true, last_ok: ago(500), expected_every_min: 1440 },
  pagespeed: { set_up: false, last_ok: null, last_fail: null, expected_every_min: 1440 },
  heartbeat: { set_up: false, last_ok: null, last_fail: null, expected_every_min: 5 },
};
assert.equal(Q.jobsBad(site, now), 0, "a site with nothing failing has no warning");
assert.equal(Q.jobsBad({ ...site, "run-daily": { set_up: true, last_ok: ago(3000), last_fail: ago(10), expected_every_min: 1440 } }, now), 1, "a failed daily run still counts");
assert.equal(Q.jobsBad({ ...site, heartbeat: { set_up: true, last_ok: null } }, now), 1, "a heartbeat set up and never seen counts");

// How often: a day (and a few seconds) reads daily; a short measured round keeps its minutes.
assert.equal(Q.runsWords({ expected_every_min: 1440, measured_every_min: null }), "daily");
assert.equal(Q.runsWords({ expected_every_min: 1440.4, measured_every_min: 1440.4 }), "daily");
assert.equal(Q.runsWords({ expected_every_min: 1440, measured_every_min: 1250 }), "daily");
assert.equal(Q.runsWords({ expected_every_min: 12, measured_every_min: 12 }).textContent, "every 12 minutes (measured)");
assert.equal(Q.runsWords({ expected_every_min: 360, measured_every_min: 360 }), "every 6 h");

// Under the table: each off job and how to turn it on; nothing when none is off.
const rows = Object.entries(site).map(([job, j]) => ({ job, ...j, state: Q.jobState(j, now) }));
const note = Q.offNote(rows).textContent;
assert.match(note, /^Off: not set up on this site, so not counted as a problem\. To turn them on:/);
assert.match(note, /pagespeed\.enabled/);
assert.match(note, /ours\.user_agents with the label heartbeat/);
assert.equal(Q.offNote(rows.filter((r) => r.state !== "off")), null);
assert.match(Q.offNote(rows.filter((r) => r.job !== "heartbeat")).textContent, /To turn it on:/);

console.log("quality-jobs-off: all passed");
process.exit(0);
