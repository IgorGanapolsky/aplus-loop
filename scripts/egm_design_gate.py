#!/usr/bin/env python3
"""Elephant-Goldfish design gate.

Large code changes must point at a design that fresh-context (Goldfish)
reviewers checked and passed, or name a skip category with a reason.
Which work needs which track is decided in the `egm-run` skill; this script
only enforces the CI threshold below.

  check       Pass or fail one pull request (event JSON + changed files JSON).
  scoreboard  Score merged PRs over the last N days through the GitHub API and
              optionally update one issue in place (needs GH_TOKEN, REPO).

Python 3 standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

MIN_CODE_LINES = 400
SKIP_CATEGORIES = ("mechanical", "revert", "generated", "hotfix", "rollout", "other")
BOT_LOGINS = ("dependabot[bot]", "renovate[bot]", "github-actions[bot]")
VERDICT_RE = re.compile(r"^EGM verdict: GO \(open blockers: 0\)$")  # exact, case-sensitive
VERDICT_LINES = 5  # the verdict must be one of the first non-empty lines of the report
DESIGN_RE = re.compile(r"^\s*(?:\*\*)?Design(?:\*\*)?\s*:(?:\*\*)?\s*`?(docs/designs/[^\s`]*)`?", re.I | re.M)
SKIP_RE = re.compile(r"^\s*(?:\*\*)?EGM(?:\*\*)?\s*:(?:\*\*)?\s*skip\s*[-–—]+\s*([a-z-]+)\s*:\s*(.+)$", re.I | re.M)
# Not code: docs, tests, lockfiles, generated and media files. Differs from
# upstream's pr-scope-advisory.yml in two ways: it adds media, Swift/Xcode and
# Go lockfiles, and it excludes Markdown everywhere EXCEPT agent definitions
# (skills/, agents/, prompts/), which count as code as they do upstream.
# Workflows under .github/workflows/ count as code (they are a security path).
NOT_CODE_RE = re.compile(
    r"(^|/)(docs|tests?|testdata|__tests__|fixtures|dist|vendor|node_modules)/"
    r"|(^|/)test_[^/]+$|_test\.[a-z0-9]+$|\.(test|spec)\.[a-z0-9]+$"
    r"|\.(md|mdx|txt|rst|lock|svg|png|jpe?g|gif|webp|ico|mp4|mov|pdf|csv|jsonl|snap|pbxproj)$"
    r"|(^|/)(package-lock\.json|pnpm-lock\.yaml|poetry\.lock|Package\.resolved|go\.sum)$",
    re.I,
)
SWIFT_TEST_RE = re.compile(r"(^|/)[^/]*Tests/|[A-Za-z0-9]Tests?\.swift$")  # case-sensitive: FooTests.swift, not Latest.swift
AGENT_MD_RE = re.compile(r"(^|/)(skills|agents|prompts)/[^ ]*\.md$", re.I)


def strip_comments(body: str) -> str:
    """Only plain lines count: drop HTML comments (template hints), fenced code
    blocks and quoted lines."""
    body = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    body = re.sub(r"^\s*(```|~~~).*?^\s*\1\s*$", "", body, flags=re.S | re.M)
    return "\n".join(l for l in body.splitlines() if not l.lstrip().startswith(">"))


def is_code(path: str) -> bool:
    if AGENT_MD_RE.search(path) and not re.search(r"(^|/)(docs|tests?)/", path, re.I):
        return True
    return not (NOT_CODE_RE.search(path) or SWIFT_TEST_RE.search(path))


def code_lines(files: list[dict]) -> int:
    return sum(int(f.get("additions", 0)) + int(f.get("deletions", 0)) for f in files if is_code(f.get("filename", "")))


NOGO_RE = re.compile(r"^EGM verdict: NO-GO\b")


def legacy_review_ok(text: str) -> bool:
    """A legacy <name>.review.md passes unless its head records a NO-GO verdict.

    Older reviews carry no verdict line and still count; a retroactive review
    that says NO-GO keeps the design out until its blockers are fixed.
    """
    head = [l.strip() for l in text.splitlines() if l.strip()][:VERDICT_LINES]
    return not any(NOGO_RE.match(l) for l in head)


# The three Goldfish stages Google's post names: comprehension check, antagonistic
# (critic) review, and the implementation-readiness go/no-go. Each leaves a report.
STAGE_REPORTS = ("comprehension_report.md", "critic_report.md", "implementation_readiness_report.md")
# Sections the post says a design doc holds besides the problem and plan.
REQUIRED_SECTIONS = (
    ("Alternatives Considered", re.compile(r"^#{1,4}[ \t]+Alternatives\b", re.I | re.M)),
    ("Implementation Plan (the files to change)", re.compile(r"^#{1,4}[ \t]+(Detailed[ \t]+)?Implementation[ \t]+Plan\b", re.I | re.M)),
)


def design_status(names: set[str], report_text: str, legacy_review: bool, design_text: str = "") -> str | None:
    """Return None when the design is ready, else the reason it is not.

    names: file names in the design folder. report_text: text of
    consolidated_review_report.md ('' if absent). legacy_review: for a
    single-file design, whether <name>.review.md exists beside it.
    design_text: text of design.md.
    """
    if legacy_review:
        return None
    if "design.md" not in names:
        return "has no design.md (rename design_draft.md once the readiness stage has no open blocker)"
    if "consolidated_review_report.md" not in names:
        return "has no consolidated_review_report.md from a Goldfish review"
    missing = [r for r in STAGE_REPORTS if r not in names]
    if missing:
        return ("is missing Goldfish stage report(s): " + ", ".join(missing)
                + " (comprehension, antagonistic critic and readiness each leave one)")
    gaps = [label for label, rx in REQUIRED_SECTIONS if not rx.search(design_text)]
    if gaps:
        return "design.md has no section: " + "; ".join(gaps)
    head = [l.strip() for l in report_text.splitlines() if l.strip()][:VERDICT_LINES]
    if not any(VERDICT_RE.match(l) for l in head):
        return ("review report does not start with 'EGM verdict: GO (open blockers: 0)' "
                "(blockers remain or the verdict was not recorded)")
    return None


def check_local(rel: str, root: Path) -> str | None:
    rel = rel.rstrip(").,")
    base = (root / "docs" / "designs").resolve()
    path = (root / rel).resolve()
    if path == base or base not in path.parents:
        return f"Design path {rel} must be a folder or file inside docs/designs/"
    if not path.exists():
        return f"Design path {rel} is not in this branch. Commit the design folder with the PR."
    if path.is_file():
        reviews = [path.with_name(path.stem + sfx) for sfx in (".review.md", "-review.md")]
        reviews = [r for r in reviews if r.is_file()]
        if not reviews:
            return f"{rel} is a single file with no {path.stem}.review.md beside it"
        if not all(legacy_review_ok(r.read_text(errors="replace")) for r in reviews):
            return f"{rel}: its review says EGM verdict: NO-GO. Fix the blockers and update the review first."
        return None
    names = {p.name for p in path.iterdir() if p.is_file()}
    report, doc = path / "consolidated_review_report.md", path / "design.md"
    why = design_status(names, report.read_text(errors="replace") if report.is_file() else "", False,
                        doc.read_text(errors="replace") if doc.is_file() else "")
    return f"{rel} {why}" if why else None


def evaluate(body: str, author: str, files: list[dict], root: Path, is_bot: bool = False) -> tuple[bool, str]:
    body = strip_comments(body)
    if is_bot or author in BOT_LOGINS:
        return True, f"exempt: bot author {author}"
    lines = code_lines(files)
    design = DESIGN_RE.search(body)
    if design:  # a Design line is always validated, even on a small PR, to catch typos
        why = check_local(design.group(1), root)
        if why:
            return False, why
        return True, f"ok: design {design.group(1)} review report says GO ({lines} code lines)"
    skip = SKIP_RE.search(body)
    if skip:
        cat, reason = skip.group(1).lower(), skip.group(2).strip()
        if cat not in SKIP_CATEGORIES:
            return False, f"EGM skip category '{cat}' is not one of: {', '.join(SKIP_CATEGORIES)}"
        if len(reason) < 10:
            return False, "EGM skip needs a real reason (10+ characters) after the category."
        return True, f"ok: skip ({cat}) '{reason}' ({lines} code lines)"
    if lines < MIN_CODE_LINES:
        return True, f"ok: small change ({lines} code lines < {MIN_CODE_LINES})"
    return False, (
        f"This PR changes {lines} lines of code (limit {MIN_CODE_LINES}) without a reviewed design.\n"
        "Add ONE line to the PR description:\n"
        "  Design: docs/designs/<YYYY-MM-DD-slug>/   (run the egm-run skill or /egm:egm-review first)\n"
        "or\n"
        f"  EGM: skip - <category>: <reason>   (category: {', '.join(SKIP_CATEGORIES)})"
    )


def _summary(text: str) -> None:
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(text + "\n")


def cmd_check(args: argparse.Namespace) -> int:
    pr = json.loads(Path(args.event).read_text()).get("pull_request", {})
    files = json.loads(Path(args.files).read_text())
    user = pr.get("user") or {}
    ok, msg = evaluate(pr.get("body") or "", user.get("login", ""), files, Path(args.root), user.get("type") == "Bot")
    print(("PASS " if ok else "FAIL ") + msg)
    _summary(f"### Elephant-Goldfish design gate\n\n{'Pass' if ok else 'Fail'}: {msg}")
    return 0 if ok else 1


def range_files(base: str, head: str, root: Path) -> list:
    out = subprocess.run(["git", "-C", str(root), "diff", "--numstat", "--no-renames", f"{base}..{head}"],
                         check=True, capture_output=True, text=True).stdout
    files = []
    for line in out.splitlines():
        add, dele, name = line.split("\t", 2)
        files.append({"filename": name, "additions": int(add) if add.isdigit() else 0,
                      "deletions": int(dele) if dele.isdigit() else 0})
    return files


def head_designs(head: str, root: Path, dest: Path) -> Path:
    """Export docs/designs as it is in commit `head` into dest; return dest as the root."""
    (dest / "docs" / "designs").mkdir(parents=True)
    ls = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "-z", head, "--", "docs/designs"],
                        check=True, capture_output=True, text=True).stdout
    for entry in filter(None, ls.split("\0")):
        meta, name = entry.split("\t", 1)
        if meta.split()[0] not in ("100644", "100755"):  # symlinks and submodules never count as reviews
            continue
        blob = subprocess.run(["git", "-C", str(root), "show", f"{head}:{name}"],
                              check=True, capture_output=True).stdout
        out = dest / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
    return dest


def cmd_check_range(args: argparse.Namespace) -> int:
    """Direct pushes to main (no PR): the commit messages in base..head play the PR body."""
    root = Path(args.root)
    body = subprocess.run(["git", "-C", str(root), "log", "--format=%B", f"{args.base}..{args.head}"],
                          check=True, capture_output=True, text=True).stdout
    # Validate the design as committed at --head, not the working tree: an untracked
    # or uncommitted design must not let a push through.
    with tempfile.TemporaryDirectory() as tmp:
        tree = head_designs(args.head, root, Path(tmp))
        ok, msg = evaluate(body, "", range_files(args.base, args.head, root), tree)
    print(("PASS " if ok else "FAIL ") + msg)
    _summary(f"### Elephant-Goldfish design gate (push)\n\n{'Pass' if ok else 'Fail'}: {msg}")
    return 0 if ok else 1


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


def pr_bodies(api: "Api", sha: str) -> list:
    """Bodies of the PRs a commit belongs to (a squash merge keeps the line there)."""
    try:
        return [p.get("body") or "" for p in (api.call(f"/commits/{sha}/pulls") or []) if isinstance(p, dict)]
    except urllib.error.URLError:
        return []


def commit_files(api: "Api", sha: str, limit: int = 30) -> list:
    """All changed files of one commit; GitHub pages the list for big commits."""
    files: list = []
    for page in range(1, limit + 1):
        batch = (api.call(f"/commits/{sha}?per_page=100&page={page}") or {}).get("files") or []
        files.extend(batch)
        if len(batch) < 100:
            break
    return files


def remote_design_ok(api: Api, rel: str, ref: str) -> bool:
    rel = rel.rstrip("/").rstrip(").,")
    q = f"?ref={urllib.parse.quote(ref)}"
    try:
        listing = api.call(f"/contents/{urllib.parse.quote(rel)}{q}")
    except urllib.error.URLError:  # HTTPError (404) or a network failure: not verified
        return False
    if isinstance(listing, dict):  # single legacy file
        stem = rel[:-3] if rel.lower().endswith(".md") else rel
        import base64
        texts = []
        for sfx in (".review.md", "-review.md"):
            try:
                blob = api.call(f"/contents/{urllib.parse.quote(stem + sfx)}{q}")
            except urllib.error.URLError:
                continue
            texts.append(base64.b64decode((blob or {}).get("content", "") or "").decode(errors="replace"))
        # Same rule as check_local: every review file beside the design must pass, not just the first found.
        return bool(texts) and all(legacy_review_ok(t) for t in texts)
    names = {i["name"] for i in listing if i.get("type") == "file"}
    import base64

    def read(name: str) -> str:
        if name not in names:
            return ""
        blob = api.call(f"/contents/{urllib.parse.quote(rel)}/{name}{q}")
        return base64.b64decode((blob or {}).get("content", "") or "").decode(errors="replace")

    try:
        return design_status(names, read("consolidated_review_report.md"), False, read("design.md")) is None
    except urllib.error.URLError:  # a report or design.md could not be fetched: not verified
        return False


def cmd_scoreboard(args: argparse.Namespace, api: "Api | None" = None) -> int:
    api = api or Api(os.environ["GH_TOKEN"], os.environ["REPO"])
    since = (datetime.now(timezone.utc) - timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = []  # (label, login, is_bot, body, ref, files_fn, when)
    if getattr(args, "mode", "prs") == "commits":  # repos that push straight to main
        for c in api.pages(f"/commits?since={since}"):
            if len(c.get("parents") or []) > 1:
                continue
            login = (c.get("author") or {}).get("login", "")
            when = ((c.get("commit") or {}).get("committer") or {}).get("date", "")
            items.append((c["sha"][:7], login, (c.get("author") or {}).get("type") == "Bot",
                          c["commit"]["message"], c["sha"],
                          lambda sha=c["sha"]: commit_files(api, sha), when))
    else:
        for pr in api.pages("/pulls?state=closed&sort=updated&direction=desc"):
            if pr["updated_at"] < since:
                break
            if pr.get("merged_at") and pr["merged_at"] >= since:
                items.append((f"#{pr['number']}", pr["user"]["login"], pr["user"].get("type") == "Bot",
                              pr.get("body") or "", pr["merge_commit_sha"] or pr["head"]["sha"],
                              lambda n=pr["number"]: list(api.pages(f"/pulls/{n}/files")), pr["merged_at"]))
    merged = items
    gate_start = getattr(args, "gate_start", "") or ""
    needed, designed, linked, unaccounted, skips = 0, 0, [], [], {c: 0 for c in SKIP_CATEGORIES}
    before = []
    commits_mode = getattr(args, "mode", "prs") == "commits"
    for label, login, is_bot, raw, ref, files_fn, when in items:
        if login in BOT_LOGINS or is_bot:
            continue
        if code_lines(files_fn()) < MIN_CODE_LINES:
            continue
        if gate_start and when and when[:len(gate_start)] < gate_start:
            before.append(label)  # merged before the gate existed: listed, not scored
            continue
        needed += 1
        if commits_mode:  # a squash-merged PR keeps its Design:/skip line in the PR body, not the commit
            raw = raw + "\n" + "\n".join(pr_bodies(api, ref))
        body = strip_comments(raw)
        d, s = DESIGN_RE.search(body), SKIP_RE.search(body)
        if d:  # same precedence as the gate: a Design line is judged on its own
            if remote_design_ok(api, d.group(1), ref):
                designed += 1
                linked.append(f"{label} → {d.group(1)}")
            else:
                unaccounted.append(label)
        elif s and s.group(1).lower() in skips and len(s.group(2).strip()) >= 10:
            skips[s.group(1).lower()] += 1
        else:
            unaccounted.append(label)
    justified = sum(v for k, v in skips.items() if k != "other")
    pct = round(100 * (designed + justified) / needed) if needed else 100
    design_pct = round(100 * designed / needed) if needed else 100
    skip_txt = ", ".join(f"{k} {v}" for k, v in skips.items() if v) or "none"
    miss = ", ".join(unaccounted) or "none"
    noun = "commits" if getattr(args, "mode", "prs") == "commits" else "PRs"
    flags = []
    if needed and skips["other"] * 10 > needed:
        flags.append("'other' skips are over 10% of design-needed PRs")
    if needed and sum(skips.values()) * 2 > needed:
        flags.append("skips are over half of design-needed PRs")
    if unaccounted:
        flags.append(f"{len(unaccounted)} design-needed PR(s) merged with neither line")
    gate = os.environ.get("EGM_GATE_COMMIT", "local")[:12]
    text = (f"## EGM scoreboard: last {args.days} days (updated {datetime.now(timezone.utc):%Y-%m-%d})\n\n"
            f"| Merged {noun} | Needed design (≥{MIN_CODE_LINES} code lines) | Reviewed design | Skipped | Unaccounted |\n"
            f"|---|---|---|---|---|\n| {len(merged)} | {needed} | {designed} | {sum(skips.values())} | {len(unaccounted)} |\n\n"
            f"Coverage: **{pct}%** (target 80%; reviewed designs plus skips other than 'other'). "
            f"Reviewed designs alone: {design_pct}%. Skips by category: {skip_txt}.\n\n"
            f"Unaccounted {noun}: {miss}\n\n"
            + (f"Merged before the gate started ({gate_start}), not scored: {', '.join(before)}\n\n" if before else "")
            + f"Linked designs (spot-check that each fits its PR):\n"
            + "".join(f"- {x}\n" for x in linked) + ("- none\n" if not linked else "")
            + f"\nAttention: {'; '.join(flags) or 'none'}.\n\nGate script: {gate}\n")
    print(text)
    _summary(text)
    if args.issue_title:  # one issue, found by exact title among open issues carrying the label
        found = next((i for i in api.pages("/issues?state=open&labels=egm-scoreboard", 3)
                      if i["title"] == args.issue_title), None)
        if found:
            api.call(f"/issues/{found['number']}", "PATCH", {"body": text})
        else:
            api.call("/issues", "POST", {"title": args.issue_title, "body": text, "labels": ["egm-scoreboard"]})
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--event", required=True)
    c.add_argument("--files", required=True)
    c.add_argument("--root", default=".")
    r = sub.add_parser("check-range")
    r.add_argument("--base", required=True)
    r.add_argument("--head", required=True)
    r.add_argument("--root", default=".")
    s = sub.add_parser("scoreboard")  # noqa: F841
    s.add_argument("--days", type=int, default=7)
    s.add_argument("--issue-title", default="")
    s.add_argument("--mode", choices=("prs", "commits"), default="prs",
                   help="commits: count direct pushes to the default branch (repos without PRs)")
    s.add_argument("--gate-start", default=os.environ.get("EGM_GATE_START", ""),
                   help="when the gate went live (YYYY-MM-DD or ISO time in UTC); earlier merges are listed but not scored")
    args = ap.parse_args(argv)
    if args.cmd == "check-range":
        return cmd_check_range(args)
    return cmd_check(args) if args.cmd == "check" else cmd_scoreboard(args)


if __name__ == "__main__":
    sys.exit(main())
