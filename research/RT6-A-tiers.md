# RT6-A: attack on the v3 tiered rods (red team round 6, attacker A)

- **Target:** branch `v3-tiers` at `d1654fc` (main v2.1 merged), built with
  `SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --tier1-digits 20 --output-dir DIR`
  (family "GlyphCalc Tiers": 3,405 glyphs, GSUB 189,224 B for Regular, the same sizes as research/v3-tiers-v2.md §6.7).
- **Reference:** main's shipped v2.1 fonts (`glyphcalc/fonts/GlyphCalc-{Regular,Strict,LCD}.ttf`). The differential checks (uharfbuzz,
  the six probes, CoreText, Firefox, WebKit, PDF) shape each line with BOTH fonts, so a difference that the tiers
  bring shows up as "differs from main".
- **Branch:** `rt6-tiers`. Scripts: `research/artifacts/rt6/attack_tiers.py` (checks `oracle`, `decimal`, `sweep`,
  `engines`, `lencap`, `expandcaps`, `cgj`, `coretext`, `split`, `glyphs`), `browser_tiers.py` (Firefox and WebKit), `pdf_tiers.py`
  (PDF text layer). Raw results are in `research/artifacts/rt6/results/`.
- **Engines:** uharfbuzz 15.0.0 (in process); the real-engine probes `rt4probe-{2.6.4,3.4.0,8.0.0,11.0.0,14.2.1,15.2.0}`
  from the main checkout (`GLYPHCALC_ABORT_PROBES_DIR`); macOS CoreText (ctbatch); Playwright Firefox and WebKit.
- **Constraints kept:** no change to `glyphcalc/src` or `glyphcalc/tests`; `run_all.sh` not run; at most 3 processes.

**Promise under attack:** an expression shows its correct result, nothing, or (HarfBuzz ≥ 15.2 only) pending blocks
followed by the true last digits; text that is not an expression never computes.

## Summary

**No WRONG and no MISREAD that the tiers cause.** In every differential check the tiers font showed exactly what main's
v2.1 font shows, line for line, except one HarfBuzz 2.6.4 packed line where main blanks over the 2.x output cap and the tiers font
shows the correct results (the improvement §6.2 claims).

The findings below were all found while attacking the tiers font, but **every one of them is the same in main's v2.1
font**. They are reported because the target must meet the promise, not because the tiers broke it. None needs a
change to the tier mechanism.

| # | Finding | Engine | Font | Severity | New with tiers? |
|---|---|---|---|---|---|
| A1 | Run splits in Regular compute the piece after the split: Firefox splits at ZWSP, so `1​2345678901234567890123456789+1=` (U+200B after the first `1`) draws `…=2345678901234567890123456790`. This is the documented run-split class (README host rules, D54). Strict shows nothing there | Firefox (Playwright build), WebKit; simulated for NBSP, ZWSP, SHY | Regular | WRONG-looking (documented limit) | no: tiers = main on 308 browser lines × 2 browsers and 252 simulated splits |
| A2 | An uncovered combining keycap U+20E3 inside an operand starts a new operand: `12⃣22222222222222222223+1=` shows `…=22222222222222222224`. On CoreText `2⃣` is drawn as the emoji keycap 2 (Apple Color Emoji), so a reader sees a boxed 2 inside the number. This is the RT5-A2 class (an uncovered character is a valid left boundary in Regular) | CoreText, every HarfBuzz version (the oracle agrees with the font) | Regular (Strict: nothing) | WRONG-looking, low likelihood (pre-existing ORACLE-GAP) | no: CoreText and uharfbuzz tiers = main |
| A3 | HarfBuzz 2.6.4 skips CGJ (U+034F) inside an operand and computes, e.g. `1͏222222222222222222223+1=` shows `…=1222222222222222222224`; 3.4.0 and later show nothing, as the oracle says. The 2.6.4 result is the correct sum of the visible digits in all 45/45 lines per style, so it only looks like a WRONG to the classifier | HarfBuzz 2.6.4 | both | COSMETIC (engine inconsistency, correct-looking) | no: tiers = main |
| A4 | Strict with an ARABIC LETTER MARK (U+061C) inside an expression shows nothing on every engine (HarfBuzz guesses the Arabic script, and Strict never computes in a right-to-left script run, D41). The oracle computes these lines | all HarfBuzz versions | Strict | COSMETIC (fail-closed; oracle gap) | no: tiers = main |
| A5 | CoreText shows no result anywhere in a 25,000-character line of 1,000 long sums (`100000000000000000000+1=` × 1,000). CoreText returned 24,999 glyphs, so it did not shape the line at all. Its growth would have been 8.5×, far under the 128× cap, so this is a different CoreText limit. The 300-sum line computes | CoreText | both | COSMETIC (fail-closed) | no: main also shows nothing |
| A6 | PDFKit's text extraction (the cross-check of `test_pdf_text`) cuts two long Regular lines into pieces on WebKit and Firefox PDFs: `total -555555555555555555555.25+1= ok` and `1+1= 100000000000000000000-1= 22/7=`. The primary ToUnicode / ActualText layer is exact (31 / 31) | WebKit, Firefox print to PDF; read with PDFKit | Regular | COSMETIC (copy-paste in Preview may split the line) | no: main's fonts give the same 29 / 31 |
| A7 | Evidence gap in the abort argument (§3, §6.5): the HarfBuzz budget can never cut inside EXPAND or UNHIDE on 2.6.4 to 11.0.0 (they make no nested call) or on 14.2.1 (they are charged no ops; 0 of the 144,364 cuts there landed in them). On those engines only the output cap (max_len) can stop the shaping inside EXPAND. §3 point 1 argues the case without saying so. This round swept that path: 4,374 shapings stopped inside EXPAND by max_len (their output still holds `ovf1`), all no result, 0 WRONG, 0 pending | 2.6.4 to 14.2.1 | both | DOC (the claim holds) | yes (doc only) |

