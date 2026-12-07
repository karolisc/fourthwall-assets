# build_guide_support — the project's images and the calibration captures

Screenshots of the Fourth Wall perk panel used to calibrate and test the offline
recognizer in `tools/` and the regression suite in `tests/`, committed in the
folder the build guide already keeps its own images in: `sample.png` is the
screenshot the page offers as the image to test with (linked by name from
build-guide.html) and `ratings.png` / `rating-frame.png` are the rating widgets.
Those three keep their upstream names and bytes unchanged. The two calibration
captures are 3840x2160 RGBA PNG. They are inputs, never outputs: nothing here is regenerated
by a run.

## File naming schema

    <system resolution> <in-game resolution> ui<UI scale>[-variant].png

example: `3840x2160 3840x2160 ui200.png`, `3840x2160 2560x1440 ui200.png`

| token | meaning |
|---|---|
| system resolution | the desktop resolution the screenshot was taken at. It must equal the PNG's own pixel size — `tests/test_recognition.py` asserts this, so a name can never claim a resolution the file does not have. |
| in-game resolution | the resolution the game itself rendered at. When it is lower than the system resolution, Windows upscaled the game image by `system height / in-game height`, and that factor scales the perk grid inside the screenshot. |
| `ui<scale>` | the game's UI scale setting in percent. The page's sampler is calibrated on 200%. |
| `-variant` | `-a`, `-b`, … only when several captures share one identical settings set. It distinguishes files; it carries no other meaning. |

Nothing else belongs in a capture name: no capture date, no capture tool, no
prose. The GNOME defaults (`Screenshot From YYYY-MM-DD HH-MM-SS.png`) encoded
nothing, so they are recorded in the provenance table below instead of in the
file names.

`tools/dna_full2.py` and `tools/dna_cells.py` take their geometry from these
tokens — they enumerate the capture-named PNGs in this folder and never hard-code
a file name; the project's own PNGs do not match the schema, so no tool reads or
rewrites them — and
the geometry a name implies is pinned by tests
(`test_recognition.py::test_every_capture_name_follows_the_schema`,
`test_name_derived_geometry_is_the_calibration_for_working_captures`,
`test_page_contract.py::test_capture_schema_describes_the_grid_the_page_samples`):

    icon pitch X = 136 * (ui / 200) * (screenshot height / in-game height)
    icon pitch Y = 152 * (ui / 200) * (screenshot height / in-game height)
    layout scale =            (ui / 200) * (screenshot height / in-game height)

136 x 152 px is the measured 8x5 perk-grid pitch at 200% UI scale in game space
(0.68 x 0.76 per percent of UI scale). For the 2560x1440-in-4K capture the
factor is 1.5, giving 204 x 228 — exactly the pitch the sampler walks and exactly
the `2160: { pitchX: 204, pitchY: 228 }` entry the page uses. That agreement is
why that capture reads cleanly.

## Provenance

The current captures were taken with the GNOME screenshot tool on
2026-12-04 and renamed to the schema at upload. The capture clock below is the
`tEXt` `Creation Time` chunk each file carried when it was committed (the strip
tool prints the chunks it removes); the fixture keys in `tests/fw_testkit.py`
record the same clock as `HH-MM-SS`.

| captured at | now named |
|---|---|
| 2026-12-04 14:42:41 | `3840x2160 2560x1440 ui200.png` |
| 2026-12-04 14:41:03 | `3840x2160 3840x2160 ui200.png` |

The earlier six-capture set (`3840x2160 2560x1440 ui200-a` … `ui200-d` plus the
first two 4K-in-4K companions) was retired on 2026-12-04 in favour of this
leaner set. The second collapse example (`3840x2160 3840x2160 ui150.png`,
captured 14:42:04) was retired on 2026-12-05: it measured 32 flat cells, 31
duplicate codes and only 5 unique names, and the 4K-in-4K collapse is already
shown by `3840x2160 3840x2160 ui200.png`. The retired files, their GNOME default
names and their provenance tables live in this folder's git history.

Every capture is committed with its PNG text metadata removed (`tEXt` chunks
holding `Creation Time` and `Software: gnome-screenshot`) using
`tools/png_strip_metadata.py`, which rewrites the file chunk-by-chunk and leaves
`IDAT` untouched, so decoded pixels are bit-identical to the originals. The tool
only rewrites PNGs whose names follow the capture schema, so the project's own
images in this folder are never touched; `--all-pngs` overrides that. Verify with:

```
python3 tools/png_strip_metadata.py assets/build_guide_support --dry-run
```

