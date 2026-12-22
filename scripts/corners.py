"""Manual fallback when automatic straightening fails: zoom on 4 estimated table corners with pixel rulers.
1) Estimate corners (TL TR BR BL) in full-render pixels (preview pixels x4) and run this script.
2) Read the exact corner positions off the rulers in work/<id>/corners.jpg.
3) Write them with --set; then run grid.py and tiles.py again.
usage: corners.py <extraction_dir> <pid> <page> x,y x,y x,y x,y           (writes work/<id>/corners.jpg)
       corners.py <extraction_dir> <pid> <page> --set x,y x,y x,y x,y     (writes quad_override.json)
Coordinates refer to the render AFTER the page rotation from project.json."""
import sys, os, json
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E, pid, pg = sys.argv[1], sys.argv[2], int(sys.argv[3]); cfg = C.load(E)
d = os.path.join(E, 'work', C.key(pid, pg)); os.makedirs(d, exist_ok=True)
im = Image.open(os.path.join(E, 'renders', pid, f'p{pg:03d}.jpg'))
rot = C.rotation(cfg, pid, pg)
if rot: im = im.rotate(-rot, expand=True)
if sys.argv[4] == '--set':
    pts = [list(map(float, p.split(','))) for p in sys.argv[5:9]]
    json.dump({'source_width': im.width, 'quad': pts, 'note': 'hand-measured table corners (TL TR BR BL)'},
              open(os.path.join(d, 'quad_override.json'), 'w'))
    print('saved', os.path.join(d, 'quad_override.json')); sys.exit()
pts = [tuple(map(int, p.split(','))) for p in sys.argv[4:8]]; Rr = 200; tiles = []
for n, (x, y) in zip(['TL', 'TR', 'BR', 'BL'], pts):
    c = im.crop((x - Rr, y - Rr, x + Rr, y + Rr)).resize((600, 600)); dr = ImageDraw.Draw(c)
    for k in range(0, 2 * Rr + 1, 40):
        dr.line([(k * 1.5, 0), (k * 1.5, 14)], fill='red', width=2); dr.text((k * 1.5 + 2, 14), str(x - Rr + k), fill='red')
        dr.line([(0, k * 1.5), (14, k * 1.5)], fill='blue', width=2); dr.text((16, k * 1.5), str(y - Rr + k), fill='blue')
    dr.text((280, 580), n, fill='red'); tiles.append(c)
s = Image.new('RGB', (1200, 1200), 'white')
for i, t in enumerate(tiles): s.paste(t, ((i % 2) * 600, (i // 2) * 600))
s.save(os.path.join(d, 'corners.jpg'), quality=90); print(os.path.join(d, 'corners.jpg'))
