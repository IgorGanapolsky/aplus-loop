# Changelog

> **Lineage.** This repository was recreated on 2026-11-29. The tags v0.1.0,
> v0.1.1 and v0.2.0 are not published here and their release pages are gone.
> The entries below describe what those versions contained. v0.2.1 is the
> first version to be tagged in this repository.

## v0.2.1 (unreleased until verified)

- First-run instructions now lead with one executable regression check. The
  public case uses pinned source without changing the reader's checkout.
- The installer checks all destinations before writing, rejects conflicting
  owned files and symlink paths, preserves project records, and supports
  both adapters. The portable bundle includes the demo, license, and contract.
- Cycle checks reject empty labeled fields and ignore fenced examples, inspect
  the latest attempt, and honor strict row validation and comparison options.
  Reported evidence status is explicitly separate from independent verification.
- Active-population warnings include status and grade-availability changes.
- Agent adapters distinguish read-only status checks, one bounded improvement,
  and the full weekly review. README and project-page navigation are simplified.
- The strict-diff case is self-contained: the pre-fix checker is vendored at
  `example/strict-fix/baseline/battery_before_fix.py`, so the historical bug
  reproduces without old tags, commits or pull requests.
- CI runs the case in both directions and checks that an incomplete cycle
  record and a wrong expectation both exit 1.

## v0.2.0 — 2026-11-29

The promise release: turn an agent's "done" into an improvement you can
verify.

- **Cycle completeness check**: `battery.py --check-cycle` answers three
  separate questions — is the record complete, was a check performed and
  recorded, and does the recorded evidence support the outcome. A valid
  grade table with an empty outcome record fails. The tracker template
  gains a Verdict line.
- **Flagship reproducible case** (`example/strict-fix/`): the strict-diff
  fix as a complete cycle, with evidence labeled Maintainer-reported /
  Observed / Reproduced and an invented violating fixture so the
  reproduction runs anywhere, no tags required.
- **Fresh-project installation**: `scripts/install.py` installs the whole
  bundle (checker, template, rubric, integration) into another project,
  never overwriting existing files; covered by an automated fresh-project
  test. Skills and rules now run in Check / Improve modes and describe
  the tracker as a record of claims, not a source of truth.
- **Diff honesty**: `--diff` reports the matched-rows average alongside
  the overall average and flags when the tracked population changed.
- **Rubric anchors**: per-category examples of what ~10/30/60/90 look
  like and what evidence justifies moving up.
- Replaced the first-cycle example with a fictional one,
  `example/synthetic-cycle/` (invented numbers, labeled SYNTHETIC), and
  updated the README, project page and CI to use it. 
- CI also exercises the advertised minimum Python (3.8 on ubuntu-22.04).

## v0.1.1 — 2026-11-29

- `--diff` now honors `--strict` and `--revenue-stage`: the latest
  snapshot is validated in diff mode, warnings print, and strict mode
  exits 1 on violations (with five new tests — 26 total).
- Worked example (`example/TRACKER.md`) aligned with current tracker
  semantics: Category/Status columns, an appended follow-up snapshot, and
  "+1 score point, not 1%" language.
- Drop-in agent skills: `.claude/skills/aplus-loop/SKILL.md` (Claude Code)
  and `.cursor/rules/aplus-loop.mdc` (Cursor).
- README: inline claim-vs-verified-evidence table near the top.

## v0.1.0 — 2026-11-29 (first release of the clean public repo)

- Snapshot diffing: `battery.py --diff` compares the last two snapshots —
  grade and status changes, added/removed rows, evidence updates — with
  three new regression tests (21 total).
- A first-cycle example (since replaced by the fictional `example/synthetic-cycle/`).
- Visual loop diagram (`assets/loop-sequence.svg`) and a tighter README
  opening; claim-vs-verified table on the project page.
- Prompts pack: weekly re-grade, verify-a-claim, and an AGENTS.md snippet,
  alongside the original one-cycle prompt.
- Starter trackers for product, distribution, and operations.
- CI (Python 3.10 + 3.12: tests, strict demo, real-cycle diff; the code
  itself stays 3.8-compatible), a "Share a
  cycle" issue template, and a GitHub Pages site under `docs/`.
- History: this repo's history begins at a single clean commit. The
  framework is generic. The example was later replaced.

## 2.0.0 (2026-11-29)
- First-run experience: synthetic demo with expected output, one-cycle walkthrough, header image.
- `scripts/battery.py`: rejects impossible grades, handles malformed arguments, separates unknown grades, summarizes the latest snapshot, keeps retired and paused rows out of the active queue, optional revenue-stage caps.
- Score points are labeled as points, not measured percent improvements.
- Bounded one-cycle agent prompt, 18 regression tests.
- Fresh public history: earlier private history is not part of this repository.
