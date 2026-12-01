"""Weekly revenue scorecard and the prospect stage (stdlib only, no network)."""

from datetime import date, datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import followup  # noqa: E402
import scorecard  # noqa: E402

SCORECARD = ROOT / "scripts" / "scorecard.py"
FOLLOWUP = ROOT / "scripts" / "followup.py"
EXAMPLE = ROOT / "example" / "revenue-week"
HEADER = "name,stage,stage_date,channel,contact,context,followups_sent,source,added,first_message\n"
NOW = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


def run(script, *args):
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, check=False)


def stripe_log(path, paid, revenue=0.0, opened=4, with_email=0, end="2026-12-01T12:00:00Z", start="2026-11-24T12:00:00Z"):
    rows = []
    for metric, value in (("paid_charges", paid), ("net_revenue_usd", revenue), ("checkout_sessions", opened),
                          ("checkout_sessions_with_email", with_email), ("checkout_sessions_paid", paid)):
        rows.append({"metric": "stripe." + metric, "value": value, "source": "stripe", "kind": "api",
                     "fetched_at": end, "window": {"start": start, "end": end}})
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class ScorecardTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.dir = Path(self.directory.name)
        self.queue = self.dir / "queue.jsonl"

    def write(self, text):
        path = self.dir / "custom.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def leads(self, body):
        path = self.dir / "leads.csv"
        path.write_text(HEADER + body, encoding="utf-8")
        return followup.read_leads(path)[0]

    def test_nothing_moved_says_so_and_activity_alone_caps_at_25(self):
        body = "".join("P{},prospect,2026-11-28,,,,0,https://example.com/{},2026-11-28,\n".format(i, i) for i in range(10))
        body += "".join("S{},sent,2026-11-29,,,,0,,2026-11-20,\n".format(i) for i in range(5))
        log = self.dir / "m.jsonl"
        stripe_log(log, paid=0)
        report = scorecard.week_report(self.leads(body), date(2026, 12, 1), {}, {},
                                       scorecard.latest_stripe(log, date(2026, 12, 1)), now=NOW)
        self.assertTrue(report["nothing_moved"])
        self.assertEqual(report["score"], 25)
        self.assertTrue(scorecard.headline(report).endswith("0 replies from named leads. Nothing moved."))

    def test_paid_order_from_stripe_outweighs_any_activity(self):
        log = self.dir / "m.jsonl"
        stripe_log(log, paid=1, revenue=29.0)
        report = scorecard.week_report(self.leads(""), date(2026, 12, 1), {}, {},
                                       scorecard.latest_stripe(log, date(2026, 12, 1)), now=NOW)
        self.assertEqual(report["paid_orders"], 1)
        self.assertEqual(report["score"], 55)  # 50 paid + 5 nothing waiting
        self.assertIn("1 paid order ($29.00)", scorecard.headline(report))
        self.assertFalse(report["nothing_moved"])

    def test_replies_and_calls_count_only_inside_the_week(self):
        leads = self.leads("A,reply,2026-11-30,,,,0,,,\nB,call,2026-11-25,,,,0,,,\nC,reply,2026-11-20,,,,0,,,\n")
        report = scorecard.week_report(leads, date(2026, 12, 1), now=NOW)
        self.assertEqual((report["replies"], report["calls"]), (2, 1))
        self.assertEqual(report["score"], 15 + 10 + 5)
        self.assertIsNone(report["paid_orders"])
        self.assertIn("unknown paid orders", scorecard.headline(report))

    def test_stripe_reading_must_cover_the_same_week(self):
        log = self.dir / "m.jsonl"
        stripe_log(log, paid=3, start="2026-10-24T12:00:00Z", end="2026-11-23T12:00:00Z")  # 30 days, old
        self.assertEqual(scorecard.latest_stripe(log, date(2026, 12, 1)), {})

    def test_old_unapproved_drafts_lose_points_and_are_reported(self):
        self.queue.write_text(json.dumps({"type": "followup", "id": "a", "queued_at": "2026-11-27T12:00:00Z",
                                          "kind": "message_to_lead"}) + "\n", encoding="utf-8")
        entries, decisions = followup.read_queue(self.queue)
        report = scorecard.week_report([], date(2026, 12, 1), entries, decisions, now=NOW)
        self.assertEqual((report["drafts_waiting"], report["oldest_draft_days"]), (1, 4))
        self.assertFalse(report["quota_met"]["approvals"])

    def test_sent_follow_ups_count_toward_the_send_quota_but_approvals_alone_do_not(self):
        entries = {str(i): {"id": str(i), "kind": "message_to_lead", "queued_at": "2026-11-28T12:00:00Z"} for i in range(5)}
        decisions = {str(i): {"id": str(i), "decision": "approved", "decided_at": "2026-11-29T12:00:00Z"} for i in range(5)}
        report = scorecard.week_report([], date(2026, 12, 1), entries, decisions, now=NOW)
        self.assertEqual((report["followups_approved"], report["followups_sent"]), (5, 0))
        self.assertFalse(report["quota_met"]["sends"])
        rows = "".join("L{},sent,2026-11-10,,,,1,,,\n".format(i) for i in range(5))
        leads, errors = followup.read_leads(self.write("name,stage,stage_date,channel,contact,context,"
                                                       "followups_sent,source,added,last_followup\n" + rows.replace(
                                                           ",1,,,\n", ",1,,,2026-11-29\n")))
        self.assertEqual(errors, [])
        report = scorecard.week_report(leads, date(2026, 12, 1), entries, decisions, now=NOW)
        self.assertEqual((report["followups_sent"], report["sent_first_messages"]), (5, 0))
        self.assertTrue(report["quota_met"]["sends"])

    def test_a_follow_up_on_an_old_reply_is_not_a_new_reply(self):
        leads, _ = followup.read_leads(self.write("name,stage,stage_date,followups_sent,last_followup\n"
                                                  "Ada,reply,2026-11-10,1,2026-11-30\n"))
        report = scorecard.week_report(leads, date(2026, 12, 1), now=NOW)
        self.assertEqual((report["replies"], report["followups_sent"]), (0, 1))
        self.assertTrue(report["nothing_moved"])

    def test_example_cli_and_json(self):
        result = run(SCORECARD, str(EXAMPLE / "leads.csv"), "--evidence-log", str(EXAMPLE / "metrics.jsonl"),
                     "--queue", str(self.queue), "--week-ending", "2026-12-01", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["score"], 20)
        self.assertEqual(report["checkout"], {"opened": 10, "with_email": 0, "paid": 0})
        text = run(SCORECARD, str(EXAMPLE / "leads.csv"), "--evidence-log", str(EXAMPLE / "metrics.jsonl"),
                   "--queue", str(self.queue), "--week-ending", "2026-12-01").stdout
        self.assertIn("Nobody typed an email", text)
        self.assertIn("Quota: prospects 3/10 MISSED", text)


