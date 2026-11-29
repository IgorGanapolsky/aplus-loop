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

## Change the project page

The runtime stays dependency-free. Browser checks use a separate development
dependency and exercise the checked-out page with Chromium and WebKit:

```sh
python3 -m pip install -r tests/browser/requirements.txt
python3 -m playwright install --with-deps chromium webkit
python3 tests/browser/check_site.py
```

The check covers widths of 320, 390, 768, 961, and 1440 CSS pixels in light and dark
themes, including the narrowest two-column layout. It checks overflow, the primary action, touch target sizes, repository
file links, and expected output against the actual reproduction script.
Commands may scroll inside their focusable code blocks; the page should not
scroll sideways. Page loads use only the local checkout.

Review the screenshots in `site-test-results/` as well as the assertions.
CI saves these and the measured browser versions and dimensions in the
`site-browser-results` artifact for 14 days. This is browser emulation, not
testing on physical phones or a complete accessibility audit.

## Share an example

Use `example/<project>/TRACKER.md` for contributed examples. Label synthetic
data explicitly. For a real example, state the observation window, criteria,
what you can substantiate, and what remains uncertain. Share only records you
have permission to publish; redact confidential and personal information.

A useful example contains a baseline, decision, action, check, observed outcome,
and next decision. Honest limitations help readers understand what the example
proves. Stars, a scheduled job, and a drafted post are not outcome receipts.

