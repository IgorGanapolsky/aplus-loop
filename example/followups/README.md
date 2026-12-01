# Follow-up queue example, SYNTHETIC DATA

Every name, address and date in `leads.csv` is invented. Run from the repo root:

```sh
python3 scripts/followup.py --queue .aplus/outbox/example.jsonl scan example/followups/leads.csv --today 2026-12-01 --dry-run
```

On 2026-12-01 with the default 3 days, four drafts are queued: Ana (sent 11
days ago), Cara (approved 6 days ago but never sent, so the draft is a reminder
for the owner, not a message to Cara), Eli (replied 7 days ago) and Fay (call 8
days ago). Ben already had his one follow-up, so he is at the limit. Dev's draft
and Gus's send are 2 days old, still fresh. Hal paid and is never followed up.
Nothing is sent: each draft waits as `pending_approval` until
`followup.py decide ID --approve` or `--reject`.
