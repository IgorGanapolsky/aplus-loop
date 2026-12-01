# Stage 9: Implementation Readiness Review

Target: design_draft.md, revision 5, DetailedRange (Detailed Implementation Plan onward). Three fresh Goldfish subagents reviewed it: implementation readiness, codebase details, and style. Revision 6 resolves every finding below.

## Implementation readiness (egm-implementation-readiness)

No Blocker. 8 Major.

| # | Finding | Resolution in revision 6 |
|---|---|---|
| M1 | Precedence between a `Design:` line and a skip line is not stated. | Gate rule: "A `Design:` line always takes precedence over a skip line." |
| M2 | The regex tolerances (bold, backticks, dashes, exact verdict) are not written down. | New "Lenient parsing" bullet, and `VERDICT_RE`, `DESIGN_RE`, `SKIP_RE` are spelled out under Constants. |
| M3 | `is_code` hides the exception for agent Markdown under `docs/` and `tests/`. | `is_code` now states it, with `docs/skills/x.md` as the example. |
| M4 | The diagram says aplus-loop runs its base branch's copy, and the NFR claims a sha256 check there. | Diagram fixed (aplus-loop runs its own checked-out copy). The sha256 NFR is scoped to caller repos. |
| M5 | Item 3 does not list every difference from the caller workflow. | Item 3 lists all four: no pins, no curl/sha256, sparse checkout with cone mode off, and `EGM_GATE_COMMIT: ${{ github.sha }}`. |
| M6 | Scoreboard tests are not named. | Item 2 names each scoreboard case. |
| M7 | Skill copies may drift between repos. | Item 5: byte-identical in all four repos; aplus-loop is the source. |
| M8 | ThumbGate's home-grown EGM hooks are not addressed. | New item 10: the task wrapper's Feature lines point at the skill; the session-start hook stays. |

## Codebase details (egm-codebase-details)

No Blocker. 7 Major.

| # | Finding | Resolution in revision 6 |
|---|---|---|
| M4 | An interactive review writes no consolidated report, so a finished design would fail the gate. | The skill now says the Elephant writes `consolidated_review_report.md` in every mode. Risks row added. |
| M5 | dayglass has CodeRabbit `auto_review.enabled: false`, so it is not a backstop there. | Risks row added; Codex review and the scoreboard are the backstops. |
| M6 | ThumbGate allows direct pushes to `main`, which bypass the gate. | Risks row added as an accepted blind spot; ThumbGate's ship-gate treats a failing non-optional check as red. |
| M7 | Settings are new in three repos but merged in ThumbGate. | Item 6 says which. |
| M8 | PR template file names differ per repo. | Item 8 names the file per repo and whether it is created or appended. |
| M9 | `CLAUDE.md`/`AGENTS.md` create vs append is inconsistent. | Item 7: create whichever is missing, append the same section. |
| M10 | Codex could run upstream's latest instead of the pin. | The skill tells Codex to use the pinned clone. Item 5 states it. |

## Style (egm-style)

No Blocker. 6 Major, 5 Nit.

| # | Finding | Resolution in revision 6 |
|---|---|---|
| M1 | "Only place the rule is written" is contradicted by items 7 and 9. | Item 5 now says the skill is authoritative and wins on conflict. |
| M2 | Item 3 says "one difference" but there are more. | Fixed (see readiness M5). |
| M3 | Cron glossed as "9 AM Eastern". | "Mondays 14:00 UTC, which is 9 AM EST or 10 AM EDT". |
| M4 | The CI claim and the count of 19 tests are not verifiable. | Item 2 names `ci.yml`, its jobs and `python -m unittest discover -s tests`. The fixed count is dropped in favour of named cases. |
| M5 | The issue lookup key and the label creation claim are vague. | Exact title among open issues with the label; PATCH or POST; Order step 4 verifies the label. |
| M6 | `NOT_CODE_RE` is defined in the wrong place. | Moved under Constants. |
| Nit | Exit codes, error message text, skip categories, "another cache", "short summary". | Exit codes "0 on pass, 1 on fail"; both `::error::` messages quoted; skip categories named in the Gate rule; "another folder under `~/.claude/plugins/cache/`"; item 7 lists the section's content. |

Also added: `Api.pages` caps (30 pages, 3 for the issue lookup), "Merged PRs" includes bots, placeholders `__COMMIT__`/`__SHA256__` must be replaced before merge, and a caller-repo scoreboard dispatch in Order step 4.

## Verdict after resolution

GO after one re-audit (below).

## Re-audit of revision 6

One fresh implementation-readiness Goldfish re-checked every row above against the doc and the code in all four repos. All resolutions are present and the plan matches the code. No Blocker, no Major, 4 Nits:

1. Item 3 pointed to item 10 instead of item 11. Fixed in revision 7.
2. A section heading mentioned item 10 in the wrong section. Fixed.
3. A bare `Design: docs/designs/` did not match `DESIGN_RE`, so on a small PR it was ignored instead of rejected. Fixed in the script (the path may be empty, so `check_local` rejects the root) with a new test.
4. `**Design:**` (colon inside the bold) was ignored. The script now accepts it, for `EGM:` too, and the same new test covers it.

Verdict: GO (open blockers: 0).
