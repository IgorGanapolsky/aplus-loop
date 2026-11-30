# Security

## What this project runs

A+ Loop is Markdown plus three Python scripts using only the standard library.

- `scripts/battery.py` reads a tracker file and reports problems. It runs no commands, makes no network calls, and does not read the data sources a tracker names.
- `scripts/install.py` copies files into your repository. It runs nothing else.
- `scripts/capture_check.py` is the one script that runs something. It runs the command you pass it, with your own permissions, in your current directory. There is no sandbox and no allowlist. It starts the command without a shell (`shell=False`), closes its stdin, stops it after a time limit (default 60 seconds, at most 3600), and writes a receipt file that only you can read. Do not pass it a command you would not run yourself. Receipts can contain private arguments and paths, so do not commit or share them without reading them first.

A tracker never causes a command to run. The checker validates the record you supply. It does not prove that the evidence in it is true.

## Reporting a problem

If GitHub shows "Report a vulnerability" on this repository's Security tab, use it. If not, open an issue that says you have a security concern and leave out exploit details. The maintainer will reply there and move the details somewhere private.

This is a small project with one maintainer. There is no response-time promise.

## Supported versions

Only the latest release and `main`.
