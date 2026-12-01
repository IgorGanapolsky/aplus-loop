"""Tests for declared source freshness (stdlib only)."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.freshness import (  # noqa: E402
    FRESHNESS_VERIFIED,
    STALE,
    STRUCTURAL_ONLY,
    calculate_source_age,
    evaluate_freshness,
    parse_max_age,
)

NOW = 2_000_000_000.0


class FreshnessTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _source(self, age):
        source = self.tmp_path / "source.txt"
        source.write_text("fictional fixture\n", encoding="utf-8")
        os.utime(source, (NOW - age, NOW - age))
        return source

    def test_parses_max_age_duration_strings(self):
        for value, seconds in [("7d", 604800), ("24h", 86400), ("30m", 1800), ("45s", 45)]:
            with self.subTest(value=value):
                self.assertEqual(parse_max_age(value), seconds)

    def test_fresh_local_source_is_verified(self):
        self._source(120.0)
        result = evaluate_freshness({"source": "source.txt", "max_age": "7d"}, self.tmp_path, now=NOW)
        self.assertEqual(result["state"], FRESHNESS_VERIFIED)
        self.assertAlmostEqual(result["actual_age_seconds"], 120.0)
        self.assertEqual(result["source_checked"], "source.txt")

    def test_stale_local_source_returns_distinct_stale_state(self):
        self._source(3600.0)
        with mock.patch(
            "scripts.freshness.subprocess.run",
            lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 1, "", ""),
        ):
            result = evaluate_freshness({"source": "source.txt", "max_age": "30m"}, self.tmp_path, now=NOW)
        self.assertEqual(result["state"], STALE)
        self.assertAlmostEqual(result["actual_age_seconds"], 3600.0)

    def test_strict_mode_rejects_source_without_max_age(self):
        with self.assertRaisesRegex(ValueError, "requires max_age"):
            evaluate_freshness({"source": "source.txt"}, self.tmp_path, strict=True)

    def test_strict_mode_rejects_max_age_without_source(self):
        with self.assertRaisesRegex(ValueError, "requires source"):
            evaluate_freshness({"max_age": "7d"}, self.tmp_path, strict=True)

    def test_url_without_last_updated_is_a_validation_error(self):
        with self.assertRaisesRegex(ValueError, "requires last_updated"):
            evaluate_freshness({"source": "https://example.invalid/data", "max_age": "7d"}, self.tmp_path, now=NOW)

    def test_url_with_caller_timestamp_is_compared_locally_only(self):
        result = evaluate_freshness(
            {
                "source": "https://example.invalid/data",
                "last_updated": "2033-05-18T03:33:20Z",
                "max_age": "7d",
            },
            self.tmp_path,
            now=NOW,
        )
        self.assertEqual(result["state"], STRUCTURAL_ONLY)
        self.assertAlmostEqual(result["actual_age_seconds"], 0.0)
        self.assertEqual(result["source_checked"], "https://example.invalid/data")

    def test_untracked_file_age_falls_back_to_modification_time(self):
        self._source(90.0)
        calls = []

        def report_untracked(argv, **kwargs):
            calls.append((argv, kwargs))
            return subprocess.CompletedProcess(argv, 1, "", "not tracked")

        with mock.patch("scripts.freshness.subprocess.run", report_untracked):
            age = calculate_source_age(self.tmp_path, "source.txt", now=NOW)
        self.assertAlmostEqual(age, 90.0)
        self.assertEqual(len(calls), 1)
        self.assertIsInstance(calls[0][0], list)
        self.assertNotIn("shell", calls[0][1])

    def test_git_pathspec_is_literal(self):
        repo = self.tmp_path
        git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        (repo / "data[1].csv").write_text("old\n", encoding="utf-8")
        subprocess.run(git + ["add", "data[1].csv"], check=True)
        env = dict(os.environ, GIT_AUTHOR_DATE="@1000000000 +0000", GIT_COMMITTER_DATE="@1000000000 +0000")
        subprocess.run(git + ["commit", "-q", "-m", "old"], check=True, env=env)
        (repo / "data1.csv").write_text("new\n", encoding="utf-8")
        subprocess.run(git + ["add", "data1.csv"], check=True)
        env = dict(os.environ, GIT_AUTHOR_DATE="@1999999990 +0000", GIT_COMMITTER_DATE="@1999999990 +0000")
        subprocess.run(git + ["commit", "-q", "-m", "new"], check=True, env=env)
        age = calculate_source_age(repo, "data[1].csv", now=NOW)
        self.assertAlmostEqual(age, NOW - 1000000000)


if __name__ == "__main__":
    unittest.main()
