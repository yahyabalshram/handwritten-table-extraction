"""Pilot review page: each transcribed page image next to its transcription ([?] red, flagged yellow, hover for the
note), plus crops of every [?] / flagged cell, distinct values of text/status columns and effort per page.
usage: pilot_review.py <extraction_dir>   -> E/pilot/pilot_review.html (open in a browser), pilot_*.csv"""
import sys, os, csv, json, glob, html
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from crops import crop_cell

E = sys.argv[1]; cfg = C.load(E)
P = os.path.join(E, 'pilot'); IMG = os.path.join(P, 'img'); os.makedirs(IMG, exist_ok=True)
pages, distinct, effort = [], {}, []
for t in C.template_names(cfg):
    schema = C.schema(E, t); data_cols = [s['column'] for s in schema]
    textcols = [s['column'] for s in schema if s['kind'] != 'numeric']
    for fp in sorted(glob.glob(os.path.join(E, 'pages', t, '*_p???.csv'))):
        base = fp[:-4]; key = os.path.basename(base); pid, pg = key.rsplit('_p', 1); pg = int(pg)
        rows = list(csv.DictReader(open(fp, encoding='utf-8-sig')))
        fl = list(csv.DictReader(open(base + '_flags.csv', encoding='utf-8-sig'))); meta = json.load(open(base + '_meta.json'))
        for f in fl:
            f['crop'] = os.path.join('review', 'cells', f'{t}_{key}_r{int(f["row_no"]):02d}_c{int(f["col_no"]):02d}.jpg')
            crop_cell(E, cfg, pid, pg, int(f['row_no']), int(f['col_no']), os.path.join(E, f['crop']))
        for c in textcols:
            for r in rows:
                if r[c]: distinct.setdefault((t, c), {}).setdefault(r[c], 0); distinct[(t, c)][r[c]] += 1
        rect = cv2.imread(os.path.join(E, 'work', key, 'rect_refined.jpg')); s = 2200 / rect.shape[1]
        cv2.imwrite(os.path.join(IMG, f'{t}_{key}.jpg'), cv2.resize(rect, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
        cells = sum(1 for r in rows for c in data_cols if r[c] != ''); nq = sum(1 for r in rows for c in data_cols if r[c] == '[?]')
        effort.append([t, rows[0]['source_pdf'], pg, rows[0]['report_date'], cells, nq, sum(1 for f in fl if f['kind'] == 'FLAG'),
                       meta['meta'].get('seconds', ''), meta['meta'].get('images', '')])
        pages.append((t, key, rows, fl, data_cols, meta))
C.write_csv(os.path.join(P, 'pilot_effort.csv'), ['template', 'source_pdf', 'pdf_page', 'report_date', 'non_empty_cells', 'q_cells', 'flagged_cells', 'reading_seconds', 'images_viewed'], effort)
C.write_csv(os.path.join(P, 'pilot_distinct_values.csv'), ['template', 'column', 'value_as_written', 'count'],
            [[t, c, v, n] for (t, c), vals in sorted(distinct.items()) for v, n in sorted(vals.items(), key=lambda x: -x[1])])
css = """body{margin:0;font:13px system-ui,sans-serif;background:#f6f6f4;color:#222}h1{font-size:18px;margin:12px 16px}
h2{font-size:15px;margin:0;padding:8px 12px;background:#20303f;color:#fff;position:sticky;top:0;z-index:2}
.pg{display:flex;gap:10px;padding:10px;border-bottom:3px solid #20303f;align-items:flex-start}
.im{flex:1 1 55%;position:sticky;top:40px;max-height:92vh;overflow:auto;border:1px solid #bbb;background:#fff}
.im img{width:100%;cursor:zoom-in}.im img.z{width:220%;cursor:zoom-out}.tb{flex:1 1 45%;overflow:auto;max-height:92vh}
table{border-collapse:collapse;background:#fff}td,th{border:1px solid #ccc;padding:2px 5px;text-align:right;white-space:nowrap}
th{background:#e8ecef;font-size:11px;position:sticky;top:0;writing-mode:vertical-rl;transform:rotate(180deg);text-align:left;height:120px}
td.q{background:#e5484d;color:#fff;font-weight:600}td.f{background:#ffe08a}.fl{font-size:12px;margin-top:8px}.fl td{text-align:left;white-space:normal}.fl img{height:70px}"""
out = ['<!doctype html><html><head><meta charset="utf-8"><title>Pilot review</title><style>', css, '</style></head><body>',
       f'<h1>Pilot review: {len(pages)} pages</h1><p style="margin:0 16px 10px">Red = [?] ask the operator; yellow = flagged (value kept). Click an image to zoom; hover a flagged cell for the note.</p>']
for t, key, rows, fl, data_cols, meta in pages:
    fmap = {(int(x['row_no']), int(x['col_no'])): x for x in fl}
    out.append(f'<h2>{t} - {html.escape(rows[0]["source_pdf"])} page {int(key.rsplit("_p", 1)[1])} - {rows[0]["report_date"]} '
               f'(written: {html.escape(meta["header"].get("written_date", ""))} {html.escape(meta["header"].get("written_day", ""))})</h2>')
    out.append(f'<div class="pg"><div class="im"><img src="img/{t}_{key}.jpg" onclick="this.classList.toggle(\'z\')"></div><div class="tb"><table>')
    out.append('<tr><th>row</th><th>time</th>' + ''.join(f'<th>{c}</th>' for c in data_cols) + '</tr>')
    for r in rows:
        tds = []
        for ci, c in enumerate(data_cols, 1):
            v = r[c]; x = fmap.get((int(r['row_no']), ci)); cls = 'q' if v == '[?]' else ('f' if x else '')
            tip = f' title="{html.escape((x["alternative"] + " | " if x["alternative"] else "") + x["reason_or_description"])}"' if x else ''
            tds.append(f'<td class="{cls}"{tip}>{html.escape(v)}</td>')
        out.append(f'<tr><td>{r["row_no"]}</td><td>{r["time"]}</td>' + ''.join(tds) + '</tr>')
    out.append('</table><table class="fl"><tr><td><b>kind</b></td><td><b>cell</b></td><td><b>written</b></td><td><b>alt</b></td><td><b>note</b></td><td><b>crop</b></td></tr>')
    for x in sorted(fl, key=lambda x: (x['kind'] != 'Q', int(x['row_no']))):
        out.append(f'<tr><td>{x["kind"]}</td><td>{rows[int(x["row_no"]) - 1]["time"]} {x["column"]}</td><td>{html.escape(x["value_written"])}</td>'
                   f'<td>{html.escape(x["alternative"])}</td><td>{html.escape(x["reason_or_description"])}</td><td><img src="../{x["crop"].replace(os.sep, "/")}"></td></tr>')
    out.append('</table></div></div>')
out.append('</body></html>')
open(os.path.join(P, 'pilot_review.html'), 'w', encoding='utf-8').write('\n'.join(out))
for e_ in effort: print(*e_, sep=' | ')