No finding needs a fix in the tier mechanism. A1 and A2 are pre-existing Regular limits (Strict is safe in both);
A3 to A6 are fail-closed, correct-looking or text-extraction only.

## Findings in detail

### A1. Run splits (pre-existing, documented)

- **Reproduce:** `python3 research/artifacts/rt6/browser_tiers.py` (Playwright Firefox and WebKit, with
  `RT5_PYTHON`'s venv: the default Python's Playwright 1.55 expects a Firefox build that is not installed).
  `python3 research/artifacts/rt6/attack_tiers.py split` simulates the splits (each piece shaped alone).
- **Example:** Firefox, Regular, `1` U+200B `2345678901234567890123456789+1=` draws 60 cells: the 28-digit piece after the ZWSP
  computes on its own (`…=2345678901234567890123456790`). The oracle (no split) expects 61 cells.
- **Tier question answered:** a piece of 20 digits or fewer does use the short tier, and a longer piece uses the long
  tier, and each piece shows exactly what main shows. Counts:
  - Firefox 308 lines, WebKit 308 lines: tiers ≠ main in **0**.
  - Tiers ≠ oracle: Firefox 102, WebKit 188. All of these are the same in main's font. Every Strict mismatch is
    "fewer cells" (no result).
  - Simulated splits: 126 lines per style (NBSP, ZWSP, SHY at operand positions 1 to 28, signed tails, `Total:`
    prefixes): tiers ≠ main in **0**. Regular shows 90 WRONG-looking pieces (the documented class); Strict shows 0.
