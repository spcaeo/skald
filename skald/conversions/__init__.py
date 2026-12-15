"""Conversions: what visitors did that counts (a booking, a form, a payment),
pushed to Skald by the site's own server and by the tools it uses.

    hooks.py        the public receiver, POST /traffic-hooks/<site>/<tool>
    adapters/       one module per tool: its signature check and its mapping
    store.py        conversions.sqlite: conversions, journeys, identities, deliveries
    spool.py        the append-only record of every verified hook body
    normalise.py    a tool's record made into a stored row (country, device, source)
    geo.py          country from an address, read from the install's DB-IP file
    secrets_store.py  where each hook's secret lives

Anonymous by default: no name, email, address or user agent is stored, unless
a site turns on `conversions.identity: full` (then name and email only).

This file holds the name lists the main code and the second count
(audit_conversions.py) share. Nothing else is shared between the two.
"""
from __future__ import annotations

import re

# What happened to an action, in the order a report lists them. "won" and
# "lost" are a lead's outcome, set later by the team (the lead DB, a CRM).
# "refunded" (2.32): money given back on a sale (the same external ref); never
# a lead or a finish.
STAGES = ("started", "completed", "cancelled", "rescheduled", "no_show", "paid", "won",
          "lost", "refunded")
REFUNDED = "refunded"
# A started action counts as finished (not abandoned) by one of these.
FINISHED = ("completed", "paid")
# Stages that are a later outcome of a finished action, never a finish themselves.
OUTCOMES = ("won", "lost")
# Leads everywhere (2.5.0): the actions that are a lead once finished - a
# form sent or a demo booked - shown as "Leads" on Overview, Live, Sources,
# Pages, Locations, Insights and Compare; DEMO_ACTIONS are also shown on
# their own, as demos booked. Payments, deals and clicks are not leads.
LEAD_ACTIONS = ("contact", "signup", "waitlist", "trial", "demo")
DEMO_ACTIONS = ("demo",)

# The tools a hook may name: /traffic-hooks/<site>/<tool>.
TOOLS = ("lead", "json", "calendly", "calcom", "neetocal", "stripe", "typeform", "hubspot")
# Tools whose body is Skald's own lead shape (adapters/lead.py).
LEAD_SHAPED = ("lead", "json")
# The site's own lead database (conversions/from_leads.py): not a hook.
LEADS_TOOL = "site"
# A lead's type -> (action, stage). A type not listed is its own action
# (aliased, when it is a token), completed.
LEAD_TYPES = {"demo_booked": ("demo", "completed"), "demo_opened": ("demo", "started"),
              "contact": ("contact", "completed"), "signup": ("signup", "completed"),
              "waitlist": ("waitlist", "completed")}
# A lead status that adds a row of that stage to a completed lead (same at).
LEAD_OUTCOMES = ("won", "lost")
# Statuses that are not leads: no row at all.
LEAD_EXCLUDED = ("spam", "duplicate")

# conversions.json's labels for what a row did not record, and its buckets.
UNKNOWN = "Unknown"
NO_LABEL = "(no label)"          # revenue by label (2.32): a sale sent without one
VISIT_BUCKETS = ("0", "1", "2", "3-5", "6-10", "11+", "unknown")
CONVERT_BUCKETS = ("<1h", "<1d", "1-7d", "8-30d", "31-90d", ">90d", "unknown", "clock_error")
# A rate is shown only over at least this many starts (or browsers).
MIN_RATE = 10

# One name per action, whatever tool reports it: a booked call is "demo"
# (Calendly, Cal.com, NeetoCal, HubSpot meetings, the page's booking events), a
# payment "paid" (Stripe), a form "contact" or "signup". A name a site's
# own server or an older version used is read as the one here.
ALIASES = {"booking": "demo", "meeting": "demo", "demo_booked": "demo", "call_booked": "demo",
           "checkout": "paid", "payment": "paid", "form": "contact", "contact_form": "contact",
           "sign_up": "signup"}

