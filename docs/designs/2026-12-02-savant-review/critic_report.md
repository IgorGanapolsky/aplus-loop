# Stage 7: Critic review

Target: design_draft.md revision 3, lines 1-438 (feature spec). Reviewers: egm-design (feature-spec-standard), egm-structural (feature-spec-standard), egm-style. Fresh-context subagents, single pass (uninterrupted mode). Resolved in revision 4.

## Design critic: 1 Blocker, 6 Major, 8 Nit

API claims verified against reference/ (temperature, separate pool, 429 not charged, $0.032 output cap, prices); cost table adds up; `Api` description matches egm_design_gate.py:215-234.

- **B1. Unbounded line span games both metrics.** A finding citing lines 1-4000 confirms any quote and catches every plant. Cap `end_line - line <= 15`, require `end_line >= line`; out-of-cap findings are not found and match no plant; record median span.
- M1. `workflow_dispatch` works only for workflow files on the default branch, so "first runs on the branch" cannot be dispatched. Add a temporary push trigger or redefine "first".
- M2. Hash partitions with K = ceil(other/budget) overflow deterministically, starving the same files; ISO week wraps at year end; CUJ 3 describes a different algorithm. Bin-pack partitions, seed by days_since_epoch // 7, align CUJ 3.
- M3. Retrying 502/504 contradicts the no-double-billing rule (504 model_backend_timeout comes after backend work); 529 model_overloaded is documented retryable but missing. Retry only 429, 503, 529 and refused connections.
- M4. 64K max_tokens at high effort and 900 s per attempt are unmeasured; a `length` result is billed and repeats. Probe once, make effort and max_tokens flags, step down effort after a length failure.
- M5. G4 "never sent" rests on heuristics; Markdown and string literals can carry pasted data. Add a reviewed dry-run file list before each repo's first live run; reword G4.
- M6. A skipped run is silent forever. Emit a warning annotation and summary line.
- Nits: concurrency group; marker spoofable (parse fixed position, escape `<!--`); strip `12|` prefixes from quotes; gate on one sample (label provisional or need 2 runs); stagger cron per repo; neutralize `#123` backlinks; clamp --max-input-tokens; alternatives missing Responses API, effort levels, run-from-Mac.

## Structural (feature-spec-standard): 0 Blocker, 4 Major, 8 Nit

All required sections present; all links and forward references resolve.

- M1. Alternatives D, E, F lack the Pros/Cons/Reason shape of A-C. Give each the same three bullets.
- M2. CUJ 3 and Alternative B describe a seeded shuffle with coverage "over a few weeks"; Budget describes hash partitions with coverage every K weeks. State the rule once in Budget and point to it.
- M3. "Core files" is defined only in CUJ 3. Move the definition to the Terms list or Budget.
- M4. Deferred PR mode appears in Non-Goals and Alternative F in different shapes with different revisit wording. Keep reasons in F; one line in Non-Goals; same revisit wording in E and F.
- Nits: NFRs after Open Questions; glossary has no heading; diagram fence has no language tag; CUJ formats differ; Risks table has no likelihood; G3 cites a section without a link; broken sentence in Alternative F; no Reviewers/Approver fields.

## Style: 0 Blocker, 5 Major, 15 Nit

- Major (calibration): CUJ 3 / Alt B contradict Budget and say "reviewed" for "sent"; "cost and quality measured on every run" (recall is monthly); "found only by chance" is unsupported; "the owner's reading ... does" implies precision is measured; "always run" overstates the timeout guarantee.
- Nits: slogan heading for G5; "where data tends to live"; "gives prompt caching a chance" (vague, repeated); "documented as not charged" needs a link; opinion line about the SDK; "at most about $1.95"; "small" class; source of the 8M estimate; "what Savant is for" echoes marketing; "more moving parts" vague; preview rule without reason; awkward Alternative F sentence; "Odd text"; wordy Author line; repeated sentence about untracked files.
