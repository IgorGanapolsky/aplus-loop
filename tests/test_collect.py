"""Evidence collectors and the checker's fetched-evidence mode (stdlib only, no network)."""

from datetime import datetime, timedelta, timezone
import gzip
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
import urllib.parse


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collect  # noqa: E402

BATTERY = ROOT / "scripts" / "battery.py"
COLLECT = ROOT / "scripts" / "collect.py"
HEADER = "| # | Item | Grade | Evidence | Next move | Category | Status |\n|---|---|---|---|---|---|---|\n"

SALES_TSV = (
    "Provider\tSKU\tTitle\tProduct Type Identifier\tUnits\tDeveloper Proceeds\tCurrency of Proceeds\t"
    "Apple Identifier\tParent Identifier\n"
    "APPLE\tdg\tDayglass\tF1\t3\t6.99\tUSD\t111\t\n"
    "APPLE\tdg\tDayglass\tF7\t40\t0\tUSD\t111\t\n"
    "APPLE\tdg.pro\tDayglass Pro\tIA1-M\t2\t2.10\tUSD\t222\tdg\n"
    "APPLE\tother\tOther\t1F\t5\t0\tUSD\t999\t\n"
)


class FakeApis(BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *args):
        pass

    def send(self, code, body, content_type="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        query = dict(urllib.parse.parse_qsl(url.query))
        FakeApis.calls.append((url.path, query, self.headers.get("Authorization")))
        if url.path == "/v1/charges":
            if self.headers.get("Authorization") == "Bearer rk_no_checkout":
                return self.send(200, json.dumps({"data": [], "has_more": False}).encode())
            if self.headers.get("Authorization") != "Bearer rk_test":
                return self.send(401, b'{"error":"bad key"}')
            if "starting_after" not in query:
                data = [{"id": "ch_1", "status": "succeeded", "paid": True, "currency": "usd", "amount": 1999,
                         "amount_refunded": 0},
                        {"id": "ch_2", "status": "failed", "paid": False, "currency": "usd", "amount": 5000,
                         "amount_refunded": 0}]
                return self.send(200, json.dumps({"data": data, "has_more": True}).encode())
            data = [{"id": "ch_3", "status": "succeeded", "paid": True, "currency": "usd", "amount": 1000,
                     "amount_refunded": 500},
                    {"id": "ch_5", "status": "succeeded", "paid": True, "captured": False, "currency": "usd",
                     "amount": 10000, "amount_captured": 0, "amount_refunded": 0},
                    {"id": "ch_6", "status": "succeeded", "paid": True, "captured": True, "currency": "usd",
                     "amount": 3000, "amount_captured": 2000, "amount_refunded": 0},
                    {"id": "ch_4", "status": "succeeded", "paid": True, "currency": "jpy", "amount": 700,
                     "amount_refunded": 0}]
            return self.send(200, json.dumps({"data": data, "has_more": False}).encode())
        if url.path == "/v1/checkout/sessions":
            if self.headers.get("Authorization") == "Bearer rk_no_checkout":
                return self.send(403, b'{"error":"permission"}')
            if "starting_after" not in query:
                data = [{"id": "cs_1", "payment_status": "unpaid", "customer_details": None},
                        {"id": "cs_2", "payment_status": "unpaid", "customer_details": {"email": "a@example.com"}}]
                return self.send(200, json.dumps({"data": data, "has_more": True}).encode())
            data = [{"id": "cs_3", "payment_status": "paid", "customer_details": {"email": "b@example.com"}}]
            return self.send(200, json.dumps({"data": data, "has_more": False}).encode())
        if url.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:{}/stats".format(self.server.server_address[1]))
            self.end_headers()
            return
        if url.path == "/export-data/api/v1/project-live-insights":
            body = [{"metricName": "Traffic", "information": [
                {"totalSessionCount": "120", "totalBotSessionCount": "20", "distantUserCount": "90",
                 "PagesPerSessionPercentage": 1.5}]}]
            return self.send(200, json.dumps(body).encode())
        if url.path == "/v1/salesReports":
            if query["filter[reportDate]"] == "2026-11-28":
                return self.send(404, b'{"errors":[{"status":"404"}]}')
            return self.send(200, gzip.compress(SALES_TSV.encode()), "application/a-gzip")
        if url.path == "/stats":
            return self.send(200, json.dumps({"results": {"visitors": {"value": 42}}}).encode())
        self.send(404, b"{}")


class CollectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeApis)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:{}".format(cls.server.server_address[1])

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def env(self, **values):
        values.update(NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        return mock.patch.dict(os.environ, values)

    def test_stripe_pages_sums_net_revenue_and_skips_failed_charges(self):
        with self.env(STRIPE_API_KEY="rk_test", APLUS_STRIPE_API_BASE=self.base):
            records = {r["metric"]: r for r in collect.collect_stripe(7)}
        # Uncaptured authorizations are not revenue; partial captures count only what was captured.
        self.assertEqual(records["stripe.net_revenue_usd"]["value"], 44.99)
        self.assertEqual(records["stripe.net_revenue_usd"]["details"], {"charges": 3})
        self.assertEqual(records["stripe.net_revenue_jpy"]["value"], 700)
        self.assertEqual(records["stripe.paid_charges"]["value"], 4)
        self.assertIn("2 page(s)", records["stripe.paid_charges"]["request"])
        for record in records.values():
            self.assertEqual(record["id"], collect.record_id(record))
            self.assertEqual(record["kind"], "api")

    def test_stripe_checkout_funnel(self):
        with self.env(STRIPE_API_KEY="rk_test", APLUS_STRIPE_API_BASE=self.base):
            records = {r["metric"]: r["value"] for r in collect.collect_stripe(7)}
        self.assertEqual(records["stripe.checkout_sessions"], 3)
        self.assertEqual(records["stripe.checkout_sessions_with_email"], 2)
        self.assertEqual(records["stripe.checkout_sessions_paid"], 1)

    def test_key_without_checkout_access_still_reports_revenue(self):
        with self.env(STRIPE_API_KEY="rk_no_checkout", APLUS_STRIPE_API_BASE=self.base):
            metrics = {r["metric"] for r in collect.collect_stripe(7)}
        self.assertIn("stripe.paid_charges", metrics)
        self.assertNotIn("stripe.checkout_sessions", metrics)

    def test_redirects_are_refused_so_credentials_stay_put(self):
        FakeApis.calls.clear()
        with self.env():
            with self.assertRaisesRegex(collect.CollectError, "not followed"):
                collect.http_get(self.base + "/redirect?token=x", {"Authorization": "Bearer secret"})
        self.assertEqual([path for path, _, _ in FakeApis.calls], ["/redirect"])

    def test_stripe_needs_a_valid_key(self):
        with self.env(STRIPE_API_KEY="", APLUS_STRIPE_API_BASE=self.base):
            with self.assertRaisesRegex(collect.CollectError, "STRIPE_API_KEY"):
                collect.collect_stripe(7)
        with self.env(STRIPE_API_KEY="wrong", APLUS_STRIPE_API_BASE=self.base):
            with self.assertRaisesRegex(collect.CollectError, "HTTP 401"):
                collect.collect_stripe(7)

    def test_clarity_sessions_users_and_bots(self):
        with self.env(CLARITY_API_TOKEN="ct", APLUS_CLARITY_API_BASE=self.base):
            records = {r["metric"]: r["value"] for r in collect.collect_clarity(3)}
        self.assertEqual(records, {"clarity.sessions": 120, "clarity.human_sessions": 100, "clarity.users": 90})
        with self.assertRaisesRegex(collect.CollectError, "1, 2, or 3"):
            collect.collect_clarity(7)

    def test_sales_report_counts_first_time_downloads_not_updates(self):
        # In-app purchase rows name their app by SKU, not by Apple ID.
        skus = collect.app_skus([SALES_TSV], {"111"})
        self.assertEqual(skus, {"dg"})
        downloads, proceeds = collect.parse_sales_report(SALES_TSV, {"111"}, skus)
        self.assertEqual(downloads, 3)
        self.assertAlmostEqual(proceeds["usd"], 3 * 6.99 + 2 * 2.10)
        self.assertAlmostEqual(collect.parse_sales_report(SALES_TSV, skus={"dg"})[1]["usd"], 3 * 6.99 + 2 * 2.10)
        self.assertAlmostEqual(collect.parse_sales_report(SALES_TSV, {"111"})[1]["usd"], 3 * 6.99)
        self.assertEqual(collect.parse_sales_report(SALES_TSV)[0], 8)

    def test_der_signature_converts_to_fixed_width(self):
        der = bytes([0x30, 0x08, 0x02, 0x02, 0x00, 0x81, 0x02, 0x02, 0x01, 0x02])
        raw = collect.der_to_raw(der)
        self.assertEqual(len(raw), 64)
        self.assertEqual(raw[31], 0x81)
        self.assertEqual(raw[62:], b"\x01\x02")

    @unittest.skipUnless(shutil.which("openssl"), "openssl not installed")
    def test_appstore_signs_token_and_treats_404_as_no_activity(self):
        with tempfile.TemporaryDirectory() as directory:
            key = Path(directory) / "AuthKey.p8"
            pem = subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout"],
                                 capture_output=True, check=True).stdout
            subprocess.run(["openssl", "pkcs8", "-topk8", "-nocrypt", "-out", str(key)], input=pem, check=True)
            FakeApis.calls = []
            with self.env(ASC_KEY_ID="K1", ASC_ISSUER_ID="I1", ASC_PRIVATE_KEY_PATH=str(key),
                          ASC_VENDOR_NUMBER="85", APLUS_ASC_API_BASE=self.base):
                records = {r["metric"]: r for r in collect.collect_appstore(
                    3, {"111"}, end_date=datetime(2026, 11, 29).date())}
        self.assertEqual(records["appstore.downloads"]["value"], 6)
        self.assertEqual(records["appstore.downloads"]["details"]["days_without_activity"], ["2026-11-28"])
        self.assertEqual(records["appstore.downloads"]["window"],
                         {"start": "2026-11-27T00:00:00Z", "end": "2026-11-30T00:00:00Z"})
        self.assertAlmostEqual(records["appstore.proceeds_usd"]["value"], round(2 * (3 * 6.99 + 2 * 2.10), 2))
        authorization = FakeApis.calls[0][2]
        header, payload, signature = authorization.split(" ")[1].split(".")
        self.assertEqual(json.loads(collect.base64.urlsafe_b64decode(header + "==")),
                         {"alg": "ES256", "kid": "K1", "typ": "JWT"})
        self.assertEqual(len(collect.base64.urlsafe_b64decode(signature + "==")), 64)

    def test_generic_json_reads_a_pointer(self):
        with self.env(ORION_TOKEN="t"):
            (record,) = collect.collect_json(self.base + "/stats?site=55c525c0", "/results/visitors/value",
                                             "orion.visitors", "visitors", "orion", "ORION_TOKEN")
        self.assertEqual(record["value"], 42)
        self.assertEqual(FakeApis.calls[-1][2], "Bearer t")
        with self.assertRaisesRegex(collect.CollectError, "does not match"):
            collect.json_pointer({"a": [1]}, "/a/3")

    def test_reply_stats_median_and_unanswered(self):
        start = datetime(2026, 11, 20, 9, tzinfo=timezone.utc)
        inbound = [
            {"message_id": "<a@x>", "from": "Jessy <jessy@example.com>", "date": start},
            {"message_id": "<b@x>", "from": "Pat <pat@example.com>", "date": start + timedelta(hours=1)},
            {"message_id": "<c@x>", "from": "Lee <lee@example.com>", "date": start + timedelta(hours=2)},
            {"message_id": "<d@x>", "from": "noreply@service.com", "date": start},
            {"message_id": "<e@x>", "from": "Igor <me@example.com>", "date": start},
        ]
        sent = [
            {"message_id": "<r1@me>", "from": "me@example.com", "date": start + timedelta(hours=2),
             "in_reply_to": "<a@x>", "references": ""},
            {"message_id": "<r2@me>", "from": "me@example.com", "date": start + timedelta(hours=5),
             "in_reply_to": "", "references": "<z@x> <b@x>"},
        ]
        stats = collect.reply_stats(inbound, sent, ["ME@example.com"], now=start + timedelta(hours=26),
                                    ignore=collect.re.compile("no-?reply", collect.re.I))
        self.assertEqual(stats["inbound"], 3)
        self.assertEqual(stats["replied"], 2)
        self.assertEqual(stats["unanswered"], 1)
        self.assertEqual(stats["median_reply_hours"], 3.0)
        self.assertEqual(stats["oldest_unanswered_hours"], 24.0)


class FetchedEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.log = self.root / "metrics.jsonl"

    def tearDown(self):
        self.directory.cleanup()

    def record(self, metric="stripe.net_revenue_usd", value=24.99, kind="api", age_days=0):
        now = collect.utc_now()
        fetched = now - timedelta(days=age_days)
        record = collect.make_record(metric, value, "USD", "stripe", (fetched - timedelta(days=7), fetched),
                                     "GET /v1/charges", "0" * 64, kind=kind, fetched_at=fetched)
        collect.append_records(self.log, [record])
        return collect.token(record)

    def battery(self, rows, *flags):
        tracker = self.root / "TRACKER.md"
        tracker.write_text(HEADER + rows, encoding="utf-8")
        result = subprocess.run([sys.executable, str(BATTERY), str(tracker), "--json", "--strict",
                                 "--evidence-log", str(self.log), *flags], capture_output=True, text=True)
        return result, (json.loads(result.stdout) if result.stdout.strip() else None)

    def codes(self, report):
        return [warning["code"] for warning in report["warnings"]]

    def test_fetched_value_passes_and_hand_typed_value_is_flagged(self):
        token = self.record()
        rows = ("| 1 | Revenue | 30 | Stripe 7d {} | Post launch | monetization | active |\n".format(token)
                + "| 2 | Site visits | 20 | 500 visits, trust me | Run collect | distribution | active |\n")
        result, report = self.battery(rows, "--require-fetched")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.codes(report), ["hand_typed_evidence"])
        self.assertEqual(report["warnings"][0]["row_id"], 2)
        self.assertEqual(report["summary"]["fetched_evidence_rows"], 1)
        result, report = self.battery(rows, "--require-fetched", "--fetched-categories", "monetization")
        self.assertEqual(result.returncode, 0, result.stdout)
        result, report = self.battery(rows)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_mismatched_unknown_stale_and_relayed_tokens(self):
        good = self.record()
        stale = self.record("clarity.sessions", 120, age_days=10)
        relayed = self.record("orion.visitors", 42, kind="relayed")
        forged = good.replace("=24.99@", "=2499.00@")
        rows = ("| 1 | Revenue | 30 | {} | x | monetization | active |\n".format(forged)
                + "| 2 | Traffic | 20 | {} | x | distribution | active |\n".format(stale)
                + "| 3 | Visitors | 20 | {} | x | distribution | active |\n".format(relayed)
                + "| 4 | Other | 20 | auto:stripe.x=1@abcdefabcdef | x | product | active |\n")
        result, report = self.battery(rows, "--require-fetched")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.codes(report), ["evidence_mismatch", "stale_evidence", "relayed_evidence",
                                              "evidence_not_in_log"])
        result, report = self.battery(rows, "--require-fetched", "--allow-relayed", "--max-age-days", "30")
        self.assertEqual(self.codes(report), ["evidence_mismatch", "evidence_not_in_log"])
        # The category filter limits the fetched requirement, not the integrity checks.
        result, report = self.battery(rows, "--require-fetched", "--fetched-categories", "monetization")
        self.assertEqual(self.codes(report), ["evidence_mismatch", "stale_evidence", "evidence_not_in_log"])

    def test_edited_log_is_rejected(self):
        token = self.record()
        self.log.write_text(self.log.read_text().replace("24.99", "2499.0"), encoding="utf-8")
        result, report = self.battery("| 1 | Revenue | 30 | {} | x | monetization | active |\n".format(token))
        self.assertEqual(result.returncode, 2)
        self.assertIn("edited after collection", report["errors"][0])

    def test_require_fetched_needs_a_log(self):
        tracker = self.root / "TRACKER.md"
        tracker.write_text(HEADER + "| 1 | A | 10 | e | n | product | active |\n", encoding="utf-8")
        result = subprocess.run([sys.executable, str(BATTERY), str(tracker), "--require-fetched"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--evidence-log", result.stderr)

    def test_relay_cli_writes_token_the_checker_accepts(self):
        raw = self.root / "orion.json"
        raw.write_text('{"visitors": 42}', encoding="utf-8")
        result = subprocess.run([sys.executable, str(COLLECT), "--log", str(self.log), "--prefix", "dayglass", "--json",
                                 "relay", "--metric", "orion.visitors", "--value", "42", "--source", "orion-mcp",
                                 "--raw", str(raw)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        (record,) = json.loads(result.stdout)
        self.assertEqual(record["metric"], "dayglass.orion.visitors")
        self.assertEqual(record["kind"], "relayed")
        rows = "| 1 | Visitors | 20 | {} | x | distribution | active |\n".format(collect.token(record))
        result, report = self.battery(rows, "--require-fetched", "--allow-relayed")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_collector_error_exits_1_without_writing(self):
        env = dict(os.environ, STRIPE_API_KEY="")
        result = subprocess.run([sys.executable, str(COLLECT), "--log", str(self.log), "stripe"],
                                capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 1)
        self.assertIn("STRIPE_API_KEY", result.stderr)
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()
