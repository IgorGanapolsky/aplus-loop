#!/usr/bin/env python3
"""Validate and summarize the latest A+ Loop Markdown snapshot. Python 3.8+, stdlib only."""

import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path


STATUSES = ("active", "paused", "retired", "out-of-scope")
CATEGORIES = ("product", "distribution", "marketing", "monetization", "operations", "operator", "tool")
UNKNOWN = {"", "?", "unknown", "ungraded", "n/a", "na", "not checked", "not graded", "pending", "—", "–", "-", "tbd"}
REVENUE_CAPS = {"zero": 19, "first-dollar": 39, "recurring": 59, "target": None}
LIMITATIONS = [
    "Checks supplied tracker data, not evidence authenticity or business outcomes.",
    "Scores are supplied judgments; one score point is not a measured 1% improvement.",
    "Revenue caps require --revenue-stage and explicit row categories; they are not inferred from item names.",
]
EVIDENCE_LIMITATION = ("Fetched values are checked against the collector log's hashes. That proves the tracker matches "
                       "the log, not who wrote the log; run collect.py where agents cannot write (for example CI "
                       "with secrets) for independent evidence.")
TOKEN = re.compile(r"auto:([A-Za-z0-9_.\-]+)=([^\s@|]+)@([0-9a-f]{12})(?![0-9a-f])")


def _evidence_value(value):
    """Same spelling as collect.format_value."""
    return str(value) if isinstance(value, int) and not isinstance(value, bool) else "{:.2f}".format(value)


