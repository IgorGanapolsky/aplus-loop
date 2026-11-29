# A real defect, a reproducible check

**Claim:** strict snapshot comparisons enforce the same supplied revenue-stage
rules as strict summaries.

On 2026-11-29, a public review found that the comparison path silently ignored
`--strict` and `--revenue-stage`. With a distribution grade above the rubric's
zero-stage cap, the summary rejected the input while the comparison reported
success. [PR #2](https://github.com/IgorGanapolsky/aplus-loop/pull/2) fixed the
bypass and added five regression tests.

## Check it now

From the repository root, with Python 3.8+:

```sh
python3 example/strict-fix/reproduce.py
```

Expected output:

```text
Observed checker exits: summary=1, diff=1
PASS: strict summary and strict diff both rejected the supplied cap violation
Scope: this local CLI behavior only; no external evidence or business outcome was checked.
```

The fixture [VIOLATING.md](VIOLATING.md) is intentionally invalid. Each checker
invocation must exit **1**, and the reproduction script exits **0** only when
the expected rejection is observed. A normal well-formed tracker should not
be replaced with this fixture.

## Reproduce the historical failure

The historical source is a public commit from this repository. Inspect it
before running it. This command uses a temporary file and leaves the checkout
unchanged; it requires that commit to be available in your Git clone.

```sh
(
  before=$(mktemp) || exit
  trap 'rm -f "$before"' EXIT
  git show af6071f8800a425cc5f119e6aad2be7f6f50e556:scripts/battery.py > "$before" &&
  python3 example/strict-fix/reproduce.py --battery "$before" --expect bug
)
```

Expected checker exits: `summary=1, diff=0`. The script succeeds only when it
observes the historical mismatch. The source version is pinned; it does not
use a moving branch or download code during the check.

The [existing tracker record](TRACKER.md) keeps the intended outcome, baseline,
change, check, result, and uncertainty together. Validate its completeness with
`python3 scripts/battery.py example/strict-fix/TRACKER.md --check-cycle`.
Completeness describes the supplied record; it does not authenticate its claims.

## Receipts and limits

| Evidence | Reference | What it establishes |
| --- | --- | --- |
| Reproduction input | [VIOLATING.md](VIOLATING.md) | Synthetic input above an explicit rubric cap. |
| Baseline source | [af6071f](https://github.com/IgorGanapolsky/aplus-loop/blob/af6071f8800a425cc5f119e6aad2be7f6f50e556/scripts/battery.py) | The public implementation before the fix. |
| Patch and regression tests | [PR #2](https://github.com/IgorGanapolsky/aplus-loop/pull/2) | The validation change and five focused regression cases. |
| Fixed public source | [ca9fef0](https://github.com/IgorGanapolsky/aplus-loop/commit/ca9fef0e83ee7ae1cf9a497d326312d9d0909368) | The merged fix. |
| Historical CI | [Run 46298661001](https://github.com/IgorGanapolsky/aplus-loop/actions/runs/46298661001) | Passing CI on the subsequent public main commit a6e772d. |
| Current check | `python3 example/strict-fix/reproduce.py` | Whether your local checker rejects this regression fixture now. |

This is a reproducible engineering result. It does not establish revenue,
customer retention, market position, or the effectiveness of every A+ Loop
workflow. The supplied grade is test input, not a measured business score.
