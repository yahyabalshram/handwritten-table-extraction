"""Phase 0: write a page_inventory.csv skeleton with one row per rendered page.
Fill in `template` and `written_date_iso` (YYYY-MM-DD, the date WRITTEN on the sheet) by looking at the contact and
header sheets; leave `template` = SKIP for pages not to be used (duplicates, re-takes replaced elsewhere) and say why
in page_notes. Never overwrites an existing inventory unless --force.
usage: inventory_init.py <extraction_dir> [--force]"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; cfg = C.load(E)
p = os.path.join(E, 'inventory', 'page_inventory.csv')
if os.path.exists(p) and '--force' not in sys.argv:
    raise SystemExit(f'{p} exists; use --force to overwrite')
rows = []
for pid, s in cfg['sources'].items():
    for fp in sorted(glob.glob(os.path.join(E, 'renders', pid, 'p*.jpg'))):
        rows.append([s['file'], pid, int(os.path.basename(fp)[1:4]), '', '', '', '', ''])
C.write_csv(p, ['pdf', 'pdf_id', 'page', 'template', 'written_date_iso', 'calendar_weekday', 'written_weekday_check', 'page_notes'], rows)
print(f'{len(rows)} pages listed in {p}; fill template + written_date_iso, then run inventory_check.py')
