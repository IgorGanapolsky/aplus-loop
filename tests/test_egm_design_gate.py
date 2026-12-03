import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "egm_design_gate", str(Path(__file__).resolve().parents[1] / "scripts" / "egm_design_gate.py"))
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)

DOC = "# Feature\n\n## Alternatives Considered\n\nNone fit.\n\n## Detailed Implementation Plan\n\n- app.py\n"
STAGES = ("comprehension_report.md", "critic_report.md", "implementation_readiness_report.md")


def write_stages(d):
    for name in STAGES:
        (d / name).write_text("# report\n")

BIG = [{"filename": "src/app.py", "additions": 380, "deletions": 40}]
SMALL = [{"filename": "src/app.py", "additions": 10, "deletions": 2}]
FOLDER = "Design: docs/designs/2026-12-03-feature/"


class GateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        os.environ.pop("GITHUB_STEP_SUMMARY", None)

    def tearDown(self):
        self._tmp.cleanup()

    def ready(self, verdict="EGM verdict: GO (open blockers: 0)"):
        d = self.root / "docs/designs/2026-12-03-feature"
        d.mkdir(parents=True)
        (d / "design.md").write_text(DOC)
        (d / "consolidated_review_report.md").write_text("# Review\n\n" + verdict + "\n")
        write_stages(d)
        return d

    def run_gate(self, body, files=BIG, author="igor"):
        return gate.evaluate(body, author, files, self.root)

    def test_small_change_passes_without_design(self):
        ok, msg = self.run_gate("", SMALL)
        self.assertTrue(ok)
        self.assertIn("small change", msg)

    def test_big_change_without_design_fails_and_names_the_fix(self):
        ok, msg = self.run_gate("Adds a feature")
        self.assertFalse(ok)
        self.assertIn("Design: docs/designs/", msg)
        self.assertIn("EGM: skip", msg)

    def test_non_code_files_do_not_count(self):
        names = ("tests/test_x.py", "docs/guide.md", "package-lock.json", "src/x.test.ts", "web/a.spec.js",
                 "macos/DayglassTests/FooTests.swift", "Tests/BarTest.swift", "pkg/foo_test.go",
                 "README.md", "assets/logo.svg", "uv.lock", "go.sum", "App/Package.resolved",
                 "App.xcodeproj/project.pbxproj", "docs/skills/x.md")
        self.assertEqual(gate.code_lines([{"filename": n, "additions": 900, "deletions": 0} for n in names]), 0)

    def test_code_files_count(self):
        names = ("macos/Dayglass/App.swift", "macos/Dayglass/Latest.swift", "src/Contest.swift",
                 ".claude/skills/egm-run/SKILL.md", "agents/critic.md", ".github/workflows/ci.yml", "src/contests/a.py")
        for n in names:
            self.assertTrue(gate.is_code(n), n)

    def test_ready_design_folder_passes(self):
        self.ready()
        ok, msg = self.run_gate("Design: `docs/designs/2026-12-03-feature/`")
        self.assertTrue(ok, msg)

    def test_draft_not_renamed_fails(self):
        d = self.ready()
        (d / "design.md").rename(d / "design_draft.md")
        ok, msg = self.run_gate(FOLDER)
        self.assertFalse(ok)
        self.assertIn("design.md", msg)

    def test_missing_report_fails(self):
        d = self.ready()
        (d / "consolidated_review_report.md").unlink()
        self.assertFalse(self.run_gate(FOLDER)[0])

    def test_report_without_go_verdict_fails(self):
        self.ready("EGM verdict: NO-GO (open blockers: 2)")
        ok, msg = self.run_gate(FOLDER)
        self.assertFalse(ok)
        self.assertIn("EGM verdict: GO", msg)

    def test_go_with_open_blockers_or_buried_verdict_fails(self):
        d = self.ready("EGM verdict: GO (open blockers: 3)")
        self.assertFalse(self.run_gate(FOLDER)[0])
        (d / "consolidated_review_report.md").write_text(
            "# R\n\na\n\nb\n\nc\n\nd\n\nEGM verdict: GO (open blockers: 0)\n")
        self.assertFalse(self.run_gate(FOLDER)[0])

    def test_designs_root_itself_is_rejected(self):
        self.ready()
        (self.root / "docs/designs/old.review.md").write_text("r")
        for line in ("Design: docs/designs/", "Design: docs/designs/."):
            self.assertFalse(self.run_gate(line)[0], line)

    def test_legacy_single_file_needs_exact_sibling(self):
        d = self.root / "docs/designs"
        d.mkdir(parents=True)
        (d / "grounded-answers.md").write_text("# x")
        (d / "other.review.md").write_text("r")
        self.assertFalse(self.run_gate("Design: docs/designs/grounded-answers.md")[0])
        (d / "grounded-answers.review.md").write_text("r")
        self.assertTrue(self.run_gate("Design: docs/designs/grounded-answers.md")[0])
        (d / "audit.md").write_text("# x")
        (d / "audit-review.md").write_text("r")
        self.assertTrue(self.run_gate("Design: docs/designs/audit.md")[0])

    def test_missing_and_escaping_paths_fail(self):
        self.assertIn("not in this branch", self.run_gate("Design: docs/designs/nope/")[1])
        self.assertFalse(self.run_gate("Design: docs/designs/../../etc/passwd")[0])

    def test_typo_in_design_path_fails_even_on_small_pr(self):
        self.assertFalse(self.run_gate("Design: docs/designs/typo/", SMALL)[0])

    def test_skip_needs_known_category_and_reason(self):
        self.assertFalse(self.run_gate("EGM: skip - just because it is fine")[0])
        self.assertFalse(self.run_gate("EGM: skip - weird: a long enough reason")[0])
        self.assertFalse(self.run_gate("EGM: skip - mechanical: n/a")[0])
        ok, msg = self.run_gate("EGM: skip - mechanical: rename only, no behavior change")
        self.assertTrue(ok)
        self.assertIn("(mechanical)", msg)

    def test_template_comment_does_not_count(self):
        body = "<!--\n  Design: docs/designs/<YYYY-MM-DD-slug>/\n  EGM: skip - other: a long enough reason\n-->"
        self.assertTrue(self.run_gate(body, SMALL)[0])
        self.assertFalse(self.run_gate(body)[0])

    def test_bots_exempt(self):
        self.assertTrue(self.run_gate("", author="dependabot[bot]")[0])
        self.assertTrue(gate.evaluate("", "some-app[bot]", BIG, self.root, is_bot=True)[0])

    def test_fenced_and_quoted_lines_do_not_count(self):
        self.ready()
        body = "```\nDesign: docs/designs/2026-12-03-feature/\n```\n> EGM: skip - other: quoted from elsewhere"
        self.assertFalse(self.run_gate(body)[0])

    def test_missing_stage_report_fails(self):
        d = self.ready()
        (d / "critic_report.md").unlink()
        ok, msg = self.run_gate("Design: docs/designs/2026-12-03-feature/")
        self.assertFalse(ok)
        self.assertIn("critic_report.md", msg)

    def test_design_without_alternatives_or_plan_fails(self):
        d = self.ready()
        (d / "design.md").write_text("# Feature\n\nJust do it.\n")
        ok, msg = self.run_gate("Design: docs/designs/2026-12-03-feature/")
        self.assertFalse(ok)
        self.assertIn("Alternatives Considered", msg)
        self.assertIn("Implementation Plan", msg)

    def test_heading_split_across_lines_does_not_count(self):
        names = {"design.md", "consolidated_review_report.md", *STAGES}
        split = "#\nAlternatives Considered\n\n#\nImplementation Plan\n"
        msg = gate.design_status(names, "EGM verdict: GO (open blockers: 0)", False, split)
        self.assertIn("Alternatives Considered", msg or "")
        nospace = "#Alternatives Considered\n\n#Implementation Plan\n"
        msg = gate.design_status(names, "EGM verdict: GO (open blockers: 0)", False, nospace)
        self.assertIn("Implementation Plan", msg or "")

    def test_remote_design_fetch_failure_is_not_verified(self):
        rel = "docs/designs/2026-12-03-feature"
        listing = [{"name": n, "type": "file"} for n in ("design.md", "consolidated_review_report.md", *STAGES)]
        import base64
        report = {"content": base64.b64encode(b"EGM verdict: GO (open blockers: 0)\n").decode()}
        api = FakeApi([], {}, {"/contents/" + rel: listing, "/contents/" + rel + "/consolidated_review_report.md": report})
        self.assertFalse(gate.remote_design_ok(api, rel, "abc"))

    def test_design_status_rules(self):
        names = {"design.md", "consolidated_review_report.md", *STAGES}
        self.assertIsNone(gate.design_status(names, "EGM verdict: GO (open blockers: 0)", False, DOC))
        self.assertIsNone(gate.design_status(set(), "", True))
        self.assertTrue(gate.design_status({"design.md"}, "", False))

    def test_check_cli_exit_codes(self):
        ev, fl = self.root / "e.json", self.root / "f.json"
        fl.write_text(json.dumps(BIG))
        args = ["check", "--event", str(ev), "--files", str(fl), "--root", str(self.root)]
        ev.write_text(json.dumps({"pull_request": {"body": "", "user": {"login": "igor"}}}))
        self.assertEqual(gate.main(args), 1)
        ev.write_text(json.dumps({"pull_request": {"body": "EGM: skip - rollout: design lives in aplus-loop",
                                                   "user": {"login": "igor"}}}))
        self.assertEqual(gate.main(args), 0)

    def test_tilde_fence_ignored_and_cli_bot_type(self):
        self.ready()
        self.assertFalse(self.run_gate("~~~\nDesign: docs/designs/2026-12-03-feature/\n~~~")[0])
        ev, fl = self.root / "e.json", self.root / "f.json"
        fl.write_text(json.dumps(BIG))
        ev.write_text(json.dumps({"pull_request": {"body": "", "user": {"login": "app", "type": "Bot"}}}))
        self.assertEqual(gate.main(["check", "--event", str(ev), "--files", str(fl), "--root", str(self.root)]), 0)

    def test_verdict_must_be_exact(self):
        self.ready("egm verdict: go (open blockers: 0)")
        self.assertFalse(self.run_gate(FOLDER)[0])


    def test_bare_root_and_bold_colon_on_small_pr(self):
        with tempfile.TemporaryDirectory() as root:
            ok, msg = gate.evaluate("Design: docs/designs/", "u", [], Path(root))
            self.assertFalse(ok, msg)
            ok, msg = gate.evaluate("**Design:** docs/designs/x/", "u", [], Path(root))
            self.assertFalse(ok, msg)
            self.assertIn("docs/designs/x", msg)


    def test_legacy_review_with_nogo_verdict_fails(self):
        with tempfile.TemporaryDirectory() as root:
            d = Path(root, "docs", "designs")
            d.mkdir(parents=True)
            (d / "old.md").write_text("# old\n")
            (d / "old.review.md").write_text("EGM verdict: NO-GO (open blockers: 1)\nEGM plugin: x\n")
            self.assertIn("NO-GO", gate.check_local("docs/designs/old.md", Path(root)))
            (d / "old.review.md").write_text("EGM verdict: GO (open blockers: 0)\n")
            self.assertIsNone(gate.check_local("docs/designs/old.md", Path(root)))
            (d / "old.review.md").write_text("# review without a verdict line\n")
            self.assertIsNone(gate.check_local("docs/designs/old.md", Path(root)))


