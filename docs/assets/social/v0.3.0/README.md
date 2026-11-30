# A+ Loop v0.3.0 launch carousel

Three 1080 × 1920 JPEG cards for a short introduction to one improvement cycle.
Publish the cards in filename order. The content describes the published
v0.3.0 release and makes no adoption, revenue, or measured-improvement claim.

| Card | Purpose | Accessible description |
| --- | --- | --- |
| `01-what-ran.jpg` | Introduce the problem | AI said “done.” What ran? Keep the baseline, check and result together: the condition before a change, your real command, and what you observed. |
| `02-one-cycle.jpg` | Explain the first cycle | Capture the baseline, fix one bottleneck, run the same check again, and retain both receipts. Keep failed, blocked and unknown results too. |
| `03-try-one-task.jpg` | Invite a trial | A+ Loop includes Markdown records, local Python check receipts, and an optional CI starter. The recorder captures a command’s run; the reader must still judge whether the check supports the outcome. |

## Suggested caption

> I maintain A+ Loop v0.3.0: a Markdown record for one improvement cycle, a local Python check recorder, and an optional CI starter. Keep the baseline, actual check, and result together. Try it on one real task: https://github.com/IgorGanapolsky/aplus-loop

## Claim sources

- [Published release](https://github.com/IgorGanapolsky/aplus-loop/releases/tag/v0.3.0)
- [Cycle-record contract at v0.3.0](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/docs/CYCLE_RECORD.md)
- [Check-recorder behavior and limits at v0.3.0](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/docs/CHECK_RECEIPTS.md)
- [Optional CI starter at v0.3.0](https://github.com/IgorGanapolsky/aplus-loop/blob/v0.3.0/starters/aplus-check.yml)

## Editable source

`render.py` contains all text and styling. It draws the cards locally with
Pillow and DejaVu Sans fonts, with no external requests. Pillow is an optional
artwork-generation dependency; A+ Loop itself does not require it. Run
`python render.py`, or supply `--font-dir` for another DejaVu font directory.
The JPEGs use quality 92. The artwork is an explanatory graphic, not a
screenshot of a completed user cycle. It contains no private tracker data.

The card content remains inside generous margins for vertical-feed controls.
For another network, preview the image crop and caption before publishing.
Scheduling or uploading these assets is not evidence that a post went live;
retain the provider's publication receipt separately.
