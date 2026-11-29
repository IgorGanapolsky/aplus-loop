<p align="center">
  <img src="docs/assets/hero.svg" alt="The A+ Loop: evidence, grade, improve, verify. Turn an agent's claims into an improvement you can check." width="100%">
</p>

<p align="center">
  <a href="https://github.com/IgorGanapolsky/aplus-loop/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/IgorGanapolsky/aplus-loop/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-74d4a5?style=flat-square"></a>
  <img alt="Python 3.8 or newer" src="https://img.shields.io/badge/python-3.8%2B-82b7f4?style=flat-square">
  <img alt="No third-party runtime dependencies" src="https://img.shields.io/badge/runtime_dependencies-0-e2cd95?style=flat-square">
</p>

<p align="center">
  <a href="#try-it">Try it</a> ·
  <a href="docs/FIRST_RUN.md">First cycle</a> ·
  <a href="RUBRIC.md">Rubric</a> ·
  <a href="prompts/one-cycle.md">Agent prompt</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

# The A+ Loop

**Turn an agent's claims into one improvement you can check.**

An agent said it shipped. You cannot tell whether anything useful happened.
This loop forces the claim → evidence → check sequence into a Markdown file
you can re-run: keep a scorecard, attach evidence, choose one consequential
gap, and check what changed. A dependency-free Python tool validates and
summarizes the record.

![The loop: name outcome, grade with evidence, pick one gap, change, verify, append](assets/loop-sequence.svg)

The connection it makes explicit: **claim → source → next action → observed
outcome**. Execution loops prove an agent kept working; correctness tooling
proves the code holds. This loop grades whether the business moved.

### What it catches in practice

| Outcome | What the agent claimed | What the evidence showed | Grade | Bounded next action |
| :--- | :--- | :--- | :--- | :--- |
| **Signup form** *(fictional)* | *"The signup form works"* | 6 of 10 test submissions complete; no duplicate-email check | **40 / 100** | Add a duplicate-email check |
| **Launch post** *(fictional)* | *"The launch post drove interest"* | One post published; no replies traced to it | **15 / 100** | Trace replies before claiming interest |
| **Strict validation** *(real, reproducible)* | *"Strict validation is enforced"* | At v0.1.0 the `--diff` path passed a violating tracker with exit 0 | **40 / 100** → **75 / 100** | Fixed in PR #2 — [reproduce it](example/strict-fix/CASE.md) |

Claims like these are rarely lies; they are stages mistaken for outcomes. The
loop exists to catch exactly that, in your own reporting first. The fictional
rows are teaching data ([full fictional cycle](example/synthetic-cycle/CYCLE.md));
the third row is this project's own record, checkable from public artifacts.

## Try it

Requires Python 3.8+. No account, API key, model call, or package install is
required to run the local tool. Repository access is required to clone it.

```sh
git clone https://github.com/IgorGanapolsky/aplus-loop.git
cd aplus-loop
python3 scripts/battery.py example/DEMO.md --strict
```

The bundled demo contains **synthetic data**: three active rows scored 18, 45,
and 72, plus one retired row. The active average is **45.0/100**. The retired
row stays visible without entering the work queue. The demo demonstrates the
format and tool; it is not a customer result.

Then start your own record:

```sh
cp TRACKER.template.md TRACKER.md
# Fill in your outcome, evidence, grades, and next actions.
python3 scripts/battery.py TRACKER.md --strict
```

Start with three relevant lines. A blank template is intentionally incomplete;
strict validation will report the missing information. Follow the
[first-cycle walkthrough](docs/FIRST_RUN.md) to finish one useful cycle.

## One loop, seven rules

| Rule | What it changes in practice |
| --- | --- |
| **1. Name the outcome.** | Pick the result and measurement window before grading. For a commercial goal, keep verified revenue separate from activity. |
| **2. Attach evidence.** | Record the source, date, and what it actually proves. A scheduled job is not a published post; a published post is not a sale. |
| **3. Explain the grade.** | Use explicit rubric criteria and a named comparison. A subjective 72 is not a measured market percentile. |
| **4. Grade the operator.** | Include the agent's useful output, rework, and unsupported claims. More tool calls do not earn more points. |
| **5. Choose an actionable bottleneck.** | Filter to active, relevant work. Pick the gap most likely to change the outcome; a retired tool does not become a priority because its grade is low. |
| **6. Verify the change.** | Compare before and after under the same conditions. One score point is not automatically a 1% improvement. |
| **7. Keep the record.** | Append the result and re-grade when evidence changes. Share a sanitized account when you have permission to publish it. |

