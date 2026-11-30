# Security

## What this project runs

A+ Loop is Markdown plus five Python scripts using only the standard library. Three of them can run commands or reach the network when you ask. Nothing does either by default.

- `scripts/battery.py` reads a tracker file and reports problems. By default it runs no commands and makes no network calls. With `--run-checks` it executes the command in each active row's `Check` column (and `agents:` rules read from your AGENTS.md), and `git:` Freshness limits run `git log`. Those commands run with your permissions, with no sandbox and no allowlist, and without a shell, with a time limit (default 300 seconds). A tracker edit, including one in a pull request, can therefore run a command if your CI passes `--run-checks`. The CI starter does not pass it by default.
- `scripts/collect.py` fetches numbers into a local log. It reads credentials from environment variables (Stripe key, Clarity token, App Store Connect key, IMAP login) and makes read requests to Stripe, Clarity, App Store Connect, an IMAP server, or any JSON URL you name. The App Store path runs `openssl` to sign a token. It does not follow redirects. The scheduled starter `starters/aplus-collect.yml` runs it with repository secrets and write access to commit the log, so only enable it with secrets you are willing to expose to that job.
- `scripts/capture_check.py` runs the command you pass it, with your own permissions, in your current directory. There is no sandbox and no allowlist. It starts the command without a shell (`shell=False`), closes its stdin, stops it after a time limit (default 60 seconds, at most 3600), and writes a receipt file that only you can read. Do not pass it a command you would not run yourself. Receipts can contain private arguments and paths, so do not commit or share them without reading them first.
- `scripts/install.py` copies files into your repository and makes no network requests.
- `scripts/claim_gate.py` is an optional Claude Code stop hook. It reads the agent's final message and your evidence folder. It runs nothing, fetches nothing and sends nothing.

The checker validates the record you supply. It does not prove that the evidence in it is true, and a passing gate shows only that a command exited 0 or a source was within its age limit.

## Reporting a problem

If GitHub shows "Report a vulnerability" on this repository's Security tab, use it. If not, open an issue that says you have a security concern and leave out exploit details. The maintainer will reply there and move the details somewhere private.

This is a small project with one maintainer. There is no response-time promise.

## Supported versions

Only the latest release and `main`.
