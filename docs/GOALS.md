# Name the goal and track progress to it

A tracker says where each item stands. A **goal record** says what the whole
loop is for: one metric that stands for the outcome, where it started, where
it is now, and where it should end. Adapted from LangChain's LangSmith Engine
Goals, where an objective is defined once and every improvement is measured
against its metric:
<https://www.langchain.com/blog/goal-oriented-agent-improvement-langsmith-engine>

## Record

Add one optional `## Goal` section to the tracker:

```markdown
## Goal

- Metric: median hours to first reply
- Baseline: 9.5, inbox export 2026-11-01
- Current: 5.5, inbox export 2026-12-01
- Target: 4
- Window: trailing 30 days
```

The checker reports it in the text output and as `goal` in the JSON report:

```text
goal:         median hours to first reply: 5.5 of 4 (not met), 72.7% of the way from baseline 9.5
```

Progress is measured from the baseline toward the target, so a goal whose
target is below its baseline (reply time, cost, error rate) reads correctly.
Without a baseline, progress is the current value as a percentage of the
target and assumes higher is better. A current value with no number stays
`unknown`; it is never treated as zero.

`--strict` fails an incomplete goal record: a `## Goal` section needs a real
`Metric:`, `Current:`, and `Target:` (`missing_goal_metric`,
`missing_goal_current`, `missing_goal_target`). Trackers without a Goal
section are unchanged.

Re-grade the goal with each cycle: update `Current:` (with its source and
date) or append a new dated `## Goal` section. Like snapshots, the checker
reads the last one in file order.

Try the fictional example:

```sh
python3 scripts/battery.py example/goal/TRACKER.md --strict --check-cycle
```

## When the metric is not recorded yet

The Engine post's second lesson: if the outcome is not measured anywhere,
instrument for it before comparing anything. In A+ Loop terms, do not fill
`Current:` from memory. Record the goal with the metric named and the current
value unknown, and let the first cycle's change be the measurement itself —
a query, an export, or a `collect.py` source — with its receipt as the
baseline. For machine-collected goals, prefer the [`--facts` goal
block](VERIFIED_FACTS.md), which compares a collected fact against its target
and fails when the fact is missing; the `## Goal` section reads supplied text
and cannot check it.

## Limits

- The values are read as written. Nothing here checks them against a source
  of truth; a goal line is a claim like any other cell.
- One goal per check: the last `## Goal` section in file order is read.
  Per-area metrics belong in the rows' evidence or in a facts file.
- The first number in each field is the value; write it first
  (`Current: 5.5, inbox export 2026-12-01`).
- A met or unmet goal says nothing about why. The before/after comparison in
  a cycle record does not establish that your change caused the movement.