- **Severity:** WRONG-looking in Regular, already a documented host limit (README: "Firefox at no-break spaces and
  ZWSP, WebKit at elements, SHY and ZWSP"). Not new.

### A2. Combining keycap inside an operand (pre-existing, RT5-A2 class)

- **Reproduce:** `attack_tiers.py coretext` (group `interact`).
- **Example:** Regular, `12⃣22222222222222222223+1=`:
  - CoreText draws `1`, the emoji keycap `2⃣` (from the fallback font), then `22222222222222222223+1=22222222222222222224`.
  - HarfBuzz draws `.notdef` (a 600-unit box) for U+20E3 and the same result. That is what the oracle wants:
    U+20E3 is not in the cmap, and an uncovered character is a valid left boundary in Regular.
- **Counts:** 43 lines per style. In Regular each shows the tail's result; in Strict each shows nothing. The display
  decoder cannot name the fallback glyph, so the classifier reports these as WRONG; reading them by hand gives the
  severity above.
  - Tiers ≠ main: 0 (CoreText); uharfbuzz tiers ≠ main: 0.
- **Why report it:** on CoreText the keycap looks like a digit in a box, so `1 2⃣ 2222…3 + 1 = 2222…4` can read as a
  wrong sum. The cause is the RT5-A2 rule (uncovered character = boundary), not the tiers. Covering U+20E3 (or the
  whole Me/Mn range) as a blocker would close it. Likelihood is low.

### A3. CGJ on HarfBuzz 2.6.4 (pre-existing, cosmetic)

- **Reproduce:** `attack_tiers.py engines` (group `interact`).
- **Example:** `1` U+034F `222222222222222222223+1=` on 2.6.4 draws `1222222222222222222223+1=1222222222222222222224`.
  On 3.4.0 to 15.2.0 it draws no result, as the oracle says.
- **Why:** HarfBuzz 2.6.4 skips CGJ in context matching. Later versions treat it as a hidden default-ignorable and do
  not skip it. CGJ is in the font's cmap.
- **Check that it is not wrong** (`attack_tiers.py cgj`): for all 45 lines per style, the 2.6.4 output with the CGJ
  removed equals the oracle's rendering of the line without the CGJ.

### A4. Strict and U+061C (pre-existing, fail-closed)

- **Example:** ` =1` U+061C `222222222222222222223+1=` shows no result in Strict, on uharfbuzz 15.0.0 and on all
  six probes. The oracle expects the sum.
- **Counts:** 44 lines (uharfbuzz), 45 per probe version.
- **Why:** U+061C has the Arabic script property, so `guess_segment_properties` makes the run Arabic, and Strict
  registers an empty language system for right-to-left scripts (D41).
- **Severity:** fail-closed; the oracle does not model D41 for an otherwise script-less line. COSMETIC.

### A5. CoreText and a 25,000-character line (pre-existing, fail-closed)

- `attack_tiers.py coretext`, group `packed_ct`, shapes 16 packed lines per style. Units: `1+1=`,
  `100000000000000000000+1=`, `1+1+1+1=`, `-1.5+2=`; 10, 100, 300 and 1,000 copies each.
- 15 of 16 are correct. The 1,000 × `100000000000000000000+1=` line shows nothing in both fonts. ctbatch returned
  24,999 glyphs, so CoreText applied no substitution at all.
- Worst growth over all CoreText lines of this round: 13.25× for + / − (`1+1=`), 14.33× on a packed line with
  `×` units. Far under the 128× cap.

### A7. Which engines can cut inside EXPAND (doc gap)

- **Measured in the dense sweep** (cuts inside the tier lookups):

  | Engine | EXPAND | UNHIDE | FETCH_1L..4L |
  |---|---|---|---|
  | 2.6.4, 3.4.0, 8.0.0, 11.0.0 | 0 | 0 | 0 |
  | 14.2.1 | 0 | 0 | 61,628 per style |
  | 15.2.0 | 134 / 135 (Regular / Strict) | 285 / 290 | 63,735 / 63,755 |

- On ≤ 11.x the budget counts only nested calls, and EXPAND, UNHIDE and FETCH_tL make none. On 14.2.1 the Type 1
  and Type 2 tier lookups are charged no ops.
- §3 point 1 ("a cut inside EXPAND leaves `ovf1` …" on 12.0–15.1) and point 4 can therefore only be reached through
  the output cap on those engines.
- **Swept here (`lencap`):** every max_len from the input length to the final length, on 3 expanding lines and 1
  non-expanding line, 6 versions and 2 styles.
  - `expandcaps` (truncated fonts): the buffer is 73 glyphs before EXPAND and 213 after it for
    `100000000000000000000+1=`, so 140 of the swept caps of each expanding line lie inside EXPAND's growth.
  - HarfBuzz enforces max_len only when it reallocates, so not every such cap stops the shaping there. A shaping
    stopped inside EXPAND keeps `ovf1` in its output (EXPAND's output is dropped and no later forward lookup runs).
    The check counts exactly those.
  - Stopped inside EXPAND: Regular 354 per version on 2.6.4 to 11.0.0 and 364 on 14.2.1 and 15.2.0; Strict 354 and 407.
    That is 4,374 shapings in all.
  - Result: every one shows no result; 0 WRONG, 0 pending (`results/lencap.json`, `lencap.log`).
- **Suggested doc change:** say in §3 / §6.5 that EXPAND and UNHIDE cuts are reachable by the op budget only on
  ≥ 15.2, and by max_len everywhere, and cite a max_len sweep as evidence.

## What held (with counts)

The figures below are search sizes. None of them is exhaustive.

### 1. Correctness against the oracle and against main (uharfbuzz 15.0.0)

- **Method:** `attack_tiers.py oracle --count 100000` (seed 606). For every line:
  - the tiers font is compared with the oracle's rendering (`testlib.Oracle`, the font's own widths);
  - the tiers font is compared with main's v2.1 font, decoded the same way;
  - lines that contain a division are shaped again with `ss02` against the remainder-form oracle.
- **Corpus per style:**

  | Group | Lines | What |
  |---|---|---|
  | boundary | 1,728 | every pair of integer lengths from {1, 2, 18, 19, 20, 21, 22, 23, 40, 159, 160, 161} × `+ - −` × 4 digit forms (random, all nines, power of ten, leading zeros), random fractions of 0 / 1 / 8 digits, 30 % signed |
  | late | 1,500 | 3- and 4-operand chains over every length pattern from {1, 19, 20, 21, 22}, so the long operand is only the 3rd or the 4th in many of them; 2 random variants each (operators, sign, fraction, digit form) |
  | carry | 1,540 | 40 fixed lines (`99999999999999999999+1=`, `10^20−1`, `1−10^20`, `−(10^20−1)−1`, four 20-digit nines, 4 × 25·10^18 = 10^20, fraction carries into column 21, leading zeros up to 160 and 161 digits) + 1,500 random 2- to 4-operand splits of 10^19, 10^20 and 10^21 ± small d |
  | packed | 183 | 2 to 100 sums per line: short, long, chains, signed long, overflow (161 digits), `×`, `/`, decimal division, mixed in random order; short and long neighbours next to each other with ` `, `a`, `;`, tab |
  | interact | 981 (+200 with ss02) | long sums next to `×`, `*`, `/`, `÷`, 20-digit grids and decimal divisions; 19 marks, joiners and ignorables (U+0301, U+0308, U+20E3, U+0304, ZWJ, ZWNJ, WJ, SHY, CGJ, VS15, VS16, LRM, RLM, ZWSP, NBSP, NNBSP, THIN SPACE, BOM, ALM) at 8 to 12 positions inside long operands, around column 21 and the operator; Arabic and Hebrew context, RLE/PDF, RLI/PDI, Arabic-Indic digits |
  | misread | 110 | 55 non-expressions with 21+ digit runs (IDs, `x…`, `…x`, `==`, two points, 9 fraction digits, dates, phone and card numbers, `e5`, `0x`, `%`, `$`, written answers, `≠`, `≈`, look-alikes `O l S`, full-width digits, super/subscripts, `½`, thin space, 165 digits, `- - -` chains), each bare and after a start marker |
  | random | 100,000 | 1 to 5 operands, integer lengths drawn around W1 (1 to 161), fractions of 0 to 9 digits, `+ - −`, 30 % signed (40 % of those with U+2212), a stray character in 7 of 12 lines |
  | ss02 | 7 (+7 with ss02) | tier sums on the same line as `22/7=`, `17/5=`, `1/7=`, `10/3=`, a 20-digit `/7`, `×` |

- **Result:** see the table (final run, `results/oracle.json`, `oracle.log`):

  | Group | Regular: pass / lines (computed) | Strict: pass / lines (computed) | Tiers ≠ main |
  |---|---|---|---|
  | boundary | 1,728 / 1,728 (1,452) | 1,728 / 1,728 (1,452) | 0 |
  | late | 1,500 / 1,500 (1,500) | 1,500 / 1,500 (1,500) | 0 |
  | carry | 1,540 / 1,540 (1,538) | 1,540 / 1,540 (1,538) | 0 |
  | packed | 183 / 183 (144) | 183 / 183 (176) | 0 |
  | interact | 981 / 981 (640) | 937 / 981 (604); the 44 others are the U+061C lines (A4), no result | 0 |
  | interact with ss02 | 200 / 200 | 200 / 200 | 0 |
  | misread | 110 / 110 (2: `1…1+1=x` shows its sum before the `x`, by design) | 110 / 110 (1) | 0 |
  | random | 100,000 / 100,000 (23,101) | 100,000 / 100,000 (23,284) | 0 |
  | ss02 lines, plain and with ss02 | 7 + 7 | 7 + 7 | 0 |
  | **total** | **106,256 lines, 0 WRONG, 0 aborts** | **106,256 lines, 0 WRONG, 0 aborts** | **0** |

- LCD (`results/oracle-lcd.json`; 20,000 random lines): every group passes; differs from main 0.
- **Arithmetic independent of the oracle** (`attack_tiers.py decimal`): every computed single chain of the boundary,
  late, carry and random groups, recomputed with Python `Decimal` at 1,000-digit precision and formatted with the
  longest fraction. Regular 27,171 lines, Strict 27,116; **0** disagree with the oracle (and so with the font).

### 2. Real engines at their default budgets

- **Method:** `attack_tiers.py engines --count 3000`. The same corpus (3,000 random lines; 9,061 lines per style) on
  each of the six probes, tiers and main, with the engine's own default budgets and output cap. Judged with both
  decoders (display map and outlines).
- **Result** (`results/engines.json`): 108,732 tiers shapings (and the same number for main).
  - 0 WRONG, apart from the 45 correct-looking CGJ lines per style on 2.6.4 (A3).
  - 0 pending and 0 engine failures.
  - Strict no-result only for the 45 U+061C lines per version (A4).
  - Tiers ≠ main: exactly 1 line, on 2.6.4 Regular: 100 × `1+1= `, where main blanks over the 2.x output cap (D38)
    and the tiers font is correct.

### 3. Per-op abort sweeps on the real engines

- **Method:** `attack_tiers.py sweep` reuses `test_abort_engines.sweep_font` (truncated fonts for lookup attribution,
  both decoders, D51 classes) with an RT6 corpus of 17 lines (below).
  - Budgets: **every** budget inside EXPAND, UNHIDE, FETCH_1L..4L, SEAL and REVEAL, and 24 evenly spaced budgets in
    each other lookup.
  - Fonts: Regular **and Strict**, plain and with `ss02` (the division lines).
- **Corpus:**
  - Short-tier carries and borrows: `99999999999999999999+1=`, `100000000000000000000-1=`, `1-100000000000000000000=`,
    ` -99999999999999999999-1=`.
  - Long operand late in a chain: `1+2+3+100000000000000000000=`, `5+6+123456789012345678901.5=`.
  - Fractions and four-operand sums: `99999999999999999999.12345678+0.87654322=`, 4 × `25000000000000000000`.
  - Sign and leading zeros: ` -123456789012345678901−1.5+2=`, `000000000000000000001+1=`.
  - Expanding and short expressions on one line: `1+1= 123456789012345678901+1= 2+2=`,
    `123456789012345678901+1= 7+8= 99999999999999999999+1=`.
  - Next to `×` and `/` (the second also swept with ss02): `12×9= 100000000000000000000+5= 17/5= -3+5=`,
    `22/7= 100000000000000000000−1= 17/5=`.
  - Overflow next to a short sum: `1…1 (161 digits)+1= 1+1=`.
  - 40-digit operands: `7…7 (40)+8…8 (40)=`, `1+3…3 (39).25-2…2 (41)=`.
- **Results** (`results/sweep-dense-*.json`, `.log`):

  | Engine | Font | Cuts | Correct | No result | Partial | Pending | WRONG |
  |---|---|---|---|---|---|---|---|
  | 2.6.4 | Regular (+ss02) | 2,122 + 306 | 0 | 2,273 | 155 | 0 | **0** |
  | 2.6.4 | Strict (+ss02) | 2,126 + 306 | 0 | 2,277 | 155 | 0 | **0** |
  | 3.4.0, 8.0.0, 11.0.0 | Regular (+ss02), each | 2,122 + 306 | 0 | 2,273 | 155 | 0 | **0** |
  | 3.4.0, 8.0.0, 11.0.0 | Strict (+ss02), each | 2,126 + 306 | 0 | 2,277 | 155 | 0 | **0** |
  | 14.2.1 | Regular (+ss02) | 68,029 + 4,153 | 876 | 69,861 | 1,445 | 0 | **0** |
  | 14.2.1 | Strict (+ss02) | 68,029 + 4,153 | 876 | 69,861 | 1,445 | 0 | **0** |
  | 15.2.0 | Regular (+ss02) | 71,425 + 4,587 | 313 | 71,913 | 151 | 3,635 | **0** |
  | 15.2.0 | Strict (+ss02) | 71,448 + 4,599 | 314 | 71,946 | 151 | 3,636 | **0** |

- **Totals:** 315,863 budget cuts, **0 WRONG**.
  - No pending block before 15.2.
  - The sweep reported no problem: every lookup that charges ops was hit, the decoders agree everywhere, and each
    unlimited shaping is correct.
- **Cuts inside the tier lookups:** see A7. On 15.2.0 that is every budget inside EXPAND (134 / 135) and UNHIDE
  (285 / 290) for these lines.
- **Strict** was not swept by the builder; it holds with the same counts as Regular to within the sentinel's few ops.
- **Every pending form seen is blocks then true digits or blocks alone.** Examples:
  - `99999999999999999999+1=▮`
  - `1+1=2 123456789012345678901+1=▮ 2+2=` (the neighbour shows its correct `2`)
  - `22/7=▮ 100000000000000000000−1= 17/5=`
- **Forced-abort sweep, uharfbuzz 15.0.0 burners** (`test_abort_safety.py --style Strict --font …`; the builder ran
  Regular): 4,644 aborted shapings, correct 148, no result 4,470, partial 26, pending 0, **WRONG 0**
  (FAIL-CLOSED; FETCH_1L 191 and FETCH_2L 72 burner hits; `results/abort-safety-tiers-Strict.*`).

### 4. Output cap and packed lines

- **Method:** `attack_tiers.py lencap`.
  - Sweep: every max_len from the input length up (fresh buffer per case) on four lines: a 21-digit sum, a chain
    whose 4th operand is long, a mixed line (`1+1=`, a long sum, `12×9=`, `22/7=`, `9…9+1=`), and a 20-digit
    fraction carry.
  - Packed: 30 lines per style of 10 to 800 sums (up to about 20,000 characters) at default budgets, on all six
    engines.
- **Result** (`results/lencap.json`):
  - max_len sweep, 847 caps per style and version: Regular 238 correct and 609 no result on ≤ 11.0.0, 190 / 657 on
    14.2.1 and 15.2.0; Strict 245 / 602 and 192 / 655. 4,374 of them stopped inside EXPAND (A7).
  - Packed: 30 / 30 correct on every version and style.
  - **0 WRONG, 0 pending, 0 blank packed line.** That includes 2.6.4 with 800 × `1+1=` and 800 × a 21-digit sum.
- **Why the cap is no longer reached:** + / − growth is at most 13.25× (CoreText measured the same), under the 2.x cap
  of 32×.

### 5. CoreText

- **`tests/test_coretext.py` on the tiers fonts:** Regular 3,163 / 3,163 and Strict 3,163 / 3,163. In each, 3,154 /
  3,154 glyph streams are identical to HarfBuzz. Worst growth 21.25× (`×`) and 13.25× for + / − in Regular; 17.2× and
  10.8× in Strict. The builder reported Regular only.
- **The RT6 corpus on CoreText** (`attack_tiers.py coretext`; lines CoreText can compare, 5,000 random):
  - 10,478 lines per style.
  - Regular: 10,434 correct, 43 keycap lines (A2), 1 fail-closed (A5). Strict: 10,434 correct, 43 keycap lines with
    no result, 1 fail-closed.
  - Tiers ≠ main: **0** in every group.

### 6. The new glyphs

- **Method:** `attack_tiers.py glyphs`, on Regular, Strict and LCD.
- **The 88 hidden glyphs** `hd{t}{P|N}_{v}`, `hpt{t}` and `hpad{t}` each match the glyph UNHIDE restores:
  - the same outline and advance as `cd{t}{s}_{v}`, `cp{t}P` and `pad{t}`;
  - the same display text, and the same COLR presence in LCD;
  - GDEF class 2 (ligature).
- **The 151 internal tier glyphs** (`ovf1 topL topLX vL nrXL rvL*`) have no outline, horizontal advance 0 and
  vertical advance 0.
- **PDF / copy-paste:**
  - Post names carry the restored glyph's Unicode: `uni0030.hd1P_0`, `uni002E.hpt4`, `uni0020.hpad4`; internal
    glyphs are `uni0020.ovf1`, `uni0020.vL`.
  - A text layer taken from a mid-pipeline state on 15.2 (a cut between FETCH and UNHIDE) therefore still reads as the
    typed digits.
  - `cp1N → hpt1 → cp1P` drops the point's sign for a negative first operand. The two glyphs draw the same, and the
    long tier never reads points. No visible effect: ` -123456789012345678901.5+1=` and
    ` -123456789012345678901.12345678-0.5+0.25=` are correct.
- **PDF text test** (`pdf_tiers.py`: `test_pdf_text.py` on the tiers WOFF2 files, with 4 Regular and 3 Strict
  long-tier lines added): the ToUnicode / ActualText text layer equals the typed text
  on every line, for both the tiers and main's fonts:
  - Chrome: Regular 31 / 31, Strict 21 / 21.
  - WebKit and Firefox: Regular 31 / 31, Strict 21 / 21.
  - PDFKit cross-check: Regular 29 / 31 on WebKit and Firefox, **with main's fonts too**
    (`pdf_tiers.py --main`, `results/pdf-text-main.*`). PDFKit cuts two long lines,
    `total -555555555555555555555.25+1= ok` and `1+1= 100000000000000000000-1= 22/7=`, into pieces. That is A6,
    pre-existing.
  - Strict PDFKit: 21 / 21.

### 7. Questions from the brief

| Question | Answer (evidence) |
|---|---|
| 19 to 22 integer digits, with and without fractions | correct in every engine (boundary group: 1,728 lines per style × uharfbuzz, 6 probes, CoreText) |
| only the 3rd or 4th operand overflows | correct (late group, 1,500 lines per style; sweep lines `1+2+3+10^20=`, `5+6+…901.5=`) |
| signed first operands | correct (30 % of boundary, 35 % of late, 30 % of random; ` -…901−1.5+2=` swept at every op) |
| carry across rod 20, sums of exactly 10^20, 21-digit results from 20-digit operands, borrows | correct (carry group 1,540 lines per style; 4 × 25·10^18 swept) |
| EXPAND / UNHIDE / FETCH_tL under aborts, Regular and Strict, 2.6.4 / 14.2.1 / 15.2.0 (+3.4.0 / 8.0.0 / 11.0.0) | 0 WRONG in 315,863 budget cuts and 4,374 max_len stops inside EXPAND; EXPAND reachable only on 15.2 by ops and on every version by max_len (A7) |
| one expression expands and its neighbour does not | swept at every op; neighbours keep their own correct results or show nothing |
| GDEF ligature class: can a later FETCH read the wrong operand? | no case found. The 88 hidden glyphs are ligatures, so IgnoreLigatures skips them; user marks, joiners, VS and ignorables at 8 to 12 positions per long operand gave tiers = main = oracle on uharfbuzz, and tiers = main on 6 probes and CoreText (A3 and A4 are engine and oracle questions, the same in main) |
| packed lines (2.6.4 cap, CoreText 128×) | 2.6.4: 800 sums per line correct; CoreText: 300 long sums correct, 1,000 fail closed in both fonts (A5) |
| ss02, `×`, `÷` next to tier sums | correct, and swept with ss02 at every op of the tier lookups |
| RTL contexts | tiers = main = oracle (Regular); Strict fail-closed (A4) |
| Firefox splits (NBSP, ZWSP) inside a long operand | each piece shows what main shows (A1); a piece of ≤ 20 digits uses the short tier correctly |
| copy-paste / PDF text | post names follow the restored glyph; PDF test above |

## Reproduction

```
SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --tier1-digits 20 --output-dir $DIR
export RT6_TIERS_DIR=$DIR RT6_SCRATCH=<scratch> \
       GLYPHCALC_ABORT_PROBES_DIR=<main checkout>/glyphcalc/tests/hb_versions/build/abort/bin
python3 research/artifacts/rt6/attack_tiers.py glyphs split decimal
python3 research/artifacts/rt6/attack_tiers.py oracle --count 100000 --jobs 3       # ~2 min (7 min with --jobs 1)
python3 research/artifacts/rt6/attack_tiers.py engines --count 3000 --jobs 3        # ~10 min
python3 research/artifacts/rt6/attack_tiers.py sweep --jobs 3                       # 2.6.4, 14.2.1, 15.2.0, ~4 min
python3 research/artifacts/rt6/attack_tiers.py sweep --versions 3.4.0,8.0.0,11.0.0 --jobs 1
python3 research/artifacts/rt6/attack_tiers.py lencap expandcaps cgj
python3 research/artifacts/rt6/attack_tiers.py coretext --count 20000
<venv with Playwright 1.57>/python research/artifacts/rt6/browser_tiers.py --browsers firefox,webkit
python3 research/artifacts/rt6/pdf_tiers.py
```

`sweep` writes `results/sweep-dense.json`; the committed files were renamed per version set.
