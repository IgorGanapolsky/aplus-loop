# Gates: make tracker rows prove themselves

A row's Evidence cell is a claim. A gate is a check the tracker can run
itself. Add either or both optional columns to the tracker table:

| # | Item | Grade | Evidence | Next move | Check | Freshness | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Lot catalog | 40 | refreshed 2026-11-27 | Keep refresh daily | | `json:public/data.json#generated_at <= 7d` | active |
| 2 | Desk boots | 70 | boot check green | Keep it green | agents:#tax-deed-desk-pre-merge-gate | | active |
| 3 | Lien tests | 65 | 151 passed | Cover new county | `python3 -m pytest tests/test_liens.py -q` | | active |

Gates are parsed and syntax-checked on every run but execute only with
`--run-checks`:

```sh
python3 tools/aplus-loop/battery.py TRACKER.md --strict --run-checks
```

Exit `1` if any active row's gate fails, `2` for malformed gate syntax.
Paused, retired and out-of-scope rows never run.

## Check: executable evidence

A command in backticks. It runs from `--root` (default: the current
directory) **without a shell**, so `;`, `|`, `&&` and `$VAR` are passed as
plain arguments. If you need a pipeline, say so explicitly:
`` `bash -c "curl -fsS https://example.com/health | grep ok"` ``.
Each command has a timeout (`--check-timeout`, default 300 s). A failure
reports the exit code and the last 2,000 characters of output.

## Freshness: data that must not go stale

`SOURCE <= LIMIT`, where LIMIT is a number with `m`, `h`, `d` or `w`.

- `json:PATH#key.path` reads an ISO 8601 timestamp or date from a JSON file
  (dots walk nested keys; numbers index lists). Use the field your pipeline
  writes when it actually refreshed the data, not a file modification time.
- `git:PATH` uses the time of the last commit that touched PATH. This needs
  full history: in a shallow clone the gate fails rather than report the
  clone's own commit time. In GitHub Actions use `fetch-depth: 0`.

A timestamp more than an hour in the future also fails. Use `--now ISO` to
evaluate at a fixed time, for reproducible examples and tests.

The same column also accepts the declared form
`source=...; as-of=YYYY-MM-DD; max-age-days=N`, checked offline under
`--strict` (see `example/freshness/`). Prefer `json:`/`git:` where the data
records its own refresh time: a declared `as-of` date is only as true as the
person who typed it.

## agents: rules from your AGENTS.md

Do not copy your agent rules into the tracker. Point at them:

- `agents:#section-slug` runs the single runnable command (a code span such
  as `` `python3 scripts/check.py` ``) inside that AGENTS.md section. The slug
  is GitHub's heading anchor. If the section names no runnable command or
  more than one, the gate fails and lists them; pin one instead.
- `` agents:`exact command` `` runs that command only if AGENTS.md still
  names it verbatim, and reports which section does.

If the rule is renamed, removed or its command changes, the gate fails with
"the rule was renamed or removed" or "no longer names", so the tracker cannot
silently drift from the rules agents actually follow. Use `--agents PATH` for
an AGENTS.md outside the root.

## Run gates in CI (opt in)

Copy [starters/aplus-check.yml](https://github.com/IgorGanapolsky/aplus-loop/blob/main/starters/aplus-check.yml) to
`.github/workflows/aplus-check.yml`. By default it only validates rows
(`--strict`) on every pull request, on pushes to `main`, and daily; it runs no
command from the tracker. To run gates in CI, uncomment the `--run-checks`
step. That executes whatever the tracker names, including a command added in a
pull request, so review tracker changes like code. If GitHub Actions minutes are
a concern, run the same command from any scheduler you already have; the
checker needs only Python 3.8+.

## Safety and limits

- `--run-checks` executes what the tracker says, with your permissions. Read
  tracker changes in a PR before running them locally. In CI keep read-only
  permissions and use `pull_request`, never `pull_request_target`.
- A passing gate shows a command exited 0 or a source was within its limit
  at run time. It does not show the command tests the right thing, or that
  the timestamp field is written honestly by the pipeline.
- No network access is added by the checker itself; a Check command may use
  the network if you write one that does.
