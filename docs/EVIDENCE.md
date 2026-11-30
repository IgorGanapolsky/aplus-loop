# Pull evidence from real sources

A tracker is only as honest as its evidence cells. `collect.py` fetches the
numbers itself, so a row can cite a value the source reported instead of a
value someone typed. It needs Python 3.8+ and no third-party package.

## How it works

1. A collector reads its credentials from environment variables, makes
   read-only requests, and appends one JSON line per number to
   `.aplus/evidence/metrics.jsonl`.
2. Each record keeps the metric, value, unit, source, request, fetch time
   (UTC), measured window, a SHA-256 of the raw response, and an `id` that
   hashes the record itself.
3. The collector prints a token for each number, for example
   `auto:stripe.net_revenue_usd=24.99@3f2a9c1b7d4e`. Paste it into the row's
   evidence cell, next to your own words.
4. `battery.py --evidence-log` checks every token against the log:

| Warning | Meaning |
| --- | --- |
| `evidence_not_in_log` | the token's id is not in the log |
| `evidence_mismatch` | the token's metric or value differs from the log |
| `stale_evidence` | fetched more than `--max-age-days` ago (default 7) |
| `relayed_evidence` | an agent relayed it with `collect.py relay` (only with `--require-fetched`, unless `--allow-relayed`) |
| `hand_typed_evidence` | an active row cites no token at all (only with `--require-fetched`) |

The optional `Freshness` column declares a source and an as-of date that the
checker trusts as typed. A fetched token carries its own fetch time from the
log, so it does not depend on a typed date. Both can be used together.

A log line whose `id` no longer matches its contents stops the check with
exit 2: someone edited it after collection.

```sh
python3 scripts/battery.py TRACKER.md --strict \
  --evidence-log .aplus/evidence/metrics.jsonl --require-fetched \
  --fetched-categories monetization,distribution
```

## Collectors

Set credentials in your shell, a secrets manager, or CI secrets. Never commit
them. Use read-only keys where the source offers them.

| Collector | Metrics | Environment |
| --- | --- | --- |
| `stripe --days 7` | `stripe.net_revenue_<currency>` (captured money from succeeded charges, minus refunds; uncaptured authorizations excluded), `stripe.paid_charges` | `STRIPE_API_KEY` (restricted key with Charges read) |
| `clarity --days 1..3` | `clarity.sessions`, `clarity.human_sessions`, `clarity.users` | `CLARITY_API_TOKEN` (Settings > Data Export). Clarity allows 10 calls per project per day and only the last 3 days. |
| `appstore --days 7 [--apple-id ID] [--sku SKU]` | `appstore.downloads` (first-time downloads; updates and re-downloads excluded), `appstore.proceeds_<currency>` | `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_PRIVATE_KEY_PATH` (.p8), `ASC_VENDOR_NUMBER`; needs the `openssl` command to sign the token |
| `imap --days 7 [--sent FOLDER]` | `inbox.inbound`, `inbox.unanswered`, `inbox.median_reply_hours` | `IMAP_HOST`, `IMAP_USER`, `IMAP_PASSWORD` (an app password), optional `IMAP_ALIASES`. iCloud: `imap.mail.me.com`, sent folder `Sent Messages`; Gmail: `imap.gmail.com`, `[Gmail]/Sent Mail` |
| `json --url URL --pointer /path --metric NAME --source NAME` | any one number from a JSON API (PostHog, Plausible, a status page) | `--token-env VAR` for a bearer token, `--header-env Name=VAR` for others |
| `relay --metric NAME --value N --source NAME --raw FILE` | a number copied from a tool with no API the script can call, such as an MCP tool | none; stored with `kind: relayed` and the raw file's hash |

Use `--prefix dayglass` to keep products apart, `--dry-run` to fetch without
saving, and `--json` for machine output. Exit codes: 0 collected, 1 collector
error (nothing appended), 2 usage error.

```sh
STRIPE_API_KEY=rk_live_... python3 scripts/collect.py --prefix dayglass stripe --days 7
```

## What this proves, and what it does not

- The checker proves the tracker matches the log, and that the log was not
  edited line by line. It does not prove who wrote the log: anyone who can run
  Python can compute a matching id.
- For evidence an agent cannot fake, run the collectors where the agent cannot
  write: a scheduled CI job that holds the secrets and commits the log as the
  CI bot. [`starters/aplus-collect.yml`](../starters/aplus-collect.yml) does
  this. Review log changes made by anyone other than the bot.
- Relayed values are labeled as relayed. Treat them as weaker evidence.
- A fetched number shows what the source reported in a window. It does not show
  that your change caused it.
