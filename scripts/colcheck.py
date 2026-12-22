"""Visual alignment check for every prepared page: the top-left (Time + first columns, top rows) and bottom-right
(last columns, last rows) of the straightened table with the computed column lines in red. 6 pages per sheet.
A page is good when the red lines sit on the printed rules in BOTH crops. Wrong pages: re-straighten
(grid_rowends.py / corners.py) or skip them (new photo needed).
usage: colcheck.py <extraction_dir>  -> work/colcheck_NN.jpg"""
import sys, os, json, glob
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import tiles as T

E = sys.argv[1]; C.load(E)
keys = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(E, 'work', '*_p???', 'layout.json')))
tiles = []
for k in keys:
    lay = json.load(open(os.path.join(E, 'work', k, 'layout.json'))); im = cv2.imread(os.path.join(E, 'work', k, 'rect_refined.jpg'))
    r = lay['rows']; n = len(r) - 1; ct, cb = T.cols_at(lay, 1), T.cols_at(lay, n)
    a = im[max(0, r[0] - 260):r[3], 0:min(im.shape[1], ct[3] + 200)].copy()
    for x in ct[:4]: cv2.line(a, (x, 0), (x, a.shape[0]), (0, 0, 255), 6)
    x0 = max(0, cb[-4] - 100); b = im[r[n - 3]:r[n] + 10, x0:].copy()
    for x in cb[-4:]: cv2.line(b, (x - x0, 0), (x - x0, b.shape[0]), (0, 0, 255), 6)
    a = cv2.resize(a, (600, int(a.shape[0] * 600 / a.shape[1]))); b = cv2.resize(b, (600, int(b.shape[0] * 600 / b.shape[1])))
    x = np.vstack([a, np.zeros((6, 600, 3), np.uint8), b])
    x = cv2.copyMakeBorder(x, 34, 4, 3, 3, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    cv2.putText(x, f'{k} {lay["tpl"]}', (4, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 200), 2)
    tiles.append(x)
if not tiles: raise SystemExit('no prepared pages')
H = max(t.shape[0] for t in tiles)
tiles = [cv2.copyMakeBorder(t, 0, H - t.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for t in tiles]
for i in range(0, len(tiles), 6):
    g = tiles[i:i + 6]
    while len(g) % 3: g.append(np.full_like(tiles[0], 255))
    cv2.imwrite(os.path.join(E, 'work', f'colcheck_{i // 6 + 1:02d}.jpg'), np.vstack([np.hstack(g[j:j + 3]) for j in range(0, len(g), 3)]), [cv2.IMWRITE_JPEG_QUALITY, 82])
print(len(keys), 'pages ->', (len(tiles) + 5) // 6, 'check sheets in', os.path.join(E, 'work'))