class CheckRangeTest(unittest.TestCase):
    """Direct pushes to main: commit messages stand in for the PR body."""

    def _repo(self, root, message):
        import subprocess
        run = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, text=True).stdout.strip()
        run("init", "-q")
        run("config", "user.email", "t@example.com")
        run("config", "user.name", "t")
        Path(root, "README.md").write_text("x\n")
        run("add", "-A")
        run("commit", "-qm", "base")
        base = run("rev-parse", "HEAD")
        Path(root, "app.py").write_text("x = 1\n" * 450)
        run("add", "-A")
        run("commit", "-qm", message)
        return base, run("rev-parse", "HEAD")

    def test_big_push_without_line_fails(self):
        with tempfile.TemporaryDirectory() as root:
            base, head = self._repo(root, "AGENT-1: add app")
            self.assertEqual(gate.main(["check-range", "--base", base, "--head", head, "--root", root]), 1)

    def test_big_push_with_skip_line_passes(self):
        with tempfile.TemporaryDirectory() as root:
            base, head = self._repo(root, "AGENT-1: add app\n\nEGM: skip - generated: fixture data")
            self.assertEqual(gate.main(["check-range", "--base", base, "--head", head, "--root", root]), 0)

    def _write_design(self, root, slug="2026-12-01-app"):
        d = Path(root, "docs", "designs", slug)
        d.mkdir(parents=True)
        (d / "design.md").write_text(DOC)
        (d / "consolidated_review_report.md").write_text("EGM verdict: GO (open blockers: 0)\n")
        write_stages(d)
        return f"docs/designs/{slug}/"

    def test_untracked_design_does_not_pass_a_push(self):
        with tempfile.TemporaryDirectory() as root:
            base, head = self._repo(root, "AGENT-1: add app\n\nDesign: docs/designs/2026-12-01-app/")
            self._write_design(root)  # on disk only, never committed
            self.assertEqual(gate.main(["check-range", "--base", base, "--head", head, "--root", root]), 1)

    def test_committed_go_design_passes_a_push(self):
        import subprocess
        with tempfile.TemporaryDirectory() as root:
            base, _ = self._repo(root, "AGENT-1: add app")
            self._write_design(root)
            subprocess.run(["git", "-C", root, "add", "-A"], check=True)
            subprocess.run(["git", "-C", root, "commit", "-qm", "design\n\nDesign: docs/designs/2026-12-01-app/"], check=True)
            head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
            self.assertEqual(gate.main(["check-range", "--base", base, "--head", head, "--root", root]), 0)

    def test_uncommitted_go_verdict_does_not_pass_a_push(self):
        import subprocess
        with tempfile.TemporaryDirectory() as root:
            base, _ = self._repo(root, "AGENT-1: add app")
            self._write_design(root)
            report = Path(root, "docs/designs/2026-12-01-app/consolidated_review_report.md")
            report.write_text("EGM verdict: NO-GO (open blockers: 2)\n")
            subprocess.run(["git", "-C", root, "add", "-A"], check=True)
            subprocess.run(["git", "-C", root, "commit", "-qm", "design\n\nDesign: docs/designs/2026-12-01-app/"], check=True)
            head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
            report.write_text("EGM verdict: GO (open blockers: 0)\n")  # edited locally, not committed
            self.assertEqual(gate.main(["check-range", "--base", base, "--head", head, "--root", root]), 1)

    def test_symlinked_review_does_not_count(self):
        import subprocess
        with tempfile.TemporaryDirectory() as root:
            base, _ = self._repo(root, "AGENT-1: add app")
            d = Path(root, "docs", "designs")
            d.mkdir(parents=True)
            (d / "topic.md").write_text("# Topic\n")
            os.symlink("missing.md", d / "topic.review.md")
            subprocess.run(["git", "-C", root, "add", "-A"], check=True)
            subprocess.run(["git", "-C", root, "commit", "-qm", "design\n\nDesign: docs/designs/topic.md"], check=True)
            head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
            self.assertEqual(gate.main(["check-range", "--base", base, "--head", head, "--root", root]), 1)


