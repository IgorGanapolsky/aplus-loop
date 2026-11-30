"""Claim gate: a result claim needs a passing, recent receipt or an explicit label."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import claim_gate  # noqa: E402

GATE = Path(__file__).resolve().parents[1] / "scripts/claim_gate.py"


class ClaimGateTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / ".aplus/evidence").mkdir(parents=True)

    def receipt(self, name, **fields):
        body = {"state": "completed", "command_returncode": 0,
                "finished_at": datetime.now(timezone.utc).isoformat()}
        body.update(fields)
        (self.root / ".aplus/evidence" / name).write_text(json.dumps(body))
        return ".aplus/evidence/" + name

    def decide(self, text, **extra):
        payload = {"cwd": str(self.root), "last_assistant_message": text}
        payload.update(extra)
        return claim_gate.decide(payload, environ={})

    def test_claim_without_receipt_is_blocked(self):
        verdict = self.decide("The fix is deployed and the tests are passing.")
        self.assertEqual(verdict["decision"], "block")
        self.assertIn("deployed", verdict["reason"])
        self.assertIn("No receipt", verdict["reason"])

    def test_no_claim_passes(self):
        self.assertIsNone(self.decide("I read the file and here is a summary of the options."))

    def test_negated_claim_passes(self):
        self.assertIsNone(self.decide("This is not done yet; the change has not been merged."))

    def test_passing_recent_receipt_allows_claim(self):
        path = self.receipt("after.json")
        self.assertIsNone(self.decide("Fixed. Acceptance check passed (receipt {}).".format(path)))

    def test_receipt_inside_markdown_formatting_is_found(self):
        path = self.receipt("after.json")
        absolute = str(self.root / path)
        for text in ("Fixed, see `{}`.", "Fixed: [receipt]({})", 'Fixed ("{}")', "Fixed <{}>"):
            self.assertIsNone(self.decide(text.format(absolute)), text)
            self.assertIsNone(self.decide(text.format(path)), text)

    def test_failing_receipt_is_named(self):
        path = self.receipt("after.json", command_returncode=3)
        verdict = self.decide("Fixed and verified, see {}".format(path))
        self.assertIn("exit 3", verdict["reason"])

    def test_old_receipt_is_refused(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
        path = self.receipt("old.json", finished_at=old)
        verdict = self.decide("Deployed; receipt {}".format(path))
        self.assertIn("30 hours old", verdict["reason"])

    def test_missing_cited_receipt_is_refused(self):
        verdict = self.decide("Shipped. Receipt .aplus/evidence/nowhere.json")
        self.assertIn("missing", verdict["reason"])

    def test_completed_outcome_reading_supports_claim(self):
        path = self.receipt("stripe.json", kind="outcome-reading", command_returncode=None,
                            fetched_at=datetime.now(timezone.utc).isoformat())
        self.assertIsNone(self.decide("Verified: 0 paid orders this week ({}).".format(path)))

    def test_labels_allow_unchecked_claims(self):
        self.assertIsNone(self.decide("REPORTED: the deploy job says the site is live; I did not check it."))
        self.assertIsNone(self.decide("EXPECTED: merged by tomorrow."))

    def test_blocks_once_per_stop(self):
        self.assertIsNone(self.decide("Done.", stop_hook_active=True))

    def test_reads_last_assistant_text_from_transcript(self):
        transcript = self.root / "t.jsonl"
        lines = [{"type": "user", "message": {"content": "is it done?"}},
                 {"type": "assistant", "message": {"content": [{"type": "text", "text": "Yes, merged."}]}},
                 {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "x"}]}}]
        transcript.write_text("\n".join(json.dumps(line) for line in lines))
        verdict = claim_gate.decide({"cwd": str(self.root), "transcript_path": str(transcript)}, environ={})
        self.assertEqual(verdict["decision"], "block")

    def test_hook_process_contract(self):
        def run(payload):
            return subprocess.run([sys.executable, str(GATE)], input=payload, capture_output=True,
                                  text=True, timeout=10, check=False)
        blocked = run(json.dumps({"cwd": str(self.root), "last_assistant_message": "All done."}))
        self.assertEqual(blocked.returncode, 0)
        self.assertEqual(json.loads(blocked.stdout)["decision"], "block")
        allowed = run(json.dumps({"cwd": str(self.root), "last_assistant_message": "Here is the plan."}))
        self.assertEqual((allowed.returncode, allowed.stdout), (0, ""))
        garbage = run("not json")
        self.assertEqual((garbage.returncode, garbage.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
