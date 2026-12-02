# Run one weekly revenue cycle

Copy the prompt below into an agent that can read your project, browse the
public web and run the A+ Loop tools. It drafts and queues; it never sends.
This is a prompt, not a scheduler or extra authorization.

```text
Run this week's revenue cycle. Never send, post or buy anything. Every message
goes into the approval queue for me.

1. Measure. Run `collect.py stripe --days 7` (saved, not --dry-run) and
   `scorecard.py leads.csv`. Copy the headline line into your report first.
2. Clear what is waiting. Run `followup.py scan leads.csv`, then `followup.py
   list`. Tell me how many drafts are waiting and how old the oldest is.
3. Find new prospects until the weekly quota is met (default 10). Each one must
   be a named person, not a company inbox, who in the last 90 days said in
   public that they have the problem the offer solves. Record: name, the public
   contact route they published themselves (no guessed or bought addresses),
   the source URL, today as `added` and `stage_date`, `prospect` as the stage,
   and one line of `context` naming what they said. Skip anyone you cannot
   source. Fewer real prospects beat padded ones; report the shortfall.
4. Write a first message for each new prospect in the `first_message` column:
   under 90 words, mention what they said, one offer, one question. No claims
   about customers, results or numbers we cannot link to. Then run
   `followup.py scan` again so each message is queued for approval.
5. Pick one checkout experiment. First ask what would have to be true for
   ten paid orders this week; use that oversized goal only to widen the
   search for the bottleneck, never as a forecast, score or claim. Then read
   the funnel from the scorecard (opened, email typed, paid). Name the one
   step where most people stop, propose one change to the page before it
   (copy, price, proof, or the call to action), the number it should move and
   the date you will re-check. Propose it; do not ship it unless I already
   approved site changes of that kind.
6. Report: the headline, the score, drafts waiting, prospects added (with
   source links), the experiment, and anything that blocked you. Label each
   claim VERIFIED (you checked it now), REPORTED (someone said it) or EXPECTED.
```
