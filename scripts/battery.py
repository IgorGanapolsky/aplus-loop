#!/usr/bin/env python3
"""Validate and summarize the latest A+ Loop Markdown snapshot. Python 3.8+, stdlib only.

Optional Check and Freshness columns declare gates. A Freshness cell either
declares a date (source=...; as-of=...; max-age-days=N, checked offline under
--strict) or names a source to read (json:PATH#key <= 7d, git:PATH <= 36h).
Check commands and json:/git: freshness run only with --run-checks.
"""

import argparse
import hashlib
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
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
            record["_fetched"] = datetime.strptime(record["fetched_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=timezone.utc)
            _evidence_value(record["value"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("evidence log line {}: missing fetched_at or numeric value".format(number))
        records[record["id"][:12]] = record
    return records
STAGE_ORDER = ("zero", "first-dollar", "recurring", "target")


def revenue_from_log(evidence, claimed):
    """Compare a revenue stage with the newest fetched Stripe charge count in collect.py's log."""
    readings = [r for r in (evidence or {}).values()
                if r.get("metric") == "stripe.paid_charges" and r.get("kind") == "api"]
    if not readings:
        raise ValueError("--revenue-from-log: the evidence log has no fetched stripe.paid_charges record; "
                         "run collect.py stripe first")
    latest = max(readings, key=lambda r: r["_fetched"])
    supported = "first-dollar" if latest["value"] > 0 else "zero"
    effective = claimed if claimed is not None else supported
    contradicted = STAGE_ORDER.index(effective) > STAGE_ORDER.index(supported)
    window = latest.get("window") or {}
    return {"record": latest["id"][:12], "fetched_at": latest["fetched_at"], "window": window,
            "paid_charges": latest["value"], "claimed_stage": claimed, "supported_stage": supported,
            "effective_stage": effective, "contradicted": contradicted,
            "message": ("claimed stage {!r} is not supported: Stripe showed {} paid charges from {} to {}, "
                        "which supports {!r} at most".format(effective, latest["value"], window.get("start"),
                                                             window.get("end"), supported)
                        if contradicted else "stage {!r} is consistent with Stripe ({} paid charges)".format(
                            effective, latest["value"]))}


GATE_LIMITATION = ("A passing gate shows the named command exited 0 or the named source was within its age limit "
                   "at run time; it does not show the command tests the right thing.")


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
        elif name.startswith("check"):
            key = "check"
        elif name.startswith("fresh") or name == "max age":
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
        row["check"] = row.get("check", "")
        row["line"] = number
        if row["status"] == "active":
            gate_specs(row)  # Reject malformed gate syntax before anything runs.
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


GOAL_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def _goal_number(value):
    """First numeric value in a goal field ('25 replies, CI count 2026-12-01' -> 25.0)."""
    if value is None:
        return None
    match = GOAL_NUMBER.search(value)
    if not match:
        return None
    return float(match.group(0).replace(",", ""))


def parse_goal(text):
    """Read the last '## Goal' section: a named metric with baseline, current and target.

    Reports progress toward the target from the supplied record. The values are
    read as written; nothing here checks them against a source of truth.
    """
    text = "\n".join(line for _, line in unfenced_lines(text))
    section = _section(text, "Goal")
    if section is None:
        return None
    metric = _field(section, "metric")
    baseline = _field(section, "baseline")
    current = _field(section, "current")
    target = _field(section, "target")
    window = _field(section, "window", "measurement window")
    issues = []

    def need(value, code, message):
        if value is None or is_placeholder(value):
            issues.append({"code": code, "message": message})

    need(metric, "missing_goal_metric", "goal names no metric ('Metric:' line with a real value)")
    need(current, "missing_goal_current", "goal records no current value ('Current:' line with a real value)")
    need(target, "missing_goal_target", "goal records no target ('Target:' line with a real value)")
    baseline_value = _goal_number(baseline)
    current_value = _goal_number(current)
    target_value = _goal_number(target)
    status = "unknown"
    progress = None
    gap = None
    if current_value is not None and target_value is not None:
        lower_is_better = baseline_value is not None and target_value < baseline_value
        if lower_is_better:
            status = "met" if current_value <= target_value else "not met"
            gap = round(current_value - target_value, 4)
        else:
            status = "met" if current_value >= target_value else "not met"
            gap = round(target_value - current_value, 4)
        if baseline_value is not None and baseline_value != target_value:
            span = (baseline_value - target_value) if lower_is_better else (target_value - baseline_value)
            moved = (baseline_value - current_value) if lower_is_better else (current_value - baseline_value)
            progress = round(100.0 * moved / span, 1)
        elif baseline_value is None and not lower_is_better and target_value > 0:
            progress = round(100.0 * current_value / target_value, 1)
    return {"metric": metric, "baseline": baseline, "current": current, "target": target,
            "window": window, "baseline_value": baseline_value, "current_value": current_value,
            "target_value": target_value, "progress_pct": progress, "gap": gap, "status": status,
            "issues": issues}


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
        as_of = date.fromisoformat(fields.get("as-of", ""))
    except ValueError:
        return None, "freshness as-of must be an ISO date (YYYY-MM-DD)"
    if not re.fullmatch(r"\d+", fields.get("max-age-days", "")) or int(fields["max-age-days"]) < 1:
        return None, "freshness max-age-days must be a positive integer"
    return {"source": fields["source"], "as_of": as_of, "max_age_days": int(fields["max-age-days"])}, None


# ---------------------------------------------------------------------------
# Gates: executable evidence (Check column) and freshness (Freshness column).
# Specs are always parsed and validated; nothing executes without --run-checks.
# ---------------------------------------------------------------------------

AGE_UNITS = {"m": 60, "h": 3600, "d": 86400, "w": 604800}
RUNNERS = {"python", "python3", "pytest", "node", "npm", "npx", "pnpm", "yarn", "bun", "deno", "make",
           "bash", "sh", "go", "cargo", "uv", "ruff", "tox", "nox", "curl"}
OUTPUT_TAIL = 2000
FUTURE_SKEW = 3600


def _unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == "`":
        value = value.strip("`").strip()
    return value


def gate_specs(row):
    """Return the row's parsed gates; raise ValueError on malformed syntax."""
    gates = []
    check = row.get("check", "").strip()
    if check and not is_placeholder(check):
        if check.lower().startswith("agents:"):
            target = _unquote(check[len("agents:"):])
            if not target:
                raise ValueError("line {}: 'agents:' check names no AGENTS.md section or command".format(row["line"]))
            gates.append({"kind": "agents", "spec": target})
        else:
            command = _unquote(check)
            try:
                argv = shlex.split(command)
            except ValueError as error:
                raise ValueError("line {}: check command cannot be parsed: {}".format(row["line"], error))
            if not argv:
                raise ValueError("line {}: check command is empty".format(row["line"]))
            gates.append({"kind": "check", "spec": command})
    fresh = row.get("freshness", "").strip()
    if is_freshness_gate(fresh):
        gates.append(dict(parse_freshness_gate(_unquote(fresh), row["line"]), kind="freshness", spec=_unquote(fresh)))
    return gates


def is_freshness_gate(value):
    """True for a json:/git: freshness cell; other cells use the declared as-of format."""
    return bool(re.match(r"(json|git):", _unquote(value)))


def parse_freshness_gate(spec, line):
    match = re.fullmatch(r"(json|git):(.+?)\s*<=\s*(\d+)\s*([mhdw])", spec.strip())
    if not match:
        raise ValueError("line {}: freshness must look like 'json:PATH#key.path <= 7d' or 'git:PATH <= 36h' "
                         "(units m, h, d, w)".format(line))
    source, target, amount, unit = match.groups()
    max_age = int(amount) * AGE_UNITS[unit]
    if max_age < 1:
        raise ValueError("line {}: freshness limit must be positive".format(line))
    if source == "json":
        path, hash_mark, key = target.partition("#")
        if not hash_mark or not path.strip() or not key.strip():
            raise ValueError("line {}: json freshness needs PATH#key (for example data.json#generated_at)".format(line))
        return {"source": "json", "path": path.strip(), "key": key.strip(), "max_age_seconds": max_age,
                "limit": amount + unit}
    return {"source": "git", "path": target.strip(), "key": None, "max_age_seconds": max_age, "limit": amount + unit}


def parse_timestamp(value):
    """Parse an ISO 8601 date or date-time; a bare date counts as 00:00 UTC."""
    if not isinstance(value, str):
        raise ValueError("timestamp must be a string, found {}".format(type(value).__name__))
    text = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        text += "T00:00:00+00:00"
    text = re.sub(r"[Zz]$", "+00:00", text)
    text = re.sub(r"(\.\d{6})\d+", r"\1", text)  # Python 3.8 accepts at most microseconds.
    text = re.sub(r"\.(\d{1,5})(?=[+-]|$)", lambda m: "." + m.group(1).ljust(6, "0"), text)
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("not an ISO 8601 timestamp: {!r}".format(value))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def human_age(seconds):
    if abs(seconds) >= 86400:
        return "{:.1f} days".format(seconds / 86400)
    if abs(seconds) >= 3600:
        return "{:.1f} hours".format(seconds / 3600)
    return "{:.0f} minutes".format(seconds / 60)


def _inside(root, relative):
    path = (root / relative).resolve()
    if path != root.resolve() and root.resolve() not in path.parents:
        raise ValueError("path escapes the project root: {}".format(relative))
    return path


def freshness_time(gate, root):
    if gate["source"] == "json":
        path = _inside(root, gate["path"])
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        value = data
        for part in gate["key"].split("."):
            if isinstance(value, dict) and part in value:
                value = value[part]
            elif isinstance(value, list) and re.fullmatch(r"\d+", part) and int(part) < len(value):
                value = value[int(part)]
            else:
                raise ValueError("{} has no key {!r}".format(gate["path"], gate["key"]))
        return parse_timestamp(value), "{}#{} = {}".format(gate["path"], gate["key"], value)
    _inside(root, gate["path"])
    shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=str(root),
                             capture_output=True, text=True, check=False)
    if shallow.returncode != 0:
        raise ValueError("not a git repository: {}".format(root))
    if shallow.stdout.strip() == "true":
        raise ValueError("shallow clone: the last commit time of a path is unreliable; "
                         "use full history (actions/checkout fetch-depth: 0)")
    result = subprocess.run(["git", "log", "-1", "--format=%cI", "--", gate["path"]], cwd=str(root),
                            capture_output=True, text=True, check=False)
    stamp = result.stdout.strip()
    if result.returncode != 0 or not stamp:
        raise ValueError("no commit touches {}".format(gate["path"]))
    return parse_timestamp(stamp), "last commit touching {} at {}".format(gate["path"], stamp)


def github_slug(heading):
    slug = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return slug.replace(" ", "-")


def agents_sections(text):
    """Map heading slug -> (heading text, section body incl. subsections, level) for an AGENTS.md file."""
    sections = {}
    matches = list(re.finditer(r"^(#{1,6})\s+(.+?)\s*#*\s*$", text, re.M))
    for index, match in enumerate(matches):
        level = len(match.group(1))
        end = len(text)
        for later in matches[index + 1:]:
            if len(later.group(1)) <= level:
                end = later.start()
                break
        sections.setdefault(github_slug(match.group(2)), (match.group(2), text[match.end():end], level))
    return sections


def code_spans(text):
    spans = [span.strip() for span in re.findall(r"(?<!`)`([^`\n]+)`(?!`)", text)]
    spans += [line.strip() for block in re.findall(r"^```[^\n]*\n(.*?)^```", text, re.M | re.S)
              for line in block.splitlines() if line.strip() and not line.strip().startswith("#")]
    return spans


def runnable(command):
    try:
        argv = shlex.split(command)
    except ValueError:
        return False
    if not argv:
        return False
    first = argv[0]
    if not first.startswith("./"):
        first = Path(first).name
    if "=" in first and not first.startswith("./"):
        return False
    return first in RUNNERS or first.startswith("./") or bool(re.fullmatch(r"python3\.\d+", first))


def resolve_agents(spec, agents_path):
    """Resolve an agents: gate to (command, section heading) from the repo's own AGENTS.md."""
    if agents_path is None or not agents_path.is_file():
        raise ValueError("AGENTS.md not found at {}; pass --agents PATH".format(agents_path))
    text = agents_path.read_text(encoding="utf-8-sig")
    sections = agents_sections(text)
    if spec.startswith("#"):
        slug = github_slug(spec[1:])
        if slug not in sections:
            raise ValueError("{} has no section #{} (the rule was renamed or removed)".format(agents_path.name, slug))
        heading, body, _ = sections[slug]
        commands = []
        for span in code_spans(body):
            if runnable(span) and span not in commands:
                commands.append(span)
        if len(commands) != 1:
            raise ValueError("{} section '{}' names {} runnable commands{}; pin one with agents:`<command>`".format(
                agents_path.name, heading, len(commands), (": " + "; ".join(commands)) if commands else ""))
        return commands[0], heading
    owners = [(level, heading) for heading, body, level in sections.values() if spec in code_spans(body)]
    if owners:
        return spec, max(owners)[1]  # The most specific (deepest) section that names it.
    if spec in code_spans(text):
        return spec, "(preamble)"
    raise ValueError("{} no longer names `{}`; update the tracker or the rule".format(agents_path.name, spec))


def run_command(command, root, timeout):
    """Run one gate command in its own process group; on timeout, stop the whole group."""
    started = time.monotonic()
    isolate = ({"start_new_session": True} if os.name == "posix"
               else {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)})
    try:
        process = subprocess.Popen(shlex.split(command), cwd=str(root), stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, **isolate)
    except FileNotFoundError as error:
        return False, "command not found: {}".format(error.filename or command), None, time.monotonic() - started
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_group(process)
        process.communicate()
        return False, "timed out after {}s".format(timeout), None, time.monotonic() - started
    output = (stdout or "") + (stderr or "")
    detail = "exit {}".format(process.returncode)
    if process.returncode != 0 and output.strip():
        detail += ": " + output.strip()[-OUTPUT_TAIL:]
    return process.returncode == 0, detail, process.returncode, time.monotonic() - started


def stop_group(process):
    """Kill a timed-out command and every process it started (POSIX process group)."""
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
            return
        except (ProcessLookupError, PermissionError):
            pass
    process.kill()


def run_gates(rows, root, now, timeout, agents_path):
    results = []
    for row in rows:
        if row["status"] != "active":
            continue
        for gate in gate_specs(row):
            entry = {"row_id": row["id"], "item": row["item"], "line": row["line"],
                     "kind": gate["kind"], "spec": gate["spec"]}
            try:
                if gate["kind"] == "freshness":
                    stamp, source = freshness_time(gate, root)
                    age = (now - stamp).total_seconds()
                    entry.update(observed=stamp.isoformat(), age_seconds=round(age), max_age_seconds=gate["max_age_seconds"])
                    if age < -FUTURE_SKEW:
                        entry.update(passed=False, detail="{} is in the future".format(source))
                    elif age > gate["max_age_seconds"]:
                        entry.update(passed=False, detail="STALE: {} is {} old; limit {}".format(
                            source, human_age(age), gate["limit"]))
                    else:
                        entry.update(passed=True, detail="{} is {} old; limit {}".format(
                            source, human_age(max(age, 0)), gate["limit"]))
                else:
                    command = gate["spec"]
                    if gate["kind"] == "agents":
                        command, heading = resolve_agents(gate["spec"], agents_path)
                        entry.update(command=command, rule_source="{} § {}".format(agents_path.name, heading))
                    passed, detail, code, seconds = run_command(command, root, timeout)
                    entry.update(passed=passed, detail=detail, exit_code=code, seconds=round(seconds, 2))
            except (OSError, ValueError) as error:
                entry.update(passed=False, detail=str(error))
            results.append(entry)
    return results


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
        elif now - record["_fetched"] > timedelta(days=max_age_days):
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
    today = today or date.today()
    active = [row for row in rows if row["status"] == "active"]
    graded = [row for row in active if row["grade"] is not None]
    warnings = []

    def warn(row, code, message):
        warnings.append({"row_id": row["id"], "line": row["line"], "code": code, "message": message})

    now = now or datetime.now(timezone.utc)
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
        gate, problem = (None, None) if is_freshness_gate(row["freshness"]) else parse_freshness(row["freshness"])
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
        "gates_declared": sum(len(gate_specs(row)) for row in active),
    }
    if evidence is not None:
        summary["fetched_evidence_rows"] = fetched_rows
        summary["evidence_log_records"] = len(evidence)
    return {"selected_snapshot": snapshot, "rows": rows, "summary": summary,
            "candidates": sorted(graded, key=lambda row: (row["grade"], row["id"]))[:top],
            "revenue_stage": revenue_stage, "warnings": warnings,
            "limitations": LIMITATIONS + ([EVIDENCE_LIMITATION] if evidence is not None else [])}


TIMESTAMP = re.compile(
    r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})"
    r"(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?\s*(Z|[+-]\d{2}:?\d{2})?)?(?![\d])")
