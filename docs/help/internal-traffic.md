# Internal traffic: leave your own visits out

Tell Skald which internet addresses belong to you and your team, so your own visits do not count as visitors. This guide covers adding your address, adding a range by hand, pausing one while you test, editing and deleting one, and what changes in the figures.

## Why your own visits should not count

You and your team open the site all day: to check a page, test a form, or show a client. If those visits counted, your figures would look busier than they are. A new page would seem popular because you opened it ten times.

Skald keeps these visits apart. They are not deleted. They go into their own group, **our own traffic**, so the five groups still add up to everything in the server log. They are never counted as visitors or people.

## Where to find it

Open **Settings > This site > Site > Internal traffic**, or go straight to [Internal traffic](#settings/site/details?sub=internal). Settings opens from the gear at the foot of the sidebar.

The page lists your **Internal addresses**, one row each: the label, the address (with a copy icon), when it was added, and a status: **Active**, **Paused**, or **Always on** for a line from the config file. The figures for your own traffic are under **Our own traffic, in figures**, below the list.

## Add your own address

This is the quickest way. Do it once from each place you work: the office, home, a laptop on another network.

1. Open **Settings > This site > Site > Internal traffic**.
2. Press **Add an address**, the button beside the page title.
3. Under **This computer**, type a label, for example "Office Mac" or "Home".
4. Press **Add my current address**. The panel closes and the new row shows in the list.

Skald adds the internet address your browser is using right now. You do not need to know it or type it.

> Many home connections get a new address from time to time. If your visits start to show up as visitors again, add your current address again, or ask your internet provider for your range and add the range instead.

> On a VPN, the address added is the VPN's. Your visits count as yours only while you use that same VPN.

## Add an address or range by hand

Use this for a teammate who is not on your network, a test machine, or a whole office range.

1. Open **Settings > This site > Site > Internal traffic** and press **Add an address**.
2. Under **Another address or range**, in **Address or range**, type one address, such as `192.0.2.10`, or a range, such as `198.51.100.0/24`.
3. In **Label**, type whose it is, for example "Berlin office".
4. Press **Add address**.

Both the address and the label are needed. A label can be up to 60 characters.

What you can enter:

- one IPv4 address, such as `203.0.113.5`;
- one IPv6 address;
- a range written with a slash, such as `198.51.100.0/24`.

A range may be at most `/16` wide for IPv4 and `/32` for IPv6. Wider ranges are refused, because they would hide real visitors.

> Ask your IT team or internet provider for your office range. Do not guess: a range that is too wide hides real visitors from you.

## Pause an address while you test

Sometimes you want your own visits to count, for example to test a form or a campaign link the way a visitor would. Pause the address instead of deleting it.

1. Open **Settings > This site > Site > Internal traffic**.
2. Find the row. Its status says **Active**. Press the three-dot button at its end.
3. Press **Pause it**. The row now says **Paused**, with the time it was paused.
4. When you are done testing, open the row again and press **Count it again**. It turns back to **Active**.

While an address is paused, its visits count as visitors. You do not need to type the address again to turn it back on. The pauses are kept with the address, so a day counted again later gives the same figures.

> Lines from the config file always apply. They show **Always on** and cannot be paused here.

## Edit an address

1. Open **Settings > This site > Site > Internal traffic**.
2. Find the row and press the three-dot button at its end.
3. Under **Change it**, change the address, the label, or both.
4. Press **Save**, or close the panel to keep it as it was.

The change applies from now on. Days before keep the old label and address. A paused address stays paused after an edit.

## Delete an address

1. Open **Settings > This site > Site > Internal traffic**.
2. Find the row, press the three-dot button at its end, then **Delete**.
3. Read the note and press **Yes, delete**, or **Keep it** to change your mind.

From then on, visits from that address count as an ordinary visitor's again. Days already stored keep their figures. If you only want your visits to count for a while, pause the address instead.

## The list

Each line shows the **Address or range**, its **Label**, **Since** (the day it was added), and **Status**: **Active** or **Paused** (with the time it was paused).

- Each line says where it applies: **for every site of the install**, or **for** your organisation's sites (for example **for Example Org's sites**).
- An organisation's list holds at most 50 entries, and so does the install-wide list. When one is full, remove an entry before you add another.
- Lines marked **Always on** were set on the server, in its config file, and can only be changed there. Ask whoever runs your server.
- An address you add as an organisation's owner or admin applies to every site of your organisation, including sites you add later. It never applies to another organisation's sites.
- An address an install admin adds applies to every site on your Skald server, not only the one you are looking at.

## What changes in the figures, and from when

An address counts as yours **from the moment you add it**. Nothing is recounted backwards.

