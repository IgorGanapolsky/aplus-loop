"""Regression tests for the tracker's public CLI contract (stdlib only)."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "battery.py"
HEADER = "| # | Item | Grade | Evidence | Next move | Category | Status |\n|---|---|---|---|---|---|---|\n"
ROWS = (
    "| 1 | Activation | 18 | Synthetic measurement A | Check a first run | distribution | active |\n"
    "| 2 | Product | 45 | Synthetic measurement B | Improve the demo | product | active |\n"
    "| 3 | Operations | 72 | Synthetic measurement C | Recheck the fixture | operations | active |\n"
    "| 4 | Retired tool | 3 | | | tool | retired |\n"
)


class BatteryCliTests(unittest.TestCase):
    def run_tracker(self, text=HEADER + ROWS, flags=(), before=()):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tracker.md"
            if isinstance(text, bytes):
                path.write_bytes(text)
            else:
                path.write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), *before, str(path), *flags],
                                  capture_output=True, text=True, check=False)

    def json_report(self, text=HEADER + ROWS, flags=(), before=()):
        result = self.run_tracker(text, ("--json", *flags), before)
        return result, json.loads(result.stdout)

    def test_demo_active_summary_and_excluded_retired_item(self):
        result, report = self.json_report(flags=("--strict",))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["summary"]["active_average"], 45.0)
        self.assertEqual(report["summary"]["active_rows"], 3)
        self.assertEqual(report["summary"]["inactive_rows"], 1)
        self.assertEqual(report["summary"]["low_scored_active_rows"], 1)
        self.assertEqual([row["id"] for row in report["candidates"]], [1, 2, 3])
        self.assertEqual(report["warnings"], [])
        self.assertIn("not evidence authenticity", report["limitations"][0])

    def test_options_work_before_or_after_path(self):
        first, first_report = self.json_report(before=("--ceiling", "45", "--top", "1"))
        last, last_report = self.json_report(flags=("--ceiling", "45", "--top", "1"))
        self.assertEqual((first.returncode, last.returncode), (0, 0))
        self.assertEqual(first_report["summary"], last_report["summary"])
        self.assertEqual(first_report["summary"]["low_scored_active_rows"], 2)
        self.assertEqual(len(first_report["candidates"]), 1)

    def test_invalid_options_fail_without_traceback(self):
        for flags in (("--ceiling",), ("--ceiling", "nope"), ("--ceiling", "0"),
                      ("--ceiling", "101"), ("--top", "0"), ("--top", "x")):
            with self.subTest(flags=flags):
                result = self.run_tracker(flags=flags)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("Traceback", result.stderr)

    def test_out_of_range_and_noninteger_grades_are_errors(self):
        for grade in ("0", "999", "-1", "10.5", "forty", "10/100"):
            with self.subTest(grade=grade):
                text = HEADER + "| 1 | Demo | {} | source | act | product | active |\n".format(grade)
                result, report = self.json_report(text)
                self.assertEqual(result.returncode, 2)
                self.assertIn("grade must be an integer", report["errors"][0])

    def test_duplicate_ids_are_errors(self):
        result = self.run_tracker(HEADER + ROWS.replace("| 2 |", "| 1 |"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicate row ID 1", result.stderr)

    def test_missing_file_has_friendly_error(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, str(SCRIPT), str(Path(directory) / "absent.md")],
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("error:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_invalid_utf8_has_friendly_error(self):
        result = self.run_tracker(b"\xff\xfe")
        self.assertEqual(result.returncode, 2)
        self.assertIn("error:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_last_snapshot_selected_without_strict_warning(self):
        historical = HEADER + ROWS.replace("| 18 |", "| 999 |")
        latest = HEADER.replace("Item", "Line").replace("Grade", "2026-11-29") + ROWS.replace("| 18 |", "| 48 |")
        result, report = self.json_report(historical + "\n## Next week\n\n" + latest, flags=("--strict",))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(report["selected_snapshot"]["total"], 2)
        self.assertEqual(report["selected_snapshot"]["grade_column"], "2026-11-29")
        self.assertEqual(report["summary"]["active_average"], 55.0)
        self.assertEqual(len(report["rows"]), 4)

    def test_code_fence_tables_are_ignored(self):
        invalid = HEADER + ROWS.replace("| 18 |", "| 999 |")
        for fence in ("```", "~~~~"):
            with self.subTest(fence=fence):
                text = fence + "markdown\n" + invalid + fence + "\n\n" + HEADER + ROWS + "\n" + fence + "\n" + invalid + fence
                result, report = self.json_report(text, flags=("--strict",))
                self.assertEqual(result.returncode, 0)
                self.assertEqual(report["selected_snapshot"]["total"], 1)

    def test_unknown_grades_remain_null_and_are_not_averaged(self):
        for grade in ("", "unknown", "N/A", "—", "?"):
            with self.subTest(grade=grade):
                result, report = self.json_report(HEADER + ROWS.replace("| 18 |", "| {} |".format(grade)))
                self.assertEqual(result.returncode, 0)
                self.assertIsNone(report["rows"][0]["grade"])
                self.assertEqual(report["summary"]["active_average"], 58.5)
                self.assertEqual(report["summary"]["ungraded_active_rows"], 1)
                self.assertIn("missing_grade", [warning["code"] for warning in report["warnings"]])

    def test_strict_fails_missing_active_information(self):
        text = HEADER + "| 1 | Demo | unknown | TODO: collect source | | product | active |\n"
        result, report = self.json_report(text, flags=("--strict",))
        self.assertEqual(result.returncode, 1)
        self.assertEqual({warning["code"] for warning in report["warnings"]},
                         {"missing_grade", "missing_evidence", "missing_next_action"})
        self.assertIsNone(report["summary"]["active_average"])
        self.assertEqual(report["candidates"], [])

    def test_optional_status_and_category_keep_legacy_compatible(self):
        text = "| # | Line | 2026-11-28 | Evidence (one line) | Next +1% move |\n|---|---|---|---|---|\n| 1 | Legacy | 20 | a source | act |\n"
        result, report = self.json_report(text, flags=("--strict",))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(report["rows"][0]["status"], "active")
        self.assertIsNone(report["rows"][0]["category"])
        checked, checked_report = self.json_report(text, flags=("--strict", "--revenue-stage", "zero"))
        self.assertEqual(checked.returncode, 1)
        self.assertEqual([warning["code"] for warning in checked_report["warnings"]], ["missing_category"])

    def test_revenue_caps_are_category_specific_and_explicit(self):
        for stage, cap in (("zero", 19), ("first-dollar", 39), ("recurring", 59)):
            with self.subTest(stage=stage):
                rows = "".join("| {} | Item {} | {} | source | act | {} | active |\n".format(index, index, cap + 1, category)
                               for index, category in enumerate(("distribution", "marketing", "monetization", "product"), 1))
                result, report = self.json_report(HEADER + rows, flags=("--strict", "--revenue-stage", stage))
                self.assertEqual(result.returncode, 1)
                self.assertEqual([warning["row_id"] for warning in report["warnings"]], [1, 2, 3])
                unchecked, _ = self.json_report(HEADER + rows, flags=("--strict",))
                self.assertEqual(unchecked.returncode, 0)

    def test_operator_cap_only_applies_at_zero_and_target_has_no_cap(self):
        text = HEADER + "| 1 | Operator | 100 | source | act | operator | active |\n| 2 | Distribution | 100 | source | act | distribution | active |\n"
        zero, zero_report = self.json_report(text, flags=("--strict", "--revenue-stage", "zero"))
        self.assertEqual(zero.returncode, 1)
        self.assertIn("cap of 25", zero_report["warnings"][0]["message"])
        first, first_report = self.json_report(text, flags=("--strict", "--revenue-stage", "first-dollar"))
        self.assertEqual(first.returncode, 1)
        self.assertEqual([warning["row_id"] for warning in first_report["warnings"]], [2])
        target, target_report = self.json_report(text, flags=("--strict", "--revenue-stage", "target"))
        self.assertEqual(target.returncode, 0)
        self.assertEqual(target_report["warnings"], [])

    def test_inactive_items_skip_warnings_caps_average_and_candidates(self):
        for status in ("paused", "retired", "out-of-scope"):
            with self.subTest(status=status):
                text = HEADER + "| 1 | Inactive | 100 | | | marketing | {} |\n".format(status)
                result, report = self.json_report(text, flags=("--strict", "--revenue-stage", "zero"))
                self.assertEqual(result.returncode, 0)
                self.assertEqual(report["summary"]["active_rows"], 0)
                self.assertEqual(report["summary"]["status_counts"][status], 1)
                self.assertIsNone(report["summary"]["active_average"])
                self.assertEqual(report["candidates"], [])

    def test_escaped_pipes_stay_inside_the_evidence_cell(self):
        text = HEADER + ROWS.replace("Synthetic measurement A", r"report A \| report B")
        result, report = self.json_report(text, flags=("--strict",))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(report["rows"][0]["evidence"], "report A | report B")

    def test_malformed_table_row_and_unknown_enums_are_errors(self):
        for text in (HEADER + "| 1 | missing cells |\n", HEADER + ROWS.replace("| active |", "| broken |"),
                     HEADER + ROWS.replace("| product |", "| mystery |"), "there is no tracker table"):
            with self.subTest(text=text):
                result = self.run_tracker(text)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("Traceback", result.stderr)

    def test_human_summary_does_not_call_low_scores_money_caps(self):
        result = self.run_tracker(flags=("--top", "1"))
        self.assertEqual(result.returncode, 0)
        self.assertIn("average:      45.0/100", result.stdout)
        self.assertIn("low scores:   1 active at or below 19", result.stdout)
        self.assertIn("choose by outcome impact", result.stdout)
        self.assertNotIn("money ceiling", result.stdout)
        self.assertNotIn("fix in this order", result.stdout)


SNAPSHOT_B = (
    "| 1 | Activation | 18 | Synthetic measurement A | Check a first run | distribution | active |\n"
    "| 2 | Product | 52 | Synthetic measurement B2 | Improve the demo | product | active |\n"
    "| 3 | Operations | 72 | Synthetic measurement C | Recheck the fixture | operations | retired |\n"
    "| 5 | New line | 30 | Synthetic measurement D | Start it | product | active |\n"
)


class BatteryDiffTests(unittest.TestCase):
    def run_diff(self, text, flags=("--diff",)):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tracker.md"
            path.write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), str(path), *flags],
                                  capture_output=True, text=True, check=False)

    def test_diff_reports_grade_status_added_removed_and_average(self):
        result = self.run_diff(HEADER + ROWS + "\n" + HEADER + SNAPSHOT_B, ("--diff", "--json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        diff = json.loads(result.stdout)
        changes = diff["changes"]
        self.assertEqual(diff["average"], {"from": 45.0, "to": 33.3, "delta": -11.7})
        self.assertEqual([(c["id"], c["from"], c["to"], c["delta"]) for c in changes["grade_changes"]],
                         [(2, 45, 52, 7)])
        self.assertEqual([(c["id"], c["from"], c["to"]) for c in changes["status_changes"]],
                         [(3, "active", "retired")])
        self.assertEqual([row["id"] for row in changes["added"]], [5])
        self.assertEqual([row["id"] for row in changes["removed"]], [4])
        self.assertEqual([(u["id"], u["fields"]) for u in changes["text_updates"]], [(2, ["evidence"])])

    def test_diff_with_one_snapshot_is_a_note_not_an_error(self):
        result = self.run_diff(HEADER + ROWS)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("only 1 snapshot", result.stdout)

    def test_diff_identical_snapshots_report_no_changes(self):
        result = self.run_diff(HEADER + ROWS + "\n" + HEADER + ROWS)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no changes", result.stdout)

    def test_strict_diff_rejects_missing_latest_evidence(self):
        latest = SNAPSHOT_B.replace("Synthetic measurement B2", "")
        text = HEADER + ROWS + "\n" + HEADER + latest
        result = self.run_diff(text, ("--diff", "--strict", "--json"))
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["exit_code"]), ("warnings", 1))
        self.assertEqual([(w["row_id"], w["code"]) for w in report["warnings"]], [(2, "missing_evidence")])
        human = self.run_diff(text, ("--diff", "--strict"))
        self.assertEqual(human.returncode, 1)
        self.assertIn("warning [row 2", human.stdout)

    def test_strict_diff_applies_supplied_revenue_stage(self):
        old = HEADER + "| 1 | Operator | 20 | source A | act | operator | active |\n"
        new = HEADER + "| 1 | Operator | 58 | source B | act | operator | active |\n"
        result = self.run_diff(old + "\n" + new, ("--diff", "--strict", "--revenue-stage", "zero", "--json"))
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["revenue_stage"], "zero")
        self.assertEqual([w["code"] for w in report["warnings"]], ["revenue_cap"])
        self.assertIn("cap of 25", report["warnings"][0]["message"])
        self.assertIn("not evidence authenticity", report["limitations"][0])
        self.assertEqual(report["changes"]["grade_changes"][0]["delta"], 38)

    def test_nonstrict_diff_reports_warnings_without_failing(self):
        latest = SNAPSHOT_B.replace("Synthetic measurement B2", "")
        text = HEADER + ROWS + "\n" + HEADER + latest
        result = self.run_diff(text, ("--diff", "--json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["exit_code"]), ("warnings", 0))
        self.assertEqual([w["code"] for w in report["warnings"]], ["missing_evidence"])
        self.assertIsNone(report["revenue_stage"])
        human = self.run_diff(text)
        self.assertEqual(human.returncode, 0)
        self.assertIn("warning [row 2", human.stdout)

    def test_valid_strict_diff_checks_latest_snapshot_only(self):
        old = ROWS.replace("Synthetic measurement B", "")
        text = HEADER + old + "\n" + HEADER + SNAPSHOT_B
        result = self.run_diff(text, ("--diff", "--strict", "--revenue-stage", "zero", "--json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["exit_code"]), ("ok", 0))
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["revenue_stage"], "zero")
        self.assertEqual(report["changes"]["grade_changes"][0]["delta"], 7)

    def test_single_snapshot_diff_still_applies_strict_validation(self):
        text = HEADER + ROWS.replace("Synthetic measurement A", "")
        result = self.run_diff(text, ("--diff", "--strict", "--json"))
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["snapshots"], 1)
        self.assertIsNone(report["changes"])
        self.assertEqual([w["code"] for w in report["warnings"]], ["missing_evidence"])
        human = self.run_diff(text, ("--diff", "--strict"))
        self.assertEqual(human.returncode, 1)
        self.assertIn("only 1 snapshot", human.stdout)
        self.assertIn("warning [row 1", human.stdout)


COMPLETE_CYCLE = """# Tracker

