# Hold back "done" until there is a receipt

`claim_gate.py` is a Claude Code **Stop hook**. When the agent is about to end
its turn, the hook reads the final message. If it claims a result (done, fixed,
shipped, deployed, live, merged, passing, verified) the message must also:

- cite a receipt under `.aplus/evidence/` that exists, completed, and passed:
  a `capture_check.py` receipt with command exit 0, finished within the last
  24 hours; **or**
- quote an `auto:metric=value@id` token from `collect.py` whose record is in the
  evidence log, matches the value, was fetched (not relayed), and is under 24
  hours old; **or**
- label the claim `REPORTED`, `EXPECTED` or `UNKNOWN` (upper case), so the
  reader knows it was not checked.

Otherwise Claude Code receives `{"decision": "block", "reason": ...}` and keeps
working: it runs the check and cites the receipt, or relabels the claim. The
hook blocks once per stop (it steps aside when `stop_hook_active` is set), runs
nothing, fetches nothing and sends nothing. Unreadable input is allowed through.

## Turn it on

After `scripts/install.py`, add this to `.claude/settings.json` in your project
(merge it with any hooks you already have):

```json
{
  "hooks": {
    "Stop": [
      {"hooks": [{"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR\"/tools/aplus-loop/claim_gate.py"}]}
    ]
  }
}
```

The installer does not edit settings files; turning the hook on is your choice.

| Setting | Default | Meaning |
| --- | --- | --- |
| `APLUS_EVIDENCE_DIR` | `.aplus/evidence` | Folder a cited receipt must be in |
| `APLUS_EVIDENCE_LOG` | `.aplus/evidence/metrics.jsonl` | collect.py log that `auto:` tokens are checked against |
| `APLUS_RECEIPT_MAX_AGE_HOURS` | `24` | Older receipts are refused; `0` turns the age check off |

## Limits

- It matches words, not meaning. "The live site" with no claim can trigger it;
  the agent then cites a receipt or adds a label, which costs one extra step.
- A cited passing receipt proves that a check passed, not that it was the right
  check for the claim. Read which command the receipt ran.
- It checks the final message only, not claims made earlier in the turn or in
  files the agent wrote.
