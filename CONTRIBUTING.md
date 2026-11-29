# Contributing

Help the next user complete one useful cycle. Reproducible failures, clearer
examples, and reports from actual use are welcome.

## Report a problem

Include the command, Python version, minimal sanitized tracker, actual result,
and expected result. Distinguish a validation bug from disagreement with the
rubric. Never include credentials, private receipts, customer information, or
internal document links in a public issue.

## Change the tool

Keep the CLI compatible with Python 3.8+ and the standard library. Add a focused
regression case for a behavioral fix and run:

```sh
python3 -m unittest discover -s tests -v
python3 scripts/battery.py example/DEMO.md --strict
```

Do not equate parsing an evidence field with authenticating its contents. Keep
exit codes, JSON output, and documented examples consistent.

## Share an example

Use `example/<project>/TRACKER.md` for contributed examples. Label synthetic
data explicitly. For a real example, state the observation window, criteria,
what you can substantiate, and what remains uncertain. Share only records you
have permission to publish; redact confidential and personal information.

A useful example contains a baseline, decision, action, check, observed outcome,
and next decision. Honest limitations help readers understand what the example
proves. Stars, a scheduled job, and a drafted post are not outcome receipts.

