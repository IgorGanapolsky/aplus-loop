# Stage 6: Comprehension Test

Target: design_draft.md, revision 2. FeatureRange is lines 1-229; DetailedRange is lines 230-355. The reviewer was a fresh subagent that read only the document and its persona file. It used no document standard.

## What this proposes

The document adopts Google's Elephant-Goldfish Model (EGM) in four repos: dayglass, dayglass-mac, aplus-loop and ThumbGate. Large changes get a written spec, reviewed by reviewers with a fresh context, before any code is built.

- **Plugin:** each repo's `.claude/settings.json` declares the official `egm@egm` plugin, pinned to one commit. Where the plugin does not load, a repo-local `egm-run` skill clones that same commit. That skill file is also the only place the "which track to use" rule lives.
- **CI gate:** one Python gate script lives in aplus-loop. The other three repos download it and verify its sha256. It fails any PR with 200 or more lines of code unless the PR has one of:
  - a valid `Design:` line pointing at a design folder that holds `design.md` and a report containing `EGM verdict: GO`;
  - a legacy design file with a `.review.md` beside it;
  - a categorised `EGM: skip` line.
- **Scoreboard:** a Monday cron job updates one "EGM scoreboard" issue per repo with coverage numbers and the PRs that had neither a design nor a skip.
- **Drift:** a monthly drift report and CodeRabbit instructions are meant to keep specs and code in step.

## How the existing system works, per this document

- Several kinds of agent work in the four repos: Claude Code (cloud threads and a Mac), Codex, and bots.
- Today, review happens only on pull requests, through CodeRabbit and Codex review, after the code is written.
- In the last month about 250 PRs merged. 4 linked a design doc and 2 linked a fresh-context review.
- Of 20 design docs in dayglass and ThumbGate, 3 were reviewed.
- Nothing asks for designs or checks them, and the EGM plugin is not installed anywhere.
- dayglass already has a workflow, `aplus-collect.yml`, that downloads a script from the public aplus-loop repo and checks its sha256. The new gate reuses that pattern.

## Findings

No Blocker. 7 Major, 14 Nit.

**Major**

1. The document never explains what EGM is: no primer, and no link. Terms used without a definition: Elephant, Goldfish, stages, `concepts_brief.md`, blockers, personas, standards, `/egm:egm-*`, drift report.
2. The rule for the full, lite and no track is never stated, even in summary. It is also unclear how a track relates to the 200-line gate.
3. "Lines of code" is not defined exactly. Additions only, or additions plus deletions? The non-code list ends with "and similar", and "upstream" is never named.
4. The document does not say who writes `EGM verdict: GO` or where it goes. A pass proves only that a report says GO, and the document should say so.
5. The legacy option is described as files, not as a PR line. It is not said whether the legacy `.review.md` needs a verdict.
6. Coverage gaps:
   - G3 says `AGENTS.md` links to the skill, but item 7 adds it only in two repos.
   - G6 relies on CodeRabbit to compare code with a linked design. The instruction targets only design files, and only in two repos.
7. The monthly drift report has no owner, no trigger and no output.

**Nit**

1. dayglass-mac's visibility is unclear.
2. "Not the folder itself" is unclear.
3. CUJ 3 says "two lines" where G4 lists three options.
4. "Step 1" is ambiguous.
5. Item 3 refers forward to item 10.
6. The bots are not named, and it is not said whether they are counted on the scoreboard.
7. "Needed a design" is not defined.
8. The scoreboard's label and env vars are not specified.
9. The check name is not tied to a workflow or job.
10. The format of the `EGM plugin` line is not given.
11. The ref used by the sparse checkout is not given.
12. Jargon: `egm@egm`, "cloud thread", "Stage 5".
13. The signatures need `from __future__ import annotations` to run on Python 3.8.
14. The document does not say how callers pick up a fix to the gate script.

## Resolution (Elephant), applied in revision 3

- **Major 1:** added a "What EGM is" primer, with a link and a glossary.
- **Major 2:** added a track summary, with its relation to the gate.
- **Major 3:** "code lines" is now exact: additions plus deletions in files that do not match the listed pattern, which is written out in full. Upstream is named.
- **Major 4:**
  - Ownership is stated: the Elephant session writes the verdict, and only after stage 9 has no open blocker.
  - The pass message now says "review report says GO".
  - The Non-Goals say the gate trusts the recorded verdict.
- **Major 5:** a legacy design is linked with the same `Design:` line, and its `.review.md` only needs to exist. It is grandfathered.
- **Major 6:**
  - `AGENTS.md` is now added or created in all four repos.
  - G6 is narrowed to what the CodeRabbit config does: it checks design-doc quality in the repos with a `.coderabbit.yaml`.
  - The claim that CodeRabbit checks code against the design was removed.
- **Major 7:** a monthly Claude Code cloud task, owned by this project, runs `egm-drift-report` on each repo's `docs/designs/`. It opens a PR with doc fixes, or a note when code is wrong.
- **Nits 1-14:** all fixed in the text.
- **Code change for Major 4:** the pass message now reads "review report says GO".
