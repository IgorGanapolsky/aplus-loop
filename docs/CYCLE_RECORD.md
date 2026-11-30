# What cycle completeness checks

`--check-cycle` validates the Markdown sections already used by the tracker
template. No second file format or service is required. It reads supplied
statements; it does not execute an acceptance check, follow a reference,
authenticate a receipt, or prove an outcome.

```sh
python3 scripts/battery.py TRACKER.md --check-cycle
python3 scripts/battery.py TRACKER.md --check-cycle --strict --json
python3 scripts/battery.py TRACKER.md --check-cycle --strict --diff
```

In an installed project, use `tools/aplus-loop/battery.py` as the checker.

## Required record

| Location | Required information |
| --- | --- |
| `Outcome:` | A specific intended result or claim. |
| `Measurement window:` | The observation period or comparison conditions. |
| Tracker table | A valid snapshot of the assessed items. |
| `## Selected improvement` | Target row and reason; baseline and source; one authorized change; acceptance check. |
| `## Outcome log` | Date and action; state; verdict; verification source and exact artifact version; before → after; what remains unknown. |

Use the field labels in `TRACKER.template.md`. A label followed by a colon
with no value is incomplete. Placeholder text such as `TBD` or `[fill this in]`
is also incomplete. Example sections inside code fences do not count as a
completed cycle. The latest selected improvement and outcome log are checked;
a new empty attempt cannot borrow an earlier complete log.

Allowed states are `prepared`, `executed`, `verified`, `outcome observed`, and
`blocked`. Allowed verdicts are `passed`, `failed`, `blocked`, and `unknown`.
Choose one value. Keep explanations in the other fields, rather than changing
a verdict to a new word such as `passed-ish`.

The date, source, and artifact version are supplied text. The checker verifies
presence and structure; it does not authenticate them or compare snapshot
content hashes. Preserve history, identify the exact version checked, and
make a new record when the relevant state changes.

## Recording "no change to the outcome"

A cycle can end with the outcome unchanged. Record it as a result, not a gap:
state `outcome observed`, verdict `failed` (the acceptance check did not show
the intended result) or `unknown` (the sample cannot tell), and write the
before and after values even when they are equal, for example `replies 0 → 0`.
Say what did change (for example, messages sent 0 → 2) separately from the
outcome, and do not present the effort as progress toward the outcome. See
the [outreach example](../example/outreach-stages/TRACKER.md) (invented data).

## Completeness and success are separate

A complete record can describe an unsuccessful attempt. Record a failed,
blocked, or unknown result with the actual observation and remaining
uncertainty. Do not invent a passing outcome to make the record complete.

The JSON keeps the established `record_complete`, `check_performed`, and
`outcome_supported_as_recorded` fields. These describe what the **record says**.
`evidence_verification: not_performed` makes the boundary explicit. A reported
verified state or passed verdict is still something to check against its
primary source.

`--strict` also enforces row validation and any requested revenue-stage caps.
`--diff` also compares the last two snapshots. Combining those options does
not bypass their checks. Unknown grades remain unknown and warn under strict
validation; record completeness does not automatically assess them.

| Exit | Meaning |
| --- | --- |
| 0 | The requested record/row checks passed; this is not proof of outcome success. |
| 1 | The cycle is incomplete, or strict row validation reported warnings. |
| 2 | Usage, file, or tracker-format error. |

Ordinary row warnings are nonfatal without `--strict`. Cycle incompleteness
returns 1 whenever `--check-cycle` is requested. Inspect both the reported
verdict and the actual acceptance-check receipt before relying on a result.

## Examples

The source repository includes a
[public engineering case](https://github.com/IgorGanapolsky/aplus-loop/tree/main/example/strict-fix)
with its tracker, an intentionally invalid fixture, pinned historical source,
and a local reproduction script. The default demo and synthetic-cycle example
are explicitly fictional teaching data.

For an installed project, first validate the bundled demo:

```sh
python3 tools/aplus-loop/battery.py tools/aplus-loop/DEMO.md --strict
```

Then fill your own `TRACKER.md`. The blank template intentionally fails
completeness checks.
