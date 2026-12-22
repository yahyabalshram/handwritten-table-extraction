"""Calibrate a template's column boundaries once, on a clean reference page (after grid.py has straightened it).
Prints the x positions of the printed vertical rules in the straightened image and draws them on
work/<id>/calibration.jpg. Check the drawing: you need exactly (number of grid columns + 1) rules, from the left
border of the Time column to the right border of the table. Copy that list into project.json ->
templates.<T>.column_bounds (remove extra lines inside merged header cells if any were found).
usage: calibrate_columns.py <extraction_dir> <pid> <page> [min_strength=0.25]"""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import tiles as T

E, pid, pg = sys.argv[1], sys.argv[2], int(sys.argv[3]); thr = float(sys.argv[4]) if len(sys.argv) > 4 else 0.25
cfg = C.load(E); d = os.path.join(E, 'work', C.key(pid, pg))
j = json.load(open(os.path.join(d, 'grid.json'))); t = C.tpl(cfg, j['tpl'])
rect = cv2.imread(os.path.join(d, 'rect.jpg'))
p = T.vprofile(rect, j['rows'], t['table_size'][1])
pk = [x for x in range(1, len(p) - 1) if p[x] > thr and p[x] >= p[x - 1] and p[x] > p[x + 1]]
m = []
for x in pk:
    if m and x - m[-1] < 40:
        if p[x] > p[m[-1]]: m[-1] = x
    else: m.append(x)
ov = rect.copy()
for i, x in enumerate(m):
    cv2.line(ov, (x, 0), (x, ov.shape[0]), (0, 0, 255), 4)
    cv2.putText(ov, str(i), (x + 6, j['rows'][0] - 20), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 255), 4)
cv2.imwrite(os.path.join(d, 'calibration.jpg'), cv2.resize(ov, (ov.shape[1] // 3, ov.shape[0] // 3)))
print(f'{len(m)} printed vertical rules (template {j["tpl"]}):')
print(json.dumps(m))
print('strengths:', [round(float(p[x]), 2) for x in m])
print('drawing:', os.path.join(d, 'calibration.jpg'))