BARE_DATE_MARK = 1  # microsecond marker: the evidence gave a date without a time
FACT_REF = re.compile(r"\bfact:([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)")


def machine_timestamp(value):
    """Strict ISO 8601 value from a machine field (facts file); None when missing or invalid."""
    try:
        return parse_timestamp(value)
    except ValueError:
        return None


def _timestamp_from_match(match):
    year, month, day, hour, minute, second, zone = match.groups()
    try:
        if hour is None:
            # A bare date is treated as observed at the end of that UTC day.
            return datetime(int(year), int(month), int(day), 23, 59, 59, BARE_DATE_MARK, tzinfo=timezone.utc)
        moment = datetime(int(year), int(month), int(day), int(hour), int(minute), int(second or 0))
    except ValueError:
        return None
    offset = timedelta(0)
    if zone and zone != "Z":
        sign = -1 if zone[0] == "-" else 1
        digits = zone[1:].replace(":", "")
        offset = sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:]))
    return (moment - offset).replace(tzinfo=timezone.utc)


def latest_timestamp(text):
    """Return the most recent date or datetime mentioned in text, or None."""
    found = [_timestamp_from_match(match) for match in TIMESTAMP.finditer(str(text or ""))]
    found = [moment for moment in found if moment is not None]
    return max(found) if found else None


