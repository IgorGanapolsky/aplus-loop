# A+ tracker: the strict-diff fix — a complete, reproducible cycle

Outcome: strict snapshot comparisons enforce the same validation as strict summaries
Measurement window: 2026-11-29, before and after the fix (vendored pre-fix checker versus the current checker)
Revenue stage, if applicable: not applicable

## Baseline snapshot — pre-fix checker, 2026-11-29

| # | Item | Grade | Evidence (source + date + observation) | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Tool: checker validation consistency | 40 | Reproduction with the vendored pre-fix checker (example/strict-fix/baseline/battery_before_fix.py), 2026-11-29: summary mode with --strict --revenue-stage zero exits 1 on a cap violation; the same tracker with --diff added exits 0 and reports status ok | Make diff mode validate the latest snapshot | tool | active |

## Selected improvement

- Target row and why it matters: row 1 — a comparison that reports success for a tracker that fails strict validation teaches exactly the habit this tool exists to break.
- Baseline and source: the vendored pre-fix checker; `--diff --strict --revenue-stage zero` on the invented fixture example/strict-fix/VIOLATING.md exits 0 while the summary form exits 1.
- One authorized change: in diff mode, also validate the latest snapshot and honor --strict and --revenue-stage (the current checker contains it).
- Acceptance check: the reproduction pair returns the same verdict in both modes; the full test suite passes; CI runs the reproduction in both directions.
- Time / iteration limit: one change, one review round.
- Owner and stop condition: maintainer; stop and report if any existing test changes behavior.

## Outcome log

- Date and action: 2026-11-29 — the fix was merged into the checker.
- State: verified
- Verdict: passed
- Verification source and exact artifact version: the current checker run on the repo tree; the unit suite and CI in this repository; reproduction re-run against both the vendored pre-fix checker and the current checker.
- Before → after, with unit, window, and sample: diff-mode strict verdict on a violating tracker: exit 0 (wrong) → exit 1 (correct), one reproduction pair, 2026-11-29.
- Score change, if justified (points, not a claimed percentage): row 1, 40 → 75 in the appended snapshot; the remaining points are withheld until the same class of check covers cycle completeness — which --check-cycle now does, ungraded here.
- What remains unknown: whether the fix changes any user's behavior; hosted-CI Python versions (3.10/3.12) differ from the oldest supported interpreter.
- Next decision: grade the check-cycle line after the first external cycle is shared.

## Follow-up snapshot — current checker, 2026-11-29

| # | Item | Grade | Evidence (source + date + observation) | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Tool: checker validation consistency | 75 | fix merged 2026-11-29; regression tests cover strict diff, revenue caps in diff mode, and single-snapshot strict diff; reproduction re-run against the current checker | Watch for the first external strict-diff report | tool | active |
