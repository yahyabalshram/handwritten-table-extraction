"""Tight zooms of single cells for a page (target cell boxed in red, neighbours visible).
usage: zoom.py <extraction_dir> <pid> <page> <out_name> r04c02 r16c04 ...   (rows 1..n, schema data columns 1..n)
-> work/<id>/zoom/<out_name>_N.jpg (12 cells per image)"""
import sys, os, json, re
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import tiles as T

E, pid, pg, name = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
cfg = C.load(E); d = os.path.join(E, 'work', C.key(pid, pg))
lay = json.load(open(os.path.join(d, 'layout.json'))); rect = cv2.imread(os.path.join(d, 'rect_refined.jpg'))
t = C.tpl(cfg, lay['tpl']); rows = lay['rows']
cells = [tuple(map(int, re.match(r'r(\d+)c(\d+)', a).groups())) for a in sys.argv[5:]]


def crop(r, c, scale=2.2):
    label = c; c = T.phys_col(t, c); cols = T.cols_at(lay, r)
    h = rows[r] - rows[r - 1]; w = cols[c + 1] - cols[c]
    y0, y1 = rows[r - 1] - int(0.45 * h), rows[r] + int(0.45 * h)
    x0, x1 = cols[c] - int(0.35 * w), cols[c + 1] + int(0.35 * w) + (90 if c + 1 == len(cols) - 1 else 0)
    im = rect[max(0, y0):y1, max(0, x0):x1].copy()
    cv2.rectangle(im, (cols[c] - max(0, x0), rows[r - 1] - max(0, y0)), (cols[c + 1] - max(0, x0), rows[r] - max(0, y0)), (0, 0, 255), 2)
    im = cv2.resize(im, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    lab = np.full((44, im.shape[1], 3), 255, np.uint8)
    cv2.putText(lab, f'r{r:02d} c{label:02d}', (6, 33), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (200, 0, 0), 3)
    return np.vstack([lab, im])


ims = [crop(r, c) for r, c in cells]
W = max(i.shape[1] for i in ims); H = max(i.shape[0] for i in ims); out = []
for k in range(0, len(ims), 4):
    row = [cv2.copyMakeBorder(i, 0, H - i.shape[0], 0, W - i.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for i in ims[k:k + 4]]
    while len(row) < 4: row.append(np.full((H, W, 3), 255, np.uint8))
    out.append(np.hstack(row))
zd = os.path.join(d, 'zoom'); os.makedirs(zd, exist_ok=True)
for i in range(0, len(out), 3):
    p = os.path.join(zd, f'{name}_{i // 3 + 1}.jpg'); cv2.imwrite(p, np.vstack(out[i:i + 3]), [cv2.IMWRITE_JPEG_QUALITY, 92]); print(p)
