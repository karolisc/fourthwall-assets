"""What build-guide.html must keep so this fork and tools/ keep working.

Half of these assertions are about our own patch (local JSON paths, the 2160
entry, the 6-shot gallery). Upstream merges hit exactly these regions, so this
is the tripwire that catches a merge that quietly dropped our changes - rerere
replays an old resolution and can keep the wrong side.
"""
import os
import re
import unittest

from fw_testkit import REPO, TOKEN_CHARS

PAGE = os.path.join(REPO, 'build-guide.html')


class PageSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(PAGE, encoding='utf-8') as fh:
            cls.src = fh.read()

    def test_page_reads_the_same_data_files_as_the_tools(self):
        """The tools read build_guide/*.json from the repo; the page must fetch the
        same four files, otherwise the two disagree about which dictionary is
        authoritative."""
        for name in ('build-defs.json', 'build-dna.json', 'build-seed-pixels.json',
                     'perk-locations.json'):
            self.assertIn(f'./build_guide/{name}', self.src, f'page no longer fetches {name}')
            self.assertTrue(os.path.exists(os.path.join(REPO, 'build_guide', name)),
                            f'{name} is missing from the repo')

    def test_hosted_fetch_fallback_stays_documented(self):
        """Our patch swaps in same-origin paths and keeps the upstream
        raw.githubusercontent.com URLs commented; losing them makes the page
        unusable outside the nginx stack."""
        self.assertIn('raw.githubusercontent.com', self.src)

    def test_supported_resolutions_includes_1440_and_our_2160_entry(self):
        start = self.src.index('supportedResolutions')
        body = self.src[start:start + 800]
        found = {int(h): int(w) for h, w in
                 re.findall(r'(\d{3,4}):\s*\{[^{}]*?width:\s*(\d{3,4})', body)}
        self.assertTrue(found, 'supportedResolutions entries not found')
        for height, width in ((1440, 2560), (1080, 1920), (720, 1280), (2160, 3840)):
            self.assertEqual(found.get(height), width,
                             f'{height}p entry missing or maps to {found.get(height)} '
                             f'instead of {width} (all entries: {found})')

    def test_capture_schema_describes_the_grid_the_page_samples(self):
        """The capture naming schema and the page's own lattice are the same numbers.

        build-guide.html hard-codes the perk grid for a 1440-tall capture at 200% UI
        (xOffsets[0] 1160, pitch 136; yOffsets[0] 674, pitch 152) and rescales every
        offset by imgHeight / 1440. tools/dna_full2.capture_settings derives the same
        lattice from a file name, which is why the name is load-bearing: it is the
        only record of where the page's grid lands in that screenshot.
        """
        import dna_full2 as D
        from fw_testkit import layout
        mx = re.search(r'var xOffsets = \[\s*(\d+),\s*\1\+(\d+)\*1', self.src)
        my = re.search(r'var yOffsets = \[\s*(\d+),\s*\1\+(\d+),', self.src)
        self.assertIsNotNone(mx, 'xOffsets lattice literal not found in build-guide.html')
        self.assertIsNotNone(my, 'yOffsets lattice literal not found in build-guide.html')
        self.assertIn('imageScaler = imgHeight / 1440', self.src,
                      'page no longer rescales its 1440 lattice by screenshot height')
        page_origin = (int(mx.group(1)), int(my.group(1)))
        page_pitch = (int(mx.group(2)), int(my.group(2)))
        base = layout(D.capture_settings('2560x1440 2560x1440 ui200.png'), 1440)
        self.assertEqual(base['nominal_origin'], page_origin,
                         f'schema origin {base["nominal_origin"]} vs the page literals {page_origin}')
        self.assertEqual((base['pitch_x'], base['pitch_y']), page_pitch,
                         f'schema pitch {(base["pitch_x"], base["pitch_y"])} vs the page literals {page_pitch}')
        four_k = layout(D.capture_settings('3840x2160 2560x1440 ui200.png'), 2160)
        self.assertEqual(four_k['upscale'], 1.5)
        self.assertEqual((four_k['pitch_x'], four_k['pitch_y']),
                         (page_pitch[0] * 1.5, page_pitch[1] * 1.5),
                         'a 1440-in-4K capture no longer contains the page lattice scaled 1.5x')
        # The two 4K-in-4K captures: the game drew its grid at 1440-space
        # pitch inside a 2160-tall screenshot, so the page's 1.5x lattice overshoots it.
        flat = layout(D.capture_settings('3840x2160 3840x2160 ui200.png'), 2160)
        self.assertLess(flat['pitch_x'], four_k['pitch_x'],
                        'a 4K-in-4K capture was assumed to carry the same grid as a 1440-in-4K one')

    def test_gallery_shot_limit_is_six(self):
        m = re.search(r'MAX_SHOTS\s*=\s*(\d+)', self.src)
        self.assertIsNotNone(m, 'MAX_SHOTS missing')
        self.assertEqual(int(m.group(1)), 6)
        self.assertIn('fw-build-guide-shots', self.src, 'IndexedDB store name changed')

    def test_token_characters_are_the_dictionary_alphabet(self):
        """The page writes the dictionary tokens as string literals. If upstream
        renames a token, dna_full2.LUT needs the same change."""
        for ch in sorted(TOKEN_CHARS):
            self.assertIn(f"'{ch}'", self.src, f'token {ch!r} no longer written by the page')

    def test_page_script_still_parses(self):
        """Cheap syntax guard: every inline script block must parse in node."""
        import shutil
        import subprocess
        import tempfile
        node = shutil.which('node')
        blocks = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', self.src, re.S)
        self.assertTrue(blocks, 'no inline script found')
        if node is None:
            self.skipTest('node not available')
        for i, body in enumerate(blocks):
            with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as fh:
                fh.write(body)
                path = fh.name
            try:
                proc = subprocess.run([node, '--check', path], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, f'script block {i}: {proc.stderr[:400]}')
            finally:
                os.unlink(path)


if __name__ == '__main__':
    unittest.main()
