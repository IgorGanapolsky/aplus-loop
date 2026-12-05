# Changelog

Published tags in this recreated repository begin at v0.2.1. Earlier entries
are retained historical notes; their old tags, release pages, and pull-request
numbers are not available here. The former `2.0.0` label below is historical
naming, not a release in the current v0.x sequence.

## Unreleased

- Goal records: an optional `## Goal` section names the metric that stands
  for the outcome, with baseline, current value, and target. The checker
  reports progress toward the target (text `goal:` line and JSON `goal`),
  handles lower-is-better goals, keeps unmeasured values `unknown` rather
  than zero, and `--strict` fails an incomplete goal record. New fictional
  example in `example/goal/`; see `docs/GOALS.md`. Idea adapted from
  LangChain's LangSmith Engine Goals post
  (<https://www.langchain.com/blog/goal-oriented-agent-improvement-langsmith-engine>).
- `docs/ANALYSIS.md`: named investigation methods for the "choose one
  consequential gap" step (matched-row comparison, stalled bottleneck,
  no-change cycle, freshness sweep, contradiction check, reply read), each
  with its limit, from the same post's analysis-method catalogue.
- `tests/regression/`: a regression corpus convention — every real failure
  the checker misses becomes a fixture (`TRACKER.md` + `case.json`) before
  the fix ships, and fixes are evaluated against the whole corpus, mirroring
  the post's regression-dataset practice. Seeded with six cases;
  `tests/test_regression_corpus.py` sweeps the directory.

- Trap control: when the change is a rule, filter, gate, or classifier, the
  acceptance check also lists near misses that must stay unchanged, and
  checks the target spelled several ways. New optional `Trap control` tracker
  line; the one-cycle and verify-claim prompts ask for it. From arXiv
  2611.34751 (trap problems and renamed-surface checks).

- `capture_check.py --expect-failure` records a red control: the acceptance
  check run on a deliberately broken artifact. The recorder exits 0 only when
  the check completed and failed, 1 when it passed anyway (it cannot see the
  break); timeouts, launch or capture errors, interruptions and signal deaths
  never count as the expected failure. The tracker template gains an optional
  `Red control` line; the one-cycle and verify-claim prompts use it. The
  weekly revenue prompt asks what ten paid orders would take, only to widen
  the bottleneck search (never a forecast or score).

- New `scorecard.py`: a weekly scorecard that opens with paid orders and
  replies, says "Nothing moved." when neither changed, and scores outcomes
  first (50 paid order, 25 replies and calls, 25 activity at most). It reads
  the leads CSV, the follow-up queue and a 7-day `collect.py stripe` reading,
  and points at the funnel step where buyers stop.
- `followup.py` reads an optional `last_followup` column. A sent follow-up sets it
  instead of `stage_date`, so the scorecard never counts an old reply again, and
  the send quota counts follow-ups actually sent, not approvals.
- `followup.py` has a `prospect` stage, queued on the first scan: a written
  `first_message` is queued for approval, otherwise a reminder to write one.
  New optional columns `source` and `added`.
- New prompt `prompts/weekly-revenue-cycle.md`: measure, clear waiting drafts,
  add sourced prospects, queue first messages, propose one checkout experiment.
  The installer adds it, the scorecard and `REVENUE_LOOP.md`.
- New `funnel.py` and `docs/MONEY_LOOP.md`: score a revenue funnel (visitors,
  downloads, checkout, paid) from the evidence log, name the bottleneck, pick
  that stage's playbook action for the day, and flag a bottleneck that has not
  moved in 7 days. Missing or stale numbers are unknown, never zero; zero paid
  caps the score at 39; conversions on fewer than 20 people never count as the
  bottleneck. MONEY_LOOP.md defines 100/100 as ten evidence checks, two of
  which are paying customers.
- `collect.py posthog` runs one read-only HogQL query and records each column;
  `collect.py github-downloads` sums release asset downloads with no key for a
  public repository; `collect.py json --map METRIC=POINTER` (repeatable) records
  several numbers from one response and reports, then skips, null or absent values.
- New `followup.py`: finds leads whose outreach stage has not changed for 3 or
  more days, drafts one follow-up per lead and stage, and appends it to an
  approval queue. It never sends; `decide ID --approve|--reject` records the
  owner's decision. Leads waiting on the owner (drafted, approved) get a
  reminder instead of a message. The installer adds it with its guide.
- The CI starter now validates rows only by default; `--run-checks` is a commented
  opt-in. SECURITY.md, README, GATES, INSTALLED, the site and the evidence-runner
  note now state that gates run tracker commands and that `collect.py` uses
  credentials and the network. No feature was changed.
- `battery.py --revenue-from-log` takes the revenue stage from the newest fetched
  `stripe.paid_charges` record in the evidence log, and exits 1 with status
  `contradicted` when `--revenue-stage` claims more than Stripe supports.
- `collect.py stripe` also records the Checkout funnel for the window
  (`stripe.checkout_sessions`, `_with_email`, `_paid`). A key without Checkout
  Sessions access still gets its revenue records.
