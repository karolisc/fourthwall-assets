"""Shared fixture table and geometry helpers for the DNA regression tests.

Every expected number here was produced by tools/dna_full2.py on this branch
(2026-12-04), on the captures committed in assets/build_guide_support/. The
scoring is integer Hamming distance, so the numbers are deterministic - which is
the point: if
upstream edits build_guide/build-dna.json, build_guide/build-seed-pixels.json or
the page's tokenizer, these tests move on purpose.

When a recognition test fails after an upstream pull:
  1. re-measure:  python3 tools/dna_full2.py           (grid search per fixture)
  2. look at the screenshot and decide whether the new picks are right
  3. only then update the table below, with the screenshot as the source of truth
"""
import os
import sys

import numpy as np
from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'tools'))
import dna_full2 as D  # noqa: E402

# The 10 token characters the dictionary is written with (build-dna.json keys).
TOKEN_CHARS = set('*-=BGRXbgr')

# Recorded peak geometry (zoom %, origin in fixture pixels) plus measured output.
# pitch_x/pitch_y/seed_scale are derived from zoom + image height, see geometry().
#
# Fixture names carry the capture settings, "<system res> <in-game res>
# ui<scale>[-variant].png" (variant letter only when several captures share one
# settings set): the screenshots are 3840x2160 desktop captures, one of them
# of a game running 2560x1440 upscaled to 4K, one of a game running 3840x2160.
# The earlier set (four 2560x1440 variants plus their two 4K-in-4K companions)
# was retired 2026-12-04; the ui150 collapse capture was retired 2026-12-05,
# keeping one clean panel capture plus one collapse example; provenance is in
# the folder README. Fixture keys record the GNOME capture clock (HH-MM-SS).
# 'collapsed' is the count of cells at the flat-cell distance 208 at the recorded
# alignment; 'runner_up' is the second distinct avgMin in the coarse grid search
# of tools/dna_full2.py. Both are informational; no test reads them.
# D.capture_settings() reads the tokens; name_geometry() below turns them into the
# grid the capture actually contains, and test_recognition pins that against the
# recorded peak geometry. Original GNOME capture names and wall-clock times are in
# assets/build_guide_support/README.md. The author's own sample.png sits in the
# same folder and is not a fixture; AUTHOR_SAMPLE below records it as a control.
FIXTURES = {
    'good_144241': dict(
        file='assets/build_guide_support/3840x2160 2560x1440 ui200.png',
        system='3840x2160', game='2560x1440', ui=200, variant='',
        zoom=200, ox=1742, oy=1013,
        avg=594.05, maxdist=1062, uniq=38, amb=1, collapsed=0, runner_up=916.0,
        picks=('Sprint', 'Mana Growth', 'Steady Aim', 'Back Protection', 'Glass Cannon'),
    ),
    # native_144103 is a VALID capture of a game running native 3840x2160; the
    # old 'junk_' label judged the file, not its role. The game renders a 136 px
    # (200%) grid inside it - read at that pitch from the crop-offset native
    # origin (1800,1035) it recognizes 40/40, avgMin 341.7, and that is what
    # 4k-support's dual-lattice arbiter picks for it.
    # The recorded values are the coarse zoom search's peak (zoom 250, a 255 px
    # pitch), where 24 black cells collapse onto one code and 7 names survive.
    'native_144103': dict(
        file='assets/build_guide_support/3840x2160 3840x2160 ui200.png',
        system='3840x2160', game='3840x2160', ui=200, variant='',
        zoom=250, ox=1840, oy=1013,
        avg=667.85, maxdist=1941, uniq=7, amb=7, collapsed=24, runner_up=668.8,
        picks=('Manual Control',),
    ),
}

# Panel captures (a real perk grid is present) vs the native-4K capture, which
# collapses (black cells onto one code) against the page lattice the suite pins.
PANEL_FIXTURES = ['good_144241']
COLLAPSE_FIXTURES = ['native_144103']


def fixture_path(name):
    return os.path.join(REPO, FIXTURES[name]['file'])


def _load_uncached(name):
    return np.asarray(Image.open(fixture_path(name)).convert('RGB')).astype(np.uint8)


_LOAD_CACHE = {}


def load(name):
    """Decoded fixture, cached: the recognition tests query the same images many
    times and a 4K decode is the slow part of the suite."""
    if name not in _LOAD_CACHE:
        _LOAD_CACHE[name] = _load_uncached(name)
    return _LOAD_CACHE[name]


def geometry(name, zoom=None):
    """Pitch and seed scale for a fixture at the given zoom (default: recorded).

    Pitch and seed offsets scale with image height relative to the 1440-tall UI
    layout they were calibrated on, times zoom/200. Origins are recorded in
    fixture pixels, so they are used as-is.
    """
    f = FIXTURES[name]
    z = f['zoom'] if zoom is None else zoom
    h = load(name).shape[0]
    sh = h / 1440.0
    zf = z / 200.0
    return dict(pitch_x=136.0 * zf * sh, pitch_y=152.0 * zf * sh, seed_scale=zf * sh)


