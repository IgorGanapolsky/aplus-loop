#!/usr/bin/env python3
"""Install a complete local A+ Loop bundle. Python 3.8+, stdlib only.

Preserve existing project records and instructions. Reject conflicting bundle
files before writing; identical installed files are kept without rewriting.
No network requests, model calls, or background work.
"""

import argparse
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = [("scripts/battery.py", "tools/aplus-loop/battery.py"),
          ("scripts/capture_check.py", "tools/aplus-loop/capture_check.py"),
          ("scripts/collect.py", "tools/aplus-loop/collect.py"),
          ("scripts/claim_gate.py", "tools/aplus-loop/claim_gate.py"),
          ("scripts/followup.py", "tools/aplus-loop/followup.py"),
          ("scripts/scorecard.py", "tools/aplus-loop/scorecard.py"),
          ("prompts/weekly-revenue-cycle.md", "tools/aplus-loop/WEEKLY_REVENUE_CYCLE.md"),
          ("scripts/funnel.py", "tools/aplus-loop/funnel.py"),
          ("docs/MONEY_LOOP.md", "tools/aplus-loop/MONEY_LOOP.md"),
          ("starters/outreach.md", "tools/aplus-loop/OUTREACH_STARTER.md"),
          ("TRACKER.template.md", "tools/aplus-loop/TRACKER.template.md"),
          ("RUBRIC.md", "tools/aplus-loop/RUBRIC.md"),
          ("docs/CYCLE_RECORD.md", "tools/aplus-loop/CYCLE_RECORD.md"),
          ("docs/CHECK_RECEIPTS.md", "tools/aplus-loop/CHECK_RECEIPTS.md"),
          ("docs/VERIFIED_FACTS.md", "tools/aplus-loop/VERIFIED_FACTS.md"),
          ("docs/EVIDENCE.md", "tools/aplus-loop/EVIDENCE.md"),
          ("docs/CLAIM_GATE.md", "tools/aplus-loop/CLAIM_GATE.md"),
          ("docs/FOLLOWUPS.md", "tools/aplus-loop/FOLLOWUPS.md"),
          ("docs/REVENUE_LOOP.md", "tools/aplus-loop/REVENUE_LOOP.md"),
          ("docs/GATES.md", "tools/aplus-loop/GATES.md"),
          ("docs/INSTALLED.md", "tools/aplus-loop/GETTING_STARTED.md"),
          ("example/DEMO.md", "tools/aplus-loop/DEMO.md"),
          ("LICENSE", "tools/aplus-loop/LICENSE")]
INTEGRATIONS = {"claude": ("install/skill.md.tmpl", ".claude/skills/aplus-loop/SKILL.md"),
                "cursor": ("install/rule.mdc.tmpl", ".cursor/rules/aplus-loop.mdc")}


