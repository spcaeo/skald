"""Finding and moving in the web app (2.13), run in node: the whole-row drill
every table builder attaches (tests/js/rows.mjs), the palette's search in the
figures (finder.mjs), Insights' order and folding (insights.mjs) and the
first-run checklist's items (setup.mjs), every table's sort, column filters,
column chooser and export (tables.mjs), the advanced filters' rules (rules.mjs) and
Leads & sales > Leads (sales-leads.mjs). tests/test_demo.py runs finder.mjs and
insights.mjs again on the demo's own files."""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent / "js"


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Node(unittest.TestCase):
    def run_js(self, name: str, *args: str) -> str:
        done = subprocess.run(["node", str(JS / name), *args], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_every_table_builder_attaches_the_row_drill(self):
        self.assertIn("rows: all passed", self.run_js("rows.mjs"))

    def test_the_palette_finds_names_in_the_figures(self):
        self.assertIn("finder: all passed", self.run_js("finder.mjs"))

    def test_insights_biggest_first_one_card_per_subject(self):
        self.assertIn("insights: all passed", self.run_js("insights.mjs"))

    def test_the_first_run_checklist(self):
        self.assertIn("setup: all passed", self.run_js("setup.mjs"))

    def test_every_table_sorts_filters_chooses_columns_and_exports_what_it_shows(self):
        self.assertIn("tables: all passed", self.run_js("tables.mjs"))

    def test_the_advanced_filters_rules_and_their_address(self):
        self.assertIn("rules: all passed", self.run_js("rules.mjs"))

    def test_leads_list_names_for_admins_only_views_and_drawer(self):
        """Leads & sales > Leads (2.20): Name and Email columns only in an answer that holds
        them, a viewer never asks; Show left out; the board; a row opens the drawer."""
        self.assertIn("sales-leads: all passed", self.run_js("sales-leads.mjs"))

    def test_leads_period_all_time_empty_state_and_one_filter_row(self):
        """2.23: Leads & sales opens on 7 days unless the address names a period (Overview's
        Today is not carried in); All time from the first day with data; a period with no
        lead says how many the last 30 days or all time hold, counted from the same figure;
        one Filtered by line with every filter, Clear all; each filter checked against the
        rows and the figure; the top bar's chips no longer greyed on tabs that apply them."""
        self.assertIn("leads-period: all passed", self.run_js("leads-period.mjs"))

    def test_add_a_site_with_your_ai_agent(self):
        """2.31 (js/tabs/agent-setup.js, agent-watch.js): the agent tiles, one line per site
        with its code hidden and never in the address, the watch that ticks itself and stops
        when the dialog closes or the line runs out, the chat-only command, reloads."""
        self.assertIn("agent-setup: all passed", self.run_js("agent-setup.mjs"))

    def test_your_ai_agent_in_every_set_up_job(self):
        """2.39 (js/tabs/agent-first.js, agent-recs.js, checklist.js): each set-up dialog with
        an agent job and the MCP dialog open on Your AI agent or By hand; the line carries that
        job (sites/agentlink jobs); the checklist's one line for everything left, in the
        contract's order; the watch without logs ends on the report; Apply makes the by-hand
        saves and nothing is saved without it; the address round trip; the MCP guide button."""
        self.assertIn("agent-jobs: all passed", self.run_js("agent-jobs.mjs"))

    def test_lines_for_your_sites(self):
        """2.40 (js/tabs/agent-many.js): every site its own line, made one per site in one
        go with each site's own jobs; a site's line and watch, its two lines (an MCP token with
        mcp and setup for that one site); several sites added at once through sites/add; the
        address round trip (lines=all | site.<site> | mcp.<site> | add), never a code or token."""
        self.assertIn("agent-many: all passed", self.run_js("agent-many.mjs"))

    def test_the_period_dates_include_today_and_not_measured(self):
        """Release 2 (js/period-dates.js, data.js withToday): on 15 Jan, 7 days including
        today are 9-15 Jan against 2-8 Jan and 7 whole days 8-14 Jan against 1-7 Jan; a period
        before history says "before: not measured" and the first full comparison, never 0 or a
        rise; a change of 3 or fewer is about the same; inc and psort in the address, Back and
        Forward."""
        self.assertIn("period: all passed", self.run_js("period.mjs"))

    def test_page_figures_work_on_the_page_and_new_pages(self):
        """Release 2 (js/page-figs.js and the Summary cards): sums over whole days only, the
        work lists and their thresholds, the sorts, AI reads now against before, the new and
        updated pages card with its build-times note, the key figures and What changed."""
        self.assertIn("page-work: all passed", self.run_js("page-work.mjs"))

    def test_every_state_is_in_the_address_and_no_address_is(self):
        """2.21 (js/routekeys.js, js/overlays.js): each drawer and dialog writes its key,
        a link reopens it, Back closes it, a link to what is not kept opens the page with
        one plain line, and no value in the address is an IP address or holds an @."""
        self.assertIn("routes: all passed", self.run_js("routes.mjs"))

    def test_copy_and_open_on_every_url(self):
        """2.21 (js/urlactions.js): copy (the full URL, a tick, then hidden; a failure said)
        and open in a new tab on every path and URL; every page column draws them."""
        self.assertIn("urlactions: all passed", self.run_js("urlactions.mjs"))

    def test_copy_on_every_value_to_paste(self):
        """2.35 (the owner's rule, 2026-10-25): an IP address, a user agent, an email, a name,
        a crawler, a search term, a campaign or a reason gets the copy icon (a URL copy and
        open); tables, bar lists and drawers drawn with sample data; none on a blank or a
        number; no raw address, email or user agent in a cell, no second copy helper."""
        self.assertIn("copy-values: all passed", self.run_js("copy-values.mjs"))

    def test_what_visitors_are_doing_now(self):
        """Overview, Live (2.20): the newest visitors' paths, folded; the live diff; the pages
        read beside them; the drill-down narrowing the list, and its line when it cannot."""
        self.assertIn("live-doing: all passed", self.run_js("live-doing.mjs"))

    def test_ai_pages_and_files(self):
        """SKALD-49: AI collecting for training is pages, with files (robots.txt, sitemaps,
        images, styles, scripts) counted apart; requests where the range cannot split them;
        the AI feed lists pages only and counts what it left out."""
        self.assertIn("ai-pages-files: all passed", self.run_js("ai-pages-files.mjs"))

    def test_right_now_card(self):
        """Overview (#43): Right now on top. The people on the site now, the page each is on,
        New / Returning / Lead / Customer, time on the site, the count's age, the fold for the
        rest, and Refresh now running the recount."""
        self.assertIn("right-now: all passed", self.run_js("right-now.mjs"))

    def test_requests_per_minute_is_drawn_for_its_width(self):
        """SKALD-48: Requests per minute is drawn for the width it is shown at (half only beside
        the visitors chart), 120px high when alone, with its figures in one line."""
        self.assertIn("rpm-chart: all passed", self.run_js("rpm-chart.mjs"))

    def test_ai_card_split_by_tier(self):
        """SKALD-53: Overview's AI and crawlers now names AI as AI & bots does: reading for
        someone, or collecting for training; a snapshot from before the split still shows."""
        self.assertIn("ai-card-tiers: all passed", self.run_js("ai-card-tiers.mjs"))

    def test_google_analytics_figures_card_and_drawer(self):
        """SKALD-55: Google Analytics' figures read as GA means them (a share, seconds), each
        with its change against GA's own 28 days before; the card on Today too; "All figures"
        links to the tool's own page (SKALD-111), and the drawer's old ytool= link opens it."""
        self.assertIn("ga-figures: all passed", self.run_js("ga-figures.mjs"))

    def test_a_tools_own_page(self):
        """SKALD-111: Overview › Your tools: one tool's figures on a page of its own, the
        tiles and changes, Clarity's day picker, Totals, each report a grid in pages of 50 in
        the tool's order with its own total, the figure chips, and the rows from other
        addresses kept apart."""
        self.assertIn("tool-page: all passed", self.run_js("tool-page.mjs"))

    def test_clarity_in_the_page_drawer(self):
        """SKALD-71: a page's Microsoft Clarity days in the page drawer, a day not asked said
        so (never 0), each address Clarity gave with copy and open, links to the project's
        heatmaps, the rows from other addresses left out said; withheld or not connected shows
        no figures."""
        self.assertIn("page-clarity: all passed", self.run_js("page-clarity.mjs"))

    def test_security_sums_verdict_addresses_block_list_and_tabs(self):
        """Security (2.21): the period's sums, the verdict, rows joined to addresses (an admin
        asks, a viewer never does), the block list and its three exports by privacy mode, and
        every tab drawn with nothing null appended."""
        self.assertIn("security: all passed", self.run_js("security.mjs"))

    def test_lead_reference_steps_and_mark_as_test_in_every_drawer(self):
        """2.25 (js/tabs/leadref.js): the lead's own reference with its copy icon and its
        tool, every step, Mark as test / Not a test for owners and admins only (never a
        viewer or an editor), its confirm step, the POST and the toast; the same part in
        Leads' drawer, the visitor drawer (Leads' search box opens it) and the Conversions
        lists (#33: Calendar bookings is Leads with What: Demos)."""
        self.assertIn("leadref: all passed", self.run_js("leadref.mjs"))

    def test_a_tag_made_lead_says_why_it_has_no_name(self):
        """SKALD-108 (js/tabs/lead-noname.js): the drawer of a lead the script tag counted
        says the tag never reads what people type, and links to the way to send names."""
        self.assertIn("lead-noname: all passed", self.run_js("lead-noname.mjs"))

    def test_revenue_per_currency_withheld_days_address_and_drawer(self):
        """2.32.0 (js/tabs/sa-revenue.js, revfigs.js): money per currency in minor units by the
        file's decimals, never converted or added across; withheld days said in the
        conversions' words; currency, breakdown and tag in the address; copy and open on
        landing pages; the how-to when no value was ever sent; the lead drawer's sale facts."""
        self.assertIn("revenue: all passed", self.run_js("revenue.mjs"))

    def test_insights_todos_and_lost_pages(self):
        """2.35 (js/tabs/todos.js, todo-marks.js, todo-send.js, nf-lost.js): the to-dos from
        todos.json, Show the list and Copy link in the address, marks only with accounts,
        Send to team only with a mail server and a team, the lost pages' tabs and server
        lines, and the copy icons on every path, line and word value."""
        self.assertIn("todos: all passed", self.run_js("todos.mjs"))

    def test_insights_check_again(self):
        """2.44 (js/tabs/todo-check.js): Check again on each to-do for owners and admins, the
        answer in place, the addresses still failing behind tdchk=<id>, Check the next 50, a
        fixed to-do in Done with no Undo, Check all again's progress, a viewer's answer
        without the button, the check beside an agent's report, the demo's sample."""
        self.assertIn("todo-check: all passed", self.run_js("todo-check.mjs"))

    def test_page_change_tracker(self):
        """T8 (js/tabs/pagechange.js): Did my change work? on a page's view: the figures'
        words, too early with the verdict's day, unequal coverage and leads not recorded said,
        the sitemap's hint, the dialog's keys and POST (the note never in the address), and
        Insights' list with copy + open on every page."""
        self.assertIn("pagechange: all passed", self.run_js("pagechange.mjs"))

    def test_breadcrumbs_back_forward_and_scroll(self):
        """T9 (js/crumbs.js): the trail of places, cut back, sideways and capped; the line and
        Back to with a browser-like history (Back, Forward, a crumb), each step's scroll put
        back; a reload keeps the trail, a copied address starts its own."""
        self.assertIn("crumbs: all passed", self.run_js("crumbs.mjs"))

    def test_settings_menu_frame_and_old_addresses(self):
        """2.40 (js/settings-menu.js, tabs/settings-frame.js): the groups by user flow, every
        page drawn with Help and Docs (copy and open icons), the phone's select, each in-page
        tab its own address, and every old settings address opening its new home."""
        self.assertIn("settings-menu: all passed", self.run_js("settings-menu.mjs"))


    def test_settings_leads_and_tools_page(self):
        """Leads & tools (2.43, js/tabs/set-leads.js): Next step for the site with what Skald
        found and one primary, the rows grouped by goal with their pills and See links, the rows
        that do not fit folded under More, lt=<group> marked, and the tool=<id> drawers."""
        self.assertIn("set-leads: all passed", self.run_js("set-leads.mjs"))

    def test_a_hooks_key_in_the_tools_own_word(self):
        """A hook's key (2.44.1, js/hook-key.js, js/tabs/hook-key-ui.js; a site's Calendly): the
        tool's own word, never "secret key"; Calendly, Cal.com and Typeform ask one question first
        (how=); after Make or Save the drawer stays open on what is saved, when and by whom; the
        paste's answer (matches, no_match, unsigned, none_held) in plain words; Make it again for
        a Calendly webhook with no signing key; Test Skald's address says it proves the address
        only, beside the last real delivery; never green while only refused ones came; an older
        server's answer guesses nothing; the set-up dialog's step is named by the key's word."""
        self.assertIn("hook-key: all passed", self.run_js("hook-key.mjs"))

    def test_connect_the_dots(self):
        """Not connected yet (2.43, js/connect-plan.js, js/ui/connect.js): each page whose
        source is missing says what it needs, what Skald found and the way to connect it;
        Connect writes the dialog's own key; a viewer reads Ask an admin with the link; AI
        answers stay a plain state; partly connected and alerts that need a source say so."""
        self.assertIn("connect: all passed", self.run_js("connect.mjs"))

    def test_from_your_tools(self):
        """From your tools (js/tabs/ov-tools.js, yourtools.js): Overview's card labels every
        figure with its tool and says Not given, never 0; Connect a tool asks who will do it,
        Me pastes the key (setup=tool-<id> in the address); the developer's message never
        holds a key."""
        self.assertIn("your-tools: all passed", self.run_js("your-tools.mjs"))

    def test_settings_account_audit_and_tokens_rows(self):
        """Settings v2 (js/tabs/account.js, auditlog.js, tokens.js, conn-share.js): rows with
        pills and one primary; each row's form in a drawer whose part is in the address
        (edit=<id>, js/tabs/set-edit.js), a link opening it on its own."""
        self.assertIn("set-account: all passed", self.run_js("set-account.mjs"))

    def test_settings_alerts_page(self):
        """Settings › This site › Alerts (js/tabs/set-alerts.js): the state line never counts
        rules as on while alerts are off; Turn alerts on is the one primary only while off; the
        rules in folds by area with "N of M on"; a rule is one line, its threshold behind "?";
        the sale minimum in a drawer (edit=alertmin)."""
        self.assertIn("set-alerts: all passed", self.run_js("set-alerts.mjs"))

    def test_settings_forms_become_rows(self):
        """Settings v2 (js/tabs/set-parts.js, prefs.js, set-internal.js, reports.js,
        ai-answers-settings.js): Mail, Privacy, Site, Internal traffic, Client reports and AI
        answers as rows with pills and one primary; each form in a drawer (edit=<id>), an
        internal address keyed by a code, never the address."""
        self.assertIn("set-parts: all passed", self.run_js("set-parts.mjs"))


    def test_settings_todo_sources_order_and_words(self):
        """Settings v2 To do (js/settings-todo.js): each source a row, most important first,
        the count's words and the one button's words."""
        self.assertIn("settings-todo: all passed", self.run_js("settings-todo.mjs"))

    def test_ai_answers_empty_chain_and_new_profile(self):
        """SKALD-30 (js/tabs/ai-answers.js): an empty chain says it starts from Skald's own
        sample of answers; the New profile form opens only on "+ New profile", at once."""
        self.assertIn("ai-answers-tab: all passed", self.run_js("ai-answers-tab.mjs"))

    # Three Leads & sales files that no test ran (found in the 2.53.0 review): the
    # section's one period (with SKALD-32's "opens on 7 days"), its rates and its routes.
    def test_leads_and_sales_one_period(self):
        self.assertIn("sales-period: all passed", self.run_js("sales-period.mjs"))

    def test_yesterday_next_to_today(self):
        """SKALD-61: Yesterday is a button of the period group; before close-day has stored
        it the page says it is not counted yet, after it says when it was counted; Leads &
        sales names its days from the lead store."""
        self.assertIn("yesterday: all passed", self.run_js("yesterday.mjs"))

    def test_leads_and_sales_rates(self):
        self.assertIn("sales-rate: all passed", self.run_js("sales-rate.mjs"))

    def test_leads_and_sales_routes(self):
        self.assertIn("sales-routes: all passed", self.run_js("sales-routes.mjs"))


if __name__ == "__main__":
    unittest.main()
