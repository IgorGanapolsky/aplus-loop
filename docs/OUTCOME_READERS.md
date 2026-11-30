# Read the outcome from its source

A tracker row that says "0 paid orders" is only as good as the person who
typed it. `outcome_reader.py` reads the number from the source of record and
saves a receipt you can cite. It needs Python 3.8+ and no third-party package.

## Stripe: paid orders and the checkout funnel

Create a **restricted** Stripe key with read access to Checkout Sessions and
Charges, and keep it in your shell or secret manager, never in the tracker.

```sh
export STRIPE_API_KEY=rk_live_...   # read-only restricted key
python3 scripts/outcome_reader.py stripe --days 7 \
  --output .aplus/evidence/stripe-2026-11-30.json
```

The receipt counts, for the window:

| Field | Meaning |
| --- | --- |
| `checkout_sessions_started` | Checkout Sessions created |
| `checkout_sessions_with_email` | Sessions where the buyer entered an email |
| `checkout_sessions_completed` / `_paid` | Sessions that finished / were paid |
| `charges_succeeded_not_fully_refunded` | Succeeded charges, minus full refunds |
| `net_amount_minor_units_by_currency` | Their amount minus partial refunds, in cents for USD |
| `stage_supported` | `first-dollar` if at least one such charge exists, otherwise `zero` |

Use `--since 2026-11-01 --until 2026-12-01` (UTC days, end exclusive) for a
fixed window. A succeeded charge can still be refunded or disputed after the
fetch; a later reading shows that, an earlier receipt does not.

## Let the reading set the revenue stage

Pass the receipt to the checker instead of typing a stage:

```sh
python3 scripts/battery.py TRACKER.md --strict --revenue-receipt .aplus/evidence/stripe-2026-11-30.json
```

Without `--revenue-stage`, the stage comes from the receipt and the rubric caps
apply to it. With `--revenue-stage`, a claimed stage above what the receipt
supports is **contradicted**: the checker prints why and exits 1, with or
without `--strict`. One reading can support `zero` or `first-dollar` only;
`recurring` and `target` need more than one window, so the checker never
derives them.

## Any JSON endpoint: traffic, signups, your own stats

```sh
export STATS_TOKEN=...   # if the endpoint needs a bearer token
python3 scripts/outcome_reader.py json \
  --url "https://example.com/api/stats?days=1" --auth-env STATS_TOKEN \
  --field visitors=data.visitors --field pricing_views=data.pages.pricing \
  --output .aplus/evidence/traffic-2026-11-30.json
```

`--field name=dotted.path` picks a number out of the response; use list
indexes as path parts (`0.information.0.totalSessionCount`). Only HTTPS is
accepted. Query values whose names look secret (`token`, `key`, `sig`...) are
replaced with `REDACTED` in the receipt, and the bearer token is never stored.

## Limits

- A reading shows what the source returned at fetch time. It does not explain
  why a number moved, and it does not authenticate the source.
- Lists stop after 50 pages (5,000 objects); the receipt then says the counts
  are lower bounds.
- Exit codes: 0 saved, 1 the source could not be read (nothing is saved), 2
  usage error or the receipt already exists. Receipts are never overwritten.
- Receipts can hold business data. They stay local; `.aplus/evidence/` is in
  this repository's `.gitignore`.
