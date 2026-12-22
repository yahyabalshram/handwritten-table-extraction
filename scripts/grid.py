"""Locate the log-sheet table on a page photo, straighten it (perspective warp), and find the printed row lines.
No OCR: only ruled-line geometry. Writes work/<pid>_p###/{rect.jpg, grid.json, dbg_grid.jpg}.
If work/<pid>_p###/quad_override.json exists (hand-measured or from grid_rowends.py) its corners are used.
usage: grid.py <extraction_dir> <pid> <page> <TEMPLATE> [rot 0|90|180|270]   (rot default: from project.json)"""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

PAD, TOP_PAD = 60, 420     # margin around the rectified table; extra room above keeps the printed header and date


def load(E, pid, pg, rot):
    img = cv2.imread(os.path.join(E, 'renders', pid, f'p{pg:03d}.jpg'))
    if img is None: raise SystemExit(f'no render for {pid} p{pg:03d}')
    codes = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
    img = cv2.rotate(img, codes[rot]) if rot in codes else img
    s = 4032 / max(img.shape[:2])
    if s > 1.2:   # low-resolution source: enlarge so the line-size constants still apply
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    return img


def thin_lines(gray, klen_h, klen_v):
    """Masks of long thin horizontal / vertical strokes (printed rules). Pass >=10000 to skip one direction."""
    bw = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 41, 10)
    thick = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((17, 17), np.uint8))
    bw = cv2.bitwise_and(bw, cv2.bitwise_not(cv2.dilate(thick, np.ones((25, 25), np.uint8))))
    hl = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (klen_h, 1))) if klen_h < 10000 else None
    vl = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, klen_v))) if klen_v < 10000 else None
    return hl, vl


def long_components(mask, axis, min_frac):
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(mask, np.ones((3, 3), np.uint8)))
    size = mask.shape[1] if axis == 0 else mask.shape[0]
    out = []
    for i in range(1, n):
        ext = st[i, cv2.CC_STAT_WIDTH] if axis == 0 else st[i, cv2.CC_STAT_HEIGHT]
        if ext >= min_frac * size:
            ys, xs = np.nonzero(lab == i); out.append((xs, ys))
    return out


def fit(xs, ys, horizontal):
    return np.polyfit(xs, ys, 1) if horizontal else np.polyfit(ys, xs, 1)   # y=a*x+b  |  x=a*y+b


def intersect(h, v):
    a, b = h; c, d = v
    y = (a * d + b) / (1 - a * c)
    return [c * y + d, y]


def find_rows(rect, table_w, n_rows, x0=0.25, x1=0.75):
    """The n_rows+1 full-width rules bounding the data rows: lowest run of evenly spaced rules (skips header/footer)."""
    g2 = cv2.cvtColor(rect, cv2.COLOR_BGR2GRAY)
    hl2, _ = thin_lines(g2, table_w // 12, 99999)
    prof = (hl2[:, PAD + int(x0 * table_w):PAD + int(x1 * table_w)] > 0).mean(1)
    cand = [y for y in range(1, len(prof) - 1) if prof[y] > 0.5 and prof[y] >= prof[y - 1] and prof[y] >= prof[y + 1]]
    ys = []
    for y in cand:
        if ys and y - ys[-1] < 25: ys[-1] = (ys[-1] + y) // 2
        else: ys.append(y)
    need = n_rows + 1
    rows = ys[-need:]
    for k in range(len(ys) - need, -1, -1):
        run = ys[k:k + need]; gg = np.diff(run); md = np.median(gg)
        if gg.min() > 0.75 * md and gg.max() < 1.3 * md:
            rows = run; break
    gaps = np.diff(rows) if len(rows) > 1 else np.array([0])
    ok = len(rows) == need and gaps.min() > 0.6 * np.median(gaps) and gaps.max() < 1.5 * np.median(gaps)
    return rows, gaps, ok


def finish(E, cfg, pid, pg, name, rot, img, quad):
    TW, TH = C.tpl(cfg, name)['table_size']
    M = cv2.getPerspectiveTransform(np.float32(quad), np.float32([[0, 0], [TW, 0], [TW, TH], [0, TH]]))
    T = np.array([[1, 0, PAD], [0, 1, TOP_PAD], [0, 0, 1]], np.float64) @ M
    rect = cv2.warpPerspective(img, T, (TW + 2 * PAD, TH + TOP_PAD + PAD), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
    rows, gaps, ok = find_rows(rect, TW, cfg['rows_per_sheet'])
    out = os.path.join(E, 'work', C.key(pid, pg)); os.makedirs(out, exist_ok=True)
    cv2.imwrite(os.path.join(out, 'rect.jpg'), rect, [cv2.IMWRITE_JPEG_QUALITY, 95])
    dbg = rect.copy()
    for y in rows: cv2.line(dbg, (0, y), (dbg.shape[1], y), (0, 0, 255), 3)
    cv2.imwrite(os.path.join(out, 'dbg_grid.jpg'), cv2.resize(dbg, (dbg.shape[1] // 3, dbg.shape[0] // 3)))
    json.dump({'pid': pid, 'page': pg, 'tpl': name, 'rot': rot, 'quad': np.asarray(quad).tolist(), 'rows': [int(v) for v in rows],
               'row_ok': bool(ok), 'gaps': [int(v) for v in gaps]}, open(os.path.join(out, 'grid.json'), 'w'))
    print(f'{pid} p{pg:03d} {name}: rows {len(rows)} ok={ok} gap min/med/max {gaps.min()}/{np.median(gaps):.0f}/{gaps.max()}')
    return ok


def main():
    E, pid, pg, name = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    cfg = C.load(E)
    rot = int(sys.argv[5]) if len(sys.argv) > 5 else C.rotation(cfg, pid, pg)
    img = load(E, pid, pg, rot); H, W = img.shape[:2]
    ov = os.path.join(E, 'work', C.key(pid, pg), 'quad_override.json')
    if os.path.exists(ov):
        o = json.load(open(ov)); k = W / o['source_width']
        return finish(E, cfg, pid, pg, name, rot, img, np.float32(o['quad']) * k)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, vl0 = thin_lines(gray, 99999, H // 30)          # deskew from the long printed vertical rules
    slopes = [fit(x, y, False)[0] for x, y in long_components(vl0, 1, 0.25)]
    ang = float(np.degrees(np.arctan(np.median(slopes)))) if slopes else 0.0
    if abs(ang) > 0.4:
        R = cv2.getRotationMatrix2D((W / 2, H / 2), -ang, 1.0)
        img = cv2.warpAffine(img, R, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hl, vl = thin_lines(gray, W // 30, H // 30)
    for frac in (0.45, 0.30, 0.20):
        hs = long_components(hl, 0, frac)
        if len(hs) >= 2: break
    vs = long_components(vl, 1, 0.30)
    if len(hs) < 2 or len(vs) < 2:
        raise SystemExit(f'FAIL: found {len(hs)} long horizontals, {len(vs)} long verticals (try grid_rowends.py or corners.py)')
    hfits = sorted([fit(x, y, True) for x, y in hs], key=lambda f: f[0] * W / 2 + f[1])
    vfits = sorted([fit(x, y, False) for x, y in vs], key=lambda f: f[0] * H / 2 + f[1])
    top, bot, left, right = hfits[0], hfits[-1], vfits[0], vfits[-1]
    quad = [intersect(top, left), intersect(top, right), intersect(bot, right), intersect(bot, left)]
    return finish(E, cfg, pid, pg, name, rot, img, quad)


if __name__ == '__main__':
    ok = main()
    sys.exit(0 if ok in (True, None) else 2)
