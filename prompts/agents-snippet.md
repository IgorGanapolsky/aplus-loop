# Snippet: evidence discipline for AGENTS.md / CLAUDE.md

Add this to your existing project instructions. Install the local tools with
`scripts/install.py` first; this snippet alone does not install dependencies.

---

## Progress claims (A+ Loop)

- Treat `TRACKER.md` as an index of claims and evidence. The relevant test
  artifact or external system is authoritative for the underlying fact.
- For a status or verification question, inspect the relevant claim and source
  read-only. Do not start a full review or make changes as a side effect.
- Support a result with its primary source, observation time, exact artifact,
  and what the observation establishes. Label evidence reported, observed, or
  reproduced. Preserve unknowns.
- Separate scheduled, executed, merged, deployed, and customer-outcome states.
  Record the state actually observed. Money claims need payment-provider records.
- For an authorized improvement, make one bounded change, run its acceptance
  check, and append the result. Preserve previous tracker snapshots.
- Complete the latest Selected improvement and Outcome log sections using
  `tools/aplus-loop/CYCLE_RECORD.md`, then check the record with
  `python3 tools/aplus-loop/battery.py TRACKER.md --check-cycle --json`.
- Use strict table validation for a weekly re-grade. Explain warnings.
  Structural completeness does not authenticate evidence or prove an outcome.

Inside the A+ Loop source checkout, substitute `scripts/battery.py` for
`tools/aplus-loop/battery.py` and `docs/CYCLE_RECORD.md` for the installed contract.
