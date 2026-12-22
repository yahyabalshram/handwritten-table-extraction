# handwritten-table-extraction

An agent skill (Claude Code / Claude Agent Skills format) that turns **photos or scans of handwritten tables** -
hourly plant log sheets, shift logs, operator records, schedules, inspection and checklist forms with a printed
grid - into **clean, validated, Excel-ready CSV files**.

It was developed on a real digitisation job: ~250 phone photos of hand-filled hourly log sheets in 3 different form
templates, about 60,000 handwritten cells, photographed at angles, on curved paper, with shadows, overwriting,
correction fluid, ditto marks and several operators' handwriting.

## What makes it different
- **No guessing.** A cell that cannot be read with confidence becomes `[?]` and goes to a list for the person who
  wrote the sheet (`to_ask_operator.csv`, with a crop image of each cell). Plausible-looking guesses are never
  filled in.
- **The model reads, code does the rest.** The handwriting is read by the AI model from zoomed tiles of each page;
  Python scripts render, straighten, tile, enforce the schema, validate and assemble. No OCR engine.
- **Traceable.** Every value carries its source file, page and row; flagged and `[?]` cells come with crop images.
- **Validated in code.** Coverage (every page, every hour, no duplicates), written date vs weekday, robust
  plausibility per column (jumps, outliers, wrong number of digits - catches missing decimal points), and agreement
  between sheets that record the same quantity. Values are never changed; issues go to `flags.csv`.
- **Resumable.** Each page is saved the moment it is read; long runs survive interruptions and usage limits.
- **Human-in-the-loop checkpoints.** Inventory -> schema approval -> pilot pages checked against the paper ->
  bulk run -> validation -> final report.

## Install
Copy this folder into your skills directory, e.g. `~/.claude/skills/handwritten-table-extraction/`
(or a project's `.claude/skills/`). Python 3.10+ and:
```
pip install pypdfium2 opencv-python numpy pillow
```

## Use
Ask the agent something like: *"Turn the handwritten log sheets in this folder into CSV files - never guess,
mark unreadable cells [?]."* The skill (`SKILL.md`) guides it through the phases. You will be asked to approve the
column schema and to check the pilot pages against the paper.

Outputs (in the project's extraction folder):

| file | content |
|---|---|
| `MASTER_<template>.csv` | one row per reading: source, page, row, report date, true timestamp, all columns |
| `COMBINED_by_timestamp.csv` | all templates side by side per timestamp |
| `to_ask_operator.csv` | one row per `[?]` cell, sorted by time, with what is visible, a suggestion from another sheet if one exists, and a crop image; fill `operator_value` and run `apply_operator_answers.py` to write the answers back |
| `flags.csv` | every other flagged value (reading notes + validation checks) |
| `remarks.csv` | handwriting outside the grid |
| `work/validation_report.txt` | coverage, dates, plausibility and cross-sheet results |

## Contents
- `SKILL.md` - the workflow, rules and lessons learned (what the agent follows)
- `references/READING_GUIDE.md` - per-page procedure and transcription file format
- `references/project_config.md` - `project.json` reference and template calibration
- `examples/two-template-log/` - a made-up example project (schemas, status dictionary, a finished transcription)
- `scripts/` - the Python tools

## Limits
- Designed for forms with a **printed ruled grid** and one row per time slot / item. Free-form notes are only
  captured as remarks.
- Photos that cut off part of the table or are taken at a very steep angle should be re-photographed; the skill
  lists them instead of guessing.
- Reading is done by the model, so cost scales with the number of cells (roughly 5-20k tokens per 20 x 24 sheet).

## License
MIT - see `LICENSE`.
