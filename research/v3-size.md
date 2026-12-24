# v3-size: non-GSUB ways to make the web font smaller

Branch `v3-size` (from `v3-rc` bb803a0). Nothing here changes the default fonts: the default build is byte-identical
(`cmp` of TTF and WOFF2 of all three styles against `glyphcalc/fonts/`, MEASURED).

Labels: **MEASURED** = built and run on this machine; **ESTIMATE** = argued on paper. All sizes are built with
`SOURCE_DATE_EPOCH=1798000000`. GSUB generation (`gsub_program.py`, `div_grid.py`) is untouched; the `v3-compact`
agent works on it, and every number here is additive to its result (ESTIMATE: the tables below do not interact with
GSUB size, except glyph order, see section C4).

## 0. Result in one paragraph

- **B (glyph names): post format 3 (no names) saves 5.1-5.4 KB WOFF2 per style but breaks PDF text from Safari and
  Firefox on macOS (178 mismatches; 10 of 31 Regular lines survive).** The names were put there on purpose (D49 C-1).
- **New, better: "shared names".** Same post format 2, but every non-cmap glyph carries just `uniXXXX` (the character it
  stands for, `uni0020` for rods, grid and results) instead of `uniXXXX.<internal name>`. A post table stores each
  string once, so the 3,400 `uni0020` glyphs cost 2 bytes each. WOFF2 **-3.7 to -4.2 KB (6.4 to 7.2 %)**; PDF text
  passes on every leg (Chrome, WebKit, Firefox, PDFKit), browsers and CoreText are unchanged. GSUB, glyf, cmap and every
  other table are byte-identical.
- **C (other tables): nothing else is worth it.** Dropping vhea/vmtx is -0.4 to -0.8 KB WOFF2 but reverts the D49 C-7
  vertical-text fix; cmap trimming is about -0.6 to -0.8 KB with Windows legacy risk; composites for duplicate outlines
  are -5.5 KB TTF and about 0 WOFF2; reordering glyphs by advance makes WOFF2 bigger.
- **E (Lite, `--div-digits 0`): Regular 39,408 B WOFF2 (TTF 360,128 B)**; 35,984 B with shared names.

## 1. Sizes (MEASURED)

### 1.1 Full font (v3.0 RC, K = 2 division grid)

| Build | Regular TTF | Regular WOFF2 | Strict TTF | Strict WOFF2 | LCD TTF | LCD WOFF2 |
|---|---:|---:|---:|---:|---:|---:|
| Default (post `uniXXXX.<name>`) | 491,608 | 58,228 | 492,104 | 58,500 | 492,176 | 58,792 |
| **B1 post format 3 (no names)** | 427,024 | 53,080 | 427,520 | 53,408 | 427,592 | 53,424 |
| B1 saving | -64,584 | -5,148 | -64,584 | -5,092 | -64,584 | -5,368 |
| **B2 shared names** | 439,412 | 54,500 | 439,908 | 54,656 | 439,980 | 54,588 |
| B2 saving | -52,196 | -3,728 | -52,196 | -3,844 | -52,196 | -4,204 |

### 1.2 Lite (`--div-digits 0 --variant-name Lite`, 3,410 glyphs, 144 lookups, GSUB 189,274 B)

| Build | Regular TTF | Regular WOFF2 | Strict TTF | Strict WOFF2 | LCD TTF | LCD WOFF2 |
|---|---:|---:|---:|---:|---:|---:|
| Lite default | 360,128 | 39,408 | 360,604 | 39,472 | 360,648 | 39,356 |
| Lite, post format 3 | 306,344 | 35,152 | 306,820 | 35,320 | 306,864 | 35,228 |
| Lite, shared names | 317,544 | 35,984 | 318,020 | 36,504 | 318,064 | 36,432 |

Lite against full (default posts): WOFF2 -18,820 / -19,028 / -19,436 B; TTF -131,480 B.

### 1.3 WOFF2 noise: read small deltas loosely

WOFF2 is one Brotli stream over all tables. Changing the name table's description by 1 to 4 bytes (nothing else)
moves the Regular WOFF2 by +136, +180, +496 and +536 B (MEASURED; the shipped 58,228 B is the lowest of the five
alignments). Any WOFF2 delta below about 500 B in the tables below is inside that noise; TTF deltas are exact.
The D-log already says "read that figure loosely" for the same reason.

## 2. B: glyph names

### 2.1 What relies on glyph names (survey)

Shaping never reads names. Everything below reads them to decode results:

