"""battery.py --revenue-receipt: a claimed stage cannot outrun the Stripe reading."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "battery.py"
TRACKER = ("| # | Item | Grade | Evidence | Next move | Category | Status |\n|---|---|---|---|---|---|---|\n"
           "| 1 | Paid orders | 30 | Synthetic Stripe reading | Ask for the order | monetization | active |\n"
           "| 2 | Product | 45 | Synthetic measurement | Improve the demo | product | active |\n")


def reading(stage, charges, **extra):
    body = {"schema_version": 1, "kind": "outcome-reading", "source": "stripe", "state": "completed",
            "fetched_at": "2026-11-30T17:00:00+00:00", "stage_supported": stage,
            "metrics": {"charges_succeeded_not_fully_refunded": charges}}
    body.update(extra)
    return body


class RevenueReceiptTests(unittest.TestCase):
    def check(self, receipt, *flags):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "TRACKER.md").write_text(TRACKER, encoding="utf-8")
            (root / "stripe.json").write_text(receipt if isinstance(receipt, str) else json.dumps(receipt))
            result = subprocess.run([sys.executable, str(SCRIPT), "TRACKER.md", "--revenue-receipt", "stripe.json",
                                     *flags], cwd=root, capture_output=True, text=True, check=False)
        return result

    def test_claimed_stage_above_reading_is_contradicted(self):
        result = self.check(reading("zero", 0), "--revenue-stage", "first-dollar", "--json")
        report = json.loads(result.stdout)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["status"], "contradicted")
        self.assertTrue(report["revenue_receipt"]["contradicted"])
        self.assertIn("0 succeeded", report["revenue_receipt"]["message"])

    def test_stage_is_derived_and_caps_apply_without_a_claim(self):
        result = self.check(reading("zero", 0), "--strict", "--json")
        report = json.loads(result.stdout)
        self.assertEqual(report["revenue_stage"], "zero")
        self.assertEqual(result.returncode, 1)  # monetization 30 exceeds the zero-stage cap of 19
        self.assertTrue(any("cap" in w["message"] for w in report["warnings"]))

    def test_supported_stage_passes(self):
        result = self.check(reading("first-dollar", 1), "--revenue-stage", "first-dollar")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("consistent with the receipt", result.stdout)

    def test_understated_stage_is_not_a_contradiction(self):
        result = self.check(reading("first-dollar", 2), "--revenue-stage", "zero", "--json")
        self.assertFalse(json.loads(result.stdout)["revenue_receipt"]["contradicted"])

    def test_wrong_receipt_kind_is_an_input_error(self):
        result = self.check({"state": "completed", "command_returncode": 0})
        self.assertEqual(result.returncode, 2)
        self.assertIn("not a completed Stripe reading", result.stderr)
        result = self.check("not json")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