def _evidence_id(record):
    body = {key: value for key, value in record.items() if key != "id"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_evidence_log(path):
    """Read collect.py's JSONL log; refuse any record whose id no longer matches its contents."""
    records = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            raise ValueError("evidence log line {}: not JSON".format(number))
        if not isinstance(record, dict) or not isinstance(record.get("id"), str) or record["id"] != _evidence_id(record):
            raise ValueError("evidence log line {}: record id does not match its contents; "
                             "it was edited after collection".format(number))
        try:
            record["_fetched"] = datetime.datetime.strptime(record["fetched_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=datetime.timezone.utc)
            _evidence_value(record["value"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("evidence log line {}: missing fetched_at or numeric value".format(number))
        records[record["id"][:12]] = record
    return records


def cells(line):
    """Split a Markdown row, retaining an escaped pipe inside a cell."""
    parts = re.split(r"(?<!\\)\|", line.strip())
    if parts and not parts[0].strip():
        parts.pop(0)
    if parts and not parts[-1].strip():
        parts.pop()
    return [part.replace(r"\|", "|").strip() for part in parts]


def columns(header):
    result = {}
    for index, name in enumerate(value.lower() for value in header):
        if name == "#":
            key = "id"
        elif name in ("item", "line"):
            key = "item"
        elif name == "grade" or re.fullmatch(r"\d{4}-\d{2}-\d{2}", name):
            key = "grade"
        elif name.startswith("evidence"):
            key = "evidence"
        elif name.startswith("next"):
            key = "next_action"
        elif name in ("category", "status"):
            key = name
        elif name in ("freshness", "fresh"):
            key = "freshness"
        else:
            continue
        if key in result:
            return None
        result[key] = index
    return result if {"id", "item", "grade"} <= set(result) else None


def unfenced_lines(text):
    """Preserve source line numbers while hiding fenced examples from every parser."""
    lines = []
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r"^\s{0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                fence = None
            lines.append((number, ""))
        elif marker:
            fence = (marker[1][0], len(marker[1]))
            lines.append((number, ""))
        else:
            lines.append((number, line))
    return lines


def snapshots(text):
    """Find tables outside fenced code; validate only the selected snapshot's rows."""
    lines = unfenced_lines(text)

    found = []
    current = None
    index = 0
    while index < len(lines):
        number, line = lines[index]
        if "|" not in line:
            current = None
            index += 1
            continue
        row = cells(line)
        mapping = columns(row)
        separator = cells(lines[index + 1][1]) if index + 1 < len(lines) else []
        is_header = mapping and len(separator) == len(row) and all(
            re.fullmatch(r":?-{3,}:?", value) for value in separator
        )
        if is_header:
            current = {"header_line": number, "grade_column": row[mapping["grade"]],
                       "columns": mapping, "width": len(row), "raw_rows": []}
            found.append(current)
            index += 2
            continue
        if current is not None:
            current["raw_rows"].append((number, row))
        index += 1
    if not found:
        raise ValueError("no tracker table found; expected '#', 'Item' or 'Line', and 'Grade' or an ISO-date column")
    return found


def parse_rows(selected, index, total):
    mapping = selected["columns"]
    rows, ids = [], set()
    for number, values in selected["raw_rows"]:
        if len(values) != selected["width"]:
            raise ValueError("line {}: expected {} cells, found {}; escape literal pipes as \\|".format(
                number, selected["width"], len(values)))
        row = {key: values[index] for key, index in mapping.items()}
        if not re.fullmatch(r"\d+", row["id"]) or int(row["id"]) < 1:
            raise ValueError("line {}: row ID must be a positive integer".format(number))
        row["id"] = int(row["id"])
        if row["id"] in ids:
            raise ValueError("line {}: duplicate row ID {}".format(number, row["id"]))
        ids.add(row["id"])
        if not row["item"]:
            raise ValueError("line {}: item must not be empty".format(number))
        grade = row["grade"]
        if grade.lower() in UNKNOWN:
            row["grade"] = None
        elif re.fullmatch(r"[+-]?\d+", grade) and 1 <= int(grade) <= 100:
            row["grade"] = int(grade)
        else:
            raise ValueError("line {}: grade must be an integer from 1 to 100 or explicitly unknown".format(number))
        row["status"] = row.get("status", "").lower() or "active"
        if row["status"] not in STATUSES:
            raise ValueError("line {}: status must be one of {}".format(number, ", ".join(STATUSES)))
        category = row.get("category", "").lower()
        row["category"] = None if category in UNKNOWN else category
        if row["category"] is not None and row["category"] not in CATEGORIES:
            raise ValueError("line {}: category must be one of {}".format(number, ", ".join(CATEGORIES)))
        row["freshness"] = row.get("freshness", "")
        row["evidence"] = row.get("evidence", "")
        row["next_action"] = row.get("next_action", "")
        row["line"] = number
        rows.append(row)
    if not rows:
        raise ValueError("line {}: tracker table has no rows".format(selected["header_line"]))
    return rows, {"index": index, "total": total,
                  "header_line": selected["header_line"], "grade_column": selected["grade_column"]}


def parse_tracker(text):
    tables = snapshots(text)
    return parse_rows(tables[-1], len(tables), len(tables))


def snapshot_average(rows):
    graded = [row["grade"] for row in rows if row["status"] == "active" and row["grade"] is not None]
    return round(sum(graded) / len(graded), 1) if graded else None


def diff_snapshots(text):
    """Compare the last two snapshots: grade/status changes, added/removed rows, edited evidence."""
    tables = snapshots(text)
    if len(tables) < 2:
        return {"snapshots": len(tables), "changes": None}
    old_rows, old_info = parse_rows(tables[-2], len(tables) - 1, len(tables))
    new_rows, new_info = parse_rows(tables[-1], len(tables), len(tables))
    old_by_id = {row["id"]: row for row in old_rows}
    new_by_id = {row["id"]: row for row in new_rows}
    grade_changes, status_changes, text_updates = [], [], []
    for row_id in sorted(set(old_by_id) & set(new_by_id)):
        old, new = old_by_id[row_id], new_by_id[row_id]
        if old["grade"] != new["grade"]:
            grade_changes.append({"id": row_id, "item": new["item"], "from": old["grade"], "to": new["grade"],
                                  "delta": (new["grade"] - old["grade"]) if None not in (old["grade"], new["grade"]) else None})
        if old["status"] != new["status"]:
            status_changes.append({"id": row_id, "item": new["item"], "from": old["status"], "to": new["status"]})
        fields = [name for name in ("evidence", "next_action") if old[name] != new[name]]
        if fields:
            text_updates.append({"id": row_id, "item": new["item"], "fields": fields})
    old_average, new_average = snapshot_average(old_rows), snapshot_average(new_rows)
    matched_ids = [row_id for row_id in sorted(set(old_by_id) & set(new_by_id))
                   if old_by_id[row_id]["status"] == new_by_id[row_id]["status"] == "active"
                   and old_by_id[row_id]["grade"] is not None and new_by_id[row_id]["grade"] is not None]
    matched_from = round(sum(old_by_id[i]["grade"] for i in matched_ids) / len(matched_ids), 1) if matched_ids else None
    matched_to = round(sum(new_by_id[i]["grade"] for i in matched_ids) / len(matched_ids), 1) if matched_ids else None
    old_population = {row["id"] for row in old_rows if row["status"] == "active" and row["grade"] is not None}
    new_population = {row["id"] for row in new_rows if row["status"] == "active" and row["grade"] is not None}
    return {"snapshots": len(tables), "from_snapshot": old_info, "to_snapshot": new_info,
            "average": {"from": old_average, "to": new_average,
                        "delta": (round(new_average - old_average, 1)) if None not in (old_average, new_average) else None},
            "matched_average": {"rows": len(matched_ids), "from": matched_from, "to": matched_to,
                                "delta": (round(matched_to - matched_from, 1)) if None not in (matched_from, matched_to) else None},
            "population_changed": old_population != new_population,
            "changes": {"grade_changes": grade_changes, "status_changes": status_changes,
                        "added": [new_by_id[i] for i in sorted(set(new_by_id) - set(old_by_id))],
                        "removed": [old_by_id[i] for i in sorted(set(old_by_id) - set(new_by_id))],
                        "text_updates": text_updates}}


CYCLE_STATES = ("prepared", "executed", "verified", "outcome observed", "blocked")
CYCLE_VERDICTS = ("passed", "failed", "blocked", "unknown")


def _section(text, title):
    matches = list(re.finditer(r"^##\s+" + re.escape(title) + r"\s*$", text, re.M | re.I))
    if not matches:
        return None
    match = matches[-1]
    rest = text[match.end():]
    following = re.search(r"^##\s+", rest, re.M)
    return rest[:following.start()] if following else rest


def _field(section, *labels):
    """Return the value after the first matching 'label:' line, or None."""
    if section is None:
        return None
    for line in section.splitlines():
        stripped = line.strip().lstrip("-*").strip()
        heading, colon, value = stripped.partition(":")
        if not colon:
            continue
        heading = heading.strip().strip("*").strip().lower()
        for label in labels:
            label = label.lower().rstrip(":")
            if re.match(re.escape(label) + r"(?:$|[\s,])", heading):
                return value.strip().strip("*").strip()
    return None


def check_cycle(text):
    """Check whether the tracker records a COMPLETE cycle, separately from grade validity.

    Three distinct answers: is the record complete, is a check recorded as
    performed, and is the outcome supported as recorded. The
    tool reads the record; it cannot authenticate the underlying receipts.
    """
    text = "\n".join(line for _, line in unfenced_lines(text))
    missing = []

    def need(condition, code, message):
        if not condition:
            missing.append({"code": code, "message": message})

    outcome = None
    window = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("outcome:"):
            outcome = stripped.split(":", 1)[1].strip()
        if stripped.lower().startswith("measurement window:"):
            window = stripped.split(":", 1)[1].strip()
    need(outcome and not is_placeholder(outcome), "missing_outcome",
         "no specific intended outcome ('Outcome:' line with a real value)")
    need(window and not is_placeholder(window), "missing_window",
         "no measurement window ('Measurement window:' line with a real value)")
    try:
        tables = snapshots(text)
        parse_rows(tables[-1], len(tables), len(tables))
        baseline = True
    except ValueError:
        baseline = False
    need(baseline, "missing_baseline", "no valid graded snapshot to serve as the baseline")

    selections = list(re.finditer(r"^##\s+Selected improvement\s*$", text, re.M | re.I))
    cycle_text = text[selections[-1].start():] if selections else text
    improvement = _section(cycle_text, "Selected improvement")
    need(improvement is not None, "missing_improvement_section", "no '## Selected improvement' section")
    target = _field(improvement, "target")
    base = _field(improvement, "baseline")
    change = _field(improvement, "one authorized change", "one change", "change")
    acceptance = _field(improvement, "acceptance check", "acceptance")
    need(target and not is_placeholder(target), "missing_target", "selected improvement names no target")
    need(base and not is_placeholder(base), "missing_change_baseline", "selected improvement records no baseline")
    need(change and not is_placeholder(change), "missing_change", "selected improvement records no bounded change")
    need(acceptance and not is_placeholder(acceptance), "missing_acceptance",
         "selected improvement records no acceptance check")

    log = _section(cycle_text, "Outcome log")
    need(log is not None, "missing_outcome_log", "no '## Outcome log' section")
    date_action = _field(log, "date and action")
    need(date_action and not is_placeholder(date_action), "missing_date_action",
         "outcome log records no date and action")
    state_raw = _field(log, "state:")
    state = state_raw.lower() if state_raw else None
    if state not in CYCLE_STATES:
        state = None
    need(state is not None, "missing_state",
         "outcome log records no state (one of: {})".format(", ".join(CYCLE_STATES)))
    source = _field(log, "verification source")
    need(source and not is_placeholder(source), "missing_verification_source",
         "outcome log records no verification source")
    before_after = _field(log, "before → after", "before -> after")
    need(before_after is not None and not is_placeholder(before_after),
         "missing_before_after", "outcome log records no before -> after measurement")
    verdict_raw = _field(log, "verdict:")
    verdict = verdict_raw.lower() if verdict_raw else None
    if verdict not in CYCLE_VERDICTS:
        verdict = None
    need(verdict is not None, "missing_verdict",
         "outcome log records no verdict (one of: {})".format(", ".join(CYCLE_VERDICTS)))
    uncertainty = _field(log, "what remains unknown")
    need(uncertainty and not is_placeholder(uncertainty), "missing_uncertainty",
         "outcome log records no remaining uncertainty")

    complete = not missing
    performed = bool(state in ("verified", "outcome observed") and source and not is_placeholder(source))
    supported = bool(complete and performed and verdict == "passed" and before_after)
    return {"record_complete": complete, "check_performed": performed,
            "outcome_supported_as_recorded": supported, "state": state, "verdict": verdict,
            "evidence_verification": "not_performed",
            "missing": missing,
            "limitations": ["Reads the tracker record only; it cannot authenticate receipts or prove causality.",
                            "check_performed reflects the supplied state and source as recorded, not an independent check.",
                            "A filled-in field is evidence of a record, not of the underlying fact."]}


def is_placeholder(value):
    normalized = value.strip().lower()
    return (normalized in UNKNOWN or normalized in {"none", "null"}
            or bool(re.match(r"^(todo|tbd|placeholder|not checked)\b", normalized))
            or bool(re.fullmatch(r"<[^>]+>|\[[^]]+\]", normalized)))


def parse_freshness(value):
    """Parse an optional 'source=...; as-of=YYYY-MM-DD; max-age-days=N' cell.

    Returns (None, None) when the cell is empty (no gate), (gate, None) when
    valid, or (None, message) when malformed. Offline: no network, no clock reads.
    """
    if value.strip().lower() in UNKNOWN:
        return None, None
    fields = {}
    for part in value.split(";"):
        key, equals, text = part.partition("=")
        if not equals:
            return None, "freshness cell must use 'source=...; as-of=YYYY-MM-DD; max-age-days=N'"
        fields[key.strip().lower()] = text.strip()
    unknown = sorted(set(fields) - {"source", "as-of", "max-age-days"})
    if unknown:
        return None, "unknown freshness field: " + ", ".join(unknown)
    if not fields.get("source"):
        return None, "freshness needs a source"
    try:
        as_of = datetime.date.fromisoformat(fields.get("as-of", ""))
    except ValueError:
        return None, "freshness as-of must be an ISO date (YYYY-MM-DD)"
    if not re.fullmatch(r"\d+", fields.get("max-age-days", "")) or int(fields["max-age-days"]) < 1:
        return None, "freshness max-age-days must be a positive integer"
    return {"source": fields["source"], "as_of": as_of, "max_age_days": int(fields["max-age-days"])}, None



def check_evidence(row, evidence, require_fetched, fetched_categories, max_age_days, allow_relayed, now, warn):
    """Return True when the row cites at least one fresh, matching, fetched value."""
    tokens = TOKEN.findall(row["evidence"])
    required = require_fetched and (fetched_categories is None or row["category"] in fetched_categories)
    fetched = False
    for metric, value, short in tokens:
        record = evidence.get(short)
        label = "auto:{}={}@{}".format(metric, value, short)
        if record is None:
            warn(row, "evidence_not_in_log", "{} is not in the evidence log".format(label))
        elif record.get("metric") != metric or _evidence_value(record["value"]) != value:
            warn(row, "evidence_mismatch", "{} does not match the log ({}={})".format(
                label, record.get("metric"), _evidence_value(record["value"])))
        elif now - record["_fetched"] > datetime.timedelta(days=max_age_days):
            warn(row, "stale_evidence", "{} was fetched {} days ago; the limit is {}".format(
                label, (now - record["_fetched"]).days, max_age_days))
        elif required and record.get("kind") != "api" and not allow_relayed:
            warn(row, "relayed_evidence", "{} was relayed by an agent, not fetched from the source".format(label))
        else:
            fetched = True
    if required and not tokens:
        warn(row, "hand_typed_evidence", "evidence has no fetched value; run collect.py and cite its auto: token")
    return fetched



def summarize(text, ceiling=19, top=5, revenue_stage=None, today=None, evidence=None, require_fetched=False,
              fetched_categories=None, max_age_days=7, allow_relayed=False, now=None):
    rows, snapshot = parse_tracker(text)
    today = today or datetime.date.today()
    active = [row for row in rows if row["status"] == "active"]
    graded = [row for row in active if row["grade"] is not None]
    warnings = []

    def warn(row, code, message):
        warnings.append({"row_id": row["id"], "line": row["line"], "code": code, "message": message})

    now = now or datetime.datetime.now(datetime.timezone.utc)
    fetched_rows = 0
    for row in active:
        if evidence is not None:
            fetched_rows += check_evidence(row, evidence, require_fetched, fetched_categories, max_age_days,
                                           allow_relayed, now, warn)
        if row["grade"] is None:
            warn(row, "missing_grade", "active item is ungraded; it is excluded from the average")
        if is_placeholder(row["evidence"]):
            warn(row, "missing_evidence", "active item needs evidence; empty or placeholder text is insufficient")
        if is_placeholder(row["next_action"]):
            warn(row, "missing_next_action", "active item needs a next action")
        gate, problem = parse_freshness(row["freshness"])
        if problem:
            warn(row, "bad_freshness", problem)
        elif gate is not None:
            age = (today - gate["as_of"]).days
            if age < 0:
                warn(row, "bad_freshness", "freshness as-of date {} is in the future".format(gate["as_of"]))
            elif age > gate["max_age_days"]:
                warn(row, "stale_data", "{} is {} days old (as of {}); the declared maximum is {} days".format(
                    gate["source"], age, gate["as_of"], gate["max_age_days"]))
        if revenue_stage is not None:
            category = row["category"]
            if category is None:
                warn(row, "missing_category", "revenue-stage checks need an explicit category; no cap was inferred")
            cap = REVENUE_CAPS[revenue_stage] if category in ("distribution", "marketing", "monetization") else None
            if category == "operator" and revenue_stage == "zero":
                cap = 25
            if cap is not None and row["grade"] is not None and row["grade"] > cap:
                warn(row, "revenue_cap", "{} grade {} exceeds the {}-stage cap of {}".format(
                    category, row["grade"], revenue_stage, cap))

    summary = {
        "total_rows": len(rows), "active_rows": len(active), "inactive_rows": len(rows) - len(active),
        "graded_active_rows": len(graded), "ungraded_active_rows": len(active) - len(graded),
        "active_average": round(sum(row["grade"] for row in graded) / len(graded), 1) if graded else None,
        "low_score_threshold": ceiling,
        "low_scored_active_rows": sum(row["grade"] <= ceiling for row in graded),
        "status_counts": {status: sum(row["status"] == status for row in rows) for status in STATUSES},
    }
    if evidence is not None:
        summary["fetched_evidence_rows"] = fetched_rows
        summary["evidence_log_records"] = len(evidence)
    return {"selected_snapshot": snapshot, "rows": rows, "summary": summary,
            "candidates": sorted(graded, key=lambda row: (row["grade"], row["id"]))[:top],
            "revenue_stage": revenue_stage, "warnings": warnings,
            "limitations": LIMITATIONS + ([EVIDENCE_LIMITATION] if evidence is not None else [])}


def score_threshold(value):
    try:
        result = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer from 1 to 100")
    if not 1 <= result <= 100:
        raise argparse.ArgumentTypeError("must be an integer from 1 to 100")
    return result


def positive_integer(value):
    try:
        result = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive integer")
    if result < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return result


def date_argument(value):
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an ISO date (YYYY-MM-DD)")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, epilog="Exit codes: 0 report, 1 incomplete cycle or strict row warnings, 2 input/usage error.")
    parser.add_argument("tracker", type=Path, help="Markdown tracker to read; the last recognized snapshot is selected")
    parser.add_argument("--ceiling", type=score_threshold, default=19, metavar="N", help="low-score summary threshold, independent of revenue caps (default: 19)")
    parser.add_argument("--top", type=positive_integer, default=5, metavar="N", help="number of lowest-scored active candidates (default: 5)")
    parser.add_argument("--revenue-stage", choices=tuple(REVENUE_CAPS), help="apply category-specific rubric caps using the supplied revenue stage")
    parser.add_argument("--strict", action="store_true", help="return exit 1 if active items have validation warnings")
    parser.add_argument("--diff", action="store_true", help="compare the last two snapshots instead of summarizing the latest")
    parser.add_argument("--check-cycle", action="store_true", help="check whether the tracker records a complete cycle (outcome, baseline, one change, acceptance check, outcome log with verdict); exit 1 when incomplete")
    parser.add_argument("--evidence-log", type=Path, metavar="PATH", help="collect.py JSONL log; check every auto: token in evidence cells against it")
    parser.add_argument("--require-fetched", action="store_true", help="warn on active rows whose evidence cites no fetched auto: value (needs --evidence-log)")
    parser.add_argument("--fetched-categories", metavar="LIST", help="comma-separated categories that need fetched evidence (default: all)")
    parser.add_argument("--max-age-days", type=positive_integer, default=7, metavar="N", help="fetched values older than N days are stale (default: 7)")
    parser.add_argument("--allow-relayed", action="store_true", help="accept values an agent relayed with collect.py relay as fetched")
    parser.add_argument("--today", type=date_argument, metavar="YYYY-MM-DD", help="date used for freshness checks (default: today's local date); makes a check repeatable")
    parser.add_argument("--json", action="store_true", help="print a machine-readable report")
    args = parser.parse_args(argv)
    if args.require_fetched and args.evidence_log is None:
        parser.error("--require-fetched needs --evidence-log")
    categories = None
    if args.fetched_categories:
        categories = {name.strip().lower() for name in args.fetched_categories.split(",") if name.strip()}
        unknown = categories - set(CATEGORIES)
        if unknown:
            parser.error("--fetched-categories: unknown {}".format(", ".join(sorted(unknown))))
    try:
        text = args.tracker.read_text(encoding="utf-8-sig")
        evidence = load_evidence_log(args.evidence_log) if args.evidence_log else None
        result = check_cycle(text) if args.check_cycle else None
        try:
            report = summarize(text, args.ceiling, args.top, args.revenue_stage, args.today, evidence,
                               args.require_fetched, categories, args.max_age_days, args.allow_relayed)
        except ValueError:
            if result is None or args.strict or args.revenue_stage is not None or args.diff or evidence is not None:
                raise
            # A missing/invalid baseline remains an incomplete standalone cycle.
            report = {"warnings": [], "revenue_stage": None, "limitations": []}
        if args.diff:
            diff = diff_snapshots(text)
            diff.update(warnings=report["warnings"], revenue_stage=report["revenue_stage"],
                        limitations=report["limitations"])
            report = diff
        if result is not None:
            row_limits = report["limitations"]
            report.update(result)
            report["limitations"] = result["limitations"] + [limit for limit in row_limits if limit not in result["limitations"]]
    except (OSError, UnicodeError, ValueError) as error:
        message = "{}: {}".format(args.tracker, error)
        if args.json:
            print(json.dumps({"status": "error", "exit_code": 2, "errors": [message]}, ensure_ascii=False))
        else:
            print("error: " + message, file=sys.stderr)
        return 2

    incomplete = result is not None and not result["record_complete"]
    code = 1 if incomplete or (args.strict and report["warnings"]) else 0
    status = "incomplete" if incomplete else ("warnings" if report["warnings"] else ("complete" if result else "ok"))
    report.update(source=str(args.tracker), status=status, exit_code=code)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return code
    if result is not None:
        print("record complete:      {}".format("yes" if result["record_complete"] else "no"))
        print("check performed:      {} (as recorded; evidence verification not performed)".format(
            "yes, state: {}".format(result["state"]) if result["check_performed"] else "not recorded"))
        print("outcome supported:    {} (as recorded; the tool cannot authenticate receipts)".format(
            "yes, verdict: passed" if result["outcome_supported_as_recorded"] else "no"))
        for item in result["missing"]:
            print("missing [{}]: {}".format(item["code"], item["message"]))
        print("Limit: " + result["limitations"][0])
        if not args.diff:
            for warning in report["warnings"]:
                print("warning [row {}, line {}]: {}".format(warning["row_id"], warning["line"], warning["message"]))
            return code
    if args.diff:
        for warning in diff["warnings"]:
            print("warning [row {}, line {}]: {}".format(warning["row_id"], warning["line"], warning["message"]))
        if diff["changes"] is None:
            print("diff: only {} snapshot found; append a re-grade snapshot to compare".format(diff["snapshots"]))
            return code
        changes = diff["changes"]
        print("diff:         snapshot {} of {} -> {} of {} ({}, line {})".format(
            diff["from_snapshot"]["index"], diff["snapshots"], diff["to_snapshot"]["index"], diff["snapshots"],
            diff["to_snapshot"]["grade_column"], diff["to_snapshot"]["header_line"]))
        average = diff["average"]
        if average["from"] is not None and average["to"] is not None:
            print("average:      {:.1f} -> {:.1f} ({:+.1f} points)".format(average["from"], average["to"], average["delta"]))
        else:
            print("average:      unavailable in at least one snapshot")
        matched = diff["matched_average"]
        if matched["rows"] and matched["from"] is not None:
            print("matched rows: {:.1f} -> {:.1f} ({:+.1f} points across {} rows present in both snapshots)".format(
                matched["from"], matched["to"], matched["delta"], matched["rows"]))
        if diff["population_changed"]:
            print("note:         the active graded population changed; the overall average is not a like-for-like comparison — read the matched-rows line")
        for change in changes["grade_changes"]:
            delta = " ({:+d})".format(change["delta"]) if change["delta"] is not None else ""
            print("grade:        #{} {}: {} -> {}{}".format(change["id"], change["item"], change["from"], change["to"], delta))
        for change in changes["status_changes"]:
            print("status:       #{} {}: {} -> {}".format(change["id"], change["item"], change["from"], change["to"]))
        for row in changes["added"]:
            print("added:        #{} {} ({})".format(row["id"], row["item"], row["grade"]))
        for row in changes["removed"]:
            print("removed:      #{} {}".format(row["id"], row["item"]))
        for update in changes["text_updates"]:
            print("updated:      #{} {} ({})".format(update["id"], update["item"], ", ".join(update["fields"])))
        if not any(changes[key] for key in changes):
            print("no changes between the last two snapshots")
        print("Limit: " + LIMITATIONS[1])
        return code
    summary = report["summary"]
    snapshot = report["selected_snapshot"]
    print("snapshot:     {} of {} ({}, line {})".format(snapshot["index"], snapshot["total"], snapshot["grade_column"], snapshot["header_line"]))
    if snapshot["total"] > 1:
        print("              latest table only; earlier snapshots are not mixed into this summary")
    print("rows:         {} active, {} inactive".format(summary["active_rows"], summary["inactive_rows"]))
    print("lines graded: {} active ({} ungraded)".format(summary["graded_active_rows"], summary["ungraded_active_rows"]))
    average = summary["active_average"]
    print("average:      {}".format("{:.1f}/100".format(average) if average is not None else "unavailable (no graded active items)"))
    print("low scores:   {} active at or below {}".format(summary["low_scored_active_rows"], args.ceiling))
    if "fetched_evidence_rows" in summary:
        print("fetched:      {} of {} active rows cite a fresh fetched value ({} log records)".format(
            summary["fetched_evidence_rows"], summary["active_rows"], summary["evidence_log_records"]))
    print("status counts: " + ", ".join("{}={}".format(status, count) for status, count in summary["status_counts"].items()))
    print("lowest-scored active candidates — choose by outcome impact:")
    for row in report["candidates"]:
        print("  {:>3}  {}".format(row["grade"], row["item"]))
    if not report["candidates"]:
        print("  none; collect evidence for active ungraded items")
    for warning in report["warnings"]:
        print("warning [row {}, line {}]: {}".format(warning["row_id"], warning["line"], warning["message"]))
    print("Limit: " + LIMITATIONS[0])
    return code


if __name__ == "__main__":
    sys.exit(main())
