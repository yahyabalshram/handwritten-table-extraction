"""Straighten (grid.py) and tile (tiles.py) every inventoried page that is not prepared yet. Resumable.
Pages whose straightening fails are retried once with grid_rowends.py; remaining failures are listed - fix them with
corners.py or put them on the skip list (new photo needed). Then ALWAYS look at the check sheets from colcheck.py.
usage: prepare_all.py <extraction_dir> [--redo]"""
import sys, os, subprocess
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

E = sys.argv[1]; S = os.path.dirname(os.path.abspath(__file__)); REDO = '--redo' in sys.argv
cfg = C.load(E); inv = [r for r in C.inventory(E) if r['template'] in cfg['templates']]


def run(*a):
    p = subprocess.run([sys.executable, '-I', *a], capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def one(r):
    pid, pg, t = r['pdf_id'], str(int(r['page'])), r['template']; k = C.key(pid, pg)
    if not REDO and os.path.exists(os.path.join(E, 'work', k, 'layout.json')): return k, 'already'
    rc, o = run(os.path.join(S, 'grid.py'), E, pid, pg, t)
    if rc:
        run(os.path.join(S, 'grid_rowends.py'), E, pid, pg)
        rc, o = run(os.path.join(S, 'grid.py'), E, pid, pg, t)
        if rc: return k, 'GRID FAILED: ' + o.splitlines()[-1][-120:]
    rc, o = run(os.path.join(S, 'tiles.py'), E, pid, pg)
    return k, ('ok ' + o.splitlines()[-1][-90:]) if rc == 0 else ('TILES FAILED: ' + o.splitlines()[-1][-120:])


with ThreadPoolExecutor(4) as ex:
    res = list(ex.map(one, inv))
bad = [x for x in res if 'FAILED' in x[1]]
print(f'{len(res)} pages: {sum(1 for x in res if x[1].startswith("ok"))} prepared, {sum(1 for x in res if x[1] == "already")} already, {len(bad)} failed')
for k, s in bad: print(' ', k, s)
