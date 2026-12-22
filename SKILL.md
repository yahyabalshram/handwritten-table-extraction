---
name: handwritten-table-extraction
description: Turn photos or scans of handwritten, hand-filled tables - hourly plant log sheets, shift logs, operator records, schedules, inspection and checklist forms with a printed grid - into clean, validated, Excel-ready CSV files. Unreadable cells are marked [?] and listed for the person who wrote them instead of being guessed; every value can be traced back to its page, row and a crop image. Use when someone has many pages of handwritten tabular records (PDFs of phone photos, scans, JPGs) and wants them digitised accurately, validated, and assembled into one dataset.
---

# Handwritten table extraction

Digitise hand-filled forms that have a printed grid (one row per time slot or item, one column per reading) into
analysis-ready CSV. Built from a real project that read ~250 photographed hourly log sheets (3 different form
templates, ~60,000 handwritten cells). Accuracy and completeness matter far more than speed.

The core idea: **you (the model) read the handwriting; code does everything else** - rendering, straightening,
cutting each page into zoomed tiles, enforcing the schema, validation, and assembly. No OCR engine is used on the
handwriting. Every page is an independent unit saved to disk the moment it is read, so the job resumes exactly where
it stopped after any interruption (usage limits, crashes, new sessions).

## Non-negotiable transcription rules
- **Never guess.** Genuinely unreadable, or two readings about equally likely (1/7, 2/7, 3/8, 3/9, 4/9, 5/6, 0/6,
  1/4, a possibly missing decimal point) -> write exactly `[?]` and a `Q` line describing what is visible and the
  candidates. If one reading is clearly more likely, write it and add a `FLAG` with the alternative.
- Read **every cell independently**. Never copy from the row above/below, another page or another sheet, never
  complete a pattern - even when a column repeats the same number for hours.
- Transcribe exactly what is written, decimals included. Never round or "fix" an implausible value: keep it and flag it.
- Empty cell -> empty. Struck through / overwritten -> final intended value + FLAG (unclear -> `[?]`).
  Ditto marks -> implied value + FLAG "ditto". Signatures and initials are never transcribed.
- Text/status columns: copy as written (a dictionary can normalise them later, keeping the original text).
  Circled choices: the circled word; none circled -> empty + FLAG "unmarked". Pre-printed values: as printed;
  FLAG handwriting over them.
- Exactly one row per printed row; never pad, merge or drop rows. Rows after midnight belong to the next calendar day
  (the scripts compute the true timestamp from the report date and the row number).
- **Writer-specific look-alikes:** before resolving a 4/9 (or 1/7, 3/8, 5/6) by shape, compare it with clear
  examples of BOTH digits by the same writer on the same page. If that writer draws them alike, it is `[?]` with all
  candidates - never resolve by plausibility, by neighbouring rows, or by a blanket rule such as "closed loop = 9".

## Setup (once per machine)
Python 3.10+ with: `pip install pypdfium2 opencv-python numpy pillow` (ask the user before installing anything).
All scripts are in `scripts/` of this skill; run them as `python -I "<skill>/scripts/<script>.py" "<E>" ...` where
`E` is the project's extraction folder. Never modify, move or merge the original PDFs/photos.

## Project layout (E = extraction folder, created by you)
```
E/project.json                 sources, templates, cross-checks          (references/project_config.md)
E/schema/schema_<T>.csv        one column schema per template            (examples/ shows the format)
E/inventory/page_inventory.csv one row per page: source, page, template, written date
E/renders/  E/work/<pid>_p###/ rendered pages; straightened page, tiles, zooms
E/raw/<T>/<pid>_p###.txt       YOUR transcription per page               (references/READING_GUIDE.md)
E/pages/<T>/<pid>_p###.csv     converted page (+ _flags, _remarks, _meta)
E/manifest.csv                 status of every page - the resume point
```
Final outputs in E: `MASTER_<T>.csv` (one row per reading), `COMBINED_by_timestamp.csv`, `to_ask_operator.csv`
(one row per `[?]` with a crop image), `flags.csv`, `remarks.csv`, `work/validation_report.txt`, `review/cells/*.jpg`.

## Workflow - stop for the user's approval where marked
**Phase 0 - Inventory (read-only).**
1. Write `E/project.json` with the sources (start from `examples/two-template-log/project.json`).
2. `render.py E <source_folder>` then `contact_sheets.py E`. Look at the contact sheets: which templates exist
   (identify by printed title and column headers, not by document numbers), rotated pages, blank or partly filled
   pages. Set `rotate` per source / `rotate_pages` per page in project.json and re-run contact_sheets.
3. `inventory_init.py E`, then fill `template` and `written_date_iso` for every page from the header sheets
   (use `SKIP` + a note for duplicates / pages not to use). Then `inventory_check.py E` -> coverage matrix,
   missing sheets, duplicates. Ask the user about gaps (often a real shutdown -> `no_operation_dates`).
4. Report: templates and page counts, coverage, duplicates, problem pages.

**Phase 1 - Schema** per template: unique column names (two printed columns may share a tag - make them unique),
unit, printed target range, kind (`numeric`, `text/status`, `circled choice`, `pre-printed`, `text`), notes.
List tags that appear on more than one template (`shared_tags`) for cross-checking. **STOP for approval.**

