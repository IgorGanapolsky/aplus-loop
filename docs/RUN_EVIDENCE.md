# Design note: running an evidence command (not implemented)

Status: proposal only. No code in this repository runs a command from a
tracker. `battery.py` reads Markdown and starts nothing. That is a stated
property of the project, and this note explains why it is kept and what an
opt-in could look like.

## Why the tracker never runs commands

A tracker is a text file that people, agents, and pull requests edit. If the
checker executed a command written in a row, anyone who can change the file
could run code on the machine or CI runner that checks it. That includes a
pull request from a fork. Keeping the checker read-only also keeps the
"Python 3.8+, stdlib only, starts nothing" promise.

## What exists today

- `scripts/capture_check.py` runs **one command you supply on its own command
  line** and records its output, exit code, timing and artifact hashes. See
  [check receipts](CHECK_RECEIPTS.md).
- `Freshness` rows (see the README) check a declared as-of date offline. The
  checker trusts the date; it does not read the data source.

## If an opt-in is ever added

Require all of these, so a tracker edit alone can never run anything:

1. An explicit flag on the command line, for example `--run-evidence`. Never
   on by default, never enabled by a value inside the tracker.
2. An allowlist file kept outside the tracker (for example
   `.aplus-allowlist`), listing exact command strings. A row may only name an
   entry that is already on the list. Anything else is reported and skipped.
3. No shell. Run the listed argument vector directly, with a timeout, a
   bounded output size, a clean environment, and no network unless the
   allowlist entry says so.
4. A receipt, not a verdict. Record the command, exit code, time and output
   hash, and say that the check ran. A passing exit code proves only what the
   command tests.
5. Not in pull-request CI for untrusted forks.

This stays a proposal until someone has a real need and a maintainer reviews
a patch. Nothing here is a commitment or a roadmap.
