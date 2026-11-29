# Reusable promotion copy

These drafts describe the local tools and invite useful feedback. Choose a
format suited to the venue and bind each post to the artifact actually
checked. This file does not publish, start a worker, or schedule anything.

## 1. Short post

> A+ Loop keeps a baseline, one bounded change, an acceptance check, and the
> observed result in Markdown. A small Python checker validates the record;
> the underlying evidence still needs checking.
>
> Try the runnable strict-validation case, then apply one cycle to your own
> work. The local checker needs Python 3.8+ and no third-party runtime packages.
>
> https://github.com/IgorGanapolsky/aplus-loop

## 2. Technical walkthrough

The following is ready to adapt as a walkthrough post:

**Reproduce a validation defect and its fix with A+ Loop.**

The supplied fixture violates an explicit rubric cap. The vendored pre-fix
checker rejects it in summary mode but accepts it in comparison mode. The
current checker rejects it in both. Run the local case with Git and Python
3.8+:

```sh
git clone https://github.com/IgorGanapolsky/aplus-loop.git
cd aplus-loop
git rev-parse HEAD
python3 --version
python3 example/strict-fix/reproduce.py \
  --battery example/strict-fix/baseline/battery_before_fix.py --expect bug
python3 example/strict-fix/reproduce.py
```

Expected checker exits are `summary=1, diff=0` for the historical case and
`summary=1, diff=1` for the current case. Each reproduction command exits `0`
only when it observes its expected behavior. Record the actual commit,
Python version, output, and exits when sharing a run.

This checks local CLI behavior. It does not authenticate external evidence or
establish a business outcome. Read the
[case and limits](https://github.com/IgorGanapolsky/aplus-loop/blob/main/example/strict-fix/CASE.md),
then follow the
[first-cycle guide](https://github.com/IgorGanapolsky/aplus-loop/blob/main/docs/FIRST_RUN.md)
to use the workflow on a real task.

## 3. Invitation to try one cycle

> Want to try A+ Loop on one real task? Name the outcome and baseline, choose
> one bounded change, run its acceptance check, and record what happened.
> A failed check or no measurable change is useful feedback too.
>
> Start here:
> https://github.com/IgorGanapolsky/aplus-loop/blob/main/docs/FIRST_RUN.md
>
> If you choose to share, include the version, actual check and result,
> anything that was confusing, and time to the first useful result if you
> measured it. For a second cycle, link the first and say why you returned.
> Share only evidence you have permission to publish:
> https://github.com/IgorGanapolsky/aplus-loop/issues/new?template=share-a-cycle.md

## Handoff to an existing daily scheduler

Use this checklist for an already authorized operator or publishing job:

1. Verify the existing job and its last result before describing a schedule
   as active. If neither can be checked, record scheduling as unverified.
2. Choose a new useful receipt or a real question. Skip the daily slot when
   there is neither; recycling unchanged claims is not new evidence.
3. Have the operator check the venue's current relevance, self-promotion,
   affiliation, and posting-frequency rules. Use the appropriate disclosure.
4. Check prior post URLs and pending drafts for the same venue, artifact,
   and topic. Resolve an uncertain earlier send before trying again.
5. Save the chosen copy with its canonical source link, exact commit or
   version, check command, environment, observation time, and actual result.
   Label synthetic examples, internal trials, and independent reports
   according to the [adoption review guide](ADOPTION.md). Do not infer
   superiority, adoption, revenue, or continuous operation from a local test.
6. After an authorized publication, inspect the destination and record the
   actual posted URL and time. Until then, mark it `draft`; if blocked or
   failed, retain that status and reason. A scheduled item or attempted send
   is not evidence that a post appeared.

A compact handoff can live in the operator's existing record: venue; new
evidence/question; draft copy; artifact/check receipt; prior-post check;
rules check/date; draft/posted/blocked/failed; posted URL/time when observed.
This document supplies copy and review steps, not an automation receipt.
