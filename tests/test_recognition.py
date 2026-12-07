"""Recognition regression on the committed capture fixtures.

Expected numbers come from tools/dna_full2.py at the recorded alignment. They are
integer Hamming distances, so they are exact - a mismatch means the tokenizer,
the seed layout or the dictionary changed, not that the run was noisy.
"""
import os
import unittest

from fw_testkit import (AUTHOR_SAMPLE, COLLAPSE_FIXTURES, FIXTURES, PANEL_FIXTURES, REPO,
                        capture_pngs, collapsed_cells, fixture_path, geometry, load,
                        matrix, name_geometry, refine_best, stats, upstream_pngs)

TOL = 0.05

# The capture naming schema, documented in assets/build_guide_support/README.md:
#   <system resolution> <in-game resolution> ui<UI scale>[-variant].png
# These tests are the machine-readable half of that documentation.
SCHEMA_HINT = '<system resolution> <in-game resolution> ui<UI scale>[-variant].png'


class FixtureFiles(unittest.TestCase):
    def test_capture_fixtures_are_4k(self):
        for name, f in FIXTURES.items():
            a = load(name)
            self.assertEqual(a.shape[:2], (2160, 3840), f'{name}: {a.shape[:2]}')

    def test_fixtures_carry_no_metadata_chunks(self):
        """Screenshots are committed with tEXt/iTXt/zTXt/eXIf chunks removed
        (creation time + capture software). Re-run the strip if a fixture is
        ever re-added from a fresh screenshot."""
        forbidden = {b'tEXt', b'iTXt', b'zTXt', b'eXIf', b'iCCP', b'tIME', b'sTER'}
        for name, f in FIXTURES.items():
            with open(fixture_path(name), 'rb') as fh:
                data = fh.read()
            found = set()
            pos = 8
            while pos + 8 <= len(data):
                length = int.from_bytes(data[pos:pos + 4], 'big')
                kind = data[pos + 4:pos + 8]
                found.add(kind)
                pos += 12 + length
            self.assertEqual(found & forbidden, set(), f'{name} has metadata chunks')
            self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n', f'{name} is not a PNG')


