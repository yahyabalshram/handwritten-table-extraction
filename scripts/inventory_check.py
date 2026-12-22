"""Phase 0: check the filled inventory and build the date x template coverage matrix.
Fills calendar_weekday, reports missing sheets (except no_operation_dates), duplicates, unknown templates.
Writes E/inventory/coverage_matrix.csv and E/manifest.csv.
usage: inventory_check.py <extraction_dir> [first_date last_date]"""
import sys, os, datetime as dt
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; cfg = C.load(E); T = C.template_names(cfg)
inv = C.inventory(E); problems = []
cov = defaultdict(list)
for r in inv:
    t = r['template'].strip()
    if t == 'SKIP': continue
    if t not in T: problems.append(f'{r["pdf_id"]} p{r["page"]}: template "{t}" not in project.json'); continue
    try: d = dt.date.fromisoformat(r['written_date_iso'].strip())
    except ValueError: problems.append(f'{r["pdf_id"]} p{r["page"]}: bad date "{r["written_date_iso"]}"'); continue
    r['calendar_weekday'] = d.strftime('%A'); cov[(d.isoformat(), t)].append(f'{r["pdf_id"]} p{int(r["page"]):03d}')
C.write_csv(os.path.join(E, 'inventory', 'page_inventory.csv'), list(inv[0].keys()), [list(r.values()) for r in inv])
dates = sorted({d for d, _ in cov})
if len(sys.argv) > 3: d0, d1 = dt.date.fromisoformat(sys.argv[2]), dt.date.fromisoformat(sys.argv[3])
elif dates: d0, d1 = dt.date.fromisoformat(dates[0]), dt.date.fromisoformat(dates[-1])
else: raise SystemExit('no usable inventory rows yet\n' + '\n'.join(problems))
mat, missing, dup = [], [], []
d = d0
while d <= d1:
    k = d.isoformat(); line = [k, d.strftime('%a')]
    for t in T:
        v = cov.get((k, t), [])
        line.append(' + '.join(v) if v else ('NO OPERATION' if k in cfg['no_operation_dates'] else 'MISSING'))
        if not v and k not in cfg['no_operation_dates']: missing.append((k, t))
        if len(v) > 1: dup.append((k, t, v))
    mat.append(line); d += dt.timedelta(days=1)
C.write_csv(os.path.join(E, 'inventory', 'coverage_matrix.csv'), ['date', 'weekday'] + T, mat)
C.write_csv(os.path.join(E, 'manifest.csv'), ['pdf', 'page', 'template', 'date', 'status'],
            [[r['pdf'], r['page'], r['template'], r['written_date_iso'], 'inventoried'] for r in inv if r['template'] != 'SKIP'])
print('pages per template:', {t: sum(1 for r in inv if r['template'] == t) for t in T}, ' skipped:', sum(1 for r in inv if r['template'] == 'SKIP'))
print(f'days {len(mat)}  expected sheets {len(mat) * len(T)}  missing {len(missing)}  duplicates {len(dup)}')
for m in missing: print('  MISSING', *m)
for x in dup: print('  DUPLICATE', *x)
for p_ in problems: print('  PROBLEM', p_)