Outcome: the signup flow records conversion events
Measurement window: two checks, 2026-01-05 and 2026-01-12

| # | Item | Grade | Evidence | Next move | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Analytics | 12 | Fixture F5: 0 events recorded | Add the signup event | operations | active |

## Selected improvement

- Target row and why it matters: row 1; without the event nothing downstream can be checked
- Baseline and source: Fixture F5, 0 events on 2026-01-05
- One authorized change: connect the signup handler to the event recorder
- Acceptance check: a controlled signup produces the expected event
- Time / iteration limit: one change, one verification attempt
- Owner and stop condition: operator; stop if the controlled flow errors

## Outcome log

- Date and action: 2026-01-12, handler connected
- State: verified
- Verdict: passed
- Verification source and exact artifact version: fixture event log, 4 events in the controlled flow
- Before → after, with unit, window, and sample: 0 events → 4 events, one controlled flow
- Score change, if justified (points, not a claimed percentage): 12 → 13 in the appended snapshot
- What remains unknown: whether genuine sessions behave the same way
- Next decision: check event uniqueness
"""


class BatteryCycleTests(unittest.TestCase):
    def run_diff(self, text, flags=("--diff",)):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tracker.md"
            path.write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), str(path), *flags],
                                  capture_output=True, text=True, check=False)

    def run_cycle(self, text, flags=("--check-cycle",)):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tracker.md"
            path.write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), str(path), *flags],
                                  capture_output=True, text=True, check=False)

    def test_complete_cycle_passes_all_three_questions(self):
        result = self.run_cycle(COMPLETE_CYCLE, ("--check-cycle", "--json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["record_complete"])
        self.assertTrue(report["check_performed"])
        self.assertTrue(report["outcome_supported_as_recorded"])
        self.assertEqual(report["verdict"], "passed")

    def test_valid_grade_table_with_empty_outcome_record_is_not_a_cycle(self):
        result = self.run_cycle(HEADER + ROWS, ("--check-cycle", "--json"))
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertFalse(report["record_complete"])
        codes = {item["code"] for item in report["missing"]}
        self.assertIn("missing_outcome", codes)
        self.assertIn("missing_verdict", codes)

    def test_recorded_but_unverified_cycle_is_complete_yet_unsupported(self):
        text = COMPLETE_CYCLE.replace("- State: verified", "- State: executed").replace("- Verdict: passed", "- Verdict: unknown")
        result = self.run_cycle(text, ("--check-cycle", "--json"))
        report = json.loads(result.stdout)
        self.assertTrue(report["record_complete"])
        self.assertFalse(report["check_performed"])
        self.assertFalse(report["outcome_supported_as_recorded"])

    def test_diff_reports_matched_rows_and_population_change(self):
        result = self.run_diff(HEADER + ROWS + "\n" + HEADER + SNAPSHOT_B, ("--diff", "--json"))
        diff = json.loads(result.stdout)
        self.assertEqual(diff["matched_average"], {"rows": 2, "from": 31.5, "to": 35.0, "delta": 3.5})
        self.assertTrue(diff["population_changed"])

    def test_blank_extended_labels_do_not_count_as_field_values(self):
        fields = (
            ("Target row and why it matters", "missing_target"),
            ("Baseline and source", "missing_change_baseline"),
            ("One authorized change", "missing_change"),
            ("Acceptance check", "missing_acceptance"),
            ("Verification source and exact artifact version", "missing_verification_source"),
            ("Date and action", "missing_date_action"),
            ("What remains unknown", "missing_uncertainty"),
        )
        for label, code in fields:
            with self.subTest(label=label):
                text = "\n".join("- " + label + ":" if line.startswith("- " + label + ":") else line
                                 for line in COMPLETE_CYCLE.splitlines())
                result = self.run_cycle(text, ("--check-cycle", "--json"))
                self.assertEqual(result.returncode, 1)
                report = json.loads(result.stdout)
                self.assertIn(code, {item["code"] for item in report["missing"]})
                self.assertFalse(report["outcome_supported_as_recorded"])

    def test_state_and_verdict_require_exact_supported_values(self):
        for before, after in (("State: verified", "State: verified-ish"),
                              ("State: verified", "State: verified later"),
                              ("Verdict: passed", "Verdict: passed-ish"),
                              ("Verdict: passed", "Verdict: passed eventually")):
            with self.subTest(after=after):
                result = self.run_cycle(COMPLETE_CYCLE.replace(before, after), ("--check-cycle", "--json"))
                self.assertEqual(result.returncode, 1)
                self.assertFalse(json.loads(result.stdout)["outcome_supported_as_recorded"])

    def test_complete_blocked_and_unknown_records_remain_valid(self):
        for state, verdict in (("blocked", "blocked"), ("executed", "unknown"), ("verified", "failed")):
            with self.subTest(state=state, verdict=verdict):
                text = COMPLETE_CYCLE.replace("State: verified", "State: " + state).replace("Verdict: passed", "Verdict: " + verdict)
                result = self.run_cycle(text, ("--check-cycle", "--json"))
                self.assertEqual(result.returncode, 0)
                report = json.loads(result.stdout)
                self.assertTrue(report["record_complete"])
                self.assertFalse(report["outcome_supported_as_recorded"])

    def test_new_selection_cannot_reuse_an_earlier_outcome_log(self):
        selection = COMPLETE_CYCLE.split("## Selected improvement", 1)[1].split("## Outcome log", 1)[0]
        text = COMPLETE_CYCLE + "\n## Selected improvement\n" + selection
        result = self.run_cycle(text, ("--check-cycle", "--json"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing_outcome_log", {item["code"] for item in json.loads(result.stdout)["missing"]})

    def test_new_incomplete_outcome_log_does_not_fall_back(self):
        result = self.run_cycle(COMPLETE_CYCLE + "\n## Outcome log\n\n- State:\n- Verdict:\n",
                                ("--check-cycle", "--json"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing_state", {item["code"] for item in json.loads(result.stdout)["missing"]})

    def test_latest_complete_cycle_supersedes_incomplete_history(self):
        incomplete = COMPLETE_CYCLE.replace("State: verified", "State:")
        result = self.run_cycle(incomplete + "\n" + COMPLETE_CYCLE, ("--check-cycle", "--json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["record_complete"])

    def test_latest_empty_metadata_is_not_replaced_by_old_values(self):
        for label, code in (("Outcome", "missing_outcome"), ("Measurement window", "missing_window")):
            with self.subTest(label=label):
                result = self.run_cycle(COMPLETE_CYCLE + "\n" + label + ":\n", ("--check-cycle", "--json"))
                self.assertEqual(result.returncode, 1)
                self.assertIn(code, {item["code"] for item in json.loads(result.stdout)["missing"]})

    def test_fenced_cycle_examples_cannot_satisfy_missing_records(self):
        for fence in ("```", "~~~~"):
            with self.subTest(fence=fence):
                text = HEADER + ROWS + "\n" + fence + "markdown\n" + COMPLETE_CYCLE + fence + "\n"
                result = self.run_cycle(text, ("--check-cycle", "--json"))
                self.assertEqual(result.returncode, 1)
                codes = {item["code"] for item in json.loads(result.stdout)["missing"]}
                self.assertIn("missing_outcome", codes)
                self.assertIn("missing_improvement_section", codes)

    def test_trailing_fenced_incomplete_example_does_not_replace_real_cycle(self):
        text = COMPLETE_CYCLE + "\n```markdown\n## Selected improvement\n\n## Outcome log\n- State:\n```\n"
        result = self.run_cycle(text, ("--check-cycle", "--json"))
        self.assertEqual(result.returncode, 0)

    def test_check_cycle_composes_with_strict_row_validation(self):
        text = COMPLETE_CYCLE.replace("Fixture F5: 0 events recorded", "")
        result = self.run_cycle(text, ("--check-cycle", "--strict", "--json"))
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertTrue(report["record_complete"])
        self.assertEqual([w["code"] for w in report["warnings"]], ["missing_evidence"])
        relaxed = self.run_cycle(text, ("--check-cycle", "--json"))
        self.assertEqual(relaxed.returncode, 0)
        self.assertEqual([w["code"] for w in json.loads(relaxed.stdout)["warnings"]], ["missing_evidence"])

    def test_check_cycle_composes_with_revenue_caps(self):
        text = COMPLETE_CYCLE.replace("| 12 |", "| 58 |").replace("| operations |", "| operator |")
        result = self.run_cycle(text, ("--check-cycle", "--strict", "--revenue-stage", "zero", "--json"))
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["revenue_stage"], "zero")
        self.assertEqual([w["code"] for w in report["warnings"]], ["revenue_cap"])

    def test_check_cycle_composes_with_diff_and_retains_both_reports(self):
        later = "| 1 | Analytics | 13 | Fixture F5: 4 events | Check event uniqueness | operations | active |\n"
        text = COMPLETE_CYCLE + "\n## Follow-up snapshot\n\n" + HEADER + later
        result = self.run_cycle(text, ("--check-cycle", "--diff", "--strict", "--json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["record_complete"])
        self.assertEqual(report["changes"]["grade_changes"][0]["delta"], 1)
        self.assertEqual(report["matched_average"], {"rows": 1, "from": 12.0, "to": 13.0, "delta": 1.0})

    def test_single_snapshot_cycle_diff_keeps_completeness_and_note(self):
        result = self.run_cycle(COMPLETE_CYCLE, ("--check-cycle", "--diff", "--json"))
        self.assertEqual(result.returncode, 0)
        report = json.loads(result.stdout)
        self.assertTrue(report["record_complete"])
        self.assertIsNone(report["changes"])

    def test_flagship_outcome_before_followup_snapshot_remains_complete(self):
        text = (SCRIPT.parents[1] / "example" / "strict-fix" / "TRACKER.md").read_text(encoding="utf-8")
        result = self.run_cycle(text, ("--check-cycle", "--strict", "--diff", "--json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["record_complete"])

    def test_check_reporting_explicitly_distinguishes_record_from_verification(self):
        result = self.run_cycle(COMPLETE_CYCLE, ("--check-cycle", "--json"))
        self.assertEqual(json.loads(result.stdout)["evidence_verification"], "not_performed")
        human = self.run_cycle(COMPLETE_CYCLE)
        check_line = next(line for line in human.stdout.splitlines() if line.startswith("check performed"))
        self.assertIn("as recorded", check_line)

    def test_population_changed_detects_status_and_grade_transitions(self):
        for latest in (ROWS.replace("| 72 |", "| unknown |"),
                       ROWS.replace("| operations | active |", "| operations | retired |")):
            with self.subTest(latest=latest):
                result = self.run_diff(HEADER + ROWS + "\n" + HEADER + latest, ("--diff", "--json"))
                report = json.loads(result.stdout)
                self.assertTrue(report["population_changed"])
                self.assertEqual(report["matched_average"]["rows"], 2)

    def test_added_inactive_row_does_not_change_average_population(self):
        latest = ROWS + "| 5 | Archived | 5 | source | act | tool | retired |\n"
        result = self.run_diff(HEADER + ROWS + "\n" + HEADER + latest, ("--diff", "--json"))
        report = json.loads(result.stdout)
        self.assertFalse(report["population_changed"])
        self.assertEqual([row["id"] for row in report["changes"]["added"]], [5])


FRESH_HEADER = "| # | Item | Grade | Evidence | Next move | Category | Status | Freshness |\n|---|---|---|---|---|---|---|---|\n"


class FreshnessTests(unittest.TestCase):
    def run_fresh(self, cell, today="2026-11-30", extra=()):
        row = "| 1 | Catalog | 40 | Synthetic page | Refresh | product | active | {} |\n".format(cell)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tracker.md"
            path.write_text(FRESH_HEADER + row, encoding="utf-8")
            args = [sys.executable, str(SCRIPT), str(path), "--strict", "--json", *extra]
            if today:
                args += ["--today", today]
            result = subprocess.run(args, capture_output=True, text=True, check=False)
        return result, json.loads(result.stdout)

    def codes(self, report):
        return [warning["code"] for warning in report["warnings"]]

    def test_stale_source_fails_strict(self):
        result, report = self.run_fresh("source=catalog; as-of=2026-11-03; max-age-days=7")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.codes(report), ["stale_data"])

    def test_boundary_age_passes(self):
        result, report = self.run_fresh("source=catalog; as-of=2026-11-23; max-age-days=7")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(report["warnings"], [])

    def test_one_day_over_the_limit_fails(self):
        result, report = self.run_fresh("source=catalog; as-of=2026-11-22; max-age-days=7")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.codes(report), ["stale_data"])

    def test_empty_cell_means_no_gate(self):
        result, report = self.run_fresh("")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_malformed_cells_warn(self):
        for cell in ("catalog", "source=catalog; as-of=2026-13-40; max-age-days=7",
                     "source=catalog; as-of=2026-11-03; max-age-days=0",
                     "source=catalog; as-of=2026-11-03", "as-of=2026-11-03; max-age-days=7",
                     "source=catalog; as-of=2026-11-03; max-age-days=7; extra=1"):
            result, report = self.run_fresh(cell)
            self.assertEqual(result.returncode, 1, cell)
            self.assertEqual(self.codes(report), ["bad_freshness"], cell)

    def test_future_as_of_warns(self):
        result, report = self.run_fresh("source=catalog; as-of=2026-12-05; max-age-days=7")
        self.assertEqual(self.codes(report), ["bad_freshness"])

    def test_inactive_row_is_not_gated(self):
        row = "| 1 | Catalog | 40 | Synthetic | Refresh | product | retired | source=c; as-of=2020-01-01; max-age-days=1 |\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tracker.md"
            path.write_text(FRESH_HEADER + row, encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), str(path), "--strict", "--today", "2026-11-30"],
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_trackers_without_the_column_are_unchanged(self):
        result = subprocess.run([sys.executable, str(SCRIPT), str(SCRIPT.parents[1] / "example" / "synthetic-cycle" / "TRACKER.md"), "--strict", "--revenue-stage", "zero"],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_bad_today_is_a_usage_error(self):
        result = subprocess.run([sys.executable, str(SCRIPT), str(SCRIPT), "--today", "yesterday"],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)

    def test_example_is_stale_then_fresh(self):
        example = SCRIPT.parents[1] / "example" / "freshness" / "TRACKER.md"
        stale = subprocess.run([sys.executable, str(SCRIPT), str(example), "--strict", "--today", "2026-11-30"],
                               capture_output=True, text=True, check=False)
        self.assertEqual(stale.returncode, 1)
        self.assertIn("27 days old", stale.stdout)
        fresh = subprocess.run([sys.executable, str(SCRIPT), str(example), "--strict", "--today", "2026-11-09"],
                               capture_output=True, text=True, check=False)
        self.assertEqual(fresh.returncode, 0, fresh.stdout)


if __name__ == "__main__":
    unittest.main()

