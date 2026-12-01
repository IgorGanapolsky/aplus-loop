#!/usr/bin/env python3
"""Find leads that have gone quiet and queue a drafted follow-up for the owner's approval.

Python 3.8+, standard library only. Reads a leads CSV (one row per named lead,
with its current outreach stage and the date it reached that stage). Every lead
whose stage has not changed for ``--days`` days (default 3) gets one drafted
follow-up appended to an approval queue (default .aplus/outbox/followups.jsonl).

This tool never sends anything. It has no network code. A queued draft stays
``pending_approval`` until the owner records a decision with ``decide``, and an
approved draft is still sent by the owner, who then updates the lead's stage
and date in the CSV. Every run is append-only, so the queue is its own record of
what was drafted, when, and what the owner decided.

Commands:
  scan LEADS.csv   queue a draft for each stale lead (idempotent: a lead is
                   queued once per stage and stage date)
  list             show queued drafts and their decisions
  decide ID        record --approve or --reject for one queued draft

Leads CSV columns: name, stage, stage_date (YYYY-MM-DD) are required; channel,
contact, context, followups_sent, last_followup (YYYY-MM-DD), source, added
(YYYY-MM-DD) and first_message are optional. ``stage_date`` is the day the stage
last changed; ``last_followup`` is the day the last follow-up went out. A lead
goes quiet from the later of the two. Stages, in order: prospect, drafted, approved, sent, reply, call,
paid. Leads at paid, lost, declined or done are never followed up.

A ``prospect`` is queued on the first scan, without waiting: with a
``first_message`` the queue holds that message for approval, and without one it
holds a reminder to write it.
"""

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import shlex
from pathlib import Path
import sys


DEFAULT_QUEUE = Path(".aplus/outbox/followups.jsonl")
STAGES = ("prospect", "drafted", "approved", "sent", "reply", "call", "paid")
TERMINAL = {"paid", "lost", "declined", "done"}
# Stages where the owner, not the lead, is the one holding things up. The queue
# gets a reminder for the owner instead of a message to the lead.
OWNER_STAGES = {"prospect", "drafted", "approved"}
TEMPLATES = {
    "prospect": "Reminder for you, not {first_name}: {name} is a new prospect with no first message yet. "
                "Write one about {context}, or drop the lead.",
    "drafted": "Reminder for you, not {first_name}: the draft to {name} has waited {days} days for your "
               "approval. Approve it, edit it, or drop the lead.",
    "approved": "Reminder for you, not {first_name}: the approved message to {name} has not been sent "
                "in {days} days. Send it{via}, or drop the lead.",
    "sent": "Hi {first_name}, following up on my note from {stage_day} about {context}. "
            "Is it worth a look? A yes, a no or \"not now\" all help me.",
    "reply": "Hi {first_name}, thanks again for your reply on {stage_day}. "
             "Would a short call this week help, or is there one thing you need from me to decide?",
    "call": "Hi {first_name}, thanks for the call on {stage_day}. "
            "Shall I send the order link for what we discussed? If something is still in the way, "
            "tell me what it is and I'll answer it.",
}


class LeadError(Exception):
    pass


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_day(value, where):
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise LeadError("{}: stage_date {!r} is not YYYY-MM-DD".format(where, value))


def days_between(start, end, business_days=False):
    if not business_days:
        return (end - start).days
    count, day = 0, start
    while day < end:
        day += timedelta(days=1)
        if day.weekday() < 5:
            count += 1
    return count