| Place | Reads names how | Change made (all in this branch) |
|---|---|---|
| `src/constants.py` `internal_glyph_name` | strips `uniXXXX.` | new `load_glyph_id_names`, `glyph_name_for_id`, `resolve_glyph_name`, `glyph_ids_path` |
| `tests/testlib.py` `HarfBuzzShaper` | `glyph_to_string(id)` per ID | uses the ID map when present |
| `tests/testlib.py` `open_font` | `setGlyphOrder` from post names | uses the ID map when present (`id_names=` for file objects) |
| `tests/testlib.py` `shape_with_cli` | hb-shape prints names | `--no-glyph-names`, then IDs through the map |
| `tests/test_coretext.py` + `tests/coretext/ctbatch.swift` | `CGFont.name(for:)` | env `GLYPHCALC_GLYPH_IDS` makes ctbatch print `gid<N>` |
| `tests/outline_decoder.py` | `setGlyphOrder` for the cmap lookup only (it decodes by outline) | ID map |
| `tests/test_outline_decoder.py` `IdShaper` | `glyph_to_string` | ID map |
| `tests/glyph_distinctness.py` | digit glyphs by name | ID map |
| `tests/test_invariants.py` | 4b post-name check, sanity shape | 4b has a name-free / shared form; sanity uses IDs |
| `docs/explainer/build/common.py` `Shaper` | `glyph_to_string` | ID map |
| `display.json` | keyed by internal name | unchanged: names are internal; the map takes IDs to them |
| `tests/test_abort_engines.py`, `test_abort_safety.py`, `test_canary.py`, `test_hb_versions.py`, `test_coverage.py`, `browser/*.py`, `measure_sanitizer_budget.py` | all go through `HarfBuzzShaper`, `open_font` or `shape_with_cli` (test_coverage via `open_font`); `measure_sanitizer_budget.canary_computes` and `test_hb_versions` print names from raw hb calls | NOT converted (not run on the name-free fonts); they need the same one-line `glyph_name_for_id` change when v3.1 ships a name-reduced font (ESTIMATE: under 20 lines) |
| `tests/test_pdf_text.py` | none (reads the PDF) | none; it is the guard for this change |

The map is `<font>.glyphids.json` (`{"glyph_names_by_id": [...]}`, 4,005 names, 35 KB, never shipped), written next to
the font by `build_font.py --post-format 3|shared --output-dir DIR`. It is found by the font's path stem, so it works
for `.ttf` and `.woff2`. For the "tested font IS the shipped font" rule: the shipped file is the same bytes the tests
open; only the translation table (glyph ID to internal name) lives beside it.

### 2.2 Proof that nothing but `post` changed (MEASURED)

- Raw table comparison, post-format-3 and shared builds against the default build, all three styles: **every table is
  byte-identical except `post` and the `head.checkSumAdjustment`**. So GSUB, GDEF, glyf, loca, cmap, hmtx, vmtx, name,
  OS/2, COLR/CPAL (LCD) are the same bytes.
- `test_harfbuzz.py --exhaustive` (HarfBuzz 15.0 uharfbuzz plus hb-shape CLI, through the ID map):

  | Font | Result |
  |---|---|
  | post 3, Regular | 471,988 / 471,988, 0 aborts (committed run on the default font: 471,988) |
  | post 3, Strict | 472,033 / 472,033, 0 aborts |
  | shared, Regular | 471,988 / 471,988, 0 aborts |
  | shared, Strict | 472,033 / 472,033, 0 aborts |
  | Lite shared, Regular (600 cases per operator, not exhaustive) | 100,177 / 100,177 |

- `test_coretext.py` (Apple CoreText, Regular): post 3 and shared both **3,580 / 3,580**, 3,571 / 3,571 glyph streams
  identical to HarfBuzz; same numbers as the committed report on the default font.
- `test_outline_decoder.py` on post 3 (both styles, every subset font, barred-digit check): **0 failures**.
- `test_invariants.py --skip-sanitizer` on shared: **384 / 384**. (The sanitizer check was not run on name-reduced
  fonts.)
- `browser/run_browsers.py` (Chrome, Firefox, WebKit; Safari not run) on the shared fonts: Chrome 114/114, Firefox
  112/112, WebKit 103/103, the same known-limitation lists as the committed `browsers.json`. This also shows that the
  browsers' sanitizer accepts a post table with repeated names.

### 2.3 PDF text (the risk) (MEASURED)

`tests/test_pdf_text.py --font-dir DIR` (Chrome Skia PDF, WebKit `createPDF`, Firefox print, PDFKit cross-check):

