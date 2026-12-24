# RT7 fix: hidden default-ignorables (F1) and the host-rule corrections

- **Target:** `v3-rc` at 8f0acb4 (v3.0 RC with the K = 2 division grid), branch `rt7-fix`. The red team report is
  `research/RT7-rc.md` (branch `rt7-rc`, de873e0); its scripts are in `research/artifacts/rt7/` there.
- **Fixed:** F1 (WRONG on every HarfBuzz). **Documented:** F2 to F10 (`glyphcalc/README.md` host rules 2, 6, 7, 9 and
  Known limits; `docs/versions/v3.md` §2.9). **Left as is:** F9 (cosmetic).
- Scripts of this note: `research/artifacts/rt7-fix/hidden_sweep.py` (uharfbuzz, every covered character at every
  position, judged by the Oracle and by hand) and `research/artifacts/rt7-fix/ct_hidden.py` (CoreText, before and
  after). Both import RT7's helpers (`rt7lib.py`, `engines_rt7.py`, `ct_rt7.py`), which are on branch `rt7-rc`
  only: run `git checkout origin/rt7-rc -- research/artifacts/rt7` first. Results are in
  `research/artifacts/rt7-fix/results/`. Fonts built with `SOURCE_DATE_EPOCH=1798000000`.

## 1. Which characters HarfBuzz hides but does not skip

Read in the HarfBuzz sources 2.6.4, 3.4.0, 11.0.0, 14.2.1 and 15.2.0 (`hb-unicode.hh` `is_default_ignorable`,
`hb-ot-layout.hh` `_hb_glyph_info_set_unicode_props`, `hb-ot-layout-gsubgpos.hh` `may_skip`, `hb-ot-shape.cc`
`hb_ot_hide_default_ignorables`, `hb-ot-shape-normalize.cc`). The 8.0.0 tree in the scratch directory holds only
`hb-buffer.*`, so 8.0.0 is covered by measurement (RT7's sweep: identical to its neighbours), not by reading.

A character is *hidden* when it is default-ignorable AND in HarfBuzz's hidden list. GSUB matching skips a
default-ignorable only if it is not hidden (2.6.4 and 3.4.0: `_hb_glyph_info_is_default_ignorable_and_not_hidden`;
11.0.0 and later: `ignore_hidden` is set for GPOS only, so GSUB still never skips a hidden glyph). After shaping,
every default-ignorable glyph that no lookup substituted is replaced by the space glyph with zero advance, hidden or
not. So a hidden character that the font does not cover is `.notdef` in GSUB (a boundary) and invisible on screen.

| HarfBuzz | `is_default_ignorable` near U+180B | hidden list | hidden and not skipped |
|---|---|---|---|
| 2.6.4 | U+180B..U+180E | U+180B..U+180D, U+E0020..U+E007F, CGJ | U+180B..U+180D, U+E0020..U+E007F, CGJ* |
| 3.4.0, 11.0.0, 14.2.1 | U+180B..U+180E | U+180B..U+180D and U+180F, U+E0020..U+E007F, CGJ | the same as 2.6.4: U+180F is in the list but not default-ignorable, so it is never hidden |
| 15.2.0 | U+180B..U+180F | as 3.4.0 | U+180B..U+180D, **U+180F**, U+E0020..U+E007F, CGJ* |

\* CGJ (U+034F) is unhidden again in normalization when it blocks no reordering (2.6.4: `cc(previous) <= cc(next)`;
15.2.0: `cc(next) == 0` or that), which is the case between digits. The font has covered CGJ with its
combining-mark glyph since RT4, and RT7 measured `1234\u034f5678+1=` to show nothing.

Before 15.2.0, U+180F is an ordinary mark (GC Mn, not default-ignorable): uncovered, it was a `.notdef` box. The
other entries in 15.2.0's hidden code (AAT-deleted glyphs) apply to `morx` fonts only. U+180E, LANGUAGE TAG
(U+E0001), the variation selectors and the rest of U+E0000..U+E0FFF are default-ignorable and not hidden on every
version: skipped, so the Oracle already treats them as transparent.

**Covered set** (`constants.HIDDEN_IGNORABLE_CHARS`): U+180B..U+180D, U+180F, U+E0020..U+E007F (100 code points), all
mapped through the cmap to one glyph `hiddenignorable` with no outline and no advance. It is a bad predecessor of A
(`BAD_PREDECESSOR_RAW_GLYPHS`) and, being covered, in every class built from the cmap (the `=` guard
`GUARD_VISIBLE`, `NOT_WORD_START`, `ANY_GLYPH`), like VS16 since 459bfda. No lookup, subtable or rule was added.

**Oracle and decoders** (`tests/testlib.py`): the Oracle reads coverage from the cmap, so it treats the 100 code
points as inert with no change. `DEFAULT_IGNORABLE_RANGES` now ends the Mongolian range at U+180F (15.2.0's range;
RT7 noted that U+180F was missing, so the Oracle agreed with the font on `1234\u180f5678+1=5679` and RT7's counts
missed it). The shared glyph decodes as the typed character (`SOURCE_CHARACTER_GLYPHS`, like the space glyph); the
outline decoder already reads an empty cmap glyph that way.

## 2. Before and after

Sizes (Regular; `build/*.stats.json`):

| | glyphs | lookups | subtables | rules | GSUB | TTF | WOFF2 |
|---|---|---|---|---|---|---|---|
| before (8f0acb4) | 4,004 | 163 | 2,042 (Strict 2,045) | 3,257 | 303,166 B | 490,356 B | 58,100 B |
| after | 4,005 | 163 | 2,042 (Strict 2,045) | 3,257 | 303,168 B | 491,608 B | 58,228 B |

Strict: TTF +1,256 B, WOFF2 +252 B; LCD: TTF +1,252 B, WOFF2 +472 B. Almost all of the TTF cost is the cmap's
format 12 subtable, one 12-byte group per TAG character (a group maps consecutive code points to consecutive glyph
IDs, and here all map to one glyph). `measure_sanitizer_budget.py` on both styles: 8 full walks fit, 12.46% /
12.48% of the subtable cap, the same as before.

**RT7's F1 sweep** (`engines_rt7.py --pieces hidden`: TAG SPACE, TAG DIGIT ONE, TAG SMALL A, CANCEL TAG, LANGUAGE TAG,
FVS1, FVS3, FVS4 and the two Hangul fillers at every position of 21 base lines):

