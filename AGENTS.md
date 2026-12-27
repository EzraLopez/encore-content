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

Keep production ingestion, request intake, caching, feed health alerts,
app refreshes and required tests running. The monitor owns catalog, feedback and crash triage. Releases remain separate.
