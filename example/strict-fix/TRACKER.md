# A+ tracker: the strict-diff fix — a complete, reproducible cycle

Outcome: strict snapshot comparisons enforce the same validation as strict summaries
Measurement window: 2026-11-29, before and after the fix (release tags v0.1.0 and v0.1.1)
Revenue stage, if applicable: not applicable

## Baseline snapshot — v0.1.0, 2026-11-29

| # | Item | Grade | Evidence (source + date + observation) | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Tool: checker validation consistency | 40 | Reproduction on the v0.1.0 tag, 2026-11-29: summary mode with --strict --revenue-stage zero exits 1 on a cap violation; the same tracker with --diff added exits 0 and reports status ok | Make diff mode validate the latest snapshot | tool | active |

## Selected improvement

- Target row and why it matters: row 1 — a comparison that reports success for a tracker that fails strict validation teaches exactly the habit this tool exists to break.
- Baseline and source: v0.1.0 tag; `--diff --strict --revenue-stage zero` on the invented fixture example/strict-fix/VIOLATING.md exits 0 while the summary form exits 1.
- One authorized change: in diff mode, also validate the latest snapshot and honor --strict and --revenue-stage (shipped as PR #2).
- Acceptance check: the reproduction pair returns the same verdict in both modes; the full test suite passes; CI is green on the merged commit.
- Time / iteration limit: one change, one review round.
- Owner and stop condition: maintainer; stop and report if any existing test changes behavior.

## Outcome log

- Date and action: 2026-11-29 — PR #2 merged; released in v0.1.1.
- State: verified
- Verdict: passed
- Verification source and exact artifact version: PR #2 (public diff and discussion); local suite at the PR head, 26 tests, all passing; CI green on merged main commit a6e772d4; reproduction re-run against the v0.1.1 tag.
- Before → after, with unit, window, and sample: diff-mode strict verdict on a violating tracker: exit 0 (wrong) → exit 1 (correct), one reproduction pair, 2026-11-29.
- Score change, if justified (points, not a claimed percentage): row 1, 40 → 75 in the appended snapshot; the remaining points are withheld until the same class of check covers cycle completeness — which --check-cycle now does, ungraded here.
- What remains unknown: whether the fix changes any user's behavior; hosted-CI Python versions (3.10/3.12) differ from the oldest supported interpreter.
- Next decision: grade the check-cycle line after the first external cycle is shared.

## Follow-up snapshot — v0.1.1, 2026-11-29

| # | Item | Grade | Evidence (source + date + observation) | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Tool: checker validation consistency | 75 | PR #2 merged 2026-11-29; five regression tests cover strict diff, revenue caps in diff mode, and single-snapshot strict diff; CI green on a6e772d4 | Watch for the first external strict-diff report | tool | active |
