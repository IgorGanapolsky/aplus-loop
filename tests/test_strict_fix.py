import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "example" / "strict-fix"
BASELINE = CASE / "baseline" / "battery_before_fix.py"


def run(*args):
    return subprocess.run([sys.executable, str(CASE / "reproduce.py"), *args],
                          capture_output=True, text=True, timeout=60, check=False)


class StrictFixCaseTests(unittest.TestCase):
    def test_current_checker_rejects_in_both_modes(self):
        result = run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("summary=1, diff=1", result.stdout)

    def test_vendored_pre_fix_checker_shows_the_bug(self):
        result = run("--battery", str(BASELINE), "--expect", "bug")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("summary=1, diff=0", result.stdout)

    def test_pre_fix_checker_fails_the_fixed_expectation(self):
        result = run("--battery", str(BASELINE))
        self.assertEqual(result.returncode, 1)

    def test_current_checker_fails_the_bug_expectation(self):
        result = run("--expect", "bug")
        self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
