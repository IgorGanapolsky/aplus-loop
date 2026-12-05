# Regression corpus

Every directory here is one failure the checker must keep catching: a
`TRACKER.md` fixture (invented data) plus a `case.json` describing the run:

```json
{"description": "what broke", "args": ["--strict"], "exit": 1, "expect": ["stale_data"]}
```

`args` are passed to `scripts/battery.py` after the tracker path, `exit` is the
expected exit code, and `expect` lists substrings the combined output must
contain. `tests/test_regression_corpus.py` sweeps this directory.

When a real failure slips past the checker, add the record here before fixing
the bug, so the fix is evaluated against the whole corpus. Practice adapted
from LangChain's LangSmith Engine work, where every gap Engine missed becomes
an evaluation case and fixes are checked against the full dataset before
shipping:
<https://www.langchain.com/blog/goal-oriented-agent-improvement-langsmith-engine>
