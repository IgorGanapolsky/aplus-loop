# Your first useful cycle

Use one task in your project: record a baseline, make one bounded change,
run the actual check again, and keep the result. Python 3.8+ is required.
The demo and installer need no account, API key, or model call.
The optional check recorder executes the command you explicitly supply.

## 1. Check the local tool

From the repository root:

```sh
python3 scripts/battery.py example/DEMO.md --strict
```

Expect exit `0`, three active rows, and an active average of 45.0/100.
This confirms that the checker runs on the supplied table. Continue below
to install it and record a task of your own.

### Fixture

The [demo](../example/DEMO.md) contains invented teaching observations about
visits, readers, and validation checks. Its three active grades are 18, 45,
and 72; the retired row's grade of 3 is excluded from the average.
All counts, grades, dates, and outcomes are fictional. This fixture explains
the format and represents no customer result or independently completed cycle.

## 2. Install the complete tools in a project

```sh
python3 scripts/install.py --target "/path/to/your-project" --agent none
```

Replace the path with your project directory. Use `--agent claude`,
`--agent cursor`, or `--agent both` to add an adapter. The installer
creates a starter tracker only when none exists. It
preserves existing instruction files, rejects conflicting A+ Loop files
before writing, and skips identical installed files. It starts no worker.

Switch to your project root and validate the copied demo:

```sh
cd "/path/to/your-project"
python3 tools/aplus-loop/battery.py tools/aplus-loop/DEMO.md --strict
```

The checker, check recorder, template, rubric, demo, license, and guides are copied into
`tools/aplus-loop/`; the selected agent adapter is placed in its native location.
The tools continue to work independently of the original clone. Continue with
`tools/aplus-loop/GETTING_STARTED.md` inside your project, or read the same
[installed-project guide here](INSTALLED.md).

## 3. Choose one outcome and record the baseline

**A new tracker starts with one relevant active row.** Fill it for your outcome
and add others only when they help a decision. If an existing tracker has
unused template rows, remove those that do not apply; preserve real earlier
observations. An internal code improvement does not need a distribution row.
For each relevant row,
supply an assessed grade or mark it unknown, identify the source and
observation time, and name the next action.
An unknown grade is excluded from the average and warns under strict checks.
Do not invent a score to make validation pass.

Choose one outcome that an existing check can observe directly; start with one relevant row. If you cannot name the baseline and check, choose a smaller outcome.

Use a concrete outcome such as “both strict CLI modes reject this invalid
input” or “a new reader can complete the first task without assistance.”
Record the baseline and conditions before making the change.
The optional [check recorder](CHECK_RECEIPTS.md) retains actual command output,
exit codes, timing, and named file hashes. Use separate new receipt paths for
the baseline and after check; review the evidence before recording a verdict.
The installed guide includes a [complete one-row teaching example](INSTALLED.md#complete-one-row-example).
Its observations are fictional; use your own executed check and recorded
result when completing a real cycle.

## 4. Make one bounded change and run its acceptance check

Define the check before acting. Use the existing project authority and budget.
For example, changing installation instructions is useful only when a fresh
project can follow them successfully. Record what actually happened, the
artifact version, observation window, and any remaining uncertainty.

A failed or blocked attempt is still a result worth recording. Preserve it.
Do not replace an acceptance check with a subjective score increase.

## 5. Complete the cycle record

Fill the Selected improvement and Outcome log sections in `TRACKER.md`.
The installed `tools/aplus-loop/CYCLE_RECORD.md` (or [contract here](CYCLE_RECORD.md))
explains the required fields and the boundary between recorded and checked facts.

```sh
python3 tools/aplus-loop/battery.py TRACKER.md --check-cycle --json
```

The result distinguishes **record complete** from what the **reported state and verdict** claim.
It also states that evidence verification was not performed by the checker.
This command checks the written record; it does not execute the acceptance
check or open evidence references.
A complete record can report passed, failed, blocked, or unknown.

Add `--strict` when you also want complete assessed rows and the applicable
row-validation rules enforced. The blank template should fail either check.

## 6. Append a snapshot when the assessment changes

Preserve prior snapshots. Append a new Selected improvement and Outcome log
for a new attempt, identifying its target and exact artifact. The checker
selects the latest sections and does not authenticate snapshot versions.
For a weekly review, re-grade the active rows and compare:

```sh
python3 tools/aplus-loop/battery.py TRACKER.md --diff --strict
```

Compare the same active, graded rows separately from items entering or leaving
the population. An average can change merely because a new row was added.
A score point is not a measured percentage improvement.

| Exit code | Meaning |
| --- | --- |
| 0 | Requested checks passed; a complete record is not proof of an outcome. |
| 1 | Cycle record is incomplete, or strict row validation found warnings. |
| 2 | Usage, file, table, or cycle-format error. |

Ordinary row warnings are nonfatal without `--strict`; cycle incompleteness
is fatal whenever `--check-cycle` is requested. Complete blocked or failed
records can exit 0 because the check concerns the record, not task success.

## Optional: reproduce the historical checker bug

From the original A+ Loop source checkout:

```sh
python3 example/strict-fix/reproduce.py
```

The checker should reject the deliberately invalid fixture in both modes:
`summary=1, diff=1`. The reproduction script exits 0 when that happens.
[Read the case](../example/strict-fix/CASE.md) for the vendored pre-fix checker,
the command that reproduces its historical mismatch, and the exact scope of
the result. The original patch and CI history are not available in the
recreated repository; the baseline and current checker can both be run locally.

This is an optional engineering example. Your own cycle uses your own
baseline, actual acceptance check, and recorded result.

## Share what happened

If you have permission to publish the evidence, use
[Share a cycle](https://github.com/IgorGanapolsky/aplus-loop/issues/new?template=share-a-cycle.md).
Include time to the first useful result, anything that required help, the
actual check and result, and whether you chose to run another cycle.
