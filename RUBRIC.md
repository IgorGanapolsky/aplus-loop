# Rubric: explain the number

A grade is a reasoned assessment, not a measured percentile or an independently
certified result. Name the outcome, relevant comparison, evidence date, and
criteria. Use the same criteria when comparing two snapshots.

| Grade | Observable interpretation |
| --- | --- |
| 1–9 | Known absence or major failure, supported by a check. |
| 10–19 | Some verified activity, with large gaps in the intended outcome. |
| 20–39 | A working element exists, but important acceptance criteria fail. |
| 40–59 | Core behavior works; material quality or outcome gaps remain. |
| 60–79 | Most named criteria pass; specific, evidenced weaknesses remain. |
| 80–94 | Nearly all demanding criteria pass under the stated conditions. |
| 95–100 | The defined bar is met with strong, repeatable evidence. List remaining uncertainty. |

**Unknown is not zero.** Leave a grade blank or use `unknown` when it has not
been assessed. The tool reports it as ungraded and excludes it from the average.
Do not turn an unavailable receipt into a verified claim that nothing happened.
An active ungraded row fails strict validation until the missing assessment is
resolved or the row is explicitly paused with a reason.

## Commercial revenue caps

For a commercial goal, activity must not substitute for received revenue. Use
one explicit revenue stage and a dated, independently checkable revenue record.
The following caps are this framework's convention, not an industry benchmark:

| Verified stage | Distribution, marketing, monetization cap | Operator cap |
| --- | --- | --- |
| `zero` | 19 | 25 |
| `first-dollar` | 39 | No additional cap |
| `recurring` | 59 | No additional cap |
| `target` | No additional cap | No additional cap |

Specify `--revenue-stage` to check these caps. Categories are `product`,
`distribution`, `marketing`, `monetization`, `operations`, `operator`, and
`tool`. Other categories have no commercial cap. Missing categories are reported
when a revenue stage is supplied; the tool does not guess from the item's name.
The stage is supplied by the operator: the script cannot verify bank or payment
records, refunds, attribution, recurring status, or target achievement.

For an open-source, educational, or internal workflow, choose an outcome suited
to that purpose and omit `--revenue-stage`. Do not manufacture revenue to make a
noncommercial project fit the commercial convention.

`--ceiling` is a descriptive low-score threshold, default 19. It counts active,
graded rows at or below that threshold. It does **not** establish which rows are
subject to a commercial cap.

## Evidence and active work

Evidence should identify an inspectable artifact or source, its observation
date, the measurement window, and what it proves. Text such as `unknown`, `TBD`,
or `not checked` is not a completed evidence record. The validator can recognize
missing fields and common placeholders; a person or authorized verifier must
still inspect the source.

An active row may declare the data it depends on in an optional `Freshness`
column: `source=NAME; as-of=YYYY-MM-DD; max-age-days=N`. `--strict` warns when the
as-of date is older than the maximum (checked against `--today`, default the
local date) or the cell is malformed. The checker compares dates offline; it
trusts the as-of date and does not read the source.

Use `Status` to distinguish `active`, `paused`, `retired`, and `out-of-scope`.
An omitted status means active for compatibility with older trackers. Explain
why an item is inactive. Inactive items stay in the record but do not enter the
active average or candidate list. Do not mark a live failure retired to hide it.

Low grades identify candidates. Select the next action by its likely effect on
the stated outcome, your ability to act, and the available evidence. Do not
mechanically work the lowest score or restart a deliberately retired channel.

## Re-grading and measured change

Append a dated table for each full re-grade; the CLI summarizes the **last
recognized table in file order**. It does not infer chronology from dates.
Keep each snapshot's row identifiers unique. A history table should follow the
same tracker headers; ordinary log tables use different headers.

Every changed grade needs a reason and evidence. Keep the prior value. A move
from 40 to 41 is **+1 score point**, not +1% revenue, speed, or quality. If an
actual measured outcome changes, record its unit, baseline, new value, sample
size, window, and source. A percentage change from a zero baseline is undefined;
report the absolute change instead. A before/after comparison alone does not
establish that your intervention caused the result.

## Score anchors

Grades need observable anchors, or a one-point move means whatever the
grader felt that day. Use these per category; a move upward requires the
evidence named, not more activity.

| Category | ~10 | ~30 | ~60 | ~90 |
| --- | --- | --- | --- | --- |
| Product | Exists; the core job is unproven | Core job completes with human rescue | Core job completes unaided for observed users; known gaps listed | Independent users complete the job repeatedly; failures are rare and measured |
| Distribution | Presence without output (an account, a page) | Output ships; no response traced to it | Output produces traced trials on a repeatable cadence | A channel reliably produces trials; cost per trial is known |
| Monetization | No cleared revenue | First cleared payment, not yet repeated | Revenue repeats across periods | Revenue is predictable and tied to a named driver |
| Operations | Checks are manual or absent | Some automated checks; failures found by users | Checks catch most failures before users; recovery is routine | Failures are detected, contained, and reviewed without heroics |
| Operator | Claims routinely outrun evidence | Output usable after heavy rework | Output accepted with light review; claims labeled | Output and claims both hold up under independent checking |
| Tool | Installed, unused, or bypassed | Used for part of the job; limits unknown | Used as designed; limits documented | Load-bearing and boring: relied on, tested, and replaced only on evidence |

A grade is a judgment tied to evidence, never a percentile. When the
population of tracked rows changes, compare matched rows (the tool's
`--diff` reports both) — an average that moves because scope changed is
not an improvement or a decline.