def read_leads(path):
    """Return (leads, errors). A bad row is an error, never a silent skip."""
    leads, errors = [], []
    with open(path, newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fields = [name.strip().lower() for name in (reader.fieldnames or [])]
        missing = [name for name in ("name", "stage", "stage_date") if name not in fields]
        if missing:
            raise LeadError("{}: missing column(s) {}".format(path, ", ".join(missing)))
        for raw in reader:
            where = "{} line {}".format(path, reader.line_num)
            if raw.get(None):
                errors.append("{}: {} more field(s) than the header; quote values that contain commas".format(
                    where, len(raw[None])))
                continue
            row = {(key or "").strip().lower(): (value or "").strip() for key, value in raw.items() if key is not None}
            if not any(row.values()):
                continue
            if not row.get("name"):
                errors.append("{}: name is empty".format(where))
                continue
            stage = row.get("stage", "").lower()
            if stage not in STAGES and stage not in TERMINAL:
                errors.append("{}: stage {!r} is not one of {}".format(
                    where, row.get("stage", ""), ", ".join(STAGES + tuple(sorted(TERMINAL - set(STAGES))))))
                continue
            try:
                stage_date = parse_day(row.get("stage_date", ""), where)
            except LeadError as error:
                errors.append(str(error))
                continue
            sent = row.get("followups_sent", "") or "0"
            if not sent.isdigit():
                errors.append("{}: followups_sent {!r} is not a whole number".format(where, sent))
                continue
            added = None
            if row.get("added"):
                try:
                    added = parse_day(row["added"], where)
                except LeadError:
                    errors.append("{}: added {!r} is not YYYY-MM-DD".format(where, row["added"]))
                    continue
            last_followup = None
            if row.get("last_followup"):
                try:
                    last_followup = parse_day(row["last_followup"], where)
                except LeadError:
                    errors.append("{}: last_followup {!r} is not YYYY-MM-DD".format(where, row["last_followup"]))
                    continue
            if row.get("first_message") and stage != "prospect":
                errors.append("{}: first_message is only used at stage prospect; clear it once the lead "
                              "moves on".format(where))
                continue
            row.update(stage=stage, stage_date=stage_date, followups_sent=int(sent), added=added,
                       last_followup=last_followup)
            leads.append(row)
    return leads, errors


def entry_id(lead):
    # The contact keeps two people with the same name apart.
    key = "\x1f".join((lead["name"].lower(), lead.get("contact", "").lower(), lead["stage"],
                        lead["stage_date"].isoformat()))
    if lead["stage"] == "prospect" and lead.get("first_message"):
        # Writing the first message after a reminder queues the message itself.
        key += "\x1f" + lead["first_message"]
    if lead.get("last_followup"):
        # A sent follow-up restarts the clock without changing the stage.
        key += "\x1f" + lead["last_followup"].isoformat()
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def draft_text(lead, days, templates):
    first = lead["name"].split()[0]
    values = {"name": lead["name"], "first_name": first, "days": days,
              "stage_day": lead["stage_date"].strftime("%b %d").replace(" 0", " "),
              "context": lead.get("context") or "my last message",
              "channel": lead.get("channel", ""), "contact": lead.get("contact", ""),
              "via": " by " + lead["channel"] if lead.get("channel") else ""}
    try:
        return templates[lead["stage"]].format(**values)
    except KeyError as error:
        raise LeadError("template for stage {!r} uses unknown field {}".format(lead["stage"], error))


def read_queue(path):
    entries, decisions = {}, {}
    if not path.exists():
        return entries, decisions
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            raise LeadError("{} line {} is not JSON".format(path, number))
        if record.get("type") == "decision":
            decisions[record["id"]] = record
        else:
            entries.setdefault(record["id"], record)
    return entries, decisions


def append(path, records):
    if not records:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")


def scan(leads, today, threshold, queued, max_followups=1, business_days=False, templates=None, now=None):
    """Return (new_entries, report). report has a line for every non-terminal lead."""
    templates = dict(TEMPLATES, **(templates or {}))
    now = now or utc_now()
    new, report = [], []
    for lead in leads:
        if lead["stage"] in TERMINAL:
            continue
        quiet_since = max(day for day in (lead["stage_date"], lead.get("last_followup")) if day)
        days = days_between(quiet_since, today, business_days)
        identifier = entry_id(lead)
        base = {"lead": lead["name"], "stage": lead["stage"], "days": days, "id": identifier}
        if days < 0:
            report.append(dict(base, result="future_date"))
        elif days < threshold and lead["stage"] != "prospect":
            report.append(dict(base, result="fresh"))
        elif identifier in queued:
            report.append(dict(base, result="already_queued"))
        elif lead["stage"] not in OWNER_STAGES and lead["followups_sent"] >= max_followups:
            report.append(dict(base, result="limit_reached"))
        else:
            first = lead["stage"] == "prospect" and lead.get("first_message")
            if first:
                kind, draft = "first_message", lead["first_message"].replace("\\n", "\n")
            else:
                kind = "owner_reminder" if lead["stage"] in OWNER_STAGES else "message_to_lead"
                draft = draft_text(lead, days, templates)
            entry = {"type": "followup", "id": identifier, "queued_at": iso(now), "lead": lead["name"],
                     "contact": lead.get("contact", ""), "channel": lead.get("channel", ""),
                     "stage": lead["stage"], "stage_date": lead["stage_date"].isoformat(),
                     "days_without_change": days, "day_unit": "business" if business_days else "calendar",
                     "kind": kind, "draft": draft, "source": lead.get("source", ""),
                     "status": "pending_approval", "sent": False}
            new.append(entry)
            queued[identifier] = entry
            report.append(dict(base, result="queued"))
    return new, report


def status_of(entry, decisions):
    decision = decisions.get(entry["id"])
    return decision["decision"] if decision else entry["status"]


def print_entry(entry, decisions):
    print("[{}] {} - {} ({}), stage {} since {}, {} {} days without change".format(
        entry["id"], status_of(entry, decisions), entry["lead"], entry["kind"].replace("_", " "),
        entry["stage"], entry["stage_date"], entry["days_without_change"], entry.get("day_unit", "calendar")))
    if entry.get("channel") or entry.get("contact"):
        print("    to: {}".format(" ".join(part for part in (entry.get("channel"), entry.get("contact")) if part)))
    for line in entry["draft"].splitlines() or [""]:
        print("    | " + line)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="Exit codes: 0 done, 1 bad leads file or queue, 2 usage error. "
                                            "Nothing is ever sent.")
    parser.add_argument("--queue", type=Path, default=DEFAULT_QUEUE, help="append-only approval queue (default: %(default)s)")
    sub = parser.add_subparsers(dest="command", required=True)

    scan_cmd = sub.add_parser("scan", help="queue a drafted follow-up for each lead stuck at a stage")
    scan_cmd.add_argument("leads", type=Path, help="leads CSV")
    scan_cmd.add_argument("--days", type=int, default=3, help="days at the same stage before a follow-up (default: 3)")
    scan_cmd.add_argument("--business-days", action="store_true", help="count Monday to Friday only")
    scan_cmd.add_argument("--max-followups", type=int, default=1,
                          help="stop drafting for a lead once followups_sent reaches this (default: 1)")
    scan_cmd.add_argument("--today", help="YYYY-MM-DD, for reproducible runs (default: today in UTC)")
    scan_cmd.add_argument("--templates", type=Path, help="JSON object of stage -> draft text, overriding the defaults")
    scan_cmd.add_argument("--dry-run", action="store_true", help="print what would be queued, write nothing")
    scan_cmd.add_argument("--json", action="store_true", help="print the scan report and new drafts as JSON")

    sub.add_parser("list", help="show queued drafts and decisions")

    decide = sub.add_parser("decide", help="record the owner's decision on one draft (still sends nothing)")
    decide.add_argument("id")
    choice = decide.add_mutually_exclusive_group(required=True)
    choice.add_argument("--approve", action="store_true")
    choice.add_argument("--reject", action="store_true")
    decide.add_argument("--note", default="")

    args = parser.parse_args(argv)
    try:
        entries, decisions = read_queue(args.queue)
        if args.command == "list":
            if not entries:
                print("queue is empty: {}".format(args.queue))
            for entry in entries.values():
                print_entry(entry, decisions)
            return 0
        if args.command == "decide":
            if args.id not in entries:
                raise LeadError("no queued draft with id {} in {}".format(args.id, args.queue))
            if args.id in decisions:
                raise LeadError("draft {} was already {}".format(args.id, decisions[args.id]["decision"]))
            decision = "approved" if args.approve else "rejected"
            append(args.queue, [{"type": "decision", "id": args.id, "decision": decision,
                                 "decided_at": iso(utc_now()), "note": args.note}])
            print("{} {}. Nothing was sent.".format(decision, args.id))
            if args.approve and entries[args.id]["kind"] == "owner_reminder":
                print("Act on it yourself, then update the lead's stage and set stage_date to that day. "
                      "Leave followups_sent as it is: a reminder is not a follow-up.")
            elif args.approve and entries[args.id]["kind"] == "first_message":
                print("Send it yourself, then set the lead's stage to sent, stage_date to the send day, "
                      "and clear first_message.")
            elif args.approve:
                print("Send it yourself, then set the lead's last_followup to the send day "
                      "and add 1 to followups_sent. Leave stage and stage_date as they are: "
                      "they change only when the lead does something.")
            return 0
        if args.days < 1 or args.max_followups < 0:
            parser.error("--days must be at least 1 and --max-followups at least 0")
        today = parse_day(args.today, "--today") if args.today else utc_now().date()
        templates = None
        if args.templates:
            templates = json.loads(args.templates.read_text(encoding="utf-8"))
            if not isinstance(templates, dict) or not all(isinstance(v, str) for v in templates.values()):
                raise LeadError("{} must be a JSON object of stage -> text".format(args.templates))
        leads, errors = read_leads(args.leads)
        new, report = scan(leads, today, args.days, dict(entries), args.max_followups, args.business_days, templates)
        if not args.dry_run:
            append(args.queue, new)
    except (LeadError, OSError, ValueError) as error:
        print("error: {}".format(error), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"today": today.isoformat(), "threshold_days": args.days, "report": report,
                          "queued": new, "errors": errors, "dry_run": args.dry_run}, ensure_ascii=False, indent=2))
    else:
        for line in report:
            print("{:<16} {:<28} {:<9} {:>3} days".format(line["result"], line["lead"][:28], line["stage"], line["days"]))
        for entry in new:
            print_entry(entry, decisions)
        counts = {}
        for line in report:
            counts[line["result"]] = counts.get(line["result"], 0) + 1
        print("{} lead(s) checked on {}: {} newly queued, {} already queued, {} fresh, {} at the follow-up limit{}.".format(
            len(leads), today.isoformat(), counts.get("queued", 0), counts.get("already_queued", 0),
            counts.get("fresh", 0), counts.get("limit_reached", 0),
            ", {} dated in the future".format(counts["future_date"]) if counts.get("future_date") else ""))
        print("{} Nothing was sent; approve with: followup.py --queue {} decide ID --approve".format(
            "Dry run: queue not written." if args.dry_run else "Queue: {}.".format(args.queue),
            shlex.quote(str(args.queue))))
        for error in errors:
            print("error: {}".format(error), file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
