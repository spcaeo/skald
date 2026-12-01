"""The name lists: the one thing recount.py shares with the code it checks.

Nothing here counts, reads or parses. A list is a name a tool uses in its own
answers (GA4's metric and dimension names) or a word every screen shows.
"""
from __future__ import annotations

# The label every figure from a tool carries: "Counted from: Google Analytics".
COUNTED_FROM = "Counted from"
LOG_SOURCE = "your server log"

# Google Analytics 4 (tool_ga4.py): the reports Skald asks for, each one runReport
# with these dimensions and metrics, in this order (docs/TOOLS.md). One dimension at
# most per report, so every row is one figure per metric and the recount reads it back.
# SKALD-55: totals ask for more of GA4's own figures, "previous" is the same totals over
# the 28 days before (GA4_WINDOWS), and four more tables: channels, devices, countries,
# and events (key events first).
GA4_METRICS = ("sessions", "totalUsers", "newUsers", "engagedSessions", "engagementRate",
               "averageSessionDuration", "screenPageViews", "keyEvents", "sessionKeyEventRate")
GA4_ROW_METRICS = ("sessions", "keyEvents")
GA4_REPORTS = {
    "totals": ((), GA4_METRICS),
    "previous": ((), GA4_METRICS),
    "landing": (("landingPage",), GA4_ROW_METRICS),
    "sources": (("sessionSourceMedium",), GA4_ROW_METRICS),
    "channels": (("sessionDefaultChannelGroup",), GA4_ROW_METRICS),
    "devices": (("deviceCategory",), GA4_ROW_METRICS),
    "countries": (("country",), GA4_ROW_METRICS),
    "events": (("eventName",), ("keyEvents", "eventCount")),
}
GA4_TOP = 10                       # rows asked for in each report with a dimension
GA4_DAYS = 28                      # the window: the last 28 whole days, GA4's own days
# Each report's days, as GA4's "NdaysAgo": (first, last). The others: (GA4_DAYS, 1),
# "28daysAgo" to "yesterday". "previous" is the 28 days before those.
GA4_WINDOWS = {"previous": (2 * GA4_DAYS, GA4_DAYS + 1)}
GA4_LABELS = {"sessions": "Sessions", "totalUsers": "Users", "newUsers": "New users",
              "engagedSessions": "Engaged sessions", "engagementRate": "Engagement rate",
              "averageSessionDuration": "Average session", "screenPageViews": "Views",
              "keyEvents": "Key events", "sessionKeyEventRate": "Sessions with a key event",
              "eventCount": "Events"}
# How a figure reads (the dashboard formats it): a share (0.62 is 62%) or seconds.
TOOL_UNITS = {"engagementRate": "share", "sessionKeyEventRate": "share",
              "averageSessionDuration": "seconds"}
# Each report's name on the screen (every tool's; a report not named keeps its key).
TOOL_REPORTS = {"totals": "Totals", "previous": "The 28 days before",
                "landing": "Landing pages", "sources": "Sources (source / medium)",
                "channels": "Channels", "devices": "Devices", "countries": "Countries",
                "events": "Events, key events first", "pages": "Pages",
                "referrers": "Referrers", "segments": "Segments", "emails": "Recent emails"}
# What GA4 says about its own answer (runReport's metadata), shown beside its figures.
GA4_FLAGS = {"subjectToThresholding": "Thresholded: Google hid some small numbers",
             "samplingMetadatas": "Sampled: Google counted part of the data",
             "dataLossFromOtherRow": "Some rows were folded into (other)"}

# A row the tool named with nothing (Vercel's direct visits have no referrer).
NONE_DIM = "(none)"

# Vercel Web Analytics (tool_vercel.py): the documented Web Analytics API. "totals" is
# visits/count (Vercel's own distinct visitors over the window); each other report is
# visits/aggregate by one dimension, the top VERCEL_TOP, the rest in Vercel's "Others".
VERCEL_METRICS = ("visitors", "pageviews")
VERCEL_REPORTS = {"totals": None, "pages": "requestPath", "referrers": "referrerHostname",
                  "countries": "country"}
VERCEL_TOP = 10
VERCEL_DAYS = 28
VERCEL_LABELS = {"visitors": "Visitors", "pageviews": "Page views"}

# Calendly (tool_calendly.py): one report, "totals", over meetings that start from
# CALENDLY_PAST days ago to CALENDLY_AHEAD days ahead (UTC). Each figure is a count of
# the answer's meetings (events) or invitees, by these rules, read by the audit too:
#   bookings        every meeting in the window, any status
#   upcoming        status "active", start_time at or after `asked_at`
#   past            status "active", start_time before `asked_at` (held, or a no-show)
#   canceled        status "canceled"
#   no_shows        invitees of past active meetings with a no_show; NULL unless every
#                   past active meeting's invitees were read
#   booked_7d       meetings made (created_at) in the 7 whole UTC days before asked_at's
#   booked_prev_7d  the 7 days before those
#   canceled_7d     canceled meetings whose cancellation was made (cancellation.created_at)
#                   in the same 7 whole UTC days as booked_7d; NULL when a canceled
#                   meeting's cancellation time is not known (SKALD-86: the headline puts
#                   it beside booked_7d, where the window's `canceled` read as 22 against 4)
#   bookings / dim  each event type's name (the meeting's "name"): its meetings
# NULL for every count when the answer is not complete (more pages than Skald reads).
CALENDLY_PAST = 90
CALENDLY_AHEAD = 60
CALENDLY_COUNTS = ("bookings", "upcoming", "past", "canceled", "no_shows", "booked_7d",
                   "booked_prev_7d", "canceled_7d")
