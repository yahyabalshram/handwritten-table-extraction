"""Validation in code (values are never changed): coverage, written date/weekday, plausibility per column,
cross-sheet agreement for tags that appear on more than one template.
Writes E/work/validation_flags.csv and E/work/validation_report.txt.
usage: validate.py <extraction_dir>"""
import sys, os, csv, glob, json, re, datetime as dt
from collections import Counter, defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; cfg = C.load(E); TPLS = C.template_names(cfg); N = cfg['rows_per_sheet']
NOOP = set(cfg['no_operation_dates']); SHARED = [tuple(x) for x in cfg['shared_tags']]
WD = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY']
rep, vflags = [], []
say = lambda *a: rep.append(' '.join(str(x) for x in a))


def flag(t, rec, col_no, col, value, check, detail, other=''):
    vflags.append([t, rec['_pid'], rec['pdf_page'], rec['row_no'], col_no, col, value, other, check, detail, rec['report_date'], rec['time']])


def fuzzy_weekday(s):
    s = re.sub(r'[^A-Z]', '', s.upper())
    if not s: return None
    return max(WD, key=lambda w: (sum(a == b for a, b in zip(s, w)) + (3 if s[:2] == w[:2] else 0), -abs(len(s) - len(w))))


def parse_date(s):
    m = re.search(r'(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{2,4})', s)
    if not m: return None
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3)); y = 2000 + y if y < 100 else y
    try: return dt.date(y, mo, d)
    except ValueError: return None


inv = [r for r in C.inventory(E) if r['template'] in TPLS]
data, schema, metas = {}, {}, {}
for t in TPLS:
    schema[t] = C.schema(E, t); recs = []
    for fp in sorted(glob.glob(os.path.join(E, 'pages', t, '*_p???.csv'))):
        key = os.path.basename(fp)[:-4]; pid = key.rsplit('_p', 1)[0]
        rows = list(csv.DictReader(open(fp, encoding='utf-8-sig')))
        for r in rows: r['_pid'] = pid; r['_key'] = key
        metas[(t, key)] = json.load(open(fp[:-4] + '_meta.json'))
        if len(rows) != N: say('ROWCOUNT', t, key, len(rows))
        recs += rows
    data[t] = recs

say('== Coverage')
done = lambda r: os.path.exists(os.path.join(E, 'pages', r['template'], C.key(r['pdf_id'], r['page']) + '.csv'))
say('pages read / inventoried:', dict(Counter(r['template'] for r in inv if done(r))), '/', dict(Counter(r['template'] for r in inv)))
for r in inv:
    if not done(r): say('  NOT READ', r['template'], r['pdf_id'], r['page'], r['written_date_iso'])
days = sorted({r['written_date_iso'] for r in inv})
for t in TPLS:
    ts = Counter(r['timestamp'] for r in data[t])
    exp = {s.strftime('%Y-%m-%d %H:%M') for d in days if d not in NOOP for s in C.timestamps(cfg, d)}
    missing = sorted(exp - set(ts)); extra = sorted(set(ts) - exp)
    say(t, 'rows', len(data[t]), 'duplicates', [k for k, v in ts.items() if v > 1][:10])
    say('  expected timestamps', len(exp), 'missing', len(missing), missing[:6] + (['...'] if len(missing) > 6 else []), 'unexpected', extra[:6])

say('== Written date and weekday')
by_day = defaultdict(list)
for (t, key), m in metas.items():
    rec = next(r for r in data[t] if r['_key'] == key)
    wd_, wday = m['header'].get('written_date', ''), m['header'].get('written_day', '')
    pdate, cal, fw = parse_date(wd_), dt.date.fromisoformat(rec['report_date']), fuzzy_weekday(wday)
    if pdate != cal: say('  DATE MISMATCH', t, key, 'written', wd_, 'parsed', pdate, 'inventory', cal)
    if wday and fw != cal.strftime('%A').upper(): say('  WEEKDAY MISMATCH', t, key, 'written', wday, '->', fw, 'calendar', cal.strftime('%A'))
    if not wday: say('  WEEKDAY NOT WRITTEN', t, key)
    by_day[rec['report_date']].append((t, wd_, wday, pdate, fw))
for d, lst in sorted(by_day.items()):
    if len({x[3] for x in lst}) > 1 or len({x[4] for x in lst}) > 1: say('  SHEETS OF', d, 'DISAGREE:', [(x[0], x[1], x[2]) for x in lst])