# (tool, event) -> (action, stage). An event not listed is taken (the tool
# sent it, it was verified) and ignored.
EVENTS = {
    "calendly": {"invitee.created": ("demo", "completed"),
                 "invitee.canceled": ("demo", "cancelled"),
                 "invitee.canceled+rescheduled": ("demo", "rescheduled"),
                 "invitee_no_show.created": ("demo", "no_show")},
    "calcom": {"BOOKING_CREATED": ("demo", "completed"),
               "BOOKING_CANCELLED": ("demo", "cancelled"),
               "BOOKING_RESCHEDULED": ("demo", "rescheduled")},
    # NeetoCal (SKALD-54): the body's `method`, and for a create or an update
    # what its fields say (adapters/neetocal.kind). A booking that waits for
    # the host's approval is a demo started. Any other update (notes, host,
    # place) is not a step.
    "neetocal": {"create": ("demo", "completed"),
                 "create+awaiting_approval": ("demo", "started"),
                 "update+rescheduled": ("demo", "rescheduled"),
                 "update+no_show": ("demo", "no_show"),
                 "update+cancelled": ("demo", "cancelled"),
                 "cancel": ("demo", "cancelled"),
                 "reject": ("demo", "cancelled")},
    # A checkout finished but not yet paid (a bank debit) is a payment started.
    # 2.32: a subscription's renewal invoice paid, and a charge refunded (the
    # sale's row, found by its payment intent).
    "stripe": {"checkout.session.completed": ("paid", "paid"),
               "checkout.session.completed+unpaid": ("paid", "started"),
               "checkout.session.async_payment_succeeded": ("paid", "paid"),
               "invoice.paid+subscription_cycle": ("paid", "paid"),
               "charge.refunded": ("paid", "refunded")},
    "typeform": {"form_response": ("contact", "completed")},
    # "object.creation+0-47": a meeting booked (HubSpot's object type 0-47).
    # A workflow's webhook is "contact" unless its property skald_action
    # names another action.
    "hubspot": {"contact.creation": ("contact", "completed"),
                "object.creation+0-47": ("demo", "completed"),
                "deal.propertyChange+closedwon": ("deal", "won"),
                "workflow": ("contact", "completed")},
}
HUBSPOT_MEETING = "0-47"

# Beacon events (beacon.py) that are conversions, when visitor IDs are on:
# event -> (action, stage). Opening or starting is "started", sending or
# booking "completed". A tel:, mailto: or button click is the whole action
# as far as the page can see, so it is "completed" (never abandoned).
# page_view goes to journeys, not here. Kept only with a visitor ID.
BEACON_TOOL = "beacon"
BEACON_ACTIONS = {
    "form_start": ("contact", "started"), "form_submit": ("contact", "completed"),
    "contact_submit": ("contact", "completed"),
    "signup_start": ("signup", "started"), "signup_submit": ("signup", "completed"),
    "waitlist_submit": ("waitlist", "completed"),
    "calendly_open": ("demo", "started"), "calendly_time_selected": ("demo", "started"),
    "calendly_booked": ("demo", "completed"), "cal_open": ("demo", "started"),
    "cal_booked": ("demo", "completed"), "hubspot_meeting_booked": ("demo", "completed"),
    "neetocal_open": ("demo", "started"), "neetocal_time_selected": ("demo", "started"),
    "neetocal_booked": ("demo", "completed"),
    "book_demo_open": ("demo", "started"), "demo_booked": ("demo", "completed"),
    "tel_click": ("call", "completed"), "mailto_click": ("email", "completed"),
    "cta_click": ("cta", "completed"),
}
# One beacon conversion per (visitor ID, action, stage) within this many
# seconds of the last one kept: a second form focus or a reload is not a
# second start.
BEACON_REPEAT_SECONDS = 30 * 60
# One lead, two roads (SKALD-95): a script-tag finish (tool BEACON_TOOL) is the
# same lead as a finish another tool sent for the same visitor ID and action no
# more than this many seconds before or after it (the site's server, a
# booking tool's webhook). The other tool's row is the lead, with the name and
# email; the tag's row is one of its steps, listed and never counted
# (store.repeat_finishes; second count audit_conversions_figures.once). On
# one client site the two were 0-2 s apart; 2 minutes leaves room for a slow
# server or a webhook retry.
PAIR_SECONDS = 2 * 60
# Not a lead (SKALD-97, conversions/not_leads.py): finished rows of a lead action that
# stay stored and listed on Leads & sales › Leads, never counted, by kind:
#   MARKETING  the row's label is one the site lists in `conversions.marketing_labels`
#              (MARKETING_SETTING: a guide download, a newsletter sign-up);
#   TAG_ONLY   a script-tag finish (BEACON_TOOL) no other tool confirmed (not paired)
#              while another tool sent a finish of the same action in the TAG_ONLY_DAYS
#              before it (or at the same second): the site's own server reports its
#              forms, so a form only the page saw is not confirmed. A site whose server
#              sends nothing still counts every tag finish.
# The Leads list also holds DROPPED rows: a script-tag start of a lead action with no
# finish of a lead action, from any tool, by the same visitor ID within
# DROP_OFF_SECONDS after it (from the start's own second to that many seconds on), once
# that time has passed. A listing, never a figure.
MARKETING = "marketing"
TAG_ONLY = "tag_only"
DROPPED = "dropped"
MARKETING_SETTING = ("conversions", "marketing_labels")
TAG_ONLY_DAYS = 7
DROP_OFF_SECONDS = 30 * 60
# Page views of one visitor ID no more than this many seconds apart are one
# visit (a script-tag conversion's landing; a filled lead's last touch, 2.45).
VISIT_GAP = 30 * 60