| | RT7 (before, Oracle without U+180F) | after |
|---|---|---|
| Regular, each of 2.6.4, 3.4.0, 14.2.1, 15.2.0 | 636 / 2,550 WRONG | 0 / 2,550 WRONG, 0 FALSE_MARK, 0 MISLEADING |
| Strict, each engine | 18 / 2,550 WRONG | 0 / 2,540 WRONG, 0 FALSE_MARK, 0 MISLEADING |

**Every covered character, uharfbuzz** (`hidden_sweep.py`: all 100 covered code points plus LANGUAGE TAG, U+180E, the
two Hangul fillers and CGJ, at every position of RT7's 21 base lines and three division lines, `1000/37=`,
`1/97=`, `1000/37= 2+2=5`). "Hand" reads the drawn line without the invisible characters and counts a result
that the Oracle would not draw on the line as seen (a missing result is fail-closed):

| | lines | Oracle mismatches | hand WRONG-looking |
|---|---|---|---|
| Regular before | 29,925 | 12,900 | 11,202 |
| Regular after | 29,925 | 0 | 402 |
| Strict before | 29,820 | 200 | 602 |
| Strict after | 29,820 | 0 | 402 |

The 402 lines left per style are one form: an invisible covered character beside the space between `=` and a
written answer, `2+2=X 5` and `2+2= X5` (and the same after `1000/37=`), for every X of the covered set and CGJ. VS16
does the same (`2+2=\ufe0f 5` shows `2+2=4 5`). Before the fix the hidden ones did it too, uncovered. The font sees a
visible glyph there, and the Oracle agrees with it; fixing it would need the `=` guard to look through these glyphs
(new TAG rules or a mark-filtered guard pass), which the subtable budget and the scope of this fix did not allow.
Documented in the README (Known limits).

Hand-written suite `rt7` (`tests/rt7_cases.py`, 27 cases, both styles, in `test_harfbuzz`): the RT7 F1 lines
(`123\U000e00204+1=`, `1\U000e0031000/7=`, `1234\u180b5678+1=` and FVS2 to FVS4, `2+2=\u180b5`,
`=2+2=\U000e00315`), the division lines `1\u180b000/37=`, `1/9\u180b7=`, `1000/3\U000e00317=` (no result), a hidden
character before A, in B, between B and `=`, after the answer, and LANGUAGE TAG (skipped, so
`1234\U000e00015678+1=` computes 12345679 in Regular, as drawn). `test_coretext` filters out every line with a
default-ignorable (CoreText drops some of them), so it gets none of these; `ct_hidden.py` covers CoreText.

