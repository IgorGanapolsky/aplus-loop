"""Funnel scoring, the new keyless collectors, and their honesty rules (stdlib only, no network)."""

from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collect  # noqa: E402
import funnel  # noqa: E402

FUNNEL = ROOT / "scripts" / "funnel.py"
SPEC = ROOT / "example" / "funnel" / "funnel.json"
T = datetime(2026, 12, 1, 11, 17, tzinfo=timezone.utc)


def write_log(path, values, fetched=T):
    window = (fetched - timedelta(days=1), fetched)
    lines = []
    for metric, value in values.items():
        record = collect.make_record(metric, value, "people", "posthog", window, "test", "0" * 64, fetched_at=fetched)
        lines.append(json.dumps(record, sort_keys=True))
    with open(path, "a", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


FULL = {"app.posthog.visitors_7d": 400, "app.posthog.pricing_7d": 120, "app.posthog.downloads_7d": 30,
        "app.posthog.checkouts_7d": 6, "app.stripe.paid_charges": 2}


class FunnelScoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = Path(self.tmp.name) / "metrics.jsonl"
        self.spec = funnel.load_spec(SPEC)
        self.now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)

    def tearDown(self):
        self.tmp.cleanup()

    def score(self):
        return funnel.score_funnel(self.spec, funnel.latest_records(self.log), self.now)

    def test_healthy_funnel_picks_weakest_judged_stage(self):
        write_log(self.log, FULL)
        result = self.score()
        by_id = {row["id"]: row for row in result["stages"]}
        self.assertEqual(by_id["visitors"]["score"], 100)
        self.assertEqual(by_id["download"]["score"], 62)  # 30/120 = 25% of a 40% target
        self.assertEqual(result["bottleneck"], "download")
        self.assertFalse(result["revenue_capped"])
        self.assertEqual(result["unknown"], [])

    def test_zero_revenue_caps_overall_at_39(self):
        write_log(self.log, dict(FULL, **{"app.stripe.paid_charges": 0}))
        result = self.score()
        self.assertEqual(result["overall"], 39)
        self.assertTrue(result["revenue_capped"])

    def test_thin_samples_never_become_the_bottleneck(self):
        write_log(self.log, {"app.posthog.visitors_7d": 41, "app.posthog.pricing_7d": 8,
                             "app.posthog.downloads_7d": 2, "app.posthog.checkouts_7d": 1,
                             "app.stripe.paid_charges": 0})
        result = self.score()
        self.assertEqual(result["bottleneck"], "visitors")
        self.assertTrue({row["id"]: row for row in result["stages"]}["paid"]["thin"])

    def test_missing_metric_is_unknown_not_zero_and_becomes_the_bottleneck(self):
        values = dict(FULL)
        del values["app.posthog.downloads_7d"]
        write_log(self.log, values)
        result = self.score()
        self.assertEqual(result["unknown"], ["download", "checkout"])
        self.assertEqual(result["bottleneck"], "download")
        self.assertIn("Restore the data", result["action"])
        by_id = {row["id"]: row for row in result["stages"]}
        self.assertIsNone(by_id["download"]["value"])
        self.assertIsNone(result["overall"])

    def test_edited_record_is_rejected(self):
        write_log(self.log, FULL)
        lines = self.log.read_text().splitlines()
        record = json.loads(lines[0])
        record["value"] = 3000
        lines[0] = json.dumps(record, sort_keys=True)
        self.log.write_text("\n".join(lines) + "\n")
        with self.assertRaises(funnel.FunnelError):
            funnel.latest_records(self.log)

    def test_dip_and_recovery_is_not_a_stall(self):
        history = Path(self.tmp.name) / "history.jsonl"
        def entry(day, value):
            return {"scored_at": "2026-11-{:02d}T12:00:00Z".format(day) if day < 31 else "2026-12-01T12:00:00Z",
                    "bottleneck": "visitors", "stages": [{"id": "visitors", "value": value}]}
        result = entry(31, 41)
        history.write_text("\n".join(json.dumps(e) for e in [entry(20, 41), entry(26, 70)]) + "\n")
        self.assertFalse(funnel.stalled(history, result, 7))
        history.write_text("\n".join(json.dumps(e) for e in [entry(20, 41), entry(26, 41)]) + "\n")
        self.assertTrue(funnel.stalled(history, result, 7))

    def test_stale_metric_is_unknown(self):
        write_log(self.log, FULL, fetched=datetime(2026, 11, 28, 11, 17, tzinfo=timezone.utc))
        result = self.score()
        self.assertEqual(result["bottleneck"], "visitors")
        self.assertIn("older than", result["stages"][0]["reason"])

    def test_newest_record_wins(self):
        write_log(self.log, FULL, fetched=datetime(2026, 11, 30, 11, 17, tzinfo=timezone.utc))
        write_log(self.log, dict(FULL, **{"app.posthog.visitors_7d": 150}))
        self.assertEqual(self.score()["stages"][0]["value"], 150)

    def test_fetched_source_replaces_relayed_fallback(self):
        values = dict(FULL)
        del values["app.stripe.paid_charges"]
        values["app.posthog.paid_7d"] = 1
        write_log(self.log, values)
        paid = self.score()["stages"][-1]
        self.assertEqual((paid["metric"], paid["value"]), ("app.posthog.paid_7d", 1))
        write_log(self.log, {"app.stripe.paid_charges": 3})
        paid = self.score()["stages"][-1]
        self.assertEqual((paid["metric"], paid["value"]), ("app.stripe.paid_charges", 3))

    def test_action_rotates_by_day(self):
        write_log(self.log, {"app.posthog.visitors_7d": 41, "app.posthog.pricing_7d": 20,
                             "app.posthog.downloads_7d": 10, "app.posthog.checkouts_7d": 1,
                             "app.stripe.paid_charges": 0})
        logs = funnel.latest_records(self.log)
        first = funnel.score_funnel(self.spec, logs, self.now)["action"]
        second = funnel.score_funnel(self.spec, logs, self.now.replace(day=2, hour=1))["action"]
        self.assertNotEqual(first, second)

    def test_stretch_on_a_later_stage_uses_the_rate(self):
        write_log(self.log, {"app.posthog.visitors_7d": 400, "app.posthog.pricing_7d": 12,
                             "app.posthog.downloads_7d": 10, "app.posthog.checkouts_7d": 1,
                             "app.stripe.paid_charges": 0})
        result = funnel.score_funnel(self.spec, funnel.latest_records(self.log), self.now)
        self.assertEqual(result["bottleneck"], "pricing")
        result["stall_days"] = 7
        action = funnel.stretch_action(result)
        # 3% of 400 -> 30%, about 120 of today's 400; never a count above the stage before it.
        self.assertIn("a 30% conversion for Saw pricing (from 3%; about 120 of today's 400)", action)
        result["stages"][1]["rate"] = 0.5
        self.assertIn("a 100% conversion", funnel.stretch_action(result))
        result["stages"][1]["rate"] = 0.0004
        self.assertIn("a 0.4% conversion for Saw pricing (from 0.04%;", funnel.stretch_action(result))
        result["stages"][1]["rate"] = 1.5
        self.assertIn("120 for Saw pricing (from 12)", funnel.stretch_action(result))
        result["stages"][1]["rate"] = 0.0
        self.assertIn("a first conversion for Saw pricing (from 0 of 400)", funnel.stretch_action(result))
        result["bottleneck"], result["stages"][0]["value"] = "visitors", 0
        self.assertIn("at least 1 for Site visitors, 7 days (from 0)", funnel.stretch_action(result))

    def test_bad_spec_is_rejected(self):
        bad = Path(self.tmp.name) / "bad.json"
        bad.write_text(json.dumps({"stages": [{"id": "a", "label": "A", "metric": "m", "target": 1},
                                              {"id": "b", "label": "B", "metric": "n", "target_rate": 3}]}))
        with self.assertRaises(funnel.FunnelError):
            funnel.load_spec(bad)

    def test_cli_exit_codes_and_stall_flag(self):
        history = Path(self.tmp.name) / "history.jsonl"
        write_log(self.log, {"app.posthog.visitors_7d": 41, "app.posthog.pricing_7d": 8,
                             "app.posthog.downloads_7d": 2, "app.posthog.checkouts_7d": 1,
                             "app.stripe.paid_charges": 0}, fetched=datetime(2026, 11, 20, 11, 0, tzinfo=timezone.utc))
        run = lambda now: subprocess.run(  # noqa: E731
            [sys.executable, str(FUNNEL), "--spec", str(SPEC), "--log", str(self.log), "--history", str(history),
             "--now", now], capture_output=True, text=True)
        old = subprocess.run([sys.executable, str(FUNNEL), "--spec", str(SPEC), "--log", str(self.log),
                              "--history", str(history), "--now", "2026-11-20T12:00:00Z"], capture_output=True, text=True)
        self.assertEqual(old.returncode, 0, old.stderr)
        write_log(self.log, {"app.posthog.visitors_7d": 41, "app.posthog.pricing_7d": 8,
                             "app.posthog.downloads_7d": 2, "app.posthog.checkouts_7d": 1,
                             "app.stripe.paid_charges": 0})
        now = run("2026-12-01T12:00:00Z")
        self.assertEqual(now.returncode, 0, now.stderr)
        self.assertIn("STALLED", now.stdout)
        self.assertIn("Today's action: Stretch goal: 410 for Site visitors, 7 days (from 41)", now.stdout)
        self.assertIn("Playbook move (paused): ", now.stdout)
        logged = json.loads(history.read_text().splitlines()[-1])
        self.assertTrue(logged["stalled"])
        self.assertTrue(logged["action"].startswith("Stretch goal: 410"))
        self.assertIn(logged["playbook_action"], json.loads(SPEC.read_text())["actions"]["visitors"])
        # The stretch is a search goal, never a grade: the same log scored without history is identical.
        plain = subprocess.run([sys.executable, str(FUNNEL), "--spec", str(SPEC), "--log", str(self.log),
                                "--now", "2026-12-01T12:00:00Z", "--json"], capture_output=True, text=True)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        plain = json.loads(plain.stdout)
        self.assertFalse(plain["stalled"])
        self.assertEqual(plain["action"], plain["playbook_action"])
        self.assertNotIn("Stretch", plain["action"])
        for key in ("overall", "revenue_capped", "bottleneck"):
            self.assertEqual(plain[key], logged[key])
        self.assertEqual([r["score"] for r in plain["stages"]], [r["score"] for r in logged["stages"]])
        missing = subprocess.run([sys.executable, str(FUNNEL), "--spec", str(SPEC), "--log", str(self.log),
                                  "--now", "2026-12-09T12:00:00Z"], capture_output=True, text=True)
        self.assertEqual(missing.returncode, 1)
        self.assertIn("unknown", missing.stdout)