def installation_plan(agent):
    mapping = list(BUNDLE)
    selected = tuple(INTEGRATIONS) if agent == "both" else (() if agent == "none" else (agent,))
    mapping.extend(INTEGRATIONS[name] for name in selected)
    plan = []
    for source, destination in mapping:
        content = (ROOT / source).read_bytes()
        if source in ("TRACKER.template.md", "docs/CYCLE_RECORD.md", "docs/INSTALLED.md", "docs/CHECK_RECEIPTS.md",
                      "docs/VERIFIED_FACTS.md", "docs/EVIDENCE.md", "starters/outreach.md", "docs/FOLLOWUPS.md", "docs/REVENUE_LOOP.md",
                      "prompts/weekly-revenue-cycle.md", "docs/MONEY_LOOP.md"):
            text = content.decode("utf-8").replace("python3 scripts/battery.py", "python3 tools/aplus-loop/battery.py")
            text = text.replace("(docs/CYCLE_RECORD.md)", "(CYCLE_RECORD.md)")
            if source == "docs/INSTALLED.md":
                text = text.replace("(../RUBRIC.md)", "(RUBRIC.md)")
                text = text.replace("(../TRACKER.template.md)", "(TRACKER.template.md)")
            if source == "docs/CHECK_RECEIPTS.md":
                text = text.replace("scripts/capture_check.py", "tools/aplus-loop/capture_check.py")
                text = text.replace("--artifact scripts/battery.py", "--artifact tools/aplus-loop/battery.py")
                text = text.replace("example/DEMO.md", "tools/aplus-loop/DEMO.md")
            if source == "starters/outreach.md":
                text = text.replace("scripts/collect.py", "tools/aplus-loop/collect.py")
                text = text.replace("scripts/followup.py", "tools/aplus-loop/followup.py")
                text = text.replace("](../docs/FOLLOWUPS.md)", "](FOLLOWUPS.md)")
            if source in ("docs/REVENUE_LOOP.md", "prompts/weekly-revenue-cycle.md"):
                for name in ("scorecard.py", "followup.py", "collect.py"):
                    text = text.replace("scripts/" + name, "tools/aplus-loop/" + name)
                    text = text.replace("`" + name, "`tools/aplus-loop/" + name)
                text = text.replace("](../prompts/weekly-revenue-cycle.md)", "](WEEKLY_REVENUE_CYCLE.md)")
                text = text.replace("](../example/revenue-week/leads.csv)",
                                    "](https://github.com/IgorGanapolsky/aplus-loop/tree/main/example/revenue-week)")
            if source == "docs/FOLLOWUPS.md":
                text = text.replace("scripts/followup.py", "tools/aplus-loop/followup.py")
                text = text.replace("](../example/followups/README.md)",
                                    "](https://github.com/IgorGanapolsky/aplus-loop/tree/main/example/followups)")
            if source == "docs/MONEY_LOOP.md":
                for name in ("collect.py", "funnel.py"):
                    text = text.replace("scripts/" + name, "tools/aplus-loop/" + name)
                text = text.replace("See `example/funnel/`",
                                    "See https://github.com/IgorGanapolsky/aplus-loop/tree/main/example/funnel")
            if source == "docs/EVIDENCE.md":
                text = text.replace("scripts/collect.py", "tools/aplus-loop/collect.py")
                text = text.replace("scripts/battery.py", "tools/aplus-loop/battery.py")
                text = text.replace("](../starters/aplus-collect.yml)",
                                    "](https://github.com/IgorGanapolsky/aplus-loop/blob/main/starters/aplus-collect.yml)")
            content = text.encode("utf-8")
        plan.append((destination, content))
    tracker = (ROOT / "TRACKER.template.md").read_text(encoding="utf-8")
    tracker = tracker.replace("[RUBRIC.md](RUBRIC.md)", "[RUBRIC.md](tools/aplus-loop/RUBRIC.md)")
    tracker = tracker.replace("(docs/CYCLE_RECORD.md)", "(tools/aplus-loop/CYCLE_RECORD.md)")
    tracker = tracker.replace("python3 scripts/battery.py", "python3 tools/aplus-loop/battery.py")
    plan.append(("TRACKER.md", tracker.encode("utf-8")))
    return plan


def preflight(root, plan):
    pending, kept, conflicts = [], [], []
    for relative, content in plan:
        destination = root / relative
        current = destination
        unsafe = False
        while current != root:
            if current.is_symlink():
                conflicts.append(relative + ": symlink in destination path")
                unsafe = True
                break
            if current != destination and current.exists() and not current.is_dir():
                conflicts.append(relative + ": parent is not a directory")
                unsafe = True
                break
            current = current.parent
        if unsafe:
            continue
        if destination.exists():
            if not destination.is_file():
                conflicts.append(relative + ": destination is not a file")
            elif relative == "TRACKER.md" or destination.read_bytes() == content:
                kept.append(relative)
            else:
                conflicts.append(relative + ": existing content differs; compare before updating")
        else:
            pending.append((relative, content))
    if conflicts:
        raise ValueError("installation stopped before writing:\n  " + "\n  ".join(conflicts))
    return pending, kept


def write_plan(root, pending):
    created_files, created_dirs = [], []
    try:
        for relative, content in pending:
            destination = root / relative
            missing = []
            parent = destination.parent
            while parent != root and not parent.exists():
                missing.append(parent)
                parent = parent.parent
            for directory in reversed(missing):
                directory.mkdir()
                created_dirs.append(directory)
            with destination.open("xb") as stream:
                created_files.append(destination)
                stream.write(content)
    except OSError:
        for path in reversed(created_files):
            path.unlink()
        for path in reversed(created_dirs):
            path.rmdir()
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=Path("."), help="project directory (default: current directory)")
    parser.add_argument("--agent", choices=("claude", "cursor", "both", "none"), default="claude",
                        help="which integration to install (default: claude)")
    args = parser.parse_args(argv)
    try:
        target = args.target.expanduser().resolve()
        if target.exists() and not target.is_dir():
            raise ValueError("target must be a directory")
        plan = installation_plan(args.agent)
        pending, kept = preflight(target, plan)
        target.mkdir(parents=True, exist_ok=True)
        write_plan(target, pending)
    except (OSError, ValueError) as error:
        print("error: {}".format(error), file=sys.stderr)
        return 1
    for path, _ in pending:
        print("wrote:  {}".format(target / path))
    for path in kept:
        print("kept existing (not overwritten): {}".format(target / path))
    print("next:   from the target project, run: python3 tools/aplus-loop/battery.py tools/aplus-loop/DEMO.md --strict")
    print("then:   fill in TRACKER.md and run: python3 tools/aplus-loop/battery.py TRACKER.md --check-cycle")
    print("guide:  tools/aplus-loop/GETTING_STARTED.md has the steps and a fictional one-row example")
    print("Local files copied. No agent or background work was started.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
