# project.json reference

One file per project, in the extraction folder `E`. Start from `examples/two-template-log/project.json`.

```json
{
  "rows_per_sheet": 24,
  "day_start_hour": 7,
  "sources": {
    "s1": {"file": "photos_week1.pdf", "rotate": 0},
    "s2": {"file": "retake_page.jpg", "rotate": 90}
  },
  "rotate_pages": {"s1:31": 180},
  "templates": {
    "PROCESS_LOG": {
      "table_size": [4400, 2600],
      "header_px": 520,
      "column_bounds": [223, 375, 595, "..."],
      "tile_groups": [[1, 7], [8, 13], [14, 19]],
      "time_labels": ["7:00 AM", "8:00 AM", "..."],
      "data_col_to_grid_col": {},
      "status": {
        "dictionary": "schema/status_dictionary_PROCESS_LOG.csv",
        "aliases": {"ST2": "STEP2"},
        "rules": [["(R[A-Z]{1,2}D[YX]|READ[YX])", "READY"], ["S[TP]?(\\d{1,2})", "STEP\\1"]]
      }
    }
  },
  "shared_tags": [["PROCESS_LOG", "steam_pressure_bar", "BOILER_LOG", "steam_pressure_bar"]],
  "no_operation_dates": ["2026-08-23", "2026-08-24"]
}
```

| key | meaning |
|---|---|
| `rows_per_sheet` | printed data rows per sheet (24 for an hourly day sheet) |
| `day_start_hour` | hour of the first printed row; later rows add one hour each and roll over midnight to the next day |
| `sources` | short id -> file name (relative to the folder given to `render.py`) and the rotation (clockwise degrees) that makes its pages upright. A PDF is one photo per page; JPG/PNG = one page |
| `rotate_pages` | per-page rotation override, key `"<id>:<page>"` |
| `templates` | one entry per form type; the name must match `schema/schema_<NAME>.csv` |
| `table_size` | size (px) the straightened table is warped to; keep the aspect ratio of the printed table (width x height of the ruled grid incl. header rows) |
| `header_px` | how many px above the first data row to include in tiles (the printed column headers) |
| `column_bounds` | x positions of all printed vertical rules from the left border of the Time column to the right border of the table, measured once with `calibrate_columns.py` on a clean page |
| `tile_groups` | which grid columns go into each reading tile (1-based grid columns, Time excluded); 5-7 columns per tile keeps digits large |
| `time_labels` | optional: the time text as printed per row (for the output column `time_printed`) |
| `data_col_to_grid_col` | when the grid has columns that are not transcribed (signatures, verify-by), map schema data column -> grid column, e.g. `{"6": 8}` |
| `status` | normalisation for schema columns of kind `text/status`: dictionary CSV (column `code`), exact aliases, then regex rules (full match on the upper-cased text without spaces, replacement must give a dictionary code). Non-matching text is kept and flagged |
| `shared_tags` | the same physical quantity recorded on two templates; compared per timestamp in validation and used as suggestions in `to_ask_operator.csv` |
| `no_operation_dates` | days without sheets on purpose (shutdowns); not reported as missing |

## Schema CSV (`schema/schema_<TEMPLATE>.csv`)
Columns: `col_no, column, section, equipment, tag, unit, printed_range, kind, notes`.
`column` = unique snake_case name (two printed columns with the same tag must get different names).
`kind` = `numeric` | `text/status` | `circled choice` | `pre-printed` | `text`.
`printed_range` like `55-69` enables the printed-range check. `notes` is read by every reader: put the usual number
of decimals, columns that are usually empty, negative values, etc. there.

## Calibrating a new template
1. Choose a clean, flat, straight photo of the template and add it to the inventory.
2. `grid.py E <pid> <page> <TEMPLATE>` - checks that all data rows are found (`rows n+1 ok=True`).
3. `calibrate_columns.py E <pid> <page>` - prints the rule positions and draws them on `calibration.jpg`.
   Keep exactly one position per printed vertical rule of the data grid (number of grid columns + 1, Time included);
   drop extra lines found inside header cells; adjust `min_strength` if a faint rule is missed.
4. Put the list into `column_bounds`, then `tiles.py` on that page and look at `dbg_layout.jpg` and the tiles.
