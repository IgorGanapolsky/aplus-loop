#!/usr/bin/env python3
"""Send a whole repository to SubQ Savant in one request and report what it finds.

Python 3.8+, standard library only. Design and rules:
docs/designs/2026-12-02-savant-review/design.md

    savant_review.py run  --root . [--issue-title "Savant review"] [--dry-run]
    savant_review.py eval --root . [--plants 5] [--issue-title "Savant eval"]

`run` selects tracked source files under a fixed send policy (no data files,
no secrets, credentials redacted), sends them with numbered lines, checks that
each finding's quote really appears in the cited lines, and writes
savant-report.md, savant-findings.json and savant-metrics.json. `eval` flips a
few operators in an in-memory copy first and measures how many Savant finds.

Every run outcome (ok, skipped, failed, dry-run) exits 0, so it never blocks
CI. Exit 2 is a usage error.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
import fnmatch
import hashlib
import html
import http.client
import json
import math
import os
from pathlib import Path
import random
import re
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request

# ---------------------------------------------------------------- policy

SOURCE_EXTS = set(
    ".py .js .mjs .cjs .ts .tsx .jsx .swift .rs .go .rb .sh .bash .zsh .yml "
    ".yaml .toml .md .html .css .sql .kt .java .c .h .m .mm".split()
)
SOURCE_NAMES = set("Dockerfile Makefile package.json Package.swift Cargo.toml pyproject.toml".split())
DENY_GLOBS = (
    ".env* *.pem *.key *.p12 *.mobileprovision *id_rsa* *secret* *credential* "
    "*.sqlite* *.db *.jsonl *.csv *.log"
).split()
DENY_DIRS = set("recordings transcripts fixtures testdata node_modules vendor dist build .build".split())
SECRET_PATTERNS = [
    re.compile(p)
    for p in (
        r"sk-[A-Za-z0-9_-]{20,}",
        r"gh[pousr]_[A-Za-z0-9]{30,}",
        r"github_pat_[A-Za-z0-9_]{30,}",
        r"AKIA[0-9A-Z]{16}",
        r"xox[abpr]-[A-Za-z0-9-]{10,}",
        r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    )
]
PRIVATE_KEY_BEGIN = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
PRIVATE_KEY_END = re.compile(r"-----END [A-Z ]*PRIVATE KEY-----")
EVAL_EXTS = set(".py .js .mjs .cjs .ts .tsx .jsx .swift .rs .go .rb .kt .java .c .h .m .mm".split())
CORE_DEFAULT = ["docs/designs/*/design.md"]
MAX_FILE_BYTES = 200_000
DEFAULT_MAX_INPUT_TOKENS = 1_500_000
MAX_INPUT_TOKENS_CLAMP = 3_000_000
CHARS_PER_TOKEN = 3.5
MAX_SPAN = 16
MIN_QUOTE_CHARS = 8
WINDOW = 3

# ---------------------------------------------------------------- API

API_URL = "https://api.subq.ai/v1/chat/completions"
MODEL = "subq-savant-1.4"
PRICES = {"input": 0.10e-6, "cached": 0.01e-6, "output": 0.50e-6, "as_of": "2026-12-02"}
DEFAULT_MAX_TOKENS = 64_000
DEFAULT_DEADLINE = 1500
ATTEMPT_TIMEOUT = 900
MAX_ATTEMPTS = 3
MAX_FINDINGS = 25
RETRY_STATUSES = {429, 503, 529}
BODY_LIMIT = 60_000
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

FINDINGS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["findings", "summary"],
    "properties": {
        "summary": {"type": "string", "description": "Two sentences on the overall state of the code."},
        "findings": {
            "type": "array",
            "description": "At most 25 findings, highest severity first.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["file", "line", "end_line", "category", "severity", "title",
                             "explanation", "quote", "suggested_fix"],
                "properties": {
                    "file": {"type": "string", "description": "Path exactly as in the FILE header."},
                    "line": {"type": "integer", "description": "First line of the problem."},
                    "end_line": {"type": "integer", "description": "Last line; end_line - line must be at most 15."},
                    "category": {"type": "string", "enum": ["bug", "security", "dead-code", "drift", "other"]},
                    "severity": {"type": "string", "enum": ["high", "medium", "low"]},
                    "title": {"type": "string"},
                    "explanation": {"type": "string"},
                    "quote": {"type": "string", "description": "Text copied exactly from one line between line and end_line, without its number prefix."},
                    "suggested_fix": {"type": "string"},
                },
            },
        },
    },
}

SYSTEM_PROMPT = """You review a software repository. The user message holds every file sent,
each under a header "### FILE <path> (<n> lines)" with lines numbered
"<number>|<text>".

