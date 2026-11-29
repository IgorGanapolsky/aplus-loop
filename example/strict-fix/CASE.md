# A real defect, a reproducible check

**Claim:** strict snapshot comparisons enforce the same supplied revenue-stage
rules as strict summaries.

On 2026-11-29, a review found that the comparison path silently ignored
`--strict` and `--revenue-stage`. With a distribution grade above the rubric's
zero-stage cap, the summary rejected the input while the comparison reported
success. The fix made comparisons validate the latest snapshot and added
regression tests.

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

The checker as it was before the fix is vendored in this repository at
[baseline/battery_before_fix.py](baseline/battery_before_fix.py). It needs no
network, tag, commit or download. Inspect it before running it.

```sh
python3 example/strict-fix/reproduce.py \
  --battery example/strict-fix/baseline/battery_before_fix.py --expect bug
```

Expected checker exits: `summary=1, diff=0`. The script succeeds only when it
observes the historical mismatch. Running the same checker without
`--expect bug` must fail (exit 1), because the old checker does not reject the
violation in diff mode.

The [existing tracker record](TRACKER.md) keeps the intended outcome, baseline,
change, check, result, and uncertainty together. Validate its completeness with
`python3 scripts/battery.py example/strict-fix/TRACKER.md --check-cycle`.
Completeness describes the supplied record; it does not authenticate its claims.

## Receipts and limits

| Evidence | Reference | What it establishes |
| --- | --- | --- |
| Reproduction input | [VIOLATING.md](VIOLATING.md) | Synthetic input above an explicit rubric cap. |
| Pre-fix checker | [baseline/battery_before_fix.py](baseline/battery_before_fix.py) | The checker before the fix, vendored (byte-identical to the original except the final newline). |
| Current checker | [scripts/battery.py](../../scripts/battery.py) | The checker with the fix and its regression tests in `tests/`. |
| Current check | `python3 example/strict-fix/reproduce.py` | Whether your local checker rejects this regression fixture now. |

The public commit history for this case was not carried over when the
repository was recreated, so there is no link to the original patch or CI run.
The vendored files above are what you can run and read.

This is a reproducible engineering result. It does not establish revenue,
customer retention, market position, or the effectiveness of every A+ Loop
workflow. The supplied grade is test input, not a measured business score.
