"""Write answers for [?] cells back into the data.
Fill the `operator_value` column of E/to_ask_operator.csv (leave rows empty if still unknown), save it as CSV, run:
    python -I apply_operator_answers.py <extraction_dir>
Each answered cell replaces its [?] in the raw transcription and is recorded as FLAG "value from operator";
pages are rebuilt, validation re-run and all output files reassembled (answered rows leave to_ask_operator.csv)."""
import sys, os, csv, re, subprocess
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; S = os.path.dirname(os.path.abspath(__file__)); cfg = C.load(E); pid_of = C.source_id_by_name(cfg)
answers = defaultdict(list)
for r in csv.DictReader(open(os.path.join(E, 'to_ask_operator.csv'), encoding='utf-8-sig')):
    v = r['operator_value'].strip()
    if v: answers[(r['template'], pid_of[r['source_pdf']], int(r['pdf_page']))].append((int(r['row_no']), r['column'], v))
n = 0
for (t, pid, pg), lst in answers.items():
    cols = [s['column'] for s in C.schema(E, t)]
    p = os.path.join(E, 'raw', t, C.key(pid, pg) + '.txt'); lines = open(p, encoding='utf-8-sig').read().splitlines()
    for row, col, v in lst:
        c = cols.index(col) + 1
        for i, ln in enumerate(lines):
            if ln.startswith(f'r{row:02d}|'):
                parts = ln.split('|'); parts[c] = v; lines[i] = '|'.join(parts)
        lines = [l for l in lines if not re.match(rf'^Q r{row:02d} c{c:02d}\|', l)]
        lines.append(f'FLAG r{row:02d} c{c:02d}||value from operator (was [?])'); n += 1
    open(p, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    o = subprocess.run([sys.executable, '-I', os.path.join(S, 'build_page.py'), E, t, pid, str(pg)], capture_output=True, text=True)
    print(o.stdout.strip() or o.stderr.strip()[-300:])
print('applied', n, 'answers; re-validating and reassembling')
subprocess.run([sys.executable, '-I', os.path.join(S, 'validate.py'), E], capture_output=True)
subprocess.run([sys.executable, '-I', os.path.join(S, 'assemble.py'), E])
