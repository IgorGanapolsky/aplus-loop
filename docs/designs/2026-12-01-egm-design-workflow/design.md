# Elephant-Goldfish design workflow for our repos

*   **Author:** Claude (Elephant session), for the repo owner
*   **Status:** Approved. This is revision 7, written after all review stages (5 to 9) and the stage 9 re-audit.
*   **Date:** 2026-12-01
*   **Home:** this file is in `aplus-loop`, which also hosts the CI gate script.

--------------------------------------------------------------------------------

## Overview

This design brings Google's Elephant-Goldfish Model (EGM) into four GitHub
repositories owned by `IgorGanapolsky`:

*   `dayglass` (private);
*   `dayglass-mac`, `aplus-loop` and `ThumbGate` (all public).

The aim is that the largest and riskiest changes are designed in a spec, and
reviewers with a fresh context check that spec before any code is written.
Claude Code (cloud sessions and a Mac), Codex and bots all work in these
repos. Today the only reviews happen on pull requests (CodeRabbit, Codex
review), after the code already exists.

### What EGM is

EGM is a method and an open-source plugin from Google:
[google/elephant-goldfish-model](https://github.com/google/elephant-goldfish-model)
(Apache-2.0). It is called "upstream" below, and it ships versions for
Claude Code and for Codex.

*   **Elephant**: the long-context session that knows the project. It
    discusses the problem with the user and writes the spec. It does not
    write code.
*   **Goldfish**: a reviewer subagent that starts with a fresh context. It
    reads only the spec and the files the spec links. It does not inherit the
    Elephant's conversation.
*   **Skills**, in order of use:
    1.  `egm-brainstorm` writes `concepts_brief.md`.
    2.  `egm-draft` writes `design_draft.md`.
    3.  `egm-review` runs Goldfish reviewers in five stages, numbered 5 to
        9: zoom-out, comprehension, critique, a second zoom-out, and
        implementation readiness. Each stage writes a report, and ranks its
        findings Blocker, Major or Nit.
    4.  `egm-resolve` fixes the findings.

    Two more skills sit outside that sequence. `egm-lite` is a short
    checklist and review for small changes. `egm-drift-report` compares
    specs with the code.
*   **Personas and standards**: Markdown files in the plugin that tell each
    Goldfish what to check.
*   **Naming**: in Claude Code, the skills run as `/egm:egm-<name>`.
    `egm@egm` means the plugin `egm` from the marketplace `egm`.

A **cloud session** is a Claude Code session that runs in Anthropic's cloud,
not on the owner's Mac.

## Problem Statement

Between November 1 and December 1, 2026, 703 pull requests by people or
agents (not bots) merged across the four repos. This count comes from the PR
listing.

*   Only 15 of them (2%) mention a design doc in their description.
*   The design folders hold 17 design docs: 9 in
    [dayglass](https://github.com/IgorGanapolsky/dayglass/tree/main/docs/designs)
    and 8 in
    [ThumbGate](https://github.com/IgorGanapolsky/ThumbGate/tree/main/docs/designs).
*   Only 3 of those 17 docs have a fresh-context review saved beside them:
    *   `dayglass/docs/designs/grounded-answers.review.md`;
    *   `dayglass/docs/designs/2026-11-17-chat-truth-and-speed.review.md`;
    *   `ThumbGate/docs/designs/tech-debt-audit-20261113-review.md`.

Nothing asks for design docs, nothing checks them, and the official plugin is
not installed in any of the repos. As a result, most large changes get no
review until the code exists.

## Goals & Non-Goals

### Goals

*   **G1: The plugin is offered in every session.** Every Claude Code
    session that opens one of the four repos is offered the official
    `egm@egm` plugin, pinned to commit
    `d306fb1fe813115d2ee5da11abb3fc949f4962ee`. Nobody has to install it by
    hand.
*   **G2: Cloud sessions and Codex use the same pinned plugin.** A session
    where the plugin is not loaded instead clones upstream at that same
    commit and follows its skill files. Codex follows upstream's Codex guide
    and starts reviewers with `spawn_agent`.
*   **G3: One rule, in one place.** The rule for which track to use lives in
    one file per repo: `.claude/skills/egm-run/SKILL.md`. `CLAUDE.md` and
    `AGENTS.md` in all four repos link to it.
*   **G4: A CI gate on large PRs.** Its exact rule is in
    [Gate rule](#gate-rule) under Proposed Architecture.
*   **G5: A weekly scoreboard issue.** Every Monday, each repo updates one
    open issue, titled "EGM scoreboard", in place. For the last 7 days it
    shows:
    *   merged PRs;
    *   PRs that needed a design;
    *   PRs that linked a design meeting the G4 rule, with each PR number and
        its design, so a person can spot-check them;
    *   skips, counted by category;
    *   the numbers of PRs that did none of these;
    *   attention flags;
    *   the commit of the gate script that ran.

    A PR "needed a design" when it merged in the window, had 400 or more
    code lines, and was not by a bot.
*   **G6: Success is measured.** After 4 weeks (by December 29, 2026), every
    repo's scoreboard should show all three of the following.
    *   **Coverage of at least 80%.** Coverage counts PRs that linked a
        reviewed design plus PRs that skipped with a category other than
        `other`, divided by the PRs that needed a design. An honest
        `mechanical`, `revert`, `generated`, `hotfix` or `rollout` skip is
        therefore not a miss. The scoreboard also shows the reviewed-design
        share on its own.
    *   `other` skips under 10% of PRs that needed a design;
    *   0 unaccounted PRs in the latest week.

    If coverage misses 80%, revisit the threshold and the track rule.

### Non-Goals

*   **Copying or forking the plugin's personas, standards or skills.**
*   **Making the check a required status in branch protection.** That is the
    owner's decision. Until then, the rule "never merge over a red EGM check"
    is enforced by the instructions, and the scoreboard catches misses.
*   **Proving in CI that a review happened.** The gate trusts the verdict
    line. The skill lets only the Elephant write that line, and only when
    stage 9 has no open Blocker. A pass message says "review report says
    GO", nothing stronger.
*   **Checking the `EGM plugin:` line.** It is recorded for people to read
    and is not checked.
*   **Checking that a linked design matches the PR.** Nothing does this
    automatically. The scoreboard lists every link for a spot-check.
*   **Reviewing the 14 existing design docs that have no review.**
*   **A scheduled drift job.** The skill tells sessions to run
    `egm-drift-report` (at most 10 designs) when they work on designs. A
    separate scheduled job is deferred until the scoreboard shows reviewed
    designs piling up. Today there are only 3.

## Critical User Journeys (CUJs)

### CUJ 1: A large feature, designed first

*   **Given**: An agent is asked to add a feature that will change 600 code
    lines.
*   **When**: The agent works through these steps:
    1.  It reads `CLAUDE.md`, which points it to `egm-run`.
    2.  It runs brainstorm, draft and review into
        `docs/designs/2026-12-03-feature/`.
    3.  It resolves every Blocker.
    4.  It renames the draft to `design.md` and starts
        `consolidated_review_report.md` with these two lines:

        ```text
        EGM verdict: GO (open blockers: 0)
        EGM plugin: google/elephant-goldfish-model@d306fb1
        ```

    5.  It builds the feature.
    6.  It opens a PR whose description contains
        `Design: docs/designs/2026-12-03-feature/`.
*   **Then**: The `EGM design gate / gate` check passes with
    `ok: design docs/designs/2026-12-03-feature/ review report says GO`.

### CUJ 2: A large mechanical change

*   **Given**: A rename changes 900 lines and does not change behavior.
*   **When**: The PR description says
    `EGM: skip - mechanical: rename only, no behavior change`.
*   **Then**: The gate passes, and the scoreboard counts one `mechanical`
    skip.

### CUJ 3: A large change with no design

*   **Given**: A PR changes 450 code lines, and its description has neither
    line.
*   **When**: The gate runs.
*   **Then**: The check fails. Its log shows the two lines that would fix it:
    a `Design:` line or an `EGM: skip` line. If the PR is merged anyway, the
    next scoreboard lists it as unaccounted.

### CUJ 4: A small fix

*   **Given**: A PR changes 30 code lines and has no `Design:` line.
*   **When**: The gate runs.
*   **Then**: The gate passes with "small change".

### CUJ 5: A design that is not ready

*   **Given**: A PR links a design folder, and one of these is true:
    *   the report starts with `EGM verdict: NO-GO (open blockers: 2)`;
    *   the folder has only `design_draft.md`.
*   **When**: The gate runs.
*   **Then**: The gate fails and names the condition that failed.

### CUJ 6: Rolling out a design that lives in another repo

*   **Given**: A PR rolls out this design in `dayglass`, `dayglass-mac` or
    `ThumbGate`.
*   **When**: Its description says
    `EGM: skip - rollout: design in IgorGanapolsky/aplus-loop docs/designs/2026-12-01-egm-design-workflow`.
*   **Then**: The gate passes.

## Proposed Architecture

```text
 agent session ─reads─> CLAUDE.md / AGENTS.md ─links─> .claude/skills/egm-run/SKILL.md (the rule)
      │
      ├─ plugin loaded (settings.json, pinned ref) ──> /egm:egm-* commands
      └─ not loaded ──> clone upstream @d306fb1, follow its SKILL.md files
                           │
                           v
      docs/designs/<date-slug>/  concepts_brief.md, design.md, stage reports,
                                 consolidated_review_report.md ("EGM verdict: GO ...")

 aplus-loop/scripts/egm_design_gate.py   one copy; unit tests run in aplus-loop CI
      ^  callers fetch it by commit and verify its sha256
      │  (aplus-loop runs its own checked-out copy: the PR merge ref)
 <repo>/.github/workflows/egm-design-gate.yml
      ├─ job "gate"        on pull_request ──> egm_design_gate.py check
      └─ job "scoreboard"  Mondays ──────────> egm_design_gate.py scoreboard ──> "EGM scoreboard" issue
```

### Gate rule

*   **Code lines.** For each changed file, GitHub reports additions and
    deletions. "Code lines" is the sum of the two, over every file that is
    code.
*   **What counts as code.** Files that are not docs, tests, lockfiles or
    media count as code. Markdown under `skills/`, `agents/` or `prompts/`
    also counts as code, because it defines agents. `.github/workflows/` is
    not excluded, so workflows count as code.
    *   This follows upstream's
        [`pr-scope-advisory.yml`](https://github.com/google/elephant-goldfish-model/blob/d306fb1fe813115d2ee5da11abb3fc949f4962ee/.github/workflows/pr-scope-advisory.yml),
        which also counts `skills/` and `agents/` Markdown. Adding
        `prompts/` is our own change.
    *   Unlike upstream, we also exclude all other Markdown, media files,
        and Swift, Xcode and Go lockfiles.
    *   The exact rule is `is_code()` in plan item 1. Its tests
        (item 2) are the reference.
*   **Threshold: 400 code lines.**
    *   Code lines were measured on 618 of the 703 PRs. The measuring
        script read at most 500 closed PRs per repo, which cut
        ThumbGate's month short, and one ThumbGate diff was unavailable.
        *   the median PR had 67 code lines;
        *   75% of PRs had 211 or fewer;
        *   90% of PRs had 432 or fewer.
    *   A 400-line threshold therefore targets roughly the largest 10% of
        PRs: about 62 of the 618 measured, or about 70 of 703.
    *   A 200-line threshold would hit 166 a month. Each needs a full Goldfish
        review of about 10 subagent runs, so 200 lines costs too much review
        time to start with.
    *   G6 says when to revisit this number.
*   **The PR description.** Only plain lines count. Lines inside HTML
    comments, fenced code blocks or quotes (`>`) are ignored. A `Design:`
    line always takes precedence over a skip line. Among several lines of
    the same kind, the first one is used. A PR with 400 or more code lines
    passes only with one of these lines:
    *   `Design: docs/designs/<slug>/`
        *   `<slug>` must be a folder strictly below `docs/designs/`.
            `docs/designs/` itself is rejected.
        *   The folder must contain `design.md` and
            `consolidated_review_report.md`.
        *   One of the report's first five non-empty lines must be exactly
            `EGM verdict: GO (open blockers: 0)`. The match is
            case-sensitive and anchored at both ends; surrounding
            whitespace is trimmed.
    *   `Design: docs/designs/<name>.md`, for one of the 3 legacy reviewed
        docs. `<name>.review.md` or `<name>-review.md` must sit beside it.
    *   `EGM: skip - <category>: <reason>`
        *   The category is one of `mechanical`, `revert`, `generated`,
            `hotfix`, `rollout` or `other`.
        *   The reason must be at least 10 characters.
*   **A `Design:` line is checked on every PR, whatever its size.** A broken
    or missing path always fails.
*   **Lenient parsing.** The `Design:` and `EGM:` keywords may be in bold
    (`**Design**:` or `**Design:**`). A bare `Design: docs/designs/` still
    matches, so the root is rejected on every PR. The path may be wrapped in backticks. Trailing `).,`
    is stripped from the path. The skip dash may be `-`, an en dash or an
    em dash.
*   **Bots are exempt.** That covers any author whose GitHub user type is
    `Bot`, and the logins `dependabot[bot]`, `renovate[bot]` and
    `github-actions[bot]`.

### How the gate runs

*   **One copy of the script.** The script lives only in `aplus-loop`. This
    follows the pattern of
    [`dayglass/.github/workflows/aplus-collect.yml`](https://github.com/IgorGanapolsky/dayglass/blob/main/.github/workflows/aplus-collect.yml),
    which already fetches a script from `aplus-loop` pinned by commit and
    sha256.
    *   The other three repos download it from
        `raw.githubusercontent.com/IgorGanapolsky/aplus-loop/<commit>/` and
        verify its sha256.
    *   `aplus-loop` is public, so no cross-repo access is needed.
    *   `aplus-loop` itself runs its own checked-out copy.
*   **What the gate sees.** On a `pull_request` event, `actions/checkout`
    checks out `refs/pull/<n>/merge`, so the gate sees a design folder that
    the PR itself adds.
*   **Updating the gate.** A gate fix merges in `aplus-loop` first. Each
    caller then bumps `EGM_GATE_COMMIT` and `EGM_GATE_SHA256` together. The
    monthly pin check in the `egm-run` skill covers this pin and the plugin
    pin.

## Alternatives Considered

### Alternative A: Copy the plugin into each repo

*   **Pros**: Works with no network access, and we control the text.
*   **Cons**: Ten personas and five standards would need syncing with
    upstream in four repos.
*   **Reason for Rejection**: Upstream already ships Claude Code and Codex
    versions. Pinning a commit makes reviews repeatable without copying
    anything, so the copies add work and no benefit.

### Alternative B: Instructions only

*   **Pros**: No CI to maintain, and no friction on PRs.
*   **Cons**: No signal. Without a check or a count, nobody can see whether
    agents follow the rule.
*   **Reason for Rejection**: Instructions alone give no measurement, and G6
    needs one. The check costs about one minute on a runner per PR. We
    expect it to help, but the scoreboard will show whether it does.

### Alternative C: Require a design on every PR

*   **Pros**: The simplest rule.
*   **Cons**: About 700 PRs merge a month, most of them small. We expect such
    a rule would push agents toward boilerplate skips and would cost far more
    review time.
*   **Reason for Rejection**: Rejected on cost and signal. The 400-line
    threshold covers about the largest 10% of PRs. Skip categories and
    scoreboard flags keep skips visible.

### Alternative D: Upstream's advisory comment workflow

The workflow is
[`pr-scope-advisory.yml`](https://github.com/google/elephant-goldfish-model/blob/d306fb1fe813115d2ee5da11abb3fc949f4962ee/.github/workflows/pr-scope-advisory.yml).

*   **Pros**: Already written. It only advises and never blocks.
*   **Cons**: It needs `pull_request_target` with write permissions. It
    relies on upstream's PR template tracks. It does not check for a review.
*   **Reason for Rejection**: Rejected because of its write-scoped trigger
    and because it does not check reviews. We reuse its counting idea.

### Alternative E: A reusable `workflow_call` workflow

*   **Pros**: Callers stay very short.
*   **Cons**: The called workflow needs a second checkout of `aplus-loop`
    to reach the script. That adds one layer more than the
    download-and-verify pattern that dayglass already uses. Both approaches
    pin a commit.
*   **Reason for Rejection**: Rejected as more moving parts for the same
    result.

## Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| `raw.githubusercontent.com` or the GitHub API is down | The gate fails for a reason unrelated to the design. | The script is fetched with `curl --retry 3`. On failure the job logs "EGM gate infrastructure error ... Re-run this job", so it is not mistaken for a design failure. |
| Callers run an old gate after a fix | Behavior differs between repos. | The monthly pin check is in the skill, and the scoreboard prints the gate commit it ran. |
| A hash mismatch after a bump | The gate fails. | The error says "Bump EGM_GATE_COMMIT and EGM_GATE_SHA256 together". |
| A PR changes the gate, its pin, or the workflow so that it passes itself | The gate is weakened. | Accepted trade-off. On `pull_request`, GitHub runs the PR's own workflow file, so CI cannot prevent this. The backstops are CodeRabbit review of workflow and script diffs, the rule "never merge over a red EGM check", and the scoreboard, which uses the pinned script. |
| A forged or stale `EGM verdict: GO` | A design is not really reviewed. | Accepted trade-off (see Non-Goals). The verdict must be exact and near the top of the report, the stage reports sit beside it for anyone to read, and the scoreboard lists every link. |
| `EGM: skip - other` becomes a loophole | Coverage looks fine but is not. | `other` does not count toward coverage. Scoreboard flags: `other` over 10%, or all skips over half of PRs that needed a design. |
| ThumbGate allows direct pushes to `main` | That work bypasses both the gate and the scoreboard. | Accepted blind spot, named here. The skill's rule still applies to the work itself. ThumbGate's `ship-gate` treats any non-optional failing check as red, so a red EGM check already blocks its auto-merge. |
| CodeRabbit is not always on | The backstop is weaker. | `dayglass/.coderabbit.yaml` has `auto_review.enabled: false`, and ThumbGate lists CodeRabbit as optional. There, Codex review and the scoreboard are the backstops. |
| An interactive review produces no `consolidated_review_report.md` | A finished design fails the gate. | The skill tells the Elephant to create or update that file in every mode, after the last re-run. |
| A merge conflict means there is no merge ref | The checkout fails. | The PR cannot merge in that state either. It recovers after a rebase. |
| A PR with more than 3,000 files | The GitHub files API stops listing at 3,000 files, so the count is too low. | Accepted. Such PRs are rare and nearly always generated, and they still show up on the scoreboard. |
| Scoreboard runs hit API limits | The scoreboard is late or partial. | A 7-day window, and paging stops when the window ends. A failed run is visible in Actions and runs again next week. |
| Issue or label creation is refused | No scoreboard issue appears. | The table is also written to the run summary. |
| The plugin is not auto-installed in cloud sessions (Q1) | The plugin commands are missing. | The skill clones the pinned commit instead. If cloning is blocked, the skill stops and says so, and it never reviews in the same context. |
| Review cost: about 70 full designs a month, each about 10 subagent runs | Uses plan time and tokens. No money is spent. | The 400-line threshold and the lite track for small changes. The drift report is capped at 10 designs per run. G6 revisits the threshold. |
| Codex sessions do not have the Claude plugin | Codex skips the workflow. | `AGENTS.md` links to the skill. The skill tells Codex to use upstream's Codex guide and `spawn_agent`. |

## Open Questions

*   **Q1: Do cloud sessions install a plugin declared in the project's
    `.claude/settings.json` without asking?** Resolution step: after
    rollout, open one cloud session per repo, record whether `egm@egm`
    loaded, and update this answer. Until then, the pinned clone in G2
    covers the gap.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Security**
    *   The workflow triggers on `pull_request`, not
        `pull_request_target`.
    *   It relies on `gh`, `jq`, `curl` and `python3`, which are
        preinstalled on `ubuntu-latest`.
    *   The `gate` job can only read. Only the `scoreboard` job has
        `issues: write`.
    *   The PR body is read from the event JSON file by Python. It never
        reaches a shell command.
    *   Any `Design:` path that resolves outside `docs/designs/` fails.
    *   In the caller repos, the fetched script is checked against its
        sha256 before it runs. aplus-loop runs its own checked-out copy, as
        covered in Risks.
    *   `actions/checkout` is pinned by commit SHA.
*   **Cost**
    *   It runs on free GitHub-hosted runners.
    *   The `gate` job installs no packages.
    *   Review cost is covered under Risks & Mitigations.
*   **Rollback**
    *   To turn the gate off in one repo, delete that repo's
        `.github/workflows/egm-design-gate.yml`.
    *   To remove everything in one repo, revert that repo's rollout PR.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### In `aplus-loop` (the gate's home)

1.  **`scripts/egm_design_gate.py`** (new file). It uses the Python 3.8+
    standard library only, and starts with
    `from __future__ import annotations`.
    *   **Constants**:
        *   `MIN_CODE_LINES = 400`.
        *   `SKIP_CATEGORIES`: the six skip categories.
        *   `BOT_LOGINS`: bot accounts the gate ignores.
        *   `VERDICT_RE` and `VERDICT_LINES = 5`.
        *   `DESIGN_RE` and `SKIP_RE`: the description lines the gate
            reads.
        *   `VERDICT_RE = ^EGM verdict: GO \(open blockers: 0\)$`
            (case-sensitive).
        *   `DESIGN_RE`: a line starting `Design:` (case-insensitive,
            optional bold, colon inside or outside it) followed by a path starting
            `docs/designs/` (possibly nothing after it),
            optionally in backticks.
        *   `SKIP_RE`: `EGM: skip` followed by `-`, an en dash or an em
            dash, then `<category>: <reason>` (case-insensitive).
        *   `NOT_CODE_RE` (case-insensitive). A path is not code if it has
            any of these:
            *   one of the folders `docs`, `test`, `tests`, `testdata`,
                `__tests__`, `fixtures`, `dist`, `vendor` or
                `node_modules`;
            *   a test file name: `test_*`, `*_test.*`, `*.test.*` or
                `*.spec.*`;
            *   one of the extensions `.md`, `.mdx`, `.txt`, `.rst`,
                `.lock`, `.svg`, `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`,
                `.ico`, `.mp4`, `.mov`, `.pdf`, `.csv`, `.jsonl`, `.snap` or
                `.pbxproj`;
            *   one of the file names `package-lock.json`,
                `pnpm-lock.yaml`, `poetry.lock`, `Package.resolved` or
                `go.sum`.
        *   `SWIFT_TEST_RE` (case-sensitive) matches a `*Tests/` folder, or
            a `<letter or digit>Test.swift` / `<letter or digit>Tests.swift`
            file name.
        *   `AGENT_MD_RE` matches `.md` files under `skills/`, `agents/`
            or `prompts/`.
    *   **`strip_comments(body: str) -> str`** drops HTML comments, fenced
        code blocks and lines starting with `>`.
    *   **`is_code(path: str) -> bool`**:
        *   Markdown matching `AGENT_MD_RE` is code, unless the path is also
            under `docs/` or `test(s)/`. For example, `docs/skills/x.md` is
            not code.
        *   Anything else matching `NOT_CODE_RE` or `SWIFT_TEST_RE` is not
            code.
    *   **`code_lines(files: list[dict]) -> int`** totals the code lines.
        Each item has `filename`, `additions` and `deletions`.
    *   **`design_status(names: set[str], report_text: str, legacy_review:
        bool) -> str | None`** returns `None` when the design is ready, and a
        reason string when it is not.
    *   **`check_local(rel: str, root: Path) -> str | None`** handles the
        `Design:` path:
        *   The path must be strictly below `docs/designs/`.
        *   A single file needs `<stem>.review.md` or `<stem>-review.md`
            beside it.
        *   A folder goes through `design_status`.
    *   **`evaluate(body: str, author: str, files: list[dict], root: Path,
        is_bot: bool = False) -> tuple[bool, str]`** decides the result in
        this order:
        1.  bot exemption;
        2.  `Design:` line (always checked);
        3.  skip line;
        4.  size threshold.
    *   **CLI `check --event <path> --files <path> [--root .]`**:
        *   reads `user.type` from the event, so any bot account is
            exempt;
        *   prints `PASS` or `FAIL` with the message;
        *   appends it to `$GITHUB_STEP_SUMMARY`;
        *   exits 0 on pass, 1 on fail.
    *   **CLI `scoreboard [--days 7] [--issue-title T]`** reads `GH_TOKEN`
        and `REPO` (optionally `EGM_GATE_COMMIT`):
        *   It pages closed PRs, newest updated first, and stops once a PR is
            older than the window. `Api.pages` caps at 30 pages for PRs and
            files, and at 3 pages for the issue lookup.
        *   "Merged PRs" counts every PR merged in the window, bots
            included.
        *   For each PR in the window, it pages the PR's files.
        *   It skips bot PRs.
        *   It checks each `Design:` line at the PR's merge commit (or at
            the head SHA when there is no merge commit) with
            `remote_design_ok(api, rel, ref) -> bool`. That function uses
            the contents API and `design_status`. For a legacy file it
            looks for `<stem>.review.md` or `<stem>-review.md`. Any HTTP or
            network error counts as not verified. It uses the same
            precedence as the gate: a PR with a broken `Design:` line counts
            as unaccounted, even if it also has a skip line.
        *   It computes coverage as defined in G6. It raises a flag when
            `other` skips exceed 10% of PRs that needed a design, when all
            skips exceed half of them, or when any PR is unaccounted.
        *   It prints the G5 table, linked designs, unaccounted PRs, flags
            and the gate commit.
        *   It writes the same to the step summary.
        *   It looks up the issue by exact title T among open issues that
            carry the label `egm-scoreboard`. If it finds one, it edits that
            issue's body (PATCH). If not, it creates the issue with that
            label (POST). GitHub creates a missing label when an issue is
            created with it; Order step 4 confirms this.
        *   `cmd_scoreboard(args, api=None)` accepts an injected `Api` so
            that tests can stub it.
2.  **`tests/test_egm_design_gate.py`** (new file). It uses `unittest`.
    aplus-loop's existing `.github/workflows/ci.yml` runs
    `python -m unittest discover -s tests` in jobs `test` (Python 3.10 and
    3.12) and `test-min-python` (3.8). Its test cases:
    *   **Size**: a small change passes; a big change fails and names the
        fix.
    *   **Not code**: tests, docs, lockfiles, `go.sum`, `Package.resolved`,
        `.pbxproj` and Swift `*Tests/` files are not counted.
    *   **Code**: app Swift files, `Latest.swift`, `Contest.swift`, skill and
        agent Markdown, workflows and `src/contests/` are counted.
    *   **Design folders**: a ready folder passes. These fail: a draft that
        was not renamed, a missing report, a NO-GO verdict, GO with open
        blockers, and a verdict buried below line five.
    *   **Paths**: the `docs/designs/` root is rejected. A legacy design needs
        an exact `.review.md` or `-review.md` sibling. Missing paths fail,
        paths that escape the folder fail, and a typo fails even on a small
        PR.
    *   **Skips**: a skip needs a known category and a reason.
    *   **Ignored text**: template comments, fenced code and quoted lines
        do not count.
    *   **Bots**: bots are exempt, by login or by `is_bot`.
    *   **Units and CLI**: the `design_status` unit cases pass. The CLI
        returns 0 on pass and 1 on fail. It treats `user.type == "Bot"` as
        exempt. Text inside `~~~` fences is ignored. The verdict must match
        exactly; a lowercase verdict fails.
    *   **Scoreboard**, against a stubbed `Api`:
        *   coverage counts reviewed designs plus non-`other` skips (50% in
            the fixture), and the reviewed-design share is shown separately;
        *   the `other` flag fires;
        *   linked designs are listed;
        *   a broken `Design:` line with a valid skip line counts as
            unaccounted;
        *   an invalid skip category counts as unaccounted;
        *   bots are left out of "needed";
        *   PRs older than the window are not counted;
        *   `remote_design_ok` accepts a legacy `-review.md` sibling and
            rejects a missing file and a network failure;
        *   the issue is created (POST) when none exists, and edited
            (PATCH) by title when one does.
3.  **`.github/workflows/egm-design-gate.yml`** (new file). Its triggers,
    permissions and job names are the same as item 11. It differs in four
    ways:
    *   there are no `EGM_GATE_COMMIT` or `EGM_GATE_SHA256` variables, and no
        curl or sha256 steps;
    *   the `gate` job checks out `docs/designs` and
        `scripts/egm_design_gate.py` with `sparse-checkout-cone-mode:
        false`, then copies the script to `$RUNNER_TEMP`;
    *   the `scoreboard` job checks out only the script, the same way;
    *   the scoreboard step sets `EGM_GATE_COMMIT: ${{ github.sha }}`, so
        the issue shows the commit that ran.
4.  **`docs/designs/2026-12-01-egm-design-workflow/`**: this design and its
    review reports.

### In all four repos

5.  **`.claude/skills/egm-run/SKILL.md`** (new file). It is byte-identical
    in all four repos, and aplus-loop's copy is the source. It is the
    authoritative rule. Other files (item 7, item 9 and the script's
    constants) summarize or enforce parts of it, and the skill wins where
    they differ. It covers:
    *   finding the plugin: `${CLAUDE_PLUGIN_ROOT}` or the pinned clone,
        never another folder under `~/.claude/plugins/cache/`;
    *   what to do when cloning is blocked;
    *   how Codex runs it, from the pinned clone and never upstream's
        latest;
    *   the rule that the Elephant writes `consolidated_review_report.md`
        in every review mode;
    *   a note that Goldfish reviewers are functional subagents with a fixed
        input and output, not a persona swarm (dayglass `AGENTS.md`
        forbids persona swarms);
    *   the track table and the code-lines note;
    *   the full-track steps;
    *   the exact verdict lines and who may write them;
    *   the hand-off;
    *   the PR line rules, including plain lines only and the skip
        categories;
    *   "never merge over a red EGM check";
    *   legacy designs;
    *   the monthly drift report (at most 10 designs);
    *   the pin check for both the plugin pin and the gate pin.
6.  **`.claude/settings.json`**. It is new in `dayglass`, `dayglass-mac`
    and `aplus-loop`. In `ThumbGate` it is merged into the existing file,
    which holds many hooks. Keep every existing key, and set:
    *   `extraKnownMarketplaces.egm.source` to `{"source": "github", "repo":
        "google/elephant-goldfish-model", "ref":
        "d306fb1fe813115d2ee5da11abb3fc949f4962ee"}`;
    *   `enabledPlugins["egm@egm"]` to `true`.
7.  **`CLAUDE.md` and `AGENTS.md`** in every repo. Create whichever is
    missing. Append the same section, headed "Design workflow
    (Elephant-Goldfish)", with:
    *   a link to the skill;
    *   the line `EGM artifact directory: docs/designs`;
    *   one sentence naming the trigger: a feature, a schema, API, money,
        privacy or security change, or 400+ code lines;
    *   the folder, the reviewers and the PR line;
    *   "Never merge over a red EGM check".
8.  **PR template.**
    *   `aplus-loop`: append to the existing
        `.github/PULL_REQUEST_TEMPLATE.md`.
    *   `ThumbGate`: append to the existing
        `.github/pull_request_template.md`.
    *   `dayglass` and `dayglass-mac`: create
        `.github/pull_request_template.md`. Append a
    "Design (Elephant-Goldfish)" section. Put its instructions inside an HTML
    comment, so they never count as a `Design:` line.
9.  **`docs/designs/README.md`** (create it if absent). It describes the
    folder layout, the verdict lines, and the legacy `.review.md` /
    `-review.md` siblings.
10. **ThumbGate only: `scripts/egm-task-wrapper.js`.** Its home-grown
    "Feature" guidance asked for a same-session Goldfish self-check. Change
    its three Feature lines to point at the `egm-run` skill and fresh-
    subagent reviews. Keep the rest of the hook and
    `scripts/egm-session-start.sh` unchanged, because they are generic
    prompts with no thresholds.

### In `dayglass`, `dayglass-mac` and `ThumbGate`

11. **`.github/workflows/egm-design-gate.yml`** (new file). The workflow
    is `name: EGM design gate`, with jobs `gate` and `scoreboard`, so the
    check is named `EGM design gate / gate`.
    *   **Environment variables**:
        *   `EGM_GATE_COMMIT`: the newest `aplus-loop` main commit that
            changed `scripts/egm_design_gate.py`. At rollout, that is the
            commit where the aplus-loop PR merged.
        *   `EGM_GATE_SHA256`: the sha256 of the script at that commit.
        *   Until the aplus-loop PR merges, both hold the placeholders
            `__COMMIT__` and `__SHA256__`. They must be replaced before
            merge (Order step 2).
    *   **Workflow permissions**: `contents: read`.
    *   **Job `gate`**: `if: github.event_name == 'pull_request'`,
        `timeout-minutes: 5`. It runs on `pull_request` (`opened`,
        `edited`, `synchronize`, `reopened`, `ready_for_review`), with
        `contents: read` and `pull-requests: read`. Its steps:
        1.  sparse checkout of `docs/designs` with `actions/checkout` pinned
            to `11bd71901bbe5b1630ceea73d27597364c9af683` (v4.2.2);
        2.  fetch the script with `curl -fsSL --retry 3`. On failure it
            prints `::error::EGM gate infrastructure error: could not fetch
            the gate script. Re-run this job; it is not a design failure.`
        3.  `sha256sum -c`. On mismatch it prints `::error::EGM gate script
            hash mismatch. Bump EGM_GATE_COMMIT and EGM_GATE_SHA256
            together.`
        4.  `gh api --paginate
            "repos/$GITHUB_REPOSITORY/pulls/$PR/files?per_page=100" --jq
            '[.[] | {filename, additions, deletions}]' | jq -s 'add // []'
            > $RUNNER_TEMP/files.json`;
        5.  `python3 $RUNNER_TEMP/egm_design_gate.py check --event
            "$GITHUB_EVENT_PATH" --files $RUNNER_TEMP/files.json`.
    *   **Job `scoreboard`**: `if: github.event_name !=
        'pull_request'`, `timeout-minutes: 15`. It runs on cron
        `0 14 * * 1` (Mondays 14:00 UTC, which is 9 AM EST or 10 AM EDT)
        and on `workflow_dispatch`, with `contents: read`,
        `pull-requests: read` and `issues: write`. It sets `GH_TOKEN` to
        `github.token` and `REPO` to `github.repository`. Its steps:
        1.  fetch and verify the script, as in the `gate` job;
        2.  run `scoreboard --days 7 --issue-title "EGM scoreboard"`.
12. **`.coderabbit.yaml`**, in `dayglass` and `ThumbGate` only. Add an
    entry to `reviews.path_instructions` (path plus instructions) for
    `docs/designs/**` that flags:
    *   an implementation plan that does not name files, data structures and
        function signatures;
    *   requirements with no acceptance check.

### Order and verification

1.  Open the `aplus-loop` PR with `Design:
    docs/designs/2026-12-01-egm-design-workflow/`. Its gate must pass, and
    its unit tests must pass in CI. Merge it.
2.  Take the main commit and the script's sha256. Set them in the three
    caller workflows.
3.  Open one rollout PR per caller repo, carrying items 5 to 12 for that
    repo. Each PR uses `EGM: skip - rollout: design in
    IgorGanapolsky/aplus-loop docs/designs/2026-12-01-egm-design-workflow`.
    Each must show `EGM design gate / gate` passing.
4.  Run `scoreboard` once with `workflow_dispatch` in `aplus-loop`. Confirm
    that the "EGM scoreboard" issue appears with its label. After the
    caller PRs merge, dispatch it once in one caller repo as well; that
    exercises the pin and sha256 path end to end.
5.  Resolve Q1 in a new cloud session, as Q1 describes.

## Addendum (2026-12-01, after merge): ThumbGate scope

While this design was in review, ThumbGate adopted its own Elephant-Goldfish gate (ThumbGate #5515: the `design-review` check, a `Design-Doc:` line and a GO stamp, required for 20+ lines on gate, release and billing paths, with EGM vendored). Two rules in one repo would confuse agents, so the rollout leaves ThumbGate out: it gets neither the `egm-run` skill nor the caller workflow. ThumbGate #5517 only points its task hook at `/design-review`. Items 5 to 12 now apply to `dayglass` and `dayglass-mac`, and G6 coverage is read from the scoreboards of aplus-loop, dayglass and dayglass-mac.

## Addendum (2026-12-01, after review of the dayglass rollout): direct pushes

Codex review of the dayglass rollout found that dayglass ships by pushing straight to `main` with no PR (its `AGENTS.md`, rule of 18 Nov 2026), so a PR-only gate never runs there. Changes:

*   `egm_design_gate.py check-range --base B --head H --root .`: runs `evaluate` on `git diff --numstat B..H`, with the commit messages of `B..H` as the body. Exit 0 on pass, 1 on fail.
*   `scoreboard --mode commits`: counts non-merge commits on the default branch in the window (files from the commit API, body from the commit message) instead of merged PRs.
*   dayglass only: the caller workflow gains a `push` trigger on `main` with a `push-gate` job that runs `check-range` on `before..after` (it cannot block a push, but turns `main` red), the scoreboard uses `--mode commits`, and `.githooks/pre-push` runs `check-range` on the range being pushed, which does block. The hook fetches the script at the workflow's pinned commit and sha256 and caches it under `.git/`; if it cannot fetch, it warns and lets the push through, since that is an infrastructure failure, not a design one.
*   Tests: `CheckRangeTest` (a 450-line push fails without a line and passes with a skip line) and `test_commit_mode_counts_direct_pushes`.
*   Legacy reviews: retroactive Goldfish reviews of older single-file designs start with the same verdict lines. A legacy `<name>.review.md` whose first five non-empty lines contain `EGM verdict: NO-GO` no longer satisfies the gate (`legacy_review_ok`); older reviews with no verdict line still do. Test: `test_legacy_review_with_nogo_verdict_fails`.

## Drift notes (2026-12-03, monthly EGM drift check)

The code moved on after review. These notes record where; the reviewed text above is left as it was.

*   **Pass rule.** A design folder now also needs the three stage reports in `scripts/egm_design_gate.py:STAGE_REPORTS` (`comprehension_report.md`, `critic_report.md`, `implementation_readiness_report.md`) and the `REQUIRED_SECTIONS` headings ("Alternatives Considered", "Implementation Plan") in `design.md`. `design_status` gained a `design_text: str = ""` argument. Tests: `test_missing_stage_report_fails`, `test_design_without_alternatives_or_plan_fails` (aplus-loop #47).
*   **Scoreboard start.** `scoreboard --gate-start` (env `EGM_GATE_START`) lists PRs or commits merged before the gate started but does not score them. The aplus-loop workflow sets `EGM_GATE_START: "2026-12-01T19:29:44Z"`.
*   **check-range.** It checks the design as committed at `--head` (copied to a temp folder by `head_designs`, symlinks skipped), not the working tree, and diffs with `--no-renames`. Tests: `test_untracked_design_does_not_pass_a_push`, `test_symlinked_review_does_not_count`.
*   **Commit mode.** `--mode commits` also reads the bodies of PRs linked to each commit (`pr_bodies`), so a squashed PR's `Design:` line counts. Test: `test_commit_mode_reads_the_squashed_prs_body`.
*   **Drift job.** The deferred scheduled drift job now exists as a Claude scheduled task, "EGM drift check" (3rd of each month, 2:44 PM Eastern), not a GitHub Actions job. See `.claude/skills/egm-run/SKILL.md` section 5.
*   **dayglass-mac.** Since Dec 2, 2026 dayglass-mac is generated from the private `dayglass/site` folder and no longer carries the skill or the caller workflow. Its "EGM scoreboard" issue stays open for history.
*   **Open code item (not fixed here).** `remote_design_ok` (scoreboard) accepts the first legacy review file it finds, while `check_local` (gate) requires every legacy review file beside the design to pass `legacy_review_ok`. A design with a GO `.review.md` and a NO-GO `-review.md` fails the gate but counts as reviewed on the scoreboard.

