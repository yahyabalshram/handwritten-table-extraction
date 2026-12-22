"""Cut a straightened page (from grid.py) into reading tiles: the printed Time column + one column group, half the
rows each, with the printed header on top and row numbers r01.. in a left margin. Column boundaries come from the
template's calibrated `column_bounds` (project.json), registered onto this page's printed vertical rules.
Also refines the straightening once using the 4 outer table borders.
usage: tiles.py <extraction_dir> <pid> <page>"""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import grid as G


def vprofile(rect, rows, table_h):
    """Vertical printed-rule strength per x, from the lowest header row (no handwriting) plus the grid."""
    g = cv2.cvtColor(rect, cv2.COLOR_BGR2GRAY)
    _, vl = G.thin_lines(g, 99999, table_h // 60)
    hdr = vl[max(0, rows[0] - 160):rows[0] - 8]
    grd = vl[rows[0]:rows[-1]]
    p = 0.6 * (cv2.dilate(hdr, np.ones((1, 7), np.uint8)) > 0).mean(0) + 0.4 * (cv2.dilate(grd, np.ones((1, 7), np.uint8)) > 0).mean(0)
    return np.convolve(p, np.ones(7) / 7, mode='same')


def column_bounds(t, rect, rows):
    """Register the reference boundary pattern (scale s, offset o) onto this page's printed vertical rules."""
    ref = np.array(t['column_bounds'], float)
    p = vprofile(rect, rows, t['table_size'][1])
    c = ref.mean(); best = (-1, 1, 0)
    for s in np.arange(0.85, 1.151, 0.0025):
        xs0 = (ref - c) * s
        lo, hi = int(np.ceil(-xs0.min())), int(len(p) - 1 - xs0.max())
        if hi <= lo: continue
        o = np.arange(lo, hi)
        sc = p[(xs0[None, :] + o[:, None]).astype(int)].sum(1)
        k = int(sc.argmax())
        if sc[k] > best[0]: best = (float(sc[k]), s, int(o[k]))
    sc, s, o = best
    cols = [int(round((b - c) * s + o)) for b in ref]
    snapped = []          # widths are not perfectly uniform: snap to a clearly present rule within +-45 px
    for x in cols:
        lo, hi = max(0, x - 45), min(len(p), x + 46)
        k = lo + int(np.argmax(p[lo:hi]))
        snapped.append(k if p[k] >= 0.25 else x)
    if all(b > a + 40 for a, b in zip(snapped, snapped[1:])): cols = snapped
    return cols, (round(float(s), 4), round(float(sc) / len(ref), 3))


def refine(rect, rows, cols):
    """Measure the 4 outer table borders near each corner; re-warp so they become straight and axis-aligned."""
    g = cv2.cvtColor(rect, cv2.COLOR_BGR2GRAY)
    rh = int(np.median(np.diff(rows)))
    hl, vl = G.thin_lines(g, 3 * rh, 2 * rh)

    def peak(profile, lo, hi, default):
        lo, hi = max(0, lo), min(len(profile), hi)
        k = int(np.argmax(profile[lo:hi]))
        return lo + k if profile[lo + k] >= 0.25 else default
    s = 70
    tb = (rows[0], rows[5]); bb = (rows[-6], rows[-1]); lb = (cols[0], cols[3]); rb = (cols[-4], cols[-1])
    xL = [peak((vl[a:b] > 0).mean(0), cols[0] - s, cols[0] + s, cols[0]) for a, b in (tb, bb)]
    xR = [peak((vl[a:b] > 0).mean(0), cols[-1] - s, cols[-1] + s, cols[-1]) for a, b in (tb, bb)]
    yT = [peak((hl[:, a:b] > 0).mean(1), rows[0] - s, rows[0] + s, rows[0]) for a, b in (lb, rb)]
    yB = [peak((hl[:, a:b] > 0).mean(1), rows[-1] - s, rows[-1] + s, rows[-1]) for a, b in (lb, rb)]
    ym = [(tb[0] + tb[1]) / 2, (bb[0] + bb[1]) / 2]; xm = [(lb[0] + lb[1]) / 2, (rb[0] + rb[1]) / 2]
    vline = lambda xs: ((xs[1] - xs[0]) / (ym[1] - ym[0]), xs[0] - (xs[1] - xs[0]) / (ym[1] - ym[0]) * ym[0])
    hline = lambda ys: ((ys[1] - ys[0]) / (xm[1] - xm[0]), ys[0] - (ys[1] - ys[0]) / (xm[1] - xm[0]) * xm[0])
    Lv, Rv, Th, Bh = vline(xL), vline(xR), hline(yT), hline(yB)
    src = np.float32([G.intersect(Th, Lv), G.intersect(Th, Rv), G.intersect(Bh, Rv), G.intersect(Bh, Lv)])
    x0, x1 = (xL[0] + xL[1]) / 2, (xR[0] + xR[1]) / 2; y0, y1 = (yT[0] + yT[1]) / 2, (yB[0] + yB[1]) / 2
    dst = np.float32([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
    corr = float(np.abs(src - dst).max())
    if corr < 3: return rect, corr
    M = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(rect, M, (rect.shape[1], rect.shape[0]), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)), corr


def snap_band(rect, rows, cols, r0, r1):
    """Snap each boundary to the strongest printed vertical rule within +-95 px, using grid rows r0..r1 only."""
    g = cv2.cvtColor(rect, cv2.COLOR_BGR2GRAY)
    _, vl = G.thin_lines(g, 99999, max(20, (rows[r1] - rows[r0]) // 3))
    p = np.convolve((cv2.dilate(vl[rows[r0]:rows[r1]], np.ones((1, 7), np.uint8)) > 0).mean(0), np.ones(7) / 7, mode='same')
    out = []
    for x in cols:
        lo, hi = max(0, x - 95), min(len(p), x + 96)
        k = lo + int(np.argmax(p[lo:hi]))
        out.append(k if p[k] >= 0.3 else x)
    return out if all(b > a + 40 for a, b in zip(out, out[1:])) else cols


def phys_col(t, c):
    """Schema data column -> physical grid column (for templates with non-transcribed columns, e.g. signatures)."""
    return int(t['data_col_to_grid_col'].get(str(c), c))


def cols_at(lay, r):
    """Column boundaries interpolated for data row r (1..n): pages often shear between top and bottom."""
    n = len(lay['rows']) - 1; f = (r - 1) / max(1, n - 1)
    return [int(round(a + (b - a) * f)) for a, b in zip(lay['cols_top'], lay['cols_bot'])]


def build(E, pid, pg):
    cfg = C.load(E)
    d = os.path.join(E, 'work', C.key(pid, pg))
    j = json.load(open(os.path.join(d, 'grid.json'))); name = j['tpl']; t = C.tpl(cfg, name)
    if not t['column_bounds']: raise SystemExit(f'{name}: column_bounds not calibrated yet (run calibrate_columns.py)')
    rect = cv2.imread(os.path.join(d, 'rect.jpg')); rows = j['rows']; n = len(rows) - 1
    cols, (L, R) = column_bounds(t, rect, rows)
    corrs = []
    for _ in range(2):
        rect2, corr = refine(rect, rows, cols)
        if corr < 3: corrs.append(round(corr, 1)); break
        rows2, gaps, ok = G.find_rows(rect2, t['table_size'][0], n)
        if not ok: corrs.append(f'rejected {corr:.0f}'); break     # refinement made it worse: keep previous
        corrs.append(round(corr, 1)); rect, rows = rect2, rows2
        cols, (L, R) = column_bounds(t, rect, rows)
    cv2.imwrite(os.path.join(d, 'rect_refined.jpg'), rect, [cv2.IMWRITE_JPEG_QUALITY, 95])
    b = min(6, n // 4)
    cols_top = snap_band(rect, rows, cols, 0, b); cols_bot = snap_band(rect, rows, cols, n - b, n)
    e = (b / 2) / (n - b)        # extrapolate the band centres to the first / last row
    ct = [a + (a - c) * e for a, c in zip(cols_top, cols_bot)]; cb = [c + (c - a) * e for a, c in zip(cols_top, cols_bot)]
    cols_top, cols_bot = [int(round(v)) for v in ct], [int(round(v)) for v in cb]
    td = os.path.join(d, 'tiles'); os.makedirs(td, exist_ok=True)
    hdr_top = max(0, rows[0] - t['header_px']); m, margin = 14, 110; made = []
    halves = [(0, n // 2), (n // 2, n)]
    lo = lambda i: min(cols_top[i], cols_bot[i]); hi = lambda i: max(cols_top[i], cols_bot[i])
    for gi, (c0, c1) in enumerate(t['tile_groups'], 1):
        for (r0, r1) in halves:
            # generous overlap (residual shear); the last group runs to the image edge (writing past the border)
            right = rect.shape[1] if c1 + 1 >= len(cols) - 1 else hi(c1 + 1) + 70
            tstrip = rect[:, max(0, lo(0) - 3 * m):hi(1) + m]
            gstrip = rect[:, max(0, lo(c0) - 70):min(rect.shape[1], right)]
            band = np.hstack([tstrip, np.full((rect.shape[0], 8, 3), (0, 0, 200), np.uint8), gstrip])
            ya, yb = rows[r0] - 6, rows[r1] + 8
            tile = np.vstack([band[hdr_top:rows[0]], np.full((10, band.shape[1], 3), (0, 0, 200), np.uint8), band[ya:yb]])
            lab = np.full((tile.shape[0], margin, 3), 255, np.uint8); off = rows[0] - hdr_top + 10 - ya
            for r in range(r0, r1):
                yc = (rows[r] + rows[r + 1]) // 2 + off
                cv2.putText(lab, f'r{r + 1:02d}', (8, yc + 12), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (200, 0, 0), 3)
            tile = np.hstack([lab, tile])
            nm = f'g{gi}_rows{r0 + 1:02d}-{r1:02d}_cols{c0:02d}-{c1:02d}.jpg'
            cv2.imwrite(os.path.join(td, nm), tile, [cv2.IMWRITE_JPEG_QUALITY, 93]); made.append((nm, tile.shape[1], tile.shape[0]))
    below = rect[rows[-1] - 10:, :]
    cv2.imwrite(os.path.join(td, 'below_grid.jpg'), cv2.resize(below, (below.shape[1] // 2, max(1, below.shape[0] // 2))))
    ov = rect.copy()
    cv2.imwrite(os.path.join(td, 'overview.jpg'), cv2.resize(ov, (ov.shape[1] // 3, ov.shape[0] // 3)))
    vp = vprofile(rect, rows, t['table_size'][1])
    miss = [i for i, x in enumerate(cols) if vp[max(0, x - 12):x + 13].max() < 0.2]
    for a, c in zip(cols_top, cols_bot): cv2.line(ov, (a, rows[0]), (c, rows[-1]), (255, 0, 0), 4)
    for y in rows: cv2.line(ov, (cols[0], y), (cols[-1], y), (0, 0, 255), 3)
    cv2.imwrite(os.path.join(d, 'dbg_layout.jpg'), cv2.resize(ov, (ov.shape[1] // 3, ov.shape[0] // 3)))
    json.dump({'tpl': name, 'rows': rows, 'cols': cols, 'cols_top': cols_top, 'cols_bot': cols_bot, 'scale_score': [L, R],
               'refine_px': corrs, 'col_miss': miss, 'tiles': made}, open(os.path.join(d, 'layout.json'), 'w'))
    print(f'{pid} p{pg:03d}: {len(made)} tiles, refine {corrs}, scale/score {(L, R)}, boundaries without a printed rule: {miss}')


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2], int(sys.argv[3]))
