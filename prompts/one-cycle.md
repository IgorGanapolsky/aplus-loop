# Run one A+ cycle

Copy the prompt below into an agent with access to your project and tracker.
Supply an outcome and action budget first. This is a prompt, not an installed
skill, scheduler, or additional authorization.

```text
Run one A+ Loop improvement cycle for the outcome I have specified.

Read the current tracker, applicable project instructions, and current source
of truth. Check for another execution owner before changing shared state.

1. State the outcome, measurement window, current baseline, and evidence.
   Preserve unknowns. Do not invent scores, receipts, usage, or revenue.
2. Consider only active, relevant, actionable rows. Select one gap with a
   plausible connection to the outcome and explain that connection briefly.
3. Define one small change and one observable acceptance check before acting.
   Optional, and only for a local, reversible file or code target: first
   capture the check passing on the unbroken target. If it fails there, stop:
   no red control. Then show the check can fail by breaking that target in
   your working copy, running the check with `scripts/capture_check.py
   --expect-failure` (installed: `tools/aplus-loop/capture_check.py`), and
   restoring it. Record both receipts on the Red control line. Never break
   deployed, shared, or live state.
   If the change is a rule, filter, gate, or classifier, also name at least
   two near misses it must leave alone (inputs that look like the target but
   are normal work) and include them in the check. Record them on the Trap
   control line. A rule tested only on what it should catch can drift into
   blocking everyday work unnoticed.
   Stay within my existing action authority and budget. Stop at the stated
   time/iteration limit; if none exists, do at most one change and one check,
   with a 25-minute work limit. Do not start a background continuation loop.
4. Execute the authorized change. Respect existing publication, spend,
   disclosure, deployment, and messaging limits. If blocked, finish independent
   permitted work and name the exact unresolved dependency.
5. Verify the exact changed artifact. Record the command or provider readback,
   result, version, date, and remaining uncertainty. A tool acknowledgement
   proves only what it acknowledges. Report the result measured for the exact
   changed artifact, every other measurement you took, and what you never
   verified.
6. Append the outcome. Separate prepared, executed, verified, and business
   outcomes. Keep score points separate from measured percent improvements.
7. Complete the latest Selected improvement and Outcome log sections. Follow
   the installed CYCLE_RECORD.md contract (docs/CYCLE_RECORD.md in the source
   checkout). Run the checker with --check-cycle when available. Explain
   warnings and the reported verdict separately; record completeness is not
   proof that a source or business claim is true.

Report: selected gap; change; evidence; observed result; unresolved dependency
or next decision. Stop after this cycle. Do not claim continuous monitoring.
```

