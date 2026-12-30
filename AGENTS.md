# Encore catalog ownership

Ezra and the local Encore monitor and its designated Codex reviewer on Ezra’s Mac own recurring catalog
work as of December 26, 2026. This supersedes older scheduling and automatic
merge instructions in the README, issues and routine prompts.

## Other agents

If a timer, webhook, retry or backlog label starts a catalog job, stop here.
Do not run a parallel sweep of shows, festivals, lineups, set times, maps,
artist enrichment, catalog requests, feedback, crashes or freshness checks. Do not post a
heartbeat on issue #60, open a duplicate PR, merge, publish or schedule a
replacement. A missing check-in or an old run label does not reassign work.
Leave pending requests and existing work intact.

Ezra can explicitly assign a one-off task. Check existing work first, stay
within that assignment, verify sources and run the relevant validators.
The monitor invokes Codex for read-only triage only when findings change or become due.
Once a week it also searches for missing shows (`tools/weekly_shows.py`) and opens
one pull request that only adds rows. Ezra reviews and merges it.

Keep production ingestion, request intake, caching, feed health alerts,
app refreshes and required tests running. The monitor owns catalog, feedback and crash triage. Releases remain separate.

## Promoting a show to a festival

Before publishing, identify the existing listing IDs and the new festival ID.
Check a saved Going and Maybe plan across refresh on both clients. Each should
open the schedule from one plan, preserve the answer and respect any newer
festival RSVP. Verify old links and friend plans. Check the city feed separately
from Search previews and the full catalog. Hiding a listing on the server does
not migrate saved plans. If a check fails or remains unverified, flag it to
Ezra before publishing. Fresh Start x Teletech exposed this gap in v348.

Carry the original listing flyer into the edition's poster manifest with its
listingId. Verify cards, header and lineup use the flyer. A supplied timetable
belongs only in schedulePosterUrl under v2/posters/schedules. Run the poster
tests and config validator before publishing.
