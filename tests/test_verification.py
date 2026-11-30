"""Freshness (--max-age-hours) and system-of-record facts (--facts) contract tests."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "battery.py"
HEADER = "| # | Item | Grade | Evidence | Next move | Category | Status |\n|---|---|---|---|---|---|---|\n"
NOW = "2026-11-30T18:00:00Z"


def facts(**overrides):
    doc = {
        "generated_at": "2026-11-30T16:00:00Z",
        "source": "test collector",
        "facts": {"a": {"value": 81}, "b": {"value": -152}, "goal_value": {"value": 12.5, "unit": "USD/day"}},
        "checks": [{"name": "a matches b", "left": "a", "right": "b", "tolerance": 300}],
        "goal": {"name": "goal", "fact": "goal_value", "target": 300},
    }
    doc.update(overrides)
    return doc


class VerificationTests(unittest.TestCase):
    def run_check(self, rows, flags=(), facts_doc=None):
        with tempfile.TemporaryDirectory() as directory:
            tracker = Path(directory) / "tracker.md"
            tracker.write_text(HEADER + rows, encoding="utf-8")
            args = [sys.executable, str(SCRIPT), str(tracker), "--json", "--now", NOW, *flags]
            if facts_doc is not None:
                path = Path(directory) / "facts.json"
                path.write_text(json.dumps(facts_doc), encoding="utf-8")
                args += ["--facts", str(path)]
            completed = subprocess.run(args, capture_output=True, text=True, check=False)
            return completed.returncode, json.loads(completed.stdout)

    def codes(self, report):
        return [failure["code"] for failure in report["verification_failures"]]

    def test_fresh_evidence_passes(self):
        code, report = self.run_check("| 1 | A | 10 | ledger observed 2026-11-30T09:00Z | next | product | active |\n",
                                      ["--max-age-hours", "24"])
        self.assertEqual(code, 0)
        self.assertEqual(report["freshness"]["rows"][0]["status"], "fresh")

    def test_stale_evidence_fails_even_without_strict(self):
        code, report = self.run_check("| 1 | A | 10 | ledger last_updated 2026-10-26 | next | product | active |\n",
                                      ["--max-age-hours", "24"])
        self.assertEqual(code, 1)
        self.assertEqual(self.codes(report), ["stale_evidence"])
        self.assertEqual(report["status"], "verification_failed")

    def test_newest_date_in_evidence_is_used(self):
        code, _ = self.run_check(
            "| 1 | A | 10 | synced 2026-10-26, re-checked 2026-11-30T17:28Z | next | product | active |\n",
            ["--max-age-hours", "24"])
        self.assertEqual(code, 0)

    def test_undated_and_future_evidence_fail(self):
        code, report = self.run_check(
            "| 1 | A | 10 | no date here | next | product | active |\n"
            "| 2 | B | 10 | observed 2027-01-01 | next | product | active |\n"
            "| 3 | C | 10 | old 2020-01-01 | none | product | retired |\n", ["--max-age-hours", "24"])
        self.assertEqual(code, 1)
        self.assertEqual(self.codes(report), ["undated_evidence", "future_evidence"])

    def test_todays_bare_date_is_not_future(self):
        code, report = self.run_check("| 1 | A | 10 | observed 2026-11-30 | next | product | active |\n",
                                      ["--max-age-hours", "24"])
        self.assertEqual(code, 0, report)

    def test_timezone_offsets_are_normalized(self):
        code, _ = self.run_check("| 1 | A | 10 | seen 2026-11-30T12:30:00-05:00 | next | product | active |\n",
                                 ["--max-age-hours", "1"])
        self.assertEqual(code, 0)

    def test_contradicted_check_fails_and_reports_delta(self):
        code, report = self.run_check("| 1 | A | 10 | fact:a | next | product | active |\n",
                                      facts_doc=facts(checks=[{"left": "a", "right": "b", "tolerance": 150}]))
        self.assertEqual(code, 1)
        check = report["verification"]["checks"][0]
        self.assertEqual((check["verdict"], check["delta"]), ("contradicted", 233.0))
        self.assertEqual(self.codes(report), ["check_contradicted"])

    def test_supported_check_and_goal_progress(self):
        code, report = self.run_check("| 1 | A | 10 | fact:goal_value | next | product | active |\n", facts_doc=facts())
        self.assertEqual(code, 0, report)
        goal = report["verification"]["goal"]
        self.assertEqual((goal["status"], goal["gap"], goal["progress_pct"]), ("not met", 287.5, 4.2))
        self.assertEqual(report["verification"]["row_facts"], [{"row_id": 1, "fact": "goal_value", "value": 12.5}])

    def test_unknown_values_fail_instead_of_counting_as_zero(self):
        doc = facts()
        doc["facts"]["b"] = {"value": None}
        doc["facts"]["goal_value"] = {"value": "12"}
        code, report = self.run_check("| 1 | A | 10 | fact:missing | next | product | active |\n", facts_doc=doc)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(self.codes(report)), ["check_unknown", "fact_missing", "goal_unknown"])

    def test_fact_reference_ignores_trailing_punctuation(self):
        code, report = self.run_check("| 1 | A | 10 | see fact:a. Then fact:b, done | next | product | active |\n",
                                      facts_doc=facts())
        self.assertEqual(code, 0, report)
        self.assertEqual([ref["fact"] for ref in report["verification"]["row_facts"]], ["a", "b"])

    def test_fact_citation_refreshes_row_age(self):
        row = "| 1 | A | 10 | fact:goal_value; ledger last_updated 2026-10-26 | next | product | active |\n"
        code, report = self.run_check(row, ["--max-age-hours", "24"], facts())
        self.assertNotIn("stale_evidence", self.codes(report))
        self.assertEqual(report["freshness"]["rows"][0]["status"], "fresh")
        self.assertEqual(report["freshness"]["rows"][0]["observed_at"][:16], "2026-11-30T16:00")
        _, report = self.run_check(row, ["--max-age-hours", "24"])
        self.assertIn("stale_evidence", self.codes(report))

    def test_invalid_and_future_fact_times_fail(self):
        doc = facts()
        doc["facts"]["a"]["observed_at"] = "yesterday-ish"
        doc["facts"]["b"]["observed_at"] = "2026-12-05T00:00:00Z"
        row = "| 1 | A | 10 | ledger observed 2026-11-30T09:00Z | next | product | active |\n"
        code, report = self.run_check(row, ["--max-age-hours", "24"], doc)
        self.assertEqual(code, 1)
        self.assertIn("fact_undated", self.codes(report))
        self.assertIn("fact_future", self.codes(report))

    def test_tiny_disagreement_is_not_rounded_away(self):
        doc = facts(facts={"a": {"value": 0.0000004}, "b": {"value": 0}},
                    checks=[{"name": "exact", "left": "a", "right": "b", "tolerance": 0}], goal=None)
        code, report = self.run_check("| 1 | A | 10 | ledger observed 2026-11-30T09:00Z | next | product | active |\n",
                                      facts_doc=doc)
        self.assertEqual(code, 1)
        self.assertIn("check_contradicted", self.codes(report))

    def test_now_requires_a_time(self):
        for bad in ("2026-11-30", "2026-11-30 not-a-time"):
            completed = subprocess.run([sys.executable, str(SCRIPT), str(ROOT / "example/verified-facts/TRACKER.md"),
                                        "--now", bad], capture_output=True, text=True, check=False)
            self.assertEqual(completed.returncode, 2, bad)

    def test_non_list_checks_is_usage_error(self):
        for bad in ({}, "", False):
            code, report = self.run_check("| 1 | A | 10 | ok 2026-11-30T09:00Z | next | product | active |\n",
                                          facts_doc=facts(checks=bad))
            self.assertEqual(code, 2)

    def test_garbage_around_machine_timestamp_is_undated(self):
        code, report = self.run_check("| 1 | A | 10 | ok 2026-11-30T09:00Z | next | product | active |\n",
                                      facts_doc=facts(generated_at="garbage 2026-11-30"))
        self.assertIn("facts_undated", self.codes(report))

    def test_stale_facts_fail_with_age_limit(self):
        code, report = self.run_check("| 1 | A | 10 | fact:a 2026-11-30T17:00Z | next | product | active |\n",
                                      ["--max-age-hours", "24"], facts(generated_at="2026-11-28T00:00:00Z"))
        self.assertEqual(code, 1)
        self.assertIn("facts_stale", self.codes(report))

    def test_malformed_facts_file_is_usage_error(self):
        code, report = self.run_check("| 1 | A | 10 | e | next | product | active |\n", facts_doc={"nope": 1})
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "error")

    def test_bundled_example_shows_contradiction(self):
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), str(ROOT / "example/verified-facts/TRACKER.md"), "--strict",
             "--facts", str(ROOT / "example/verified-facts/facts.json"), "--max-age-hours", "24", "--now", NOW],
            capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("contradicted delta +233.00", completed.stdout)


if __name__ == "__main__":
    unittest.main()
