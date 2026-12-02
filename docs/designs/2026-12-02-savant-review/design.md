# Savant whole-repo review

*   **Author:** Claude (Elephant, Elephant-Goldfish review process), for the
    repo owner
*   **Reviewers:** Goldfish subagents (zoom out, inventive catalyst,
    comprehension, design critic, structural, style, implementation
    readiness, codebase details)
*   **Approver:** the repo owner
*   **Status:** Approved, revision 7, after review stages 5 to 9 and the stage 9 re-audit.
*   **Date:** 2026-12-02
*   **Home:** `aplus-loop`, which hosts the script. Other repos copy a
    starter workflow that downloads the script at a pinned commit.
*   **Brief:** [concepts_brief.md](concepts_brief.md)

--------------------------------------------------------------------------------

## Overview

SubQ Savant (`subq-savant-1.4`, from Subquadratic) is a reasoning model,
labeled "preview" by SubQ, so its API may change without notice. It reads up
to 4M tokens in one request, through an OpenAI-compatible Chat Completions
API at `https://api.subq.ai/v1`.

The owner's personal SubQ account holds $19.99 of free credit:

*   a $5 grant on 2026-10-16 and a $15 grant on 2026-11-19 ($20), less
    $0.01 already spent;
*   no expiry is shown, and no card is on file.

List prices ([models](reference/subq-models.md)) are $0.10 per 1M input
tokens, $0.01 per 1M cached input tokens and $0.50 per 1M output tokens.
Reasoning tokens bill as output.

This design adds one script and one workflow. Together they give each of our
repos a weekly whole-repo review from Savant, written to one GitHub issue per
repo. Cost and citation rate are recorded on every run, and recall is
measured monthly. It never blocks a merge.

### Terms

*   **Run**: one call of the script. A run makes one Savant request.
*   **Finding**: one problem Savant reports, tied to a file and a line span
    of at most 16 lines.
*   **Citation**: the file, line span and short quote a finding gives as
    proof.
*   **Core files**: files matching the caller's `--core` globs, plus every
    `docs/designs/*/design.md`. They are sent on every run.