# Where a finished conversion happened (#52, conversions_pages.py): the labels
# for a page not known (and for a day whose server-log visits are not kept),
# the ways a conversion is tied to its visit (its visitor ID's page views; the
# only kept visit that sent a form at its time; none), how a path of pages is
# written, and how many of its last pages are kept (an older start is PATH_MORE).
PAGE_UNKNOWN = "page not known"
PAGE_NOT_KEPT = "page not known (visit not kept)"
PAGE_ROADS = ("visitor_id", "server_log", "none")
PATH_JOIN = " → "
PATH_MORE = "…"
PATH_PAGES = 10

# A lead's touches filled from its visitor ID's page views (2.45, fill.py):
# the columns Skald may fill, as conversions.filled names them (comma-joined,
# in this order; "click" is click_kind and click_id together). A lead whose
# sender gave no touches may have any of them filled; a script-tag conversion
# only FILLED_BEACON (its landing is its own visit's, from_beacon._landing).
# BEACON_SOURCE (owner's decision 7, 11 Nov 2026): a script-tag conversion's
# source is the source of the visit it was sent from, by the ID's page views,
# whenever they hold one - over the event's own; without one the event's own
# stays (never a payment page's, payment_names.py).
FILLABLE = ("source_type", "first_source", "campaign", "landing", "first_touch_at", "click")
FILLED_BEACON = ("source_type", "first_source", "campaign", "first_touch_at", "click")
BEACON_SOURCE = "source_type"
# The ad click IDs a touch's landing address may carry, kept on a conversion
# (click_kind, click_id) only while the site has `conversions.click_ids` on.
CLICK_KINDS = ("gclid", "gbraid", "wbraid", "msclkid", "fbclid", "li_fat_id", "ttclid",
               "twclid")
CLICK_ID = re.compile(r"^[A-Za-z0-9._~+/=-]{1,250}$")

# A lead's action: a short lowercase token ("demo", "trial", "contact").
ACTION = re.compile(r"^[a-z0-9][a-z0-9_.:-]{0,39}$")
# A lead's label (2.18): a short lowercase token that sorts the leads of one
# action, e.g. a contact form's topic ("sales", "support", "partnership").
# Anything else is no label: the lead is kept without one.
LABEL = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")

# Money on a lead (2.32). `value` is in the currency's major units ("49.99");
# Skald keeps whole minor units (cents): value_minor = value * 10**decimals,
# at most MAX_MINOR. Currencies are never converted into one another: every
# sum is per currency. CURRENCIES: the ISO 4217 codes (a few withdrawn ones a
# payment tool may still send); a code not listed is no currency.
CURRENCIES = frozenset("""
AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BOV BRL BSD
BTN BWP BYN BZD CAD CDF CHE CHF CHW CLF CLP CNY COP COU CRC CUC CUP CVE CZK DJF DKK DOP
DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HRK HTG HUF IDR ILS
INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD
MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MXV MYR MZN NAD NGN NIO NOK NPR NZD OMR
PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SLL SOS
SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD USN UYI UYU UYW
UZS VED VES VND VUV WST XAF XCD XCG XOF XPF YER ZAR ZMW ZWG ZWL""".split())
# Decimals of a currency's minor unit, ISO 4217; every other currency has 2.
# MGA counts as 0, as Stripe and most payment tools send it.
DECIMALS = {**{c: 0 for c in ("BIF", "CLP", "DJF", "GNF", "ISK", "JPY", "KMF", "KRW", "MGA",
                              "PYG", "RWF", "UGX", "UYI", "VND", "VUV", "XAF", "XOF", "XPF")},
            **{c: 3 for c in ("BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND")},
            "CLF": 4, "UYW": 4}