**CoreText** (`ct_hidden.py`, 227 lines per style: `1234X5678+1=` and `2+2=X5` for all 100 code points and the 27
hand-written cases):

| | lines that split | lines with a result |
|---|---|---|
| Regular before | 102 | 124 |
| Regular after | 0 | 66 |
| Strict before | 102 | 74 |
| Strict after | 0 | 65 |

Before, CoreText took FVS1 to FVS4, the TAG digits, the TAG small letters and CANCEL TAG from a fallback font and
computed the tail (`1234\u180b5678+1=` showed `5679`, `=2+2=\U000e00315` showed `=2+2=45`). After, none splits.
The results left are all correct for what is drawn: CoreText drops the TAG space, the TAG capitals and the TAG
punctuation before shaping (the font never sees them), so `1234\U000e00205678+1=` computes `12345679` on
`12345678+1=`, as drawn; HarfBuzz shows nothing there. `2+2=X5` shows nothing for all 100.

`2+2=\u180b5` shows nothing in both fonts on HarfBuzz 2.6.4, 3.4.0, 14.2.1, 15.2.0, uharfbuzz and CoreText.

## 3. Checks

On `rt7-fix` (fonts built here; single steps, not `run_all.sh`). No harness change was needed: the invariants
inventory and the coverage model read the new glyph from the cmap and the classes.

| check | Regular | Strict |
|---|---|---|
| `test_invariants.py` (with the sanitizer) | 393 / 393 (all three fonts) | |
| `measure_sanitizer_budget.py` | 2,042 subtables, 12.46%, 8 walks fit | 2,045, 12.48%, 8 |
| `test_harfbuzz.py --exhaustive` | 471,988 / 471,988, 0 aborts (`rt7` 27 / 27); `=?` 2,025 = 2,025, 0 mismatches | 472,033 / 472,033, 0 aborts (`rt7` 27 / 27); `=?` 1,835 = 1,835 |
| `test_coretext.py` | 3,580 / 3,580, streams 3,571 / 3,571, worst growth 59.6× | 3,580 / 3,580, 3,571 / 3,571, 49.83× |
| `test_outline_decoder.py` | 61,252 / 61,252, 0 failures in all | 61,289 / 61,289 |
| `test_canary.py` | OK (all paths, three fonts) | |
| `test_abort_safety.py` | 16,714 aborted, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK | 16,660, 0, 0, 0 |
| `test_coverage.py` | 20,237 / 20,237 reachable, 6,412 unreachable, 0 failures | the same |

## 4. What is documented, not fixed

| RT7 | where | what the docs now say |
|---|---|---|
| F2 | README glyph list, Known limits | the keycap fix holds in HarfBuzz apps, WebKit and CoreText, not in Chrome and Firefox on macOS (emoji fallback) |
| F3 | host rule 9, Known limits table | per host, the invisible characters that split a number; a split inside an operand can draw a wrong-looking number in Regular; Strict holds |
| F4 | host rules 2 and 9, table | Strict does not hold against a written answer after a split character; rule 2 no longer advises a no-break space (Firefox splits at it and both fonts compute `2+2=\u00a05`); an ordinary space or U+202F held in every host measured |
| F3 (WJ) | Known limits | WJ is fail-closed only inside a decimal; in an integer Firefox and WebKit compute the tail |
| F5, F6, F7 | `=?` gaps | a split can add `=?` beside a written answer or lose it; CoreText over 10,240 UTF-16 units shows a bare `=` |
| F8 | host rules 2 and 7 | RTL without isolation and a wrapped line lose results and the `=?`; isolating the whole line with an Arabic word is not enough |
| F9 | Known limits | HarfBuzz 2.6.4 skips VS16 in matching (cosmetic: the line reads correctly) |
| F10 | host rule 6 | Quartz PDFs drop skin tones (WebKit, Firefox) and VS16 (Firefox) from the text layer |

The browser tables are RT7's measurements on the RC before this fix; they were not re-run. The fix only covers
characters that HarfBuzz keeps in one run, so it cannot add a split.
