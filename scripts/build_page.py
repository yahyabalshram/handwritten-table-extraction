"""Convert one raw transcription file into the page CSV + flags/questions/remarks files, enforcing the schema.
raw file: E/raw/<TEMPLATE>/<pid>_p###.txt (format: references/READING_GUIDE.md)
  HEADER written_date=<as written> ; written_day=<as written>
  META phase=<pilot|bulk> ; seconds=<n> ; images=<n>
  r01|v1|v2|...            one line per printed row, values in schema column order
  FLAG r05 c03|alt|reason  value kept, alternative reading noted
  Q r05 c03|description    the cell must contain [?]
  REMARK|location|text     handwriting outside the grid
Status columns (schema kind 'text/status') are normalised with templates.<T>.status in project.json; the text as
written is kept in <column>_as_written.
usage: build_page.py <extraction_dir> <TEMPLATE> <pid> <page>"""
import sys, os, csv, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E, TPL, pid, pg = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
cfg = C.load(E); t = C.tpl(cfg, TPL); N = cfg['rows_per_sheet']
schema = C.schema(E, TPL); cols = [s['column'] for s in schema]; kinds = {s['column']: s['kind'] for s in schema}
inv = {(r['pdf_id'], int(r['page'])): r for r in C.inventory(E)}
if (pid, pg) not in inv: raise SystemExit(f'{pid} p{pg} is not in the inventory')
mi = inv[(pid, pg)]
if mi['template'] != TPL: raise SystemExit(f'inventory says {pid} p{pg} is {mi["template"]}, not {TPL}')
report_date = mi['written_date_iso']; stamps = C.timestamps(cfg, report_date)
printed = t['time_labels'] if len(t['time_labels']) == N else [s.strftime('%H:%M') for s in stamps]

raw = open(os.path.join(E, 'raw', TPL, f'{C.key(pid, pg)}.txt'), encoding='utf-8-sig').read().splitlines()
grid, flags, qs, remarks, hdr, meta, errs = {}, [], [], [], {}, {}, []
for ln in raw:
    ln = ln.rstrip()
    if not ln or ln.startswith('#'): continue
    if ln.startswith('HEADER') or ln.startswith('META'):
        dst = hdr if ln.startswith('HEADER') else meta
        for kv in ln.split(None, 1)[1].split(';') if ' ' in ln else []:
            k, _, v = kv.strip().partition('='); dst[k.strip()] = v.strip()
    elif re.match(r'^r\d\d\|', ln):
        parts = ln.split('|'); r = int(parts[0][1:]); vals = [p.strip() for p in parts[1:]]
        if len(vals) != len(cols): errs.append(f'row {r}: {len(vals)} values, expected {len(cols)}')
        if r in grid: errs.append(f'row {r} twice')
        grid[r] = vals
    elif ln.startswith('FLAG') or ln.startswith('Q '):
        m = re.match(r'^(FLAG|Q) r(\d\d) c(\d\d)\|(.*)$', ln)
        if not m: errs.append(f'bad line: {ln}'); continue
        r, c, rest = int(m.group(2)), int(m.group(3)), [x.strip() for x in m.group(4).split('|')]
        if not 1 <= c <= len(cols): errs.append(f'bad column in: {ln}'); continue
        (flags if m.group(1) == 'FLAG' else qs).append((r, c, rest))
    elif ln.startswith('REMARK|'):
        _, loc, txt = ln.split('|', 2); remarks.append((loc.strip(), txt.strip()))
    else:
        errs.append(f'unrecognised line: {ln}')
if sorted(grid) != list(range(1, N + 1)): errs.append(f'rows present: {sorted(grid)} (need exactly 1..{N})')
num = re.compile(r'^-?\d+(\.\d+)?$')
for r, vals in grid.items():
    for c, v in enumerate(vals[:len(cols)], 1):
        if v in ('', '[?]'): continue
        if kinds[cols[c - 1]] == 'numeric' and not num.match(v): errs.append(f'r{r:02d} c{c:02d} ({cols[c - 1]}): non-numeric "{v}"')
for r, c, _ in qs:
    if grid.get(r, [None] * 999)[c - 1] != '[?]': errs.append(f'Q r{r:02d} c{c:02d} but the cell is not [?]')
for r, vals in grid.items():
    for c, v in enumerate(vals, 1):
        if v == '[?]' and not any(q[0] == r and q[1] == c for q in qs): errs.append(f'r{r:02d} c{c:02d} is [?] without a Q line')
if errs:
    print('ERRORS'); [print(' ', e) for e in errs]; sys.exit(1)

# status columns: normalise to the dictionary, keep the text as written
status_cols = [c for c in cols if kinds[c] == 'text/status']; cols_out = cols
if status_cols and t['status']:
    st = t['status']
    dic = {r['code'] for r in csv.DictReader(open(os.path.join(E, st['dictionary']), encoding='utf-8-sig'))}
    aliases = {k.upper(): v for k, v in st.get('aliases', {}).items()}

    def norm(v):
        if v in ('', '[?]'): return v, None
        s = re.sub(r'\s+', '', v.upper())
        if s in dic: return s, None
        if s in aliases: return aliases[s], None
        for pat, rep in st.get('rules', []):
            if re.fullmatch(pat, s):
                code = re.sub(pat, rep, s)
                if code in dic: return code, None
        return v, f'status "{v}" is not a code in the dictionary'
    for r, vals in grid.items():
        extra = []
        for c in status_cols:
            i = cols.index(c); v = vals[i]; n, problem = norm(v)
            extra.append(v); vals[i] = n
            if problem: flags.append((r, i + 1, ['', problem]))
        vals.extend(extra)
    cols_out = cols + [c + '_as_written' for c in status_cols]

src = C.source_name(cfg, pid); weekday = stamps[0].strftime('%A')
out = os.path.join(E, 'pages', TPL); os.makedirs(out, exist_ok=True); base = os.path.join(out, C.key(pid, pg))
with open(base + '.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f)
    w.writerow(['template', 'source_pdf', 'pdf_page', 'row_no', 'report_date', 'weekday', 'time_printed', 'time', 'timestamp'] + cols_out)
    for r in range(1, N + 1):
        s = stamps[r - 1]
        w.writerow([TPL, src, pg, r, report_date, weekday, printed[r - 1], s.strftime('%H:%M'), s.strftime('%Y-%m-%d %H:%M')] + grid[r])
with open(base + '_flags.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['kind', 'row_no', 'col_no', 'column', 'value_written', 'alternative', 'reason_or_description'])
    for r, c, rest in flags: w.writerow(['FLAG', r, c, cols[c - 1], grid[r][c - 1], rest[0] if rest else '', rest[1] if len(rest) > 1 else ''])
    for r, c, rest in qs: w.writerow(['Q', r, c, cols[c - 1], '[?]', '', rest[0] if rest else ''])
with open(base + '_remarks.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['template', 'report_date', 'source_pdf', 'pdf_page', 'location', 'text'])
    for loc, txt in remarks: w.writerow([TPL, report_date, src, pg, loc, txt])
json.dump({'header': hdr, 'meta': meta}, open(base + '_meta.json', 'w'))
n = len(cols)
filled = sum(1 for v in grid.values() for x in v[:n] if x != ''); nq = sum(1 for v in grid.values() for x in v[:n] if x == '[?]')
print(f'OK {TPL} {pid} p{pg:03d}: {N} rows, {filled} non-empty cells, {nq} [?], {len(flags)} flags, {len(remarks)} remarks')
