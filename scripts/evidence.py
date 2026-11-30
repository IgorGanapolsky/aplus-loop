#!/usr/bin/env python3
"""Validate declared source freshness and optionally run declared evidence commands."""
import argparse
import datetime as dt
import json
import math
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_LIMIT = 4000


def cells(line):
    parts = re.split(r"(?<!\\)\|", line.strip())
    if parts and not parts[0].strip(): parts.pop(0)
    if parts and not parts[-1].strip(): parts.pop()
    return [p.replace(r"\|", "|").strip() for p in parts]


def key(value):
    value = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return {"max_age_days":"max_age", "maximum_age":"max_age", "row":"id", "#":"id",
            "allowed_executable":"allowed_executables", "executable_allowlist":"allowed_executables",
            "allowlist":"allowed_executables"}.get(value, value)


def tables(text):
    lines, found, i = text.splitlines(), [], 0
    while i + 1 < len(lines):
        if "|" not in lines[i] or "|" not in lines[i+1]:
            i += 1; continue
        head, sep = cells(lines[i]), cells(lines[i+1])
        if not head or len(head) != len(sep) or not all(re.fullmatch(r":?-{3,}:?", x.replace(" ", "")) for x in sep):
            i += 1; continue
        keys = [key(x) for x in head]
        if not ({"source", "max_age", "command"} & set(keys)):
            i += 2; continue
        rows, j = [], i + 2
        while j < len(lines) and "|" in lines[j]:
            vals = cells(lines[j])
            if any(vals): rows.append((j+1, vals))
            j += 1
        found.append((i+1, keys, rows)); i = j
    return found


def utc(value):
    return value.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def max_days(value):
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*d\s*", value, re.I)
    if not match: raise ValueError("Max_age must be a non-negative day duration such as 30d")
    result = float(match.group(1))
    if not math.isfinite(result): raise ValueError("Max_age must be finite")
    return result


def root_file(value, root):
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("source path must be relative to the project root")
    path = (root / relative).resolve(strict=True)
    path.relative_to(root.resolve())
    if not path.is_file(): raise ValueError("source must name a file")
    return path


def source_time(source, root):
    if source.startswith("path:"):
        path = root_file(source[5:].strip(), root)
        return dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc), "local mtime"
    if source.startswith("git:"):
        name = source[4:].strip()
        root_file(name, root)
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", "--", name], cwd=root,
                                 capture_output=True, text=True, check=False)
        if tracked.returncode: raise ValueError("git source is not a tracked file")
        result = subprocess.run(["git", "log", "-1", "--format=%cI", "--", name], cwd=root,
                                capture_output=True, text=True, check=False)
        if result.returncode or not result.stdout.strip(): raise ValueError("could not read file's last commit time")
        value = dt.datetime.fromisoformat(result.stdout.strip().replace("Z", "+00:00"))
        return value.astimezone(dt.timezone.utc), "git last commit"
    if source.startswith("url:"):
        match = re.fullmatch(r"url:(\S+?)(?:\s*;\s*updated\s*=\s*(\d{4}-\d{2}-\d{2}))?\s*", source, re.I)
        if not match: raise ValueError("URL source must be url:https://...; updated=YYYY-MM-DD")
        address, declared = match.groups()
        parsed = urlsplit(address)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("URL source must be an absolute http or https URL")
        if not declared: raise ValueError("URL source requires updated=YYYY-MM-DD; no fetch is performed")
        day = dt.date.fromisoformat(declared)
        return dt.datetime.combine(day, dt.time.min, dt.timezone.utc), "declared URL date (not fetched)"
    raise ValueError("source must use path:, git:, or url: prefix")


def clipped(value):
    if isinstance(value, bytes): value = value.decode("utf-8", errors="replace")
    value = value or ""
    return value[:OUTPUT_LIMIT], len(value) > OUTPUT_LIMIT


