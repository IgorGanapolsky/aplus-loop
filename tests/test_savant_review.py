"""savant_review.py: send policy, budget, retries, citations, eval and issue output (no network)."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("savant_review", ROOT / "scripts" / "savant_review.py")
sr = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = sr  # dataclasses with postponed annotations look the module up here
SPEC.loader.exec_module(sr)

NOW = datetime(2026, 12, 7, 13, 17, tzinfo=timezone.utc)


def make_repo(files):
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    for path, data in files.items():
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode())
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    return tmp, root


def reasons(sel):
    return dict(sel.dropped)


def response(findings, summary="ok", finish="stop", usage=None, content=None, refusal=None):
    msg = {"content": json.dumps({"findings": findings, "summary": summary}) if content is None else content}
    if refusal:
        msg["refusal"] = refusal
    return {"choices": [{"finish_reason": finish, "message": msg}],
            "usage": usage or {"prompt_tokens": 1000, "completion_tokens": 200,
                               "prompt_tokens_details": {"cached_tokens": 0},
                               "completion_tokens_details": {"reasoning_tokens": 150}}}


def finding(file, line, end, quote, severity="high"):
    return {"file": file, "line": line, "end_line": end, "category": "bug", "severity": severity,
            "title": "t", "explanation": "e", "quote": quote, "suggested_fix": "f"}


class FakeClock:
    def __init__(self):
        self.t = 0.0
        self.sleeps = []

    def clock(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


class SendPolicy(unittest.TestCase):
    def test_policy(self):
        tmp, root = make_repo({
            "app.py": "print('hi')\n",
            ".env.sh": "X=1\n", "aws_credentials.py": "x=1\n", "conf/My_Secret.yml": "a: 1\n",
            ".env.local": "TOKEN=1\n", "data/rows.json": "{}", "package.json": "{}",
            "recordings/day.md": "secret day\n", "fixtures/a.py": "x=1\n",
            "big.py": "x" * 200_001, "bin.py": b"ab\0cd", "notes.txt": "hi",
            "docs/x.md": "doc\n",
        })
        with tmp:
            sel = sr.select_files(root, include=["*.py", "*.json", "*.yml", "*.sh", "*.md"], exclude=["docs/*"])
            r = reasons(sel)
            sent = {f.path for f in sel.files}
            self.assertEqual(sent, {"app.py", "package.json"})
            for p in (".env.sh", "aws_credentials.py", "conf/My_Secret.yml", "recordings/day.md", "fixtures/a.py"):
                self.assertEqual(r[p], "denied", p)
            self.assertNotIn(".env.local", sent)
            self.assertEqual(r["data/rows.json"], "not-source")
            self.assertEqual(r["notes.txt"], "not-source")
            self.assertEqual(r["big.py"], "too-big")
            self.assertEqual(r["bin.py"], "binary")
            self.assertEqual(r["docs/x.md"], "excluded")
            sel2 = sr.select_files(root, include=["app.py", "notes.txt"])
            self.assertEqual({f.path for f in sel2.files}, {"app.py"})
            self.assertEqual(reasons(sel2)["package.json"], "not-included")

    def test_redaction_keeps_lines(self):
        text = ("a sk-" + "A" * 24 + "\nghp_" + "b" * 36 + "\nAKIA" + "C" * 16 + "\nxoxb-1234567890ab\n"
                "eyJ" + "a" * 12 + "." + "b" * 12 + "." + "c" * 12 + "\ngithub_pat_" + "d" * 32 + "\n"
                "-----BEGIN RSA PRIVATE KEY-----\nMIIabc\nxyz\n-----END RSA PRIVATE KEY-----\nend\n")
        red, n = sr.redact(text)
        self.assertEqual(text.count("\n"), red.count("\n"))
        self.assertEqual(n, 7)
        self.assertNotIn("MIIabc", red)
        self.assertNotIn("AKIA", red)
        self.assertTrue(red.split("\n")[-2] == "end")

    def test_non_git_root_is_usage_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(sr.main(["run", "--root", d, "--dry-run", "--out", d + "/o"], environ={}), 2)


class Budget(unittest.TestCase):
    def test_slices_cover_everything(self):
        files = {f"src/m{i}.py": ("x = 1\n" * 50) for i in range(40)}
        files["docs/designs/a/design.md"] = "# d\n"
        tmp, root = make_repo(files)
        with tmp:
            one = sr.select_files(root, core=sr.CORE_DEFAULT, max_input_tokens=3000, week=0)
            self.assertGreater(one.slices, 1)
            self.assertEqual(one.files[0].path, "docs/designs/a/design.md")
            core_tokens = one.files[0].tokens
            room = 3000 - sr.estimate_tokens(sr.SYSTEM_PROMPT) - core_tokens
            seen = set()
            for w in range(one.slices):
                sel = sr.select_files(root, core=sr.CORE_DEFAULT, max_input_tokens=3000, week=w)
                self.assertLessEqual(sum(f.tokens for f in sel.files[1:]), room)
                seen |= {f.path for f in sel.files}
            self.assertEqual(seen, set(files))
            a = sr.select_files(root, core=sr.CORE_DEFAULT, max_input_tokens=3000, week=5)
            b = sr.select_files(root, core=sr.CORE_DEFAULT, max_input_tokens=3000, week=5)
            self.assertEqual(sr.build_messages(a), sr.build_messages(b))

    def test_core_over_cap_and_too_large(self):
        tmp, root = make_repo({"core/a.py": "x\n" * 3000, "core/b.py": "x\n" * 10, "c.py": "y\n" * 2000,
                               "d.py": "z\n"})
        with tmp:
            sel = sr.select_files(root, core=["core/*"], max_input_tokens=3000)
            r = reasons(sel)
            self.assertEqual(r["core/a.py"], "budget")
            self.assertEqual(r["c.py"], "too-large")
            self.assertIn("d.py", {f.path for f in sel.files})

    def test_clamp(self):
        self.assertEqual(sr.MAX_INPUT_TOKENS_CLAMP, 3_000_000)
        tmp, root = make_repo({"a.py": "x\n"})
        with tmp:
            sel = sr.select_files(root, max_input_tokens=9_000_000)
            self.assertEqual([f.path for f in sel.files], ["a.py"])


class Request(unittest.TestCase):
    def run_api(self, statuses, deadline=1500):
        fc = FakeClock()
        calls = []

        def post(url, body, headers, timeout):
            calls.append(timeout)
            item = statuses[len(calls) - 1]
            if isinstance(item, Exception):
                raise item
            return item, json.dumps(response([]) if item == 200 else {"error": {"code": "x", "message": "m"}}).encode()

        result = sr.call_api([], "k", "high", 100, deadline, post=post, clock=fc.clock, sleep=fc.sleep,
                             wall=lambda: 30.0)
        return result, calls, fc

    def test_retry_statuses(self):
        (_, _), calls, fc = self.run_api([429, 200])
        self.assertEqual(fc.sleeps, [31.0])
        for st in (503, 529):
            (_, _), calls, fc = self.run_api([st, st, 200])
            self.assertEqual(fc.sleeps, [5, 20])
        (_, _), calls, fc = self.run_api([sr.ConnectionRefused("no"), 200])
        self.assertEqual(len(calls), 2)

    def test_not_retried(self):
        for st in (400, 401, 402, 502, 504):
            with self.assertRaises(sr.ApiError) as e:
                self.run_api([st, 200])
            self.assertEqual(e.exception.status, st)
        with self.assertRaises(sr.ApiError) as e:
            self.run_api([sr.ReadTimeout("slow"), 200])
        self.assertEqual(e.exception.code, "read_timeout")
        with self.assertRaises(sr.ApiError) as e:
            self.run_api([sr.ConnectionRefused("a")] * 3)
        self.assertEqual(e.exception.code, "connection_refused")

    def test_deadline_stops_retries(self):
        with self.assertRaises(sr.ApiError) as e:
            self.run_api([503, 200], deadline=4)
        self.assertEqual(e.exception.code, "deadline")

    def test_http_post_mapping(self):
        import urllib.request as ur
        U = "https://example.invalid/v1"
        orig = ur.urlopen

        def raiser(exc):
            def f(*a, **k):
                raise exc
            return f
        try:
            import io
            ur.urlopen = raiser(urllib.error.HTTPError(U, 402, "m", {}, io.BytesIO(b'{"error":{}}')))
            self.assertEqual(sr.http_post(U, b"", {}, 1), (402, b'{"error":{}}'))
            ur.urlopen = raiser(urllib.error.URLError(ConnectionRefusedError()))
            with self.assertRaises(sr.ConnectionRefused):
                sr.http_post(U, b"", {}, 1)
            ur.urlopen = raiser(urllib.error.URLError(TimeoutError()))
            with self.assertRaises(sr.ReadTimeout):
                sr.http_post(U, b"", {}, 1)
            ur.urlopen = raiser(urllib.error.URLError("dns"))
            with self.assertRaises(sr.ApiError):
                sr.http_post(U, b"", {}, 1)
        finally:
            ur.urlopen = orig


class Stream(unittest.TestCase):
    def sse(self, *chunks, done=True):
        lines = [": keep-alive"] + ["data: " + json.dumps(c) for c in chunks] + (["data: [DONE]"] if done else [])
        return "\n\n".join(lines).encode()

    def test_assemble(self):
        usage = {"prompt_tokens": 9, "completion_tokens": 4}
        raw = self.sse({"choices": [{"delta": {"role": "assistant", "content": ""}}]},
                       {"choices": [{"delta": {"reasoning": "think"}}]},
                       {"choices": [{"delta": {"content": '{"findings": [], '}}]},
                       {"choices": [{"delta": {"content": '"summary": "s"}'}, "finish_reason": "stop"}]},
                       {"choices": [], "usage": usage})
        resp = sr.assemble_stream(raw)
        self.assertEqual(resp["usage"], usage)
        self.assertEqual(sr.parse_findings(resp)["summary"], "s")
        self.assertEqual(sr.assemble_stream(json.dumps(response([])).encode())["choices"][0]["finish_reason"], "stop")

    def test_cut_error_and_empty(self):
        with self.assertRaises(sr.ApiError) as e:
            sr.assemble_stream(self.sse({"choices": [{"delta": {"content": "x"}}]}, done=False))
        self.assertEqual(e.exception.code, "stream_cut")
        with self.assertRaises(sr.ApiError) as e:
            sr.assemble_stream(self.sse({"error": {"code": "model_backend_error", "message": "m"}}))
        self.assertEqual(e.exception.code, "model_backend_error")
        with self.assertRaises(sr.OutputError) as e:
            sr.parse_findings(sr.assemble_stream(self.sse({"choices": [{"delta": {}, "finish_reason": "stop"}]})))
        self.assertEqual(e.exception.reason, "empty")
        with self.assertRaises(sr.OutputError) as e:
            sr.parse_findings(sr.assemble_stream(self.sse({"choices": [{"delta": {"refusal": "no"}, "finish_reason": "stop"}]})))
        self.assertEqual(e.exception.reason, "refusal")

    def test_http_post_keeps_partial_stream(self):
        import http.client
        import urllib.request as ur

        class Resp:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def __iter__(self):
                yield b'data: {"choices": [{"delta": {"content": "x"}}]}\n'
                raise http.client.IncompleteRead(b"")
        orig = ur.urlopen
        ur.urlopen = lambda *a, **k: Resp()
        try:
            status, raw = sr.http_post("https://example.invalid/v1", b"", {}, 1)
        finally:
            ur.urlopen = orig
        self.assertEqual(status, 200)
        with self.assertRaises(sr.ApiError) as e:
            sr.assemble_stream(raw)
        self.assertEqual(e.exception.code, "stream_cut")

    def test_request_asks_for_stream(self):
        seen = []

        def post(url, body, headers, timeout):
            seen.append(json.loads(body))
            return 200, json.dumps(response([])).encode()
        sr.call_api([], "k", "high", 100, 1500, post=post)
        self.assertTrue(seen[0]["stream"])


class Parsing(unittest.TestCase):
    def test_reasons(self):
        for resp, reason in ((response([], finish="length"), "length"),
                             (response([], refusal="no"), "refusal"),
                             ({"choices": [{"message": {"content": None}}]}, "empty"),
                             (response([], content="not json"), "invalid-json")):
            with self.assertRaises(sr.OutputError) as e:
                sr.parse_findings(resp)
            self.assertEqual(e.exception.reason, reason)

    def test_truncate_by_severity(self):
        fs = [finding("a.py", 1, 1, "xxxxxxxx", "low")] * 20 + [finding("a.py", 1, 1, "xxxxxxxx", "high")] * 10
        data = sr.parse_findings(response(fs))
        self.assertEqual(len(data["findings"]), 25)
        self.assertTrue(data["truncated"])
        self.assertTrue(all(f["severity"] == "high" for f in data["findings"][:10]))


class Citations(unittest.TestCase):
    def test_rules(self):
        sel = sr.Selection(files=[sr.make_source("a.py", "".join(f"value_{i} = compute({i})\n" for i in range(1, 40)))])
        cases = [
            (finding("a.py", 3, 5, "value_4 = compute(4)"), True),
            (finding("a.py", 3, 5, "4|value_4 = compute(4)"), True),
            (finding("a.py", 3, 5, "value_9 = compute(9)"), False),
            (finding("a.py", 1, 20, "value_4 = compute(4)"), False),
            (finding("a.py", 5, 3, "value_4 = compute(4)"), False),
            (finding("b.py", 3, 5, "value_4 = compute(4)"), False),
            (finding("a.py", 3, 5, "ute(4)"), False),
        ]
        out = sr.check_citations([c for c, _ in cases], sel)
        self.assertEqual([o["cited"] for o in out], [e for _, e in cases])

    def test_cost(self):
        self.assertAlmostEqual(sr.cost_usd({"prompt_tokens": 1_000_000, "completion_tokens": 100_000,
                                            "prompt_tokens_details": {"cached_tokens": 500_000}}),
                               0.05 + 0.005 + 0.05)
        self.assertAlmostEqual(sr.cost_usd({"prompt_tokens": 1_000_000, "completion_tokens": 0}), 0.1)


class Eval(unittest.TestCase):
    def test_candidates(self):
        self.assertIsNotNone(sr._candidate("if a <= b:"))
        self.assertIsNone(sr._candidate("if a === b"))
        self.assertIsNone(sr._candidate("x <<= 1"))
        self.assertIsNone(sr._candidate("# if a <= b"))
        self.assertIsNone(sr._candidate("if a <= b and c:"))

    def test_plants_deterministic(self):
        tmp, root = make_repo({f"m{i}.py": "x = 1\nif a <= b:\n    pass\nif c == d:\n    pass\n" for i in range(8)})
        with tmp:
            sel = sr.select_files(root)
            a, pa = sr.plant_bugs(sel, 5, 7)
            b, pb = sr.plant_bugs(sel, 5, 7)
            self.assertEqual(pa, pb)
            self.assertEqual(len(pa), 5)
            self.assertEqual(len({p["file"] for p in pa}), 5)
            for p in pa:
                self.assertNotEqual(p["before"], p["after"])
                self.assertIn(p["before"], (root / p["file"]).read_text())
            hits = [finding(pa[0]["file"], pa[0]["line"] + 2, pa[0]["line"] + 4, "xxxxxxxx"),
                    finding(pa[1]["file"], 1, 30, "xxxxxxxx"), finding("zz.py", 1, 1, "xxxxxxxx")]
            r = sr.score_recall(pa, hits)
            self.assertEqual((r["found"], r["plants"], r["other_findings"]), (1, 5, 2))


class FakeApi:
    def __init__(self, issues=None, fail=False):
        self.issues = issues or []
        self.calls = []
        self.fail = fail

    def pages(self, path, limit=30):
        if self.fail:
            raise RuntimeError("boom")
        yield from self.issues

    def call(self, path, method="GET", data=None):
        self.calls.append((path, method, data))


def metrics(status="ok", **kw):
    m = {"status": status, "reason": kw.get("reason"), "mode": "review", "commit": "abcdef123", "started_at": "2026-12-07T13:17:00Z",
         "findings": 1, "confirmed": 1, "cost_usd": 0.01, "prompt_tokens": 10, "completion_tokens": 5, "latency_s": 3.0,
         "files_sent": 1, "files_dropped": [], "est_input_tokens": 10, "slice": 0, "slices": 1,
         "citation_rate": 1.0, "median_span": 1, "model": sr.MODEL, "effort": "high", "truncated": False}
    m.update(kw)
    return m


class Issue(unittest.TestCase):
    def test_neutralize(self):
        self.assertEqual(sr.neutralize("@a #12 <!-- x"), "@\u200ba #\u200b12 &lt;!-- x")
        body = sr.render_report(metrics(), [dict(finding("a.py", 1, 1, "<!-- q @x"), cited=True)], "s")
        self.assertIn("&lt;!-- q @\u200bx", body)
        self.assertNotIn("&amp;lt;", body)

    def test_marker_only_line_2(self):
        self.assertEqual(sr.read_marker("x\ny\n<!-- savant: failures=2 last_ok=a last_ok_date=b -->")["failures"], 0)
        self.assertEqual(sr.read_marker("x\n<!-- savant: failures=2 last_ok=a last_ok_date=b -->")["failures"], 2)

    def test_upsert_flow(self):
        api = FakeApi()
        sr.upsert_issue(api, "Savant review", metrics(), "status\nrest")
        self.assertEqual(api.calls[0][1], "POST")
        self.assertEqual(api.calls[0][2]["labels"], ["savant-review"])
        body = api.calls[0][2]["body"]
        issue = {"number": 7, "title": "Savant review", "body": body}
        other = {"number": 8, "title": "Other", "body": "x"}
        for n in (1, 2, 3):
            api = FakeApi([other, issue])
            sr.upsert_issue(api, "Savant review", metrics("failed", reason="402 insufficient_credits"), "")
            issue["body"] = api.calls[0][2]["body"]
            self.assertEqual(api.calls[0][0], "/issues/7")
            self.assertIn("rest", issue["body"])
            self.assertEqual(sr.read_marker(issue["body"])["failures"], n)
            self.assertEqual(len(api.calls), 2 if n == 3 else 1)
        api = FakeApi([issue])
        sr.upsert_issue(api, "Savant review", metrics(), "new\n" + "y" * 70_000)
        self.assertEqual(sr.read_marker(api.calls[0][2]["body"])["failures"], 0)
        self.assertLess(len(api.calls[0][2]["body"]), 61_000)
        api = FakeApi([])
        sr.upsert_issue(api, "Savant review", metrics("failed", reason="x"), "")
        self.assertEqual(api.calls, [])


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = make_repo({"a.py": "def f(a, b):\n    return a <= b\n", "x.csv": "1,2\n"})
        self.out = self.root / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def read(self):
        return json.loads((self.out / "savant-metrics.json").read_text())

    def test_skipped_and_dry_run(self):
        self.assertEqual(sr.main(["run", "--root", str(self.root), "--out", str(self.out)], environ={}, now=NOW), 0)
        self.assertEqual(self.read()["status"], "skipped")
        self.assertEqual(sr.main(["run", "--root", str(self.root), "--out", str(self.out), "--dry-run"], environ={}, now=NOW), 0)
        m = self.read()
        self.assertEqual(m["status"], "dry-run")
        self.assertIn(["x.csv", "not-source"], m["files_dropped"])

    def test_unexpected_error_still_writes_metrics(self):
        def post(url, body, headers, timeout):
            raise RuntimeError("boom")
        rc = sr.main(["run", "--root", str(self.root), "--out", str(self.out)], post=post, now=NOW,
                     environ={"SUBQ_API_KEY": "k"})
        self.assertEqual(rc, 0)
        self.assertEqual((self.read()["status"], self.read()["reason"]), ("failed", "error RuntimeError"))

    def test_end_to_end_with_issue_error(self):
        def post(url, body, headers, timeout):
            return 200, json.dumps(response([finding("a.py", 2, 2, "return a <= b")])).encode()

        env = {"SUBQ_API_KEY": "k", "GITHUB_TOKEN": "t", "GITHUB_REPOSITORY": "o/r"}
        rc = sr.main(["run", "--root", str(self.root), "--out", str(self.out), "--issue-title", "Savant review"],
                     post=post, now=NOW, environ=env, api_factory=lambda t, r: FakeApi(fail=True))
        self.assertEqual(rc, 0)
        m = self.read()
        self.assertEqual((m["status"], m["confirmed"], m["citation_rate"]), ("ok", 1, 1.0))
        self.assertAlmostEqual(m["cost_usd"], 1000 * 0.1e-6 + 200 * 0.5e-6)
        for name in ("savant-report.md", "savant-findings.json"):
            self.assertTrue((self.out / name).exists())
        rc = sr.main(["eval", "--root", str(self.root), "--out", str(self.out)], post=post, now=NOW, environ=env)
        m = self.read()
        self.assertEqual((m["plants"], m["found"]), (1, 1))
        self.assertIn("Planted bugs", (self.out / "savant-report.md").read_text())


if __name__ == "__main__":
    unittest.main()
