# A+ tracker: a fictional outreach cycle with no change, SYNTHETIC DATA

Outcome: a fictional small business gets its first reply to outreach. Unit: replies received from named prospects.
Measurement window: 2026-01-05 to 2026-01-19, one fictional inbox.
Rubric / comparison: RUBRIC.md; the baseline is the first snapshot.
Revenue stage: zero (no cleared revenue at either snapshot).

Every name, number and date below is invented teaching data. The cycle ends
with **no change to the outcome**. That is a complete, honest record: a failed
or flat result is not a missing record.

Stages tracked in the evidence column, in order: drafted, approved, sent,
reply, call, paid. A draft counts as sent only when the sent message is seen
in the outbox, not when it is queued or planned.

## Snapshot 2026-01-05

| # | Item | Grade | Evidence | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Outreach: first reply | 8 | Fictional outbox, 2026-01-05: drafted 5, approved 0, sent 0, replies 0, calls 0, paid 0 | Get the owner's approval on two drafts, then send them | distribution | active |

## Selected improvement

- Target row and why it matters: row 1. Nothing can be answered until a message is sent.
- Baseline and source: fictional outbox, 2026-01-05: drafted 5, approved 0, sent 0, replies 0.
- One authorized change: the fictional owner approves two drafts and sends them. Nothing else changes.
- Acceptance check: after 14 days, count sent messages and replies in the same fictional outbox.
- Time / iteration limit: one change, one count after 14 days.
- Owner and stop condition: the fictional owner; stop at the 14-day count.

## Outcome log

- Date and action: 2026-01-19, counted the fictional outbox after the two approved drafts were sent on 2026-01-06.
- State: outcome observed
- Verdict: failed
- Verification source and exact artifact version: fictional outbox export dated 2026-01-19 (invented).
- Before → after, with unit, window, and sample: sent 0 → 2; replies from named prospects 0 → 0 (14 days, 2 messages).
- Score change, if justified (points, not a claimed percentage): 8 to 10, a 2 point change for sending. The outcome (a reply) did not change.
- What remains unknown: whether the wording, the targets, or the sample size explains no reply; two messages cannot support a conclusion.
- Next decision: send two more with one changed variable, or stop and record why. Do not report the two sends as progress toward replies.

## Snapshot 2026-01-19

| # | Item | Grade | Evidence | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Outreach: first reply | 10 | Fictional outbox, 2026-01-19: drafted 5, approved 2, sent 2, replies 0, calls 0, paid 0 | Change one variable (recipient type or wording) and send two more | distribution | active |

Run:

```sh
python3 scripts/battery.py example/outreach-stages/TRACKER.md --check-cycle --strict --diff --revenue-stage zero
```
