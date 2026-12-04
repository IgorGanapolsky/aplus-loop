# Learning from shared cycles

The learning target is **five independent people completing a first cycle, with two of those people voluntarily completing another**. This is a target, not a result. Review [shared cycles](https://github.com/IgorGanapolsky/aplus-loop/issues?q=is%3Aissue+label%3Acycle) by hand; no telemetry, identity documents, or new tracking service are needed. Missing public reports do not establish that nobody uses the project.

## What counts

| Classification | Review rule |
|---|---|
| Independent first cycle | A person outside the maintainer/internal team chooses a real task of their own and completes the cycle below. Agent-assisted use is eligible; work performed by the maintainer or an internal agent on someone's behalf is an internal trial. |
| Voluntary repeat user | The same eligible person chooses to complete a distinct second cycle, links the first, and states that the decision to repeat was theirs. A promise to return or rerunning the same check is insufficient. |
| Maintainer/internal trial | Useful engineering evidence, recorded separately from independent use. |
| Synthetic example or reproduction practice | Useful for learning the format or checking setup; running a supplied example alone is not an independent cycle on the person's own work. |
| Unknown | Independence, identity continuity, execution, or evidence is unresolved. Preserve the uncertainty rather than assigning a favorable category. |

A completed cycle has a baseline and source, one bounded change actually made, an acceptance check actually run against an identified artifact, and the observed result with its date and remaining uncertainty. A failed check can complete a cycle. A blocked attempt before the change or check, or an unknown execution status, remains an attempt. Unknown broader impact does not invalidate an otherwise evidenced local result.

The [record checker](/IgorGanapolsky/aplus-loop/blob/main/docs/CYCLE_RECORD.md) checks supplied fields. Its successful exit alone establishes neither execution nor completion of real work.

## Review evidence without inflating it

| Evidence label | What the reviewer can say |
|---|---|
| Reported | The author supplied the account; the underlying receipt has not been checked. |
| Observed | The reviewer inspected the primary receipt tied to the stated artifact, date, environment, check, and result. This does not establish broader impact or causality. |
| Reproduced | The reviewer reran the relevant check on the identified artifact and recorded their command, environment, time, and result. This verifies only the conditions reproduced. For performance claims, keep the benchmark command or script in the repository; record the build type, environment, and number of runs. Compare like-for-like builds and report run-to-run results or variation, not only the best result. |
| Unknown or contradicted | Required evidence is missing, inaccessible, inconsistent, or conflicts with the claim. State the gap; do not count it as a supported completion. |

Use evidence-reviewed independent completions for the target; keep solely reported completions separate and labeled. Independence is declared by the participant, not authenticated by the checker. When it is unclear, leave it unknown. Private evidence can remain private; no one needs to publish it to make a report useful.

## Dedupe and leave a small review receipt

Count each person once for a first cycle and once for voluntary repeat use. Use their public handle and linked prior cycle for continuity; do not collect real names. Multiple issues, cross-posts, edits, and reruns of the same cycle are one cycle. If two accounts may represent one person, leave the duplicate unresolved rather than counting both. A repeat needs a distinct bounded change and its own executed check, not another copy of the first receipt.

Leave a brief review comment on the existing issue: classification; first/repeat and prior link; evidence label and receipt; completion status and check verdict; count decision and reason; reviewer and date. Record measured time to first useful result and friction when volunteered; missing timing is `not measured`, not zero. Revisit a count only when new evidence changes it. Publish any totals with the review date and source issue links so readers can distinguish the target from the observations.
