"""Integrity of the three data files the recognizer reads.

These fail loudly when upstream edits the dictionary, the seed offsets or the
perk position lists - the kind of change that merges silently (upstream commits
like "Runic Gift Misplaced" touch exactly these files) and then makes the page
recognize the wrong perks.
"""
import json
import os
import unittest

from fw_testkit import REPO, TOKEN_CHARS

DATA = os.path.join(REPO, 'build_guide')


def load_json(name):
    with open(os.path.join(DATA, name)) as fh:
        return json.load(fh)


class BuildDnaDictionary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dna = load_json('build-dna.json')

    def test_signature_count(self):
        self.assertEqual(len(self.dna), 121)

    def test_every_signature_is_4280_chars(self):
        """40 cells x 1070 seed pixels x 4 channel codes = 4280 tokens per perk."""
        bad = {k[:16] + '...': len(k) for k in self.dna if len(k) != 4280}
        self.assertEqual(bad, {}, 'signature lengths changed upstream')

    def test_alphabet_is_closed(self):
        """A new token character would need a matching entry in dna_full2.LUT."""
        chars = set(''.join(self.dna))
        extra = chars - TOKEN_CHARS
        self.assertFalse(extra, f'new token characters in build-dna.json: {sorted(extra)}')
        self.assertEqual(chars, TOKEN_CHARS, 'a token character disappeared')

    def test_perk_names_unique_and_plausible(self):
        names = list(self.dna.values())
        self.assertEqual(len(names), len(set(names)), 'two signatures share a perk name')
        for n in names:
            self.assertTrue(1 <= len(n) <= 40, f'implausible perk name: {n!r}')


class SeedPixels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seeds = load_json('build-seed-pixels.json')

    def test_seed_count(self):
        self.assertEqual(len(self.seeds), 1070)

    def test_seeds_are_integer_offsets(self):
        for s in self.seeds:
            self.assertEqual(len(s), 2)
            self.assertTrue(all(isinstance(v, int) for v in s), f'non-integer seed: {s}')

    def test_seeds_fit_inside_a_cell(self):
        """Offsets are relative to a cell's top-left sample point; an icon cell is
        about 102x114 px at 200%, so an offset outside that box means the seed
        layout changed and the calibration in dna_full2 no longer applies."""
        xs = [s[0] for s in self.seeds]
        ys = [s[1] for s in self.seeds]
        self.assertTrue(0 <= min(xs) and max(xs) <= 101, f'x offsets {min(xs)}..{max(xs)}')
        self.assertTrue(0 <= min(ys) and max(ys) <= 113, f'y offsets {min(ys)}..{max(ys)}')


class PerkLocations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.locations = load_json('perk-locations.json')
        cls.names = set(load_json('build-dna.json').values())

    def test_name_sets_agree(self):
        """Every recognizable perk must have a position list, and vice versa."""
        self.assertEqual(set(self.locations), self.names)

    def test_positions_are_inside_the_8x5_grid(self):
        for perk, positions in self.locations.items():
            self.assertTrue(0 <= len(positions) <= 4, f'{perk}: {len(positions)} positions')
            for p in positions:
                col, row = (int(v) for v in p.split(','))
                self.assertTrue(0 <= col <= 7 and 0 <= row <= 4, f'{perk}: bad position {p}')


if __name__ == '__main__':
    unittest.main()
