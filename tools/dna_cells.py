"""Per-cell evidence for one capture in assets/build_guide_support/: what each of
the 40 grid cells actually looks like, next to the perk name the recognizer
insists on.

Geometry is derived from the file name (see dna_full2.capture_settings): the name
records the system resolution, the in-game resolution and the UI scale, and those
three numbers determine the grid. Nothing here is hard-coded to one screenshot.

Run (from the repo root or tools/):
    python3 tools/dna_cells.py                    # every capture in the folder
    python3 tools/dna_cells.py "<file name>" ...  # only these
"""
from PIL import Image
import numpy as np, os, sys
import dna_full2 as D

def geometry(name, h):
    """Grid geometry for one capture, straight from its name:
    (nominal origin x, y, column pitch, row pitch, layout scale), image pixels."""
    cs = D.capture_settings(name)
    up = h / cs['game'][1]          # screenshot height / in-game height
    sc = cs['scale'] * up
    return 1160.0 * up, 674.0 * up, 136.0 * sc, 152.0 * sc, sc

def _scan(a, ox0, oy0, px, py, ss, span, step):
    best = (float('inf'), int(ox0), int(oy0))
    for ox in range(int(ox0) - span, int(ox0) + span + 1, step):
        for oy in range(int(oy0) - span, int(oy0) + span + 1, step):
            s = D.score_img(a, ox, px, oy, py, ss)
            if s[0] < best[0]:
                best = (s[0], ox, oy)
    return best


def refine(a, ox0, oy0, px, py, ss, span=16, step=4):
    """Local alignment search around the nominal origin the name implies: a coarse
    pass on a 4 px lattice, then a 1 px polish so the result is the true optimum,
    not the nearest lattice point (the recorded origins are not multiples of 4)."""
    coarse = _scan(a, ox0, oy0, px, py, ss, span, step)
    return _scan(a, coarse[1], coarse[2], px, py, ss, 3, 1)

def per_cell(a, ox, oy, px, py, ss):
    codes = D.cell_codes(a, ox, px, oy, py, ss)
    dist = np.empty((121, 40), dtype=np.int32)
    for j in range(40):
        dist[:, j] = (D.KD != codes[j]).sum(axis=1)
    mind = dist.min(axis=0); arg = dist.argmin(axis=0)
    second = np.partition(dist, 1, axis=0)[1, :]
    half = int(round(26.7 * ss))          # icon is ~68x76 game px per unit layout scale
    out = []
    for i in range(40):
        r, c = divmod(i, 8)
        cx = ox + px * c + 34.0 * ss      # icon centre (icon ~68x76 game px)
        cy = oy + py * r + 38.0 * ss
        box = a[int(cy) - half:int(cy) + half, int(cx) - half:int(cx) + half].astype(np.int16)
        lum = box.max(axis=2)
        bright = float((lum > 110).mean()); maxl = int(lum.max())
        colmax = float((box.max(axis=2) - box.min(axis=2) > 40).mean())
        out.append(dict(cell=i, row=r, col=c, dist=int(mind[i]), second=int(second[i]),
                        pick=D.KEYN[arg[i]], bright=round(bright, 3), maxlum=maxl,
                        color=round(colmax, 3)))
    return out

if __name__ == '__main__':
    for name in (sys.argv[1:] or D.captures()):
        a = np.asarray(Image.open(os.path.join(D.capture_dir(), name)).convert('RGB')).astype(np.uint8)
        ox0, oy0, px, py, ss = geometry(name, a.shape[0])
        d, ox, oy = refine(a, ox0, oy0, px, py, ss)
        print(f'===== {name}: scale {ss:.3f}, pitch {px:.1f}x{py:.1f}, refined origin '
              f'({ox},{oy}) avgMin {d:.1f} =====', flush=True)
        cells = per_cell(a, ox, oy, px, py, ss)
        empt = [c for c in cells if c['maxlum'] < 120]
        print(f'  cells w/ no icon (maxlum<120): {len(empt)} -> {[(c["row"], c["col"], c["pick"], c["dist"]) for c in empt]}', flush=True)
        hi = [c for c in cells if c['dist'] > 250]
        print(f'  cells w/ dist>250: {len(hi)} -> {[(c["row"], c["col"], c["pick"], c["dist"], c["second"]) for c in hi]}', flush=True)
        good = [c for c in cells if c['dist'] <= 150]
        print(f'  cells w/ dist<=150: {len(good)}', flush=True)
        for c in cells:
            print(f'   r{c["row"]}c{c["col"]} d{c["dist"]:4d} 2nd {c["second"]:4d} {c["pick"][:28]:28s} bright {c["bright"]:.2f} maxl {c["maxlum"]}', flush=True)
