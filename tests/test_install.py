"""Fresh-project installation test: install into an unrelated empty project
and use the bundle exactly as the README describes (stdlib only)."""

from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "scripts" / "install.py"


class InstallTests(unittest.TestCase):
    def test_fresh_project_install_and_first_check(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            sentinel = target / "TRACKER.md"
            sentinel.write_text("my existing tracker — do not touch\n", encoding="utf-8")
            first = subprocess.run([sys.executable, str(INSTALLER), "--target", str(target), "--agent", "claude"],
                                   capture_output=True, text=True, check=False)
            self.assertEqual(first.returncode, 0, first.stderr)
            battery = target / "tools" / "aplus-loop" / "battery.py"
            skill = target / ".claude" / "skills" / "aplus-loop" / "SKILL.md"
            self.assertTrue(battery.exists())
            self.assertTrue((target / "tools" / "aplus-loop" / "RUBRIC.md").exists())
            self.assertTrue(skill.exists())
            self.assertIn("tools/aplus-loop/battery.py", skill.read_text(encoding="utf-8"))
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "my existing tracker — do not touch\n")
            # Second run is idempotent and still preserves the tracker.
            second = subprocess.run([sys.executable, str(INSTALLER), "--target", str(target)],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("kept existing", second.stdout)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "my existing tracker — do not touch\n")
            # The installed checker runs against the installed template copy.
            template = target / "tools" / "aplus-loop" / "TRACKER.template.md"
            summary = subprocess.run([sys.executable, str(battery), str(template)],
                                     capture_output=True, text=True, check=False)
            self.assertEqual(summary.returncode, 0, summary.stderr)
            cycle = subprocess.run([sys.executable, str(battery), str(template), "--check-cycle"],
                                   capture_output=True, text=True, check=False)
            self.assertEqual(cycle.returncode, 1, cycle.stdout)
            self.assertIn("record complete:      no", cycle.stdout)



