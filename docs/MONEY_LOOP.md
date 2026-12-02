# The money loop: what 100/100 means

A+ Loop can check claims, but a loop that only checks claims earns nothing.
This page defines when a project's loop is **actually driving revenue**, as ten
checks worth 10 points each. Every check names the evidence that earns it, so
two graders reading the same evidence give the same score.

The short version: **the loop cannot reach 100 by writing code.** Checks 1 to 8
are machinery an agent can build and run. Checks 9 and 10 are paid customers.
Without them the maximum is 80, and RUBRIC.md caps a zero-revenue commercial
project lower still. That is the honest shape of the problem.

## The daily cycle

1. **Collect** real numbers where agents cannot type them
   (`collect.py`: Stripe, App Store, PostHog, GitHub release downloads, Clarity,
   IMAP; `relay` for a tool with no API, labeled as relayed).
2. **Score** the funnel (`funnel.py`): visitors, downloads, checkout started,
   paid. Each later stage is scored as conversion from the one before it.
   Missing or stale numbers are `unknown`, never zero.
3. **Act once** on the bottleneck: the weakest stage with enough people in it
   to judge. The spec's playbook names the move; it rotates daily.
4. **Log** the action with a link, so tomorrow's score can be compared with it.
5. **Change approach** when `funnel.py --history` reports STALLED: the
   bottleneck has not moved for 7 days, so doing more of the same is the wrong move.
   The playbook move is paused (`playbook_action`) and today's action becomes
   a stretch goal: 10x the visitor count, or 10x the stuck conversion rate (at
   most 100%). A modest goal gets met by the first small tweak; a 10x goal
   forces a different approach. The stretch never changes the score, which
   still uses the real targets. Log the best result actually measured against
   it, and what was never verified.
6. **Answer every person who writes in** the same business day. A lead that
   waits three days is worth more than any post.

```sh
python3 scripts/collect.py --prefix app github-downloads --repo OWNER/APP
python3 scripts/collect.py --prefix app posthog --query-file funnel.sql --days 7
python3 scripts/funnel.py --spec funnel.json --history .aplus/evidence/funnel.jsonl
```

See `example/funnel/` for a synthetic spec and log. For sales you do by hand
(named leads, follow-ups), the weekly [revenue scorecard](REVENUE_LOOP.md)
scores outreach; `funnel.py` scores the self-serve path daily. Use both when
you have both.

## The ten checks

| # | Check | 10 points when | Partial credit |
| --- | --- | --- | --- |
| 1 | Revenue read from the source | A fetched (not relayed) Stripe or App Store record is in the log, under 36 hours old | 3: collector scheduled but its key is missing |
| 2 | Traffic measured | A visitors record under 36 hours old | 6 when relayed from a tool, not fetched |
| 3 | Every stage measured | `funnel.py` reports no unknown stage | 2 per known stage after the first |
| 4 | Scored daily | `funnel.jsonl` has a score from each of the last 7 days | 1 per day |
| 5 | One action a day on the bottleneck | An action log entry with a link for each of the last 7 days, on the stage `funnel.py` named | 1 per day; 0 for an action on another stage |
| 6 | Stalls change the approach | 7+ days of history, and every STALLED day has an action-log entry that is not that day's paused `playbook_action`, logged against the stretch goal with its best measured result | 5 with history but no stall test yet |
| 7 | Every inbound person answered fast | Oldest unanswered real person under 1 business day, measured each run (IMAP or mailbox reader) | 5 when replies go out but time is not measured |
| 8 | Zero babysitting | No scheduled run in 7 days stopped on a permission prompt or a manual step for the owner | 5 when it runs in the cloud but a step depends on the owner's computer |
| 9 | First outside customer | At least one verified paid charge in 30 days from someone who is not the owner or a test | 0 otherwise |
| 10 | Revenue repeats | Paid revenue in at least 2 consecutive weeks, with the trend in the log | 5 for one week |

Rules for grading:

- A check is earned by its evidence, not by the code that would produce it.
  A scheduled job that has not run yet earns nothing for checks 4 and 5.
- Relayed numbers count, but less, because an agent could have typed them.
- Revenue from the owner, a test card or a refunded charge does not count.
- Re-grade only when evidence changes; keep the old grade next to the new one.
