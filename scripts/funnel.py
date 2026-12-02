#!/usr/bin/env python3
"""Score a revenue funnel from the evidence log and name today's one action.

Python 3.8+, standard library only. Reads the append-only log that collect.py
writes, takes the newest record for each stage's metric, and scores every stage
against a target you set in a small JSON spec:

    visitors -> saw pricing -> downloaded -> started checkout -> paid

The first stage is scored as a count against its target; every later stage is
scored as its conversion from the stage before, against a target rate. The
weakest stage is the bottleneck, and the spec's playbook names the action for
it. The action rotates by day, and a bottleneck that has not moved for
--stall-days is flagged as STALLED.

Stretch goal on a stall: a modest goal is met by the first easy tweak, and
more of the same playbook is what stalled the stage. So when STALLED, the
playbook move is paused (kept as `playbook_action`) and `action` becomes a
rethink against a 10x stretch: 10x the count for the first stage, 10x the
conversion rate (at most 100%) for later stages. The stretch is a search goal,
never a grade: scores, targets, the revenue cap and exit codes do not change,
and the operator logs the best result actually measured against it and what
was never verified.

Honesty rules built in:
- A missing or stale number is "unknown", never zero. An unknown stage is the
  bottleneck until its data source is fixed, because a funnel you cannot see
  cannot be worked.
- While the last stage (paid) is zero, the overall score is capped at 39,
  matching RUBRIC.md: activity is not revenue.
- Relayed numbers (copied from a tool by an agent) are labeled as relayed.
- A conversion measured on fewer than min_sample people (default 20) is shown
  but marked thin, and is not picked as the bottleneck: 0 of 1 is noise, and
  the real limit is the volume feeding it.

Exit codes: 0 scored, 1 a stage is unknown or the spec/log is unusable, 2 usage.
"""

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys

REVENUE_CAP = 39
STRETCH_FACTOR = 10


class FunnelError(Exception):
    pass