# Stripe still sends these zero-decimal currencies as two-decimal amounts (500
# is 5 ISK): its amount is divided by 100, and must divide evenly.
STRIPE_HUNDREDS = ("ISK", "UGX")
MAX_MINOR = 10 ** 12
# An amount's text longer than this is no amount (read before any parsing: a
# 4400-digit number is past what Python turns into an integer).
MAX_AMOUNT_TEXT = 30
# customer_ref: the customer's own opaque id in the site (never an email: no @),
# and never a phone number or an address: one made only of digits and phone
# marks (CUSTOMER_PHONE) with more than TAG_MAX_DIGITS digits, or shaped like
# an IPv4 address (TAG_IP), is dropped. customer() is the rule, for the store
# and the spool alike.
CUSTOMER_REF = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
CUSTOMER_PHONE = re.compile(r"^[0-9 +().-]+$")
# tags: at most MAX_TAGS {key: value}, both short lowercase tokens. A value
# with more than TAG_MAX_DIGITS digits in all (a phone number, written with
# - or . or not) or shaped like an IPv4 address is not a tag, nor a personal
# key (phone, email, ip...: _personal). tag() is the one rule, for the store
# and the spool alike.
MAX_TAGS = 5
TAG_KEY = re.compile(r"^[a-z0-9_]{1,24}$")
TAG_VALUE = re.compile(r"^[a-z0-9_.-]{1,40}$")
TAG_MAX_DIGITS = 6
TAG_IP = re.compile(r"[0-9]{1,3}(?:[.-][0-9]{1,3}){3}")
# Containers whose own keys are the sender's (a tag's name), kept in the
# spool when they are tag keys and not personal.
FREE_KEYS = frozenset({"tags"})


def action_name(raw) -> str:
    """A sender's action as Skald names it: lower case, ALIASES applied.
    Not checked against ACTION: the caller does that."""
    got = str(raw or "").strip().lower()
    return ALIASES.get(got, got)

# A Skald visitor ID: "skv_" and 16 random bytes in base64url (22 characters).
SKALD_VID = re.compile(r"^skv_[A-Za-z0-9_-]{16,43}$")
# What a site's own server may send as its visitor ID (example.com has its own).
SITE_VID = re.compile(r"^[A-Za-z0-9_.:-]{8,80}$")

# What a body may keep when it is spooled: per tool, the keys (at any depth)
# its adapter and the second count (audit_conversions.py) read. Everything
# else is dropped. Name and email are kept only when the site's identity is
# full, and then only the keys IDENTITY names (the primary email, never a
# second one). PERSONAL_* always go, whatever a list says.
_TOUCH = frozenset({"referrer", "landing", "utm_source", "utm_medium", "utm_campaign",
                    "utm_content", "utm_term", "gclid", "gbraid", "wbraid", "msclkid",
                    "fbclid", "li_fat_id", "ttclid", "twclid", "at", "skv"})
_LEAD = frozenset({"external_ref", "action", "stage", "at", "vid", "first_touch",
                   "last_touch", "landing", "campaign", "source", "country", "device",
                   "visits_before", "first_touch_at", "label", "test", "value", "currency",
                   "customer_ref", "tags"}) | _TOUCH