- `collect.py` no longer follows HTTP redirects: urllib resent the
  Authorization header to the new location, including another host or plain HTTP.
- `claim_gate.py`, an optional Claude Code Stop hook, sends the agent back once
  when its final message claims a result without citing a passing, recent
  receipt or labeling the claim REPORTED, EXPECTED or UNKNOWN.
- New outreach starter: one row per funnel stage from named buyer to paid order.
- The installer adds the gate, its guide and the outreach starter.
- `test_install` no longer runs the optional `npx thumbgate` step from the
  installed guide (network, placeholder text).
- `--max-age-hours H` fails active rows whose newest evidence date is older
  than `H` hours, undated, or in the future. Unknown age is a failure, not a pass.
  Rows citing `fact:NAME` take the facts' observation time when `--facts` is given.
- `--facts FILE` reads machine-collected facts from the system of record:
  cross-source checks fail when values disagree beyond a tolerance, rows citing
  `fact:NAME` fail when the value is missing, and a goal line reports progress
  against a target. `null` stays unknown, never zero.
- New [verified-facts guide](docs/VERIFIED_FACTS.md) and synthetic example.
- Optional `collect.py` fetches evidence from the source: Stripe net revenue,
  Microsoft Clarity sessions and users, App Store Connect first-time downloads
  and proceeds, inbox reply speed over IMAP, and any JSON API. Each value is
  appended to a JSONL log with its source, request, fetch time, window, response
  hash, and a self-hashing record id. Values copied from tools without an API
  are stored as `relayed`. Credentials come only from environment variables.
- `battery.py --evidence-log` checks `auto:` tokens in evidence cells against
  that log (mismatch, unknown, stale, relayed) and refuses an edited log.
  `--require-fetched` flags active rows with hand-typed evidence;
  `--fetched-categories`, `--max-age-days`, and `--allow-relayed` tune it.
- Added a scheduled CI starter that runs the collectors with repository
  secrets and commits the log as the Actions bot, and an evidence guide.
- Gates. Optional `Check` and `Freshness` tracker columns. With the new
  `--run-checks` flag the checker runs each active row's command (no shell,
  per-command timeout) and fails when a declared data source is older than
  its limit (`json:PATH#key <= 7d` or `git:PATH <= 36h`). Without the flag
  nothing executes; gate syntax is still validated (exit 2 when malformed).
- `agents:` checks read the command from the project's own AGENTS.md
  (`agents:#section-slug`, or a pinned `` agents:`command` ``) and fail when
  the rule is renamed, removed, or its command changes.
- The GitHub Actions starter runs on every pull request (no path filter, so it
  can be a required check), on pushes to `main`, and daily on a schedule, with
  full history for `git:` freshness. It validates rows only; running gates
  (`--run-checks`) is a commented opt-in (see the entry above).
- New guide `docs/GATES.md` (installed as `tools/aplus-loop/GATES.md`) and a
  synthetic `example/gates/` tracker.
- Optional `Freshness` column (`source=...; as-of=YYYY-MM-DD; max-age-days=N`) and
  `--today` flag: `--strict` now warns on stale or malformed freshness cells.
  Trackers without the column are unaffected. Offline; the as-of date is trusted.
- Added fictional examples for a stale-data check and for a cycle that ends with
  no change to the outcome, a CYCLE_RECORD section on recording that result,
  and a design note (docs/RUN_EVIDENCE.md) for a possible opt-in evidence
  runner. No command-running code was added.
- The CI starter has a commented daily schedule example.
- Added `example/reply-time/`, a fictional complete cycle for a non-code metric
  (hours to first reply to a lead). All data is invented teaching data. It passes
  `--check-cycle --strict --diff --revenue-stage zero` and is checked in CI.

## v0.3.0 — 2026-11-30