**Calibrate each template once:** pick a clean page, `grid.py E <pid> <page> <T>`, then
`calibrate_columns.py E <pid> <page>`; check `calibration.jpg`, put the rule positions (number of grid columns + 1,
Time column included) into `templates.<T>.column_bounds`, choose `tile_groups` (5-7 columns per tile).

**Phase 2 - Pilot**, 3 pages per template (neatest, messiest, one with overwriting / odd marks):
`prepare_all.py E`, `colcheck.py E` (look at every check sheet - see "Alignment" below), read the pages yourself
following `references/READING_GUIDE.md`, then `pilot_review.py E` -> `E/pilot/pilot_review.html` (page image beside
its transcription). Report [?] and flags per page, the distinct values of every text/status column (ask the user what
the codes mean - e.g. a photo of the control-system screen makes a perfect status dictionary), and time/effort per
page. **STOP: the user checks against the paper and approves each template separately.** If too many cells come out
`[?]` or wrong, change the method (tiling, zoom) for that template instead of scaling a weak one.

**Phase 3 - Bulk.** `make_batches.py E` (<= 5 pages, same template). Reading can be delegated to subagents: at
most 3 at once, same model, each writes only its own pages' files and replies with one line. Give each agent the
absolute path of E, the guide, one finished example page, the schema and its page list. After every batch:
check the pages exist on disk (`update_manifest.py E`), skim the agent's notes, and fix problems centrally (see
"Lessons"). Give the user a short progress line every ~20 pages.

**Phase 4 - Validate (code).** `validate.py E`: coverage (every page, every timestamp, no duplicates), written
date vs weekday vs calendar, plausibility per column (printed range, robust +-2-day range, hour-to-hour jumps,
unusual decimals or digit counts - catches missing decimal points), cross-sheet agreement for shared tags. Values
are never changed; everything goes to flags. Optionally re-look at flagged values at tighter zoom (`zoom.py`).

**Phase 5 - Assemble.** `assemble.py E`, `stats.py E`. Final report: pages processed vs total and per template,
cells read, [?] (total / template / column), flags by reason, missing or skipped sheets, the files created, and how
to fill in the [?] cells: the user types the operator's answers into `to_ask_operator.csv -> operator_value` and runs
`apply_operator_answers.py E`, which writes them back (flagged "value from operator") and rebuilds everything.

## Alignment (the main technical risk)
Photos of forms are taken at angles, on curved paper, sometimes cutting off an edge. `grid.py` finds the table from
its printed rules and straightens it; `tiles.py` registers the calibrated column pattern and refines the borders.
It can still lock onto the page edge or binder instead of the table. **Always look at the `colcheck.py` sheets**:
the red lines must sit on the printed rules both top-left (Time + first columns) and bottom-right (last columns).
For a wrong page, in order: `grid_rowends.py E <pid> <page>` then `grid.py` + `tiles.py` again; if still wrong,
measure the four corners by hand with `corners.py` (zoom with rulers, then `--set`). If a photo really cannot be
aligned (Time column cut off, table cropped, very steep angle), **do not work around it**: put it in
`E/skipped_pages_need_new_photo.csv` and ask the user for a clearer photo; add the new photo as another source later.

## Lessons from the original project
- Tiles must overlap neighbouring columns generously and the last column group must run to the image edge:
  handwriting runs past the right border, and pages shear so lower rows shift sideways.
- Readers sometimes "resolve" a recurring look-alike with a blanket rule across a whole page. Spot-check reports
  that mention patterns (e.g. "wrote 9 and flagged 4 everywhere") and convert genuine 50/50 cells to `[?]`.
- One writer's odd glyph for a status code (e.g. a ligature) can be verified once on the photo and then added as an
  alias in `templates.<T>.status.aliases`; the converter keeps the text as written next to the normalised code.
- Dates: sheets can have a blank, overwritten or impossible written date, or a weekday that does not match. Place
  the sheet by its position and companions, keep what is written, and report the conflict - never silently fix.
- Usage limits will interrupt long runs. Because pages are saved one by one, resume by checking the disk
  (`update_manifest.py`) and continuing each batch from its first unsaved page.
- If tokens are tight, a "fast mode" (tiles only, no extra zooms, unclear -> `[?]` immediately, bad photos skipped)
  is ~2-4x cheaper; expect slightly more `[?]`. Say so in the final report.
- Typical cost per page (one 20-column x 24-row sheet): ~15-20k tokens careful, ~5-10k fast.

## Files in this skill
- `references/READING_GUIDE.md` - the exact per-page procedure and raw-file format (give it to every reader).
- `references/project_config.md` - every key of project.json, how to calibrate a template, status normalisation.
- `examples/two-template-log/` - a made-up two-template project: project.json, schemas, status dictionary and a
  finished example transcription.
- `scripts/` - render, contact_sheets, inventory_init, inventory_check, grid, grid_rowends, corners,
  calibrate_columns, tiles, prepare_all, colcheck, zoom, band, crops, build_page, update_manifest, make_batches,
  pilot_review, validate, assemble, stats, apply_operator_answers (each has a usage line at the top).
