"""Outcome readers: Stripe and JSON readings, secrets kept out, receipts written once."""

import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import outcome_reader  # noqa: E402


def stripe_pages(sessions, charges, page_size=100):
    """Fake Stripe list endpoints with has_more/starting_after paging."""
    calls = []

    def fake(url, headers, timeout):
        calls.append((url, headers))
        data = sessions if "/checkout/sessions" in url else charges
        query = dict(outcome_reader.urllib.parse.parse_qsl(outcome_reader.urllib.parse.urlsplit(url).query))
        start = 0
        if "starting_after" in query:
            start = [item["id"] for item in data].index(query["starting_after"]) + 1
        page = data[start:start + page_size]
        return {"object": "list", "data": page, "has_more": start + page_size < len(data)}
    return fake, calls


class OutcomeReaderTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def run_main(self, *argv, env=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env or {}, clear=False), redirect_stdout(out), redirect_stderr(err):
            code = outcome_reader.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_stripe_reading_counts_funnel_and_net_revenue(self):
        sessions = [{"id": "cs_{}".format(i), "status": "open", "payment_status": "unpaid", "customer_details": None}
                    for i in range(150)]
        sessions[0].update(status="complete", payment_status="paid", customer_details={"email": "a@example.com"})
        sessions[1].update(customer_details={"email": "b@example.com"})
        charges = [
            {"id": "ch_1", "status": "succeeded", "paid": True, "refunded": False, "amount": 2900, "amount_refunded": 0, "currency": "usd"},
            {"id": "ch_2", "status": "succeeded", "paid": True, "refunded": True, "amount": 2900, "amount_refunded": 2900, "currency": "usd"},
            {"id": "ch_3", "status": "failed", "paid": False, "refunded": False, "amount": 2900, "amount_refunded": 0, "currency": "usd"},
            {"id": "ch_4", "status": "succeeded", "paid": True, "refunded": False, "amount": 50000, "amount_refunded": 10000, "currency": "usd"},
        ]
        fake, calls = stripe_pages(sessions, charges)
        output = self.root / "stripe.json"
        with mock.patch.object(outcome_reader, "http_get_json", fake):
            code, out, err = self.run_main("stripe", "--output", str(output), "--since", "2026-11-01",
                                           "--until", "2026-11-30", env={"STRIPE_API_KEY": "rk_test_secret"})
        self.assertEqual(code, 0, err)
        receipt = json.loads(output.read_text())
        metrics = receipt["metrics"]
        self.assertEqual(metrics["checkout_sessions_started"], 150)  # two pages read
        self.assertEqual(metrics["checkout_sessions_with_email"], 2)
        self.assertEqual(metrics["checkout_sessions_paid"], 1)
        self.assertEqual(metrics["charges_succeeded_not_fully_refunded"], 2)
        self.assertEqual(metrics["net_amount_minor_units_by_currency"], {"usd": 2900 + 40000})
        self.assertEqual(receipt["stage_supported"], "first-dollar")
        self.assertEqual(receipt["window"]["start"], "2026-11-01T00:00:00+00:00")
        self.assertIn("starting_after=cs_99", "".join(receipt["requests"]))
        self.assertEqual(calls[0][1]["Authorization"], "Bearer rk_test_secret")
        self.assertNotIn("rk_test_secret", output.read_text())
        self.assertIn("first-dollar", out)
        if os.name == "posix":
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)

    def test_no_charges_supports_zero_only(self):
        fake, _ = stripe_pages([{"id": "cs_1", "status": "expired", "payment_status": "unpaid"}], [])
        output = self.root / "zero.json"
        with mock.patch.object(outcome_reader, "http_get_json", fake):
            code, _, err = self.run_main("stripe", "--output", str(output), env={"STRIPE_API_KEY": "rk"})
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(output.read_text())["stage_supported"], "zero")

    def test_missing_key_records_nothing(self):
        output = self.root / "none.json"
        with mock.patch.dict(os.environ, {"STRIPE_API_KEY": ""}):
            code, _, err = self.run_main("stripe", "--output", str(output))
        self.assertEqual(code, 1)
        self.assertIn("STRIPE_API_KEY", err)
        self.assertFalse(output.exists())

    def test_source_error_records_nothing(self):
        def broken(url, headers, timeout):
            raise outcome_reader.ReadError("api.stripe.com returned HTTP 401")
        output = self.root / "fail.json"
        with mock.patch.object(outcome_reader, "http_get_json", broken):
            code, _, err = self.run_main("stripe", "--output", str(output), env={"STRIPE_API_KEY": "rk"})
        self.assertEqual(code, 1)
        self.assertIn("HTTP 401", err)
        self.assertFalse(output.exists())

    def test_existing_receipt_is_never_overwritten(self):
        output = self.root / "kept.json"
        output.write_text("original")
        code, _, err = self.run_main("stripe", "--output", str(output), env={"STRIPE_API_KEY": "rk"})
        self.assertEqual(code, 2)
        self.assertEqual(output.read_text(), "original")

    def test_json_reading_picks_fields_and_redacts_query_secrets(self):
        document = [{"metricName": "Traffic", "information": [{"totalSessionCount": "41", "pagesPerSession": 1.5}]}]
        seen = []

        def fake(url, headers, timeout):
            seen.append(headers)
            return document
        output = self.root / "traffic.json"
        with mock.patch.object(outcome_reader, "http_get_json", fake):
            code, out, err = self.run_main(
                "json", "--output", str(output),
                "--url", "https://example.com/stats?days=1&token=abc123",
                "--field", "sessions=0.information.0.totalSessionCount",
                "--field", "pages=0.information.0.pagesPerSession",
                "--auth-env", "STATS_TOKEN", env={"STATS_TOKEN": "bearer-secret"})
        self.assertEqual(code, 0, err)
        receipt = json.loads(output.read_text())
        self.assertEqual(receipt["metrics"], {"sessions": 41, "pages": 1.5})
        self.assertEqual(seen[0]["Authorization"], "Bearer bearer-secret")
        text = output.read_text()
        self.assertNotIn("abc123", text)
        self.assertNotIn("bearer-secret", text)
        self.assertIn("token=REDACTED", text)
        self.assertNotIn("stage_supported", receipt)
        self.assertIsNone(receipt["window"])
        self.assertIn("window set by the URL", out)

    def test_redirects_are_refused_so_tokens_stay_put(self):
        import http.server
        import threading
        received = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                received.append((self.path, self.headers.get("Authorization")))
                if self.path.startswith("/start"):
                    self.send_response(302)
                    self.send_header("Location", "http://127.0.0.1:{}/elsewhere".format(self.server.server_port))
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"n": 1}')

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:{}/start?token=abc".format(server.server_port)
        with self.assertRaises(outcome_reader.ReadError) as caught:
            outcome_reader.http_get_json(url, {"Authorization": "Bearer secret"}, 5)
        self.assertIn("not followed", str(caught.exception))
        self.assertNotIn("abc", str(caught.exception))
        self.assertEqual([path for path, _ in received], ["/start?token=abc"])  # never reached /elsewhere

    def test_json_reading_rejects_http_and_missing_paths(self):
        code, _, err = self.run_main("json", "--output", str(self.root / "a.json"), "--url", "http://example.com/x",
                                     "--field", "n=a")
        self.assertEqual(code, 1)
        self.assertIn("https", err)
        with mock.patch.object(outcome_reader, "http_get_json", lambda u, h, t: {"a": {"b": 1}}):
            code, _, err = self.run_main("json", "--output", str(self.root / "b.json"),
                                         "--url", "https://example.com/x", "--field", "n=a.c")
        self.assertEqual(code, 1)
        self.assertIn("no key 'c'", err)
        self.assertFalse((self.root / "b.json").exists())


if __name__ == "__main__":
    unittest.main()
