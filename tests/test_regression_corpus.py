"""Sweep tests/regression: every captured failure the checker must keep catching."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "battery.py"
CORPUS = ROOT / "tests" / "regression"


class RegressionCorpusTests(unittest.TestCase):
    def test_corpus_cases(self):
        cases = sorted(path for path in CORPUS.iterdir() if path.is_dir())
        self.assertTrue(cases, "the regression corpus has no cases")
        for case in cases:
            with self.subTest(case=case.name):
                spec = json.loads((case / "case.json").read_text(encoding="utf-8"))
                completed = subprocess.run(
                    [sys.executable, str(SCRIPT), str(case / "TRACKER.md"), *spec["args"]],
                    capture_output=True, text=True, check=False, timeout=60)
                output = completed.stdout + completed.stderr
                self.assertEqual(completed.returncode, spec["exit"], output)
                for needle in spec.get("expect", []):
                    self.assertIn(needle, output)


if __name__ == "__main__":
    unittest.main()