CALENDLY_LABELS = {"bookings": "Bookings", "upcoming": "Upcoming", "past": "Past",
                   "canceled": "Canceled", "no_shows": "No-shows",
                   "booked_7d": "Booked, last 7 days", "booked_prev_7d": "Booked, 7 days before",
                   "canceled_7d": "Canceled, last 7 days"}
CALENDLY_ACTIVE, CALENDLY_CANCELED = "active", "canceled"

# Resend (tool_resend.py): three reports.
#   totals    contacts: every contact; subscribed (unsubscribed is false); unsubscribed
#             (true). NULL when not every page was read
#   segments  contacts / dim: each segment's name, its contacts (NULL: not every page read)
#   emails    emails: the recent emails read (Resend's newest RESEND_EMAILS);
#             emails / dim: each `last_event` (delivered, bounced...), its emails
RESEND_TOTALS = ("contacts", "subscribed", "unsubscribed")
RESEND_EMAILS = 100
RESEND_LABELS = {"contacts": "Contacts", "subscribed": "Subscribed",
                 "unsubscribed": "Unsubscribed", "emails": "Recent emails"}

# What a tool said about its own answer, in plain words (every tool's flags).
TOOL_FLAGS = {**GA4_FLAGS,
              "incomplete": "Not every page was read: Skald shows no count rather than a "
                            "short one",
              "no_shows_partial": "No-shows are not counted: too many past meetings to read",
              "others": "The rest are folded into Others, as the tool does",
              "recent_only": "Only the most recent emails: Resend lists them newest first",
              "top_rows": "Clarity gives at most 1,000 rows and this answer has that many: "
                          "the rest are not in it"}

# Microsoft Clarity (tool_clarity.py, SKALD-71): the Data Export API's project-live-insights,
# asked once a day for the last 24 hours (numOfDays=1), one report per question below: no
# dimension (the totals), then by one dimension each. Clarity answers a list of blocks, each
# {"metricName": ..., "information": [{...}, ...]}; Skald keeps it whole under "metrics".
# Microsoft documents one block's fields only (Traffic), so every figure is read by one rule,
# here and in recount.py alike, never by a field name:
#   every field of an information entry whose value is a number (or a number's text) is one
#   figure, named "<metricName>.<field>"; the entry's row is the report's dimension field
#   (CLARITY_REPORTS: "URL", "Device", "Channel"), else its first text field by name, in
#   alphabetical order, whose value is not a number; an entry with neither is the block's
#   total when it is the block's only entry, else the row NONE_DIM.
CLARITY_REPORTS = {"totals": None, "pages": "URL", "devices": "Device", "channels": "Channel"}
CLARITY_DAYS = 1                   # numOfDays: the last 24 hours (Clarity allows 1 to 3)
CLARITY_DAILY = 10                 # Clarity's own limit: 10 questions per project per day
CLARITY_ROWS = 1000                # Clarity's most rows per answer, with no next page
CLARITY_EVERY_HOURS = 24           # asked once a day (the scheduler's sync is every 6 h)
CLARITY_SEP = "."
# Labels for the fields Microsoft documents (Traffic) and the ones its dashboard names; any
# other field is labelled from its own name (tool_clarity.label).
# Their order is the order shown; any other field comes after, by name.
CLARITY_LABELS = {"Traffic.totalSessionCount": "Sessions",
                  "Traffic.distantUserCount": "Distinct users",
                  "Traffic.PagesPerSessionPercentage": "Pages per session",
                  "Traffic.totalBotSessionCount": "Bot sessions (Clarity's)"}
CLARITY_HEADLINE = ("Traffic.totalSessionCount", "Traffic.distantUserCount",
                    "Traffic.PagesPerSessionPercentage")
CLARITY_METRIC_WORDS = {"ScrollDepth": "Scroll depth", "EngagementTime": "Engagement time",
                        "PopularPages": "Popular pages", "DeadClickCount": "Dead clicks",
                        "RageClickCount": "Rage clicks", "QuickbackClick": "Quick backs",
                        "ExcessiveScroll": "Excessive scrolling",
                        "ScriptErrorCount": "Script errors", "ErrorClickCount": "Error clicks",
                        "PageTitle": "Page titles", "ReferrerUrl": "Referrers"}
