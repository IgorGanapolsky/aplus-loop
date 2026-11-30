# Fictional agent rules (gate example)

## Data pre-merge gate

Before merging a change to `data.json`, run `python3 -c "import json; json.load(open('data.json'))"`.
Do not merge if it fails.
