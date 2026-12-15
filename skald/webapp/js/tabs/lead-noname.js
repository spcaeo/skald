// SKALD-108: why a lead the script tag counted has no name or email, and the way to send names.
// The tag never reads what people type (docs/help/tracking-script.md), and no access log holds a
// form's body, so a "beacon" row has none. The note links to the lead dialog (setup=lead), which
// starts on the way that fits the site (js/tabs/setup-hook.js, SKALD-106), or to the booking
// tools for a booking. Only for owners and admins: the only readers who see names at all.

import { h } from "../ui.js";

export const NO_NAME = "Not sent: the script tag never reads what people type.";

/* The drawer's note for lead `x`, or null. `names`: the reader may see names (owner, admin). */
export function noNameNote(x, names) {
  if (!names || !x || x.tool !== "beacon" || x.name || x.email) return null;
  const booking = x.action === "demo";
  return h("span", null, `${NO_NAME} `,
    booking ? "Your booking tool knows who booked: " : "Whatever saves your form can send each lead with its name: ",
    h("a", { href: booking ? "#settings/site/leads?setup=lead&way=calendly" : "#settings/site/leads?setup=lead" },
      booking ? "Connect your booking tool" : "Send names from your site's server"), ".");
}
