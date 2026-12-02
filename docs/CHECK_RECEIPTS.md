# Capture an actual check

`capture_check.py` runs one command you explicitly supply and writes a local
JSON receipt. It saves stdout, stderr, the command's exit code, UTC timing,
and SHA-256 hashes of the files you name before and after the run. It requires
Python 3.8+ and no third-party package.

From the source checkout, capture a check of the synthetic demo:

```sh
python3 scripts/capture_check.py \
  --output .aplus/evidence/demo-check.json \
  --artifact example/DEMO.md --artifact scripts/battery.py \
  -- python3 scripts/battery.py example/DEMO.md --strict
```

The installed copy of this guide uses the installed paths. For a real cycle,
replace the demo command with your project's acceptance check, name the
relevant source and test files with repeated `--artifact` flags, and save a
new receipt for each run. Run the baseline **before** making the change.
Use the same check afterward, then refer to both receipts in `TRACKER.md`.

## Read the receipt

- `argv` and `cwd` identify what was invoked and where. Arguments are passed
  directly with `shell=False`; shell syntax is not interpreted by this helper.
- `command_returncode` is the real process result. `state: completed` means
  observation finished; a completed command can have a failing exit code.
- `stdout` and `stderr` retain the first 64 KiB of each stream. Excess output
  is drained, counted, and hashed; `truncated` and `complete` distinguish a
  shortened display from incomplete capture. Invalid UTF-8 bytes are replaced
  in the displayed text; the hash covers the observed raw bytes.
- Each artifact has `before`, `after`, and `changed`. A changed file is visible
  in the receipt; the hashes cannot establish which intermediate bytes a
  command read. Include every relevant input rather than hashing one file and
  implying the whole project was checked.
- `recorder_exit_code` distinguishes a recorder failure from the command's
  result. Missing post-run artifacts or incomplete stream capture are errors.

| Recorder exit | Meaning |
| --- | --- |
| Command exit | The command completed and its observation was saved; nonzero failures remain failures. On POSIX, signal termination maps to `128 + signal`. |
| 2 | Invalid arguments, unreadable initial artifact, or an existing/unwritable output path; the command did not run. A command may itself also return 2. |
| 124 | Timeout, including a child keeping an output pipe open. |
| 125 | Launch, capture, or receipt-writing error. Check the receipt and error before retrying; the command may already have run. |
| 130 | Interrupted by the operator. |

Reserved codes can also be returned by a command. Inspect `state`,
`command_returncode`, and `errors` to distinguish their meaning. The default
timeout is 60 seconds; use `--timeout` for a positive limit up to 3,600 seconds.
Process cleanup can add up to four seconds; process creation, file hashing,
and receipt I/O can add time outside the command deadline. Input is
noninteractive. The helper never retries and refuses to overwrite an existing
receipt. If the command removes or replaces the reserved receipt path, the
recorder reports an error and preserves the replacement rather than claiming
that a receipt was saved or rerunning the command.
An abrupt stop may leave a `prepared` or partial receipt. That does not prove
the command never ran; inspect the project state before deciding to retry.

## Prove the check can fail (red control)

A check that has never been seen failing proves little: it may not look at
the part you changed. Before trusting a passing acceptance check, break the
thing it is meant to catch, on purpose, and run the same check with
`--expect-failure`. A red control means something only after the same check
has passed on the unbroken artifact: if that check already fails, a failing
red control shows nothing, so stop and fix the check or the artifact first.

```sh
# Only on a local, reversible copy; never break deployed or shared state.
# 0. Capture the same check passing on the unbroken artifact (exit 0).
# 1. Break the behavior the check covers (for example, revert the fix or
#    change one line), then:
python3 scripts/capture_check.py --expect-failure \
  --output .aplus/evidence/red-control.json \
  --artifact path/to/changed_file.py \
  -- python3 -m unittest tests.test_changed_file
# 2. Undo the break, then capture the real acceptance check as usual.
```

| Recorder exit with `--expect-failure` | Meaning |
| --- | --- |
| 0 | The command completed and failed, as expected. `expectation_met: true`. |
| 1 | The command passed on the broken artifact: the check cannot see this break. `expectation_met: false`. Fix the check before trusting it. |
| 2 | Invalid arguments or unreadable artifact: the command did not run and no receipt is written. |
| 124, 125, 130, or 128 + signal | Timeout, launch or capture error, interruption, or death by a signal (for example an out-of-memory kill). None of these shows the check saw the break, so `expectation_met` stays `null`. A 125 receipt may be only `prepared`. |

Read the output to confirm the check failed **for the broken part**, not for
an unrelated reason such as a missing dependency. Compare the artifact hashes
with the passing receipt: if they match, nothing was broken. Restore the
artifact afterward; the helper never edits or restores files for you.

A red control checks the checker. It is not a grade, and it never makes a
claim VERIFIED on its own: `claim_gate.py` refuses any receipt that carries
an `expectation`, whatever its exit code. Record its receipt on the `Red control` line of the selected
improvement.

## Prove the change does not over-fire (trap control)

A red control shows a check catches what it should. When the change is a
rule, filter, gate, or classifier, the opposite failure matters as much: it
fires on inputs it should leave alone. Before trusting the change, list at
least two near misses (inputs that look like the target but are normal work)
and make the acceptance check assert they are unchanged. Record them on the
`Trap control` line of the selected improvement.

The idea comes from Gao and Bi, "What Is a Theory Worth to an LLM Solver?"
(arXiv 2611.34751, 2026). They hold out about 20% of test problems as traps
where a stated rule does not apply, and they measure how often a solver
misapplies it even when the rule itself is correct. The same paper renames symbols and stories to check
that a gain survives a change of surface form. For a rule that blocks a
target, the matching check is to spell the target several ways (a full path,
a shortcut, a pattern, a relative name) and confirm each gets the same
verdict.

A trap control is part of the acceptance check, not a separate grade. A
passing trap set says the listed near misses are unaffected, nothing about
ones nobody listed.

## Scope and local data

This helper **executes your command with your normal permissions**. The
command may change files, access the network, or call a model if you tell it
to. The helper is not a sandbox or a scheduler. On timeout or interruption,
it kills the launched process group on POSIX; on other systems it can kill
only the direct child. Detached processes are outside that cleanup guarantee.

Receipts remain local. They can contain private command arguments, paths, and
output; no environment-variable dump is collected. This source repo ignores
`.aplus/evidence/`. In an installed project, choose an already ignored output
directory or add that path to the project's ignore rules before committing.
Inspect and sanitize any copy you decide to publish.

A receipt can be edited, and an exit code alone does not establish that a test
is meaningful. Inspect the check and its observations. The helper assigns no
grade or business-outcome verdict. The separate `battery.py --check-cycle`
still validates only the [supplied Markdown record](CYCLE_RECORD.md); it does
not execute commands from that record or authenticate these receipts.
