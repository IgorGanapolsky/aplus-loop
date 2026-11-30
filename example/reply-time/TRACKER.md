# A+ tracker: a fictional reply-time cycle, SYNTHETIC DATA

Outcome: a fictional small business answers new sales leads faster. Unit: median hours from lead received to first reply.
Measurement window: two fictional weeks, 2026-01-05 to 2026-01-18, every lead logged in the fictional inbox.
Rubric / comparison: RUBRIC.md; the baseline is the first week's log.
Revenue stage: zero (no cleared revenue at either snapshot).

Every name, number, date and result below is invented to show how a
non-code metric fits the loop. It is not a customer, revenue, adoption or
efficacy result. It shows one cycle: record a baseline, change one thing,
re-measure, and say what is still unknown.

## Snapshot 2026-01-05

| # | Item | Grade | Evidence | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Operations: lead reply time | 25 | Fictional inbox log, week of 2026-01-05: 12 leads, median first reply 26 hours, 5 of 12 answered within 24 hours | Reply to every lead the same working day | operations | active |

## Selected improvement

- Target row and why it matters: row 1. Slow replies are the largest visible gap in the fictional lead log.
- Baseline and source: fictional inbox log, week of 2026-01-05: 12 leads, median first reply 26 hours, 5 of 12 answered within 24 hours.
- One authorized change: check the inbox at 9:00 and 15:00 on working days and reply to each new lead then. Nothing else changes.
- Acceptance check: re-read the same inbox log for the week of 2026-01-12 and count leads answered within 24 hours.
- Time / iteration limit: one week, one change, one re-measurement.
- Owner and stop condition: the fictional owner; stop after the second week's count, whatever the result.

## Outcome log

- Date and action: 2026-01-18, counted the week of 2026-01-12 from the same fictional inbox log.
- State: outcome observed
- Verdict: passed
- Verification source and exact artifact version: fictional inbox log, export dated 2026-01-18 (invented).
- Before → after, with unit, window, and sample: median hours to first reply 26 → 9 (one week each); leads answered within 24 hours 5 of 12 → 9 of 10 (12 and 10 leads).
- Score change, if justified (points, not a claimed percentage): 25 to 40, a 15 point change. The sample is small and the lead count differs between weeks.
- What remains unknown: whether the change caused the gain (the weeks may differ in lead type or volume), whether it holds beyond one week, and whether faster replies lead to sales.
- Next decision: keep the schedule for two more weeks before judging the effect on sales.

## Snapshot 2026-01-18

| # | Item | Grade | Evidence | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Operations: lead reply time | 40 | Fictional inbox log, week of 2026-01-12: 10 leads, median first reply 9 hours, 9 of 10 answered within 24 hours | Hold the schedule two more weeks and count lead outcomes | operations | active |

Run:

```sh
python3 scripts/battery.py example/reply-time/TRACKER.md --check-cycle --strict --diff --revenue-stage zero
```
