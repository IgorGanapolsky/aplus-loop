#!/usr/bin/env python3
"""Claude Code Stop hook: hold back a "done" claim that cites no receipt.

Python 3.8+, standard library only. Claude Code runs this when the agent is
about to finish a turn. If the final message claims a result (done, fixed,
shipped, deployed, live, merged, passing, verified) it must also do one of:

  - cite a receipt path under the evidence folder (default .aplus/evidence/)
    that exists, finished, and shows success: a capture_check.py receipt with
    command exit 0; or
  - quote an auto:metric=value@id token that matches a fetched (not relayed)
    record in collect.py's evidence log (default .aplus/evidence/metrics.jsonl); or
  - label the claim REPORTED, EXPECTED or UNKNOWN, so the reader knows it was
    not checked.

Otherwise the hook asks the agent to keep working: run the check with
capture_check.py and cite the receipt, or relabel the claim. It blocks at most
once per stop (Claude Code sets stop_hook_active on the retry), so it cannot
trap a session. It runs nothing, fetches nothing and sends nothing.

Settings: APLUS_EVIDENCE_DIR (default .aplus/evidence), APLUS_EVIDENCE_LOG
(default .aplus/evidence/metrics.jsonl) and APLUS_RECEIPT_MAX_AGE_HOURS
(default 24; 0 turns the age check off).
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys


CLAIM = re.compile(r"\b(done|fixed|shipped|deployed|live|merged|passing|passes|passed|verified|works now|is working)\b",
                   re.IGNORECASE)
LABEL = re.compile(r"\b(REPORTED|EXPECTED|UNKNOWN)\b")  # Upper case only: the labels are deliberate.
NEGATED = re.compile(r"\b(not|isn't|aren't|wasn't|haven't|hasn't|never|no longer)\s+(yet\s+)?(been\s+)?$", re.IGNORECASE)


def last_assistant_text(payload):
    text = payload.get("last_assistant_message")
    if isinstance(text, str) and text.strip():
        return text
    path = payload.get("transcript_path")
    if not path:
        return ""
    try:
        lines = Path(path).expanduser().read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("type") != "assistant":
            continue
        content = (entry.get("message") or {}).get("content")
        if isinstance(content, str) and content.strip():
            return content
        if isinstance(content, list):
            parts = [block.get("text", "") for block in content if isinstance(block, dict) and block.get("type") == "text"]
            if any(part.strip() for part in parts):
                return "\n".join(parts)
    return ""


def claims(text):
    found = []
    for match in CLAIM.finditer(text):
        before = text[max(0, match.start() - 30):match.start()]
        if NEGATED.search(before):
            continue
        found.append(match.group(0))
    return found


def parse_time(value):
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def judge_receipt(path, max_age_hours):
    """Return None when the receipt supports a claim, else the reason it does not."""
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "{} is missing or not JSON".format(path)
    if not isinstance(receipt, dict):
        return "{} is not a receipt".format(path)
    if receipt.get("state") != "completed":
        return "{} did not complete (state {})".format(path, receipt.get("state"))
    if "expectation" in receipt:
        # A red control runs the check on a deliberately broken artifact. It
        # shows whether the check can fail, never that the real check passed.
        return "{} is a red control (a check run on a deliberate break), not a passing check".format(path)
    if receipt.get("command_returncode") != 0:
        return "{} shows the check failed (exit {})".format(path, receipt.get("command_returncode"))
    return too_old(str(path), receipt.get("finished_at"), max_age_hours)


def too_old(name, when, max_age_hours):
    if max_age_hours <= 0:
        return None
    moment = parse_time(when)
    if moment is None:
        return "{} has no finish time".format(name)
    age = (datetime.now(timezone.utc) - moment).total_seconds() / 3600
    if age > max_age_hours:
        return "{} is {:.0f} hours old; fetch or run it again".format(name, age)
    return None


TOKEN = re.compile(r"auto:([A-Za-z0-9_.\-]+)=(-?[0-9]+(?:\.[0-9]+)?)@([0-9a-f]{12})")


def judge_token(match, log_path, max_age_hours):
    """Return None when the token matches a fetched record in collect.py's log, else why not."""
    metric, value, short = match.groups()
    name = match.group(0)
    try:
        lines = log_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return "{}: evidence log {} not found".format(name, log_path)
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict) or not str(record.get("id", "")).startswith(short):
            continue
        if record.get("metric") != metric:
            return "{}: log record {} is {}".format(name, short, record.get("metric"))
        logged = record.get("value")
        if not isinstance(logged, (int, float)) or abs(float(logged) - float(value)) > 0.005:
            return "{}: the log says {}".format(name, logged)
        if record.get("kind") != "api":
            return "{} was relayed by an agent, not fetched".format(name)
        return too_old(name, record.get("fetched_at"), max_age_hours)
    return "{}: no record {} in {}".format(name, short, log_path)


def decide(payload, environ=None):
    environ = os.environ if environ is None else environ
    if payload.get("stop_hook_active"):
        return None
    text = last_assistant_text(payload)
    found = claims(text)
    if not found or LABEL.search(text):
        return None
    root = Path(payload.get("cwd") or ".")
    folder = environ.get("APLUS_EVIDENCE_DIR", ".aplus/evidence").strip("/")
    try:
        max_age = float(environ.get("APLUS_RECEIPT_MAX_AGE_HOURS", "24"))
    except ValueError:
        max_age = 24.0
    # Keep Markdown and quote characters out of the path on both sides: `path`, [x](path), "path".
    stop = "[^\\s`'\"()\\[\\]<>]"
    cited = sorted(set(re.findall("(?:" + stop + "*/)?" + re.escape(folder) + "/" + stop + "+\\.json", text)))
    problems = []
    for citation in cited:
        path = Path(citation)
        problem = judge_receipt(path if path.is_absolute() else root / path, max_age)
        if problem is None:
            return None
        problems.append(problem)
    log = Path(environ.get("APLUS_EVIDENCE_LOG", folder + "/metrics.jsonl"))
    for match in TOKEN.finditer(text):
        problem = judge_token(match, log if log.is_absolute() else root / log, max_age)
        if problem is None:
            return None
        problems.append(problem)
    words = ", ".join(sorted(set(word.lower() for word in found)))
    if problems:
        detail = "The cited receipts do not support it: " + "; ".join(problems) + "."
    else:
        detail = "No receipt under {}/ or auto: token from the evidence log is cited.".format(folder)
    reason = ("A+ Loop claim gate: the reply claims a result ({}). {} Before finishing, run the acceptance "
              "check with capture_check.py and cite the receipt path, or fetch the number with collect.py and "
              "quote its auto: token, or label the claim REPORTED, EXPECTED or UNKNOWN.").format(words, detail)
    return {"decision": "block", "reason": reason}


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0  # Never trap a session on unreadable hook input.
    if not isinstance(payload, dict):
        return 0
    verdict = decide(payload)
    if verdict:
        print(json.dumps(verdict))
    return 0


if __name__ == "__main__":
    sys.exit(main())