| Fonts | Chrome | WebKit | Firefox | PDFKit |
|---|---|---|---|---|
| default (committed) | all equal | all equal | all equal | all equal |
| **post format 3** | 31/31, 21/21 | **10/31, 7/21** | **10/31, 7/21** | **0/31, 0/21** |
| **shared names** | 31/31, 21/21 | **31/31, 21/21** | **31/31, 21/21** | **31/31, 21/21** |

Post format 3 gives 178 mismatches: Quartz builds ToUnicode from the cmap and the post names, so the unnamed hidden
glyphs extract as garbage, and typed text such as `129+871=` copies as `!"#$$$$$$$$$%&'!$$$$$$$$$`. Chrome is fine because
it writes ActualText. That is exactly the bug D49 C-1 fixed, so **post format 3 must not ship** unless Safari and
Firefox-on-macOS PDF/copy are declared out of scope.

Shared names keep the whole fix: Quartz reads the part of the name before the dot (`uni0031.aP1` and `uni0031` are the
same character to it), the filler is still `uni0020`, and a drawn result still never enters the text layer.

### 2.4 Other risks

- **Font Book / macOS font validation: not run (ESTIMATE).** CoreText shapes and draws both fonts (3,580 cases). The
  shared post table repeats names (`uni0020` about 3,400 times), which the post spec asks to be unique; no consumer
  tested minds (HarfBuzz, fontTools, FreeType via Chrome and Firefox, CoreText, Quartz PDF, OTS in three browsers), but
  Font Book's "Validate Font" and Windows' font validator may warn. Check them once before v3.1 ships.
- **Fonts with duplicate post names read in fontTools** come out as `uni0020#1592`, so any external script that maps
  glyph names back to the build must use the ID map (done in this repo).
- **Stack traces and subsetting:** `pyftsubset` and hb-subset keep working (the canary subset tests use outlines).
  Subsetted copies lose the names, which is the same as before.
- **CoreText names:** CoreText prints names only through `CGFont`; the harness now asks for IDs.

## 3. C: other tables

All rows are on the **default Regular** font (491,608 B TTF, 58,228 B WOFF2), changed with fontTools after the build
unless stated. WOFF2 is "p0 / median over five alignments" (section 1.3).

### 3.1 vhea + vmtx

History: added by RT4-C fix C-7 (D49, commit 3b417a3, branch rt4c-fix). Without them `12+30=` at 40 px in
`writing-mode: vertical-rl` is **7,040 px tall instead of 320 px**, with the result far below the `=`, because every
hidden glyph gets a full vertical advance. Chrome and Firefox are fixed by it; WebKit draws this font sideways in
upright vertical text regardless.

| Change | Behaviour | TTF | WOFF2 (default Regular) | WOFF2 (shared, R / S / L) |
|---|---|---:|---:|---:|
| drop vhea + vmtx | reverts D49 C-7 (vertical text blows up) | -15,904 B | 57,600 (p0, -628 B), median -648 B | -712 / -552 / -572 B |

MEASURED. Lite: -13,708 B TTF, -440 / -796 / -832 B WOFF2. The vmtx table is 15,834 B and 2,458 of its 4,005 entries
are 0, which is why it compresses to about 0.6 KB. **Recommendation: keep.** It protects a documented fix for 1 % of
size; vertical Latin text with GlyphCalc is rare, but the failure is a 22x layout blow-up.

### 3.2 glyf

MEASURED on Regular (glyf 77,672 B, loca 8,012 B, 4,005 glyphs):

| Class | Glyphs | glyf bytes |
|---|---:|---:|
| simple outline, reached by the cmap | 569 | 59,954 |
| simple outline, hidden | 17 | 1,870 |
| composite, hidden | 962 | 15,848 |
| empty (3 cmap, 2,454 hidden) | 2,457 | 0 |

- Hidden glyphs hold 17,718 B (23 % of glyf). The 962 hidden composites are already composites (16.5 B each); the
  2,457 empty glyphs already cost 0 B in glyf (2 B each in loca, 4 B in hmtx, 4 B in vmtx). **Nothing to gain from
  making hidden glyphs empty or composite: they already are.**
