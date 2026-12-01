"""Stale-lead follow-up queue (stdlib only, no network)."""

import contextlib
from datetime import date
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import followup  # noqa: E402

SCRIPT = ROOT / "scripts" / "followup.py"
EXAMPLE = ROOT / "example" / "followups" / "leads.csv"
HEADER = "name,stage,stage_date,channel,contact,context,followups_sent\n"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.dir = Path(self.directory.name)
        self.queue = self.dir / "queue.jsonl"

    def leads(self, body):
        path = self.dir / "leads.csv"
        path.write_text(HEADER + body, encoding="utf-8")
        return path

    def test_example_queues_exactly_the_stale_leads(self):
        result = run("--queue", str(self.queue), "scan", str(EXAMPLE), "--today", "2026-12-01", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        results = {line["lead"]: line["result"] for line in report["report"]}
        self.assertEqual(results, {"Ana Ruiz": "queued", "Ben Osei": "limit_reached", "Cara Lind": "queued",
                                   "Dev Patel": "fresh", "Eli Moss": "queued", "Fay Chen": "queued",
                                   "Gus Hart": "fresh"})
        self.assertNotIn("Hal Ito", results)  # paid: never followed up
        kinds = {entry["lead"]: entry["kind"] for entry in report["queued"]}
        self.assertEqual(kinds["Cara Lind"], "owner_reminder")
        self.assertEqual(kinds["Ana Ruiz"], "message_to_lead")
        for entry in report["queued"]:
            self.assertEqual(entry["status"], "pending_approval")
            self.assertIs(entry["sent"], False)

    def test_threshold_is_inclusive_at_three_days(self):
        path = self.leads("Ada,sent,2026-11-28,email,a@example.com,,0\nBo,sent,2026-11-29,email,b@example.com,,0\n")
        leads, errors = followup.read_leads(path)
        self.assertEqual(errors, [])
        new, report = followup.scan(leads, date(2026, 12, 1), 3, {})
        self.assertEqual([entry["lead"] for entry in new], ["Ada"])
        self.assertEqual({line["lead"]: line["result"] for line in report}, {"Ada": "queued", "Bo": "fresh"})

    def test_scan_is_idempotent_and_requeues_after_the_stage_moves(self):
        path = self.leads("Ada,sent,2026-11-20,email,a@example.com,,0\n")
        first = run("--queue", str(self.queue), "scan", str(path), "--today", "2026-12-01")
        second = run("--queue", str(self.queue), "scan", str(path), "--today", "2026-12-02")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("1 newly queued", first.stdout)
        self.assertIn("0 newly queued, 1 already queued", second.stdout)
        self.assertEqual(len(self.queue.read_text(encoding="utf-8").splitlines()), 1)
        # The lead replied: a new stage and date is a new follow-up, once it is stale.
        path = self.leads("Ada,reply,2026-12-02,email,a@example.com,,0\n")
        third = run("--queue", str(self.queue), "scan", str(path), "--today", "2026-12-06")
        self.assertIn("1 newly queued", third.stdout)
        self.assertEqual(len(self.queue.read_text(encoding="utf-8").splitlines()), 2)

    def test_dry_run_writes_nothing(self):
        path = self.leads("Ada,sent,2026-11-20,email,a@example.com,,0\n")
        result = run("--queue", str(self.queue), "scan", str(path), "--today", "2026-12-01", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Dry run", result.stdout)
        self.assertFalse(self.queue.exists())

    def test_business_days_skip_the_weekend(self):
        # Friday 2026-11-27 to Monday 2026-11-30 is 3 calendar days but 1 business day.
        path = self.leads("Ada,sent,2026-11-27,email,a@example.com,,0\n")
        leads, _ = followup.read_leads(path)
        self.assertEqual(followup.scan(leads, date(2026, 11, 30), 3, {})[1][0]["result"], "queued")
        self.assertEqual(followup.scan(leads, date(2026, 11, 30), 3, {}, business_days=True)[1][0]["result"], "fresh")

    def test_follow_up_limit_stops_messages_but_not_owner_reminders(self):
        path = self.leads("Ada,sent,2026-11-20,email,a@example.com,,1\nBo,approved,2026-11-20,email,b@example.com,,5\n")
        leads, _ = followup.read_leads(path)
        report = {line["lead"]: line["result"] for line in followup.scan(leads, date(2026, 12, 1), 3, {})[1]}
        self.assertEqual(report, {"Ada": "limit_reached", "Bo": "queued"})
        leads, _ = followup.read_leads(path)
        report = followup.scan(leads, date(2026, 12, 1), 3, {}, max_followups=2)[1]
        self.assertEqual(report[0]["result"], "queued")

    def test_bad_rows_are_errors_not_silent_skips(self):
        path = self.leads("Ada,sent,yesterday,email,,,0\nBo,ghosted,2026-11-20,,,,0\nCy,sent,2026-11-20,,,,x\n"
                          "Di,sent,2026-11-20,,,,0\n")
        result = run("--queue", str(self.queue), "scan", str(path), "--today", "2026-12-01")
        self.assertEqual(result.returncode, 1)
        self.assertIn("is not YYYY-MM-DD", result.stderr)
        self.assertIn("'ghosted' is not one of", result.stderr)
        self.assertIn("followups_sent 'x'", result.stderr)
        self.assertIn("1 newly queued", result.stdout)  # the good row still counts

    def test_surplus_fields_are_a_row_error(self):
        path = self.leads("Ada,sent,2026-11-20,email,a@example.com,the pilot, again,0\nDi,sent,2026-11-20,,,,0\n")
        result = run("--queue", str(self.queue), "scan", str(path), "--today", "2026-12-01")
        self.assertEqual(result.returncode, 1)
        self.assertIn("line 2: 1 more field(s) than the header", result.stderr)
        self.assertIn("1 newly queued", result.stdout)

    def test_same_name_different_contact_is_two_leads(self):
        path = self.leads("Sam Lee,sent,2026-11-20,email,sam@one.example,,0\nSam Lee,sent,2026-11-20,email,sam@two.example,,0\n")
        leads, _ = followup.read_leads(path)
        new, _ = followup.scan(leads, date(2026, 12, 1), 3, {})
        self.assertEqual([entry["contact"] for entry in new], ["sam@one.example", "sam@two.example"])

    def test_a_sent_follow_up_restarts_the_clock_without_moving_the_stage(self):
        path = self.dir / "leads.csv"
        path.write_text("name,stage,stage_date,followups_sent,last_followup\n"
                        "Ada,sent,2026-11-10,1,2026-11-29\nBo,sent,2026-11-10,1,2026-11-20\n"
                        "Cy,sent,2026-11-10,0,someday\n", encoding="utf-8")
        leads, errors = followup.read_leads(path)
        self.assertEqual(len(errors), 1)
        self.assertIn("last_followup 'someday'", errors[0])
        report = {line["lead"]: line for line in followup.scan(leads, date(2026, 12, 1), 3, {}, max_followups=2)[1]}
        self.assertEqual((report["Ada"]["result"], report["Ada"]["days"]), ("fresh", 2))
        self.assertEqual((report["Bo"]["result"], report["Bo"]["days"]), ("queued", 11))
        # The same stage and stage_date with a new follow-up day is a new draft, not a duplicate.
        before = followup.entry_id(leads[1])
        leads[1]["last_followup"] = date(2026, 11, 25)
        self.assertNotEqual(followup.entry_id(leads[1]), before)

    def test_approving_a_message_says_to_set_last_followup_not_stage_date(self):
        path = self.leads("Ada,sent,2026-11-20,email,a@example.com,,0\n")
        run("--queue", str(self.queue), "scan", str(path), "--today", "2026-12-01")
        entry = json.loads(self.queue.read_text(encoding="utf-8").splitlines()[0])
        approved = run("--queue", str(self.queue), "decide", entry["id"], "--approve")
        self.assertIn("set the lead's last_followup to the send day", approved.stdout)
        self.assertIn("Leave stage and stage_date as they are", approved.stdout)

    def test_missing_required_column_fails(self):
        path = self.dir / "leads.csv"
        path.write_text("name,stage\nAda,sent\n", encoding="utf-8")
        result = run("--queue", str(self.queue), "scan", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing column(s) stage_date", result.stderr)

    def test_future_dates_are_reported_not_queued(self):
        path = self.leads("Ada,sent,2026-12-09,email,,,0\n")
        leads, _ = followup.read_leads(path)
        self.assertEqual(followup.scan(leads, date(2026, 12, 1), 3, {})[1][0]["result"], "future_date")

    def test_custom_templates_and_unknown_fields(self):
        path = self.leads("Ada Byron,sent,2026-11-20,email,a@example.com,the pilot,0\n")
        templates = self.dir / "templates.json"
        templates.write_text(json.dumps({"sent": "Hey {first_name}, {days} days since {context}."}), encoding="utf-8")
        result = run("--queue", str(self.queue), "scan", str(path), "--today", "2026-12-01",
                     "--templates", str(templates), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["queued"][0]["draft"], "Hey Ada, 11 days since the pilot.")
        templates.write_text(json.dumps({"sent": "Hi {nickname}"}), encoding="utf-8")
        bad = run("--queue", str(self.dir / "fresh.jsonl"), "scan", str(path), "--today", "2026-12-01", "--templates", str(templates))
        self.assertEqual(bad.returncode, 1)
        self.assertIn("unknown field", bad.stderr)

    def test_scan_makes_no_network_connection(self):
        path = self.leads("Ada,sent,2026-11-20,email,a@example.com,,0\n")
        with mock.patch.object(socket.socket, "connect", side_effect=AssertionError("network used")), \
                contextlib.redirect_stdout(io.StringIO()):
            code = followup.main(["--queue", str(self.queue), "scan", str(path), "--today", "2026-12-01"])
        self.assertEqual(code, 0)


class DecideTests(unittest.TestCase):
    def test_decide_records_without_sending_and_only_once(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = Path(directory) / "q.jsonl"
            leads = Path(directory) / "leads.csv"
            leads.write_text(HEADER + "Ada,sent,2026-11-20,email,a@example.com,,0\n", encoding="utf-8")
            run("--queue", str(queue), "scan", str(leads), "--today", "2026-12-01")
            entry = json.loads(queue.read_text(encoding="utf-8").splitlines()[0])
            approved = run("--queue", str(queue), "decide", entry["id"], "--approve", "--note", "ok")
            self.assertEqual(approved.returncode, 0, approved.stderr)
            self.assertIn("Nothing was sent", approved.stdout)
            again = run("--queue", str(queue), "decide", entry["id"], "--reject")
            self.assertEqual(again.returncode, 1)
            self.assertIn("already approved", again.stderr)
            unknown = run("--queue", str(queue), "decide", "000000000000", "--approve")
            self.assertEqual(unknown.returncode, 1)
            listed = run("--queue", str(queue), "list")
            self.assertIn("[{}] approved - Ada".format(entry["id"]), listed.stdout)
            # The original entry is untouched; the decision is appended.
            lines = [json.loads(line) for line in queue.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([line.get("type") for line in lines], ["followup", "decision"])
            self.assertEqual(lines[0]["status"], "pending_approval")

    def test_owner_reminder_approval_does_not_count_as_a_follow_up(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = Path(directory) / "q.jsonl"
            leads = Path(directory) / "leads.csv"
            leads.write_text(HEADER + "Bo,approved,2026-11-20,email,b@example.com,,0\n", encoding="utf-8")
            scanned = run("--queue", str(queue), "scan", str(leads), "--today", "2026-12-01")
            self.assertIn("--queue {} decide ID".format(queue), scanned.stdout)
            entry = json.loads(queue.read_text(encoding="utf-8").splitlines()[0])
            approved = run("--queue", str(queue), "decide", entry["id"], "--approve")
            self.assertIn("Leave followups_sent as it is", approved.stdout)
            self.assertNotIn("add 1 to followups_sent", approved.stdout)

    def test_approve_hint_quotes_a_queue_path_with_spaces(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = Path(directory) / "my queue.jsonl"
            leads = Path(directory) / "leads.csv"
            leads.write_text(HEADER + "Ada,sent,2026-11-20,email,a@example.com,,0\n", encoding="utf-8")
            scanned = run("--queue", str(queue), "scan", str(leads), "--today", "2026-12-01")
            self.assertIn("--queue '{}' decide ID".format(queue), scanned.stdout)

    def test_source_has_no_sending_code(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for forbidden in ("smtplib", "urllib", "http.client", "socket", "requests", "subprocess"):
            self.assertNotIn("import " + forbidden, source)


if __name__ == "__main__":
    unittest.main()
