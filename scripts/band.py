"""Higher-zoom band of a straightened page: rows r0..r1, data columns c0..c1, with the Time column kept.
Useful for dense columns (long numbers) and traced-over areas.
usage: band.py <extraction_dir> <pid> <page> <r0> <r1> <c0> <c1> [scale=1.6]  -> work/<id>/zoom/band_...jpg"""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import tiles as T

E, pid, pg = sys.argv[1], sys.argv[2], int(sys.argv[3])
r0, r1, c0, c1 = map(int, sys.argv[4:8]); scale = float(sys.argv[8]) if len(sys.argv) > 8 else 1.6
cfg = C.load(E); d = os.path.join(E, 'work', C.key(pid, pg))
lay = json.load(open(os.path.join(d, 'layout.json'))); rect = cv2.imread(os.path.join(d, 'rect_refined.jpg'))
t = C.tpl(cfg, lay['tpl']); rows = lay['rows']
ca, cb = T.cols_at(lay, r0), T.cols_at(lay, r1)
pc0, pc1 = T.phys_col(t, c0), T.phys_col(t, c1)
xa = min(ca[pc0], cb[pc0]) - 40; xb = max(ca[pc1 + 1], cb[pc1 + 1]) + (90 if pc1 + 1 == len(ca) - 1 else 40)
ya, yb = rows[r0 - 1] - 10, rows[r1] + 10
tcol = rect[ya:yb, max(0, min(ca[0], cb[0]) - 30):max(ca[1], cb[1]) + 10]
g = rect[ya:yb, max(0, xa):min(rect.shape[1], xb)]
im = cv2.resize(np.hstack([tcol, np.full((tcol.shape[0], 6, 3), (0, 0, 200), np.uint8), g]), None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
lab = np.full((im.shape[0], 90, 3), 255, np.uint8)
for r in range(r0, r1 + 1):
    yc = int(((rows[r - 1] + rows[r]) / 2 - ya) * scale)
    cv2.putText(lab, f'r{r:02d}', (4, yc + 12), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (200, 0, 0), 3)
out = os.path.join(d, 'zoom', f'band_r{r0:02d}-{r1:02d}_c{c0:02d}-{c1:02d}.jpg'); os.makedirs(os.path.dirname(out), exist_ok=True)
cv2.imwrite(out, np.hstack([lab, im]), [cv2.IMWRITE_JPEG_QUALITY, 92]); print(out)