*   **Slice**: the non-core files sent in one run when a repo is bigger than
    the budget (see [Budget](#budget)).
*   **Planted bug**: a one-operator change that the `eval` command makes in
    an in-memory copy of the code, to measure recall.

## Problem Statement

*   **The free credit is unused.** The console shows $0.01 spent in 30 days:
    352 small requests to SubQ Snap, SubQ's separate yes/no decision model,
    from older keys. No job has ever called Savant.
*   **No reviewer is given a whole repo.** Our current reviewers
    (CodeRabbit, Codex review, Claude threads) read a pull request's diff and
    the files near it. A problem that spans files is caught only if its files
    happen to be in the diff's context. Examples:
    *   a helper nobody calls any more;
    *   a check done in one place and skipped in another;
    *   a design doc the code no longer follows.
*   **The vendor's numbers are unverified for our code.** Savant's marketing
    says "20x lower cost than Sonnet" and "92.6% on RULER". We need our own
    numbers before we trust it.

## Goals & Non-Goals

### Goals

*   **G1: Weekly whole-repo review.** `aplus-loop`, `dayglass-mac`,
    `dayglass` and `ThumbGate` each get a weekly review. Its findings cover
    bugs, security, dead code and drift from `docs/designs`. They land in one
    open GitHub issue per repo, which is updated in place.
*   **G2: Measured cost.** Every run records the token counts from the API's
    `usage` (prompt, cached, completion, reasoning), its latency, and its
    cost at list price.
*   **G3: Measured quality, with a provisional rollout gate.**
    *   Every run records its **citation rate**: the share of findings whose
        quote the script finds within the cited span.
    *   A monthly `eval` run records **recall** on planted bugs.
    *   Other repos get the workflow only if `aplus-loop`'s first review has
        a citation rate of at least 0.7 and its first eval has recall of at
        least 0.4 (2 of 5). These thresholds rest on one sample each, so they
        are provisional: they are checked again after 4 weekly runs. An eval
        of exactly 1 of 5 gets one more eval with the next seed before the
        gate decides; the gate then uses the two runs' combined recall.
    *   "First" means the two runs made by a temporary `push` trigger on
        this design's branch before merge (see
        [Order and verification](#order-and-verification)).
*   **G4: No data files, by policy, with a checked file list.** The send
    policy admits source files only. Before a repo's first live run, the
    rollout PR shows the full sent and withheld file lists from `--dry-run`,
    and the Elephant checks them for data. No Dayglass user data,
    recordings, transcripts, databases, logs or secrets are meant to leave
    any repo.
*   **G5: Non-blocking, with visible failures.**
    *   A missing key, an API error, a timeout or bad output ends the run
        with status `skipped` or `failed` and exit code 0.
    *   No caller's required check depends on it.
    *   A `skipped` run (no key) prints a GitHub warning annotation and a
        line in the job summary, and touches no issue.
    *   A `failed` run rewrites only the status line and the hidden marker
        of the issue, and keeps the findings. After 3 `failed` runs in a
        row, the script posts one comment on the issue, which notifies the
        owner.

### Non-Goals

*   Blocking merges, or any required status check.
*   Auto-fixing code.
*   Splitting one review into several requests.
*   Buying credit or enabling paid plans (project rule: no paid plans).
*   Comparing against other models in this version.
*   Deferred: a pull-request review mode and a separate drift mode (see
    [Alternative F](#alternative-f-a-pull-request-review-mode-in-v1)).

## Critical User Journeys (CUJs)

### CUJ 1: Weekly review

1.  Monday morning, the workflow runs in `dayglass-mac`.
2.  The script lists tracked files and keeps those the send policy allows.
    It numbers their lines and sends them to Savant in one request.
3.  Savant returns up to 25 findings as JSON.
4.  The script checks each citation and writes a Markdown report.
5.  The script replaces the body of the open issue `Savant review` (label
    `savant-review`), or creates that issue if none is open.

Outcome: the owner reads one issue per repo per week.

### CUJ 2: Planted-bug eval

1.  On the 1st of each month, in `aplus-loop` only, `eval` selects files the
    same way as a review.
2.  It plants 5 bugs at seeded random lines in an in-memory copy.
3.  It runs the same request on the copy.
4.  It reports recall: the share of planted bugs inside a finding's span.

Outcome: the issue `Savant eval` shows this month's recall.

### CUJ 3: A repo bigger than the budget

1.  ThumbGate's tracked text is about 8M tokens (estimated at 3.6
    characters per token over tracked text files), so it does not fit.
2.  The script sends the core files, then one slice of the rest, chosen by
    week (see [Budget](#budget)).
3.  The report and metrics list what was sent and what was withheld.

Outcome: every file in scope is sent at least once every `K` weeks, where
`K` is the number of slices.

### CUJ 4: No key, SubQ down, or credit gone

1.  The run ends `skipped` (no key) or `failed` (with the API's reason), and
    exits 0. A `skipped` run prints a warning and stops here.
2.  On `failed`, the script rewrites only the status line and the hidden
    marker of the issue. For example: "Last run 2026-12-09 failed: 402
    insufficient credit; findings below are from 2026-12-02 at abc1234".
3.  The marker counts `failed` runs in a row for that issue. Each issue
    (`Savant review`, `Savant eval`) has its own count. At 3, the script
    posts one comment on the issue. A later `ok` run resets the count.

Outcome: a stale report is labeled as stale, and repeated failure notifies
the owner once.

## Proposed Architecture

```text
caller repo (weekly cron)                        aplus-loop @ pinned commit
  .github/workflows/savant-review.yml  ── curl ─> scripts/savant_review.py
        │  (verify SHA-256)                        (stdlib only)
        ▼
  python savant_review.py run --issue-title "Savant review" ...
        1. select   tracked files under the send policy, within budget
        2. call     one POST /v1/chat/completions, JSON-schema output
        3. check    citations (and recall, for eval); cost from usage
        4. report   savant-out/ files, job summary, issue upsert
```

### Send policy (what may leave the repo)

These rules are fixed. No command-line option can loosen them.

1.  **Tracked files only.** The script sends only files listed by
    `git ls-files`; untracked and ignored files are excluded.
2.  **Allow-list of source extensions.** Code, shell, YAML, TOML, Markdown,
    HTML and CSS are allowed (full list in Appendix A). JSON is not sent,
    except `package.json`, because JSON files commonly hold data exports,
    fixtures and config values.
3.  **Fixed deny-list.** A file is sent only if it passes the allow-list
    AND matches an `--include` glob (when any are given) AND matches no
    `--exclude` glob AND is not on the deny-list. `--include` and `--core`
    can only narrow or order what the allow-list already permits. The
    deny-list blocks:
    *   secret-shaped names: `.env*`, keys, certificates, `*secret*`,
        `*credential*`;
    *   data files: databases, `*.jsonl`, `*.csv`, `*.log`;
    *   folders named `recordings`, `transcripts`, `fixtures`, `testdata`,
        vendored code and build output.
4.  **Small text files only.** Files over 200 KB are skipped, and so are
    files that look binary (a NUL byte in the first 8 KB).
5.  **Redaction.** Before sending, strings shaped like credentials are
    replaced with `[REDACTED]`: API keys, GitHub tokens, AWS keys, Slack
    tokens, JWTs and private-key blocks. Every line keeps its number. The
    count of redactions is recorded. Redaction does not detect personal data
    in prose; that is what the checked file list in G4 is for.
6.  **Visible withholding.** Every withheld file is listed with its reason
    in the metrics file, and the first 50 are listed in the report.

### Budget

*   **Cap**: 1,500,000 estimated input tokens by default (about $0.15 of
    input). `--max-input-tokens` changes it, and the script clamps it to
    3,000,000 to protect the credit.
*   **Estimate**: tokens are estimated as numbered-text characters ÷ 3.5.
*   **Which files go in**:
    1.  Core files go in first, sorted by path. If they alone pass the cap,
        the largest core files are withheld as `budget`.
    2.  If all other files fit in what is left, they all go in, and there
        are no slices.
    3.  Otherwise the other files are ordered by `sha256(path)` and cut, in
        that order, into consecutive slices that each fit in what is left.
        A single file bigger than what is left is withheld as `too-large`.
        `K` is the number of slices.
    4.  The run sends slice `week % K`, where `week = days_since_1970 // 7`
        (no wrap at year end). `--seed` overrides `week`.
*   **Coverage**: while the file set is unchanged, every file in scope is
    sent at least once every `K` consecutive weeks. Because each slice fits
    by construction, no slice overflows. Metrics record `K` and the slice
    number.
*   **Order inside the request**: core files sorted by path, then the slice
    sorted by path. Two runs with the same seed send the same text, so a
    prefix cache, if SubQ has one, can match (see
    [Open Questions](#open-questions)).

### Request

*   **Endpoint**: one `POST /v1/chat/completions`, with the key as a bearer
    token.
*   **Streaming** (changed 2026-12-02 after the first runs): the request
    sets `stream: true` and the script joins the server-sent events back
    into one response. Both first runs (review and eval, about 214K input
    tokens, effort `high`) sent a non-streaming request and got a bare
    `502` with no SubQ error body after about nine minutes, which points to
    an idle-connection cutoff in front of the model. A probe showed streamed
    chunks carry `delta.content`, `delta.reasoning`, `finish_reason`, and
    `usage` on the last chunk before `data: [DONE]`. A stream that ends
    before `[DONE]` is a failure (`stream_cut`) and is not retried.
    The second pair of runs streamed at effort `high` for 19 minutes 50
    seconds (about 900KB of reasoning events, no answer yet) and both were
    closed by the server at the same moment, which points to a 20-minute
    cap per request. Per the verification rule below, the workflow now
    passes `--effort low`. The script also keeps a stream that closes
    early and reports it as `stream_cut`, and records any unexpected
    exception as a failed run instead of crashing.
*   **Measured latency (2026-12-02, blocks the rollout)**: probes from
    GitHub Actions at effort `low`, streaming. The stream sends a
    `reasoning: null` chunk about every 0.4 seconds and a keepalive comment;
    the reasoning itself is never streamed (it arrives encrypted with the
    last chunk). A 109-token prompt answered in 0.4 to 2.5 seconds. A
    5,829-token slice (4 files) took 291 seconds, with 1,842 completion
    tokens, for about $0.0015. A 58K-token slice (19 files) sent no answer
    in 30 minutes, with or without `response_format`. The full repo (about
    214K tokens) was cut by the server after 8.5 to 20 minutes on four
    tries. At this speed one request per week cannot cover a repo inside a
    35-minute job, so the schedule stays off until a probe shows a 60K
    slice finishing in under 10 minutes.
*   **Model**: the pinned model `subq-savant-1.4`. SubQ gives each exact
    model ID its own rate limits; an alias such as `subq-savant-latest`
    counts against the organization's shared pool instead
    ([rate limits](reference/subq-rate-limits.md)). Pinning also keeps
    results comparable week to week.
*   **Reasoning**: `reasoning_effort` is `high` by default (`--effort`).
    The effort does not change between runs on its own, so weekly results
    stay comparable. A `length` failure shows in the issue status line, and
    the default is then changed once in the workflow.
*   **No temperature**: Savant rejects any value but 1.
*   **max_tokens**: 64,000 by default (`--max-tokens`). Reasoning tokens
    count toward `max_tokens` and bill as output, so this caps output cost
    at $0.032 per run. A run that hits the cap (`finish_reason: length`)
    ends `failed` with that reason and is not retried.
*   **Output format**: `response_format: json_schema`, strict
    ([structured outputs](reference/subq-structured-outputs.md)). The schema
    is in Appendix B.
*   **Message layout**: a short system message holds the instructions. One
    user message holds every file, each with a header and numbered lines
    (`12|code`).
*   **What the instructions ask for**:
    *   at most 25 findings, highest severity first;
    *   categories bug, security, dead-code, drift and other;
    *   `line` to `end_line` spanning at most 16 lines;
    *   a `quote` copied exactly from one cited line, without its `12|`
        prefix;
    *   no style comments;
    *   drift findings only when a `design.md` was sent.
*   **Timing**: a total deadline of 25 minutes per run (`--deadline`,
    default 1500 s). The job allows 35 minutes, leaving at least 10 minutes
    for the report and upload steps.
*   **Retries**: up to 3 attempts, each with a timeout of whatever time is
    left (at most 900 s), and only on:
    *   HTTP 429 (not charged, per [rate limits](reference/subq-rate-limits.md));
    *   HTTP 503 (key lookup unavailable, before the model runs) and 529
        (overloaded);
    *   a refused connection, before the request was sent.

    The script does not retry a read timeout, 502 or 504, because the model
    may already have worked on (and billed) the request. 400, 401, 402 and
    403 are not retried either. The script implements retries itself
    instead of using the OpenAI SDK (Alternative C).

### Citation check

A finding's citation is **confirmed** when all of these are true:

*   its `file` was sent;
*   `line <= end_line <= line + 15`;
*   its `quote`, with a leading `\d+\|` and surrounding spaces removed, is
    at least 8 characters long and appears in the sent text of lines `line`
    to `end_line`.

Otherwise the report marks the citation **not found**, and it still counts
in the denominator.

`citation_rate = confirmed / findings`. It is null when there are no
findings. The metrics also record the median span (`end_line - line + 1`).

### Planted-bug eval

1.  `eval` picks `--plants` lines (default 5), at most one per file, with
    `random.Random(seed)`. The seed defaults to the same `week` as Budget.
2.  Candidate lines are lines in code files that contain exactly one
    comparison or boolean operator (list in Appendix C).
3.  On each chosen line, the operator is flipped, for example `<=` to `<`
    or `and` to `or`.
4.  The mutation happens in memory only. The checkout is never changed.
5.  The mutated files are sent in their normal place in the order, so the
    request looks like a real review.
6.  A plant is **found** when a finding names its file, has
    `line <= end_line <= line + 15`, and
    `line - 3 <= planted_line <= end_line + 3`.

`recall = found / plants`. Findings that match no plant are counted as
`other_findings` and are not judged, so precision is not measured in v1.

### Cost

*   **Formula**: `cost_usd = (prompt - cached) × $0.10/1M + cached ×
    $0.01/1M + completion × $0.50/1M`, with `prompt`, `cached` and
    `completion` taken from the response `usage`.
*   **Prices**: kept in one dated constant (`as_of: 2026-12-02`).
*   **Free credit**: it is spent at these same rates.

Expected spend per month, before measurement:

| Repo | Input tokens (estimate) | Runs | Input $ | Output $ (≤ 64K each) |
|---|---|---|---|---|
| aplus-loop | ~230K | 4 review + 1 eval | 0.12 | ≤ 0.16 |
| dayglass-mac | ~170K | 4 | 0.07 | ≤ 0.13 |
| dayglass | ≤ 1.5M | 4 | ≤ 0.60 | ≤ 0.13 |
| ThumbGate | 1.5M (cap) | 4 | 0.60 | ≤ 0.13 |

That is at most $1.95 a month at list price (every run at its input cap
and `max_tokens`), so $19.99 lasts at least 10 months. The real numbers
come from `savant-metrics.json`, and the issue header shows each run's cost.

### Issue output

*   **Where the code lives**: the script updates the issue itself, through a
    stdlib GitHub API class (`Api`, about 20 lines) copied from
    `scripts/egm_design_gate.py`, because the script is downloaded as a
    single file. `Api` sends `urllib` requests to
    `https://api.github.com/repos/<repo>` with the bearer token, returns
    parsed JSON, raises on HTTP errors, and pages lists 100 at a time. An
    error while updating the issue is printed and does not change the exit
    code.
*   **Finding the issue**: the script looks for an open issue with the exact
    title that carries the label `savant-review`, and creates one with that
    label if none exists. Both `Savant review` and `Savant eval` issues
    carry it. An issue without the label is never edited.
*   **Body layout**, in order:
    1.  line 1, a status line;
    2.  line 2, a hidden marker
        `<!-- savant: failures=N last_ok=SHA last_ok_date=DATE -->`, parsed only
        from line 2;
    3.  the measurements line;
    4.  the findings.
*   **When the run succeeds**: the script replaces the whole body.
*   **When the run fails**: it replaces only lines 1 and 2, and keeps the
    findings.
*   **Long reports**: the body is cut at 60,000 characters (GitHub's limit
    is 65,536), and the full report stays in the workflow artifact.
*   **Neutralizing model text**: in text from the model, `@` gets a
    zero-width space after it (no pings), `#` before a digit gets one too
    (no issue backlinks), and `<!--` becomes `&lt;!--` (no fake marker).

### Workflows

*   **`aplus-loop/.github/workflows/savant-review.yml`** runs its own copy
    of the script:
    *   `review` weekly (Mondays 13:17 UTC);
    *   `eval` monthly (the 1st, 13:47 UTC);
    *   `workflow_dispatch` with a mode input (works once merged);
    *   until merge only, a `push` trigger on this design's branch that runs
        `review` and `eval` once each (GitHub dispatches only workflows on
        the default branch). The last commit before merge removes it.
*   **`aplus-loop/starters/savant-review.yml`** is the template that other
    repos copy:
    *   it downloads `scripts/savant_review.py` from
        `raw.githubusercontent.com/IgorGanapolsky/aplus-loop/<SAVANT_COMMIT>/`;
    *   it checks the file against `SAVANT_SHA256` before running;
    *   it runs `review` weekly, at a minute and hour each repo changes so
        repos do not start together.

    This follows the download-and-verify pattern in the
    [EGM workflow design](../2026-12-01-egm-design-workflow/design.md)
    ("How the gate runs").
*   **Permissions**: `contents: read` and `issues: write`.
*   **Jobs**: two static jobs, `review` and `eval`, each with an `if:` on
    the schedule string, the dispatch input or the branch push.
*   **Concurrency**: each job has its own group per repo, so a manual run
    never overlaps a scheduled one.
*   **Timeouts**: the script step has `timeout-minutes: 30` and
    `continue-on-error: true`, and the job has `timeout-minutes: 35`.
*   **After the script**: the report is appended to the job summary, and
    `savant-out/` is uploaded as an artifact kept for 14 days.

### Non-Functional Requirements

*   **Python**: 3.8+, standard library only. The script starts with
    `from __future__ import annotations`, because CI runs a 3.8 job.
*   **One request per run.**
*   **Tests**: unit tests make no network calls; the HTTP call and the clock
    are passed in.

## Alternatives Considered

### Alternative A: A coding agent (OpenCode) on Savant

*   **Pros**: SubQ documents this setup, and the agent opens files on
    demand.
*   **Cons**: It needs an agent runtime in CI. Its many tool-call round trips
    each re-send context, and it is harder to cap and measure.
*   **Reason for Rejection**: It spends credit on the agent loop instead of
    on one request that uses Savant's 4M-token context.

### Alternative B: Splitting a big repo into several requests

*   **Pros**: It covers all of ThumbGate every week.
*   **Cons**: It loses reasoning across files that land in different
    requests, and costs K times as much per week.
*   **Reason for Rejection**: Core files plus one slice per week keep one
    request per run, and send every file at least once every `K` weeks.

### Alternative C: The OpenAI Python SDK

*   **Pros**: It handles retries and timeouts.
*   **Cons**: It adds a dependency to a stdlib-only repo, and its default
    retries include read timeouts, which may bill twice.
*   **Reason for Rejection**: `urllib.request` is enough, and the script
    owns its retry policy (see [Request](#request)).

### Alternative D: A reusable `workflow_call` workflow

*   **Pros**: Callers stay very short, and there is no SHA-256 to bump.
*   **Cons**: It needs a second checkout of `aplus-loop` inside each run,
    which the download-and-verify pattern avoids.
*   **Reason for Rejection**: Same as in the EGM workflow design: the
    existing pattern already works in these repos.

### Alternative E: Blocking merges on high-severity findings

*   **Pros**: It would stop a high-severity bug before merge.
*   **Cons**: A preview API may change without notice, and quality is not
    measured yet.
*   **Reason for Rejection**: Revisit after 4 weekly runs, if citation rate
    and recall hold.

### Alternative F: A pull-request review mode in v1

*   **Pros**: Feedback arrives on the PR, when it is cheapest to act on.
*   **Cons**: It adds a `pull_request` trigger and write access to PRs, and
    exposes the secret to the workflow of every same-repo PR.
*   **Reason for Deferral**: Both costs come before the G3 gate shows
    whether findings are accurate. Revisit after 4 weekly runs, if citation
    rate and recall hold. A separate drift mode is deferred for the same
    reason; `review` already reports drift when designs are sent.

### Alternative G: Other request shapes

*   **Responses API instead of Chat Completions**: it stores conversations
    until deleted ([retention](reference/subq-data-retention.md)), which
    keeps our code longer. Rejected.
*   **`low` or `max` effort by default**: unmeasured. `high` is SubQ's
    default; the eval can compare efforts later with `--effort`.
*   **Running from the owner's Mac**: the Mac is used for signed-in browser
    jobs, and weekly jobs already run in GitHub Actions. Rejected.

## Risks & Mitigations

Ordered by severity.

| Risk | Effect | Mitigation |
|---|---|---|
| Personal data in Markdown or string literals | Sent to SubQ and kept up to 60 days ([retention](reference/subq-data-retention.md)) | Send policy, plus the dry-run file lists checked in each rollout PR (G4); zero data retention is an open question |
| Secrets in tracked files | Same | Deny-list, redaction, size cap, withheld list |
| Hallucinated or vague findings | The owner's time is wasted; metrics inflated | 16-line span cap, citation check, citation rate in every header, provisional rollout gate |
| A request is billed twice | Credit lost | Retry only 429, 503, 529 and refused connections |
| Credit runs out | Runs fail | Status line says why, findings kept, one comment after 3 failures in a row |
| SubQ changes the API or prices (preview) | Runs fail, or the cost figure is wrong | Pinned model ID, dated prices, failures never block |
| Prompt injection inside a repo file | Text chosen by a file's author appears in the issue body | Output is only an issue body; mentions, backlinks and markers neutralized; nothing from the output is run |
| A bug spans two slices | It is missed | Accepted; core files are always sent |

## Open Questions

*   The console does not show zero data retention. A ZDR request is a form
    sent to SubQ, so it needs the owner's OK under project rules.
*   Does SubQ cache by prompt prefix? The docs do not say. `cached_tokens`
    in the metrics will show it.

## Detailed Implementation Plan

"The Elephant" below is the session that wrote this spec and drives the
work (see the Author line).

### Files

| Path | Action |
|---|---|
| `scripts/savant_review.py` | Create |
| `tests/test_savant_review.py` | Create |
| `.github/workflows/savant-review.yml` | Create |
| `starters/savant-review.yml` | Create |
| `docs/SAVANT_REVIEW.md` | Create |
| `README.md` | Modify (one line) |
| `.github/workflows/ci.yml` | Modify (one step in job `test`) |
| `docs/designs/2026-12-02-savant-review/design.md` | Modify (record measured defaults after step 2 of [Order and verification](#order-and-verification)) |

### `scripts/savant_review.py` (Create)

Stdlib only, `from __future__ import annotations` on the first code line,
runnable on Python 3.8, 3.10 and 3.12.

**Constants**

*   Policy: `SOURCE_EXTS`, `SOURCE_NAMES`, `DENY_GLOBS`, `DENY_DIRS`,
    `SECRET_PATTERNS`, `EVAL_EXTS` (Appendix A); `CORE_DEFAULT =
    ["docs/designs/*/design.md"]`; `MAX_FILE_BYTES = 200_000`;
    `DEFAULT_MAX_INPUT_TOKENS = 1_500_000`; `MAX_INPUT_TOKENS_CLAMP =
    3_000_000`; `CHARS_PER_TOKEN = 3.5`; `MAX_SPAN = 16`;
    `MIN_QUOTE_CHARS = 8`; `WINDOW = 3`.
*   API: `API_URL = "https://api.subq.ai/v1/chat/completions"`;
    `MODEL = "subq-savant-1.4"`; `PRICES = {"input": 0.10e-6, "cached":
    0.01e-6, "output": 0.50e-6, "as_of": "2026-12-02"}`;
    `DEFAULT_MAX_TOKENS = 64_000` (sent as `max_tokens`, never
    `max_completion_tokens`); `DEFAULT_DEADLINE = 1500`;
    `ATTEMPT_TIMEOUT = 900`; `MAX_ATTEMPTS = 3`; `MAX_FINDINGS = 25`;
    `RETRY_STATUSES = {429, 503, 529}`; `FINDINGS_SCHEMA` (Appendix B);
    `SYSTEM_PROMPT` (Appendix E); `BODY_LIMIT = 60_000`.

**Data**

```python
@dataclass
class SourceFile:
    path: str        # repo-relative POSIX path
    text: str        # redacted file text, not numbered
    redactions: int
    tokens: int      # estimate of the rendered block (header + numbered lines)

@dataclass
class Selection:
    files: list      # [SourceFile] in send order
    dropped: list    # [(path, reason)], reasons in Appendix F
    slices: int      # K; 1 when no slicing
    slice: int       # index sent; 0 when no slicing
    # properties: est_input_tokens (sum of tokens + system prompt estimate),
    #             redactions (sum)
```

**Errors**: `UsageError` (exit 2); `ConnectionRefused`, `ReadTimeout`
(network, raised by `http_post`); `ApiError(status: int, code: str,
message: str)` with `reason` = `f"{status} {code}"`, for example
`402 insufficient_credits`, where `code` is `error.code` from the JSON body
or `http` when absent; `OutputError(reason)` with reason `length`,
`refusal`, `empty` or `invalid-json`.

**Selection functions**

*   `list_tracked(root) -> list[str]`: runs `git -C <root> ls-files -z`.
    A missing `git` or a root that is not a work tree raises `UsageError`.
    Tests create their trees with `git init` and `git add`.
*   `matches(path, globs) -> bool`: `fnmatch.fnmatchcase` on the
    repo-relative POSIX path; `*` may cross `/`. Used for `--include`,
    `--exclude` and `--core`.
*   `is_denied(path) -> bool`: the lower-cased basename against
    `DENY_GLOBS` with `fnmatch.fnmatchcase`, or any lower-cased directory
    segment in `DENY_DIRS`.
*   `is_source(path) -> bool`: lower-cased extension in `SOURCE_EXTS` or
    basename in `SOURCE_NAMES`.
*   `redact(text) -> tuple[str, int]`: each `SECRET_PATTERNS` match becomes
    `[REDACTED]`; a private-key block is replaced line for line (its first
    line becomes `[REDACTED]`, each following line through the END line
    becomes empty), so the line count is unchanged.
*   `render_file(f) -> str` and `estimate_tokens(text) -> int`
    (`ceil(len(text) / CHARS_PER_TOKEN)`), format in Appendix E.
*   `make_slices(files, room) -> list[list[SourceFile]]`: `room` is
    `max_input_tokens` minus the core files' tokens. Files are ordered by
    `sha256(path)` hex and cut into consecutive slices whose summed tokens
    are `<= room`; a file with tokens `> room` is dropped as `too-large`.
*   `current_week(now) -> int`: `int(now.timestamp() // 86400) // 7`.
*   `select_files(root, include, exclude, core, max_input_tokens, week,
    read_bytes=Path.read_bytes) -> Selection`: applies, in order,
    `not-source`, `denied`, `not-included`, `excluded`, `too-big`,
    `binary`; reads and redacts; then core first (sorted by path; largest
    core files dropped as `budget` while core alone is over the cap); then
    all other files if they fit, else slice `week % K`, the rest dropped as
    `not-in-slice`. `max_input_tokens` above `MAX_INPUT_TOKENS_CLAMP` is
    clamped to it.

**Request functions**

*   `build_messages(selection) -> list`: system message `SYSTEM_PROMPT`;
    one user message, the files rendered per Appendix E, joined by one
    blank line.
*   `http_post(url, body, headers, timeout) -> tuple[int, bytes]`: uses
    `urllib.request`. `HTTPError` is returned as `(e.code, e.read())`.
    `URLError` whose `reason` is a `ConnectionRefusedError` raises
    `ConnectionRefused`. `socket.timeout`, `TimeoutError`, or a `URLError`
    wrapping either, raises `ReadTimeout`. Any other `URLError` raises
    `ApiError(0, "network", str(reason))`, not retried.
*   `call_api(messages, key, effort, max_tokens, deadline_s, post=http_post,
    clock=time.monotonic, sleep=time.sleep, wall=time.time) -> tuple[dict,
    float]`: headers `Authorization: Bearer <key>` and `Content-Type:
    application/json`; request
    body `{"model", "messages", "reasoning_effort", "max_tokens",
    "response_format": {"type": "json_schema", "json_schema":
    {"name": "savant_findings", "strict": true, "schema":
    FINDINGS_SCHEMA}}}`. Each attempt's timeout is `min(ATTEMPT_TIMEOUT,
    remaining)`. Retry only `RETRY_STATUSES` and `ConnectionRefused`, at
    most `MAX_ATTEMPTS` attempts. Backoff: on 429, sleep `60 - wall() % 60 + 1`
    seconds (limits reset each minute and no `Retry-After` is sent); on 503, 529 or `ConnectionRefused`, sleep
    5 s after the first attempt and 20 s after the second. If a sleep would
    pass the deadline, raise `ApiError(0, "deadline", ...)`. A non-2xx
    status not retried raises `ApiError`. A
    `ConnectionRefused` still failing after `MAX_ATTEMPTS` raises
    `ApiError(0, "connection_refused", ...)`. `ReadTimeout` raises
    `ApiError(0, "read_timeout", ...)` without retry. Returns the parsed
    JSON and the seconds spent.

**Check functions**

*   `parse_findings(response) -> dict`: `finish_reason == "length"` raises
    `OutputError("length")`; a non-null `message.refusal` raises
    `OutputError("refusal")`; `content` null or blank raises
    `OutputError("empty")`; content that is not JSON, or lacks a
    `findings` list, raises `OutputError("invalid-json")`. Findings are
    stably sorted by severity (high, medium, low) and cut to
    `MAX_FINDINGS`, with `truncated: true` recorded when cut.
*   `check_citations(findings, selection) -> list`: adds `"cited": bool`
    per the [Citation check](#citation-check) rule (`MAX_SPAN`,
    `MIN_QUOTE_CHARS`, a leading `\d+\|` stripped from the quote).
*   `cost_usd(usage) -> float`: missing `prompt_tokens_details` or
    `completion_tokens_details` count as 0.
*   `plant_bugs(selection, n, seed) -> tuple[Selection, list]`: shuffles the
    sent `EVAL_EXTS` files with `random.Random(seed)`, then takes one
    randomly chosen candidate line (Appendix C) from each file that has one,
    until `n` plants; fewer candidates give fewer plants, and recall uses
    the real count; returns a new `Selection` with changed `text` for
    planted files (the source tree is never written) and plants
    `[{"file", "line", "before", "after"}]`.
*   `score_recall(plants, findings) -> dict`: a plant is found when a
    finding names its file, has `line <= end_line <= line + MAX_SPAN - 1`,
    and `line - WINDOW <= planted_line <= end_line + WINDOW`, scored on the
    findings after the cut to 25. Returns
    `plants`, `found`, `recall`, `other_findings`.

**Output functions**

*   `neutralize(text) -> str`: `@` followed by U+200B; `#` before a digit
    followed by U+200B; `<!--` to `&lt;!--`. Applied to every string the
    model returned (`file`, `title`, `explanation`, `quote`,
    `suggested_fix`, `summary`). The quote is HTML-escaped first and then
    gets only the `@` and `#` rules, so it is not escaped twice.
*   `render_report(metrics, findings, summary) -> str` and
    `status_line(metrics, marker=None) -> str`: templates in Appendix G. The
    `failed` line takes `last_ok` and `last_ok_date` from the issue marker;
    without one it says "no successful run yet". An eval report also lists
    the plants (file, line, before, after).
*   `write_outputs(out_dir, report, findings, metrics)`: writes
    `savant-report.md`, `savant-findings.json` and `savant-metrics.json`
    on every outcome, including `skipped` and `dry-run`.
*   class `Api`: copied verbatim from `scripts/egm_design_gate.py` (lines
    215-234), on purpose, because this script is downloaded as one file. A
    comment above it names the source so a fix to one copy is applied to
    both. `main` reads `GITHUB_TOKEN` and `GITHUB_REPOSITORY`.
*   `read_marker(body) -> dict`: reads the marker only from line 2 of the
    issue body; anything else gives `{"failures": 0, "last_ok": "",
    "last_ok_date": ""}`.
*   `upsert_issue(api, title, metrics, report) -> None`: finds the open
    issue with the exact title among `GET /issues?state=open&labels=
    savant-review` (paged). On `ok`: replace the whole body (Appendix G),
    cut to `BODY_LIMIT` characters with a final line pointing to the
    artifact, or `POST /issues` with label `savant-review` when none
    exists. On `failed`: if an issue exists, replace lines 1 and 2 only,
    with `failures + 1`; when that reaches 3, also `POST
    /issues/{n}/comments` with the text in Appendix G. If no issue exists,
    do nothing. On `skipped` or `dry-run`: do nothing. Any exception here is
    printed as `::warning::issue update failed: <error>` and does not
    change the exit code.

**CLI and `main`**

```text
savant_review.py run  [--root .] [--include GLOB]... [--exclude GLOB]...
                      [--core GLOB]... [--max-input-tokens N] [--seed N]
                      [--effort low|high|max] [--max-tokens N]
                      [--deadline SECONDS] [--out savant-out]
                      [--issue-title TITLE] [--dry-run]
savant_review.py eval [same flags] [--plants 5]
```

*   `--core` defaults to `CORE_DEFAULT`; given values add to it.
*   `SUBQ_API_KEY` unset or empty: status `skipped`, prints
    `::warning::SUBQ_API_KEY is not set; Savant review skipped`, writes the
    outputs, exits 0.
*   `--issue-title` without `GITHUB_TOKEN` or `GITHUB_REPOSITORY`: prints
    `::notice::GITHUB_TOKEN or GITHUB_REPOSITORY not set; issue update
    skipped`.
*   `--dry-run`: no key needed, no API call; status `dry-run`.
*   Exit 0 for `ok`, `skipped`, `failed`, `dry-run`; exit 2 for
    `UsageError` or bad arguments.
*   `savant-metrics.json`: fields and types in Appendix D.

### `tests/test_savant_review.py` (Create)

`unittest` only (CI runs `python -m unittest discover -s tests`). It loads
the script with `importlib.util.spec_from_file_location` from
`scripts/savant_review.py` and sets `sys.modules[spec.name] = module` before
`exec_module`, because `@dataclass` with postponed annotations looks the
module up there. Temp trees use `git init`,
`git add`. No network: `post`, `clock` and `sleep` are fakes.

*   **Send policy**: allow-list; `DENY_GLOBS` gives `denied` for
    source-extension names (`.env.sh`, `aws_credentials.py`,
    `My_Secret.yml`), while `.env.local` is only asserted "not sent"; `DENY_DIRS` segments, `--exclude`, `--include` cannot add a
    non-source file, deny beats `--include`, JSON excluded except
    `package.json`, NUL-byte file is `binary`, a 200 KB+ file is
    `too-big`, each `SECRET_PATTERNS` entry and a private-key block are
    redacted with the line count unchanged.
*   **Budget**: core first; core alone over the cap drops the largest as
    `budget`; a file larger than `room` is `too-large`; each slice fits
    `room`; seeds `0..K-1` together send every non-core file; the same seed
    sends the same text; `--max-input-tokens 9000000` is clamped.
*   **Request**: 429 then 200 gives `ok` and sleeps to the next minute; 503
    and 529 retried; `ConnectionRefused` retried; 502, 504, 400
    `context_length_exceeded`, 401 and 402 not retried; `ReadTimeout` not
    retried; deadline stops retries; `http_post` maps `HTTPError`,
    refused, timeout and other `URLError` as stated.
*   **Output parsing**: `length`, `refusal`, null content and invalid JSON
    each give `failed` with that reason; 30 findings are cut to 25 with
    `truncated: true`, high severity kept first.
*   **Citations**: confirmed; quote outside span; span over 16 lines;
    `end_line < line`; wrong file; quote under 8 characters; quote with a
    `12|` prefix.
*   **Cost**: sample `usage` with and without the details objects.
*   **Eval**: candidates follow Appendix C (comment lines skipped, `===`
    and `<<=` not counted); deterministic per seed; at most one plant per
    file; source files unchanged on disk; recall honors span cap and
    `WINDOW`; `eval` end to end with a fake `post`.
*   **Report and issue**: neutralization of `@`, `#12`, `<!--`;
    `read_marker` ignores a marker outside line 2; `upsert_issue` with a
    fake `Api` creates with the label, edits only the labeled issue,
    replaces the whole body on `ok` and resets the count, keeps findings
    on `failed`, comments once when the count reaches 3, does nothing on
    `failed` with no issue, cuts at `BODY_LIMIT`, and an `Api` error leaves
    exit code 0.
*   **CLI**: missing key gives `skipped`, the warning line and exit 0;
    `--dry-run` without a key gives `dry-run`; a non-git root gives exit 2;
    `main` with a fake `post` writes all three files.

### `.github/workflows/savant-review.yml` (Create)

```yaml
name: Savant review
on:
  schedule:
    - cron: "17 13 * * 1"   # review, Mondays
    - cron: "47 13 1 * *"   # eval, 1st of the month
  workflow_dispatch:
    inputs:
      mode:
        type: choice
        options: [review, eval]
        default: review
  push:                      # temporary: removed in the last commit before merge
    branches: [savant-review]
permissions:
  contents: read
  issues: write
jobs:
  review:
    if: github.event.schedule == '17 13 * * 1' || github.event_name == 'push' || (github.event_name == 'workflow_dispatch' && inputs.mode == 'review')
    concurrency: { group: "savant-${{ github.repository }}-review", cancel-in-progress: false }
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - name: Savant review
        continue-on-error: true
        timeout-minutes: 30
        env:
          SUBQ_API_KEY: ${{ secrets.SUBQ_API_KEY }}
          GITHUB_TOKEN: ${{ github.token }}
        run: python scripts/savant_review.py run --root . --issue-title "Savant review"
      - name: Job summary
        if: always()
        run: test -f savant-out/savant-report.md && cat savant-out/savant-report.md >> "$GITHUB_STEP_SUMMARY" || true
      - uses: actions/upload-artifact@v5
        if: always()
        with: { name: savant-review, path: savant-out/, retention-days: 14, if-no-files-found: ignore }
  eval:
    if: github.event.schedule == '47 13 1 * *' || github.event_name == 'push' || (github.event_name == 'workflow_dispatch' && inputs.mode == 'eval')
    concurrency: { group: "savant-${{ github.repository }}-eval", cancel-in-progress: false }
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - name: Savant eval
        continue-on-error: true
        timeout-minutes: 30
        env:
          SUBQ_API_KEY: ${{ secrets.SUBQ_API_KEY }}
          GITHUB_TOKEN: ${{ github.token }}
        run: python scripts/savant_review.py eval --root . --plants 5 --issue-title "Savant eval"
      - name: Job summary
        if: always()
        run: test -f savant-out/savant-report.md && cat savant-out/savant-report.md >> "$GITHUB_STEP_SUMMARY" || true
      - uses: actions/upload-artifact@v5
        if: always()
        with: { name: savant-eval, path: savant-out/, retention-days: 14, if-no-files-found: ignore }
```

### `starters/savant-review.yml` (Create)

Same `review` job, no `eval`, no `push` trigger, and this step before the
run step (the run step then calls `python "$RUNNER_TEMP/savant_review.py"`):

```yaml
      - name: Download pinned Savant script
        env:
          SAVANT_COMMIT: REPLACE_WITH_APLUS_LOOP_COMMIT
          SAVANT_SHA256: REPLACE_WITH_SHA256
        run: |
          curl -fsSL -o "$RUNNER_TEMP/savant_review.py" \
            "https://raw.githubusercontent.com/IgorGanapolsky/aplus-loop/$SAVANT_COMMIT/scripts/savant_review.py"
          echo "$SAVANT_SHA256  $RUNNER_TEMP/savant_review.py" | sha256sum -c -
```

The placeholders make the verify step fail (and the run step skip) until a
rollout PR fills in a real commit and hash. Header comments tell the copier
to fill both, change the cron minute and hour, and add `--include`,
`--core` or `--max-input-tokens` if needed.

### `docs/SAVANT_REVIEW.md` (Create) and `README.md` (Modify)

*   The doc covers only: setting `SUBQ_API_KEY`, copying the starter and
    filling the pin, picking a cron time, running `--dry-run` and checking
    the file lists, and reading the issue (status line, citation rate,
    "citation not found"). It links this design for policy, cost and gate.
*   README: after the paragraph on the CI starter (line 196), add: "For a
    weekly whole-repo review by SubQ Savant, see
    [docs/SAVANT_REVIEW.md](docs/SAVANT_REVIEW.md)."

### `.github/workflows/ci.yml` (Modify)

In job `test`, after the step "Unit tests", add:

```yaml
      - name: Savant send policy on the real tree
        run: |
          python scripts/savant_review.py run --root . --dry-run --out "$RUNNER_TEMP/savant"
          python - "$RUNNER_TEMP/savant/savant-metrics.json" <<'EOF'
          import json, sys, os
          m = json.load(open(sys.argv[1]))
          assert m["status"] == "dry-run", m["status"]
          bad = [p for p in m["sent"] if os.path.basename(p).lower().startswith(".env")
                 or p.endswith((".jsonl", ".csv")) or (p.endswith(".json") and not p.endswith("package.json"))]
          assert not bad, bad
          dropped = {p for p, _ in m["files_dropped"]}
          for p in ["example/funnel/metrics.jsonl", "example/followups/leads.csv",
                    "example/funnel/funnel.json", "example/verified-facts/facts.json"]:
              assert p in dropped, p
          print("sent", m["files_sent"], "dropped", len(dropped))
          EOF
```

Purpose: the unit tests use synthetic trees; this step checks the policy on
the real tracked tree, including this repo's own data files.

### Rollout (separate PRs, only after the G3 gate passes)

*   **Each PR**: creates `.github/workflows/savant-review.yml` from the
    starter, fills `SAVANT_COMMIT` (the merge commit) and `SAVANT_SHA256`,
    sets a distinct cron time, and puts the `--dry-run` sent and withheld
    lists in the PR body. The Elephant checks them for data files before
    merge.
*   **`dayglass-mac`**: no extra flags (about 146K tokens, estimated on
    2026-12-02 at 3.6 characters per token over tracked text files).
*   **`dayglass`**: no extra flags; `CORE_DEFAULT` already makes
    `docs/designs/*/design.md` core. `DENY_DIRS` excludes `recordings/`
    and `transcripts/`, and `DENY_GLOBS` excludes `*.jsonl`, `*.csv`,
    `*.sqlite*` and `*.db`.
*   **`ThumbGate`**: `--core 'src/*' --core 'bin/*'`; the rest rotates in
    slices under the 1.5M cap. ThumbGate's design gate requires a
    `Design-Doc:` line in the PR body; the rollout PR includes one.
*   **The key**: each repo has `SUBQ_API_KEY` as an Actions secret, set from
    the owner's Mac Keychain.
*   **If the gate fails**: no rollout. The Elephant posts the recall,
    citation rate and cost on the `Savant eval` issue, and the weekly
    `aplus-loop` run continues.

### Order and verification

1.  Write the script and tests. Unit tests pass on Python 3.8, 3.10 and
    3.12.
2.  Push the branch with the temporary `push` trigger. Its `review` run is
    the first review. If it ends with reason `length`, raise
    `DEFAULT_MAX_TOKENS` to 128,000; if `latency_s` is over 0.8 ×
    `--deadline`, set the workflow's `--effort low`. Record either change in
    `design.md`.
3.  The same push runs `eval`; record recall. A 1 of 5 result gets one more
    `eval`: a commit adds `--seed <week + 1>` to the eval command, pushes,
    and is reverted before merge (G3).
4.  Remove the `push` trigger, then merge.
5.  If the G3 gate passes, open the rollout PRs.

## Appendix A: send policy lists

*   **`SOURCE_EXTS`**:

    ```text
    .py .js .mjs .cjs .ts .tsx .jsx .swift .rs .go .rb .sh .bash .zsh .yml
    .yaml .toml .md .html .css .sql .kt .java .c .h .m .mm
    ```

*   **`SOURCE_NAMES`**:

    ```text
    Dockerfile Makefile package.json Package.swift Cargo.toml pyproject.toml
    ```

*   **`DENY_GLOBS`** (lower-cased basename, `fnmatch.fnmatchcase`):

    ```text
    .env* *.pem *.key *.p12 *.mobileprovision *id_rsa* *secret* *credential*
    *.sqlite* *.db *.jsonl *.csv *.log
    ```

*   **`DENY_DIRS`** (any lower-cased directory segment):

    ```text
    recordings transcripts fixtures testdata node_modules vendor dist build
    .build
    ```

*   **`SECRET_PATTERNS`**:

    ```text
    sk-[A-Za-z0-9_-]{20,}
    gh[pousr]_[A-Za-z0-9]{30,}
    github_pat_[A-Za-z0-9_]{30,}
    AKIA[0-9A-Z]{16}
    xox[abpr]-[A-Za-z0-9-]{10,}
    eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}
    ```

    plus the private-key block rule in `redact`.

*   **`EVAL_EXTS`**: `.py .js .mjs .cjs .ts .tsx .jsx .swift .rs .go .rb
    .kt .java .c .h .m .mm`.

## Appendix B: `FINDINGS_SCHEMA`

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["findings", "summary"],
  "properties": {
    "summary": {"type": "string", "description": "Two sentences on the overall state of the code."},
    "findings": {
      "type": "array",
      "description": "At most 25 findings, highest severity first.",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["file", "line", "end_line", "category", "severity", "title", "explanation", "quote", "suggested_fix"],
        "properties": {
          "file": {"type": "string", "description": "Path exactly as in the FILE header."},
          "line": {"type": "integer", "description": "First line of the problem."},
          "end_line": {"type": "integer", "description": "Last line; end_line - line must be at most 15."},
          "category": {"type": "string", "enum": ["bug", "security", "dead-code", "drift", "other"]},
          "severity": {"type": "string", "enum": ["high", "medium", "low"]},
          "title": {"type": "string"},
          "explanation": {"type": "string"},
          "quote": {"type": "string", "description": "Text copied exactly from one line between line and end_line, without its number prefix."},
          "suggested_fix": {"type": "string"}
        }
      }
    }
  }
}
```

## Appendix C: eval candidates

*   Files: `EVAL_EXTS` only.
*   Lines whose stripped text starts with `#`, `//`, `/*` or `*` are skipped.
*   A line is a candidate when the total count of matches of these patterns
    is exactly 1; the match is replaced as shown:

    | Pattern | Replacement |
    |---|---|
    | `(?<![<>=!])<=(?!=)` | `<` |
    | `(?<![<>=!])>=(?!=)` | `>` |
    | `(?<![=!<>])==(?!=)` | `!=` |
    | `(?<![=!])!=(?!=)` | `==` |
    | `\band\b` | `or` |
    | `\bor\b` | `and` |
    | `&&` | `\|\|` |
    | `\|\|` | `&&` |

*   Operators inside string literals are not detected; such plants count
    against recall. Accepted.

## Appendix D: metrics fields

All fields are always present; values not known for an outcome are `null`.

| Field | Type | Null when |
|---|---|---|
| `status` | `ok`, `skipped`, `failed`, `dry-run` | never |
| `reason` | string | `ok`, `dry-run` |
| `mode` | `review` or `eval` | never |
| `repo`, `commit` | string (`GITHUB_REPOSITORY`, `git rev-parse HEAD`) | never (`local` when unset) |
| `model`, `effort` | string | never |
| `seed` | int | never |
| `started_at` | ISO 8601 UTC string | never |
| `latency_s` | float | `skipped`, `dry-run` |
| `files_sent` | int | never |
| `sent` | list of paths | never |
| `files_dropped` | list of `[path, reason]` | never |
| `est_input_tokens`, `redactions`, `slices`, `slice` | int | never |
| `prompt_tokens`, `cached_tokens`, `completion_tokens`, `reasoning_tokens` | int | no response |
| `cost_usd` | float | no response |
| `prices_as_of` | string | never |
| `findings`, `confirmed` | int | not `ok` |
| `citation_rate`, `median_span` | float | not `ok`, or no findings |
| `truncated` | bool | not `ok` |
| `plants`, `found`, `other_findings` | int | not `eval`, or not `ok` |
| `recall` | float | not `eval`, or not `ok` |

## Appendix E: prompt and message format

`SYSTEM_PROMPT`:

```text
You review a software repository. The user message holds every file sent,
each under a header "### FILE <path> (<n> lines)" with lines numbered
"<number>|<text>".

Report real problems only: bugs, security problems, dead code (code that is
never called or can never run), and drift (code that no longer does what a
design.md file in the message says). Do not report style, naming,
formatting or missing comments. Do not report anything about files you were
not given.

For each finding:
- file: the path exactly as in its FILE header;
- line and end_line: the lines of the problem, at most 16 lines
  (end_line - line <= 15);
- quote: text copied exactly from one of those lines, without the
  "<number>|" prefix, at least 8 characters;
- category: bug, security, dead-code, drift or other;
- severity: high (wrong results, data loss, security), medium, or low.

Return at most 25 findings, highest severity first. If you find nothing,
return an empty list. Report drift only when a design.md file was sent.
```

User message: each file rendered as

```text
### FILE path/to/file.py (240 lines)
1|first line
2|second line
```

with no padding on numbers, and one blank line between files. A file's
`tokens` estimate covers its header and numbered lines.

## Appendix F: drop reasons

`not-source`, `denied`, `not-included`, `excluded`, `too-big` (over
200,000 bytes), `binary`, `budget`, `too-large` (bigger than `room`),
`not-in-slice`.

## Appendix G: issue and report templates

Status line (line 1), by outcome:

```text
ok:      Savant review of <commit7> on <YYYY-MM-DD>: <n> findings, <confirmed> with confirmed citations, $<cost> (<prompt_tokens> in, <completion_tokens> out), <latency>s.
eval ok: Savant eval of <commit7> on <YYYY-MM-DD>: recall <found>/<plants>, <n> findings, $<cost>.
failed:  Last run <YYYY-MM-DD> failed: <reason>. Findings below are from <last_ok date or "no successful run yet"> at <last_ok commit7>.
```

Line 2: `<!-- savant: failures=<n> last_ok=<commit7> last_ok_date=<YYYY-MM-DD> -->`.

The budget's `room` subtracts the system prompt; the blank lines between
files are not counted, so `est_input_tokens` may pass the cap by a few
hundred tokens. Accepted.

Then:

```text
**Measured:** <files_sent> files sent, <files_dropped> withheld, est <est> tokens; slice <slice+1> of <slices>; citation rate <rate>; median span <span>; model subq-savant-1.4, effort <effort>.

<summary>

### High
- **<title>** — `<file>:<line>-<end_line>` (<category>) <"" or "· citation not found">
  <explanation>
  > <quote, HTML-escaped>
  Fix: <suggested_fix>

### Medium
...

<details><summary>Withheld files (<n>)</summary>

first 50 as "- path (reason)", then "... and <m> more (see the artifact)"
</details>
```

Comment after 3 failed runs in a row: `Savant review has failed 3 runs in a
row. Last reason: <reason>. Findings in this issue are from <last_ok date>.`

`savant-report.md` uses the same text as the issue body, without the line-2
marker. For `failed`, `skipped` and `dry-run` it holds only the status line
(`Savant review skipped: SUBQ_API_KEY is not set.` or `Dry run: <files_sent>
files would be sent, est <est> tokens.`) and the withheld list.
