# Design note: running an evidence command (not implemented)

Status: this note was written as a proposal before gates existed. Since then
`battery.py --run-checks` (see [gates](GATES.md)) does run the command in a row's
`Check` column. It is an explicit flag, off by default, with no allowlist, no
clean environment and no output-size bound, so it meets only part of the list
below. Read "never runs commands" below as the default behavior, not the whole
tool.

## Why a tracker does not run commands by default

A tracker is a text file that people, agents, and pull requests edit. If the
checker executed a command written in a row, anyone who can change the file
could run code on the machine or CI runner that checks it. That includes a
pull request from a fork. Without `--run-checks` the checker is read-only and
starts nothing; with it, the risk above is real, so keep it out of CI for
untrusted pull requests.

## What exists today

- `scripts/capture_check.py` runs **one command you supply on its own command
  line** and records its output, exit code, timing and artifact hashes. See
  [check receipts](CHECK_RECEIPTS.md).
- `Freshness` rows (see the README) check a declared as-of date offline. The
  checker trusts the date; it does not read the data source. The `json:` and
  `git:` forms read a local file or git history, but only with `--run-checks`.
- `battery.py --run-checks` runs row `Check` commands and `agents:` rules,
  without a shell, with a timeout and your permissions.
- `scripts/collect.py` fetches numbers from Stripe, Clarity, App Store Connect,
  IMAP or a JSON URL using credentials from environment variables.

## What a safer opt-in would still need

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

Items 2 and 3 (an allowlist outside the tracker, a clean environment and an
output bound) are not implemented. Nothing here is a commitment or a roadmap.