class CaptureNaming(unittest.TestCase):
    """The capture settings live in the file name; nothing else records them.

    assets/build_guide_support/README.md is the human-readable contract, this
    class is the enforcement half: a capture named outside the schema, or named
    with a system resolution that does not match the PNG, or named with settings
    that contradict the grid the tools found, fails here.
    """

    def test_every_capture_name_follows_the_schema(self):
        import dna_full2 as D
        pngs = capture_pngs()
        self.assertEqual(len(pngs), len(FIXTURES),
                         f'{len(pngs)} captures in the folder but {len(FIXTURES)} '
                         'fixtures in the table')
        for png in pngs:
            try:
                cs = D.capture_settings(png)
            except ValueError as exc:
                self.fail(str(exc))
            self.assertEqual(cs['ui'] % 25, 0, f'{png}: UI scale {cs["ui"]}% is not a step of 25')

    def test_name_proclaims_the_resolution_the_file_actually_has(self):
        import dna_full2 as D
        for png in capture_pngs():
            cs = D.capture_settings(png)
            a = load(next(k for k, v in FIXTURES.items() if v['file'].endswith(png)))
            h, w = a.shape[:2]
            self.assertEqual(cs['system'], (w, h),
                             f'{png}: name claims {cs["system"][0]}x{cs["system"][1]}, '
                             f'the PNG is {w}x{h}')

    def test_fixture_table_matches_its_file_name(self):
        import dna_full2 as D
        for name, f in FIXTURES.items():
            png = os.path.basename(f['file'])
            cs = D.capture_settings(png)
            self.assertEqual(f"{cs['system'][0]}x{cs['system'][1]}", f['system'], f'{name}: system res')
            self.assertEqual(f"{cs['game'][0]}x{cs['game'][1]}", f['game'], f'{name}: in-game res')
            self.assertEqual(cs['ui'], f['ui'], f'{name}: UI scale')
            self.assertEqual(cs['variant'], f['variant'],
                             f'{name}: variant suffix {cs["variant"]!r} vs table {f["variant"]!r}')

    def test_name_derived_geometry_is_the_calibration_for_working_captures(self):
        """For the usable capture the pitch implied by the name is exactly the
        pitch the grid search measured and exactly the 204x228 the page walks on a
        3840x2160 screenshot. If this moves, either a name is wrong or the 2160
        entry in build-guide.html is."""
        for name in PANEL_FIXTURES:
            ng = name_geometry(name)
            rg = geometry(name)          # from the recorded 200% zoom + image height
            f = FIXTURES[name]
            self.assertAlmostEqual(ng['pitch_x'], 204.0, delta=0.1, msg=f'{name}: implied pitch X')
            self.assertAlmostEqual(ng['pitch_y'], 228.0, delta=0.1, msg=f'{name}: implied pitch Y')
            self.assertAlmostEqual(ng['pitch_x'], rg['pitch_x'], delta=0.1,
                                   msg=f'{name}: name-implied pitch {ng["pitch_x"]} != '
                                       f'calibrated pitch {rg["pitch_x"]}')
            self.assertAlmostEqual(ng['seed_scale'], rg['seed_scale'], delta=0.01)
            self.assertEqual(f['zoom'], 200, f'{name}: peak zoom moved off the calibrated 200%')

    def test_collapsed_captures_hold_a_grid_the_page_never_walks(self):
        """The collapsed capture was taken with the game itself at 3840x2160. Its
        name therefore implies a 136 px (200%) pitch, while a 3840x2160 screenshot
        is always sampled at 204 px. The mismatch is the reason its peak is
        shallow and its black cells get named anyway."""
        implied = {name: name_geometry(name)['pitch_x'] for name in COLLAPSE_FIXTURES}
        self.assertAlmostEqual(implied['native_144103'], 136.0, delta=0.1)
        for name, pitch in implied.items():
            self.assertLess(pitch, 204.0 - 1.0,
                            f'{name}: implied pitch {pitch} now reaches the page pitch 204')
            self.assertGreater(FIXTURES[name]['zoom'], 200,
                               f'{name}: peak zoom no longer sits off the calibrated 200%')

    def test_capture_readme_documents_the_schema(self):
        """The documentation and the file list must not drift apart: the folder
        README has to state the schema, list every capture, and say what the
        project's own PNGs in the same folder are."""
        with open(os.path.join(REPO, 'assets', 'build_guide_support', 'README.md')) as fh:
            readme = fh.read()
        self.assertIn(SCHEMA_HINT, readme, 'the folder README no longer states the naming schema')
        for token in ('in-game resolution', 'UI scale', 'variant'):
            self.assertIn(token, readme, f"the folder README does not explain {token!r}")
        for png in capture_pngs():
            self.assertIn(png, readme, f'the folder README does not list {png}')
            self.assertIn(png, [os.path.basename(f['file']) for f in FIXTURES.values()],
                          f'{png} is not in the fixture table')
        for png in upstream_pngs():
            self.assertIn(png, readme, f'the folder README does not account for {png}')


class AlignmentSearch(unittest.TestCase):
    def test_panel_origin_is_still_the_local_best(self):
        for name in PANEL_FIXTURES:
            avg, dx, dy = refine_best(name)
            f = FIXTURES[name]
            self.assertEqual((dx, dy), (0, 0),
                             f'{name}: best alignment moved to ({dx},{dy}) from origin '
                             f'({f["ox"]},{f["oy"]}) - grid calibration no longer valid')
            self.assertAlmostEqual(avg, f['avg'], delta=TOL)

    def test_panel_alignments_are_sharply_separated_from_neighbours(self):
        """A real 8x5 grid match beats every 14 px neighbour by hundreds of tokens."""
        for name in PANEL_FIXTURES:
            avg = stats(name)[0]
            neighbours = min(stats(name, dx=dx, dy=dy)[0]
                             for dx in (-14, 0, 14) for dy in (-14, 0, 14) if (dx, dy) != (0, 0))
            self.assertGreater(neighbours - avg, 200,
                               f'{name}: peak is not sharp ({avg:.1f} vs {neighbours:.1f})')

    def test_collapsed_capture_peak_is_shallow(self):
        """At its recorded peak alignment the collapse fixture has no real grid
        to lock onto, so every alignment in the neighbourhood scores about the
        same. A sharp peak there would mean the fixture or the tokenizer changed."""
        for name in COLLAPSE_FIXTURES:
            vals = [stats(name, dx=dx, dy=dy)[0]
                    for dx in (-14, 0, 14) for dy in (-14, 0, 14)]
            self.assertLess(max(vals) - min(vals), 50,
                            f'{name}: window spread {max(vals) - min(vals):.1f} is too large')
            self.assertLessEqual(min(vals) - FIXTURES[name]['avg'], 20,
                                 f'{name}: recorded coarse peak is {min(vals) - FIXTURES[name]["avg"]:.1f} '
                                 'worse than the best point in its own window')