- Visible outlines: 586 simple glyphs, 519 distinct outlines. 44 groups share one outline (Latin, Greek and Cyrillic
  homoglyphs: `M`, `U+216F`, `U+039C`, `U+041C`; `O`, `U+039F`, `U+041E`; and so on): 67 extra glyphs, 6,560 B.
  Turning each extra into a one-component composite (offset 0, same outline after decomposition):

  | Change | Behaviour | TTF | WOFF2 default (p0 / min / median) | WOFF2 shared (R / S / L) |
  |---|---|---:|---:|---:|
  | duplicate outlines as composites | none (rendering identical; outline decoder decomposes) | -5,488 B | 58,556 / 58,216 / 58,428 (+328 / -12 / +20) | -232 / -24 / -104 B |

  **About zero for the web font** (the duplicate coordinates already compress against each other in the WOFF2 glyf
  transform). It only shaves the TTF. Not recommended; also, the build's glyf generation would need a change in
  `glyph_inventory`, outside this task. Not tested against the outline decoder (a decomposing pen should give the same
  signature; ESTIMATE).

### 3.3 cmap

Subtables on Regular: (0,3) format 4, 652 entries; (3,1) format 4, 652 entries (same bytes, stored once); (3,10)
format 12, 798 entries in 332 groups. Total 5,110 B; the format 12 subtable is 3,984 B of it (the RT7 fix mapped the 96
TAG characters U+E0020..E007F one group each, because format 12 cannot say "many characters, one glyph", and 50
math digits U+1D7CE.. one group each).

| Change | Behaviour | TTF | WOFF2 default (p0 / min / median) | WOFF2 shared (R / S / L) |
|---|---|---:|---:|---:|
| (3,10) format 13 many-to-one (as written by fontTools) | non-standard: Windows wants format 12 for (3,10); OTS support not verified | **+2,976 B (bigger: fontTools does not merge runs)** | 59,348 | not run |
| (3,10) format 13 with the 96 TAG chars merged by hand | same | about -1,140 B (ESTIMATE: 95 groups x 12 B) | under -100 B (ESTIMATE: the groups are sequential and compress to almost nothing) | n/a |
| keep only (3,10) format 12 | legacy GDI/Office and older tools that look for (3,1) lose the font's cmap; browsers and CoreText fine (tested below) | -1,100 B | 57,840 / 57,820 / 57,844 (-388 / -408 / -564) | -812 / -872 / -680 B |
| drop (0,3) only | none known | -8 B | +312 (noise) | n/a |

**Format 13 does not pay: the many-to-one group saves only the 95 TAG groups (1.1 KB raw, almost nothing
compressed), and it is not a valid (3,10) subtable format for Windows.** Keeping only (3,10) is real (about 0.6-0.8
KB WOFF2) and the browsers accept it (section 4), but it is the one change that can hurt a non-web consumer.
**Recommendation: do not, unless the font is web-only; if so, take it with section 4's "best" row.**

### 3.4 hmtx, vmtx and glyph order (extra, not asked)

Advances: 2,458 glyphs advance 0, 1,501 advance 600, 46 advance 1000. hmtx and vmtx are 15,834 B each because all 4,005
glyphs are long metrics (the 94 trailing glyphs share one advance, so the usual short-form trick saves almost nothing).
If every glyph with an advance sat first (`build_font.py --glyph-order advance`, new, off by default), the trailing
2,457 zero-advance glyphs would need only the 2-byte left side bearing:

| Change | TTF | WOFF2 Regular | note |
|---|---:|---:|---|
| `--glyph-order advance` | -8,120 B (483,488) | **58,452 (+224 B)** | GSUB +1,302 B: coverage tables no longer fall in long runs |

MEASURED. **Rejected: smaller TTF, larger WOFF2.** (It also makes glyph order differ from the inventory the tests
zip against, so 4b-style checks would need the ID map.) The flag stays in `build_font.py` as a documented experiment.

## 4. Combined (MEASURED; fontTools post-processing on the built fonts)

WOFF2 figures carry the +-500 B alignment noise of section 1.3. "best" applies: shared names (B2) + drop vhea/vmtx +
duplicate outlines as composites + keep only (3,10). "no names" is the same with post format 3 instead of B2.