say('== Plausibility')
num = re.compile(r'^-?\d+(\.\d+)?$'); fmt = '%Y-%m-%d %H:%M'
for t in TPLS:
    recs = sorted(data[t], key=lambda r: r['timestamp'])
    for ci, s in enumerate(schema[t], 1):
        c = s['column']
        if s['kind'] != 'numeric': continue
        vals = [(r, r[c]) for r in recs if num.match(r[c] or '')]
        if len(vals) < 20: continue
        x = np.array([float(v) for _, v in vals]); med = float(np.median(x)); mad = 1.4826 * float(np.median(np.abs(x - med)))
        decs = [len(v.split('.')[1]) if '.' in v else 0 for _, v in vals]; dmode, dsh = Counter(decs).most_common(1)[0]; dsh /= len(decs)
        ints = [len(v.lstrip('-').split('.')[0]) for _, v in vals]; imode, ish = Counter(ints).most_common(1)[0]; ish /= len(ints)
        unit = 10 ** (-dmode); scale = max(mad, abs(med) * 0.005, 2 * unit)
        lo_hi = None
        if s.get('printed_range'):
            m_ = re.match(r'^\s*(-?[\d.]+)\s*-\s*(-?[\d.]+)\s*$', s['printed_range'])
            if m_: lo_hi = (float(m_.group(1)), float(m_.group(2)))
        tsec = np.array([dt.datetime.strptime(r['timestamp'], fmt).timestamp() for r, _ in vals]); n_out = 0
        for (r, v), xv, dv, iv, tv in zip(vals, x, decs, ints, tsec):
            if lo_hi and not (lo_hi[0] <= xv <= lo_hi[1]): flag(t, r, ci, c, v, 'printed_range', f'outside printed range {s["printed_range"]}')
            win = (np.abs(tsec - tv) <= 48 * 3600) & (tsec != tv)         # local +-2-day window: levels shift between days
            if win.sum() >= 12:
                lmed = float(np.median(x[win])); lscale = max(1.4826 * float(np.median(np.abs(x[win] - lmed))), abs(lmed) * 0.005, 2 * unit)
                if abs(xv - lmed) > 6 * lscale: n_out += 1; flag(t, r, ci, c, v, 'robust_range', f'far from the +-2-day median {lmed:g} (scale {lscale:.3g})')
            if dsh >= 0.8 and dv != dmode: flag(t, r, ci, c, v, 'decimals', f'{dv} decimals; column usually {dmode}')
            if ish >= 0.8 and iv != imode: flag(t, r, ci, c, v, 'digits', f'{iv} digits before the point; column usually {imode} (missing decimal point?)')
        by_ts = {r['timestamp']: (r, float(r[c])) for r, _ in vals}; diffs = []
        for ts_, (r, xv) in by_ts.items():
            prev = (dt.datetime.strptime(ts_, fmt) - dt.timedelta(hours=1)).strftime(fmt)
            if prev in by_ts: diffs.append((r, xv - by_ts[prev][1], by_ts[prev][1]))
        if diffs:
            dd = np.array([d_ for _, d_, _ in diffs]); dmad = 1.4826 * float(np.median(np.abs(dd - np.median(dd))))
            thr = max(10 * dmad, 5 * unit, 6 * scale)
            for r, d_, pv in diffs:
                if abs(d_) > thr: flag(t, r, ci, c, r[c], 'jump', f'change {d_:+g} from previous hour ({pv:g}); usual hourly change ~{dmad:.3g}')
        say(f'  {t}.{c}: n={len(x)} median={med:g} decimals={dmode}({dsh:.0%}) outliers={n_out}')

say('== Cross-sheet (same timestamp)')
for ta, ca, tb, cb in SHARED:
    A = {r['timestamp']: r for r in data.get(ta, [])}; B = {r['timestamp']: r for r in data.get(tb, [])}; both = nd = 0
    ci_a = [s['column'] for s in schema[ta]].index(ca) + 1; ci_b = [s['column'] for s in schema[tb]].index(cb) + 1
    for k in sorted(set(A) & set(B)):
        va, vb = A[k][ca], B[k][cb]
        if num.match(va or '') and num.match(vb or ''):
            both += 1
            if float(va) != float(vb):
                nd += 1
                flag(ta, A[k], ci_a, ca, va, 'cross_sheet', f'{tb}.{cb} = {vb}', other=vb)
                flag(tb, B[k], ci_b, cb, vb, 'cross_sheet', f'{ta}.{ca} = {va}', other=va)
    say(f'  {ta}.{ca} vs {tb}.{cb}: both present {both}, disagree {nd}')

C.write_csv(os.path.join(E, 'work', 'validation_flags.csv'),
            ['template', 'pid', 'pdf_page', 'row_no', 'col_no', 'column', 'value_written', 'other_sheet_value', 'check', 'detail', 'report_date', 'time'], vflags)
say('== validation flags:', len(vflags), dict(Counter(v[8] for v in vflags)))
open(os.path.join(E, 'work', 'validation_report.txt'), 'w', encoding='utf-8').write('\n'.join(rep))
print('\n'.join(rep))
