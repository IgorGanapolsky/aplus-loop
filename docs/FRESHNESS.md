# Standalone command and freshness helpers

`scripts/allowlist.py` and `scripts/freshness.py` are standalone modules. They are **not wired into `scripts/battery.py`**; the inline allowlist there still contains `bash`, `sh`, and `curl`. No live gate is claimed, and this change does not claim that tests passed.

## Declared commands

Trackers can declare commands to run (for example, a test command). The allowlist helper checks only the executable token against the exact bare names `python`, `python3`, `pytest`, `node`, `npm`, `npx`, `pnpm`, `yarn`, `bun`, `deno`, `make`, `go`, `cargo`, `uv`, `ruff`, `tox`, and `nox`; it also permits `python3.N` and simple `./` executable names. It rejects `bash`, `sh`, and `curl`, as well as shell metacharacters/arguments in the token. It does not parse tracker files or execute commands. An allowed program may itself launch subprocesses or access the network; declared commands therefore carry shell/network egress risk and require review.

## Freshness rows

A row has `source` and `max_age`, plus `last_updated` for an HTTP(S) URL. Durations accept positive seconds, minutes, hours, days, or weeks (for example `30d`, `2 weeks`, `1h 30m`). Local file age uses the latest tracked git commit timestamp, falling back to filesystem mtime when unavailable. A local row within its threshold returns `FRESHNESS_VERIFIED`; an over-age row returns `stale`. URL sources are never fetched, require a caller-supplied timezone-aware ISO-8601 `last_updated`, and return `STRUCTURAL_ONLY` while within threshold (or `stale` if the supplied date is old). Unknown fields, missing values, naive/future timestamps, and invalid durations are rejected.

freshness verification confirms the age of the declared source only, not its content or correctness, and anyone who can write the source can write a false one.

The modules are advisory helpers, not a security boundary; command names and timestamps do not establish what code will run or whether source content is trustworthy. Tests were not run; pytest was unavailable in this GitHub-only workflow.