Report real problems only: bugs, security problems, dead code (code that is
never called or can never run), and drift (code that no longer does what a
design.md file in the message says). Do not report style, naming,
formatting or missing comments. Do not report anything about files you were
not given.

For each finding:
- file: the path exactly as in its FILE header;
- line and end_line: the lines of the problem, at most 16 lines
  (end_line - line <= 15);
- quote: text copied exactly from one of those lines, without the
  "<number>|" prefix, at least 8 characters;
- category: bug, security, dead-code, drift or other;
- severity: high (wrong results, data loss, security), medium, or low.

Return at most 25 findings, highest severity first. If you find nothing,
return an empty list. Report drift only when a design.md file was sent."""

# ---------------------------------------------------------------- errors


class UsageError(Exception):
    pass


class ConnectionRefused(Exception):
    pass


class ReadTimeout(Exception):
    pass


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str = ""):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code, self.message = status, code, message

    @property
    def reason(self) -> str:
        return f"{self.status} {self.code}"


class OutputError(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


# ---------------------------------------------------------------- selection


@dataclass
class SourceFile:
    path: str
    text: str
    redactions: int
    tokens: int


@dataclass
class Selection:
    files: list = field(default_factory=list)
    dropped: list = field(default_factory=list)
    slices: int = 1
    slice: int = 0

    @property
    def est_input_tokens(self) -> int:
        return sum(f.tokens for f in self.files) + estimate_tokens(SYSTEM_PROMPT)

    @property
    def redactions(self) -> int:
        return sum(f.redactions for f in self.files)


def list_tracked(root: Path) -> list:
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        raise UsageError(f"cannot list tracked files in {root}: {error}")
    return [p for p in out.decode("utf-8", "surrogateescape").split("\0") if p]


def matches(path: str, globs) -> bool:
    return any(fnmatch.fnmatchcase(path, g) for g in globs)


def is_denied(path: str) -> bool:
    parts = path.lower().split("/")
    if any(seg in DENY_DIRS for seg in parts[:-1]):
        return True
    return any(fnmatch.fnmatchcase(parts[-1], g) for g in DENY_GLOBS)


def is_source(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    if name in SOURCE_NAMES:
        return True
    ext = os.path.splitext(name)[1].lower()
    return ext in SOURCE_EXTS


def redact(text: str):
    count = 0
    lines = text.split("\n")
    in_key = False
    for i, line in enumerate(lines):
        if in_key:
            if PRIVATE_KEY_END.search(line):
                in_key = False
            lines[i] = ""
            continue
        if PRIVATE_KEY_BEGIN.search(line):
            lines[i] = "[REDACTED]"
            count += 1
            in_key = not PRIVATE_KEY_END.search(line)
            continue
        for pattern in SECRET_PATTERNS:
            line, n = pattern.subn("[REDACTED]", line)
            count += n
        lines[i] = line
    return "\n".join(lines), count


def file_lines(text: str) -> list:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def render_file(f: SourceFile) -> str:
    lines = file_lines(f.text)
    body = "\n".join(f"{i}|{line}" for i, line in enumerate(lines, 1))
    return f"### FILE {f.path} ({len(lines)} lines)\n{body}"


def estimate_tokens(text: str) -> int:
    return int(math.ceil(len(text) / CHARS_PER_TOKEN))


def make_source(path: str, text: str) -> SourceFile:
    red, n = redact(text)
    f = SourceFile(path, red, n, 0)
    f.tokens = estimate_tokens(render_file(f))
    return f


def make_slices(files: list, room: int, dropped: list) -> list:
    slices, current, used = [], [], 0
    for f in sorted(files, key=lambda f: hashlib.sha256(f.path.encode()).hexdigest()):
        if f.tokens > room:
            dropped.append((f.path, "too-large"))
            continue
        if current and used + f.tokens > room:
            slices.append(current)
            current, used = [], 0
        current.append(f)
        used += f.tokens
    if current:
        slices.append(current)
    return slices


def current_week(now: datetime) -> int:
    return int(now.timestamp() // 86400) // 7


def select_files(root: Path, include=(), exclude=(), core=(), max_input_tokens=DEFAULT_MAX_INPUT_TOKENS,
                 week=0, read_bytes=None, tracked=None) -> Selection:
    read_bytes = read_bytes or (lambda p: p.read_bytes())
    cap = min(int(max_input_tokens), MAX_INPUT_TOKENS_CLAMP)
    sel = Selection()
    kept = []
    for path in sorted(tracked if tracked is not None else list_tracked(root)):
        if not is_source(path):
            sel.dropped.append((path, "not-source"))
        elif is_denied(path):
            sel.dropped.append((path, "denied"))
        elif include and not matches(path, include):
            sel.dropped.append((path, "not-included"))
        elif exclude and matches(path, exclude):
            sel.dropped.append((path, "excluded"))
        else:
            full = root / path
            try:
                data = read_bytes(full)
            except OSError:
                continue  # tracked but deleted in the work tree
            if len(data) > MAX_FILE_BYTES:
                sel.dropped.append((path, "too-big"))
            elif b"\0" in data[:8000]:
                sel.dropped.append((path, "binary"))
            else:
                kept.append(make_source(path, data.decode("utf-8", "replace")))
    core_files = [f for f in kept if matches(f.path, core)]
    others = [f for f in kept if not matches(f.path, core)]
    budget = cap - estimate_tokens(SYSTEM_PROMPT)
    while core_files and sum(f.tokens for f in core_files) > budget:
        biggest = max(core_files, key=lambda f: f.tokens)
        core_files.remove(biggest)
        sel.dropped.append((biggest.path, "budget"))
    room = budget - sum(f.tokens for f in core_files)
    if sum(f.tokens for f in others) <= room:
        chosen = others
    else:
        slices = make_slices(others, room, sel.dropped)
        sel.slices = max(1, len(slices))
        sel.slice = week % sel.slices
        chosen = slices[sel.slice] if slices else []
        chosen_paths = {f.path for f in chosen}
        sel.dropped.extend((f.path, "not-in-slice") for s in slices for f in s if f.path not in chosen_paths)
    sel.files = sorted(core_files, key=lambda f: f.path) + sorted(chosen, key=lambda f: f.path)
    return sel


# ---------------------------------------------------------------- request


def build_messages(selection: Selection) -> list:
    user = "\n\n".join(render_file(f) for f in selection.files)
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def http_post(url: str, body: bytes, headers: dict, timeout: float):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status, parts = resp.status, []
            try:
                for line in resp:
                    parts.append(line)
            except (http.client.HTTPException, ConnectionError) as error:
                # The server closed a stream mid-way. Keep what arrived;
                # assemble_stream reports it as stream_cut.
                print(f"::warning::stream closed early: {type(error).__name__}", file=sys.stderr)
            return status, b"".join(parts)
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except urllib.error.URLError as error:
        reason = error.reason
        if isinstance(reason, ConnectionRefusedError):
            raise ConnectionRefused(str(reason))
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise ReadTimeout(str(reason))
        raise ApiError(0, "network", str(reason))
    except (socket.timeout, TimeoutError) as error:
        raise ReadTimeout(str(error))


def _error_code(raw: bytes) -> tuple:
    try:
        err = json.loads(raw or b"{}").get("error") or {}
        return str(err.get("code") or "http"), str(err.get("message") or "")
    except (ValueError, AttributeError):
        return "http", raw[:200].decode("utf-8", "replace") if raw else ""


def assemble_stream(raw: bytes) -> dict:
    """Turn a server-sent-event body into the non-streaming response shape.

    Streaming keeps bytes flowing during long reasoning; a non-streaming
    request that reasoned for about nine minutes came back as a bare 502.
    A plain JSON body (no events) is accepted as is.
    """
    text = raw.decode("utf-8", "replace")
    if text.lstrip().startswith("{"):
        try:
            return json.loads(text)
        except ValueError:
            raise OutputError("invalid-json")
    content, refusal, reasoning, finish, usage, done = [], [], [], None, None, False
    for line in text.splitlines():
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            done = True
            break
        try:
            chunk = json.loads(data)
        except ValueError:
            raise OutputError("invalid-json")
        if chunk.get("error"):
            err = chunk["error"] if isinstance(chunk["error"], dict) else {"message": str(chunk["error"])}
            raise ApiError(200, str(err.get("code") or "stream_error"), str(err.get("message") or ""))
        if chunk.get("usage"):
            usage = chunk["usage"]
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            if delta.get("content"):
                content.append(delta["content"])
            if delta.get("reasoning"):
                reasoning.append(delta["reasoning"])
            if delta.get("refusal"):
                refusal.append(delta["refusal"])
            if choice.get("finish_reason"):
                finish = choice["finish_reason"]
    if not done:
        tail = "".join(reasoning)[-300:].replace("\n", " ")
        raise ApiError(200, "stream_cut", f"stream ended before [DONE] after {len(raw)} bytes"
                       f" ({sum(len(c) for c in content)} answer, {sum(len(r) for r in reasoning)} reasoning"
                       f" characters); reasoning tail: {tail}")
    message = {"content": "".join(content) if content else None}
    if refusal:
        message["refusal"] = "".join(refusal)
    return {"choices": [{"finish_reason": finish, "message": message}], "usage": usage or {}}


def call_api(messages, key, effort, max_tokens, deadline_s, post=http_post, clock=time.monotonic,
             sleep=time.sleep, wall=time.time):
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "reasoning_effort": effort,
        "max_tokens": max_tokens,
        "stream": True,
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "savant_findings", "strict": True, "schema": FINDINGS_SCHEMA}},
    }).encode()
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    start = clock()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        remaining = deadline_s - (clock() - start)
        if remaining <= 0:
            raise ApiError(0, "deadline", "no time left")
        try:
            status, raw = post(API_URL, body, headers, min(ATTEMPT_TIMEOUT, remaining))
        except ReadTimeout as error:
            raise ApiError(0, "read_timeout", str(error))
        except ConnectionRefused as error:
            status, raw, retry_error = None, b"", ApiError(0, "connection_refused", str(error))
        else:
            if 200 <= status < 300:
                return assemble_stream(raw), clock() - start
            code, message = _error_code(raw)
            retry_error = ApiError(status, code, message)
            if status not in RETRY_STATUSES:
                raise retry_error
        if attempt == MAX_ATTEMPTS:
            raise retry_error
        if status == 429:
            wait = 60 - (wall() % 60) + 1
        else:
            wait = 5 if attempt == 1 else 20
        if clock() - start + wait >= deadline_s:
            raise ApiError(0, "deadline", f"after {retry_error.reason}")
        sleep(wait)
    raise ApiError(0, "deadline", "retries exhausted")  # pragma: no cover


# ---------------------------------------------------------------- checks


def parse_findings(response: dict) -> dict:
    choice = (response.get("choices") or [{}])[0]
    if choice.get("finish_reason") == "length":
        raise OutputError("length")
    message = choice.get("message") or {}
    if message.get("refusal"):
        raise OutputError("refusal")
    content = message.get("content")
    if content is None or not str(content).strip():
        raise OutputError("empty")
    try:
        data = json.loads(content)
    except ValueError:
        raise OutputError("invalid-json")
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise OutputError("invalid-json")
    findings = [f for f in data["findings"] if isinstance(f, dict)]
    findings.sort(key=lambda f: SEVERITY_ORDER.get(f.get("severity"), 3))
    data["truncated"] = len(findings) > MAX_FINDINGS
    data["findings"] = findings[:MAX_FINDINGS]
    data["summary"] = str(data.get("summary") or "")
    return data


def _int(value, default=0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def span_ok(f: dict) -> bool:
    line, end = _int(f.get("line"), -1), _int(f.get("end_line"), -1)
    return line >= 1 and line <= end <= line + MAX_SPAN - 1


def check_citations(findings: list, selection: Selection) -> list:
    texts = {f.path: file_lines(f.text) for f in selection.files}
    out = []
    for f in findings:
        f = dict(f)
        cited = False
        lines = texts.get(f.get("file"))
        if lines is not None and span_ok(f):
            quote = re.sub(r"^\s*\d+\|", "", str(f.get("quote") or "")).strip()
            if len(quote) >= MIN_QUOTE_CHARS:
                window = lines[f["line"] - 1:f["end_line"]]
                cited = any(quote in line for line in window)
        f["cited"] = cited
        out.append(f)
    return out


def cost_usd(usage: dict) -> float:
    prompt = _int(usage.get("prompt_tokens"))
    cached = _int((usage.get("prompt_tokens_details") or {}).get("cached_tokens"))
    completion = _int(usage.get("completion_tokens"))
    return round((prompt - cached) * PRICES["input"] + cached * PRICES["cached"] + completion * PRICES["output"], 6)


FLIPS = [
    (re.compile(r"(?<![<>=!])<=(?!=)"), "<"),
    (re.compile(r"(?<![<>=!])>=(?!=)"), ">"),
    (re.compile(r"(?<![=!<>])==(?!=)"), "!="),
    (re.compile(r"(?<![=!])!=(?!=)"), "=="),
    (re.compile(r"\band\b"), "or"),
    (re.compile(r"\bor\b"), "and"),
    (re.compile(r"&&"), "||"),
    (re.compile(r"\|\|"), "&&"),
]


def _candidate(line: str):
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "//", "/*", "*")):
        return None
    hits = [(p, r) for p, r in FLIPS for _ in p.finditer(line)]
    return hits[0] if len(hits) == 1 else None


def plant_bugs(selection: Selection, n: int, seed: int):
    rng = random.Random(seed)
    files = [f for f in selection.files if os.path.splitext(f.path)[1].lower() in EVAL_EXTS]
    rng.shuffle(files)
    plants, changed = [], {}
    for f in files:
        if len(plants) >= n:
            break
        lines = file_lines(f.text)
        options = [i for i, line in enumerate(lines) if _candidate(line)]
        if not options:
            continue
        i = rng.choice(options)
        pattern, repl = _candidate(lines[i])
        before = lines[i]
        lines[i] = pattern.sub(repl, before, count=1)
        text = "\n".join(lines) + ("\n" if f.text.endswith("\n") else "")
        changed[f.path] = replace(f, text=text)
        plants.append({"file": f.path, "line": i + 1, "before": before, "after": lines[i]})
    files_out = [changed.get(f.path, f) for f in selection.files]
    return replace(selection, files=files_out), plants


def score_recall(plants: list, findings: list) -> dict:
    found = 0
    matched = set()
    for p in plants:
        for idx, f in enumerate(findings):
            if f.get("file") == p["file"] and span_ok(f) and f["line"] - WINDOW <= p["line"] <= f["end_line"] + WINDOW:
                found += 1
                matched.add(idx)
                break
    return {"plants": len(plants), "found": found,
            "recall": round(found / len(plants), 3) if plants else None,
            "other_findings": len(findings) - len(matched)}


# ---------------------------------------------------------------- output


def _no_ping(text: str) -> str:
    text = text.replace("@", "@​")
    return re.sub(r"#(?=\d)", "#​", text)


def neutralize(text) -> str:
    return _no_ping(str(text if text is not None else "")).replace("<!--", "&lt;!--")


MODEL_FIELDS = ("file", "title", "explanation", "quote", "suggested_fix")


def _day(metrics) -> str:
    return (metrics.get("started_at") or "")[:10]


def status_line(metrics: dict, marker: dict = None) -> str:
    commit7 = (metrics.get("commit") or "local")[:7]
    s = metrics["status"]
    if s == "ok" and metrics["mode"] == "eval":
        return (f"Savant eval of {commit7} on {_day(metrics)}: recall {metrics['found']}/{metrics['plants']}, "
                f"{metrics['findings']} findings, ${metrics['cost_usd']:.4f}.")
    if s == "ok":
        return (f"Savant review of {commit7} on {_day(metrics)}: {metrics['findings']} findings, "
                f"{metrics['confirmed']} with confirmed citations, ${metrics['cost_usd']:.4f} "
                f"({metrics['prompt_tokens']} in, {metrics['completion_tokens']} out), {metrics['latency_s']:.0f}s.")
    if s == "failed":
        marker = marker or {}
        when = marker.get("last_ok_date") or "no successful run yet"
        at = f" at {marker['last_ok']}" if marker.get("last_ok") else ""
        return f"Last run {_day(metrics)} failed: {metrics['reason']}. Findings below are from {when}{at}."
    if s == "skipped":
        return f"Savant {metrics['mode']} skipped: {metrics['reason']}."
    return f"Dry run: {metrics['files_sent']} files would be sent, est {metrics['est_input_tokens']} tokens."


def _withheld(metrics: dict) -> str:
    dropped = metrics.get("files_dropped") or []
    if not dropped:
        return ""
    rows = "".join(f"- {neutralize(p)} ({r})\n" for p, r in dropped[:50])
    more = f"... and {len(dropped) - 50} more (see the artifact)\n" if len(dropped) > 50 else ""
    return f"\n<details><summary>Withheld files ({len(dropped)})</summary>\n\n{rows}{more}</details>\n"


def render_report(metrics: dict, findings: list, summary: str = "", plants=()) -> str:
    head = status_line(metrics)
    if metrics["status"] != "ok":
        return head + "\n" + _withheld(metrics)
    rate = metrics.get("citation_rate")
    span = metrics.get("median_span")
    out = [head, "",
           f"**Measured:** {metrics['files_sent']} files sent, {len(metrics['files_dropped'])} withheld, "
           f"est {metrics['est_input_tokens']} tokens; slice {metrics['slice'] + 1} of {metrics['slices']}; "
           f"citation rate {'n/a' if rate is None else f'{rate:.2f}'}; median span {'n/a' if span is None else span}; "
           f"model {metrics['model']}, effort {metrics['effort']}." +
           (" Truncated to 25 findings." if metrics.get("truncated") else ""),
           "", neutralize(summary)]
    for sev in ("high", "medium", "low"):
        group = [f for f in findings if f.get("severity") == sev]
        if not group:
            continue
        out += ["", f"### {sev.capitalize()}"]
        for f in group:
            g = {k: neutralize(f.get(k)) for k in MODEL_FIELDS}
            flag = "" if f.get("cited") else " · citation not found"
            out.append(f"- **{g['title']}** — `{g['file']}:{f.get('line')}-{f.get('end_line')}` "
                       f"({neutralize(f.get('category'))}){flag}")
            out.append(f"  {g['explanation']}")
            out.append(f"  > {_no_ping(html.escape(str(f.get('quote') or ''), quote=False))}")
            out.append(f"  Fix: {g['suggested_fix']}")
    if plants:
        out += ["", "### Planted bugs"]
        out += [f"- `{neutralize(p['file'])}:{p['line']}`: `{neutralize(p['before'].strip())}` -> "
                f"`{neutralize(p['after'].strip())}`" for p in plants]
    return "\n".join(out) + "\n" + _withheld(metrics)


def write_outputs(out_dir: Path, report: str, findings: list, metrics: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "savant-report.md").write_text(report, encoding="utf-8")
    (out_dir / "savant-findings.json").write_text(json.dumps(findings, indent=2), encoding="utf-8")
    (out_dir / "savant-metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")


# Copied verbatim from scripts/egm_design_gate.py (Api) on purpose: this script
# is downloaded as a single file. Apply any fix to both copies.
class Api:
    def __init__(self, token: str, repo: str):
        self.token, self.base = token, f"https://api.github.com/repos/{repo}"

    def call(self, path: str, method: str = "GET", data: dict | None = None):
        url = path if path.startswith("http") else self.base + path
        req = urllib.request.Request(url, method=method, data=json.dumps(data).encode() if data else None, headers={
            "Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"null")

    def pages(self, path: str, limit: int = 30):
        sep = "&" if "?" in path else "?"
        for page in range(1, limit + 1):
            batch = self.call(f"{path}{sep}per_page=100&page={page}")
            if not batch:
                return
            yield from batch
            if len(batch) < 100:
                return


MARKER = re.compile(r"^<!-- savant: failures=(\d+) last_ok=(\S*) last_ok_date=(\S*) -->$")
LABEL = "savant-review"


def read_marker(body: str) -> dict:
    lines = (body or "").split("\n")
    m = MARKER.match(lines[1].strip()) if len(lines) > 1 else None
    if not m:
        return {"failures": 0, "last_ok": "", "last_ok_date": ""}
    return {"failures": int(m.group(1)), "last_ok": m.group(2), "last_ok_date": m.group(3)}


def marker_line(failures: int, last_ok: str, last_ok_date: str) -> str:
    return f"<!-- savant: failures={failures} last_ok={last_ok} last_ok_date={last_ok_date} -->"


def _cut(body: str) -> str:
    if len(body) <= BODY_LIMIT:
        return body
    return body[:BODY_LIMIT] + "\n\n… cut at 60,000 characters; the full report is in the workflow artifact.\n"


def upsert_issue(api, title: str, metrics: dict, report: str) -> None:
    status = metrics["status"]
    if status not in ("ok", "failed"):
        return
    issue = next((i for i in api.pages(f"/issues?state=open&labels={LABEL}", 3) if i.get("title") == title), None)
    if status == "ok":
        commit7 = (metrics.get("commit") or "local")[:7]
        lines = report.split("\n", 1)
        body = _cut(lines[0] + "\n" + marker_line(0, commit7, _day(metrics)) + "\n" + (lines[1] if len(lines) > 1 else ""))
        if issue:
            api.call(f"/issues/{issue['number']}", "PATCH", {"body": body})
        else:
            api.call("/issues", "POST", {"title": title, "body": body, "labels": [LABEL]})
        return
    if not issue:
        return
    old = issue.get("body") or ""
    marker = read_marker(old)
    failures = marker["failures"] + 1
    rest = old.split("\n", 2)[2] if old.count("\n") >= 2 and read_marker(old) != {"failures": 0, "last_ok": "", "last_ok_date": ""} else old
    body = _cut(status_line(metrics, marker) + "\n" + marker_line(failures, marker["last_ok"], marker["last_ok_date"]) + "\n" + rest)
    api.call(f"/issues/{issue['number']}", "PATCH", {"body": body})
    if failures == 3:
        api.call(f"/issues/{issue['number']}/comments", "POST", {"body": (
            f"Savant review has failed 3 runs in a row. Last reason: {metrics['reason']}. "
            f"Findings in this issue are from {marker['last_ok_date'] or 'no successful run'}.")})


# ---------------------------------------------------------------- main


def _commit(root: Path) -> str:
    try:
        return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True,
                              check=True).stdout.decode().strip()
    except (OSError, subprocess.CalledProcessError):
        return "local"


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    for name in ("run", "eval"):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.add_argument("--include", action="append", default=[])
        p.add_argument("--exclude", action="append", default=[])
        p.add_argument("--core", action="append", default=[])
        p.add_argument("--max-input-tokens", type=int, default=DEFAULT_MAX_INPUT_TOKENS)
        p.add_argument("--seed", type=int)
        p.add_argument("--effort", choices=["low", "high", "max"], default="high")
        p.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
        p.add_argument("--deadline", type=float, default=DEFAULT_DEADLINE)
        p.add_argument("--out", default="savant-out")
        p.add_argument("--issue-title")
        p.add_argument("--dry-run", action="store_true")
        if name == "eval":
            p.add_argument("--plants", type=int, default=5)
    return ap.parse_args(argv)


def main(argv=None, post=http_post, now=None, api_factory=Api, environ=None) -> int:
    environ = os.environ if environ is None else environ
    try:
        args = parse_args(argv)
    except SystemExit as exit_:
        return 2 if exit_.code else 0
    mode = "review" if args.mode == "run" else "eval"
    root = Path(args.root).resolve()
    now = now or datetime.now(timezone.utc)
    seed = args.seed if args.seed is not None else current_week(now)
    try:
        selection = select_files(root, args.include, args.exclude, CORE_DEFAULT + args.core,
                                 args.max_input_tokens, seed)
    except UsageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    metrics = {
        "status": None, "reason": None, "mode": mode,
        "repo": environ.get("GITHUB_REPOSITORY") or "local", "commit": _commit(root),
        "model": MODEL, "effort": args.effort, "seed": seed,
        "started_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "latency_s": None,
        "files_sent": len(selection.files), "sent": [f.path for f in selection.files],
        "files_dropped": [list(d) for d in selection.dropped],
        "est_input_tokens": selection.est_input_tokens, "redactions": selection.redactions,
        "slices": selection.slices, "slice": selection.slice,
        "prompt_tokens": None, "cached_tokens": None, "completion_tokens": None, "reasoning_tokens": None,
        "cost_usd": None, "prices_as_of": PRICES["as_of"],
        "findings": None, "confirmed": None, "citation_rate": None, "median_span": None, "truncated": None,
        "plants": None, "found": None, "recall": None, "other_findings": None,
    }
    findings, summary, plants = [], "", []
    key = (environ.get("SUBQ_API_KEY") or "").strip()
    if args.dry_run:
        metrics["status"] = "dry-run"
    elif not key:
        metrics["status"], metrics["reason"] = "skipped", "SUBQ_API_KEY is not set"
        print("::warning::SUBQ_API_KEY is not set; Savant review skipped")
    else:
        if mode == "eval":
            selection, plants = plant_bugs(selection, args.plants, seed)
        response = None
        try:
            response, latency = call_api(build_messages(selection), key, args.effort, args.max_tokens,
                                         args.deadline, post=post)
            metrics["latency_s"] = round(latency, 1)
            data = parse_findings(response)
            findings = check_citations(data["findings"], selection)
            summary = data["summary"]
            confirmed = sum(1 for f in findings if f["cited"])
            spans = [f["end_line"] - f["line"] + 1 for f in findings if span_ok(f)]
            metrics.update(status="ok", findings=len(findings), confirmed=confirmed,
                           citation_rate=round(confirmed / len(findings), 3) if findings else None,
                           median_span=statistics.median(spans) if spans else None,
                           truncated=data["truncated"])
            if mode == "eval":
                metrics.update(score_recall(plants, findings))
        except (ApiError, OutputError) as error:
            metrics["status"], metrics["reason"] = "failed", error.reason
            print(f"::warning::Savant request failed: {error.reason}: {getattr(error, 'message', '')}"[:800])
        except Exception as error:  # never crash the job: record it like any other failure
            metrics["status"], metrics["reason"] = "failed", f"error {type(error).__name__}"
        if isinstance(response, dict) and response.get("usage"):
            usage = response["usage"]
            metrics.update(prompt_tokens=_int(usage.get("prompt_tokens")),
                           cached_tokens=_int((usage.get("prompt_tokens_details") or {}).get("cached_tokens")),
                           completion_tokens=_int(usage.get("completion_tokens")),
                           reasoning_tokens=_int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens")),
                           cost_usd=cost_usd(usage))
            if metrics["status"] == "ok" and metrics["latency_s"] is None:
                metrics["latency_s"] = 0.0
    report = render_report(metrics, findings, summary, plants if metrics["status"] == "ok" else ())
    write_outputs(Path(args.out), report, findings, metrics)
    print(status_line(metrics))
    if args.issue_title and metrics["status"] in ("ok", "failed"):
        token, repo = environ.get("GITHUB_TOKEN"), environ.get("GITHUB_REPOSITORY")
        if not token or not repo:
            print("::notice::GITHUB_TOKEN or GITHUB_REPOSITORY not set; issue update skipped")
        else:
            try:
                upsert_issue(api_factory(token, repo), args.issue_title, metrics, report)
            except Exception as error:  # never fail the run on an issue update
                print(f"::warning::issue update failed: {error}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
