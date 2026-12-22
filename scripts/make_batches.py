"""Plan reading batches: <= N pages (default 5) of the SAME template, in date order, skipping pages already read and
pages on the skip list. -> E/work/batches.csv
usage: make_batches.py <extraction_dir> [pages_per_batch=5]"""
import sys, os, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; size = int(sys.argv[2]) if len(sys.argv) > 2 else 5; cfg = C.load(E)
skp = os.path.join(E, 'skipped_pages_need_new_photo.csv')
skip = {(r['pdf'], int(r['page'])) for r in csv.DictReader(open(skp, encoding='utf-8-sig'))} if os.path.exists(skp) else set()
inv = C.inventory(E); out = []
for t in C.template_names(cfg):
    todo = [r for r in inv if r['template'] == t and (r['pdf'], int(r['page'])) not in skip
            and not os.path.exists(os.path.join(E, 'pages', t, C.key(r['pdf_id'], r['page']) + '.csv'))]
    todo.sort(key=lambda r: (r['written_date_iso'], r['pdf_id'], int(r['page'])))
    for k in range(0, len(todo), size):
        b = todo[k:k + size]
        out.append([t, f'{t[:3]}{k // size + 1:02d}', ' '.join(f"{r['pdf_id']}:{int(r['page'])}" for r in b), b[0]['written_date_iso'], b[-1]['written_date_iso'], len(b)])
C.write_csv(os.path.join(E, 'work', 'batches.csv'), ['template', 'batch', 'pages', 'first_date', 'last_date', 'n'], out)
for o in out: print(*o)