def layout(cs, shot_height):
    """Grid geometry a capture with these settings produces in a screenshot this tall.

    The game-space layout is upscaled by screenshot height / in-game height, so a
    4K screenshot of a 2560x1440 game at 200% UI contains a 136 * 1.5 = 204 px pitch,
    and a 4K screenshot of a 3840x2160 game at 200% UI contains 136 px. The nominal
    origin is the page's 1440-calibration origin (1160,674) scaled the same way.
    """
    up = shot_height / cs['game'][1]
    sc = cs['scale'] * up
    return dict(upscale=up, scale=sc, pitch_x=136.0 * sc, pitch_y=152.0 * sc,
                seed_scale=sc, nominal_origin=(1160.0 * up, 674.0 * up))


def name_geometry(name):
    """Grid geometry implied by the file name alone, with no recorded zoom involved."""
    return layout(D.capture_settings(os.path.basename(FIXTURES[name]['file'])),
                  load(name).shape[0])


def capture_pngs():
    """Every schema-named capture in the captures folder (the naming contract
    applies to all of them). The project's own PNGs there are assets, not
    captures, so they never show up here."""
    return sorted(f for f in os.listdir(D.capture_dir())
                  if f.lower().endswith('.png') and D.CAPTURE_SCHEMA.match(f))


def upstream_pngs():
    """The project's own PNGs in the same folder. sample.png is the author's
    2560x1440 screenshot at 200% UI, the one build-guide.html offers as the image
    to test with; ratings.png and rating-frame.png are UI images the page loads.
    They keep their names and their bytes: they are not fixtures, never stripped,
    never renamed."""
    return sorted(f for f in os.listdir(D.capture_dir())
                  if f.lower().endswith('.png') and not D.CAPTURE_SCHEMA.match(f))


# The author's own sample, measured with the same scoring as the fixtures, on the
# page's own 1440 lattice (136x152 pitch, seed scale 1.0). It is the control that
# shows what a native-resolution 200% UI capture looks like to the recognizer, and
# the reason the 4K names carry an in-game resolution at all.
AUTHOR_SAMPLE = dict(
    file='assets/build_guide_support/sample.png',
    sha256='2f7d83a5984ff6174de8ced264f66cad798854fdc97d68336ecfaad5f2bfa174',
    size=(2560, 1440), ox=1161, oy=675, pitch=(136.0, 152.0), seed_scale=1.0,
    avg=457.0, maxdist=1301, uniq=39, amb=2,
)


def align(name, zoom=None, dx=0, dy=0):
    f = FIXTURES[name]
    g = geometry(name, zoom)
    return f['ox'] + dx, f['oy'] + dy, g['pitch_x'], g['pitch_y'], g['seed_scale']


_MATRIX_CACHE = {}


def matrix(name, zoom=None, dx=0, dy=0, swap=True):
    """121x40 Hamming distance matrix at an alignment (rows = dictionary keys)."""
    key = (name, zoom, dx, dy, swap)
    if key not in _MATRIX_CACHE:
        ox, oy, px, py, ss = align(name, zoom, dx, dy)
        _MATRIX_CACHE[key] = D.cell_distances(load(name), ox, px, oy, py, ss, swap=swap)
    return _MATRIX_CACHE[key]


def stats(name, zoom=None, dx=0, dy=0, swap=True):
    """(avgMin, maxMin, unique pick names, ambiguous cells, picks) at an alignment."""
    ox, oy, px, py, ss = align(name, zoom, dx, dy)
    avg, mx, uniq, amb, picks = D.score_img(load(name), ox, px, oy, py, ss, swap=swap)
    return float(avg), int(mx), int(uniq), int(amb), picks


def cell_codes(name, zoom=None):
    """The 40x4280 token codes a fixture produces at its alignment.

    Note the argument order of dna_full2.cell_codes: (image, origin_x, pitch_x,
    origin_y, pitch_y, seed_scale) - the pitches come between the two origins.
    """
    ox, oy, px, py, ss = align(name, zoom)
    return D.cell_codes(load(name), ox, px, oy, py, ss)


def collapsed_cells(name, zoom=None, swap=True):
    """Count of cells that produce the flat-cell signature.

    A cell whose sample points are all the same colour tokenizes identically no
    matter where it sits, and its best match is the flattest signature in the
    dictionary at a distance of exactly 208 out of 4280. That is what a black
    slot looks like to the recognizer - it still reports a perk name for it.
    """
    dist = matrix(name, zoom, swap=swap)
    mind = dist.min(axis=0)
    codes = cell_codes(name, zoom)
    dup = 40 - len({c.tobytes() for c in codes})
    return int((mind == 208).sum()), int(dup)


def refine_best(name, span=14, step=14, zoom=None):
    """Search a small window around the recorded origin; return (avg, dx, dy)."""
    best = None
    for dx in range(-span, span + 1, step):
        for dy in range(-span, span + 1, step):
            avg = stats(name, zoom, dx, dy)[0]
            if best is None or avg < best[0]:
                best = (avg, dx, dy)
    return best