class CommitFilesTest(unittest.TestCase):
    def test_big_commit_file_list_is_paged(self):
        pages = {1: [{"filename": f"f{i}.py", "additions": 1, "deletions": 0} for i in range(100)],
                 2: [{"filename": "last.py", "additions": 400, "deletions": 0}]}
        seen = []

        class Paged:
            def call(self, path, method="GET", data=None):
                n = int(path.rsplit("page=", 1)[1])
                seen.append(n)
                return {"files": pages.get(n, [])}

        files = gate.commit_files(Paged(), "a" * 40)
        self.assertEqual(len(files), 101)
        self.assertEqual(seen, [1, 2])
        self.assertGreaterEqual(gate.code_lines(files), gate.MIN_CODE_LINES)


class FakeApi:
    """Canned GitHub API for scoreboard tests. Records writes."""

    def __init__(self, prs, files, contents):
        self.prs, self.files, self.contents, self.writes = prs, files, contents, []
        self.issues = []

    def pages(self, path, limit=30):
        if path.startswith("/pulls?"):
            return iter(self.prs)
        if path.startswith("/issues?"):
            return iter(self.issues)
        n = int(path.split("/")[2])
        return iter(self.files[n])

    def call(self, path, method="GET", data=None):
        if method != "GET":
            self.writes.append((method, path, data))
            return {}
        key = path.split("?")[0]
        if key not in self.contents:
            raise gate.urllib.error.HTTPError(path, 404, "nf", None, None)
        return self.contents[key]


