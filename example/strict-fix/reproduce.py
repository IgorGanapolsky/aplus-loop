#!/usr/bin/env python3
"""Check the public strict-diff regression locally, without network or model calls."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent


def run_check(script, diff=False):
    command = [sys.executable, str(script), str(HERE / "VIOLATING.md"),
               "--strict", "--revenue-stage", "zero", "--json"]
    if diff:
        command.append("--diff")
    result = subprocess.run(command, capture_output=True, text=True, timeout=15, check=False)
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise ValueError("checker did not return JSON: {}".format(result.stderr.strip() or error))
    if not isinstance(report, dict):
        raise ValueError("checker report must be an object")
    return result.returncode, report


def has_cap_warning(report):
    return any(isinstance(warning, dict) and warning.get("code") == "revenue_cap"
               for warning in report.get("warnings", []))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--battery", type=Path, default=HERE.parents[1] / "scripts/battery.py",
                        help="checker to exercise (default: this checkout's checker)")
    parser.add_argument("--expect", choices=("fixed", "bug"), default="fixed",
                        help="expected behavior; use bug only with the documented historical version")
    args = parser.parse_args(argv)
    try:
        summary_code, summary = run_check(args.battery)
        diff_code, diff = run_check(args.battery, diff=True)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print("FAIL: {}".format(error), file=sys.stderr)
        return 1
    print("Observed checker exits: summary={}, diff={}".format(summary_code, diff_code))
    summary_rejects = summary_code == 1 and has_cap_warning(summary)
    if args.expect == "bug":
        matched = summary_rejects and diff_code == 0 and diff.get("status") == "ok"
        message = "historical bypass reproduced: strict diff accepted the cap violation"
    else:
        matched = summary_rejects and diff_code == 1 and has_cap_warning(diff)
        message = "strict summary and strict diff both rejected the supplied cap violation"
    print(("PASS: " if matched else "FAIL: expected ") + message)
    print("Scope: this local CLI behavior only; no external evidence or business outcome was checked.")
    return 0 if matched else 1


if __name__ == "__main__":
    sys.exit(main())