def parse_time(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def load_spec(path):
    try:
        spec = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise FunnelError("cannot read spec {}: {}".format(path, error))
    stages = spec.get("stages")
    if not isinstance(stages, list) or len(stages) < 2:
        raise FunnelError("spec needs a 'stages' list with at least two stages")
    seen = set()
    for index, stage in enumerate(stages):
        for field in ("id", "label"):
            if not isinstance(stage.get(field), str) or not stage[field]:
                raise FunnelError("stage {} needs a non-empty '{}'".format(index + 1, field))
        metrics = stage.get("metric")
        metrics = [metrics] if isinstance(metrics, str) else metrics
        if not isinstance(metrics, list) or not metrics or not all(isinstance(m, str) and m for m in metrics):
            raise FunnelError("stage {} needs 'metric': a name, or a list tried in order".format(index + 1))
        stage["metrics"] = metrics
        if stage["id"] in seen:
            raise FunnelError("stage id {} is repeated".format(stage["id"]))
        seen.add(stage["id"])
        key = "target" if index == 0 else "target_rate"
        value = stage.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            raise FunnelError("stage {} needs a positive '{}'".format(stage["id"], key))
        if index and value > 1:
            raise FunnelError("stage {} target_rate is a fraction between 0 and 1".format(stage["id"]))
    return spec


def record_id(record):
    """Same id rule as collect.py: SHA-256 of the record without its id, canonical JSON."""
    body = {key: value for key, value in record.items() if key != "id"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def latest_records(log_path):
    latest = {}
    try:
        lines = Path(log_path).read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise FunnelError("cannot read evidence log {}: {}".format(log_path, error))
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            fetched = parse_time(record["fetched_at"])
            metric = record["metric"]
        except (ValueError, KeyError, TypeError):
            raise FunnelError("{} line {} is not an evidence record".format(log_path, number))
        if record.get("id") != record_id(record):
            raise FunnelError("{} line {} was changed after collection (its id does not match)".format(
                log_path, number))
        current = latest.get(metric)
        if current is None or fetched >= parse_time(current["fetched_at"]):
            latest[metric] = record
    return latest


def score_funnel(spec, latest, now, today=None):
    max_age = timedelta(hours=float(spec.get("max_age_hours", 36)))
    min_sample = int(spec.get("min_sample", 20))
    stages, previous = [], None
    for index, stage in enumerate(spec["stages"]):
        # The first metric with a fresh record wins, so a fetched source can replace a relayed one.
        candidates = [latest[m] for m in stage["metrics"] if m in latest]
        fresh = [r for r in candidates if now - parse_time(r["fetched_at"]) <= max_age]
        record = (fresh or candidates or [None])[0]
        row = {"id": stage["id"], "label": stage["label"], "metric": record["metric"] if record else stage["metrics"][0],
               "value": None, "rate": None, "score": None, "state": "unknown", "evidence": None, "kind": None}
        if record is None:
            row["reason"] = "no record for {} in the log".format(" or ".join(stage["metrics"]))
        elif now - parse_time(record["fetched_at"]) > max_age:
            row["reason"] = "newest record is from {}, older than {} hours".format(
                record["fetched_at"], spec.get("max_age_hours", 36))
        else:
            row["value"] = record["value"]
            row["evidence"] = record["id"][:12]
            row["kind"] = record.get("kind", "api")
            row["state"] = "ok"
        if row["state"] == "ok":
            if index == 0:
                row["target"] = stage["target"]
                row["score"] = min(100, int(round(100.0 * row["value"] / stage["target"])))
            elif previous is None or previous["value"] is None:
                row["state"] = "unknown"
                row["reason"] = "the stage before it is unknown"
            else:
                row["target_rate"] = stage["target_rate"]
                rate = (float(row["value"]) / previous["value"]) if previous["value"] else 0.0
                row["rate"] = round(rate, 4)
                row["score"] = min(100, int(round(100.0 * rate / stage["target_rate"])))
                row["thin"] = previous["value"] < min_sample
        stages.append(row)
        previous = row

    unknown = [row for row in stages if row["state"] == "unknown"]
    known = [row["score"] for row in stages if row["score"] is not None]
    # Unknown is never zero: with any stage unknown there is no overall score.
    overall = None if unknown else int(round(sum(known) / len(stages)))
    capped = False
    last = stages[-1]
    if overall is not None and (last["value"] is None or last["value"] <= 0) and overall > REVENUE_CAP:
        overall, capped = REVENUE_CAP, True
    if unknown:
        bottleneck = unknown[0]
    else:
        judged = [row for row in stages if not row.get("thin")]
        bottleneck = min(judged, key=lambda row: row["score"])
    actions = (spec.get("actions") or {}).get(bottleneck["id"]) or []
    if bottleneck["state"] == "unknown":
        action = "Restore the data for '{}': {}".format(bottleneck["label"], bottleneck.get("reason", ""))
    elif actions:
        day = (today or now.date()).toordinal()
        action = actions[day % len(actions)]
    else:
        action = "No playbook entry for '{}'; add one to the spec.".format(bottleneck["id"])
    return {"funnel": spec.get("name", "funnel"), "scored_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "overall": overall, "revenue_capped": capped, "bottleneck": bottleneck["id"],
            "action": action, "stages": stages, "unknown": [row["id"] for row in unknown]}


def stalled(history_path, result, days):
    """True when the bottleneck stage and its value have not changed for `days` days."""
    if not history_path or not Path(history_path).exists():
        return False
    entries = []
    for line in Path(history_path).read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue
    since = parse_time(result["scored_at"]) - timedelta(days=days)
    window = [e for e in entries if e.get("scored_at") and parse_time(e["scored_at"]) <= since]
    if not window:
        return False
    old = window[-1]

    def value_of(entry):
        for row in entry.get("stages", []):
            if row.get("id") == entry.get("bottleneck"):
                return row.get("value")
        return None

    recent = [e for e in entries if parse_time(e["scored_at"]) > since]
    target = value_of(result)
    if target is None or old.get("bottleneck") != result["bottleneck"] or value_of(old) != target:
        return False
    # Every score in between must show the same bottleneck at the same value; a dip and recovery is movement.
    return all(e.get("bottleneck") == result["bottleneck"] and value_of(e) == target for e in recent)


def percent(rate):
    """Two significant digits, so a tiny rate never prints as 0%."""
    value = rate * 100
    return "{:.0f}%".format(value) if value >= 10 else "{:.2g}%".format(value)


def stretch_action(result, factor=STRETCH_FACTOR):
    """The rethink action for a STALLED bottleneck: aim at `factor` times today's number, not at the next tweak."""
    index = next(i for i, row in enumerate(result["stages"]) if row["id"] == result["bottleneck"])
    row = result["stages"][index]
    if index == 0:
        goal = "{} for {} (from {})".format(row["value"] * factor if row["value"] else "at least 1",
                                            row["label"], row["value"])
    else:
        before = result["stages"][index - 1]["value"]
        rate = row["rate"] or 0.0
        if rate >= 1.0:
            # Already at or above the stage before it: a rate cannot stretch, so stretch the count.
            goal = "{} for {} (from {})".format(row["value"] * factor, row["label"], row["value"])
        elif rate:
            stretch = min(rate * factor, 1.0)
            goal = "a {} conversion for {} (from {}; about {} of today's {})".format(
                percent(stretch), row["label"], percent(rate), int(round(stretch * before)), before)
        else:
            goal = "a first conversion for {} (from 0 of {})".format(row["label"], before)
    return ("Stretch goal: {}. The playbook has not moved this stage in {} days, so do not repeat it. "
            "Pick one change of approach that could plausibly get there, not more of the same. "
            "Log the best result actually measured against the stretch, and what was never verified. "
            "The score still uses the real target.").format(goal, result["stall_days"])


def render(result):
    lines = ["{} funnel, scored {}".format(result["funnel"], result["scored_at"]), ""]
    lines.append("| Stage | Value | Conversion | Score | Evidence |")
    lines.append("|---|---|---|---|---|")
    for row in result["stages"]:
        value = "unknown" if row["value"] is None else str(row["value"])
        rate = "" if row["rate"] is None else "{:.1%} (target {:.0%})".format(row["rate"], row["target_rate"])
        if row.get("target") is not None:
            rate = "target {}".format(row["target"])
        score = "unknown" if row["score"] is None else str(row["score"])
        if row.get("thin"):
            score += " (thin sample)"
        evidence = row.get("reason") or "{} {} {}".format(row["metric"], row["kind"], row["evidence"])
        lines.append("| {} | {} | {} | {} | {} |".format(row["label"], value, rate, score, evidence))
    lines.append("")
    overall = "unknown" if result["overall"] is None else "{}/100".format(result["overall"])
    if result["revenue_capped"]:
        overall += " (capped at {}: no paid customer yet)".format(REVENUE_CAP)
    lines.append("Overall: " + overall)
    lines.append("Bottleneck: " + result["bottleneck"])
    if result.get("stalled"):
        lines.append("STALLED: the bottleneck has not moved in {} days. Change the approach, not the volume.".format(
            result["stall_days"]))
        lines.append("Playbook move (paused): " + result["playbook_action"])
    lines.append("Today's action: " + result["action"])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--log", type=Path, default=Path(".aplus/evidence/metrics.jsonl"))
    parser.add_argument("--spec", type=Path, required=True, help="funnel spec JSON (see example/funnel/)")
    parser.add_argument("--history", type=Path, help="append each score here (JSONL) and check for stalls")
    parser.add_argument("--stall-days", type=int, default=7)
    parser.add_argument("--now", help="score as of this UTC time, YYYY-MM-DDTHH:MM:SSZ (for tests)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        now = parse_time(args.now) if args.now else datetime.now(timezone.utc).replace(microsecond=0)
    except ValueError:
        parser.error("--now takes YYYY-MM-DDTHH:MM:SSZ")
    try:
        spec = load_spec(args.spec)
        result = score_funnel(spec, latest_records(args.log), now)
    except FunnelError as error:
        print("error: {}".format(error), file=sys.stderr)
        return 1
    result["stall_days"] = args.stall_days
    result["stalled"] = stalled(args.history, result, args.stall_days)
    # Swap in the stretch before the history append, so the log records what the operator was told to do.
    result["playbook_action"] = result["action"]
    if result["stalled"]:
        result["action"] = stretch_action(result)
    if args.history:
        args.history.parent.mkdir(parents=True, exist_ok=True)
        with args.history.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(result, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2) if args.json else render(result))
    return 1 if result["unknown"] else 0


if __name__ == "__main__":
    sys.exit(main())
