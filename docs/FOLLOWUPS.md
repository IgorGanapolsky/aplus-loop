# Follow-ups for leads that went quiet

`scripts/followup.py` turns the outreach tracker from a record into an action.
Each cycle it finds every lead whose stage has not changed for 3 or more days,
drafts one follow-up, and puts it in a queue for the owner to approve. It never
sends anything: the script has no network code, and an approved draft is still
sent by the owner.

## The leads file

A CSV with one row per named lead. Update a row when the lead moves.

| Column | Required | Meaning |
| --- | --- | --- |
| `name` | yes | The person, as you would greet them |
| `stage` | yes | `prospect`, `drafted`, `approved`, `sent`, `reply`, `call`, `paid`, or `lost` / `declined` / `done` |
| `stage_date` | yes | `YYYY-MM-DD`, the day the lead reached this stage |
| `channel`, `contact` | no | Where the message goes (email address, LinkedIn, Bluesky) |
| `context` | no | What your last message was about, used in the draft |
| `followups_sent` | no | Follow-ups already sent at this stage (default 0) |
| `last_followup` | no | `YYYY-MM-DD`, the day the last follow-up went out. The lead goes quiet from the later of this and `stage_date` |

A row with a bad date, an unknown stage or a missing name is an error (exit 1),
never a silent skip. The good rows are still scanned.

## One cycle

```sh
python3 scripts/followup.py scan leads.csv              # queue drafts for stale leads
python3 scripts/followup.py list                        # read them
python3 scripts/followup.py decide ID --approve   # ID from list; or --reject
```

- `drafted` and `approved` leads are waiting on the owner, so the queue gets a
  reminder for the owner, not a message to the lead. A reminder does not count
  toward `followups_sent`.
- `sent`, `reply` and `call` leads get a short draft to the lead: a nudge after
  no reply, a call offer after a reply, an order ask after a call.
- A lead is queued once per stage and stage date, so running `scan` every cycle
  does not pile up duplicates. After sending a follow-up, set `last_followup`
  to the send day and add 1 to `followups_sent`. Leave `stage` and `stage_date`
  alone: they change only when the lead does something, so the weekly
  scorecard never counts an old reply again because you nudged it.
- `--max-followups` (default 1) stops drafting messages to a lead once that many
  were sent at the same stage. Record the lead as `lost` or wait for a reply.
- `--days N` changes the 3-day threshold, `--business-days` counts Monday to
  Friday only, `--templates FILE` replaces the draft text per stage (JSON object
  of stage to text; fields: `name`, `first_name`, `days`, `stage_day`,
  `context`, `channel`, `contact`, `via`), `--today` pins the date, and
  `--dry-run` writes nothing.

The queue (default `.aplus/outbox/followups.jsonl`) is append-only: a decision
is a new line, and the drafted entry is never edited. It may hold names and
addresses, so keep it out of version control.

## Limits

- The stage date is only as good as the CSV. The script cannot see the inbox, so
  a reply that was never recorded still looks like silence.
- Calendar days by default; holidays are not skipped.
- The default drafts are plain and short. Edit them before approving, or give
  your own with `--templates`.

New prospects, first messages and the weekly scorecard: [REVENUE_LOOP.md](REVENUE_LOOP.md).

Synthetic example: [example/followups](../example/followups/README.md).
