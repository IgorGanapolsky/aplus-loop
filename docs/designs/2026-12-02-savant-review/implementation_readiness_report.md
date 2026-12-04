# Stage 9: Implementation readiness

Target: design_draft.md revision 5, Detailed Implementation Plan and appendices. Reviewers: egm-implementation-readiness and egm-codebase-details (implementation-readiness-standard), egm-style. Fresh-context subagents, single pass.

## Implementation readiness: 3 Blocker, 8 Major, 7 Nit

- **B1. SYSTEM_PROMPT text missing.** It sets citation rate and recall, which decide the gate.
- **B2. User-message format unspecified** (header syntax, numbering, separators, whether headers count in the estimate).
- **B3. FINDINGS_SCHEMA is pseudo-notation**: needs enums, the json_schema name, span descriptions, and a rule for more than 25 findings (maxItems unsupported).
- Major: no backoff durations (no Retry-After; limits reset each minute); no report/issue templates (status lines, measurements, finding layout, quote fencing, withheld list, cut point, neutralized fields, failure comment, failed with no issue); glob semantics and case undefined, no CORE_DEFAULT constant; drop reasons not enumerated; eval candidate counting ambiguous (`===`, `<<=`, comments, extensions); CI step job and command missing, should check this repo's real data files are dropped; workflow skipped-run handling, exact commands, dispatch input, action versions; starter pin placeholders and exact curl/sha256sum; test plan gaps; SourceFile.text raw vs numbered; test import style.
- Nits: API_URL value; max_tokens not max_completion_tokens; ApiError reason format; metric types and nulls; exact README line; dayglass flags and workflow paths; http_post exception mapping.

## Codebase details (lines 495-745): 0 Blocker, 7 Major, 7 Nit

Verified: `Api` at egm_design_gate.py:215-234 with `from __future__ import annotations`, stdlib only; CI runs 3.8, 3.10, 3.12; starters/ exists; usage fields and 503/529 meanings match reference/.

- Major: `ConnectionRefused`/`ReadTimeout` are not stdlib (define them; map HTTPError, URLError(ConnectionRefusedError), socket.timeout, other URLError); `parse_findings` misses refusal and null content, and strict schemas cannot enforce 25 items (enforce in code); Appendix B is a sketch, not a JSON Schema; CI step location and exact assertion missing (`.env` suffix misses `.env.local`); `list_tracked` behavior on a non-git root undefined; test plan misses decided behaviors (402, context_length_exceeded, refused retry, refusal/null, >25 findings, budget/too-large, each secret pattern, DENY_DIRS, 60,000-char cut, issue HTTPError keeps exit 0, counter reset, dry-run without key); files not all marked Create/Modify.
- Nits: Api env names and comment endpoint; "3.8 and 3.12" should include 3.10; "code files" in Appendix C undefined; missing usage details treated as 0; Selection lacks est_input_tokens and redactions totals; README location; inline the curl + sha256sum commands.

## Style (lines 495-745): 0 Blocker, 11 Major, 8 Nit

- Major: "room" undefined (define as max_input_tokens minus core tokens); "±3 window" undefined; 8-character minimum has no constant (add MIN_QUOTE_CHARS); parse_findings sentence ambiguous (two OutputError reasons); "comments once at 3 failures" (consecutive, resets on ok); "close to the deadline" needs a threshold (latency > 0.8 x deadline); "blocks recordings and data" overclaims (name the lists); "about 170K tokens" needs a source; "stricter" and "follows it" vague; "owner gets a write-up" (who, what, where); "prints a note" (exact line).
- Nits: "unset or empty"; clamp wording; heading "Why it is not redundant" -> "Purpose"; marker wording; redaction sentence; and/or match whole words; define "Elephant"; say the Api copy is intentional and how drift is handled.

## Elephant resolution (revision 6)

All three blockers fixed: Appendix E (literal system prompt and message format), Appendix B (literal JSON Schema with name `savant_findings`, truncation to 25 by severity with `truncated: true`). Majors fixed: backoff durations, Appendix G templates, glob and case rules with `CORE_DEFAULT`, Appendix F drop reasons, Appendix C regexes and comment skipping with `EVAL_EXTS`, exact CI step in job `test` checking this repo's data files, workflow YAML with skipped-run guards and pinned action versions, starter placeholders and curl/sha256sum lines, the missing tests, custom exceptions and their mapping, parse reasons (`length`, `refusal`, `empty`, `invalid-json`), Create/Modify table. Style items fixed (room, WINDOW, MIN_QUOTE_CHARS, consecutive failures, 0.8 deadline threshold, named deny lists, token-estimate source, write-up location, exact notice lines). Nits fixed except: operators inside string literals still count as eval candidates (accepted, stated in Appendix C).

## Re-audit (revision 6, implementation readiness, fresh context)

Open blockers: 0. 5 Major, 5 Nit:
- Test loader must register the module in `sys.modules` (dataclass with postponed annotations); failed-run status line needs marker data and a defined report body; 429 backoff needs a wall clock in `call_api`; verification steps must say which default changes and how a second eval runs before merge; a `.env.local` "denied" test contradicts the drop order (it is `not-source`).
- Nits: `insufficient_credits` spelling; connection-refused exhaustion and fewer-candidates behavior; double escaping of quotes; eval job YAML in full, recall after the cut, plants in the eval report; request headers and the small estimate overrun.

All fixed in revision 7 (design.md). The estimate overrun is accepted and stated.
