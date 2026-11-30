import datetime as dt
import os
import tempfile
import unittest
from pathlib import Path

from scripts.evidence import evaluate

NOW = dt.datetime(2026, 11, 30, 12, 0, tzinfo=dt.timezone.utc)


def tracker(source="", max_age="", command="", timeout="", allowed=""):
    return """| id | item | source | max_age | command | timeout | allowed_executables |
|---|---|---|---|---|---|---|
| 1 | generic check | {source} | {max_age} | {command} | {timeout} | {allowed} |
""".format(source=source, max_age=max_age, command=command, timeout=timeout, allowed=allowed)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.txt"
        self.source.write_text("generic source\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def set_mtime(self, days):
        value = NOW.timestamp() - days * 86400
        os.utime(self.source, (value, value))

    def test_fresh_local_path_reports_age(self):
        self.set_mtime(1)
        report = evaluate(tracker("path:source.txt", "3d"), self.root, strict=True, now=NOW)
        self.assertEqual(report["exit_code"], 0)
        self.assertEqual(report["freshness"][0]["status"], "fresh")
        self.assertAlmostEqual(report["freshness"][0]["age_days"], 1, places=2)
        self.assertEqual(report["status"], "structural-only")

    def test_stale_source_fails(self):
        self.set_mtime(10)
        report = evaluate(tracker("path:source.txt", "2d"), self.root, strict=True, now=NOW)
        self.assertEqual(report["freshness"][0]["status"], "stale")
        self.assertEqual(report["exit_code"], 1)

    def test_strict_requires_freshness_pair(self):
        report = evaluate(tracker("path:source.txt", ""), self.root, strict=True, now=NOW)
        self.assertIn("freshness_pair_required", [x["code"] for x in report["errors"]])
        self.assertEqual(report["exit_code"], 1)

    def test_command_is_not_run_or_passed_without_opt_in(self):
        report = evaluate(tracker(command="python -c \"print('generic')\"", timeout="5", allowed="python"),
                          self.root, strict=True, now=NOW)
        self.assertEqual(report["status"], "command-not-run")
        self.assertEqual(report["commands"][0]["status"], "not_run")
        self.assertFalse(report["commands"][0]["passed"])
        self.assertFalse(report["machine_verified"])

    def test_failing_command_records_exit_and_output(self):
        command = "python -c \"import sys; print('generic failure'); sys.exit(7)\""
        report = evaluate(tracker(command=command, timeout="5", allowed="python"), self.root,
                          strict=True, run_commands=True, now=NOW)
        result = report["commands"][0]
        self.assertEqual(report["status"], "command-run+exit")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["exit_code"], 7)
        self.assertIn("generic failure", result["stdout"])
        self.assertTrue(result["timestamp"])
        self.assertIsNotNone(result["duration_seconds"])
        self.assertEqual(report["exit_code"], 1)

    def test_disallowed_executable_is_rejected_without_running(self):
        report = evaluate(tracker(command="echo generic", timeout="5", allowed="python"), self.root,
                          strict=True, run_commands=True, now=NOW)
        self.assertIn("invalid_command", [x["code"] for x in report["errors"]])
        self.assertEqual(report["commands"][0]["status"], "not_run")
        self.assertFalse(report["machine_verified"])

    def test_url_requires_declared_date_without_fetch(self):
        report = evaluate(tracker("url:https://example.test/spec", "30d"), self.root,
                          strict=True, now=NOW)
        self.assertIn("invalid_freshness", [x["code"] for x in report["errors"]])
        self.assertEqual(report["exit_code"], 1)

    def test_declared_url_date_is_reported_without_fetch(self):
        report = evaluate(tracker("url:https://example.test/spec; updated=2026-11-29", "3d"),
                          self.root, strict=True, now=NOW)
        self.assertEqual(report["freshness"][0]["status"], "fresh")
        self.assertEqual(report["freshness"][0]["basis"], "declared URL date (not fetched)")


if __name__ == "__main__":
    unittest.main()
