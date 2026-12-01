# Starter tracker: outreach to paid order — SYNTHETIC ROWS

Delete rows that don't apply; replace every evidence line with your own
source and date. These example grades are fictional starting points.

Outcome: paid orders from named buyers, not messages drafted.
Window: weekly. Revenue stage: fetch it from Stripe with
`python3 scripts/collect.py stripe`, then run the checker with
`--evidence-log .aplus/evidence/metrics.jsonl --revenue-from-log` instead of
typing a stage. The same run records Checkout Sessions started, with an email
entered, and paid, for rows 6 and 7.

One row per funnel stage, in order. The first stage with a low grade is
usually the gap: a week spent polishing drafts while row 2 sits at zero is
activity, not progress. Count each stage from its own record (the CRM or
sheet, the sent folder, the inbox, the calendar, the payment provider), never
from the row above it.

Keep one row per named lead in a leads CSV and run
`python3 scripts/followup.py scan leads.csv` each cycle: every lead stuck at a
stage for 3 days gets a drafted follow-up queued for your approval. Nothing is
sent until you send it ([guide](../docs/FOLLOWUPS.md)).

| # | Item | Grade | Evidence (source + date + observation) | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Outreach: named buyers with a reason to buy now | 30 | Example: 12 named people in the lead sheet, 5 with a dated trigger (new hire, public complaint) | Add a trigger for each of the other 7 or drop them | distribution | active |
| 2 | Outreach: messages approved for sending | 10 | Example: 5 drafts written, 0 approved by the owner as of the window end | Get a yes or a no on each draft this week | distribution | active |
| 3 | Outreach: messages actually sent | 5 | Example: sent folder shows 0 sends to the named buyers in the window | Send the approved drafts; count from the sent folder | distribution | active |
| 4 | Outreach: replies from a named buyer | 5 | Example: inbox shows 0 replies; nothing was sent | Re-measure 5 business days after the first send | distribution | active |
| 5 | Outreach: calls or trials booked | 5 | Example: calendar shows 0 booked calls from outreach | Offer one specific time in each follow-up | distribution | active |
| 6 | Monetization: paid orders from outreach | 5 | Example: Stripe reading shows 0 succeeded charges in the window (fetched with collect.py stripe) | Ask every booked buyer for the order on the call | monetization | active |
| 7 | Monetization: checkouts that reach payment | 10 | Example: Stripe reading shows 18 checkouts started, 0 with an email entered | Find where buyers stop: price, form or trust | monetization | active |
| 8 | Operator: funnel counts match their records | 40 | Example: last week's update said "sent" for drafts that were only approved; corrected | Count each stage from its own record before reporting | operator | active |
