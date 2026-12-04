# Stage 6: Comprehension test

Target: design_draft.md revision 2, lines 1-398 (feature) and 399-640 (implementation). Reviewer: egm-comprehension, fresh context, document only, no standard.

**What this proposes**

A single stdlib-only Python script, `scripts/savant_review.py`, hosted in `aplus-loop`, plus a workflow that runs it. Once a week it sends a repo's tracked source files to SubQ's Savant model in one request. Before anything leaves the repo, a fixed send policy filters the files (allow-list, deny-list, size and binary checks, redaction). Savant returns up to 25 JSON findings. The script checks each citation against the text it sent, works out the cost from `usage`, and rewrites one labeled GitHub issue per repo. Once a month an `eval` mode plants 5 operator flips in an in-memory copy of the code and measures recall. Repos over the 1.5M-token cap send "core" files every week plus a slice of the rest that rotates by ISO week. The other repos get a starter workflow that downloads and verifies the script, but only if aplus-loop's first numbers pass a gate (citation rate of at least 0.7, recall of at least 0.4).

**How the existing system works, per this document**

Today, reviewers (CodeRabbit, Codex, Claude threads) only see a PR's diff and the files near it. Nothing has ever called Savant, and $19.99 of free SubQ credit sits unused. aplus-loop already has a download-and-verify workflow pattern and a stdlib GitHub `Api` class in `scripts/egm_design_gate.py`. The repos are stdlib-only, and CI includes a Python 3.8 job.

## Findings (0 Blocker, 6 Major, 12 Nit)

1. Major. Sorting by path after the weekly shuffle undoes the shuffle; say whether the shuffle picks which files go in and the sort only sets order.
2. Major. "Every file reviewed over a few weeks" is only probabilistic with an independent weekly shuffle; state coverage or use a deterministic rotation.
3. Major. Unclear whether `--include` narrows or overrides the allow-list.
4. Major. Whether reasoning counts toward `max_tokens` is unstated; affects `length` failures and the cost ceiling.
5. Major. Result for a quote under 8 characters is unstated.
6. Major. Does `skipped` count toward 3 failures in a row; do review and eval share a counter; must the eval issue carry `savant-review`?
7-18. Nits: undefined "Elephant session"/"stage 5"; undefined "SubQ Snap"; $20 granted vs $19.99 shown; "preview" first appears late; G5 vs Issue output disagree on what a failure rewrites; `cited` vs "confirmed"; "the three files" names only two; `metadata` contents undefined; ThumbGate `Design-Doc:` gate undefined; which runs count as "first" for the gate; why pinning avoids the shared pool; copied `Api` class behavior undescribed.