class RecognitionOutput(unittest.TestCase):
    def test_distances_and_pick_counts(self):
        for name, f in FIXTURES.items():
            avg, mx, uniq, amb, picks = stats(name)
            self.assertAlmostEqual(avg, f['avg'], delta=TOL, msg=f'{name}: avgMin')
            self.assertEqual(mx, f['maxdist'], f'{name}: worst cell distance')
            self.assertEqual(uniq, f['uniq'], f'{name}: unique pick names')
            self.assertEqual(amb, f['amb'], f'{name}: ambiguous cells')
            self.assertEqual(len(picks), 40, f'{name}: expected one pick per cell')

    def test_every_pick_is_a_real_perk_name(self):
        """Picks must be names from build-dna.json and have an entry in
        perk-locations.json, otherwise the strict-position filter silently drops
        the cell instead of reporting a problem."""
        import json
        from fw_testkit import REPO
        with open(os.path.join(REPO, 'build_guide', 'build-dna.json')) as fh:
            dna_names = set(json.load(fh).values())
        with open(os.path.join(REPO, 'build_guide', 'perk-locations.json')) as fh:
            location_names = set(json.load(fh))
        for name in FIXTURES:
            for perk in stats(name)[4]:
                self.assertIn(perk, dna_names, f'{name}: pick {perk!r} is not in the dictionary')
                self.assertIn(perk, location_names, f'{name}: pick {perk!r} has no position list')

    def test_recorded_picks_are_still_produced(self):
        for name, f in FIXTURES.items():
            picks = stats(name)[4]
            for perk in f['picks']:
                self.assertIn(perk, picks, f'{name}: no longer recognizes {perk}')


class CollapsedCaptures(unittest.TestCase):
    def test_panel_captures_have_no_collapsed_cells(self):
        for name in PANEL_FIXTURES:
            at208, dup = collapsed_cells(name)
            self.assertEqual((at208, dup), (0, 0),
                             f'{name}: {at208} cells at the flat-cell distance 208, '
                             f'{dup} duplicate cell codes - capture looks black')

    def test_native_capture_collapses_at_its_recorded_peak(self):
        """Scored at its recorded peak alignment (zoom 250, 255 px pitch) the
        native-4K capture has 24 black cells the recognizer still names.
        Guarding against them is the point: the recognizer has no distance
        threshold, so a collapsed cell is reported as a real perk. The capture
        itself is valid - read at the 136 px grid the game renders, it
        recognizes 40/40, and that is 4k-support's arbiter's pick."""
        for name in COLLAPSE_FIXTURES:
            at208, dup = collapsed_cells(name)
            self.assertGreaterEqual(at208, 15, f'{name}: only {at208} collapsed cells')
            self.assertGreaterEqual(dup, 10, f'{name}: only {dup} duplicate codes')
            uniq = stats(name)[2]
            self.assertLessEqual(uniq, 12, f'{name}: {uniq} unique names from a black panel')


class ChannelSwap(unittest.TestCase):
    def test_page_channel_order_is_required_for_recognition(self):
        """getPerkPixel exchanges the green and blue roles relative to
        getImageData order, and build-dna.json was built with the same exchange.
        Recognizing with the plain order is hundreds of tokens worse."""
        for name in PANEL_FIXTURES:
            swapped = stats(name)[0]
            plain = stats(name, swap=False)[0]
            self.assertGreater(plain - swapped, 250,
                               f'{name}: swap no longer matters ({swapped:.1f} vs {plain:.1f})')

    def test_channel_order_is_irrelevant_for_black_cells(self):
        for name in COLLAPSE_FIXTURES:
            swapped = stats(name)[0]
            plain = stats(name, swap=False)[0]
            self.assertLess(abs(plain - swapped), 60, f'{name}: collapse fixture became order-sensitive')


