"""Phase 0: render every source page at native photo resolution (colour) -> E/renders/<pid>/p###.jpg
plus a 1/4-size preview in E/renders/<pid>_preview/. Sources are PDFs (one photo per page) or single images.
Resumable: pages already rendered are skipped. Originals are only read, never changed.
usage: render.py <extraction_dir> <folder_with_sources>"""
import sys, os
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

LONG_SIDE = 4032          # typical phone photo; low-resolution sources are upscaled later in grid.py


def render_pdf(args):
    src, out, pid, start, stop = args
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(src); n = 0
    for i in range(start, stop):
        fp = os.path.join(out, pid, f'p{i + 1:03d}.jpg')
        if os.path.exists(fp) and os.path.getsize(fp) > 0: continue
        page = pdf[i]; w, h = page.get_size()
        img = page.render(scale=LONG_SIDE / max(w, h)).to_pil().convert('RGB')
        img.save(fp + '.tmp', 'JPEG', quality=95, subsampling=0); os.replace(fp + '.tmp', fp)
        img.resize((img.width // 4, img.height // 4)).save(os.path.join(out, pid + '_preview', f'p{i + 1:03d}.jpg'), 'JPEG', quality=85)
        n += 1
    return n


def render_image(src, out, pid):
    from PIL import Image, ImageOps
    fp = os.path.join(out, pid, 'p001.jpg')
    if os.path.exists(fp): return 0
    img = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    img.save(fp, 'JPEG', quality=95, subsampling=0)
    img.resize((max(1, img.width // 4), max(1, img.height // 4))).save(os.path.join(out, pid + '_preview', 'p001.jpg'), 'JPEG', quality=85)
    return 1


if __name__ == '__main__':
    E, SRC = sys.argv[1], sys.argv[2]
    cfg = C.load(E); out = os.path.join(E, 'renders'); jobs = []; total = 0
    for pid, s in cfg['sources'].items():
        src = os.path.join(SRC, s['file'])
        os.makedirs(os.path.join(out, pid), exist_ok=True); os.makedirs(os.path.join(out, pid + '_preview'), exist_ok=True)
        if src.lower().endswith('.pdf'):
            import pypdfium2 as pdfium
            n = len(pdfium.PdfDocument(src)); print(f'{pid}: {s["file"]} - {n} pages')
            jobs += [(src, out, pid, a, min(a + 8, n)) for a in range(0, n, 8)]
        else:
            total += render_image(src, out, pid); print(f'{pid}: {s["file"]} - 1 image')
    with ProcessPoolExecutor(4) as ex:
        total += sum(ex.map(render_pdf, jobs))
    print('rendered', total, 'new pages')
