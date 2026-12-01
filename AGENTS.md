# aplus-loop agent rules

## Design workflow (Elephant-Goldfish)

Design before code with Google's Elephant-Goldfish Model. Follow the [`egm-run` skill](.claude/skills/egm-run/SKILL.md); it holds the rules (which track, how to review, the PR line). The plugin `egm@egm` is enabled and pinned in `.claude/settings.json`.

EGM artifact directory: docs/designs

In short: a new feature, a schema/API/money/privacy/security change, or 400+ lines of code gets a spec in `docs/designs/<YYYY-MM-DD-slug>/`, reviewed by fresh-context Goldfish subagents before any code. The PR then says `Design: docs/designs/<slug>/` or `EGM: skip - <category>: <reason>`, and the `EGM design gate / gate` check enforces it. Never merge over a red EGM check.
