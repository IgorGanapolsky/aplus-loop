# scripts

## Overview

The A+ Loop command-line tools. Each is a Python 3.8+ script that uses only
the standard library, so it runs from a checkout without installing anything.
Most can be copied alone; the exceptions are `scorecard.py`, which imports
`followup.py` from this folder, and `install.py`, which copies the bundle
files from this repository's checkout. They split into three groups: checking a
tracker and its evidence, collecting real numbers, and the Elephant-Goldfish
design gate that other repos fetch from here.

## Interface

| Script | What it does | Entry point |
| --- | --- | --- |
| `battery.py` | Validates and grades the latest A+ Loop Markdown snapshot and its optional `## Goal` record; `--strict`, `--run-checks` | `battery.py:main` |
| `freshness.py` | Age checks for a declared source (`json:PATH#key`, `git:PATH`); never reads content | `freshness.py:evaluate_freshness`, `freshness.py:parse_max_age` |
| `allowlist.py` | A standalone list of executable names a tracker may declare (tested in `tests/test_allowlist.py`; no script imports it yet) | `allowlist.py:ALLOWED_COMMANDS`, `allowlist.py:validate_command` |
| `capture_check.py` | Runs one command given after `--` and saves a JSON receipt | `capture_check.py:main` |
| `claim_gate.py` | Claude Code Stop hook: holds back a "done" claim that cites no receipt | `claim_gate.py:decide`, `claim_gate.py:main` |
| `collect.py` | Fetches real numbers (Stripe, Clarity, App Store, IMAP, PostHog, GitHub downloads, any JSON URL) into an append-only log | `collect.py:collect_stripe` and the other `collect_*` functions |
| `funnel.py` | Scores a revenue funnel from that log and names one action | `funnel.py:score_funnel`, `funnel.py:main` |
| `scorecard.py` | Weekly scorecard: paid orders and replies first | `scorecard.py:week_report`, `scorecard.py:headline` |
| `followup.py` | Queues a drafted follow-up for each lead that went quiet | `followup.py:read_leads`, `followup.py:draft_text` |
| `install.py` | Installs the A+ Loop bundle into a project without overwriting | `install.py:installation_plan`, `install.py:preflight` |
| `egm_design_gate.py` | Elephant-Goldfish design gate: `check`, `check-range`, `scoreboard` | `egm_design_gate.py:evaluate`, `egm_design_gate.py:design_status`, `egm_design_gate.py:cmd_scoreboard` |

## Invariants

- Standard library only, Python 3.8+ (`egm_design_gate.py` writes `str | None` hints but keeps 3.8 working with `from __future__ import annotations`). The `test-min-python` job in `.github/workflows/ci.yml` runs the tests on 3.8.
- Only `battery.py --run-checks` and `capture_check.py` run commands that a user or tracker supplies. Other scripts run fixed helper commands only: `git` read commands in `freshness.py` and `egm_design_gate.py`, and `openssl` in `collect.py:appstore_jwt`. `battery.py:run_command` runs each Check in its own process group without a shell and stops the group on timeout; `capture_check.py` runs only the command given after `--`, never one read from a tracker.
- `freshness.py` confirms a source's age, never its correctness (module docstring).
- `collect.py` makes read-only requests, never follows redirects (`collect.py:NoRedirect`), and keeps a SHA-256 of each response in every record.
- `claim_gate.py` runs, fetches and sends nothing, and blocks at most once per stop (`stop_hook_active`).
- `followup.py` only queues drafts for the owner's approval; it sends nothing.
- `install.py` refuses conflicting files before writing anything (`install.py:preflight`) and makes no network requests.
- `egm_design_gate.py` is pinned by commit and SHA-256 in other repos' workflows (`EGM_GATE_COMMIT`, `EGM_GATE_SHA256`). Any change here needs a repin there. A design passes only with `design.md`, the three stage reports in `egm_design_gate.py:STAGE_REPORTS`, the sections in `egm_design_gate.py:REQUIRED_SECTIONS`, and a `GO (open blockers: 0)` verdict.

## Side Effects

- `collect.py` appends to `.aplus/evidence/metrics.jsonl` (`collect.py:DEFAULT_LOG`) and calls the APIs named above with credentials from environment variables; `collect.py:appstore_jwt` signs the App Store token with `openssl`.
- `followup.py` appends to `.aplus/outbox/followups.jsonl` (`followup.py:DEFAULT_QUEUE`).
- `funnel.py` appends to its `--history` file.
- `capture_check.py` writes one receipt file; `battery.py` and `freshness.py` run `git` read commands.
- `install.py` writes the bundle into the target project.
- `egm_design_gate.py scoreboard --issue-title` creates or edits a GitHub issue through the REST API.
- `egm_design_gate.py` appends to `$GITHUB_STEP_SUMMARY` when set (`_summary`, used by `check`, `check-range` and `scoreboard`). `check-range` runs `git` read commands and copies `docs/designs` as committed at `--head` into a temporary folder (`head_designs`).

## Verification

- Run: `python3 -m unittest discover -s tests` (what `.github/workflows/ci.yml` runs; `python3 -m pytest -q tests/` also works where pytest is installed)
