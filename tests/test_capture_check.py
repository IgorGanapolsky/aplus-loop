"""Exercise real subprocess output, failures, artifacts, and receipt safety."""

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest


CAPTURE = Path(__file__).resolve().parents[1] / "scripts/capture_check.py"


class CaptureCheckTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="aplus check ")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.artifact = self.root / "checked.py"
        self.artifact.write_text("print('original')\n", encoding="utf-8")

    def run_check(self, program, *arguments, output="receipt.json", timeout="5", extra=()):
        return subprocess.run(
            [sys.executable, str(CAPTURE), "--output", output, "--artifact", "checked.py",
             "--timeout", timeout, *extra, "--", sys.executable, "-c", program, *arguments],
            cwd=self.root, capture_output=True, text=True, timeout=12, check=False)

    def receipt(self, name="receipt.json"):
        return json.loads((self.root / name).read_text(encoding="utf-8"))

    def test_captures_real_output_literal_arguments_and_artifact(self):
        literal = "$(touch should-not-exist); echo surprise"
        result = self.run_check("import sys; print(sys.argv[1]); print('stderr', file=sys.stderr)", literal)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = self.receipt()
        self.assertEqual(receipt["state"], "completed")
        self.assertEqual(receipt["command_returncode"], 0)
        self.assertEqual(receipt["stdout"]["text"], literal + "\n")
        self.assertEqual(receipt["stderr"]["text"], "stderr\n")
        self.assertTrue(receipt["stdout"]["complete"])
        self.assertFalse((self.root / "should-not-exist").exists())
        item = receipt["artifacts"][0]
        self.assertEqual(item["before"]["sha256"], hashlib.sha256(self.artifact.read_bytes()).hexdigest())
        self.assertEqual(item["before"], item["after"])
        self.assertFalse(item["changed"])
        self.assertIn("+00:00", receipt["started_at"])
        self.assertGreaterEqual(receipt["duration_seconds"], 0)
        if os.name == "posix":
            self.assertEqual((self.root / "receipt.json").stat().st_mode & 0o777, 0o600)

    def test_command_failure_is_saved_and_propagated(self):
        result = self.run_check("import sys; print('acceptance failed'); sys.exit(7)")
        self.assertEqual(result.returncode, 7)
        self.assertEqual(self.receipt()["command_returncode"], 7)
        self.assertEqual(self.receipt()["recorder_exit_code"], 7)
        self.assertEqual(self.receipt()["state"], "completed")
        self.assertIn("acceptance failed", self.receipt()["stdout"]["text"])

    def test_existing_receipt_stops_before_command_executes(self):
        (self.root / "receipt.json").write_text("preserve me", encoding="utf-8")
        result = self.run_check("from pathlib import Path; Path('executed').touch()")
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.root / "executed").exists())
        self.assertEqual((self.root / "receipt.json").read_text(), "preserve me")

    def test_bad_inputs_stop_before_command_executes(self):
        for timeout in ("0", "-1", "nan", "inf", "3601"):
            with self.subTest(timeout=timeout):
                result = self.run_check("from pathlib import Path; Path('executed').touch()", timeout=timeout)
                self.assertEqual(result.returncode, 2)
                self.assertFalse((self.root / "executed").exists())
                self.assertFalse((self.root / "receipt.json").exists())
        self.artifact.unlink()
        result = self.run_check("from pathlib import Path; Path('executed').touch()")
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.root / "executed").exists())

    def test_deleted_or_replaced_receipt_is_not_reported_as_saved(self):
        for replacement in (False, True):
            with self.subTest(replacement=replacement):
                name = "replaced.json" if replacement else "deleted.json"
                program = "from pathlib import Path; p=Path({!r}); p.unlink(); print('command ran')".format(name)
                if replacement:
                    program += "; p.write_text('replacement content')"
                result = self.run_check(program, output=name)
                self.assertEqual(result.returncode, 125, result.stderr)
                self.assertNotIn("Saved ", result.stdout)
                self.assertIn("may have run", result.stderr)
                if replacement:
                    self.assertEqual((self.root / name).read_text(), "replacement content")
                else:
                    self.assertFalse((self.root / name).exists())

    def test_large_streams_are_drained_with_bounded_text_and_explicit_truncation(self):
        size = 200000
        result = self.run_check("import sys; sys.stdout.buffer.write(b'A'*200000); sys.stderr.buffer.write(b'B'*200000)")
        self.assertEqual(result.returncode, 0, result.stderr)
        for name, content in (("stdout", b"A" * size), ("stderr", b"B" * size)):
            stream = self.receipt()[name]
            self.assertEqual(stream["bytes_observed"], size)
            self.assertEqual(stream["bytes_retained"], 65536)
            self.assertEqual(len(stream["text"]), 65536)
            self.assertTrue(stream["truncated"])
            self.assertTrue(stream["complete"])
            self.assertEqual(stream["observed_sha256"], hashlib.sha256(content).hexdigest())

    def test_changed_and_removed_artifacts_are_visible(self):
        result = self.run_check("from pathlib import Path; Path('checked.py').write_text('changed')")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.receipt()["artifacts"][0]["changed"])
        result = self.run_check("from pathlib import Path; Path('checked.py').unlink()", output="removed.json")
        self.assertEqual(result.returncode, 125, result.stderr)
        receipt = self.receipt("removed.json")
        self.assertEqual(receipt["command_returncode"], 0)
        self.assertEqual(receipt["state"], "capture_error")
        self.assertIsNone(receipt["artifacts"][0]["after"])

    def test_timeout_keeps_partial_output_and_fails(self):
        result = self.run_check("import time; print('started', flush=True); time.sleep(30)", timeout="1")
        self.assertEqual(result.returncode, 124, result.stderr)
        receipt = self.receipt()
        self.assertEqual(receipt["state"], "timed_out")
        self.assertEqual(receipt["stdout"]["text"], "started\n")
        self.assertLess(receipt["duration_seconds"], 6)

    @unittest.skipUnless(os.name == "posix", "POSIX process-group semantics")
    def test_timeout_also_closes_pipes_inherited_by_children(self):
        program = "import subprocess,sys; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); print('parent exited', flush=True)"
        result = self.run_check(program, timeout="1")
        self.assertEqual(result.returncode, 124, result.stderr)
        receipt = self.receipt()
        self.assertEqual(receipt["command_returncode"], 0)
        self.assertEqual(receipt["state"], "timed_out")
        self.assertTrue(receipt["stdout"]["complete"])
        self.assertTrue(receipt["stderr"]["complete"])

    def test_missing_executable_is_not_reported_as_a_completed_check(self):
        result = subprocess.run([sys.executable, str(CAPTURE), "--output", "receipt.json",
                                 "--artifact", "checked.py", "--", str(self.root / "does-not-exist")],
                                cwd=self.root, capture_output=True, text=True, timeout=5, check=False)
        self.assertEqual(result.returncode, 125)
        self.assertEqual(self.receipt()["state"], "not_started")
        self.assertIsNone(self.receipt()["command_returncode"])

    @unittest.skipUnless(os.name == "posix", "POSIX signal return code")
    def test_signal_exit_remains_a_failure(self):
        result = self.run_check("import os,signal; os.kill(os.getpid(), signal.SIGTERM)")
        self.assertEqual(result.returncode, 128 + signal.SIGTERM)
        self.assertEqual(self.receipt()["command_returncode"], -signal.SIGTERM)
    def test_red_control_passes_when_the_check_fails_on_the_break(self):
        result = self.run_check("import sys; print('assertion failed'); sys.exit(3)", extra=("--expect-failure",))
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = self.receipt()
        self.assertEqual(receipt["command_returncode"], 3)
        self.assertEqual(receipt["recorder_exit_code"], 0)
        self.assertEqual(receipt["expectation"], "command fails (red control)")
        self.assertIs(receipt["expectation_met"], True)
        self.assertIn("failed as expected", result.stdout)

    def test_red_control_fails_when_the_check_stays_green(self):
        result = self.run_check("print('all good')", extra=("--expect-failure",))
        self.assertEqual(result.returncode, 1, result.stderr)
        receipt = self.receipt()
        self.assertEqual(receipt["command_returncode"], 0)
        self.assertEqual(receipt["recorder_exit_code"], 1)
        self.assertIs(receipt["expectation_met"], False)
        self.assertIn("cannot see this break", result.stdout)

    def test_red_control_timeout_is_not_counted_as_the_expected_failure(self):
        result = self.run_check("import time; time.sleep(30)", timeout="1", extra=("--expect-failure",))
        self.assertEqual(result.returncode, 124, result.stderr)
        self.assertIsNone(self.receipt()["expectation_met"])

    def test_red_control_launch_error_is_not_counted_as_the_expected_failure(self):
        result = subprocess.run([sys.executable, str(CAPTURE), "--output", "receipt.json", "--expect-failure",
                                 "--artifact", "checked.py", "--", str(self.root / "does-not-exist")],
                                cwd=self.root, capture_output=True, text=True, timeout=5, check=False)
        self.assertEqual(result.returncode, 125)
        self.assertIsNone(self.receipt()["expectation_met"])

    @unittest.skipUnless(os.name == "posix", "POSIX signal return code")
    def test_red_control_signal_death_is_not_counted_as_the_expected_failure(self):
        result = self.run_check("import os,signal; os.kill(os.getpid(), signal.SIGKILL)", extra=("--expect-failure",))
        self.assertEqual(result.returncode, 128 + signal.SIGKILL)
        self.assertIsNone(self.receipt()["expectation_met"])
        self.assertNotIn("Red control:", result.stdout)

    def test_red_control_removed_artifact_is_a_capture_error_not_a_pass(self):
        result = self.run_check("import os,sys; os.remove('checked.py'); sys.exit(1)", extra=("--expect-failure",))
        self.assertEqual(result.returncode, 125, result.stderr)
        self.assertEqual(self.receipt()["state"], "capture_error")
        self.assertIsNone(self.receipt()["expectation_met"])
        self.assertNotIn("Red control:", result.stdout)

    def test_plain_receipt_has_no_expectation_fields(self):
        self.run_check("print('ok')")
        self.assertNotIn("expectation", self.receipt())
        self.assertNotIn("expectation_met", self.receipt())

if __name__ == "__main__":
    unittest.main()
