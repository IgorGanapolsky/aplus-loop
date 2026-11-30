# Verify claims against the system of record

A tracker row is only as good as its evidence, and the default checker reads
the evidence text without testing it. Two options close that gap. Both are
stdlib only, make no network calls, and fail with exit 1 even without `--strict`.

```sh
python3 scripts/battery.py TRACKER.md --strict \
  --facts facts.json --max-age-hours 24
```

## `--max-age-hours H`: freshness

Each active row is dated by the newest date or datetime in its Evidence cell
(`2026-11-30`, `2026-11-30T17:28Z`, `2026-11-30 12:30-05:00`). A bare date
counts as the end of that UTC day. With `--facts`, a row that cites `fact:NAME`
is also dated by those facts' `observed_at`, so a scheduled collector keeps
machine-backed rows fresh without hand re-dating. The row fails when:

- `stale_evidence`: the newest date is more than `H` hours before the check time;
- `undated_evidence`: the evidence has no date, so its age is unknown;
- `future_evidence`: the date is more than an hour after the check time.

With `--facts`, the facts file's `generated_at` and every fact's `observed_at`
must also be within `H` hours. Use `--now ISO` for reproducible checks.

## `--facts FILE`: machine-collected facts

A script you own reads the system of record (a broker, payment provider,
database, CI API) and writes a JSON file. People never type these values.

```json
{
  "generated_at": "2026-11-30T16:00:00Z",
  "source": "who collected this and from where",
  "facts": {
    "provider_pnl_usd": {"value": -152.0, "unit": "USD", "observed_at": "2026-11-30T16:00:00Z"},
    "ledger_pnl_usd": 81.0
  },
  "checks": [
    {"name": "ledger matches provider", "left": "ledger_pnl_usd", "right": "provider_pnl_usd", "tolerance": 150}
  ],
  "goal": {"name": "net USD/day vs target", "fact": "net_usd_per_day_30d", "target": 300, "unit": "USD/day"}
}
```

| Rule | Failure code |
| --- | --- |
| `abs(left - right)` (unrounded) exceeds `tolerance` | `check_contradicted` |
| A compared fact is missing or `null` | `check_unknown` |
| An active row cites `fact:NAME` that has no numeric value | `fact_missing` |
| The goal fact or target is missing | `goal_unknown` |
| `generated_at` is missing or invalid | `facts_undated` |
| `generated_at` is more than an hour in the future | `facts_future` |
| A fact's `observed_at` is not a valid date | `fact_undated` |
| A fact's `observed_at` is more than an hour in the future | `fact_future` |
| With `--max-age-hours`, `generated_at` or a fact is older than the limit | `facts_stale`, `fact_stale` |

A goal below target is reported (`not met`, gap, progress percent) but is not
a failure: missing the target is the measurement, not a broken record.
`null` stays unknown; it is never treated as zero.

Cite facts from rows with `fact:NAME` in the Evidence cell, so the reader sees
which machine value backs the grade. The JSON report adds `freshness`,
`verification` and `verification_failures`.

## Limits

The checker trusts the facts file as written. Its value depends on the
collector reading the authoritative source with read-only credentials and
recording when it did. Keep collectors in your project, not in this repo.
The [synthetic example](https://github.com/IgorGanapolsky/aplus-loop/tree/main/example/verified-facts) shows a contradicted check.