| Row | Regular TTF / WOFF2 | Strict TTF / WOFF2 | LCD TTF / WOFF2 | Behaviour risk |
|---|---:|---:|---:|---|
| Full, default | 491,608 / 58,228 | 492,104 / 58,500 | 492,176 / 58,792 | none |
| **Full + B2 shared names (recommended)** | 439,412 / 54,500 | 439,908 / 54,656 | 439,980 / 54,588 | repeated post names (Font Book unchecked) |
| Full + B2 + composites + (3,10) only (keeps vmtx) | 432,824 / 53,836 | 433,320 / 53,896 | 433,392 / 53,764 | + non-web consumers with (3,1) |
| **Full best** (B2 + all C) | 416,920 / 53,284 | 417,416 / 52,996 | 417,488 / 53,436 | + vertical text (D49 C-7) reverted |
| Full best with no names (breaks PDF) | 404,532 / 52,124 | 405,028 / 52,348 | 405,100 / 52,468 | + PDF text broken on Safari/Firefox |
| Lite, default | 360,128 / 39,408 | 360,604 / 39,472 | 360,648 / 39,356 | division by a one-digit divisor only |
| **Lite + B2 shared names (recommended)** | 317,544 / 35,984 | 318,020 / 36,504 | 318,064 / 36,432 | as B2 |
| Lite + B2 + composites + (3,10) only | 310,956 / 35,544 | 311,432 / 35,552 | 311,476 / 35,640 | as above |
| **Lite best** (B2 + all C) | 297,248 / 34,992 | 297,724 / 34,996 | 297,768 / 35,156 | as above, vertical text reverted |
| Lite best with no names (breaks PDF) | 286,048 / 34,000 | 286,524 / 34,056 | 286,568 / 34,224 | PDF broken |

The "full best" font passes Chrome 114/114, Firefox 112/112 and WebKit 103/103 in `run_browsers.py` (it loads, the
sanitizer accepts it, the width checks pass). It was not run through HarfBuzz or the PDF test as a separate font: the
GSUB bytes are the same as in the tested shared font, and the PDF test passed on the shared font; the composites and the
cmap trim were checked only by the browser run (so, for the best row, PDF text and CoreText are ESTIMATE).

What the whole non-GSUB lever is worth: about **-3.7 KB (6.4 %)** for the recommended full row; **-5.0 KB (8.5 %)** for the
best full row; and the font is **GSUB-dominated** (WOFF2 without GSUB is 19.8 KB; the post names are about a quarter of that). The
real size lever is still GSUB compaction (`v3-compact`) and Lite.

## 5. Recommendation for v3.1

1. **Ship shared post names (B2) in both full and Lite.** -3.7 to -4.2 KB WOFF2 on full (6-7 %), -3.4 to -3.9 KB on
   Lite, no behaviour change measured (HarfBuzz exhaustive, CoreText, outline decoder, invariants, three browsers, PDF
   text on four legs). Cost: a glyph-ID map (`<font>.glyphids.json`, build artefact, not shipped) and the harness
   changes already made here; the remaining not-converted test files (section 2.1) need the same one-line change.
   Before shipping: run Font Book "Validate Font" and a Windows font validator once on the repeated names; if either
   objects, make each name unique with a short suffix (`uni0020.1`, `uni0020.2`... costs part of the saving: about
   +1.5 KB WOFF2, ESTIMATE) and keep the ID map.
2. **Do not ship post format 3** (PDF text from Safari and Firefox on macOS broken, 178 mismatches).
3. **Keep vhea/vmtx**; **do not** convert duplicate outlines to composites (about 0 WOFF2); **do not** touch the
   cmap unless web-only is declared (then keeping only the (3,10) subtable is another -0.6 to -0.8 KB).
4. **Reordering glyphs by advance and cmap format 13 are rejected** (WOFF2 grows; non-standard).
5. **Lite:** ship `--div-digits 0` (WOFF2 39,408 B Regular, 35,984 B with B2) as an option for pages that only divide
   by one digit; it is 18.8 KB smaller than the full font (a larger saving than everything above together).
6. Re-measure after `v3-compact` lands: B2 is about -4 KB on any GSUB size, so its share grows as GSUB shrinks.

## 6. Reproduce

```
SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --output-dir DIR --post-format shared      # B2
SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --output-dir DIR --post-format 3           # B1
SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --div-digits 0 --variant-name Lite --output-dir DIR [--post-format shared]
SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --output-dir DIR --glyph-order advance --boundary loose   # experiment
python3 glyphcalc/tests/test_pdf_text.py --font-dir DIR
# any tool: GLYPHCALC_TIERS_DIR=DIR with files renamed GlyphCalcTiers-<style>.* (ttf, woff2, display.json, fea, stats.json, glyphids.json)
```

Files changed: `glyphcalc/src/build_font.py` (`--post-format`, `--glyph-order`, `apply_no_names`, `apply_shared_names`,
`shared_post_table`), `glyphcalc/src/constants.py` (ID-map helpers and constants), `glyphcalc/tests/testlib.py`,
`test_coretext.py`, `coretext/ctbatch.swift`, `outline_decoder.py`, `test_outline_decoder.py`, `glyph_distinctness.py`,
`test_invariants.py`, `docs/explainer/build/common.py`.