class ProspectStageTests(unittest.TestCase):
    def test_prospect_queues_reminder_then_the_written_message(self):
        with tempfile.TemporaryDirectory() as directory:
            leads, queue = Path(directory) / "leads.csv", Path(directory) / "q.jsonl"
            leads.write_text(HEADER + "Dev Patel,prospect,2026-12-01,email,d@example.com,his post,0,https://x.example,2026-12-01,\n",
                             encoding="utf-8")
            first = run(FOLLOWUP, "--queue", str(queue), "scan", str(leads), "--today", "2026-12-01")
            self.assertIn("1 newly queued", first.stdout)  # no 3-day wait for a prospect
            self.assertIn("(owner reminder)", first.stdout)
            leads.write_text(HEADER + 'Dev Patel,prospect,2026-12-01,email,d@example.com,his post,0,https://x.example,2026-12-01,"Hi Dev, one question."\n',
                             encoding="utf-8")
            second = run(FOLLOWUP, "--queue", str(queue), "scan", str(leads), "--today", "2026-12-01")
            self.assertIn("(first message)", second.stdout)
            self.assertIn("| Hi Dev, one question.", second.stdout)
            entry = json.loads(queue.read_text(encoding="utf-8").splitlines()[-1])
            self.assertEqual((entry["kind"], entry["source"]), ("first_message", "https://x.example"))
            approved = run(FOLLOWUP, "--queue", str(queue), "decide", entry["id"], "--approve")
            self.assertIn("set the lead's stage to sent", approved.stdout)

    def test_first_message_outside_prospect_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            leads = Path(directory) / "leads.csv"
            leads.write_text(HEADER + "Ana,sent,2026-11-20,,,,0,,,Hi\nBo,sent,2026-11-20,,,,0,,yesterday,\n", encoding="utf-8")
            rows, errors = followup.read_leads(leads)
            self.assertEqual(rows, [])
            self.assertIn("first_message is only used at stage prospect", errors[0])
            self.assertIn("added 'yesterday'", errors[1])


if __name__ == "__main__":
    unittest.main()