def _iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ") if moment else None


def _age_hours(moment, now):
    return round((now - moment).total_seconds() / 3600.0, 1)


def _is_future(observed, now):
    """More than an hour ahead of the check time; a bare date of today or earlier is never future."""
    return observed - now > timedelta(hours=1) and not (
        observed.microsecond == BARE_DATE_MARK and observed.date() <= now.date()
    )


def check_freshness(rows, max_age_hours, now, facts=None):
    """Fail active rows whose newest evidence date is missing, in the future, or older than the limit.

    A row that cites ``fact:NAME`` is as fresh as the newest observation of those facts,
    so machine-refreshed rows never need hand re-dating.
    """
    failures, results = [], []
    for row in rows:
        if row["status"] != "active":
            continue
        candidates = [latest_timestamp(row["evidence"])]
        for name in FACT_REF.findall(row["evidence"]):
            fact = (facts or {}).get(name)
            if fact and fact.get("observed_at"):
                candidates.append(machine_timestamp(fact["observed_at"]))
        candidates = [value for value in candidates if value is not None]
        observed = max(candidates) if candidates else None
        entry = {"row_id": row["id"], "item": row["item"], "observed_at": _iso(observed),
                 "age_hours": _age_hours(observed, now) if observed else None}
        if observed is None:
            entry["status"] = "undated"
            failures.append({"row_id": row["id"], "line": row["line"], "code": "undated_evidence",
                             "message": "evidence has no observation date, so its age cannot be checked"})
        elif _is_future(observed, now):
            entry["status"] = "future"
            failures.append({"row_id": row["id"], "line": row["line"], "code": "future_evidence",
                             "message": "newest evidence date {} is after the check time {}".format(_iso(observed), _iso(now))})
        elif now - observed > timedelta(hours=max_age_hours):
            entry["status"] = "stale"
            failures.append({"row_id": row["id"], "line": row["line"], "code": "stale_evidence",
                             "message": "newest evidence is {:.1f}h old (limit {}h); re-check the source".format(
                                 entry["age_hours"], max_age_hours)})
        else:
            entry["status"] = "fresh"
        results.append(entry)
    return results, failures


