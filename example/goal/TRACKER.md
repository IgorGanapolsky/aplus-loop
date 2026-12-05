# A+ tracker: support reply time (fictional teaching data)

Date: 2026-12-01
Outcome: cut the median first-reply time to under 4 hours
Measurement window: 2026-11-01 to 2026-12-01, 40 conversations
Rubric / comparison: project rubric; the November median as the baseline

## Goal

- Metric: median hours to first reply
- Baseline: 9.5, inbox export 2026-11-01
- Current: 5.5, inbox export 2026-12-01
- Target: 4
- Window: trailing 30 days

| # | Item | Grade | Evidence (source + date + observation) | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | First-reply time | 55 | inbox export 2026-12-01, median 5.5h over 40 conversations | Triage template for the two slowest queues | operations | active |

## Selected improvement

- Target row and why it matters: row 1; reply time is the stated outcome
- Baseline and source: median 9.5h, inbox export 2026-11-01
- One authorized change: a saved triage template for the two slowest queues
- Acceptance check: the 2026-12-01 inbox export shows a median below 6h
- Time / iteration limit: one week, one template
- Owner and stop condition: support lead; stop if the median rises three days running

## Outcome log

- Date and action: 2026-12-01, template in use since 2026-11-08
- State: outcome observed
- Verdict: passed
- Verification source and exact artifact version: inbox export reply-report-2026-12-01.csv
- Before → after, with unit, window, and sample: median 9.5h → 5.5h, 40 conversations, 30 days
- Score change, if justified: 40 → 55 (+15 points)
- What remains unknown: weekend coverage is still unmeasured
- Next decision: keep the template; measure weekends next

Every name and number on this page is invented teaching data, not a user outcome.
