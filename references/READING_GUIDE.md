# Reading guide for one page (give this to every reader / subagent)

You transcribe a handwritten table from a photo. Accuracy and completeness matter far more than speed.
**Never guess** - every `[?]` will be answered later by the person who wrote the sheet.

Paths (absolute; `E` = the project's extraction folder, `S` = this skill's `scripts` folder):
- Page folder: `E/work/<pid>_p<NNN>/` with `tiles/` (reading tiles), `tiles/overview.jpg`, `tiles/below_grid.jpg`,
  `rect_refined.jpg`, `layout.json`.
- Schema (column order and kinds): `E/schema/schema_<TEMPLATE>.csv` - read its `notes` column.
- Your output: `E/raw/<TEMPLATE>/<pid>_p<NNN>.txt`.
- Converter: `python -I "S/build_page.py" "E" <TEMPLATE> <pid> <page>`.
- Zoom helpers: `python -I "S/zoom.py" "E" <pid> <page> <name> r04c02 r16c04 ...` (single cells) and
  `python -I "S/band.py" "E" <pid> <page> <row0> <row1> <col0> <col1> [scale]` (a block; good for dense columns).
  Rows are 1..n, columns are the schema's data columns 1..n (the Time column is not a data column).
- Study one finished example transcription before you start (the coordinator gives you its path).

Use only Python/the shell to run these scripts and your image viewer (Read tool) to look at images. No OCR.
Write only your own pages' raw files, converter outputs and zoom images.

## Per page
1. Note the start time.
2. Read `tiles/overview.jpg` once: written date and weekday, which rows are filled, strike-throughs, correction
   fluid, remarks written across or below the grid. If the date is not visible in the overview, look at the page photo
   `E/renders/<pid>_preview/p<NNN>.jpg`.
3. Read every tile (`g*_rows..._cols...jpg`). The left margin shows r01.. and the printed time column; use them to
   keep rows aligned. Each tile repeats the printed headers. Tiles overlap neighbouring columns (pages shear):
   use the printed column lines and headers to decide which column a value belongs to.
   Read **every cell independently**; never copy from another row, page or sheet; never complete a pattern.
4. List every cell where you hesitate (two readings possible, overwritten, faint, decimal point unclear, digits
   running into a border). Look at them again at tighter zoom. The **last column** often has writing that runs past
   the right border - make a wider crop if a tile cuts digits off.
5. Decide per cell:
   - clear -> exactly as written, decimals included. Never round or "fix" an implausible value (FLAG it).
   - one reading clearly more likely -> write it + `FLAG` with the alternative.
   - unreadable or two readings about equally likely -> `[?]` + `Q` with what is visible and the candidates.
   - writer-specific look-alikes (4/9, 1/7, 3/8, 5/6): compare with clear examples of both digits by the same writer
     on the same page; if they look alike, it is `[?]`. Never resolve by plausibility, neighbours or a blanket rule.
   - empty -> empty; rows blank on paper stay blank.
   - struck through / overwritten -> final intended value + FLAG; unclear -> `[?]`.
   - ditto marks -> implied value + FLAG "ditto". Correction fluid with nothing legible -> empty + FLAG.
   - signatures/initials: never transcribed; FLAG a value crossed by a signature stroke.
   - status/text: as written (the converter normalises known codes and keeps your text); no readable code -> `[?]`.
   - circled choice: the circled word; nothing circled -> empty + `FLAG ...||unmarked`.
   - pre-printed values: as printed on every row; FLAG handwriting over them.
6. Write the raw file and run the converter until it prints `OK`. Put the elapsed seconds into META.

**Rows:** handwriting sometimes sits across the printed row lines. Values are written one per row in sequence:
count them from the first row and check the count matches the filled rows. If you cannot tell which row a value
belongs to, do not shift values to make it fit - report the page.

## Raw file format (`|`-separated; exactly one line per printed row; values in schema column order)
```
# comment lines start with #
HEADER written_date=<date exactly as written> ; written_day=<weekday exactly as written>
META phase=<pilot|bulk> ; seconds=<n> ; images=<number of images viewed>
r01|v1|v2|...|vN
...
r24|...
FLAG r05 c03|<alternative or empty>|<reason>
Q r05 c03|<what is visible; candidates -> a or b>
REMARK|<location, e.g. across rows 10-12 / below grid>|<text exactly as written>
```
`cNN` = schema data column (1-based). Every `[?]` needs exactly one `Q` line; a `Q` line must point at a `[?]`.

## Fast mode (only when the coordinator says so)
Overview + tiles only, no extra zooms; a cell not clearly readable from the tile -> `[?]` + short Q; FLAG only
overwriting, missing decimal points, ditto, unknown codes, unmarked choices. If a page's tiles look wrong (Time
column missing, columns shifted, values cut off): skip it, write nothing, report `SKIPPED <pid>_p<NNN>: <reason>`.

## Report back
One line per batch: `<TEMPLATE> <pages>: n/n OK, cells N, [?] N, flags N, remarks N, problems/SKIPPED: ...`.
