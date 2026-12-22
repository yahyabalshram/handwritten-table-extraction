"""Final-report numbers per template: pages, filled cells, [?] cells (total and by column), reading flags.
usage: stats.py <extraction_dir>"""
import sys, os, csv, glob
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; cfg = C.load(E)
for t in C.template_names(cfg):
    sch = [s['column'] for s in C.schema(E, t)]; cells = q = pages = fl = 0; byc = Counter()
    for fp in glob.glob(os.path.join(E, 'pages', t, '*_p???.csv')):
        pages += 1
        for r in csv.DictReader(open(fp, encoding='utf-8-sig')):
            for c in sch:
                if r[c] != '': cells += 1
                if r[c] == '[?]': q += 1; byc[c] += 1
        fl += sum(1 for x in csv.DictReader(open(fp[:-4] + '_flags.csv', encoding='utf-8-sig')) if x['kind'] == 'FLAG')
    print(f'{t}: pages {pages}, non-empty cells {cells}, [?] {q} ({100 * q / max(cells, 1):.1f}%), reading flags {fl}')
    if byc: print('   [?] by column:', ', '.join(f'{k} {v}' for k, v in byc.most_common()))
