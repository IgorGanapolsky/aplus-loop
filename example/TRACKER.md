# Acme Lint: a fictional worked example

**All observations, grades, dates, and outcomes in this file are invented
teaching data.** The fixture below is self-contained. It demonstrates tracker
behavior, not actual product performance, revenue, or benefits from A+ Loop.

Outcome: check whether the fictional signup flow records conversion events.
Measurement window: two fictional checks, dated 2026-01-05 and 2026-01-12.
Revenue stage: `zero` in the fixture; no real payment record is represented.
See the [rubric](../RUBRIC.md) for scoring conventions.

## Baseline snapshot: 2026-01-05

| # | Item | 2026-01-05 | Evidence | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Product vs comparison fixture | 38 | [F1](#synthetic-fixture): 41 of 60 seeded defects detected; comparison detects 55 | Add the missed defect classes to the test set | product | active |
| 2 | Website first-run clarity | 19 | [F2](#synthetic-fixture): clear pitch, unclear next step, 12 fictional weekly visits | Clarify the first-run call to action | product | active |
| 3 | Channel: newsletter | 14 | [F3](#synthetic-fixture): 3 issues, 41 fictional subscribers, 0 attributed signups | Add a tagged link to the next issue | distribution | active |
| 4 | Channel: video | 4 | [F4](#synthetic-fixture): no channel or output exists | Decide whether the channel supports the stated outcome | distribution | active |
| 5 | Analytics / attribution | 12 | [F5](#synthetic-fixture): tag installed, 0 conversion events recorded | Add the signup event and check a controlled flow | operations | active |
| 6 | Evals and golden datasets | 52 | [F6](#synthetic-fixture): 60-case set, no held-out split | Define a held-out split | operations | active |
| 7 | Agent instruction documents | 45 | [F7](#synthetic-fixture): reviewed instructions contain duplicate sections | Consolidate the duplicated instructions | operations | active |
| 8 | Operator usefulness | 20 | [F8](#synthetic-fixture): 2 fixes claimed; acceptance checks not recorded | Inspect one completed-task claim against its acceptance check | operator | active |
| 9 | Tool: error tracker usage | 3 | [F9](#synthetic-fixture): deliberately retired by the fictional project policy | Keep retired while the project goal is unchanged | tool | retired |

## Synthetic fixture

These entries are the complete fictional source data for both snapshots.
Fixture IDs identify teaching inputs; they are not authenticated receipts.

| ID | Fictional baseline observation | Fictional follow-up observation |
| --- | --- | --- |
| F1 | 41 of 60 seeded defects detected; comparison detects 55 | Unchanged |
| F2 | Clear pitch; next step unclear; 12 weekly visits | Unchanged |
| F3 | 3 issues; 41 subscribers; 0 attributed signups | Unchanged |
| F4 | Channel does not exist; no output | Unchanged |
| F5 | Signup tag installed; 0 conversion events recorded | Signup handler connected; 4 events recorded during a controlled flow |
| F6 | 60 cases; no held-out split | Unchanged |
| F7 | Instructions reviewed; duplicate sections found | Unchanged |
| F8 | 2 fixes claimed; acceptance checks not recorded; no cleared revenue | Unchanged |
| F9 | Error-tracking tool deliberately retired by project policy | Still retired |

## Selected improvement

- **Target:** row 5. The missing event record prevents checking whether the
  fictional signup flow is working. The retired tool is outside the active
  work queue despite its lower grade.
- **Baseline:** F5 records zero events during the baseline check.
- **One change:** connect the signup handler to the existing event recorder.
- **Acceptance check:** a controlled signup flow produces the expected event.
- **Budget:** one change and one verification attempt.
- **Observation:** the fictional follow-up records four events. This supports
  the fixture's event-recording check, not a real increase in users or revenue.
- **Score judgment:** 12 to 13 is **+1 score point**, not a 1% improvement.
  Event count changed from 0 to 4 in the fictional checks; a relative percent
  increase from zero is undefined.
- **Remaining uncertainty:** event uniqueness, accuracy, persistence, and
  whether genuine user sessions would behave the same way.

## Follow-up snapshot: 2026-01-12

The CLI reads this last tracker table. An outcome-log sentence alone would not
update the reported grade; append the changed snapshot as well.

| # | Item | 2026-01-12 | Evidence | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Product vs comparison fixture | 38 | [F1](#synthetic-fixture): 41 of 60 seeded defects detected; comparison detects 55 | Add the missed defect classes to the test set | product | active |
| 2 | Website first-run clarity | 19 | [F2](#synthetic-fixture): clear pitch, unclear next step, 12 fictional weekly visits | Clarify the first-run call to action | product | active |
| 3 | Channel: newsletter | 14 | [F3](#synthetic-fixture): 3 issues, 41 fictional subscribers, 0 attributed signups | Add a tagged link to the next issue | distribution | active |
| 4 | Channel: video | 4 | [F4](#synthetic-fixture): no channel or output exists | Decide whether the channel supports the stated outcome | distribution | active |
| 5 | Analytics / attribution | 13 | [F5](#synthetic-fixture): 4 events recorded after connecting the handler in the controlled flow | Check event uniqueness and persistence | operations | active |
| 6 | Evals and golden datasets | 52 | [F6](#synthetic-fixture): 60-case set, no held-out split | Define a held-out split | operations | active |
| 7 | Agent instruction documents | 45 | [F7](#synthetic-fixture): reviewed instructions contain duplicate sections | Consolidate the duplicated instructions | operations | active |
| 8 | Operator usefulness | 20 | [F8](#synthetic-fixture): 2 fixes claimed; acceptance checks not recorded | Inspect one completed-task claim against its acceptance check | operator | active |
| 9 | Tool: error tracker usage | 3 | [F9](#synthetic-fixture): deliberately retired by the fictional project policy | Keep retired while the project goal is unchanged | tool | retired |

## Try the example

From the repository root:

```sh
python3 scripts/battery.py example/TRACKER.md --strict --revenue-stage zero
```

Expected: snapshot 2 of 2, eight active rows, one retired row, active average
25.6/100, and row 5 scored 13. The retired tool is excluded from candidates.
Passing this check confirms record structure and the supplied score caps;
it does not make the fictional observations real or independently verified.