def evaluate(text, root=PROJECT_ROOT, strict=False, run_commands=False, now=None):
    root = Path(root).resolve()
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
    errors, freshness, commands = [], [], []
    def error(row, code, message): errors.append({"row":row, "code":code, "message":message})
    found = tables(text)
    if not found: error(None, "missing_table", "No Markdown table with Source, Max_age, or Command columns was found")
    for header_line, keys, rows in found:
        idx = {k:i for i,k in enumerate(keys)}
        if ("source" in idx) != ("max_age" in idx): error(header_line, "missing_pair_column", "Source and Max_age columns must be declared together")
        for line, values in rows:
            label = values[idx["id"]] if "id" in idx and idx["id"] < len(values) else str(line)
            label = label or str(line)
            if len(values) != len(keys):
                error(label, "column_count", "row has {} cells; expected {}".format(len(values),len(keys))); continue
            row = dict(zip(keys, values))
            source, limit = row.get("source", "").strip(), row.get("max_age", "").strip()
            if source or limit:
                if not source or not limit:
                    if strict: error(label, "freshness_pair_required", "strict mode requires Source and Max_age together")
                else:
                    try:
                        allowed, updated, basis = max_days(limit), *source_time(source, root)
                        age = (now-updated).total_seconds()
                        if age < -300: raise ValueError("source timestamp is in the future")
                        days = max(0.0, age/86400)
                        freshness.append({"row":label,"source":source,"basis":basis,"last_updated":utc(updated),
                                          "age_days":round(days,3),"max_age_days":allowed,"stale":days>allowed,
                                          "status":"stale" if days>allowed else "fresh"})
                    except (OSError, ValueError, subprocess.SubprocessError) as exc:
                        error(label, "invalid_freshness", str(exc))
            command = row.get("command", "").strip()
            timeout, allow = row.get("timeout", "").strip(), row.get("allowed_executables", "").strip()
            if command:
                record = {"row":label,"command":command,"status":"not_run","passed":False,"exit_code":None,
                          "duration_seconds":None,"timestamp":None,"stdout":"","stderr":"",
                          "stdout_truncated":False,"stderr_truncated":False}
                commands.append(record)
                try:
                    args = shlex.split(command)
                    if not args: raise ValueError("command is empty")
                    exe = args[0]
                    if Path(exe).name != exe or not re.fullmatch(r"[A-Za-z0-9_.+-]+", exe):
                        raise ValueError("command executable must be a simple declared executable name")
                    allowlist = [x.strip() for x in re.split(r"[,;]", allow) if x.strip()]
                    if not allowlist or exe not in allowlist: raise ValueError("command executable is not in the row's declared allowlist")
                    seconds = float(timeout)
                    if not math.isfinite(seconds) or seconds <= 0: raise ValueError("timeout must be positive and finite")
                    record["_args"], record["_timeout"] = args, seconds
                except (ValueError, TypeError) as exc: error(label, "invalid_command", str(exc))
            elif timeout or allow: error(label, "command_fields_without_command", "Timeout and allowlist require a Command")

    valid = not errors
    attempted = False
    if run_commands and valid:
        for result in commands:
            attempted, started = True, time.monotonic()
            result["timestamp"] = utc(dt.datetime.now(dt.timezone.utc))
            try:
                proc = subprocess.run(result.pop("_args"), cwd=root, timeout=result.pop("_timeout"),
                                      capture_output=True, text=True, check=False)
                result["exit_code"] = proc.returncode
                result["stdout"], result["stdout_truncated"] = clipped(proc.stdout)
                result["stderr"], result["stderr_truncated"] = clipped(proc.stderr)
                result["status"] = "passed" if proc.returncode == 0 else "failed"
                result["passed"] = proc.returncode == 0
            except subprocess.TimeoutExpired as exc:
                result["stdout"], result["stdout_truncated"] = clipped(exc.stdout)
                result["stderr"], result["stderr_truncated"] = clipped(exc.stderr)
                result["status"] = "timed_out"
            except OSError as exc:
                result["stderr"], result["stderr_truncated"] = clipped(str(exc))
                result["status"] = "failed_to_start"
            finally: result["duration_seconds"] = round(time.monotonic()-started, 3)
    stale = any(x["stale"] for x in freshness)
    command_failure = attempted and any(not x["passed"] for x in commands)
    return {"status":"command-run+exit" if attempted else ("command-not-run" if commands else "structural-only"),
            "validation_status":"failed" if errors else ("stale" if stale else "clean"),
            "freshness":freshness,"commands":commands,"errors":errors,
            "stale_count":sum(x["stale"] for x in freshness),
            "machine_verified":bool(commands) and attempted and all(x["passed"] for x in commands),
            "exit_code":1 if errors or stale or command_failure else 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tracker", type=Path)
    parser.add_argument("--strict", action="store_true", help="require Source and Max_age as a pair")
    parser.add_argument("--run-commands", action="store_true", help="explicitly opt in to declared commands")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    args = parser.parse_args(argv)
    try:
        report = evaluate(args.tracker.read_text(encoding="utf-8-sig"), strict=args.strict, run_commands=args.run_commands)
        report["tracker"] = str(args.tracker)
    except (OSError, UnicodeError) as exc:
        report = {"status":"structural-only","validation_status":"failed","freshness":[],"commands":[],
                  "errors":[{"row":None,"code":"tracker_read_error","message":str(exc)}],
                  "stale_count":0,"machine_verified":False,"exit_code":2}
    if args.json: print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print("status: {}".format(report["status"]))
        for item in report["freshness"]: print("freshness [{}] {} age={}d max_age={}d".format(item["status"],item["source"],item["age_days"],item["max_age_days"]))
        for item in report["commands"]: print("command [{}] {} exit_code={}".format(item["status"],item["command"],item["exit_code"]))
        for item in report["errors"]: print("error [{}] {}".format(item["code"],item["message"]))
        print("machine_verified: {}".format(report["machine_verified"]))
    return report["exit_code"]


if __name__ == "__main__": sys.exit(main())
