# Private data snapshots

This page describes a design pattern only. It does not configure or start a job.

## Data boundary

A separately run local job may fetch or compute a value and write a snapshot. Record the value, its source, the exact command and query used, and an ISO 8601 timestamp with a timezone. Keep the job and any source credentials outside the checker and public repository.

A local snapshot validator can read the supplied snapshot and a declared shape, then check that the timestamp is within the row's `max_age`. The checker makes no network calls or model calls and needs no credentials. A fresh, correctly shaped snapshot proves only recency and shape. It does not prove honesty or upstream correctness; any writer with access to the snapshot can falsify it.

Any command execution requires an explicit allowlist, a timeout, and explicit opt-in. A tracker or snapshot must never cause commands to run by itself.

## Current tracker support

The repository tracker uses the columns `#`, `Item`, `Grade`, `Evidence`, `Next move`, `Category`, and `Status` (see [`TRACKER.template.md`](../TRACKER.template.md)). The existing `scripts/battery.py` checker validates that Markdown tracker format; it does not recognize `source` or `max_age` fields or validate arbitrary snapshot files. The policy rows below are illustrative metadata for a separate local validator, not tracker syntax currently supported by this project or an existing feature. Do not expect the repository checker to enforce snapshot freshness.

## Fictional example

Every number, quantity, price, age, value, and timestamp below is fictional teaching data. The command and query are also fictional examples, not instructions to access an account.

Fictional positions snapshot:

```json
{
  "value": {"fictional_daily_figure": 35},
  "positions": [
    {"label": "fictional item A", "quantity": 2, "fictional_price": 10},
    {"label": "fictional item B", "quantity": 3, "fictional_price": 5}
  ],
  "source": "fictional local fixture: fixtures/fictional_positions.csv",
  "command": "python3 local_snapshot_job.py --input fixtures/fictional_positions.csv --output snapshots/fictional_daily.json",
  "query": "SELECT label, quantity, fictional_price FROM fictional_positions_fixture ORDER BY label;",
  "timestamp": "2026-01-12T12:00:00Z"
}
```

The fictional daily figure is computed as `(2 × 10) + (3 × 5) = 35` fictional units.

Illustrative policy records below use `source` and `max_age_seconds`; they are not tracker rows supported by this project. A separate validator checks them at the stated fictional evaluation time:

| Example | Source | Max age | Snapshot timestamp | Result |
| -- | -- | --: | -- | -- |
| Fresh | `snapshots/fictional_daily.json` | 900 fictional seconds | `2026-01-12T12:00:00Z`; evaluated at `2026-01-12T12:05:00Z` (300 fictional seconds old) | Pass: within age limit and declared shape |
| Stale | `snapshots/fictional_daily.json` | 900 fictional seconds | `2026-01-12T11:00:00Z`; evaluated at `2026-01-12T12:05:00Z` (3,900 fictional seconds old) | Fail: older than age limit |
