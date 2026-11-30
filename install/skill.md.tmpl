---
name: aplus-loop
description: Check a specific agent progress claim against its evidence, run one bounded improvement cycle, or review an A+ Loop tracker. Use for requests to verify done/shipped/live, improve one outcome, or perform a weekly re-grade. Status and verification requests are read-only.
---

# A+ Loop

Turn a progress claim into a checkable record. Treat the tracker as an index
of claims and evidence. The relevant test artifact, deployment, or provider
record remains authoritative for the underlying fact.

## Locate the project files

Work from the project root. The installer provides:

- `tools/aplus-loop/battery.py`: local validator; no network or model calls.
- `tools/aplus-loop/TRACKER.template.md` and `tools/aplus-loop/RUBRIC.md`.
- `tools/aplus-loop/CYCLE_RECORD.md`: the Markdown completeness contract.
- `TRACKER.md`: the project's record, if created by the user or installer.

In the A+ Loop source checkout, use `scripts/battery.py`,
`TRACKER.template.md`, `RUBRIC.md`, and `docs/CYCLE_RECORD.md` instead.
If dependencies are absent, report the missing path and refer to the repo's
installer. Copying this skill alone is not a complete installation.

## Select the requested mode

**Check / status (read-only).** Inspect the specific claim and only the
relevant row and source. State the observation time, exact artifact/version,
and what the source establishes. Report supported, contradicted, or unknown.
Do not create a tracker, re-grade unrelated rows, change files, or send
messages merely because someone asks for status. A missing tracker does not
prevent a direct source check.

**Improve (one bounded change).** Reuse the user's existing authority and
budget. Read applicable project instructions and check current shared state.
Name the outcome, baseline, measurement window, one change, and acceptance
check before acting. If no budget is given, stop after one change and one
check, within 25 minutes. Do not start a background continuation loop.
Create a tracker from the template only when needed for the requested work
and no record already exists. Choose by outcome impact, not lowest score alone.

Execute the authorized change and check the exact result. Append a dated
snapshot when row data changes; preserve earlier snapshots. Complete the latest Selected improvement and Outcome log sections using the
bundled contract. Identify the target row and artifact version. Keep the
reported verdict separate from structural validation:

```sh
python3 tools/aplus-loop/battery.py TRACKER.md --check-cycle --json
```

**Weekly review.** Re-grade all active relevant rows from fresh evidence,
explain score changes, append a full snapshot, then compare:

```sh
python3 tools/aplus-loop/battery.py TRACKER.md --strict
python3 tools/aplus-loop/battery.py TRACKER.md --diff --strict
```

Add `--revenue-stage zero` only when that stage is established and applicable.
Inspect matched-row changes and changes in the active population separately.

## Evidence and reporting

- Label statements as reported, observed, or reproduced, and link the receipt.
- Preserve unknown grades. Never invent receipts, revenue, users, or results.
- A complete record is not an authenticated outcome. The checker does not
  execute an acceptance check or open evidence links.
- A scheduled job, executed action, merged change, live deployment, and
  customer outcome are different states. Report the state actually observed.
- When the project has a facts collector, add `--facts FILE --max-age-hours 24`
  so stale, undated or contradicted evidence fails. Never hand-type a value the
  collector provides; cite it as `fact:NAME`.
- For money, use the payment provider's authoritative record and relevant
  order, amount, and status; activity counts cannot establish revenue.
  Fetch it with `tools/aplus-loop/collect.py stripe` and run the checker with
  `--evidence-log ... --revenue-from-log` instead of typing a stage.
- Correct unsupported earlier claims explicitly. Append the correction and
  evidence when an update is within the requested mode.
- Report the selected claim or gap, action if any, source, result, and remaining
  uncertainty. End the cycle when the check completes, the budget ends, or an
  actual dependency blocks it. Respect existing spend, messaging, and disclosure limits.
