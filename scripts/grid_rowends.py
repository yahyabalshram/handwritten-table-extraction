"""Alternative table-corner detection for pages where grid.py grabbed the page edge / binder as a table border.
Left/right borders = robust line fits through the END POINTS of the long printed row lines (they stop exactly at the
table border); top/bottom = topmost/bottommost of those lines. Writes quad_override.json; then run grid.py again.
usage: grid_rowends.py <extraction_dir> <pid> <page> [rot]"""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import grid as G

E, pid, pg = sys.argv[1], sys.argv[2], int(sys.argv[3]); cfg = C.load(E)
rot = int(sys.argv[4]) if len(sys.argv) > 4 else C.rotation(cfg, pid, pg)
img = G.load(E, pid, pg, rot); H, W = img.shape[:2]
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
_, vl0 = G.thin_lines(gray, 99999, H // 30)
slopes = [G.fit(x, y, False)[0] for x, y in G.long_components(vl0, 1, 0.25)]
ang = float(np.degrees(np.arctan(np.median(slopes)))) if slopes else 0.0
R = cv2.getRotationMatrix2D((W / 2, H / 2), -ang, 1.0)
img2 = cv2.warpAffine(img, R, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
hl, _ = G.thin_lines(cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY), W // 40, 99999)
segs = []
for xs, ys in G.long_components(hl, 0, 0.30):
    a, b = np.polyfit(xs, ys, 1)
    x0, x1 = np.percentile(xs, 0.5), np.percentile(xs, 99.5)
    segs.append((float(np.median(ys)), x0, a * x0 + b, x1, a * x1 + b, a, b))
if len(segs) < 4: raise SystemExit('FAIL: too few long row lines; measure corners by hand with corners.py')
segs.sort()
lens = np.array([s[3] - s[1] for s in segs]); med = np.median(lens)
fam = [s for s, l in zip(segs, lens) if abs(l - med) < 0.12 * med]   # the row-line family; drops page edges etc.


def robust_vfit(pts):
    pts = np.array(pts)
    for _ in range(3):
        a, b = np.polyfit(pts[:, 1], pts[:, 0], 1)
        res = np.abs(pts[:, 0] - (a * pts[:, 1] + b))
        keep = res < max(25, 2.5 * np.median(res))
        if keep.all(): break
        pts = pts[keep]
    return a, b


Lv = robust_vfit([(s[1], s[2]) for s in fam]); Rv = robust_vfit([(s[3], s[4]) for s in fam])
Th, Bh = (fam[0][5], fam[0][6]), (fam[-1][5], fam[-1][6])
q = np.float32([G.intersect(Th, Lv), G.intersect(Th, Rv), G.intersect(Bh, Rv), G.intersect(Bh, Lv)])
q0 = np.hstack([q, np.ones((4, 1), np.float32)]) @ cv2.invertAffineTransform(R).T
d = os.path.join(E, 'work', C.key(pid, pg)); os.makedirs(d, exist_ok=True)
json.dump({'source_width': W, 'quad': q0.tolist(), 'note': f'row-line end-point fit ({len(fam)} lines, skew {ang:.2f} deg)'},
          open(os.path.join(d, 'quad_override.json'), 'w'))
print(f'{pid} p{pg:03d}: {len(fam)}/{len(segs)} row lines used, quad {np.round(q0).astype(int).tolist()}')