class FakeHost(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length))
        if self.headers.get("Authorization") != "Bearer phx_test":
            return self.send(401, b'{"detail":"bad key"}')
        if "two_rows" in payload["query"]["query"]:
            return self.send(200, json.dumps({"columns": ["a"], "results": [[1], [2]]}).encode())
        return self.send(200, json.dumps({"columns": ["visitors_7d", "pricing_7d"], "results": [[41, 8]]}).encode())

    def do_GET(self):
        if self.path == "/summary":
            return self.send(200, json.dumps({"a": {"v": 5}, "b": {"v": None, "reason": "x"}, "c": 2.5}).encode())
        if self.path.startswith("/repos/acme/app/releases"):
            page = "page=2" in self.path
            releases = [] if page else [
                {"assets": [{"name": "App-1.2.dmg", "download_count": 30}, {"name": "App-1.2.zip", "download_count": 9}]},
                {"assets": [{"name": "App-1.1.dmg", "download_count": 12}]}]
            return self.send(200, json.dumps(releases).encode())
        return self.send(404, b'{"message":"Not Found"}')


class KeylessCollectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeHost)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:{}".format(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.query = Path(self.tmp.name) / "funnel.sql"
        self.query.write_text("SELECT 41 AS visitors_7d, 8 AS pricing_7d")

    def tearDown(self):
        self.tmp.cleanup()

    def test_github_downloads_sums_matching_assets_without_a_token(self):
        with mock.patch.dict(os.environ, {"APLUS_GITHUB_API_BASE": self.base, "GITHUB_TOKEN": ""}):
            (record,) = collect.collect_github_downloads("acme/app")
        self.assertEqual(record["value"], 42)
        self.assertEqual(record["details"]["assets"], 2)
        self.assertTrue(record["details"]["cumulative"])

    def test_github_downloads_rejects_bad_repo(self):
        with self.assertRaises(collect.CollectError):
            collect.collect_github_downloads("not a repo")

    def test_json_map_reads_several_numbers_and_skips_nulls(self):
        records = collect.collect_json(self.base + "/summary", None, None, "", "owner",
                                       mapping=["app.a=/a/v", "app.b=/b/v", "app.c=/c", "app.d=/missing/v"])
        self.assertEqual([(r["metric"], r["value"]) for r in records], [("app.a", 5), ("app.c", 2.5)])
        with self.assertRaises(collect.CollectError):
            collect.collect_json(self.base + "/summary", None, None, "", "owner", mapping=["app.b=/b/v", "x=/b/reason"])
        with self.assertRaises(collect.CollectError):
            collect.collect_json(self.base + "/summary", None, None, "", "owner", mapping=["bad"])

    def test_posthog_one_record_per_column(self):
        with mock.patch.dict(os.environ, {"POSTHOG_PERSONAL_API_KEY": "phx_test", "POSTHOG_PROJECT_ID": "669",
                                          "POSTHOG_HOST": self.base}):
            records = collect.collect_posthog(self.query, 7)
        self.assertEqual([(r["metric"], r["value"]) for r in records],
                         [("posthog.visitors_7d", 41), ("posthog.pricing_7d", 8)])
        self.assertIn("HogQL", records[0]["request"])

    def test_posthog_rejects_bad_key_and_multi_row_results(self):
        env = {"POSTHOG_PERSONAL_API_KEY": "wrong", "POSTHOG_PROJECT_ID": "669", "POSTHOG_HOST": self.base}
        with mock.patch.dict(os.environ, env):
            with self.assertRaises(collect.CollectError):
                collect.collect_posthog(self.query, 7)
        self.query.write_text("SELECT two_rows")
        with mock.patch.dict(os.environ, dict(env, POSTHOG_PERSONAL_API_KEY="phx_test")):
            with self.assertRaises(collect.CollectError):
                collect.collect_posthog(self.query, 7)

    def test_posthog_requires_numeric_project(self):
        with mock.patch.dict(os.environ, {"POSTHOG_PERSONAL_API_KEY": "phx_test", "POSTHOG_PROJECT_ID": "abc",
                                          "POSTHOG_HOST": self.base}):
            with self.assertRaises(collect.CollectError):
                collect.collect_posthog(self.query, 7)


if __name__ == "__main__":
    unittest.main()
