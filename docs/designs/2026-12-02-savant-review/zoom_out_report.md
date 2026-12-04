# Stage 5: Initial zoom out

Target: design_draft.md revision 1. Reviewers: egm-zoom-out (zoom-out-standard) and egm-inventive-catalyst (Mode: REVIEW), fresh-context subagents, persona files from google/elephant-goldfish-model@d306fb1.

## Zoom out (Skeptical Architect)

Direction sound (one stdlib request, citation check, planted-bug recall, never blocking). 0 Blocker, 5 Major, 6 Nit.

1. **Major. Four modes before any quality data.** `pr` (optional) adds a pull_request trigger, write permission and secret-on-PR risk; `drift` duplicates `review` (schema already has a drift category). Ship `review` (bugs, dead code, design drift) plus `eval`; defer `pr` and separate `drift`.
2. **Major. Rollout has no go/no-go number.** Add explicit thresholds for citation rate and recall before other repos.
3. **Major. Issue upsert rebuilt in shell.** `egm_design_gate.py` already has a stdlib `Api` class and a label-scoped title upsert; mirror it in the script (copy, since the script is downloaded alone), label `savant-review`.
4. **Major. Altitude drop.** Literal lists, regexes, retry schedule and ~17 signatures bury the contract. State the policy; move lists to an appendix.
5. **Major. Retry/timeout budget.** 4 x 900 s exceeds the 30-minute job; retrying after a read timeout may bill a 1.5M-token request twice (only 429 is documented as free). Retry only 429/502/503/504/connection refused; no retry after read timeout; fit worst case in the job.
- Nits: premature three-tier drop order; "same pattern as the EGM gate" needs a link; CI dry-run overlaps unit tests unless it checks the real tree; SDK alternative understates retry cost; `list[str]` hints need `from __future__ import annotations` on 3.8; cost estimate needs a breakdown.

## Inventive catalyst (Mode: REVIEW)

Four false compromises found; vendor limits (4M window, temperature 1, max_tokens advice, rate-limit pools) are not false compromises.

1. **Major. Coverage vs. one request.** The fixed include list plus "drop the largest files" leaves a permanent blind spot that looks like full coverage. Fix: a stable core set plus a seeded rotating slice (ISO week) filling the budget; record the slice and coverage cycle. Liabilities: findings in non-core files can wait N weeks; week-to-week issue noise.
2. **Major. Retry budget exceeds job timeout.** 4 attempts x 900 s is ~61 min vs a 30 min job; the job is killed before `status: failed` is written. Fix: a total `--deadline` under the job timeout; attempt timeout = min(900, remaining); step timeout below job timeout.
3. **Major. Failure is silent.** Leaving the issue untouched on failure hides a stale report (for example when credit runs out). Fix: rewrite only a status header line on failure; after 3 consecutive failures post one comment.
4. **Nit. Cached input never pursued.** Put shared content first in a deterministic order and mode-specific content last, only if SubQ caches by prefix (undocumented; check `cached_tokens` once).
