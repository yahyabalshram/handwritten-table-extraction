"""Phase 0: contact sheets (3x3 page previews, labelled) to sort pages into templates and spot rotated/blank pages,
and header sheets (top part of each page, upright) to read the written dates.
usage: contact_sheets.py <extraction_dir> [header_fraction=0.42]"""
import sys, os, glob
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; HF = float(sys.argv[2]) if len(sys.argv) > 2 else 0.42
cfg = C.load(E); R = os.path.join(E, 'renders'); OUT = os.path.join(E, 'inventory'); os.makedirs(OUT, exist_ok=True)
try: font = ImageFont.truetype('arialbd.ttf', 28)
except Exception: font = ImageFont.load_default()
items = []
for pid in cfg['sources']:
    for fp in sorted(glob.glob(os.path.join(R, pid + '_preview', 'p*.jpg'))):
        items.append((pid, int(os.path.basename(fp)[1:4]), fp))


def sheets(kind, cols, W, H, crop):
    n = 0
    for k in range(0, len(items), cols * 3):
        sheet = Image.new('RGB', (W * cols, (H + 34) * 3), 'white'); d = ImageDraw.Draw(sheet)
        for j, (pid, pg, fp) in enumerate(items[k:k + cols * 3]):
            im = Image.open(fp)
            rot = C.rotation(cfg, pid, pg)
            if rot: im = im.rotate(-rot, expand=True)
            if crop: im = im.crop((0, 0, im.width, int(im.height * HF)))
            im.thumbnail((W, H))
            x, y = (j % cols) * W, (j // cols) * (H + 34)
            d.text((x + 6, y + 2), f'{pid} p{pg:03d}', fill='red', font=font); sheet.paste(im, (x, y + 34))
        n += 1; sheet.save(os.path.join(OUT, f'{kind}_{n:02d}.jpg'), quality=86)
    return n


a = sheets('contact', 3, 520, 390, False)
b = sheets('header', 2, 1000, 420, True)
print(f'{len(items)} pages -> {a} contact sheets, {b} header sheets in {OUT}')
