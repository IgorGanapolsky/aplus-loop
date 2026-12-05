"""Goal section (## Goal) contract tests."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "battery.py"
HEADER = "| # | Item | Grade | Evidence | Next move | Category | Status |\n|---|---|---|---|---|---|---|\n"
ROW = "| 1 | Reply speed | 45 | inbox export 2026-12-01 | Keep the triage template | operations | active |\n"

GOAL = """
## Goal

- Metric: median hours to first reply
- Baseline: 9.5, inbox export 2026-11-01
- Current: 5.5, inbox export 2026-12-01
- Target: 4
- Window: trailing 30 days
"""


def run(text, flags=()):
    with tempfile.TemporaryDirectory() as directory:
        tracker = Path(directory) / "tracker.md"
        tracker.write_text(text, encoding="utf-8")
        completed = subprocess.run([sys.executable, str(SCRIPT), str(tracker), "--json", *flags],
                                   capture_output=True, text=True, check=False, timeout=60)
        return completed.returncode, json.loads(completed.stdout)


class GoalTests(unittest.TestCase):
    def test_no_goal_section_is_absent_from_report(self):
        code, report = run(HEADER + ROW, ["--strict"])
        self.assertEqual(code, 0)
        self.assertNotIn("goal", report)

    def test_lower_is_better_goal_reports_progress(self):
        code, report = run(HEADER + ROW + GOAL, ["--strict"])
        self.assertEqual(code, 0)
        goal = report["goal"]
        self.assertEqual(goal["status"], "not met")
        self.assertEqual(goal["current_value"], 5.5)
        self.assertEqual(goal["target_value"], 4.0)
        self.assertEqual(goal["baseline_value"], 9.5)
        self.assertEqual(goal["progress_pct"], 72.7)
        self.assertEqual(goal["gap"], 1.5)
        self.assertEqual(goal["issues"], [])

    def test_met_goal(self):
        goal = GOAL.replace("Current: 5.5", "Current: 3.5")
        code, report = run(HEADER + ROW + goal, ["--strict"])
        self.assertEqual(code, 0)
        self.assertEqual(report["goal"]["status"], "met")
        self.assertEqual(report["goal"]["progress_pct"], 109.1)  # overshoot is reported, not clamped

    def test_higher_is_better_without_baseline(self):
        goal = ("\n## Goal\n\n- Metric: replies per week\n- Current: 25\n- Target: 40\n")
        code, report = run(HEADER + ROW + goal, ["--strict"])
        self.assertEqual(code, 0)
        self.assertEqual(report["goal"]["status"], "not met")
        self.assertEqual(report["goal"]["progress_pct"], 62.5)

    def test_missing_target_fails_strict(self):
        goal = "\n## Goal\n\n- Metric: replies per week\n- Current: 25\n"
        code, report = run(HEADER + ROW + goal, ["--strict"])
        self.assertEqual(code, 1)
        self.assertIn("missing_goal_target", {issue["code"] for issue in report["goal"]["issues"]})
        self.assertEqual(report["status"], "warnings")

    def test_missing_target_warns_without_strict(self):
        goal = "\n## Goal\n\n- Metric: replies per week\n- Current: 25\n"
        code, report = run(HEADER + ROW + goal)
        self.assertEqual(code, 0)
        self.assertEqual(report["goal"]["status"], "unknown")
        self.assertTrue(report["goal"]["issues"])

    def test_unmeasured_current_is_unknown_not_zero(self):
        goal = GOAL.replace("Current: 5.5, inbox export 2026-12-01", "Current: awaiting the next export")
        code, report = run(HEADER + ROW + goal, ["--strict"])
        self.assertEqual(code, 0)
        self.assertEqual(report["goal"]["status"], "unknown")
        self.assertIsNone(report["goal"]["progress_pct"])

    def test_fenced_goal_example_is_ignored(self):
        fenced = "\n```\n## Goal\n\n- Metric: x\n- Current: 1\n- Target: 2\n```\n"
        code, report = run(HEADER + ROW + fenced, ["--strict"])
        self.assertEqual(code, 0)
        self.assertNotIn("goal", report)

    def test_example_goal_tracker(self):
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), str(ROOT / "example" / "goal" / "TRACKER.md"),
             "--strict", "--check-cycle", "--json"],
            capture_output=True, text=True, check=False, timeout=60)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report["goal"]["status"], "not met")
        self.assertTrue(report["record_complete"])


if __name__ == "__main__":
    unittest.main()
