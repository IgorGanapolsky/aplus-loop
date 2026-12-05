<p align="center">
  <img src="docs/assets/hero.svg" alt="The A+ Loop: evidence, grade, improve, verify. Turn an agent's claims into an improvement you can check." width="100%">
</p>

<p align="center">
  <a href="https://github.com/IgorGanapolsky/aplus-loop/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/IgorGanapolsky/aplus-loop/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-74d4a5?style=flat-square"></a>
  <img alt="Python 3.8 or newer" src="https://img.shields.io/badge/python-3.8%2B-82b7f4?style=flat-square">
  <img alt="No third-party runtime dependencies" src="https://img.shields.io/badge/runtime_dependencies-0-e2cd95?style=flat-square">
</p>

# The A+ Loop

**Turn an agent's “done” into an improvement you can verify.**

Record a baseline, make one bounded change, and check the result. A+ Loop
keeps the claim, evidence, and next decision in Markdown, with a small Python
checker and optional Claude Code / Cursor adapters.

[**Run the first check ↓**](#run-the-first-check) · [Install in your project](#install-in-your-project) · [Read the public case](example/strict-fix/CASE.md)

## Run the first check

Requires **Python 3.8+** and Git. Confirm the local checker works, then use it
on one task in your project. These commands need no account, API key, model
call, or third-party package.

```sh
git clone https://github.com/IgorGanapolsky/aplus-loop.git
cd aplus-loop
python3 scripts/battery.py example/DEMO.md --strict
```

The command exits `0`. Its output includes:

```text
rows:         3 active, 1 inactive
lines graded: 3 active (0 ungraded)
average:      45.0/100
```

The demo uses [fictional teaching data](docs/FIRST_RUN.md#fixture), with active
grades of 18, 45, and 72. This checks the supplied table; it is not your own
completed cycle. Continue below to install the tools and record a real task.

## Install in your project

From this checkout, replace the path with your project directory:

```sh
python3 scripts/install.py --target "/path/to/your-project" --agent none
```

Use `--agent claude`, `--agent cursor`, or `--agent both` to add an adapter.
The installer copies the checker, optional check recorder, demo, template,
rubric, guides, license, and selected adapters. It makes no network requests
and starts no agent or background job.

A starter `TRACKER.md` is created only if absent. Existing trackers and
project instruction files are preserved. Conflicting A+ Loop files stop the
installation before writing; an identical installation is a no-op. For an
upgrade, compare changed files explicitly instead of overwriting custom rules.

Switch to your project and check the installed copy:

```sh
cd "/path/to/your-project"
python3 tools/aplus-loop/battery.py tools/aplus-loop/DEMO.md --strict
```

Open your project-root `TRACKER.md` and choose **one outcome**. Record a baseline,
make one bounded change, and run the same acceptance check again. Fill the
Selected improvement and Outcome log with what actually happened. The
[first-cycle walkthrough](docs/FIRST_RUN.md) explains each step;
`tools/aplus-loop/GETTING_STARTED.md` includes a complete fictional one-row
example to show the structure.

Then validate your completed record:

```sh
python3 tools/aplus-loop/battery.py TRACKER.md --check-cycle --json
```

An untouched template exits `1` because its cycle is incomplete. A complete
record can report a failed, blocked, or unknown result and still pass this
completeness check. Add `--strict` to enforce the row rules too; keep an
unassessed grade unknown instead of inventing one to silence a warning.
See the [cycle-record contract](docs/CYCLE_RECORD.md).

### Save the actual check output

The optional recorder saves a command's output, exit code, timing, and named
file hashes in a new local receipt. From the source checkout:

```sh
python3 scripts/capture_check.py \
  --output .aplus/evidence/demo-check.json \
  --artifact example/DEMO.md --artifact scripts/battery.py \
  -- python3 scripts/battery.py example/DEMO.md --strict
```

For your own cycle, capture the baseline before changing anything, then the
same acceptance check afterward under a new receipt name. In an installed
project, use `tools/aplus-loop/capture_check.py` and the bundled
`CHECK_RECEIPTS.md`. The helper executes only the command you explicitly pass;
it never runs commands from a tracker or retries a failed check. Receipts stay
local and may contain private data. [Commands, exit codes, and limits](docs/CHECK_RECEIPTS.md).

### Pull evidence from real sources

`collect.py` fetches numbers itself (Stripe revenue, Microsoft Clarity traffic,
App Store Connect downloads, inbox reply speed over IMAP, or any JSON API) into
an append-only log, and prints a token such as
`auto:stripe.net_revenue_usd=24.99@3f2a9c1b7d4e` for the evidence cell. Then
`battery.py --evidence-log .aplus/evidence/metrics.jsonl --require-fetched --strict`
flags rows whose numbers were typed by hand, do not match the log, or are more
than a week old. Credentials (Stripe key, Clarity token, App Store Connect key,
IMAP login) come from environment variables, and it makes network requests to
those services. Run it from the
[scheduled CI starter](starters/aplus-collect.yml) so agents cannot write the log.
[Collectors, warnings, and limits](docs/EVIDENCE.md).

Add `--revenue-from-log` and the revenue stage comes from the newest fetched
Stripe charge count instead of being typed; a `--revenue-stage` that Stripe
does not support is reported as contradicted (exit 1). `collect.py stripe` also
records the Checkout funnel (sessions started, with an email, paid). For
outreach, start from the [outreach starter](starters/outreach.md): one row per
funnel stage, from named buyer to paid order, each counted from its own record.

### Follow up on leads that went quiet

`followup.py scan leads.csv` finds open leads (not paid, lost or declined, and
under the follow-up limit) whose outreach stage has not changed for 3 or more days, drafts one follow-up, and queues it as
`pending_approval`. It never sends: there is no network code, and the owner
approves or rejects each draft with `followup.py decide ID`, then sends it
themselves. [Leads file, options and limits](docs/FOLLOWUPS.md).

### Score the week by money and replies

`scorecard.py leads.csv` opens with one line, such as `Week ending 2026-12-01:
0 paid orders ($0.00), 0 replies from named leads. Nothing moved.`, then the
funnel and the weekly outreach quota. Paid orders and replies make up 75 of
the 100 points, so a busy week with no buyer scores 25 at most. New leads start
at stage `prospect` with an optional `first_message` that is queued for
approval. The [weekly revenue cycle](prompts/weekly-revenue-cycle.md) prompt
adds sourced prospects, writes first messages into the queue and proposes one
checkout experiment. [Scoring, columns and limits](docs/REVENUE_LOOP.md).

### Score the revenue funnel and pick today's one move

`funnel.py` reads the evidence log, scores visitors, downloads, checkout and
paid against your targets, names the bottleneck, and prints that stage's
playbook action for the day. Missing or stale numbers are `unknown`, never
zero, and zero paid customers caps the score at 39. `--history` flags a
bottleneck that has not moved in 7 days. [What 100/100 means for a money
loop, as ten evidence checks](docs/MONEY_LOOP.md).

### Hold back "done" until there is a receipt

`claim_gate.py` is an optional Claude Code Stop hook. When the agent's final
message claims done, fixed, deployed, live, merged or passing, the message must
cite a passing, recent receipt under `.aplus/evidence/` or label the claim
REPORTED, EXPECTED or UNKNOWN; otherwise the agent is sent back once to run the
check or relabel. [Settings snippet and limits](docs/CLAIM_GATE.md).

### Make rows prove themselves: gates

A filled-in Evidence cell is still only a claim. Add optional `Check` and
`Freshness` columns and the checker can test the row itself:

| # | Item | Grade | Evidence | Next move | Check | Freshness | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Lot catalog | 40 | refreshed 2026-11-27 | Keep refresh daily | | `json:public/data.json#generated_at <= 7d` | active |
| 2 | Desk boots | 70 | boot check green | Keep it green | agents:#desk-pre-merge-gate | | active |
| 3 | Lien tests | 65 | 151 passed | Cover new county | `python3 -m pytest tests/test_liens.py -q` | | active |

```sh
python3 scripts/battery.py TRACKER.md --strict --run-checks
```

- **Check** runs a command (no shell, with a timeout) and fails the run if it
  exits non-zero.
- **Freshness** fails when a data source is older than its limit: a timestamp
  inside a JSON file (`json:PATH#key`) or the last commit touching a path
  (`git:PATH`). A catalog whose refresh silently stopped fails the same day.
- **agents:** reads the command from a section of your existing `AGENTS.md`
  instead of copying it, and fails if that rule is renamed or its command
  changes.

Nothing executes without `--run-checks`. Try the synthetic example:
`cd example/gates && python3 ../../scripts/battery.py TRACKER.md --run-checks --now 2026-11-30T12:00:00Z`.
[Syntax, safety, and limits](docs/GATES.md).

### Check the tracker on every PR and every day in GitHub Actions

After installing the tools, copy the [CI starter](starters/aplus-check.yml) to
`.github/workflows/aplus-check.yml` in your project. Commit the installed checker
and your completed `TRACKER.md`; change the starter's `main` branch filter if
your default branch has another name.

The workflow runs row validation (`--strict`) on each pull request, on pushes
to `main`, and once a day on a schedule. It runs no command from the tracker. It
has no path filter, so you can make "A+ Loop gates" a required status check. It
uses read-only repository permissions and makes no model calls. Gates are a
commented opt-in: `--run-checks` runs the commands written in the tracker,
including ones added in a pull request, so enable it only if you review tracker
changes like code. The commented `--check-cycle` step is available when you also
want to require a complete cycle record.

## How the loop works

![Name outcome, grade with evidence, pick one gap, change, verify, append](assets/loop-sequence.svg)

1. **Name the outcome and baseline.** Include the unit and measurement window.
2. **Attach evidence and explain the grade.** Keep unknowns explicit; identify
   the source, observation time, and what the evidence establishes.
3. **Choose one consequential gap.** Consider only active, relevant work and
   define one change with an observable acceptance check.
4. **Act within the existing authority and budget.** Stop at the bounded
   result, work limit, or real dependency.
5. **Check the exact artifact and append the result.** Keep earlier snapshots
   and separate measured outcomes from subjective score points.

Use one claim for an ordinary status check. Review the full scorecard weekly.
The tracker indexes evidence; the relevant test artifact or external system
remains authoritative for the underlying facts.

**Audit first.** Before you grade or change anything, check the claim against its
primary source and label it verified, reported, or expected
([prompt](prompts/verify-claim.md)). That step is what catches stale or wrong
data. The checker is secondary: `--strict` mostly confirms fields are filled and
well formed, and it does not check that the evidence is true.
A+ Loop is a scorecard and a discipline for recording evidence, not a growth
tool: it does not bring users, revenue, or sales.

## Where it fits

Use the loop alongside your execution workflow and existing tests:

| Layer | What to use | What it establishes | What it does not establish |
| :--- | :--- | :--- | :--- |
| **Execution continuity** | Your agent's execution loop | Work continued under that loop's controls | That the result solved the intended problem |
| **Declared freshness** | `Freshness` with `source=…; as-of=…; max-age-days=N`, checked with `--strict` | An active row's supplied as-of date is within its declared maximum age, relative to today or `--today`. | That the data source was read or is current. |
| **Observed behavior** | The acceptance check you actually run | Behavior under the check's stated inputs and conditions | Untested behavior or broader business impact |
| **Outcome record** | **A+ Loop** | The supplied tracker and cycle record satisfy the requested validation rules | Evidence authenticity, a true reported verdict, or causality |

The workflow asks you to inspect evidence. The validator cannot establish that
an agent's claim is true or that an outcome moved merely because a record passes.

## What a passing check means

| Check | What it establishes | What it does not establish |
| --- | --- | --- |
| `--strict` | Active rows have valid grades, supplied evidence, next actions, and any requested revenue-stage checks. | That the supplied evidence is authentic. |
| `--run-checks` | Each active row's Check command exited 0, its Freshness source was within its limit, and any `agents:` rule still exists, at run time. | That the command tests the right thing, or that the timestamp is written honestly. |
| `--check-cycle` | The latest selected improvement and outcome log contain the required information. | That the acceptance check ran or the reported verdict is true. |
| The acceptance check you actually run | The observed behavior under its stated conditions. | Broader business impact or causality without separate evidence. |

A complete cycle may report `failed`, `blocked`, or `unknown`. Completeness
is distinct from success. Without `--run-checks` the checker executes nothing
stored in a record and fetches no evidence URLs. [Exact contract and exit codes](docs/CYCLE_RECORD.md).

```sh
# Latest snapshot, including warnings.
python3 scripts/battery.py TRACKER.md

# Complete active rows and optional commercial caps.
python3 scripts/battery.py TRACKER.md --strict --revenue-stage zero

# Complete cycle record plus strict row validation.
python3 scripts/battery.py TRACKER.md --check-cycle --strict --json

# Compare snapshots, distinguishing matched rows from a changed population.
python3 scripts/battery.py TRACKER.md --diff --strict
```

### Check claims against the system of record

`--max-age-hours 24` fails any active row whose newest evidence date is older
than a day, or undated. `--facts facts.json` compares values a script pulled
from the source of truth (broker, payment provider, CI): it fails when two
sources disagree beyond a tolerance or a cited `fact:NAME` is missing, and it
reports a goal metric against its target. See [verified facts](docs/VERIFIED_FACTS.md).

```sh
python3 scripts/battery.py example/verified-facts/TRACKER.md --strict \
  --facts example/verified-facts/facts.json --max-age-hours 24 --now 2026-11-30T18:00:00Z
# exits 1: the synthetic ledger disagrees with the provider by $233
```

### Name the goal and track progress to it

One optional `## Goal` section names the metric that stands for the outcome,
its baseline, current value, and target. The checker reports progress toward
the target, and `--strict` fails an incomplete goal record. When the metric is
not recorded anywhere yet, the first cycle's change is the measurement itself.

```sh
python3 scripts/battery.py example/goal/TRACKER.md --strict --check-cycle
```

```text
goal:         median hours to first reply: 5.5 of 4 (not met), 72.7% of the way from baseline 9.5
```

[Goal records and their limits](docs/GOALS.md) ·
[named investigation methods for choosing the gap](docs/ANALYSIS.md)

Use commercial caps only for applicable outcomes. For an open-source or
internal workflow, choose an appropriate outcome and omit `--revenue-stage`.
The [rubric](RUBRIC.md) explains the scoring conventions. One score point is
not a measured 1% improvement, and a changed average may reflect added or
retired rows rather than improvement among the same items.

## Use it with your agent

The installed [Claude skill](.claude/skills/aplus-loop/SKILL.md) and
[Cursor rule](.cursor/rules/aplus-loop.mdc) provide three modes:

| Request | Behavior |
| --- | --- |
| **Check / status** | Inspect the relevant claim and source read-only; report supported, contradicted, or unknown. |
| **Improve** | Make one authorized, bounded change; check it and append a cycle record. |
| **Weekly review** | Re-grade relevant active rows, append a snapshot, and inspect the comparison. |

Copying an adapter file alone does not include its dependencies. Use the
installer above, or use the standalone prompts with your existing tools:
[one cycle](prompts/one-cycle.md), [verify a claim](prompts/verify-claim.md),
[weekly review](prompts/weekly-regrade.md), and
[project-instruction snippet](prompts/agents-snippet.md).

## Evidence and examples

- **Reproducible engineering case:** [strict-diff validation](example/strict-fix/CASE.md),
  with a vendored pre-fix checker, a runnable check in both directions, and stated limits.
- **Freshness gate:** [stale catalog example](example/freshness/TRACKER.md); the strict check fails until the as-of date is updated. Invented data.
- **A cycle with no change:** [outreach stages](example/outreach-stages/TRACKER.md) ends with the outcome unchanged. Invented data.
- **Goal tracking:** [reply-time goal](example/goal/TRACKER.md), a metric with baseline,
  current value, and target, checked with `--strict`. Invented data.
- **Fictional operating cycle:** [synthetic cycle](example/synthetic-cycle/CYCLE.md).
  Its observations are explicitly invented teaching data, not user outcomes.
- **Non-code metric:** [reply-time cycle](example/reply-time/TRACKER.md), a complete
  baseline, one change, re-measure record for "hours to first reply". Invented teaching data.
- **Synthetic examples:** [small demo](example/DEMO.md) and
  [worked tracker](example/TRACKER.md). Their observations are fictional.
- **Start your own:** [tracker template](TRACKER.template.md),
  [first-cycle walkthrough](docs/FIRST_RUN.md), and starter sets for
  [product](starters/product.md), [distribution](starters/distribution.md),
  [outreach](starters/outreach.md), or [operations](starters/operations.md).

### Reproduce the checker regression

Return to the A+ Loop source checkout, then run:

```sh
python3 example/strict-fix/reproduce.py
```

```text
Observed checker exits: summary=1, diff=1
PASS: strict summary and strict diff both rejected the supplied cap violation
Scope: this local CLI behavior only; no external evidence or business outcome was checked.
```

This reproduces a **real bug fixed in this repo**: strict comparisons once
accepted an input that strict summaries rejected. Both now reject the
intentionally invalid fixture. The reproduction script exits `0` when it
observes the expected behavior. [Inspect the input, the vendored pre-fix
checker, and the limits →](example/strict-fix/CASE.md)

## Help test the idea

The initial learning target is **five independent users completing a cycle,
with two returning for another**. This is a target, not a reported result.
A completion includes a baseline, bounded change, actual acceptance check,
and recorded result. Track time to the first useful result, friction, and
whether the person chooses to repeat the workflow.

[Share a cycle](https://github.com/IgorGanapolsky/aplus-loop/issues/new?template=share-a-cycle.md)
with evidence you have permission to publish, or read the
[contribution guide](CONTRIBUTING.md).

The [adoption guide](docs/ADOPTION.md) defines how shared first and repeat cycles
can be assessed without equating internal trials or issue counts with users.
The [promotion copy](docs/PROMOTION.md) provides factual drafts for the canonical
repo; it does not start a publishing job.

## Development

```sh
python3 -m unittest discover -s tests -v
```

**A+ is the ambition. The evidence is the product.**

## Pair it with ThumbGate

A+ Loop validates the record of a claimed outcome after the work (it does not verify the evidence itself). ThumbGate is by the same maintainer. [ThumbGate](https://thumbgate.ai/?utm_source=github&utm_medium=readme&utm_campaign=aplus-loop) checks an agent's commands before they run: a thumbs-down can become a rule that blocks the same mistake. The free tier limits captures and auto-promoted rules, so check its current limits.

MIT licensed. Created by [Igor Ganapolsky](https://github.com/IgorGanapolsky).
