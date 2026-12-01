# Stage 8: Intermediate Zoom Out

Target: design_draft.md, revision 4. A fresh zoom-out Goldfish compared it with the stage 5 and stage 6 reports, the critic report, the code, and upstream.

The context check passes. No Blocker, 4 Major, 6 Nit. One possible false compromise was flagged: stage 5's "does not trace to a goal" finding was answered by adding goal G6 instead of questioning the drift job (see M2).

## Major

1. **The base-branch gate script does not stop a PR from loosening its own gate.** GitHub runs the PR's own workflow file, and the fallback to the PR's copy runs on any curl failure.
2. **G6 (drift task and CodeRabbit) is scope creep.** Drift is now run in two places: the skill and the scheduled task. It does not address the root problem.
3. **G7 coverage counts legitimate skips as misses.** The 80% target can be impossible by construction.
4. **The PR counts contradict each other** (703 vs 618 vs about 250) with no explanation.

## Nit

- The full non-code list sits at architecture level, and the rule is written in three places.
- The rule for `.github/workflows/` is vacuous.
- `prompts/` is wrongly attributed to upstream.
- The gate and the scoreboard disagree on a broken `Design:` line that also has a skip.
- Alternative E's "must pin a ref" applies equally to the chosen design.
- The wording of the gate pin is unclear.

## Resolution (Elephant), applied in revision 5 and the code

| Finding | Action |
|---|---|
| M1 | Dropped the base-branch fetch. aplus-loop runs its own copy. The Risks row now says self-loosening is an accepted trade-off that CI cannot prevent. The backstops are CodeRabbit, "never merge over red", and the pinned scoreboard. |
| M2 | Cut the scheduled drift task. Drift stays as a skill instruction, and a scheduled job is now a Non-Goal until reviewed designs pile up. CodeRabbit stays as a plan item, not a goal. Goals renumbered: G6 is now success criteria. |
| M3 | Coverage is now (reviewed designs + skips other than `other`) / needed. The scoreboard also shows the reviewed-design share on its own. The code changed. |
| M4 | 703 is the PR-listing count. 618 is the measured subset, because the measuring script read at most 500 closed PRs per repo and one diff was unavailable. Both numbers are stated. The early "about 250" came from a first draft that read only 100 PRs per repo, and it no longer appears. |
| Nit: altitude | The architecture now has a summary with a pointer to `is_code()` and its tests. The exact list sits only in plan item 1. |
| Nit: workflows | Now stated as "not excluded" instead of as a special rule. |
| Nit: `prompts/` | Now attributed to us, not upstream. |
| Nit: precedence | The scoreboard counts a broken `Design:` line as unaccounted, the same as the gate. |
| Nit: Alternative E | The con is reworded. |
| Nit: pin wording | Item 10 now says "the newest aplus-loop main commit that changed the script". |
