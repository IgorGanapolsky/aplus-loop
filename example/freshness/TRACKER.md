# A+ tracker: a fictional freshness check, SYNTHETIC DATA

Outcome: a fictional listings page shows only current items. Unit: days since the catalog was refreshed.
Measurement window: one fictional check on 2026-11-30.

Every name, number and date below is invented teaching data. A row can declare
the data it depends on in an optional `Freshness` column:
`source=NAME; as-of=YYYY-MM-DD; max-age-days=N`. `--strict` then fails when the
as-of date is older than the maximum, compared with `--today` (default: your
local date). The checker trusts the as-of date you write; it does not read the
data source.

## Snapshot 2026-11-30

| # | Item | Grade | Evidence | Next move | Category | Status | Freshness |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Listings page: current items | 40 | Fictional page lists 12 items | Refresh the catalog | product | active | source=listings catalog; as-of=2026-11-03; max-age-days=7 |
| 2 | Listings page: layout | 60 | Fictional layout check passed | Keep | product | active | |

Run (expected: exit 1 with a `stale_data` warning on row 1, because the catalog is 27 days old):

```sh
python3 scripts/battery.py example/freshness/TRACKER.md --strict --today 2026-11-30
```

After a fictional refresh, change row 1 to `as-of=2026-11-30` and the same command exits 0.
