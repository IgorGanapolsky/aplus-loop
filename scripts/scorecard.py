#!/usr/bin/env python3
"""Weekly revenue scorecard: paid orders and replies first, activity last.

Python 3.8+, standard library only, no network. Reads the leads CSV used by
followup.py, optionally the follow-up queue and collect.py's evidence log, and
prints one headline for the week, then the funnel, then whether the week's
outreach quota was met. When no money and no replies came in, it says so in
those words. Nothing is sent and nothing is written.

Score (out of 100) counts outcomes, not effort:
  50  at least one paid order this week (from a fetched Stripe record, else
      from a lead marked paid this week)
  25  at least one reply from a named lead (15), at least one call or trial (+10)
  25  activity, capped: new prospects quota (10), first messages sent (stage
      sent this week) plus follow-ups sent (last_followup this week) quota (10), no draft waiting for approval over 2 days (5)
A week of perfect activity with no reply scores 25. That is the point.
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import followup  # noqa: E402


DEFAULT_LOG = Path(".aplus/evidence/metrics.jsonl")
STAGE_RANK = {stage: index for index, stage in enumerate(followup.STAGES)}
REPLIED = {"reply", "call", "paid"}
CALLED = {"call", "paid"}


def parse_time(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def latest_stripe(log, end):
    """Newest fetched 7-day-ish Stripe records whose window ends within a day of ``end``."""
    if not log or not Path(log).exists():
        return {}
    found = {}
    for line in Path(log).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            raise followup.LeadError("{} has a line that is not JSON".format(log))
        if record.get("source") != "stripe" or record.get("kind") != "api":
            continue
        metric = record.get("metric", "").rsplit("stripe.", 1)[-1]
        start, stop = parse_time(record["window"]["start"]), parse_time(record["window"]["end"])
        if not (6 <= (stop - start).days <= 7) or abs((stop.date() - end).days) > 1:
            continue
        if metric not in found or record["fetched_at"] > found[metric]["fetched_at"]:
            found[metric] = record
    return found


def week_report(leads, end, queue_entries=None, decisions=None, stripe=None,
                prospect_quota=10, send_quota=5, now=None):
    start = end - timedelta(days=6)
    in_week = lambda day: day is not None and start <= day <= end  # noqa: E731
    moved = [lead for lead in leads if in_week(lead["stage_date"])]
    count = lambda stages: sum(1 for lead in moved if lead["stage"] in stages)  # noqa: E731
    prospects = sum(1 for lead in leads if in_week(lead.get("added"))
                    or (lead.get("added") is None and lead["stage"] == "prospect" and in_week(lead["stage_date"])))
    # stage_date moves only when the lead does something, and last_followup only when a
    # follow-up goes out, so an old reply is never counted again because of a nudge.
    sent_first = count({"sent"})
    sent_followups = sum(1 for lead in leads if in_week(lead.get("last_followup")))
    approved_followups = 0
    for decision in (decisions or {}).values():
        entry = (queue_entries or {}).get(decision["id"], {})
        if (decision["decision"] == "approved" and entry.get("kind") == "message_to_lead"
                and in_week(parse_time(decision["decided_at"]).date())):
            approved_followups += 1
    stale_drafts = []
    now = now or followup.utc_now()
    for entry in (queue_entries or {}).values():
        if entry["id"] in (decisions or {}):
            continue
        age = (now - parse_time(entry["queued_at"])).days
        stale_drafts.append(age)
    stripe = stripe or {}
    paid_record = stripe.get("paid_charges")
    paid_orders = paid_record["value"] if paid_record else None
    paid_from_leads = count({"paid"})
    replies, calls = count(REPLIED), count(CALLED)

    paid_known = paid_orders if paid_orders is not None else paid_from_leads
    score = 50 if paid_known else 0
    score += (15 if replies else 0) + (10 if calls else 0)
    activity = {"prospects": prospects >= prospect_quota,
                "sends": sent_first + sent_followups >= send_quota,
                "approvals": not any(age > 2 for age in stale_drafts)}
    score += (10 if activity["prospects"] else 0) + (10 if activity["sends"] else 0) + (5 if activity["approvals"] else 0)
    revenue = stripe.get("net_revenue_usd")
    return {
        "week": {"start": start.isoformat(), "end": end.isoformat()},
        "paid_orders": paid_orders, "paid_orders_source": "stripe" if paid_record else "leads csv (stripe not fetched)",
        "paid_leads": paid_from_leads, "net_revenue_usd": revenue["value"] if revenue else None,
        "replies": replies, "calls": calls, "sent_first_messages": sent_first,
        "followups_sent": sent_followups, "followups_approved": approved_followups, "new_prospects": prospects,
        "checkout": {name: stripe[key]["value"] for name, key in (("opened", "checkout_sessions"),
                                                                    ("with_email", "checkout_sessions_with_email"),
                                                                    ("paid", "checkout_sessions_paid")) if key in stripe},
        "drafts_waiting": len(stale_drafts), "oldest_draft_days": max(stale_drafts) if stale_drafts else 0,
        "quota": {"prospects": prospect_quota, "sends": send_quota}, "quota_met": activity,
        "nothing_moved": not paid_known and not replies, "score": score,
    }


def headline(report):
    paid = report["paid_orders"]
    paid_text = "unknown paid orders (run collect.py stripe --days 7)" if paid is None else "{} paid order{}".format(
        paid, "" if paid == 1 else "s")
    if report["net_revenue_usd"] is not None:
        paid_text += " (${:,.2f})".format(report["net_revenue_usd"])
    line = "Week ending {}: {}, {} repl{} from named leads.".format(
        report["week"]["end"], paid_text, report["replies"], "y" if report["replies"] == 1 else "ies")
    if report["nothing_moved"]:
        line += " Nothing moved."
    return line


def print_report(report):
    print(headline(report))
    print("Score: {}/100 (50 paid order, 25 replies and calls, 25 activity at most)".format(report["score"]))
    print("Funnel this week: {} new prospects, {} first messages sent, {} follow-ups sent ({} approved), "
          "{} replies, {} calls, {} paid (leads CSV)".format(report["new_prospects"], report["sent_first_messages"],
                                                  report["followups_sent"], report["followups_approved"],
                                                  report["replies"],
                                                  report["calls"], report["paid_leads"]))
    checkout = report["checkout"]
    if checkout:
        print("Checkout (Stripe): {} opened, {} with an email typed, {} paid".format(
            checkout.get("opened", "?"), checkout.get("with_email", "?"), checkout.get("paid", "?")))
        if checkout.get("opened") and not checkout.get("with_email"):
            print("  Nobody typed an email: buyers leave before checkout starts, so test the page before "
                  "the checkout, not the checkout form.")
    quota, met = report["quota"], report["quota_met"]
    print("Quota: prospects {}/{} {}, sends {}/{} {}".format(
        report["new_prospects"], quota["prospects"], "met" if met["prospects"] else "MISSED",
        report["sent_first_messages"] + report["followups_sent"], quota["sends"],
        "met" if met["sends"] else "MISSED"))
    if report["drafts_waiting"]:
        print("{} draft(s) waiting for your approval, oldest {} day(s): followup.py list".format(
            report["drafts_waiting"], report["oldest_draft_days"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="Exit codes: 0 printed, 1 bad input, 2 usage error.")
    parser.add_argument("leads", type=Path, help="leads CSV (same file as followup.py)")
    parser.add_argument("--queue", type=Path, default=followup.DEFAULT_QUEUE, help="follow-up queue (default: %(default)s)")
    parser.add_argument("--evidence-log", type=Path, default=DEFAULT_LOG,
                        help="collect.py log with a 7-day Stripe reading (default: %(default)s)")
    parser.add_argument("--week-ending", help="YYYY-MM-DD, last day of the week (default: today in UTC)")
    parser.add_argument("--prospect-quota", type=int, default=10, help="new named prospects per week (default: 10)")
    parser.add_argument("--send-quota", type=int, default=5, help="first messages plus follow-ups per week (default: 5)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        end = followup.parse_day(args.week_ending, "--week-ending") if args.week_ending else followup.utc_now().date()
        leads, errors = followup.read_leads(args.leads)
        entries, decisions = followup.read_queue(args.queue)
        stripe = latest_stripe(args.evidence_log, end)
        report = week_report(leads, end, entries, decisions, stripe, args.prospect_quota, args.send_quota)
    except (followup.LeadError, OSError, KeyError, ValueError) as error:
        print("error: {}".format(error), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(dict(report, errors=errors, headline=headline(report)), indent=2))
    else:
        print_report(report)
        for error in errors:
            print("error: {}".format(error), file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