class AuthorsSample(unittest.TestCase):
    """The project's own sample.png sits in the same folder as the captures and is
    left exactly as upstream committed it: not renamed, never stripped, never
    re-encoded. build-guide.html links it by name, so its name and its bytes are a
    contract. What is pinned here is that the file is untouched, and that it scores
    as a clean 200% UI capture on the page's own 1440 lattice - the control that
    makes the 4K-in-4K collapses legible.
    """

    def test_only_the_upstream_images_are_non_captures(self):
        self.assertEqual(upstream_pngs(), ['rating-frame.png', 'ratings.png', 'sample.png'],
                         'the folder gained a PNG that is neither a capture nor one of '
                         'the project images build-guide.html links')

    def test_sample_bytes_are_untouched(self):
        import hashlib
        with open(os.path.join(REPO, AUTHOR_SAMPLE['file']), 'rb') as fh:
            raw = fh.read()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), AUTHOR_SAMPLE['sha256'],
                         'sample.png changed on disk; the page links it by name')

    def test_sample_carries_no_metadata_chunks(self):
        forbidden = {b'tEXt', b'iTXt', b'zTXt', b'eXIf', b'iCCP', b'tIME', b'sTER'}
        with open(os.path.join(REPO, AUTHOR_SAMPLE['file']), 'rb') as fh:
            data = fh.read()
        found = set()
        pos = 8
        while pos + 8 <= len(data):
            length = int.from_bytes(data[pos:pos + 4], 'big')
            found.add(data[pos + 4:pos + 8])
            pos += 12 + length
        self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n', 'sample.png is not a PNG')
        self.assertEqual(found & forbidden, set(),
                         f'sample.png has metadata chunks: {sorted(found & forbidden)}')

    def test_sample_reads_as_a_clean_native_resolution_capture(self):
        import numpy as np
        from PIL import Image
        import dna_full2 as D
        a = np.asarray(Image.open(os.path.join(REPO, AUTHOR_SAMPLE['file']))
                       .convert('RGB')).astype(np.uint8)
        self.assertEqual((a.shape[1], a.shape[0]), AUTHOR_SAMPLE['size'],
                         'sample.png is no longer the 2560x1440 screenshot the page links')
        ox, oy = AUTHOR_SAMPLE['ox'], AUTHOR_SAMPLE['oy']
        px, py = AUTHOR_SAMPLE['pitch']
        avg, mx, uniq, amb, picks = D.score_img(a, ox, px, oy, py,
                                                AUTHOR_SAMPLE['seed_scale'])
        self.assertAlmostEqual(avg, AUTHOR_SAMPLE['avg'], delta=TOL)
        self.assertEqual(mx, AUTHOR_SAMPLE['maxdist'])
        self.assertGreaterEqual(uniq, AUTHOR_SAMPLE['uniq'] - 2)
        self.assertLess(avg, 500.0,
                        'the author sample no longer reads cleanly at the page lattice; '
                        'whatever changed upstream also changed what a 1440 capture means')

    def test_capture_folder_is_the_shared_support_folder(self):
        import dna_full2 as D
        self.assertEqual(D.capture_dir(),
                         os.path.join(REPO, 'assets', 'build_guide_support'))
        for name, f in FIXTURES.items():
            self.assertTrue(os.path.isfile(os.path.join(REPO, f['file'])),
                            f'{name}: {f["file"]} missing')



@unittest.skipUnless(os.environ.get('DNA_SLOW'), 'set DNA_SLOW=1 to run the full grid search')
class FullGridSearch(unittest.TestCase):
    def test_brute_force_still_finds_the_calibrated_geometry(self):
        import dna_full2 as D
        from fw_testkit import REPO
        from PIL import Image
        import numpy as np
        name = 'good_144241'
        a = load(name)
        h = a.shape[0]
        best = None
        for zoom in (175, 200, 250):
            zf = zoom / 200.0
            sh = h / 1440.0
            px, py = 136 * zf * sh, 152 * zf * sh
            nomx, nomy = (1100, 600) if zoom == 250 else (1160, 674)
            ox0, oy0 = nomx * sh, nomy * sh
            for ox in np.arange(ox0 - 110, ox0 + 111, 14):
                for oy in np.arange(oy0 - 110, oy0 + 111, 14):
                    s = D.score_img(a, ox, px, oy, py, zf * sh)
                    if best is None or s[0] < best[0]:
                        best = (float(s[0]), zoom, int(ox), int(oy))
        self.assertEqual(best[1:], (200, 1742, 1013), f'brute force picked {best}')


if __name__ == '__main__':
    unittest.main()
