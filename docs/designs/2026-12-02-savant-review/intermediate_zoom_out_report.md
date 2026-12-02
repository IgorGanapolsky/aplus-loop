# Stage 8: Intermediate zoom out

Target: design_draft.md revision 4 (full file), with zoom_out_report.md as context. Reviewer: egm-zoom-out (zoom-out-standard), fresh context. 0 Blocker, 3 Major, 4 Nit.

Revisions moved toward the goals: pr and drift modes deferred; issue code reuses `Api` from egm_design_gate.py. Retry set, deadline, span cap, citation and neutralization changes are correctness fixes, not scope creep. No existing redaction or file-selection helper to reuse.

1. **Major. Slice rotation built before any repo needs it.** Only ThumbGate needs it, and only after the G3 gate. Ship core + cap + withheld list; move slicing to the ThumbGate rollout.
2. **Major. Automatic effort step-down flips back and forth** (length -> low -> ok -> high -> length), billing a full empty run every other week and mixing effort levels. Delete it; keep the flags; owner changes the default once.
3. **Major. "One job with a matrix built by a first step" is not possible**; a matrix needs an earlier job's outputs. Use two static jobs (`review`, `eval`) with `if:` conditions and their own concurrency groups.
- Nits: a 1/5 eval should trigger a second eval with another seed before a no-rollout write-up; request metadata is never read (drop it); docs/SAVANT_REVIEW.md repeats the design (cut to how-to); code-level detail in Budget and the metrics list (move to an appendix).

## Elephant resolution (revision 5)

- Major 1: **contested, kept.** G1 includes ThumbGate, and adding slicing later means a second script change, a new pin and SHA-256 bump in every caller. The code is one function (`make_slices`) plus a week index, covered by tests. Accepted trade-off.
- Major 2: accepted; step-down and `effort_stepped_down` removed; marker holds `failures` and `last_ok` only.
- Major 3: accepted; two static jobs.
- Nits: accepted (second eval on 1/5; metadata dropped; doc cut to how-to; metrics field list moved to Appendix D).