Work one improvement at a time. Review the full scorecard weekly; update a line
sooner when a material result arrives. Stop when the check passes, the agreed
budget is exhausted, or a real dependency blocks the next action.

## What the tool does

```sh
# Summarize the most recently appended tracker table.
python3 scripts/battery.py TRACKER.md

# Require complete active rows and return machine-readable output.
python3 scripts/battery.py TRACKER.md --strict --json

# Explicitly check the rubric's commercial revenue caps.
python3 scripts/battery.py TRACKER.md --revenue-stage zero --strict

# Change the descriptive low-score threshold and candidate count.
python3 scripts/battery.py --ceiling 25 --top 3 TRACKER.md

# Show what the last cycle actually changed between the two latest snapshots.
python3 scripts/battery.py TRACKER.md --diff

# Check whether the record describes a COMPLETE cycle: outcome, baseline,
# one bounded change, acceptance check, and an outcome log with a verdict.
# A valid grade table with an empty outcome record fails this check.
python3 scripts/battery.py TRACKER.md --check-cycle
```

It checks grade ranges, row identifiers, required evidence fields, and optional
revenue-stage caps. It selects the last recognized snapshot rather than mixing
weekly tables. Paused, retired, and out-of-scope rows are excluded from active
summary statistics and candidates.

**It cannot authenticate a receipt, judge the quality of a source, verify a
payment, or prove causality.** `--strict` checks the supplied record. A successful
validation is not a certified A+ grade. See the [rubric](RUBRIC.md) for the exact
scoring and revenue-cap conventions.

## Use it with your agent

Copy a prompt into your existing agent. None of them install a background
worker or grant the agent additional permissions.

- [One cycle](prompts/one-cycle.md): an outcome, a baseline, one bounded
  change, a verification receipt.
- [Weekly re-grade](prompts/weekly-regrade.md): re-grade every line from
  fresh evidence, append a snapshot, report the diff.
- [Verify a claim](prompts/verify-claim.md): check one stated result
  against its primary source before you rely on it.
- [AGENTS.md snippet](prompts/agents-snippet.md): make the tracker the
  source of truth for your agent's progress claims.

Drop-in skills, for agents that load them natively:
[.claude/skills/aplus-loop/SKILL.md](.claude/skills/aplus-loop/SKILL.md)
(Claude Code) and [.cursor/rules/aplus-loop.mdc](.cursor/rules/aplus-loop.mdc)
(Cursor). They run in two modes: **Check** (verify one claim against its
primary source, change nothing) and **Improve** (one bounded cycle). The
tracker itself is a record of claims and links to evidence — the systems
it points to stay authoritative.

To use the bundle in your own project, do not copy a skill file alone —
it needs the checker, template, and rubric beside it:

```sh
# From a clone of this repository:
python3 scripts/install.py --target /path/to/your/project --agent claude
# --agent cursor writes .cursor/rules/aplus-loop.mdc instead.
```

The installer writes `tools/aplus-loop/` plus the integration with paths
that resolve to it, creates a starter `TRACKER.md` only if you have none,
and never overwrites an existing file. An automated test installs into a
fresh empty project and runs the installed checker
(`tests/test_install.py`).

## Examples and contribution

- [Flagship case: the loop catches its own checker](example/strict-fix/CASE.md):
  the strict-diff fix as a complete, reproducible cycle — public tags, a
  public pull request, an invented violating fixture, and a tracker record
  that passes `--check-cycle`.
- [Synthetic demo](example/DEMO.md): a small, reproducible first run.
- [A fictional cycle](example/synthetic-cycle/CYCLE.md): invented teaching
  data, labeled SYNTHETIC. It shows one form line moving after one change,
  and says plainly that a score moving is a record change, not proof.
- [First-cycle walkthrough](docs/FIRST_RUN.md): a complete illustrative decision
  and verification record.
- [Tracker template](TRACKER.template.md): the format for your own evidence.
- Starter sets — delete rows instead of inventing your first three:
  [product](starters/product.md), [distribution](starters/distribution.md),
  [operations](starters/operations.md).
- [Contribution guide](CONTRIBUTING.md): fixes, examples, and reproducible reports.

## Development

```sh
python3 -m unittest discover -s tests -v
```

**A+ is the ambition. The evidence is the product.**

Related, from the same author: [ThumbGate](https://thumbgate.ai) is the
runtime guardrail — it checks agent commands *before* they run. A+ Loop is
the post-run scorecard — it checks whether the claimed outcome happened.

MIT licensed. Created by [Igor Ganapolsky](https://github.com/IgorGanapolsky).
