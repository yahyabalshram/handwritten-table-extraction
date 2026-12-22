"""Rebuild E/manifest.csv from files on disk: read / pilot_read (page CSV exists), skipped (on the skip list),
prepared (tiles exist), inventoried. Run after every batch - it is the resume point after any interruption.
usage: update_manifest.py <extraction_dir>"""
import sys, os, csv, json
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; C.load(E)
skp = os.path.join(E, 'skipped_pages_need_new_photo.csv')
skip = {(r['pdf'], int(r['page'])) for r in csv.DictReader(open(skp, encoding='utf-8-sig'))} if os.path.exists(skp) else set()
out, cnt = [], Counter()
for r in C.inventory(E):
    if r['template'] == 'SKIP': continue
    pid, pg, t = r['pdf_id'], int(r['page']), r['template']; base = os.path.join(E, 'pages', t, C.key(pid, pg))
    if os.path.exists(base + '.csv'):
        st = 'pilot_read' if 'pilot' in json.load(open(base + '_meta.json'))['meta'].get('phase', '') else 'read'
    elif (r['pdf'], pg) in skip: st = 'skipped'
    elif os.path.exists(os.path.join(E, 'work', C.key(pid, pg), 'layout.json')): st = 'prepared'
    else: st = 'inventoried'
    cnt[st] += 1; out.append([r['pdf'], pg, t, r['written_date_iso'], st])
C.write_csv(os.path.join(E, 'manifest.csv'), ['pdf', 'page', 'template', 'date', 'status'], out)
print(dict(cnt))
