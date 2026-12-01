# Stage 5: Initial Zoom Out Review

Target: design_draft.md (first draft). Reviewers ran in fresh subagents that saw only the draft, the files it names, and the upstream plugin at commit d306fb1.

## Inventive Catalyst (Mode: REVIEW)

9 findings: 6 Major, 3 Nit. No Blocker.

1. Major. Four copies of the gate, test and workflow will drift, which is the same problem Alternative A rejects. Proposed: one reusable workflow, with thin callers.
2. Major. The "beside" rule is too loose. (a) Any old reviewed design passes. (b) A single-file design checks the whole `docs/designs/` folder, so any legacy `.review.md` there passes for every design, and so does `Design: docs/designs/.`. (c) Open readiness blockers are not checked. Proposed: require a dated sub-folder with `design.md` and `consolidated_review_report.md`, and allow legacy files only by exact sibling name.
3. Major. Provenance is unpinned. The marketplace has no ref, and the skill's "newest cache folder" step breaks upstream's rule "Never guess a cache version". Proposed: use only the plugin variable or the pinned clone, and record the plugin commit in the report.
4. Major. The gate job installs pytest from PyPI on every PR, and warn mode does not cover that step. Proposed: move the self-test to its own job, filtered by path.
5. Major. The scoreboard counts any `Design:` line, does not page per-PR files past 100, and only writes to a log nobody reads. Proposed: reuse `evaluate()`, paginate, and list the unaccounted PRs.
6. Major. A skip with 10+ characters costs an agent nothing. Proposed: skip categories (`mechanical`, `revert`, `generated`, `hotfix`, `other`), broken down on the scoreboard.
7. Nit. G4 does not mention the `egm:design` label.
8. Nit. The failure message says "egm-cloud skill", but the skill is `egm-run`.
9. Nit. A small PR with a mistyped `Design:` path fails, which contradicts CUJ 4.

## Zoom Out (Skeptical Architect)

Verdict: not ready. 5 Major, 6 Nit, no Blocker. Context check passes. No false compromise detected.

- M1. The rejection of Alternative A argues against the plan's own four copies. dayglass already fetches shared scripts from aplus-loop pinned by commit and sha256 (`aplus-collect.yml`). Use that.
- M2. The track rule is written in up to 14 places, and the copies already disagree. Keep one source of truth.
- M3. Two plugin versions are in play: the marketplace is unpinned and the skill picks the "newest" cache folder, while the Non-Goal claims a pin.
- M4. The verification plan cannot pass in three repos, because the design folder exists only in one. There is no home for designs that span repos.
- M5. The counting rule fits Python and JS only. Swift `Tests/` and `*Tests.swift` would count as code.
- N1. Upstream already has `pr-scope-advisory.yml`, which the design does not mention. Align with it.
- N2. The `egm:design` label appears from nowhere.
- N3. Config knobs (`EGM_MIN_CODE_LINES`, `EGM_GATE_MODE`) have no user.
- N4. The scoreboard goes where nobody looks. The 30-day window, reported weekly, counts each PR four times.
- N5. The self-test runs on every PR event and overlaps with existing CI.
- N6. The architecture section has too much detail. The fuzzy fourth "beside" variant should go. CodeRabbit and the drift report do not trace to a goal.

## Resolution (Elephant), applied in revision 2

| Finding | Action |
|---|---|
| Catalyst 1, Zoom M1 | One gate script in aplus-loop. The other repos fetch it pinned by commit and sha256, as `aplus-collect.yml` already does. Added Alternative E (reusable workflow), rejected. |
| Catalyst 2 | The `Design:` path must be strictly inside `docs/designs/`. A folder needs `design.md` and `consolidated_review_report.md` with `EGM verdict: GO`. A legacy file needs its exact `<name>.review.md`. The fuzzy variant was removed. |
| Catalyst 3, Zoom M3 | Marketplace pinned with `ref` (the schema accepts a full commit id). The cache tier was dropped from the skill. Reports record `EGM plugin: ...@d306fb1`. |
| Catalyst 4, Zoom N5 | The self-test moved into aplus-loop's normal unittest CI (3.8, 3.10, 3.12). The gate job installs nothing. |
| Catalyst 5, Zoom N4 | The scoreboard uses the same `design_status` rule, paginates files, uses a 7-day window, and updates one "EGM scoreboard" issue in place, listing unaccounted PR numbers. |
| Catalyst 6 | Skip needs a category (`mechanical`, `revert`, `generated`, `hotfix`, `rollout`, `other`) plus a reason. The scoreboard breaks skips down by category. |
| Catalyst 7, Zoom N2 | The label was dropped. |
| Catalyst 8 | The message now names `egm-run`. |
| Catalyst 9 | The precedence is now stated: a `Design:` line is always validated (CUJ 4 updated). |
| Zoom M2 | `egm-run/SKILL.md` is the single rule home. CLAUDE.md and AGENTS.md link to it with a three-sentence summary. The script holds only the threshold. |
| Zoom M4 | The design lives in aplus-loop, the gate's home. Other repos use `EGM: skip - rollout: ...` (CUJ 6). |
| Zoom M5 | Matching ignores case and covers Swift test folders and files. A test covers it. |
| Zoom N1 | Added Alternative D. The counting rule follows its regex. |
| Zoom N3 | Both env knobs were removed. Rollback is deleting the workflow. |
| Zoom N6 | Detail moved to the implementation plan. G6 was added for drift and CodeRabbit. |