def pr(n, body, login="igor", typ="User", days_ago=1):
    t = (gate.datetime.now(gate.timezone.utc) - gate.timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"number": n, "body": body, "user": {"login": login, "type": typ}, "updated_at": t,
            "merged_at": t, "merge_commit_sha": "abc", "head": {"sha": "abc"}}


class ScoreboardTest(unittest.TestCase):
    def run_board(self, prs, files, contents=None, issues=None, title=""):
        api = FakeApi(prs, files, contents or {})
        api.issues = issues or []
        args = gate.argparse.Namespace(days=7, issue_title=title)
        import io
        import contextlib
        out = io.StringIO()
        os.environ.pop("GITHUB_STEP_SUMMARY", None)
        with contextlib.redirect_stdout(out):
            gate.cmd_scoreboard(args, api)
        return out.getvalue(), api

    def test_commit_mode_counts_direct_pushes(self):
        big = [{"filename": "app.py", "additions": 450, "deletions": 0}]
        commits = [
            {"sha": "a" * 40, "parents": [{}], "author": {"login": "igor", "type": "User"},
             "commit": {"message": "AGENT-1: big\n\nEGM: skip - generated: fixture data"}},
            {"sha": "b" * 40, "parents": [{}], "author": {"login": "igor", "type": "User"},
             "commit": {"message": "AGENT-2: big, no line"}},
            {"sha": "c" * 40, "parents": [{}, {}], "author": None, "commit": {"message": "Merge"}},
        ]
        api = FakeApi([], {}, {"/commits/" + "a" * 40: {"files": big}, "/commits/" + "b" * 40: {"files": big}})
        api.pages = lambda path, limit=30: iter(commits if path.startswith("/commits?") else [])
        args = gate.argparse.Namespace(days=7, issue_title="", mode="commits")
        import io
        import contextlib
        out = io.StringIO()
        os.environ.pop("GITHUB_STEP_SUMMARY", None)
        with contextlib.redirect_stdout(out):
            gate.cmd_scoreboard(args, api)
        text = out.getvalue()
        self.assertIn("| Merged commits |", text)
        self.assertIn("| 2 | 2 | 0 | 1 | 1 |", text)
        self.assertIn("Unaccounted commits: bbbbbbb", text)

    def _commit_board(self, commits, contents, gate_start=""):
        import io
        import contextlib
        api = FakeApi([], {}, contents)
        api.pages = lambda path, limit=30: iter(commits if path.startswith("/commits?") else [])
        args = gate.argparse.Namespace(days=7, issue_title="", mode="commits", gate_start=gate_start)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            gate.cmd_scoreboard(args, api)
        return out.getvalue()

    def test_commit_mode_reads_the_squashed_prs_body(self):
        big = [{"filename": "app.py", "additions": 450, "deletions": 0}]
        sha = "d" * 40
        commits = [{"sha": sha, "parents": [{}], "author": {"login": "igor", "type": "User"},
                    "commit": {"message": "Add app (#9)", "committer": {"date": "2026-12-02T10:00:00Z"}}}]
        out = self._commit_board(commits, {"/commits/" + sha: {"files": big},
                                           f"/commits/{sha}/pulls": [{"body": "EGM: skip - generated: fixture data"}]})
        self.assertIn("| 1 | 1 | 0 | 1 | 0 |", out)

    def test_merges_before_the_gate_are_listed_not_scored(self):
        big = [{"filename": "app.py", "additions": 450, "deletions": 0}]
        old, new = "e" * 40, "f" * 40
        commits = [
            {"sha": old, "parents": [{}], "author": {"login": "igor", "type": "User"},
             "commit": {"message": "old big", "committer": {"date": "2026-11-28T10:00:00Z"}}},
            {"sha": new, "parents": [{}], "author": {"login": "igor", "type": "User"},
             "commit": {"message": "new big\n\nEGM: skip - generated: fixture data", "committer": {"date": "2026-12-02T10:00:00Z"}}},
        ]
        out = self._commit_board(commits, {"/commits/" + old: {"files": big}, "/commits/" + new: {"files": big}},
                                 gate_start="2026-12-01")
        self.assertIn("| 2 | 1 | 0 | 1 | 0 |", out)
        self.assertIn("Merged before the gate started (2026-12-01), not scored: eeeeeee", out)
        self.assertIn("Coverage: **100%**", out)

    def test_coverage_counts_designs_and_justified_skips_not_other(self):
        import base64
        report = base64.b64encode(b"EGM verdict: GO (open blockers: 0)\n").decode()
        contents = {
            "/contents/docs/designs/f": [{"name": n, "type": "file"}
                                         for n in ("design.md", "consolidated_review_report.md", *STAGES)],
            "/contents/docs/designs/f/consolidated_review_report.md": {"content": report},
            "/contents/docs/designs/f/design.md": {"content": base64.b64encode(DOC.encode()).decode()},
        }
        prs = [pr(1, "Design: docs/designs/f/"), pr(2, "EGM: skip - mechanical: rename only, no behavior"),
               pr(3, "EGM: skip - other: because I said so ok"), pr(4, "nothing"), pr(5, "small")]
        files = {n: BIG for n in (1, 2, 3, 4)}
        files[5] = SMALL
        out, _ = self.run_board(prs, files, contents)
        self.assertIn("| 5 | 4 | 1 | 2 | 1 |", out)
        self.assertIn("Coverage: **50%**", out)          # (1 design + 1 mechanical) / 4
        self.assertIn("Reviewed designs alone: 25%", out)
        self.assertIn("Unaccounted PRs: #4", out)
        self.assertIn("'other' skips are over 10%", out)
        self.assertIn("#1 → docs/designs/f/", out)

    def test_broken_design_line_is_unaccounted_even_with_skip(self):
        prs = [pr(1, "Design: docs/designs/missing/\nEGM: skip - mechanical: rename only, no behavior")]
        out, _ = self.run_board(prs, {1: BIG})
        self.assertIn("Unaccounted PRs: #1", out)

    def test_invalid_skip_and_bots_and_window(self):
        prs = [pr(1, "EGM: skip - weird: a long enough reason"), pr(2, "", login="x[bot]", typ="Bot"),
               pr(3, "", days_ago=30)]
        out, _ = self.run_board(prs, {1: BIG, 2: BIG, 3: BIG})
        self.assertIn("Unaccounted PRs: #1", out)
        self.assertIn("| 2 | 1 |", out)   # merged PRs in window include the bot; needed excludes it

    def test_remote_design_legacy_and_network_failure(self):
        api = FakeApi([], {}, {"/contents/docs/designs/audit.md": {"name": "audit.md"},
                               "/contents/docs/designs/audit-review.md": {"name": "audit-review.md"}})
        self.assertTrue(gate.remote_design_ok(api, "docs/designs/audit.md", "abc"))
        self.assertFalse(gate.remote_design_ok(api, "docs/designs/nope.md", "abc"))

        import base64
        nogo = base64.b64encode(b"EGM verdict: NO-GO (open blockers: 2)\n").decode()
        go = base64.b64encode(b"EGM verdict: GO (open blockers: 0)\n").decode()
        mixed = FakeApi([], {}, {"/contents/docs/designs/two.md": {"name": "two.md"},
                                 "/contents/docs/designs/two.review.md": {"name": "two.review.md", "content": go},
                                 "/contents/docs/designs/two-review.md": {"name": "two-review.md", "content": nogo}})
        self.assertFalse(gate.remote_design_ok(mixed, "docs/designs/two.md", "abc"))  # matches check_local

        class Down(FakeApi):
            def call(self, path, method="GET", data=None):
                raise gate.urllib.error.URLError("network down")
        self.assertFalse(gate.remote_design_ok(Down([], {}, {}), "docs/designs/f/", "abc"))

    def test_issue_created_then_edited_by_title(self):
        _, api = self.run_board([], {}, title="EGM scoreboard")
        self.assertEqual(api.writes[0][0:2], ("POST", "/issues"))
        _, api = self.run_board([], {}, title="EGM scoreboard",
                                issues=[{"number": 9, "title": "EGM scoreboard"}])
        self.assertEqual(api.writes[0][0:2], ("PATCH", "/issues/9"))


if __name__ == "__main__":
    unittest.main()