- **From now on:** visits from the address go to **our own traffic**, in the live view and in every day collected after that moment.
- **Earlier today:** visits from before you pressed the button stay where they were counted.
- **Past days:** they stay exactly as they were. A past visit from a newly added address stays a visitor.
- **While it is paused:** visits from the address count as visitors. When you turn it back on, they count as yours again from that moment.
- **After you edit it:** the new address or label applies from that moment. Past days keep the old one.
- **After you delete it:** visits from the address count as visitors again from that moment. Past days keep what they had.

This is on purpose. A day's figures never change after they are stored, so a report you sent last month still matches the dashboard today.

> Add your addresses on your first day with Skald, before you start testing the site. That keeps your early figures clean.

## Our machines and the heartbeat

The same page shows everything Skald counts as your own traffic, not only the addresses in the list:

- **Our own requests**: every request from your own machines and tools together.
- **By machine or tool**: each one by its label, such as the office, your own crawler, browser tests, or the heartbeat. Labels for tools are set on the server.
- **How fast the server answered**: server time per hour for the last whole day.

Uptime from the heartbeat, and every outage, is on [Site > Health](#site/health), under **Is the site up?**:

- **Uptime, from the heartbeat**: the heartbeat is one request every five minutes to your site. If it is answered, the site is up. A red day had a gap of more than 10 minutes or a failed answer: the site was down, or the heartbeat itself stopped.
- **Outages and heartbeat gaps**: each gap, with when it started, when it ended, and how many minutes it lasted.

You see the heartbeat parts only if your server runs a heartbeat. If no heartbeat has ever reached the log, **Is the site up?** says **Heartbeat not set up** and how to add it, with no uptime figure and no outages.

## Who may change the list

It depends on how people sign in to your server.

| Server type | Who may add or remove | Who may see the list |
| --- | --- | --- |
| Team accounts | An organisation's **owners and admins**, for their organisation's sites. An **install admin**, for every site on the server, and for any organisation | Owners and admins see their organisation's entries, and the install-wide ones added on their sites (locked: only an install admin changes those). Install admins see every entry |
| One shared login | Admins, for every site | Everyone who signs in; viewers cannot change it |

Pausing, resuming, editing and deleting follow the same rule as adding. Another organisation never sees your organisation's addresses, and cannot change them.

On a server with team accounts, a viewer does not see the addresses at all. The page says the list is for admins, because it holds the addresses of the people who work on the site.

Two organisations may each list the same address for their own sites.

An admin who sees only some of the organisation's sites cannot add or change these addresses, because they apply to every site of the organisation. They see the ones added on their sites. Ask an owner.

If a line says **only an install admin can change it**, it applies to every site on the server. Ask an install admin. See [Sign-in and team](sign-in-and-team.md) for roles.

## Privacy

Your team's list of addresses is shown only on this page and kept in the server's change log. Like every visitor's address, your team's requests also show, behind sign-in, in the last 6 hours of [Site > Requests](#site/requests). The list itself never appears in the data files, CSV downloads, the API or mail. Every add, pause, resume, edit and delete is logged with who did it and when.

See [Privacy](privacy.md) for more.

## If something goes wrong

| Message | What it means |
| --- | --- |
| "Give it a label first" | Type a label before you press **Add my current address** |
| "Both an address (or range) and a label are needed" | Fill in both boxes |
| "is not an IP address or range" | Check the address for typing mistakes |
| "that range is too wide" | Use a narrower range: at most `/16` for IPv4, `/32` for IPv6 |
| "is already listed" | The address is in the list already, perhaps as a locked line |
| "that address is not in your organisation's list" | Only your organisation's own lines can be changed here. A line for every site belongs to an install admin |
| "listed for more than one scope" | Install admins: change it from its row on the page, which names which one |
| "is already paused" / "is not paused" | Someone changed it a moment ago. Reload the page |
| "that entry is in config.yml" | The line is set on the server and always applies. Ask whoever runs your server |
| "The list is full" | Remove an entry first; the list holds 50 |
| "your address is not known here" | The server cannot see your address. Add it by hand instead |
| "Only an install admin can change this" | Ask an install admin |
| "You see only some of this organisation's sites" | Ask an owner, or an admin who sees every site of the organisation |
| "only an owner, or an admin who sees every one of them, can change it" | The line is your organisation's, and you see only some of its sites. Ask an owner |

## From the server's command line

Whoever runs the server can do the same from a shell. In Docker, put `docker exec skald` in front:

| Command | What it does |
| --- | --- |
| `skald ours list` | Every line by label: where it is set, **Active** or **Paused**, and since when |
| `skald ours pause "Office Mac"` | Pause it (a label or the address) |
| `skald ours resume "Office Mac"` | Turn it back on |
| `skald ours edit "Office Mac" --label "Office" --address 192.0.2.20` | Change the label, the address, or both |
| `skald ours delete "Office Mac" --yes` | Delete it |

The commands never print an address: lines are shown by label. The page shows a change within a few minutes.

## Related guides

- [Getting started](getting-started.md): the first things to set up.
- [Settings and retention](settings-and-retention.md): the other settings pages.
- [FAQ](faq.md): common questions about the figures.
