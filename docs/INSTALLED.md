# Your first cycle in an installed project

This guide is installed as `tools/aplus-loop/GETTING_STARTED.md`. Run the
commands below from your project root; the original A+ Loop clone is not needed.
Python 3.8+ is required. The validator makes no network requests or model calls; `--run-checks` and
`collect.py` are separate opt-ins that run commands or contact services.
The optional check recorder executes the command you explicitly supply.

## 1. Check the installation

```sh
python3 tools/aplus-loop/battery.py tools/aplus-loop/DEMO.md --strict
```

Expect exit 0, three active rows, and an average of 45.0/100. The demo is
fictional teaching data, not a user result.

To retain an actual run receipt for this demo check:

```sh
python3 tools/aplus-loop/capture_check.py \
  --output .aplus/evidence/demo-check.json \
  --artifact tools/aplus-loop/DEMO.md \
  --artifact tools/aplus-loop/battery.py \
  -- python3 tools/aplus-loop/battery.py tools/aplus-loop/DEMO.md --strict
```

Each receipt path must be new. For your own check, use your actual command and
relevant files; save separate baseline and after receipts. Read the bundled
[check-receipt guide](CHECK_RECEIPTS.md) for timeout, output limits, and local
data handling. This captures an observation; it does not grade an outcome.

To cite numbers the source reported instead of typing them, run
`python3 tools/aplus-loop/collect.py stripe --days 7` (or `clarity`, `appstore`,
`imap`, `json`) and paste the printed `auto:` token into the evidence cell. Add
`--evidence-log .aplus/evidence/metrics.jsonl --require-fetched` to the checker
to flag hand-typed values. See the bundled [evidence guide](EVIDENCE.md).

## 2. Record a baseline before changing anything

Open the project-root `TRACKER.md`. A new tracker starts with one active row.
Fill it for your outcome; add others only when they help a decision. If an
existing tracker has unused template rows, remove those that do not apply.
Keep real prior observations.

Name one outcome, its unit, and the measurement conditions. Choose a check
that directly observes it, such as an existing CLI test. Run that check now
and save the command, output, exit code, observation time, and exact artifact
version in an inspectable local receipt. Record the baseline before editing.
An unassessed grade stays unknown and warns under strict validation; do not
invent a grade to silence the warning.

## 3. Make one bounded change and run the actual check

Fill the Selected improvement section with the target, baseline, one
authorized change, acceptance check, and a work limit. Make the change,
then run the same check against the changed artifact. Save its actual result,
including a failure or blocker. The A+ Loop checker does not run this check
for you unless you declare it in the row's Check column and pass
`--run-checks` ([gates](GATES.md)). A subjective score increase cannot replace it.

## 4. Record the result and validate the record

Complete the Outcome log with the date and action, one state, one verdict,
verification source and artifact version, before/after measurement, and
remaining uncertainty. Append a new snapshot if the assessment changes;
retain the baseline. Use the [template](../TRACKER.template.md),
[rubric](../RUBRIC.md), and [cycle contract](CYCLE_RECORD.md) for reference.

```sh
python3 tools/aplus-loop/battery.py TRACKER.md --check-cycle --strict --json
```

Exit 0 means the requested record and row checks passed. The output still
says `evidence_verification: not_performed`: inspect the actual receipt to
decide whether the result is supported. Complete failed or blocked records
can pass. A blank template fails with exit 1; malformed input or usage exits 2.

With two snapshots, compare the same rows and any population changes:

```sh
python3 tools/aplus-loop/battery.py TRACKER.md --diff --strict
```

## Complete one-row example

**Fictional teaching data:** all observations, dates, scores, receipt names,
and artifact labels below are invented to show a complete record. This is
not a run receipt, independent user result, or business outcome. Copy the
structure, then replace the example with your own evidence. The two tables
track the same single row before and after the illustrative change.

```markdown
# A+ tracker: fictional text-counter example

Date: 2026-01-15
Outcome: Count nonblank input lines correctly in four fixed CLI cases.
Measurement window: Fictional local runs at 10:00 and 10:05 UTC on 2026-01-15; the same four cases once per version.
Rubric / comparison: 40 means the CLI runs but required blank-line cases fail; 60 means all four smoke cases pass, with broader coverage still unassessed. Scores are judgments, not percentages.

All observations and artifact labels in this example are fictional teaching data.

## Baseline snapshot

| # | Item | Grade | Evidence (source + date + observation) | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Nonblank line count | 40 | Fictional baseline receipt, 2026-01-15 10:00 UTC: 2/4 cases pass on teaching-before-v1 | Ignore whitespace-only lines, then rerun the same check | product | active |

## Selected improvement

- Target row and why it matters: Row 1; blank lines inflate the reported count.
- Baseline and source: Fictional baseline receipt for teaching-before-v1: the CLI check exits 1, with 2/4 cases passing.
- One authorized change: Exclude empty and whitespace-only lines from the count.
- Acceptance check: Run the project's four-case CLI check; require exit 0 and expected counts for empty, one-line, blank-only, and mixed input.
- Time / iteration limit: One change and one post-change check, within 25 minutes.
- Owner and stop condition: Example operator; stop after the check and record the actual verdict.

## Completed snapshot

| # | Item | Grade | Evidence (source + date + observation) | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Nonblank line count | 60 | Fictional after receipt, 2026-01-15 10:05 UTC: 4/4 cases pass on teaching-after-v2 | Retain the check; assess broader inputs only if needed | product | active |

## Outcome log

- Date and action: 2026-01-15 10:05 UTC; fictional change excluded blank lines, followed by the same CLI check.
- State: verified
- Verdict: passed
- Verification source and exact artifact version: Fictional after receipt for teaching-after-v2; unchanged check teaching-check-v1; reported exit 0 and 4/4 cases passing.
- Before → after, with unit, window, and sample: Fictional 2/4 → 4/4 passing cases between 10:00 and 10:05 UTC on 2026-01-15; four fixed cases, one run per version.
- Score change, if justified (points, not a claimed percentage): 40 → 60, +20 assessment points under the stated rubric; separate from the measured case count.
- What remains unknown: Other environments, large inputs, Unicode edge cases, and usefulness to independent users have not been assessed in this example.
- Next decision: End this illustrative cycle; retain the baseline and result.
```

## When a check fails: keep it from happening again

A failed or rejected cycle is a lesson about how the agent works. If you use
[ThumbGate](https://thumbgate.ai/?utm_source=aplus-loop&utm_medium=installed-guide&utm_campaign=aplus-loop)
(same maintainer as A+ Loop), record it as a thumbs-down. It can become a rule
checked before the agent's next command; free-tier limits apply:

```sh
npx thumbgate capture --feedback=down \
  --context="Claimed: <the claim>. Check: <the acceptance check>" \
  --what-went-wrong="<what the check showed>" \
  --what-to-change="<the rule the agent should follow>"
```

This step is optional. The A+ Loop record stands on its own without it.
