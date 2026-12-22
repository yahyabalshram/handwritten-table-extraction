"""Assembly from page files + validation flags (code only). Writes into E/:
MASTER_<template>.csv, COMBINED_by_timestamp.csv, to_ask_operator.csv, flags.csv, remarks.csv,
and a crop image per [?] / flagged cell in E/review/cells/.
usage: assemble.py <extraction_dir> [--no-crops]"""
import sys, os, csv, glob
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from crops import crop_cell

E = sys.argv[1]; CROPS = '--no-crops' not in sys.argv; cfg = C.load(E); TPLS = C.template_names(cfg)
BASE = ['template', 'source_pdf', 'pdf_page', 'row_no', 'report_date', 'weekday', 'timestamp']
SHARED = {}
for ta, ca, tb, cb in cfg['shared_tags']: SHARED[(ta, ca)] = (tb, cb); SHARED[(tb, cb)] = (ta, ca)
pid_of = C.source_id_by_name(cfg)

data, cols, by_page, crop_jobs = {}, {}, {}, []
for t in TPLS:
    recs = []
    for fp in sorted(glob.glob(os.path.join(E, 'pages', t, '*_p???.csv'))):
        key = os.path.basename(fp)[:-4]; rows = list(csv.DictReader(open(fp, encoding='utf-8-sig')))
        for r in rows: r['_key'] = key
        by_page[(t, key)] = rows; recs += rows
        if t not in cols: cols[t] = [c for c in rows[0] if c not in BASE + ['time_printed', 'time', '_key']]
    cols.setdefault(t, [s['column'] for s in C.schema(E, t)])
    recs.sort(key=lambda r: (r['timestamp'], r['_key'])); data[t] = recs
    C.write_csv(os.path.join(E, f'MASTER_{t}.csv'), BASE + cols[t], [[r[c] for c in BASE + cols[t]] for r in recs])
    print(f'MASTER_{t}.csv: {len(recs)} rows, {len(cols[t])} data columns')

idx = {t: defaultdict(list) for t in TPLS}
for t in TPLS:
    for r in data[t]: idx[t][r['timestamp']].append(r)
allts = sorted(set().union(*[set(idx[t]) for t in TPLS])); hdr = ['timestamp']; out = []
for t in TPLS: hdr += [f'{t}__source', f'{t}__report_date'] + [f'{t}__{c}' for c in cols[t]]
for ts in allts:
    line = [ts]
    for t in TPLS:
        rs = idx[t].get(ts, [])
        if len(rs) > 1: print('WARNING duplicate timestamp', t, ts)
        r = rs[0] if rs else None
        line += ([f"{r['source_pdf']} p{r['pdf_page']} r{r['row_no']}", r['report_date']] + [r[c] for c in cols[t]]) if r else [''] * (2 + len(cols[t]))
    out.append(line)
C.write_csv(os.path.join(E, 'COMBINED_by_timestamp.csv'), hdr, out); print('COMBINED_by_timestamp.csv:', len(out), 'timestamps')

asks, flags = [], []
cropname = lambda t, key, r, c: os.path.join('review', 'cells', f'{t}_{key}_r{int(r):02d}_c{int(c):02d}.jpg')
for (t, key), rows in by_page.items():
    pid, pg = key.rsplit('_p', 1)[0], int(key.rsplit('_p', 1)[1])
    for x in csv.DictReader(open(os.path.join(E, 'pages', t, key + '_flags.csv'), encoding='utf-8-sig')):
        r = rows[int(x['row_no']) - 1]; crop = cropname(t, key, x['row_no'], x['col_no'])
        crop_jobs.append((pid, pg, int(x['row_no']), int(x['col_no']), crop))
        if x['kind'] == 'Q':
            sug = ''
            if (t, x['column']) in SHARED:
                ot, oc = SHARED[(t, x['column'])]; o = idx[ot].get(r['timestamp'])
                if o and o[0][oc] not in ('', '[?]'): sug = f'{ot}.{oc} = {o[0][oc]}'
            asks.append([t, r['report_date'], r['time'], r['timestamp'], x['column'], r['source_pdf'], r['pdf_page'], r['row_no'], x['reason_or_description'], sug, '', crop])
        else:
            flags.append([t, r['report_date'], r['time'], r['timestamp'], x['column'], r['source_pdf'], r['pdf_page'], r['row_no'], x['value_written'], x['alternative'], x['reason_or_description'], 'reading', crop])
vf = os.path.join(E, 'work', 'validation_flags.csv')
if os.path.exists(vf):
    for x in csv.DictReader(open(vf, encoding='utf-8-sig')):
        t, key = x['template'], C.key(x['pid'], x['pdf_page'])
        if (t, key) not in by_page: continue
        r = by_page[(t, key)][int(x['row_no']) - 1]; crop = cropname(t, key, x['row_no'], x['col_no'])
        crop_jobs.append((x['pid'], int(x['pdf_page']), int(x['row_no']), int(x['col_no']), crop))
        flags.append([t, r['report_date'], r['time'], r['timestamp'], x['column'], r['source_pdf'], r['pdf_page'], r['row_no'], x['value_written'], x['other_sheet_value'], f"{x['check']}: {x['detail']}", 'validation', crop])
asks.sort(key=lambda a: (a[3], a[0], a[4])); flags.sort(key=lambda a: (a[3], a[0], a[4]))
C.write_csv(os.path.join(E, 'to_ask_operator.csv'), ['template', 'report_date', 'time', 'timestamp', 'column', 'source_pdf', 'pdf_page', 'row_no',
            'what_is_visible', 'suggestion_from_other_sheet', 'operator_value', 'crop_image'], asks)
C.write_csv(os.path.join(E, 'flags.csv'), ['template', 'report_date', 'time', 'timestamp', 'column', 'source_pdf', 'pdf_page', 'row_no', 'value_written',
            'alternative_or_other_value', 'reason', 'flag_source', 'crop_image'], flags)
print('to_ask_operator.csv:', len(asks), ' flags.csv:', len(flags))
rem = []
for (t, key) in by_page:
    for x in csv.DictReader(open(os.path.join(E, 'pages', t, key + '_remarks.csv'), encoding='utf-8-sig')):
        rem.append([x['template'], x['report_date'], x['source_pdf'], x['pdf_page'], x['location'], x['text']])
rem.sort(key=lambda a: (a[1], a[0]))
C.write_csv(os.path.join(E, 'remarks.csv'), ['template', 'report_date', 'source_pdf', 'pdf_page', 'location', 'text'], rem); print('remarks.csv:', len(rem))
if CROPS:
    seen = set()
    for pid, pg, r, c, crop in crop_jobs:
        if crop in seen: continue
        seen.add(crop)
        try: crop_cell(E, cfg, pid, pg, r, c, os.path.join(E, crop))
        except Exception as e: print('crop failed', crop, e)
    print('crops:', len(seen))
