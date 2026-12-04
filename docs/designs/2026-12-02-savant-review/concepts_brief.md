# Savant whole-repo review

* **Author:** Claude (Elephant session), for the repo owner
* **Date:** 2026-12-02

## Overview

The owner has a personal SubQ account (Subquadratic) with $19.99 of free
credit and no card on file. SubQ Savant (`subq-savant-1.4`) reads up to 4M
tokens in one request, through an OpenAI-compatible Chat Completions API.
The owner asked to put that free credit to real, recurring use. Today no
workflow calls Savant.

The idea: a small stdlib-only script in `aplus-loop` that sends a whole
repository (or a capped slice of it) to Savant in one request and asks for
bugs, security problems, dead code, or design-vs-code drift, each tied to a
file and line. A reusable GitHub Actions workflow runs it on a schedule in
each repo and keeps one GitHub issue per repo up to date with the findings.
It never blocks a merge.

## Analysis

The weak point is quality, not plumbing. A model that returns 25 confident
findings with wrong line numbers costs the owner attention. Two cheap checks
make quality measurable instead of assumed:

1. **Citation check.** Each finding must quote the code it points at. The
   script checks that the quote appears within a few lines of the cited line
   in the text it sent. Findings that fail are shown as "citation not found"
   and counted. The share of findings that pass is a hallucination measure.
2. **Planted-bug recall.** A separate `eval` command copies the repo, flips a
   few comparison or boolean operators at seeded random lines, sends the
   mutated copy, and counts how many planted bugs come back at the right
   file and line. This measures recall on real code at the real context size.
   It does not measure precision; the owner's triage of the issue does.

Cost is small at list price ($0.10 per 1M input, $0.50 per 1M output,
reasoning billed as output): a 200K-token repo is about 2 cents of input.
Reasoning output is the unknown, so every run records actual `usage` and the
computed cost, and the script caps input size.

Privacy: Dayglass promises that recordings and a user's day stay on the Mac.
The script sends source code only. It allow-lists source extensions, refuses
data files (databases, logs, JSONL, CSV, media), refuses secret-shaped file
names, and redacts token-shaped strings before sending. SubQ keeps Chat
Completions inputs for up to 60 days and says it does not train on them.

The fundamental trade-off is breadth vs. size: one request is the point of
Savant, but ThumbGate is about 8M tokens. Rather than chunking (which loses
the cross-file view that is Savant's value), each caller names include paths
and a token cap; the report lists what was left out.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * `scripts/savant_review.py` with `run` (modes `review`, `drift`, `pr`) and
    `eval` commands, stdlib only, Python 3.8+.
  * Reusable workflow `.github/workflows/savant-review.yml` (weekly review in
    aplus-loop, callable from other repos), never failing a caller's CI.
  * Recorded cost, tokens, latency, citation pass rate and eval recall for
    every run.
* **Out-of-Scope Non-Goals:**
  * Blocking merges on Savant output.
  * Sending any Dayglass user data, recordings, transcripts or databases.
  * Auto-fixing code from findings.
  * Buying credits or turning on paid plans.

## Alternatives Weighed

* **OpenCode or another coding agent on Savant**: rejected by author; it
  needs an installed agent runtime in CI and many tool-call round trips,
  which spends credit on the agent loop rather than on one long read.
* **Chunking big repos into several requests**: rejected by author; it loses
  cross-file reasoning, the one thing Savant adds over our existing reviewers.
* **Using the OpenAI Python SDK**: rejected by author; aplus-loop scripts are
  stdlib only, and one POST does not need a dependency.
* **Running from the owner's Mac**: rejected by author; the Mac is for
  signed-in browser jobs, and cloud CI already runs weekly jobs.

## Key Decisions & Staging for Next Steps

* One request per run; caller-chosen include paths and a token cap.
* Citation check and planted-bug eval are required parts of the first
  version, not follow-ups.
* Output goes to one issue per repo (review/drift/eval) or one sticky PR
  comment (`pr` mode), plus the job summary and an artifact.
* Rollout to `dayglass`, `dayglass-mac` and `ThumbGate` is separate PRs that
  pin this repo's merge commit.
