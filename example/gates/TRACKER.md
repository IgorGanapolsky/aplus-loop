# Gates example: fictional data project

**Synthetic.** The data file, rule and grades are invented teaching inputs.
Run from this directory, with a fixed clock so the result is reproducible:

```sh
python3 ../../scripts/battery.py TRACKER.md --strict --run-checks --now 2026-11-30T12:00:00Z
```

Expected: 3 of 3 gates pass. With `--now 2026-12-10T00:00:00Z` the freshness
gate fails (the data is 12.8 days old; the limit is 7d) and the exit code is 1.

| # | Item | Grade | Evidence | Next move | Check | Freshness | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Data catalog freshness | 60 | data.json generated_at 2026-11-27 | Keep the daily refresh running | | `json:data.json#generated_at <= 7d` | active |
| 2 | Data parses | 70 | Rule in AGENTS.md § Data pre-merge gate | Keep the rule's command green | agents:#data-pre-merge-gate | | active |
| 3 | Row count is positive | 55 | 3 rows in data.json | Add a schema check | `python3 -c "import json, sys; sys.exit(0 if json.load(open('data.json'))['rows'] > 0 else 1)"` | | active |
