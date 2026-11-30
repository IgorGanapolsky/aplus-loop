# Two reproducible lessons from A+ Loop v0.3.0

These two three-card carousels follow the introductory launch artwork. They
describe separate lessons from the published release, supported by local
observations in `observations.json`. Publish each series in numeric order.

The JPEGs are 1080 × 1920 RGB images. `render.py` contains the editable artwork
and checks its displayed values against the observation file. It requires
Pillow and DejaVu fonts only to regenerate the artwork; the A+ Loop runtime
still uses the Python standard library.

## 1. Exercise every relevant path

Files: `strict-01-hidden-bug.jpg`, `strict-02-observed-exits.jpg`, and
`strict-03-reproduce.jpg`.

Accessible description: a real checker regression allowed a synthetic invalid
tracker through strict diff mode while rejecting it in summary mode. In the
observed pre-fix version, the checker exits were summary 1 and diff 0. In
v0.3.0, both exits were 1, correctly rejecting the same invalid fixture.
The final card invites readers to run the included regression locally.

Suggested caption:

> A+ Loop v0.3.0 includes a runnable regression: the old checker rejected an invalid tracker in summary mode but accepted it in strict diff mode. Run both versions against the same synthetic fixture. I maintain the project: https://github.com/IgorGanapolsky/aplus-loop

From a separate v0.3.0 checkout:

```sh
python3 example/strict-fix/reproduce.py \
  --battery example/strict-fix/baseline/battery_before_fix.py \
  --expect bug
python3 example/strict-fix/reproduce.py
```

Both reproduction commands exited 0 when run for this artwork: each observed
the behavior it was instructed to expect. Those wrapper exits are different
from the underlying checker exits shown in the graphic. Exit 1 is the correct
checker result on this intentionally invalid fixture.

Sources: [case](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/example/strict-fix/CASE.md),
[reproduction script](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/example/strict-fix/reproduce.py),
and [fixture](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/example/strict-fix/VIOLATING.md).

## 2. Preserve the failed check

Files: `receipt-01-keep-failure.jpg`, `receipt-02-read-result.jpg`, and
`receipt-03-record-truth.jpg`.

Accessible description: a deliberately unsuccessful command exited 1 and
still produced a completed local observation. The actual receipt fields were
`state: completed`, `command_returncode: 1`, and `recorder_exit_code: 1`.
Keep the receipt, choose an honest verdict, and name the next step. An exit
code does not establish a business outcome.

Suggested caption:

> A check can fail and still leave a useful record. A+ Loop v0.3.0 saves the actual exit code, output and timing. Keep failed, blocked and unknown outcomes visible. I maintain the project: https://github.com/IgorGanapolsky/aplus-loop

From a separate v0.3.0 checkout, choose a new output filename:

```sh
python3 scripts/capture_check.py \
  --output .aplus/evidence/intentional-failure.json \
  --artifact example/DEMO.md \
  -- python3 -c "import sys; print('Deliberate failing check'); sys.exit(1)"
```

The recorder exited 1 and saved the receipt, as intended for this deliberately
failing example. The recorder refuses to overwrite an existing receipt.

Sources: [recorder guide](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/docs/CHECK_RECEIPTS.md),
[implementation](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/scripts/capture_check.py),
and [cycle-record contract](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/docs/CYCLE_RECORD.md).

## Observation scope

The inputs were verified against their public v0.3.0 Git blob hashes before
running in a temporary local directory. `observations.json` records the time,
source hashes, reproduction output, and a selected receipt excerpt. It omits
local absolute paths from the full receipt. This is a local demonstration,
not a customer result, an adoption measurement, a revenue claim, or an
authenticated external outcome. The artwork is an infographic based on that
run, not a screenshot of a user account.
