"""Gate tests: executable Check commands, Freshness limits and agents: rules (stdlib only)."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "battery.py"
PY = Path(sys.executable).as_posix()
HEADER = ("| # | Item | Grade | Evidence | Next move | Check | Freshness | Status |\n"
          "|---|---|---|---|---|---|---|---|\n")
NOW = "2026-11-30T12:00:00Z"


def row(number, check="", fresh="", status="active"):
    return "| {} | Item {} | 40 | Synthetic evidence | Next step | {} | {} | {} |\n".format(
        number, number, check, fresh, status)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def run_battery(self, rows, *flags, agents=None):
        (self.root / "TRACKER.md").write_text(HEADER + "".join(rows), encoding="utf-8")
        if agents is not None:
            (self.root / "AGENTS.md").write_text(agents, encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), "TRACKER.md", "--now", NOW, *flags],
                              cwd=str(self.root), capture_output=True, text=True, check=False)

    def gates(self, rows, *flags, agents=None):
        result = self.run_battery(rows, "--run-checks", "--json", *flags, agents=agents)
        return result, json.loads(result.stdout)

    def write_json(self, value, name="data.json"):
        (self.root / name).write_text(json.dumps({"meta": {"generated_at": value}}), encoding="utf-8")

    # --- Check column -----------------------------------------------------

    def test_passing_and_failing_commands_set_exit_code(self):
        result, report = self.gates([row(1, "`{} -c \"pass\"`".format(PY))])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(report["gates"][0]["passed"])
        result, report = self.gates([row(1, "`{} -c \"import sys; print('boom'); sys.exit(4)\"`".format(PY))])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["status"], "gate_failed")
        self.assertEqual(report["gates"][0]["exit_code"], 4)
        self.assertIn("boom", report["gates"][0]["detail"])

    def test_commands_do_not_run_without_flag(self):
        marker = self.root / "ran.txt"
        check = "`{} -c \"open('ran.txt', 'w').write('x')\"`".format(PY)
        result = self.run_battery([row(1, check)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(marker.exists(), "a Check command ran without --run-checks")
        self.assertIn("1 declared, not run", result.stdout)
        self.run_battery([row(1, check)], "--run-checks")
        self.assertTrue(marker.exists())

    def test_inactive_rows_are_not_executed(self):
        result, report = self.gates([row(1, "`{} -c \"import sys; sys.exit(1)\"`".format(PY), status="paused")])
        self.assertEqual(result.returncode, 0)
        self.assertEqual(report["gates"], [])

    def test_missing_command_and_timeout_fail(self):
        result, report = self.gates([row(1, "`definitely-not-a-real-command-xyz`")])
        self.assertEqual(result.returncode, 1)
        self.assertIn("command not found", report["gates"][0]["detail"])
        result, report = self.gates([row(1, "`{} -c \"import time; time.sleep(5)\"`".format(PY))],
                                    "--check-timeout", "1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("timed out", report["gates"][0]["detail"])

    def test_timeout_stops_child_processes(self):
        if sys.platform == "win32":
            self.skipTest("process groups are POSIX-only")
        child = "import time; time.sleep(2); open('late.txt', 'w').write('x')"
        parent = "import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {!r}]); time.sleep(10)".format(child)
        result, report = self.gates([row(1, "`{} -c \"{}\"`".format(PY, parent.replace('"', '\\"')))],
                                    "--check-timeout", "1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("timed out", report["gates"][0]["detail"])
        import time
        time.sleep(2.5)
        self.assertFalse((self.root / "late.txt").exists(), "a child of a timed-out gate kept running")

    def test_diff_and_run_checks_together(self):
        two = HEADER + row(1, "`{} -c \"pass\"`".format(PY)) + "\n" + HEADER + row(1, "`{} -c \"pass\"`".format(PY))
        (self.root / "TRACKER.md").write_text(two, encoding="utf-8")
        result = subprocess.run([sys.executable, str(SCRIPT), "TRACKER.md", "--diff", "--run-checks", "--json"],
                                cwd=str(self.root), capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(json.loads(result.stdout)["gates"][0]["passed"])

    def test_no_shell_interpretation(self):
        result, report = self.gates([row(1, "`{} -c \"import sys; sys.exit(0)\" ; false`".format(PY))])
        self.assertEqual(result.returncode, 0, "';' must be an argument, not a shell separator")

    def test_unbalanced_quote_is_usage_error(self):
        result = self.run_battery([row(1, "`echo \"unterminated`")])
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot be parsed", result.stderr)

    # --- Freshness column -------------------------------------------------

    def test_json_freshness_within_and_past_limit(self):
        fresh = "`json:data.json#meta.generated_at <= 7d`"
        self.write_json("2026-11-28T09:00:00+00:00")
        result, report = self.gates([row(1, fresh=fresh)])
        self.assertEqual(result.returncode, 0, report)
        self.write_json("2026-11-03T13:30:00.958951+00:00")
        result, report = self.gates([row(1, fresh=fresh)])
        self.assertEqual(result.returncode, 1)
        self.assertIn("STALE", report["gates"][0]["detail"])
        self.assertIn("limit 7d", report["gates"][0]["detail"])
        self.assertEqual(report["gates"][0]["age_seconds"], 2327399)

    def test_freshness_accepts_z_suffix_and_bare_date(self):
        for value in ("2026-11-30T10:00:00Z", "2026-11-30"):
            self.write_json(value)
            result, _ = self.gates([row(1, fresh="json:data.json#meta.generated_at <= 36h")])
            self.assertEqual(result.returncode, 0, value)

    def test_future_missing_and_bad_values_fail(self):
        fresh = "json:data.json#meta.generated_at <= 7d"
        for value, message in (("2027-01-01T00:00:00Z", "in the future"), ("yesterday", "ISO 8601"),
                               (None, "must be a string")):
            self.write_json(value)
            result, report = self.gates([row(1, fresh=fresh)])
            self.assertEqual(result.returncode, 1, value)
            self.assertIn(message, report["gates"][0]["detail"])
        result, report = self.gates([row(1, fresh="json:data.json#meta.missing <= 7d")])
        self.assertIn("has no key", report["gates"][0]["detail"])
        result, report = self.gates([row(1, fresh="json:absent.json#a <= 7d")])
        self.assertEqual(result.returncode, 1)

    def test_paths_cannot_escape_root(self):
        result, report = self.gates([row(1, fresh="json:../outside.json#a <= 7d")])
        self.assertEqual(result.returncode, 1)
        self.assertIn("escapes the project root", report["gates"][0]["detail"])

    def test_malformed_freshness_is_usage_error(self):
        for spec in ("json:data.json <= 7d", "json:data.json#a <= 7 days", "json:data.json#a <= 0d", "git:x.json"):
            result = self.run_battery([row(1, fresh=spec)])
            self.assertEqual(result.returncode, 2, spec)

    def test_declared_as_of_format_still_works_beside_gates(self):
        result = self.run_battery([row(1, fresh="source=lot catalog; as-of=2026-11-03; max-age-days=7")],
                                  "--strict", "--today", "2026-11-30", "--json")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual([w["code"] for w in json.loads(result.stdout)["warnings"]], ["stale_data"])
        result = self.run_battery([row(1, fresh="data.json <= 7d")], "--strict")
        self.assertEqual(result.returncode, 1, "a non-gate cell falls back to the declared format and warns")

    def test_git_freshness_and_shallow_refusal(self):
        def git(*args, cwd=self.root, env_date=None):
            import os
            env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
            if env_date:
                env.update(GIT_AUTHOR_DATE=env_date, GIT_COMMITTER_DATE=env_date)
            subprocess.run(["git", *args], cwd=str(cwd), env=env, check=True, capture_output=True)
        git("init", "-q")
        (self.root / "lots.json").write_text("{}", encoding="utf-8")
        git("add", "lots.json")
        git("commit", "-qm", "data", env_date="2026-11-03T13:30:00+00:00")
        (self.root / "other.txt").write_text("x", encoding="utf-8")
        git("add", "other.txt")
        git("commit", "-qm", "unrelated", env_date="2026-11-29T00:00:00+00:00")
        result, report = self.gates([row(1, fresh="git:lots.json <= 7d")])
        self.assertEqual(result.returncode, 1, report)
        self.assertIn("STALE", report["gates"][0]["detail"])
        result, report = self.gates([row(1, fresh="git:other.txt <= 7d")])
        self.assertEqual(result.returncode, 0, report)

        shallow = self.root / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", self.root.as_uri(), str(shallow)],
                       check=True, capture_output=True)
        (shallow / "TRACKER.md").write_text(HEADER + row(1, fresh="git:lots.json <= 7d"), encoding="utf-8")
        result = subprocess.run([sys.executable, str(SCRIPT), "TRACKER.md", "--run-checks", "--json", "--now", NOW],
                                cwd=str(shallow), capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("shallow clone", json.loads(result.stdout)["gates"][0]["detail"])

    # --- agents: rules ----------------------------------------------------

    AGENTS = ("# Rules\n\n## Desk pre-merge gate\n\nBefore merging `public/desk/`, run "
              "`{py} -c \"print('desk ok')\"`. Do not merge if it fails.\n\n"
              "## Two commands\n\nRun `{py} -c \"pass\"` and `{py} -c \"print(1)\"`.\n").format(py=PY)

    def test_agents_section_resolves_its_single_command(self):
        result, report = self.gates([row(1, "agents:#desk-pre-merge-gate")], agents=self.AGENTS)
        self.assertEqual(result.returncode, 0, report)
        gate = report["gates"][0]
        self.assertEqual(gate["rule_source"], "AGENTS.md § Desk pre-merge gate")
        self.assertIn("desk ok", gate["command"])

    def test_agents_pinned_command_must_appear_verbatim(self):
        pinned = "agents:`{} -c \"pass\"`".format(PY)
        result, report = self.gates([row(1, pinned)], agents=self.AGENTS)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["gates"][0]["rule_source"], "AGENTS.md § Two commands")
        result, report = self.gates([row(1, "agents:`{} -c \"print(2)\"`".format(PY))], agents=self.AGENTS)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no longer names", report["gates"][0]["detail"])

    def test_agents_drift_and_ambiguity_fail(self):
        result, report = self.gates([row(1, "agents:#renamed-rule")], agents=self.AGENTS)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no section", report["gates"][0]["detail"])
        result, report = self.gates([row(1, "agents:#two-commands")], agents=self.AGENTS)
        self.assertEqual(result.returncode, 1)
        self.assertIn("2 runnable commands", report["gates"][0]["detail"])
        (self.root / "AGENTS.md").unlink()
        result, report = self.gates([row(1, "agents:#desk-pre-merge-gate")])
        self.assertIn("AGENTS.md not found", report["gates"][0]["detail"])

    def test_text_report_lists_each_gate(self):
        self.write_json("2026-11-03T00:00:00Z")
        result = self.run_battery([row(1, "`{} -c \"pass\"`".format(PY), "json:data.json#meta.generated_at <= 7d")],
                                  "--run-checks")
        self.assertEqual(result.returncode, 1)
        self.assertIn("gates:        1 of 2 passed", result.stdout)
        self.assertIn("PASS [row 1] check", result.stdout)
        self.assertIn("FAIL [row 1] freshness", result.stdout)


if __name__ == "__main__":
    unittest.main()
