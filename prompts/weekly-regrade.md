# Prompt: weekly full re-grade

Paste into your agent at the weekly review. Replace the bracketed parts.

---

You are re-grading my A+ Loop tracker at [TRACKER.md path] against
[RUBRIC.md / my rubric].

1. Read the latest snapshot and the outcome log. Do not grade from memory
   of last week; grade from evidence you can point to, gathered now.
2. For every active line: state the claim, the freshest source (with its
   date), what it actually proves, and the grade it supports. If no fresh
   evidence exists, say so and keep the grade — never raise a grade on
   activity alone.
3. Apply the revenue caps if I give you a revenue stage. Keep verified
   revenue separate from pipeline, bookings, and scheduled work.
4. Append a NEW dated snapshot table to the tracker. Never edit an old
   snapshot. Then run:
   `python3 scripts/battery.py TRACKER.md --strict` and
   `python3 scripts/battery.py TRACKER.md --diff`
   and paste both outputs back to me.
5. End with exactly one recommendation: the single gap whose improvement
   would most change the outcome next week, and the smallest change that
   would test it. One — not a list.

Stop when the diff is pasted and the one recommendation is stated.