SPOOL_KEYS = {
    "lead": _LEAD,
    "json": _LEAD | {"records"},
    "calendly": frozenset({"event", "created_at", "payload", "rescheduled", "invitee", "uri",
                           "tracking"}) | _TOUCH,
    "calcom": frozenset({"triggerevent", "createdat", "payload", "uid", "metadata",
                         "responses", "value"}) | _TOUCH,
    # NeetoCal (SKALD-54): the `webhook` object and what kind() and the audit
    # read. Its answers are kept only as form_responses_as_hash, and of those
    # only skv and utm_* (in _TOUCH): never a phone, a company or a note.
    "neetocal": frozenset({"webhook", "method", "sid", "id", "status", "booked_on",
                           "reschedule_details", "time_changed", "member_changed",
                           "meeting_outcome", "no_show", "meeting",
                           "form_responses_as_hash"}) | _TOUCH,
    "stripe": frozenset({"id", "object", "created", "type", "data", "payment_status",
                         "client_reference_id", "metadata", "amount_total", "currency",
                         "customer", "payment_intent", "invoice", "amount_paid",
                         "billing_reason", "subscription_details", "parent",
                         "amount_refunded", "payment"}) | _TOUCH,
    "typeform": frozenset({"event_id", "event_type", "form_response", "token",
                           "submitted_at", "hidden"}) | _TOUCH,
    "hubspot": frozenset({"objectid", "properties", "hs_object_id", "createdate",
                          "occurredat", "skald_action", "subscriptiontype", "propertyname",
                          "propertyvalue", "objecttypeid", "value"}) | _TOUCH,
}
SPOOL_KEYS_ANY = frozenset().union(*SPOOL_KEYS.values())
# Kept only as text: Calendly's no-show names its invitee by URL; the
# invitee's own events carry an object of personal data under this name.
TEXT_ONLY = frozenset({"invitee"})
# Identity full: the name and the primary email (HubSpot sends the name in two).
IDENTITY = frozenset({"name", "email", "firstname", "lastname"})
PERSONAL_EXACT = frozenset({"cancel_url", "reschedule_url"})
PERSONAL_PARTS = ("email", "phone")
PERSONAL_NAME_ENDS = ("_name", "fullname", "firstname", "lastname", "username")
_AGENT = re.compile(r"user.?agent")

MAX_BODY = 64 * 1024
TOLERANCE = 300            # seconds a signed timestamp may be off
FUTURE_SLACK = 86400       # an event more than a day after it arrived is refused


def _personal(low: str) -> bool:
    return (low in PERSONAL_EXACT or any(p in low for p in PERSONAL_PARTS)
            or low.startswith("ip") or bool(_AGENT.search(low)) or low == "name"
            or low.endswith(PERSONAL_NAME_ENDS))


def tag(key, value) -> tuple[str, str] | None:
    """(key, value) of one tag as Skald keeps it, lower-cased; None when it is
    not one (never a phone number, an address or a personal key)."""
    if not isinstance(key, str) or isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    k, v = key.strip().lower(), str(value).strip().lower()
    if not TAG_KEY.match(k) or _personal(k) or not TAG_VALUE.match(v):
        return None
    if sum(ch.isdigit() for ch in v) > TAG_MAX_DIGITS or TAG_IP.search(v):
        return None
    return k, v


def customer(raw) -> str | None:
    """A customer_ref as Skald keeps it, trimmed; None when it is not one (an
    email, a phone number, an address, anything but a short opaque id)."""
    if isinstance(raw, bool) or not isinstance(raw, (str, int)) or \
            (isinstance(raw, str) and len(raw) > 200):
        return None
    got = str(raw).strip()
    if not CUSTOMER_REF.match(got) or TAG_IP.search(got):
        return None
    if CUSTOMER_PHONE.match(got) and sum(ch.isdigit() for ch in got) > TAG_MAX_DIGITS:
        return None
    return got


def strip(value, identity_full: bool, tool: str | None = None):
    """A copy of a decoded JSON body with only the keys the tool's adapter
    and the audit read (SPOOL_KEYS; every tool's when `tool` is None), plus
    name and primary email when identity is full. Never an address, a user
    agent, a phone, another email or a cancel/reschedule link."""
    allowed = SPOOL_KEYS.get(tool, SPOOL_KEYS_ANY) if tool else SPOOL_KEYS_ANY
    return _strip(value, identity_full, allowed)


def _strip(value, identity_full: bool, allowed: frozenset):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            key_text = str(key)
            low = key_text.lower()
            if key_text in IDENTITY:          # exact: "Email" is not the primary email
                if identity_full and not isinstance(item, (dict, list)):
                    out[key] = item
                elif identity_full and isinstance(item, dict) and set(item) == {"value"}:
                    out[key] = {"value": item["value"]}     # HubSpot, Cal.com: {"value": ...}
                continue
            if _personal(low) or low not in allowed:
                continue
            if low in TEXT_ONLY and not isinstance(item, str):
                continue
            if low in FREE_KEYS and isinstance(item, dict):
                out[key] = {k: v for k, v in item.items() if tag(k, v) is not None}
                continue
            if low == "customer_ref" and customer(item) is None:
                continue                      # never an email or a phone, whatever was sent
            out[key] = _strip(item, identity_full, allowed)
        return out
    if isinstance(value, list):
        return [_strip(item, identity_full, allowed) for item in value]
    return value
