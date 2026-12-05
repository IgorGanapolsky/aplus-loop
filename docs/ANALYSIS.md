# Finding the weakest area: named investigation methods

The loop's third step — "choose one consequential gap" — is a judgment, and
judgments drift. LangChain's LangSmith Engine post describes cataloguing the
analysis methods an agent uses, so each method's strengths and limits can be
evaluated and refined:
<https://www.langchain.com/blog/goal-oriented-agent-improvement-langsmith-engine>

This page names the methods A+ Loop already supports. Use more than one: each
gives a different view of the same record, and a gap two methods agree on is
a better candidate than either alone.

| Method | Tool | What it examines | What it uncovers | Limit |
| --- | --- | --- | --- | --- |
| Matched-row comparison | `battery.py --diff` | The last two snapshots, rows present in both | Real movement, separated from population change | Only what rows record; a renamed row hides continuity |
| Stalled bottleneck | `funnel.py --history` | The funnel's named bottleneck over time | A bottleneck unchanged for 7 days — work is landing elsewhere | Needs the evidence log; says where, not why |
| No-change cycle | `docs/CYCLE_RECORD.md` | Outcome before → after, kept separate from activity | Effort that did not move the outcome | Relies on the recorded verdict being honest |
| Freshness sweep | `--max-age-hours`, `Freshness` column | The date on every active row's evidence | Claims older than their own measurement window | Trusts the supplied dates; does not read the source |
| Contradiction check | `--facts` | Two recorded sources for the same fact | A record that disagrees with the system of record | Only for facts a collector recorded |
| Reply read | `scorecard.py`, `followup.py scan` | What people actually replied, and who went quiet | Dissatisfaction and disinterest signals no metric shows | Replies are a sample, not the population |

Two habits come with the catalogue:

- **Misses become cases.** When the checker lets a real failure through, add
  the record to the [regression corpus](../tests/regression/README.md) before
  fixing the bug, then evaluate the fix against the whole corpus — the same
  discipline the post describes for its regression dataset.
- **Methods get refined, not multiplied.** When a method misses a related
  case, adjust its guidance here rather than adding a near-duplicate method.
