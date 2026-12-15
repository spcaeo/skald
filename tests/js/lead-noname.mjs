// SKALD-108: a lead the script tag counted has no name or email (the tag never reads what people
// type, and no access log holds a form's body). Its drawer says so and links to the way to send
// names: the lead dialog (setup=lead), which starts on the way that fits the site (SKALD-106),
// or the booking tools for a booking. Owners and admins only; a lead with a name gets nothing.
//
//   node tests/js/lead-noname.mjs
import assert from "node:assert/strict";
import { install } from "./dom-lite.mjs";

install();
const JS = new URL("../../skald/webapp/js/", import.meta.url);
const { noNameNote, NO_NAME } = await import(new URL("tabs/lead-noname.js", JS));

let note = noNameNote({ tool: "beacon", action: "contact" }, true);
assert.ok(note, "a tag-made lead with no name: a note");
assert.ok(note.textContent.startsWith("Not sent: the script tag never reads what people type."), note.textContent);
let a = note.querySelector("a");
assert.equal(a.getAttribute("href"), "#settings/site/leads?setup=lead");
assert.equal(a.textContent, "Send names from your site's server");
note = noNameNote({ tool: "beacon", action: "demo" }, true);
a = note.querySelector("a");
assert.equal(a.getAttribute("href"), "#settings/site/leads?setup=lead&way=calendly");
assert.equal(a.textContent, "Connect your booking tool");
assert.equal(noNameNote({ tool: "beacon", action: "contact", name: "Ana" }, true), null, "a name: nothing to say");
assert.equal(noNameNote({ tool: "lead", action: "contact" }, true), null, "a server lead without a name is not the tag's");
assert.equal(noNameNote({ tool: "beacon", action: "contact" }, false), null, "a viewer never sees names: nothing to explain");
assert.ok(NO_NAME.includes("script tag"));
console.log("lead-noname: all passed");
