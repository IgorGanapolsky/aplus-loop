# Revenue loop: prospects, follow-ups and a weekly scorecard

Tracking alone does not sell anything. This loop adds three things on top of
the outreach tracker: a steady supply of named prospects, a draft for every
next step, and a weekly number that counts money and replies, not effort.
Nothing in it sends a message. Every draft waits for the owner's approval.

## The leads file

The same CSV as [FOLLOWUPS.md](FOLLOWUPS.md), with three optional columns:

| Column | Meaning |
| --- | --- |
| `source` | Public URL where the person described the problem |
| `added` | `YYYY-MM-DD` the prospect was added; the scorecard counts new prospects by it |
| `first_message` | The first message to a `prospect`; queued for approval on the next scan |

A new lead starts at stage `prospect`. It is queued on the first scan: with a
`first_message` the queue holds that message, without one it holds a reminder
to write it. After sending, set the stage to `sent` and clear `first_message`.

## The weekly scorecard

```sh
python3 scripts/scorecard.py leads.csv --evidence-log .aplus/evidence/metrics.jsonl
```

The first line is the week in one sentence, for example
`Week ending 2026-12-01: 0 paid orders ($0.00), 0 replies from named leads. Nothing moved.`

The score is out of 100 and counts outcomes first:

| Points | For |
| --- | --- |
| 50 | at least one paid order this week (Stripe reading from `collect.py stripe --days 7`; the leads CSV if there is none) |
| 15 | at least one reply from a named lead |
| 10 | at least one call or trial |
| 10 | new prospects quota met (`--prospect-quota`, default 10) |
| 10 | sends quota met: leads moved to `sent` this week plus follow-ups with `last_followup` this week (`--send-quota`, default 5) |
| 5 | no draft waiting for approval longer than 2 days |

Perfect activity with no reply scores 25. Only buyers move it past that.

The funnel line shows where people stop. When Stripe shows checkouts opened but
none with an email typed, the scorecard says to test the page before the
checkout rather than the checkout form.

## One cycle a week

The [weekly revenue cycle prompt](../prompts/weekly-revenue-cycle.md) is the
prompt to run once a week: measure, clear waiting drafts, add sourced
prospects, write first messages into the queue, propose one checkout
experiment, report with VERIFIED / REPORTED / EXPECTED labels.

## Limits

- The leads CSV keeps only each lead's current stage and date, so a lead that
  went from sent to reply in the same week counts as a reply, not a send.
- Paid orders from Stripe are counted for the whole account, not by lead.
- The scorecard reads files only. Run `collect.py stripe --days 7` first, or
  paid orders show as unknown.

Synthetic example: [example/revenue-week](../example/revenue-week/leads.csv).
