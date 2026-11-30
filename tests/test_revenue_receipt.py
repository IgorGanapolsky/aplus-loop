"""battery.py --revenue-from-log: a claimed stage cannot outrun the fetched Stripe charge count."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collect  # noqa: E402

SCRIPT = ROOT / "scripts" / "battery.py"
TRACKER = ("| # | Item | Grade | Evidence | Next move | Category | Status |\n|---|---|---|---|---|---|---|\n"
           "| 1 | Paid orders | 30 | Synthetic Stripe reading | Ask for the order | monetization | active |\n"
           "| 2 | Product | 45 | Synthetic measurement | Improve the demo | product | active |\n")


def paid_charges(value, fetched, kind="api"):
    end = fetched
    return collect.make_record("stripe.paid_charges", value, "charges", "stripe", (end - timedelta(days=7), end),
                               "GET /v1/charges (test)", "0" * 64, kind=kind, fetched_at=fetched)


class RevenueFromLogTests(unittest.TestCase):
    def check(self, records, *flags):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "TRACKER.md").write_text(TRACKER, encoding="utf-8")
            (root / "log.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records))
            return subprocess.run([sys.executable, str(SCRIPT), "TRACKER.md", "--evidence-log", "log.jsonl",
                                   "--revenue-from-log", *flags], cwd=root, capture_output=True, text=True, check=False)

    def test_claimed_stage_above_stripe_is_contradicted(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        result = self.check([paid_charges(0, now)], "--revenue-stage", "first-dollar", "--json")
        report = json.loads(result.stdout)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["status"], "contradicted")
        self.assertIn("0 paid charges", report["revenue_from_log"]["message"])

    def test_stage_is_derived_and_caps_apply(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        result = self.check([paid_charges(0, now)], "--strict", "--json")
        report = json.loads(result.stdout)
        self.assertEqual(report["revenue_stage"], "zero")
        self.assertEqual(result.returncode, 1)  # monetization 30 exceeds the zero-stage cap of 19
        self.assertTrue(any("cap" in w["message"] for w in report["warnings"]))

    def test_newest_reading_wins(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        records = [paid_charges(0, now - timedelta(days=2)), paid_charges(3, now)]
        result = self.check(records, "--revenue-stage", "first-dollar")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("consistent with Stripe (3 paid charges)", result.stdout)

    def test_relayed_value_does_not_count(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        result = self.check([paid_charges(5, now, kind="relayed")])
        self.assertEqual(result.returncode, 2)
        self.assertIn("no fetched stripe.paid_charges", result.stderr)

    def test_needs_evidence_log(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "T.md").write_text(TRACKER)
            result = subprocess.run([sys.executable, str(SCRIPT), "T.md", "--revenue-from-log"], cwd=directory,
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("needs --evidence-log", result.stderr)


if __name__ == "__main__":
    unittest.main()
