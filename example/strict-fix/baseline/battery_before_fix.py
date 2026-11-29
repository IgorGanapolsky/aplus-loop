#!/usr/bin/env python3
"""Validate and summarize the latest A+ Loop Markdown snapshot. Python 3.8+, stdlib only."""

import argparse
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
        else:
            continue
        if key in result:
            return None
        result[key] = index
    return result if {"id", "item", "grade"} <= set(result) else None


def snapshots(text):
    """Find tables outside fenced code; validate only the selected snapshot's rows."""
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
    return {"snapshots": len(tables), "from_snapshot": old_info, "to_snapshot": new_info,
            "average": {"from": old_average, "to": new_average,
                        "delta": (round(new_average - old_average, 1)) if None not in (old_average, new_average) else None},
            "changes": {"grade_changes": grade_changes, "status_changes": status_changes,
                        "added": [new_by_id[i] for i in sorted(set(new_by_id) - set(old_by_id))],
                        "removed": [old_by_id[i] for i in sorted(set(old_by_id) - set(new_by_id))],
                        "text_updates": text_updates}}


def is_placeholder(value):
    normalized = value.strip().lower()
    return (normalized in UNKNOWN or normalized in {"none", "null"}
            or bool(re.match(r"^(todo|tbd|placeholder|not checked)\b", normalized))
            or bool(re.fullmatch(r"<[^>]+>|\[[^]]+\]", normalized)))


def summarize(text, ceiling=19, top=5, revenue_stage=None):
    rows, snapshot = parse_tracker(text)
    active = [row for row in rows if row["status"] == "active"]
    graded = [row for row in active if row["grade"] is not None]
    warnings = []

    def warn(row, code, message):
        warnings.append({"row_id": row["id"], "line": row["line"], "code": code, "message": message})

    for row in active:
        if row["grade"] is None:
            warn(row, "missing_grade", "active item is ungraded; it is excluded from the average")
        if is_placeholder(row["evidence"]):
            warn(row, "missing_evidence", "active item needs evidence; empty or placeholder text is insufficient")
        if is_placeholder(row["next_action"]):
            warn(row, "missing_next_action", "active item needs a next action")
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
    return {"selected_snapshot": snapshot, "rows": rows, "summary": summary,
            "candidates": sorted(graded, key=lambda row: (row["grade"], row["id"]))[:top],
            "revenue_stage": revenue_stage, "warnings": warnings, "limitations": LIMITATIONS}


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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, epilog="Exit codes: 0 summary, 1 strict validation warnings, 2 input/usage error.")
    parser.add_argument("tracker", type=Path, help="Markdown tracker to read; the last recognized snapshot is selected")
    parser.add_argument("--ceiling", type=score_threshold, default=19, metavar="N", help="low-score summary threshold, independent of revenue caps (default: 19)")
    parser.add_argument("--top", type=positive_integer, default=5, metavar="N", help="number of lowest-scored active candidates (default: 5)")
    parser.add_argument("--revenue-stage", choices=tuple(REVENUE_CAPS), help="apply category-specific rubric caps using the supplied revenue stage")
    parser.add_argument("--strict", action="store_true", help="return exit 1 if active items have validation warnings")
    parser.add_argument("--diff", action="store_true", help="compare the last two snapshots instead of summarizing the latest")
    parser.add_argument("--json", action="store_true", help="print a machine-readable report")
    args = parser.parse_args(argv)
    if args.diff:
        try:
            diff = diff_snapshots(args.tracker.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, ValueError) as error:
            message = "{}: {}".format(args.tracker, error)
            if args.json:
                print(json.dumps({"status": "error", "exit_code": 2, "errors": [message]}, ensure_ascii=False))
            else:
                print("error: " + message, file=sys.stderr)
            return 2
        diff.update(source=str(args.tracker), status="ok", exit_code=0)
        if args.json:
            print(json.dumps(diff, ensure_ascii=False, indent=2))
            return 0
        if diff["changes"] is None:
            print("diff: only {} snapshot found; append a re-grade snapshot to compare".format(diff["snapshots"]))
            return 0
        changes = diff["changes"]
        print("diff:         snapshot {} of {} -> {} of {} ({}, line {})".format(
            diff["from_snapshot"]["index"], diff["snapshots"], diff["to_snapshot"]["index"], diff["snapshots"],
            diff["to_snapshot"]["grade_column"], diff["to_snapshot"]["header_line"]))
        average = diff["average"]
        if average["from"] is not None and average["to"] is not None:
            print("average:      {:.1f} -> {:.1f} ({:+.1f} points)".format(average["from"], average["to"], average["delta"]))
        else:
            print("average:      unavailable in at least one snapshot")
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
        return 0
    try:
        report = summarize(args.tracker.read_text(encoding="utf-8-sig"), args.ceiling, args.top, args.revenue_stage)
    except (OSError, UnicodeError, ValueError) as error:
        message = "{}: {}".format(args.tracker, error)
        if args.json:
            print(json.dumps({"status": "error", "exit_code": 2, "errors": [message]}, ensure_ascii=False))
        else:
            print("error: " + message, file=sys.stderr)
        return 2

    code = 1 if args.strict and report["warnings"] else 0
    report.update(source=str(args.tracker), status="warnings" if report["warnings"] else "ok", exit_code=code)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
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