def _number(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    return None


def load_facts(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("facts"), dict):
        raise ValueError("facts file must be a JSON object with a 'facts' object")
    facts = {}
    for name, raw in data["facts"].items():
        entry = raw if isinstance(raw, dict) else {"value": raw}
        facts[str(name)] = {"value": _number(entry.get("value")), "unit": entry.get("unit"),
                            "observed_at": entry.get("observed_at") or data.get("generated_at"),
                            "source": entry.get("source") or data.get("source")}
    checks = data.get("checks", [])
    goal = data.get("goal")
    if not isinstance(checks, list) or (goal is not None and not isinstance(goal, dict)):
        raise ValueError("facts file 'checks' must be a list and 'goal' an object")
    return {"generated_at": data.get("generated_at"), "source": data.get("source"),
            "facts": facts, "checks": checks, "goal": goal}


def verify_facts(rows, facts_doc, now, max_age_hours=None):
    """Compare machine-collected facts: freshness, cross-source checks, row references and the goal."""
    facts = facts_doc["facts"]
    failures, check_results, row_refs = [], [], []

    def fail(code, message, **extra):
        failure = {"code": code, "message": message}
        failure.update(extra)
        failures.append(failure)

    generated = machine_timestamp(facts_doc["generated_at"])
    if generated is None:
        fail("facts_undated", "facts file has no valid generated_at timestamp")
    elif max_age_hours is not None and now - generated > timedelta(hours=max_age_hours):
        fail("facts_stale", "facts were generated {:.1f}h ago (limit {}h)".format(_age_hours(generated, now), max_age_hours))
    if generated is not None and _is_future(generated, now):
        fail("facts_future", "facts generated_at {} is after the check time {}".format(_iso(generated), _iso(now)))
    for name, fact in sorted(facts.items()):
        if not fact["observed_at"]:
            continue
        observed = machine_timestamp(fact["observed_at"])
        if observed is None:
            fail("fact_undated", "fact {} has an invalid observed_at {!r}".format(name, fact["observed_at"]), fact=name)
        elif _is_future(observed, now):
            fail("fact_future", "fact {} observed_at {} is after the check time {}".format(
                name, _iso(observed), _iso(now)), fact=name)
        elif max_age_hours is not None and now - observed > timedelta(hours=max_age_hours):
            fail("fact_stale", "fact {} was observed {:.1f}h ago (limit {}h)".format(
                name, _age_hours(observed, now), max_age_hours), fact=name)

    for check in facts_doc["checks"]:
        if not isinstance(check, dict):
            raise ValueError("each check must be an object")
        name = str(check.get("name") or "{} vs {}".format(check.get("left"), check.get("right")))
        left, right = facts.get(str(check.get("left"))), facts.get(str(check.get("right")))
        tolerance = _number(check.get("tolerance"))
        tolerance = 0.0 if tolerance is None else abs(tolerance)
        result = {"name": name, "left": check.get("left"), "right": check.get("right"), "tolerance": tolerance}
        if left is None or right is None or left["value"] is None or right["value"] is None:
            result.update(verdict="unknown", delta=None)
            fail("check_unknown", "{}: a compared fact is missing or has no numeric value".format(name), check=name)
        else:
            raw_delta = left["value"] - right["value"]
            delta = round(raw_delta, 6)
            result.update(delta=delta, left_value=left["value"], right_value=right["value"])
            if abs(raw_delta) > tolerance:
                result["verdict"] = "contradicted"
                fail("check_contradicted", "{}: {} - {} = {:+.2f}, beyond tolerance {:.2f}".format(
                    name, check.get("left"), check.get("right"), delta, tolerance), check=name)
            else:
                result["verdict"] = "supported"
        check_results.append(result)

    for row in rows:
        if row["status"] != "active":
            continue
        for name in FACT_REF.findall(row["evidence"]):
            fact = facts.get(name)
            value = fact["value"] if fact else None
            row_refs.append({"row_id": row["id"], "fact": name, "value": value})
            if value is None:
                fail("fact_missing", "row {} cites fact:{} but the facts file has no numeric value for it".format(
                    row["id"], name), row_id=row["id"], line=row["line"])

    goal_result = None
    goal = facts_doc["goal"]
    if goal is not None:
        fact = facts.get(str(goal.get("fact")))
        value = fact["value"] if fact else None
        target = _number(goal.get("target"))
        goal_result = {"name": goal.get("name") or goal.get("fact"), "fact": goal.get("fact"),
                       "unit": goal.get("unit") or (fact or {}).get("unit"), "value": value, "target": target}
        if value is None or target is None:
            goal_result["status"] = "unknown"
            fail("goal_unknown", "goal {} has no measured value or target".format(goal_result["name"]))
        else:
            goal_result.update(status="met" if value >= target else "not met",
                               gap=round(target - value, 2) if value < target else 0.0,
                               progress_pct=round(100.0 * value / target, 1) if target else None)
    return {"facts_source": facts_doc["source"], "generated_at": facts_doc["generated_at"],
            "checks": check_results, "row_facts": row_refs, "goal": goal_result, "failures": failures}


def max_age(value):
    try:
        result = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive number of hours")
    if not math.isfinite(result) or result <= 0:
        raise argparse.ArgumentTypeError("must be a positive number of hours")
    return result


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
        return date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an ISO date (YYYY-MM-DD)")


def print_gates(gates):
    passed = sum(gate["passed"] for gate in gates)
    print("gates:        {} of {} passed".format(passed, len(gates)))
    for gate in gates:
        label = gate["kind"] if gate["kind"] != "agents" else "agents ({})".format(gate.get("rule_source", "AGENTS.md"))
        detail = gate["detail"].replace("\n", "\n                ")
        print("  {} [row {}] {} {}: {}".format("PASS" if gate["passed"] else "FAIL", gate["row_id"], label,
                                              gate.get("command", gate["spec"]), detail))


def iso_now(value):
    if not re.search(r"\d[T ]\d{2}:\d{2}", str(value)):
        raise argparse.ArgumentTypeError("must be an ISO datetime with a time, such as 2026-11-30T17:00:00Z")
    try:
        return parse_timestamp(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error))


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
    parser.add_argument("--revenue-from-log", action="store_true", help="take the revenue stage from the newest fetched stripe.paid_charges record in --evidence-log; exit 1 when --revenue-stage claims more than it supports")
    parser.add_argument("--allow-relayed", action="store_true", help="accept values an agent relayed with collect.py relay as fetched")
    parser.add_argument("--today", type=date_argument, metavar="YYYY-MM-DD", help="date used for freshness checks (default: today's local date); makes a check repeatable")
    parser.add_argument("--run-checks", action="store_true", help="execute each active row's Check command and evaluate its json:/git: Freshness limit; exit 1 if any gate fails. Commands run with your permissions, without a shell")
    parser.add_argument("--root", type=Path, default=Path("."), metavar="DIR", help="project root for gate commands and paths (default: current directory)")
    parser.add_argument("--agents", type=Path, metavar="PATH", help="AGENTS.md used by agents: checks (default: ROOT/AGENTS.md)")
    parser.add_argument("--check-timeout", type=positive_integer, default=300, metavar="SECONDS", help="per-command timeout for --run-checks (default: 300)")
    parser.add_argument("--now", type=iso_now, metavar="ISO", help="evaluate json:/git: freshness and --max-age-hours at this ISO 8601 time instead of the clock (for reproducible checks)")
    parser.add_argument("--json", action="store_true", help="print a machine-readable report")
    parser.add_argument("--max-age-hours", type=max_age, metavar="H", help="fail active rows (and supplied facts) whose newest evidence date is older than H hours")
    parser.add_argument("--facts", type=Path, metavar="FILE", help="JSON facts collected by a script from the system of record; fail contradicted checks, unknown values and rows citing missing fact:NAME")
    args = parser.parse_args(argv)
    now = args.now or datetime.now(timezone.utc)
    if args.require_fetched and args.evidence_log is None:
        parser.error("--require-fetched needs --evidence-log")
    if args.revenue_from_log and not args.evidence_log:
        parser.error("--revenue-from-log needs --evidence-log")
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
        revenue = revenue_from_log(evidence, args.revenue_stage) if args.revenue_from_log else None
        stage = revenue["effective_stage"] if revenue else args.revenue_stage
        try:
            report = summarize(text, args.ceiling, args.top, stage, args.today, evidence,
                               args.require_fetched, categories, args.max_age_days, args.allow_relayed)
        except ValueError:
            if result is None or args.strict or stage is not None or args.diff or evidence is not None:
                raise
            # A missing/invalid baseline remains an incomplete standalone cycle.
            report = {"warnings": [], "revenue_stage": None, "limitations": []}
        latest_rows = report.get("rows")
        if args.diff:
            diff = diff_snapshots(text)
            diff.update(warnings=report["warnings"], revenue_stage=report["revenue_stage"],
                        limitations=report["limitations"])
            report = diff
        goal = parse_goal(text)
        if goal is not None:
            report["goal"] = goal
        gates = None
        if args.run_checks:
            if latest_rows is None:
                raise ValueError("--run-checks needs a valid tracker table")
            now = args.now or datetime.now(timezone.utc)
            agents = args.agents if args.agents is not None else args.root / "AGENTS.md"
            gates = run_gates(latest_rows, args.root, now, args.check_timeout, agents)
            report["gates"] = gates
            report["evaluated_at"] = now.isoformat()
            report["limitations"] = list(report["limitations"]) + [GATE_LIMITATION]
        if result is not None:
            row_limits = report["limitations"]
            report.update(result)
            report["limitations"] = result["limitations"] + [limit for limit in row_limits if limit not in result["limitations"]]
        verification_failures = []
        if args.max_age_hours is not None or args.facts is not None:
            rows, _ = parse_tracker(text)
            facts_doc = load_facts(args.facts) if args.facts is not None else None
            if args.max_age_hours is not None:
                freshness, stale = check_freshness(rows, args.max_age_hours, now,
                                                   facts_doc["facts"] if facts_doc else None)
                report["freshness"] = {"max_age_hours": args.max_age_hours, "checked_at": _iso(now), "rows": freshness}
                verification_failures += stale
            if args.facts is not None:
                report["verification"] = verify_facts(rows, facts_doc, now, args.max_age_hours)
                verification_failures += report["verification"]["failures"]
            report["verification_failures"] = verification_failures
    except (OSError, UnicodeError, ValueError) as error:
        message = "{}: {}".format(args.tracker, error)
        if args.json:
            print(json.dumps({"status": "error", "exit_code": 2, "errors": [message]}, ensure_ascii=False))
        else:
            print("error: " + message, file=sys.stderr)
        return 2

    incomplete = result is not None and not result["record_complete"]
    failed_gates = [gate for gate in (gates or []) if not gate["passed"]]
    contradicted = bool(revenue and revenue["contradicted"])
    goal_issues = (report.get("goal") or {}).get("issues") or []
    code = 1 if (incomplete or contradicted or failed_gates
                 or (args.strict and (report["warnings"] or goal_issues)) or verification_failures) else 0
    status = ("gate_failed" if failed_gates else "incomplete" if incomplete
              else "verification_failed" if verification_failures
              else "contradicted" if contradicted
              else ("warnings" if (report["warnings"] or goal_issues) else ("complete" if result else "ok")))
    report.update(source=str(args.tracker), status=status, exit_code=code)
    if revenue:
        report["revenue_from_log"] = revenue
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return code
    if revenue:
        print("revenue:      {} (record {}, fetched {})".format(
            revenue["message"], revenue["record"], revenue["fetched_at"]))
    if gates is not None:
        print_gates(gates)
    print_verification(report)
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
    if summary["gates_declared"] and gates is None:
        print("gates:        {} declared, not run (pass --run-checks to execute them)".format(summary["gates_declared"]))
    print("lowest-scored active candidates — choose by outcome impact:")
    for row in report["candidates"]:
        print("  {:>3}  {}".format(row["grade"], row["item"]))
    if not report["candidates"]:
        print("  none; collect evidence for active ungraded items")
    for warning in report["warnings"]:
        print("warning [row {}, line {}]: {}".format(warning["row_id"], warning["line"], warning["message"]))
    print("Limit: " + LIMITATIONS[0])
    return code


