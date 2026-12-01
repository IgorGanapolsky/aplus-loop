# Stage 7: Critic Review

Target: design_draft.md, revision 3, FeatureRange lines 1-302. Three fresh Goldfish subagents reviewed it: design critic, structural, and style. The design critic and structural reviewers used feature-spec-standard.md.

## Design critic (egm-design)

No Blocker. 8 Major, 8 Nit.

**Major**

1. Grandfathering is false for ThumbGate's `tech-debt-audit-20261113-review.md`, which uses a hyphen. The doc counts are wrong: 9 and 8 design docs, not 11 and 9, and 14 unreviewed, not 17.
2. The gate-pin bump is claimed, but the skill does not contain it.
3. Alternative B's rejection is not supported by the data: there were no instructions to fail.
4. A red check that is not required is advisory in practice. The doc never says what happens after a FAIL. Alternative D's reason only restates the choice.
5. The counting rule does not follow upstream. Skill and agent Markdown is excluded, `.github/` is excluded, `go.sum`, `Package.resolved` and `.pbxproj` are counted, and the rule would match `Contest.swift`.
6. There is no Risks & Mitigations section. Missing: infra failure, merge conflict, the `other` loophole, a PR that changes its own gate, a blocked clone, and Codex.
7. The cost ignores review tokens and time. There is no estimate and no cap.
8. There are no success criteria, and the 200-line threshold is not justified. The reason given for rejecting Alternative C is circular.

**Nit**

- The verdict regex accepts "GO (open blockers: 3)" anywhere in the report.
- The `EGM plugin` line is not checked.
- Codex is not covered.
- G6 and item 12 name different repo scopes.
- A `Design:` line inside fenced or quoted text is still parsed.
- The bot list is fixed rather than matched by `user.type`.
- Actions are not pinned by SHA, and the diagram note is vague.
- Q1 has no step to resolve it.

## Structural (egm-structural, standard: feature-spec)

1 Blocker, 4 Major, 11 Nit.

**Blocker**

1. The required "Risks & Mitigations" section is missing. Failure modes not covered:
   - raw.githubusercontent.com is down;
   - a pin or sha256 mismatch;
   - API paging or rate limits;
   - a label or issue write fails;
   - a forged or stale verdict;
   - PRs with more than 3000 files.

**Major**

2. Core definitions point at "item 1", which is outside the reviewed range and ambiguous.
3. Not one reference is a real link.
4. The diagram calls the check "check", but G4 calls it `gate`.
5. Alternatives use an uneven template, and some rejection reasons only restate the cons.

**Nit**

- Section names differ from the standard.
- Open Questions sits in the wrong place.
- The tracks note holds content that does not belong there.
- `egm-lite` is used before it is introduced.
- Table formatting is inconsistent.
- The always-validate paragraph dangles.
- The order inside G5 is off.
- CUJs 4 and 5 lack "When".
- An inline literal is split across lines.
- The diagram is misaligned.
- Line wrapping and horizontal rules are inconsistent.

## Style (egm-style)

No Blockers. 5 Major, 9 Nit.

**Major**

1. "item 1" is referenced from the FeatureRange but is not reachable there.
2. The Non-Goals claim the scoreboard lists linked PRs, but G5 does not say so.
3. Alternative B claims instructions failed, but there were no instructions to fail.
4. The "monthly pin check" is undefined.
5. "So big changes are designed inside the same session" is inferred, not shown by the data.

**Nit**

- An overclaim about Goldfish assumptions.
- Awkward wording in the tracks note.
- The always-validate sentence is misplaced.
- The order of the G5 definition.
- "unaccounted" and "did neither" are used for the same thing.
- CUJ 5 wording.
- CUJ 6 is a fragment.
- "copy" is reused with two meanings.
- Prediction language, an unverified "tested" claim, and the spelling "favour".
- "Treated as data" is vague, and the rollback wording is unclear.

## Resolution (Elephant), applied in revision 4 and the code

| Findings | Action |
|---|---|
| Critic 1 | Recounted to 17 docs, 3 reviewed and 14 unreviewed, with the three reviewed files named. The gate accepts `-review.md` as well as `.review.md` (tested). |
| Critic 2, Style 4 | Skill section 5 now covers the plugin pin and the gate pin. The scoreboard prints the gate commit. |
| Critic 3, Style 3, Structural 5 | Alternative B is rewritten: instructions give no measurement, and G7 needs one. All alternatives now have Pros, Cons and a reason. |
| Critic 4 | Added "Never merge over a red EGM check" to the skill and the instruction files. The Non-Goals say how it is enforced until branch protection is on. Alternative D's reason is rewritten. |
| Critic 5 | The counting rule is rewritten. Markdown under `skills/`, `agents/` and `prompts/` counts as code, and so does `.github/workflows/`. `go.sum`, `Package.resolved` and `.pbxproj` are not code. The Swift test rule is case-sensitive, so `Latest.swift` and `Contest.swift` count. Differences from upstream are stated. Tests were added. |
| Critic 6, Structural 1 (Blocker) | Added a Risks & Mitigations section with 13 risks. The code changes: retry and an infrastructure-error message on fetch, a message on hash mismatch, the aplus-loop gate runs the base branch's script, the skill stops on a blocked clone, and Codex instructions are added. |
| Critic 7 | Measured 618 merged non-bot PRs over 30 days: median 67, p75 211, p90 432 code lines. At 200 lines that is 166 designs a month, so the threshold is raised to 400 (about 70 a month). Review cost is in Risks. The drift report is capped at 10 designs per repo. |
| Critic 8 | Added G7: after 4 weeks, coverage of at least 80%, `other` skips under 10%, and 0 unaccounted PRs. It also sets when to revisit the threshold. The 400-line threshold is justified by the measured distribution. |
| Critic nits | The verdict must be exactly `GO (open blockers: 0)` within the first 5 non-empty lines (tested). The plugin line is a stated Non-Goal. Codex is covered by G2. Fenced and quoted lines are ignored (tested). Bots are also detected by `user.type`. `actions/checkout` is pinned by SHA (v4.2.2, verified with `git ls-remote`). Q1 has a resolution step. |
| Structural 2, Style 1 | The gate rule is now spelled out under Proposed Architecture, and G4 links to it. |
| Structural 3 | Real links added for upstream, the dayglass and ThumbGate design folders, `aplus-collect.yml` and `pr-scope-advisory.yml`. |
| Structural 4 | The diagram names jobs `gate` and `scoreboard`. |
| Structural nits | Sections renamed (Problem Statement, Goals & Non-Goals, Proposed Architecture). Open Questions moved after Risks. `egm-lite` introduced. Given, When and Then added to every CUJ. The verdict lines are in a code block. |
| Style 2 | G5 now lists linked PRs with their designs, and the scoreboard code prints them. |
| Style 5 and nits | The Problem conclusion is calibrated. Goldfish wording, CUJ wording, "follows" vs "copies", American spelling, the "treated as data" behavior and the rollback wording are fixed. |