class InstallationSafetyTests(unittest.TestCase):
    def install(self, project, *flags):
        return subprocess.run([sys.executable, str(INSTALLER), "--target", str(project), *flags],
                              capture_output=True, text=True, check=False)

    def test_fresh_project_with_spaces_runs_the_complete_local_bundle(self):
        with tempfile.TemporaryDirectory(prefix="aplus project ") as directory:
            project = Path(directory)
            result = self.install(project, "--agent", "both")
            self.assertEqual(result.returncode, 0, result.stderr)
            for path in (".claude/skills/aplus-loop/SKILL.md", ".cursor/rules/aplus-loop.mdc",
                         "tools/aplus-loop/RUBRIC.md", "tools/aplus-loop/CYCLE_RECORD.md", "TRACKER.md"):
                self.assertTrue((project / path).is_file(), path)
            demo = subprocess.run([sys.executable, "tools/aplus-loop/battery.py", "tools/aplus-loop/DEMO.md", "--strict"],
                                  cwd=project, capture_output=True, text=True, check=False)
            self.assertEqual(demo.returncode, 0, demo.stderr)
            self.assertIn("45.0/100", demo.stdout)
            blank = subprocess.run([sys.executable, "tools/aplus-loop/battery.py", "TRACKER.md", "--check-cycle"],
                                   cwd=project, capture_output=True, text=True, check=False)
            self.assertEqual(blank.returncode, 1, blank.stderr)
            self.assertIn("(tools/aplus-loop/RUBRIC.md)", (project / "TRACKER.md").read_text())
            self.assertNotIn("python3 scripts/battery.py", (project / "tools/aplus-loop/CYCLE_RECORD.md").read_text())

    def test_fresh_project_gets_outcome_reader_claim_gate_and_outreach_starter(self):
        with tempfile.TemporaryDirectory(prefix="aplus project ") as directory:
            project = Path(directory)
            result = self.install(project, "--agent", "none")
            self.assertEqual(result.returncode, 0, result.stderr)
            reader = subprocess.run([sys.executable, "tools/aplus-loop/outcome_reader.py", "--help"],
                                    cwd=project, capture_output=True, text=True, check=False)
            self.assertEqual(reader.returncode, 0, reader.stderr)
            self.assertIn("STRIPE_API_KEY", reader.stdout)
            gate = subprocess.run([sys.executable, "tools/aplus-loop/claim_gate.py"], input='{"last_assistant_message": "Done."}',
                                  cwd=project, capture_output=True, text=True, check=False)
            self.assertEqual(gate.returncode, 0, gate.stderr)
            self.assertIn('"block"', gate.stdout)
            starter = subprocess.run([sys.executable, "tools/aplus-loop/battery.py", "tools/aplus-loop/OUTREACH_STARTER.md",
                                      "--strict"], cwd=project, capture_output=True, text=True, check=False)
            self.assertEqual(starter.returncode, 0, starter.stdout + starter.stderr)
            for guide in ("OUTCOME_READERS.md", "OUTREACH_STARTER.md"):
                text = (project / "tools/aplus-loop" / guide).read_text()
                self.assertNotIn("scripts/outcome_reader.py", text, guide)
                self.assertNotIn("python3 scripts/battery.py", text, guide)
            self.assertIn("tools/aplus-loop/claim_gate.py", (project / "tools/aplus-loop/CLAIM_GATE.md").read_text())

    def test_existing_tracker_and_instruction_files_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            originals = {name: ("Existing " + name).encode() for name in ("TRACKER.md", "AGENTS.md", "CLAUDE.md")}
            for name, content in originals.items():
                (project / name).write_bytes(content)
            result = self.install(project, "--agent", "none")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((project / ".cursor").exists())
            self.assertFalse((project / ".claude").exists())
            for name, content in originals.items():
                self.assertEqual((project / name).read_bytes(), content)

    def test_installed_guide_works_after_source_clone_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, project = root / "source-clone", root / "unrelated-project"
            shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            result = subprocess.run(
                [sys.executable, str(source / "scripts/install.py"), "--target", str(project), "--agent", "none"],
                capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            shutil.rmtree(source)

            guide = project / "tools/aplus-loop/GETTING_STARTED.md"
            self.assertTrue(guide.is_file())
            content = guide.read_text(encoding="utf-8")
            # Every local reference remains usable without the source clone.
            links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", content)
            self.assertTrue(links)
            for link in links:
                if "://" not in link and not link.startswith("#"):
                    self.assertTrue((guide.parent / link.split("#", 1)[0]).is_file(), link)

            # Use the documented teaching record, then execute the guide's
            # actual local commands; no assertions depend on prose wording.
            examples = re.findall(r"```markdown\n(.*?)\n```", content, re.DOTALL)
            self.assertEqual(len(examples), 1)
            (project / "TRACKER.md").write_text(examples[0] + "\n", encoding="utf-8")
            commands = re.findall(r"```sh\n(.*?)\n```", content, re.DOTALL)
            self.assertTrue(commands)
            for block in commands:
                for line in block.replace("\\\n", "").splitlines():
                    args = shlex.split(line, comments=True)
                    if not args:
                        continue
                    if args[0] != "python3":
                        # Optional third-party steps (npx thumbgate ...) need the network and would
                        # act on placeholder text; the local bundle is what this test covers.
                        continue
                    if args[0] == "python3":
                        args[0] = sys.executable
                    checked = subprocess.run(args, cwd=project, capture_output=True, text=True, check=False)
                    self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

    def test_conflicting_adapter_stops_before_any_bundle_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            adapter = project / ".cursor/rules/aplus-loop.mdc"
            adapter.parent.mkdir(parents=True)
            adapter.write_text("Existing customized rule", encoding="utf-8")
            result = self.install(project, "--agent", "both")
            self.assertEqual(result.returncode, 1)
            self.assertIn("stopped before writing", result.stderr)
            self.assertFalse((project / "tools").exists())
            self.assertFalse((project / ".claude").exists())
            self.assertFalse((project / "TRACKER.md").exists())
            self.assertEqual(adapter.read_text(), "Existing customized rule")

    def test_conflicting_checker_does_not_create_a_mixed_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            checker = project / "tools/aplus-loop/battery.py"
            checker.parent.mkdir(parents=True)
            checker.write_text("old or customized checker", encoding="utf-8")
            result = self.install(project)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(checker.read_text(), "old or customized checker")
            self.assertFalse((project / ".claude").exists())
            self.assertFalse((project / "TRACKER.md").exists())
            self.assertEqual([p.name for p in checker.parent.iterdir()], ["battery.py"])

    def test_repeating_identical_install_does_not_rewrite_files(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            first = self.install(project)
            self.assertEqual(first.returncode, 0, first.stderr)
            before = {p.relative_to(project): (p.read_bytes(), p.stat().st_mtime_ns)
                      for p in project.rglob("*") if p.is_file()}
            second = self.install(project)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertNotIn("wrote:", second.stdout)
            after = {p.relative_to(project): (p.read_bytes(), p.stat().st_mtime_ns)
                     for p in project.rglob("*") if p.is_file()}
            self.assertEqual(before, after)

    def test_destination_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            project = Path(directory)
            try:
                (project / "tools").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("symlink creation is unavailable")
            result = self.install(project)
            self.assertEqual(result.returncode, 1)
            self.assertIn("symlink", result.stderr)
            self.assertEqual(list(Path(outside).iterdir()), [])
            self.assertFalse((project / ".claude").exists())

    def test_new_target_is_created_and_file_target_is_a_friendly_error(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "new-project"
            result = self.install(project, "--agent", "none")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((project / "TRACKER.md").exists())
            invalid = Path(directory) / "a-file"
            invalid.write_text("keep", encoding="utf-8")
            result = self.install(invalid)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(invalid.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