[Published release](https://github.com/IgorGanapolsky/aplus-loop/releases/tag/v0.3.0)

- Fresh-project trackers now start with one neutral active row. The README
  and installed guides match that default; additional rows are optional.
- Optional `capture_check.py` records an explicitly supplied command's output,
  exit code, timing, and named artifact hashes before and after. It has bounded
  retained output, a timeout, no automatic retries, and no receipt overwrite.
  The recorder and its guide are included in fresh-project installations.
- First/repeat cycle reporting and an adoption review guide separate independent
  use from internal trials, examples, blocked attempts, and duplicate reports.
- Reusable promotion drafts and an existing-scheduler handoff use the canonical
  repository and verifiable claims. They do not publish or start a schedule.
- README positioning now distinguishes an execution loop, an actual acceptance
  check, and record validation without claiming the validator authenticates outcomes.
- Added an optional GitHub Actions starter that matches the installed checker
  path and covers tracker, checker, and workflow changes. The README documents
  setup in an adopter's project. Strict row validation is the default; complete-cycle
  validation is optional. It validates supplied records and does not execute
  acceptance checks.

## v0.2.3 — 2026-11-29

These changes were included in the v0.2.3 tag; their entries previously remained
under Unreleased.

- Added the README's "Where it fits" table. Its validation claims were corrected
  after this release; see the current README for the supported boundaries.
- Responsive project page with a prominent runnable check, readable before/after
  results, light and dark themes, and a direct path into a first cycle.
- Separate Chromium/WebKit checks for phone, tablet, and desktop layouts; CI
  saves screenshots and measurements for review. No new CLI runtime dependency.
- First-run guidance now starts with one relevant row, includes `--agent none`,
  and travels with the installed tools as `GETTING_STARTED.md`.
- Project page and social visual now reference the bundled pre-fix checker,
  matching the current reproducible case without historical tag or PR links.
- Clarification: `--check-cycle` checks record completeness. It does not run the
  acceptance check, authenticate evidence, or establish that a reported verdict
  is true.

## v0.2.2 — 2026-11-29

- Before/after social visual (`assets/before-after.svg`) built from the
  real strict-fix record, shown on the project page.
- GitHub Discussions enabled — the low-friction home for shared cycles
  alongside the "Share a cycle" issue template.

## v0.2.1 — 2026-11-29

- README: the opening evidence table gains the claim / evidence / grade /
  bounded-next-action format, mixing the fictional teaching rows with the
  real, reproducible strict-validation row; added a one-line relation
  note (ThumbGate checks commands before they run; A+ Loop checks the
  claimed outcome after).

## v0.2.0 — 2026-11-29

The promise release: turn an agent's "done" into an improvement you can
verify.

- **Cycle completeness check**: `battery.py --check-cycle` answers three
  separate questions — is the record complete, was a check performed and
  recorded, and does the recorded evidence support the outcome. A valid
  grade table with an empty outcome record fails. The tracker template
  gains a Verdict line.
- **Flagship reproducible case** (`example/strict-fix/`): the strict-diff
  fix as a complete cycle, with evidence labeled Maintainer-reported /
  Observed / Reproduced and an invented violating fixture so the
  reproduction runs anywhere, no historical tags required.
- **Fresh-project installation**: `scripts/install.py` installs the whole
  bundle (checker, template, rubric, integration) into another project,
  never overwriting existing files; covered by an automated fresh-project
  test. Skills and rules now run in Check / Improve modes and describe
  the tracker as a record of claims, not a source of truth.
- **Diff honesty**: `--diff` reports the matched-rows average alongside
  the overall average and flags when the tracked population changed.
- **Rubric anchors**: per-category examples of what ~10/30/60/90 look
  like and what evidence justifies moving up.
- Replaced the first-cycle example with a fictional one,
  `example/synthetic-cycle/` (invented numbers, labeled SYNTHETIC), and
  updated the README, project page and CI to use it. Earlier versions used
  a previous example directory; their tags are not published in this recreated
  public repository.
- CI also exercises the advertised minimum Python (3.8 on ubuntu-22.04).

## v0.1.1 — 2026-11-29

- `--diff` now honors `--strict` and `--revenue-stage`: the latest
  snapshot is validated in diff mode, warnings print, and strict mode
  exits 1 on violations (five new tests — 26 total in that historical version).
- Worked example (`example/TRACKER.md`) aligned with current tracker
  semantics: Category/Status columns, an appended follow-up snapshot, and
  "+1 score point, not 1%" language.
- Drop-in agent skills: `.claude/skills/aplus-loop/SKILL.md` (Claude Code)
  and `.cursor/rules/aplus-loop.mdc` (Cursor).
- README: inline claim-vs-verified-evidence table near the top.

## v0.1.0 — 2026-11-29 (first release of the clean public repo)

- Snapshot diffing: `battery.py --diff` compares the last two snapshots —
  grade and status changes, added/removed rows, evidence updates — with
  three new regression tests (21 total).
- A first-cycle example directory, `example/real-cycle/`, since replaced
  by the synthetic example described in the historical v0.2.0 notes.
- Visual loop diagram (`assets/loop-sequence.svg`) and a tighter README
  opening; claim-vs-verified table on the project page.
- Prompts pack: weekly re-grade, verify-a-claim, and an AGENTS.md snippet,
  alongside the original one-cycle prompt.
- Starter trackers for product, distribution, and operations.
- CI (Python 3.10 + 3.12: tests, strict demo, real-cycle diff; the code
  itself stays 3.8-compatible), a "Share a
  cycle" issue template, and a GitHub Pages site under `docs/`.
- Historical intent: begin with a clean public history and a generic framework.
  The current repository was subsequently recreated; see the note above about
  unavailable historical tags and the v0.2.0 entry about the example correction.

## Historical naming: 2.0.0 — 2026-11-29
- First-run experience: synthetic demo with expected output, one-cycle walkthrough, header image.
- `scripts/battery.py`: rejects impossible grades, handles malformed arguments, separates unknown grades, summarizes the latest snapshot, keeps retired and paused rows out of the active queue, optional revenue-stage caps.
- Score points are labeled as points, not measured percent improvements.
- Bounded one-cycle agent prompt, 18 regression tests.
- Fresh public history: earlier private history is not part of this repository.