def print_verification(report):
    freshness = report.get("freshness")
    if freshness:
        counts = {}
        for entry in freshness["rows"]:
            counts[entry["status"]] = counts.get(entry["status"], 0) + 1
        print("freshness:    {} (limit {}h at {})".format(
            ", ".join("{}={}".format(key, value) for key, value in sorted(counts.items())) or "no active rows",
            freshness["max_age_hours"], freshness["checked_at"]))
    verification = report.get("verification")
    if verification:
        print("facts:        {} (generated {})".format(verification["facts_source"] or "unnamed source", verification["generated_at"]))
        for check in verification["checks"]:
            delta = "" if check["delta"] is None else " delta {:+.2f}, tolerance {:.2f}".format(check["delta"], check["tolerance"])
            print("check:        {}: {}{}".format(check["name"], check["verdict"], delta))
        goal = verification["goal"]
        if goal:
            if goal["status"] == "unknown":
                print("goal:         {}: unknown (no measured value)".format(goal["name"]))
            else:
                print("goal:         {}: {:.2f} of {:.2f} {} ({})".format(
                    goal["name"], goal["value"], goal["target"], goal["unit"] or "", goal["status"]))
    goal = report.get("goal")
    if goal:
        if goal["status"] == "unknown":
            print("goal:         {}: unknown (no measured current/target value)".format(
                goal["metric"] or "(unnamed metric)"))
        else:
            line = "goal:         {}: {:g} of {:g} ({})".format(
                goal["metric"] or "(unnamed metric)", goal["current_value"], goal["target_value"], goal["status"])
            if goal["progress_pct"] is not None:
                line += ", {:g}% of the way".format(goal["progress_pct"])
                if goal["baseline_value"] is not None:
                    line += " from baseline {:g}".format(goal["baseline_value"])
            print(line)
        for issue in goal["issues"]:
            print("goal issue [{}]: {}".format(issue["code"], issue["message"]))
    for failure in report.get("verification_failures", []):
        where = " [row {}]".format(failure["row_id"]) if "row_id" in failure else ""
        print("FAIL [{}]{}: {}".format(failure["code"], where, failure["message"]))


if __name__ == "__main__":
    sys.exit(main())