It prints a sha256 prefix of the raw RGBA bytes for each capture and reports
`no metadata chunks found` when that file is already clean. Those prefixes are
the third column of the table below.

## What each capture is

| file | bytes | RGBA sha256/16 | implied pitch | measured best alignment (zoom, origin) | avgMin | worst cell | unique picks | ambiguous | flat black cells | duplicate cell codes |
|---|---|---|---|---|---|---|---|---|---|---|
| `3840x2160 2560x1440 ui200.png` | 3867328 | `0db819804d35fd12` | 204x228 | 200%, (1742,1013) | 594.05 | 1062 | 38 | 1 | 0 | 0 |
| `3840x2160 3840x2160 ui200.png` | 3692190 | `a8244a6923d15469` | 136x152 | 250%, (1840,1013) | 667.85 | 1941 | 7 | 7 | 24 | 23 |

`avgMin`, `worst cell`, `unique picks`, `ambiguous` and the two right-hand columns
are produced by `tools/dna_full2.py` / `tools/dna_cells.py` at the alignment
shown, and are the values `tests/test_recognition.py` asserts. `implied pitch` is
what the file name alone predicts; for the working capture it equals the
measured pitch, for the collapsed one it does not (see below).

`tools/cells_report.txt` is regenerated by `python3 tools/dna_cells.py`, which
takes the pitch from the name and then refines the origin on a 1 px lattice: on
the panel capture the 1 px refinement lands within 2 px of the calibration origin
in the table and scores better there. The table pins the calibration alignment
because that is what the tests assert; the report is the
per-cell evidence, and a shift under 2 px does not change what it shows.

Alignment note: `build-guide.html` hard-codes its grid for a 1440-tall capture at
200% UI (`xOffsets` starts at 1160 with pitch 136, `yOffsets` at 674 with pitch
152) and rescales every offset, seed offset included, by `imgHeight / 1440`. On a
4K screenshot that is an origin of (1740,1011) and a 204 x 228 pitch - the same
lattice the file names imply, which
`tests/test_page_contract.py::test_capture_schema_describes_the_grid_the_page_samples`
asserts. The 250% row is the alignment the grid search picked for the capture
whose own grid the sampler cannot reach at all: an in-game-4K capture at 200% UI
holds a 136 px pitch, and the page only ever walks 204 px on a 3840x2160
screenshot. Its peak is shallow (every alignment in a ±14 px window scores within
~27 tokens of the best one, against a ~470-token gap on the panel capture),
which is itself the signal.

## Reading the table

- **Reference capture**: `2560x1440 ui200` — 40 distinct cell codes, 38 distinct
  perk names (`Manual Control` 3 times), 1 ambiguous cell, and every neighbour
  alignment ~470 tokens worse. Its 40 picks are in `tools/cells_report.txt` and
  in the fixture table; check them against the screenshot before trusting them.
- **Collapsed capture**: `3840x2160 ui200` (in-game 4K at 200%) is the unusable
  one. Counted at the 250% alignment in the table
  (`tests/fw_testkit.py::collapsed_cells`), 24 cells sample as flat black,
  tokenize identically, and match the flattest signature in the dictionary at a
  distance of exactly 208 out of 4280 - the recognizer names `Manual Control` 28
  times on it. Its name is recorded anyway, because the whole point of the schema
  is that a capture carries its own settings; it says "the page's lattice does
  not land on these icons", and nothing else in the file does. It is kept because
  detecting that collapse is part of what the tools must do; it is not
  calibration input.
- The retired variants taught the lessons that survive in the tests: dark does
  not mean empty (a dark panel capture with the same grid statistics as a dark
  empty-looking one still recognized cleanly, so a luminance threshold cannot
  tell them apart), and a bright capture still collapsed 9 cells onto one perk
  while producing 40 distinct codes, so distance alone does not separate a real
  icon from its nearest neighbour.

## Adding a capture

1. Capture the perk panel at a known in-game resolution and UI scale, keep the
   PNG lossless, and name it with the schema above right away: the name is the
   only record of those settings.
2. `python3 tools/png_strip_metadata.py assets/build_guide_support` (drop
   `--dry-run`) before staging. It only rewrites capture-named PNGs, so the
   project's own images in the folder are left byte-identical; confirm it reports
   `identical=True` for every capture.
3. `python3 tools/dna_full2.py` (or `python3 tools/dna_full2.py "<file name>"`)
   to find the alignment, then add the fixture, its settings and its measured
   numbers to `tests/fw_testkit.py`.
4. Check the picks against what the screenshot actually shows before trusting
   them; the recognizer never refuses to name a cell.
