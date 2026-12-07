# tests

Regression suite for the local build-guide patch stack and the offline DNA
recognizer in `tools/`. Standard library `unittest` only, plus the same two
third-party packages the tools need: `numpy` and `Pillow`.

## Running

```
cd tests
python3 -m unittest discover -v            # 41 tests, about 3 s
DNA_SLOW=1 python3 -m unittest discover    # adds the full grid search (~10 s)
```

From the repo root either works too, as long as `tests/` is importable:

```
python3 -m unittest discover -s tests -t tests -v
```

If `numpy`/`Pillow` live in a prefix instead of the interpreter's site-packages,
export the path first, e.g.
`export PYTHONPATH=/opt/data/.local/lib/python3.14/site-packages`.

## What each file guards

| file | catches |
|---|---|
| `test_dna_data.py` | upstream edits to `build-dna.json` (signature count/length/alphabet), `build-seed-pixels.json` (offset count, offsets escaping the cell box), `perk-locations.json` (name set drifting out of sync with the dictionary, positions outside the 8x5 grid) |
| `test_recognition.py` | the calibrated 8x5 grid alignment, per-fixture distances and pick counts, the sharp-vs-shallow peak difference between a real capture and a collapsed one, the `getPerkPixel` channel-order dependency, and fixtures that grew metadata back |
| `test_page_contract.py` | our own patch disappearing during an upstream merge: same-origin `./build_guide/*.json` fetch paths, the `2160 -> 3840` entry, `MAX_SHOTS = 6` and the IndexedDB store name, the 10 token characters, and inline JS that no longer parses |
| `fw_testkit.py` | the fixture table and the geometry/scoring helpers every test shares |

## When a test fails after an upstream pull

Recognition numbers here are exact integer Hamming distances, so a failure means
something real changed - usually the perk data, which merges silently.

1. Re-measure: `python3 tools/dna_full2.py` (brute-forces the grid geometry per
   fixture) and `python3 tools/dna_cells.py` (per-cell evidence).
2. Compare the new pick lists against what the screenshots in
   `assets/build_guide_support/` actually show. A test failing because upstream renamed a perk is fine; a test
   failing because the page now recognizes the wrong perks is a real bug.
3. Only then update `FIXTURES` in `fw_testkit.py`, with the screenshot as the
   source of truth, and re-run.

`test_page_contract.py` failures have a different cause: a merge kept upstream's
side of a region we patched. `git rerere` replays old resolutions automatically,
so check `git diff` against `upstream/main` before "fixing" the test.

## Fixtures

The input screenshots live in `assets/build_guide_support/`, next to the
project's own `sample.png` (see its README). Tests read them and never write
anything.
