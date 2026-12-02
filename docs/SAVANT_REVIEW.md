# Weekly whole-repo review with SubQ Savant

`scripts/savant_review.py` sends a repository's source code to SubQ Savant
(`subq-savant-1.4`, 4M-token context) in one request and keeps one GitHub
issue, **Savant review**, up to date with what it finds. It never blocks a
merge and never fails CI. Policy, cost limits and the quality gate are in the
[design](designs/2026-12-02-savant-review/design.md).

## Set it up in a repo

1. Add an Actions secret `SUBQ_API_KEY` with a SubQ API key. Without it the
   run records `skipped` and stops.
2. Copy [`starters/savant-review.yml`](../starters/savant-review.yml) to
   `.github/workflows/savant-review.yml`.
3. Fill the pin: `SAVANT_COMMIT` is an aplus-loop commit and `SAVANT_SHA256`
   is `sha256sum scripts/savant_review.py` at that commit.
4. Pick a cron minute and hour that no other repo on the same key uses.
5. For a repo over the budget (1.5M estimated tokens by default), add
   `--core 'src/*'` for the files that must go every week; the rest rotates
   in weekly slices. `--include`, `--exclude` and `--max-input-tokens` narrow
   it further.

## Check what would be sent

```
python savant_review.py run --root . --dry-run --out /tmp/savant
```

`/tmp/savant/savant-metrics.json` lists every file under `sent` and every
withheld file with its reason under `files_dropped`. Only tracked source and
docs files go. Data files (`.json` except `package.json`, `.jsonl`, `.csv`,
databases, media), secret-shaped names and directories such as
`recordings/` never go, and token-shaped strings are redacted.

## Read the issue

* **Line 1** is the status: findings, how many have a confirmed citation,
  cost, tokens and time. A failed run (no key, no credit, SubQ down) changes
  only this line and keeps the last good report; after three failures in a
  row it adds one comment.
* **Citation rate** is the share of findings whose quoted code really is at
  the cited lines. Findings marked **citation not found** may be invented.
  Check those first or skip them.
* The run's metrics, report and raw findings are also in the workflow's
  artifact and job summary.

In aplus-loop a monthly **Savant eval** plants five operator flips and counts
how many come back at the right line (recall).
