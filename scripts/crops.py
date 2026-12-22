"""Cell crop with the cell boxed in red, edges snapped to the printed rules of that row (used for review images).
crop_cell(E, cfg, pid, page, row, schema_data_column, out_path)"""
import os, sys, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import tiles as T, grid as G


def crop_cell(E, cfg, pid, pg, r, c, out):
    d = os.path.join(E, 'work', C.key(pid, pg))
    lay = json.load(open(os.path.join(d, 'layout.json'))); rect = cv2.imread(os.path.join(d, 'rect_refined.jpg'))
    c = T.phys_col(C.tpl(cfg, lay['tpl']), c)
    rows, cols = lay['rows'], T.cols_at(lay, r)
    h = rows[r] - rows[r - 1]; x0, x1 = cols[c], cols[c + 1]
    band = cv2.cvtColor(rect[rows[r - 1] + 4:rows[r] - 4], cv2.COLOR_BGR2GRAY)
    _, vl = G.thin_lines(band, 99999, int(0.7 * band.shape[0]))
    prof = (cv2.dilate(vl, np.ones((1, 5), np.uint8)) > 0).mean(0)

    def near(x):
        lo, hi = max(0, x - 110), min(len(prof), x + 111)
        cand = [k for k in range(lo, hi) if prof[k] > 0.8]
        return min(cand, key=lambda k: abs(k - x)) if cand else x
    nx0, nx1 = near(x0), near(x1)
    if 0.6 * (x1 - x0) < nx1 - nx0 < 1.4 * (x1 - x0): x0, x1 = nx0, nx1
    extra = 90 if c + 1 == len(cols) - 1 else 0
    y0, y1 = max(0, rows[r - 1] - int(0.5 * h)), rows[r] + int(0.5 * h)
    xa, xb = max(0, x0 - int(0.4 * (x1 - x0))), min(rect.shape[1], x1 + int(0.4 * (x1 - x0)) + extra)
    im = rect[y0:y1, xa:xb].copy()
    cv2.rectangle(im, (x0 - xa, rows[r - 1] - y0), (x1 - xa + extra, rows[r] - y0), (0, 0, 255), 2)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cv2.imwrite(out, cv2.resize(im, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC), [cv2.IMWRITE_JPEG_QUALITY, 90])
