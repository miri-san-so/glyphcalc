# GlyphCalc changelog

What changed between versions, and why. Each version has its own page in `docs/versions/`.
Every change points to its entry in `research/DECISION-LOG.md` (D-numbers), where the evidence is.

| Version | Status | Page | Git |
|---|---|---|---|
| v1.0 | released 2026-12-23 | [versions/v1.md](versions/v1.md) | tag `v1.0` |
| v2.0 | released 2026-12-23 (Version 2.000) | [versions/v2.md](versions/v2.md) | tag `v2.0` |
| v2.1 | released 2026-12-23 (Version 2.100) | [versions/v2.1.md](versions/v2.1.md) | tag `v2.1` |
| v3.0 | released 2026-12-24 (Version 3.000) | [versions/v3.md](versions/v3.md) | tag `v3.0` |
| v3.1 | released 2026-12-24 (Version 3.100) | [versions/v3.md](versions/v3.md) (section v3.1); [releases/v3.1.md](releases/v3.1.md) | tag `v3.1` |
| v3.2 | released 2026-12-24 (Version 3.200) | [versions/v3.md](versions/v3.md) (section v3.2); [releases/v3.2.md](releases/v3.2.md) | tag `v3.2` |
| v3.3 | released 2026-12-25 (Version 3.300) | [versions/v3.md](versions/v3.md) (section v3.3); [releases/v3.3.md](releases/v3.3.md) | tag `v3.3` |
| v3.4 | release date 2026-12-25 (Version 3.400) | [versions/v3.md](versions/v3.md) (section v3.4); [releases/v3.4.md](releases/v3.4.md) | tag `v3.4` |
| v4.0 | released 2026-12-26 (Version 4.000) | [versions/v4.md](versions/v4.md); [releases/v4.0.md](releases/v4.0.md) | tag `v4.0` |

---

## v3.4 → v4.0

Released 2026-12-26 (tag `v4.0`).

### 80 subtables freed (D66)
- **Before:** 2,001 (Strict 2,002) subtables, 165 lookups, 47 (46) below the 2,048 budget.
- **After:** the builder merges 56 nested single helpers with disjoint domains and 24 Type 8 subtables that differ in one context position (KDIV_QREAD and TAG). 1,921 (Strict 1,922) subtables, 109 lookups, room 127 (126) (MEASURED).
- **Same output:** 120,000 lines per style, 480,000 shapings, 0 differences from v3.4 (MEASURED).
- **Flag:** `--compact-gsub {off,reverse,v3,all}`, default `all`; `v3` rebuilds v3.4's layout.

### Running-total register for `×` (D67)
- **Before:** a grid of |B| rows of 21 cells; a 20 × 20 product was 503 glyphs and took 1,460 µs (1,210 µs in v3.4's own bench).
- **After:** one row of 41 cells after `=`; a·b_p·10^p is added into it place by place (MUL_LOAD_A, MUL_B_OPEN, then per place MUL_SHIFT_p, MUL_XB_p, MUL_ACC_p; MUL_REG_READ). 62 top-level lookups, 274 subtables in the x lane. A 20 × 20 product is 84 glyphs. Every cell sum is at most 99 (PROVED, D65's carry lemma). The product turns to rods only when every cell is final, so an unfinished register never seals.
- **Speed (MEASURED, uharfbuzz 15.0):** final interleaved bench on the merged build v4-rc cd0286c, load about 6, v3.4 → v4.0: 20 × 20 1,153.5 → 257.5 µs (4.5 times), 9 × 9 402.2 → 107.9, 4 × 4 186.5 → 63.2, 1 × 20 319.5 → 99.7, 20 × 1 181.6 → 78.1. The rival Abacus 4.001 on 20 × 20: 510.0 µs, so v4.0 is 2.0 times faster. v4.0 is faster than the rival on every `×` and `+` / `-` case and on divisions with divisors up to 10 digits; the rival is faster on 20-digit by 20-digit division (515 against 670 µs plain, 509 against 608 µs with `ss02`). Table: `docs/releases/v4.0.md`.
- **Same output as v3.4:** check4 4,164,991 `mul-equal` lines and 151,350 `regression` lines, 0 differ, 0 wrong (MEASURED).
- **Flag:** `--mul-grid {register,ripple,csa}`, default `register`; `ripple` rebuilds v3.4's grid, `csa` v3.3's.
- **Limits:** op share of `×` on HarfBuzz 2.6.4 38.02% on 20 × 20 nines (v3.4 8.50% on the same method), 14.2.1 3.90% (v3.4 36.62%) (MEASURED, RT12 addendum).

### Shared glyph-ID layout (`glyph_blocks.py`)
- **Before:** the register's glyph IDs shared HarfBuzz digest residues with digits, `+` and `=`, so 19 register lookups walked every `+` line and 61 every grid division (MEASURED).
- **After:** each lane (F front end, M register, D division) gets residues of its own, with empty filler glyphs; the register's 2,000 product cells are a sub-category `M/P`. No register lookup walks any non-`×` line; non-`×` lines are within −5% to +1% of v3.4 (MEASURED). 194 fillers on the register build.
- **Flag:** `--glyph-layout {blocks,natural}`, default `blocks`.

### Serial long division (D68)
- **Before:** division by 1 to 3 digits only; a divisor of 4 or more digits showed nothing.
- **After:** divisors of 2 to 20 digits run on one register of |B| + 1 cells over 28 places (20 integer, 8 fraction). 2 to 3 digits show v3.4's display; 4 to 20 digits show the exact decimal when it ends within 8 fraction digits, else 8 truncated digits and the cut marker, with no repetend bars; `ss02` shows `q r rem`; an all-zero divisor shows `E`; more than 20 typed digits show nothing. On HarfBuzz 2.6.4 a short line with a long divisor (`8/0000000000009=`) uses up to 99.41% of the op budget; no tested line crossed 100% (RT12: 3,502 lines per style correct), and one that did would show nothing, never a wrong number. Op shares of the six engines: `docs/releases/v4.0.md`.
- **Fail-closed:** a completion token after `=` blocks SEAL until all 280 passes have run.
- **Size:** subtables 1,921 → 1,609 on the division lane alone; glyph IDs 12,648 there, because the machine glyphs sit only in digest blocks no other glyph uses (MEASURED).
- **Speed (MEASURED, final bench):** 20 / 3 digits 1,284.8 → 408.1 µs, 3 / 2 digits 459.5 → 325.0 µs, 20 / 1 unchanged (53.3 → 53.7); 10 / 5, 20 / 4, 20 / 10 and 20 / 20 digits, where v3.4 shows no result, take 339.0, 322.5, 476.8 and 670.3 µs.
- **Flag:** `--div-path {serial,grid}`, default `serial`.

### Test infrastructure
- `test_coverage` 4.3 times faster (Regular, `--jobs 3`: 5,091.8 s → 1,175.3 s, same output but the `seconds` line; MEASURED).
- `run_parallel.py` memory guard re-reads free RAM every 2 s (fixes the one-step-at-a-time schedule of the v3.3 and v3.4 runs).
- Independent checkers vendored in `research/artifacts/v4/check`: `check4.py`, `cut4.py`, `long_div_oracle.py`.

### Size and verification
- Merged font (v4-rc cd0286c, MEASURED): 9,552 glyph IDs (170 fillers), 428 lookups (373 top-level), 1,385 subtables (Strict 1,386), GSUB 376,956 B, WOFF2 66,064 B Regular, 66,956 B Strict, 66,304 B LCD on the tested build, 66,424 B / 66,932 B / 66,576 B in the shipped Version 4.000 fonts (v4-rc 08062e1, only `head` and `name` differ); TTF 674,720 B Regular, 678,088 B Strict, 675,288 B LCD. Against v3.4: `1000/37=` −26% to −27%, `7*5=` −60%, `129+871=` +2% to +3%; 23,688 spot shapings equal to v3.4, 0 differences. Coverage PASS in both styles (1,628,322 / 1,628,322 reachable, 0 failures); red team RT12 SHIP on correctness; full suite PASS (Safari 103 / 103 on the shipped fonts; details in `docs/releases/v4.0.md`).
- **Unchanged:** `+` and `-`, chains, decimals, `=?`, the proof scope, metadata and the host rules.

Version 4.000. Metadata unchanged. Evidence: D66, D67, D68, `docs/releases/v4.0.md`.

---

## v3.3 → v3.4

### Faster long multiplication (D65)
- **Before:** `×` was five lookups. MUL_CSA added each grid cell up as a carry-save pair from the previous row (101 subtables, 48.5 tried per cell on average, each failing only after walking 20 wildcards: about 970 glyph tests per cell), and MUL_CARRY rippled the carries along the top row. MUL_CSA took 3,308 µs of a 3,813 µs 20 × 20 product (MEASURED, v3.3 Regular, HarfBuzz 15.0).
- **After, row ripple:** each cell reads the carry from its right neighbour in the same row, which the right-to-left Type 8 pass has already rewritten (s = digit of the row below + a·b + carry). Every cell is final after MUL_CSA, so MUL_CARRY is removed: `×` is four lookups. The carry is the first glyph a rule tests, so a wrong rule fails after one test. Rule keys `full:c{C}:d{D}` (100) and `row0:c{C}` (10). Every cell sum is at most 99 (PROVED, `research/mul-ripple.md`).
- **After, frequency order:** the 110 rules are ordered by measured frequency (`src/mul_order.json`). The `full` rules are mutually exclusive, so order cannot change an output; `row0:c{C}` must follow the ten `full:c{C}:d*`, and the builder checks it.
- **Output identical to v3.3:** 4,027,600 lines (builder) and 8,451,518 lines (independent checker): 0 visible differences from v3.3, 0 wrong products (MEASURED). `build_font.py --mul-grid csa` rebuilds v3.3's grid byte for byte (MEASURED).
- **Speed (MEASURED against the v3.3 tag):** `7×5=` 290 → 119 µs (−59%), `7391×5026=` 433 → 190 µs (−56%), `739184620×502648193=` 1,004 → 388 µs (−61%), `73918462057391846205×5=` 348 → 187 µs (−46%), `5×73918462057391846205=` 485 → 309 µs (−36%), `125125*12512521=` 616 → 259 µs (−58%); `129+871=` (67 → 66 µs) and `1000/37=` (443 → 447 µs) did not move (MEASURED, uharfbuzz, Regular, median of 301 interleaved runs against the v3.3 tag, research/artifacts/v3.4/speed-v34.json). 20 × 20: 3,804 → 1,210 µs (−68%, 3.1 times faster); `512*512=`: 341 → 154 µs (−55%).
- **Size:** 3,970 glyphs (the 200 `xc_*` glyphs are gone, no new ones), 165 (54 top-level) lookups, 2,001 subtables (Strict 2,002; 12 fewer, 47 (Strict 46) below the 2,048 budget), WOFF2 Regular 60,192 B (-576 B), Strict 60,104 B (-796 B), LCD 60,228 B (-592 B); TTF 497,596 B / 500,636 B / 498,164 B.
- **Limits:** the grid still makes no nested calls. Worst op share of `×`: 2.6.4 8.50% (8.50% at v3.3), 14.2.1 36.62% on `999×99999999999=` (36.97% at v3.3), `×` lines (MEASURED by the mul checker and by RT11's digit hill climb).
- **Tests:** coverage claims for the ripple rules (`mul_ripple_family`, with its proof) and 198 witness pairs; `run_all.sh --skip-coverage` for when coverage runs as separate per-style processes.
- **Unchanged:** division, `+` and `-`, the proof scope, metadata and the host rules.

Version 3.400. Metadata unchanged. Evidence: D65, `docs/releases/v3.4.md`.

---

## v3.2 → v3.3

### Faster division (D64)
- **Before:** each null slot of a grid division (a slot past |A|) failed all 11 KDIV_COPY rules before the fallback matched, and a 1- or 2-digit divisor ran all 5 CASCADE columns of the K = 3 blocks.
- **After, null-slot pre-pass:** a new top-level lookup KDIV_NULLS runs just before KDIV_COPY and turns null slots into `kdnull` in one walk each (a nested KDIV_NULL_SLOT). COPY's fallback stays as the fail-closed net. Output identical to v3.2.
- **After, K = 2 dummy column:** a 1- or 2-digit divisor runs in the K = 3 blocks with a dummy top column, so KDIV_CASCADE computes 4 of 5 columns. CONFIRM picks the K = 2 operator by |B|.
- **Speed (MEASURED alone):** pre-pass, `1000/37=` 518 → 490 µs (about 5%), 20-digit dividends unchanged; dummy column, `1000/37=` 482 → 459 µs (about 5%). Combined: `1000/37=` 496 → 443 µs (−10.6%), `1/97=` 491 → 442 µs (−10.1%), `17/50=` 348 → 306 µs (−12.0%), `1000/123=` 469 → 447 µs (−4.8%), `999/999=` 559 → 534 µs (−4.4%); `12345678901234567890/999=`, `129+871=` and `512*512=` unchanged within ±0.5% (MEASURED, uharfbuzz, median of 301 interleaved runs against the v3.2 tag).
- **Size:** pre-pass alone +22 subtables (2,012 / 2,013), WOFF2 +508 B Regular; dummy column alone +44 glyphs, about +0.6 KB. Combined: 4,170 glyphs, 166 (55 top-level) lookups, 2,013 subtables (Strict 2,014), WOFF2 Regular 60,768 B, Strict 60,900 B, LCD 60,820 B.
- **Limits:** the 2.6.4 worst op share rises 11.6% → 16.6% (pre-pass alone); 14.2.1 28.9% → 29.1%. Combined: 16.6% (11.6% at v3.2) and 29.14% (28.91% at v3.2).
- **Unchanged:** the `+` and `-` lookups, the proof scope, metadata and the host rules.

Version 3.300. Metadata unchanged. Evidence: D64, `docs/releases/v3.3.md`.

---

## v3.1 → v3.2

### Faster division (D63)
- **Before:** every grid division was about 35% slower than in v3.0 (v3.1, D62). KDIV_CASCADE, about 2/3 of a division's time, tried about 83 failing subtables per cell, because the commonest carry tags (A0, A1, Sm1) and digit (9) came late.
- **After:** the subtables are ordered by measured frequency inside groups of mutually exclusive rules. The output is identical to v3.1 (glyphs 4,126, lookups 164, subtables 1,990, GSUB 317,464 B, the same op counts); only the order changes.
- **Speed (MEASURED, uharfbuzz, median):** `1000/37=` 845 → 495 µs (about 41% faster, and faster than v3.0's 620 to 640 µs); `1/97=` 668 → 484 µs; `1000/123=` 835 → 475 µs; `129+871=` 68 → 68 µs.
- **Size:** WOFF2 Regular 59,720 → 59,832 B (+112), Strict +192, LCD +64; TTF unchanged. Brotli compressing reordered tables.
- **Not built:** the divisor-sized grid. A separate K = 2 grid needs 2,422 subtables (over 2,048). A K = 2 dummy column in the K = 3 grid fits but gains only 3 to 4% over this change.

### Tests
- The seven test scripts that hard-coded an old session's scratch folder (`/private/tmp/claude-501/...`) and the explainer build scripts now use one helper, `testlib.scratch_dir(label)`: a per-process folder under `GLYPHCALC_SCRATCH` or the system temp folder, removed when the run ends (a folder you pass in is never deleted). No font change.

Version 3.200. Metadata unchanged. Evidence: D63, `docs/releases/v3.2.md`.

---

## v1.0 → v2.0

### Bigger numbers for + and −
- **Before:** + and − took up to 20 digits per number.
- **After (D36):** up to **169 digits** per number. A longer number shows no result (as before). D52 later changed this to 160 digits before the point plus 8 after, in the same 169-rod frame (see "Decimals, a signed first number and chains" below).
- **How:** the font no longer pads both numbers to a fixed width. It puts 170 answer rods after `=`.
  Each rod reads its digit of B, then its digit of A, from a fixed distance. B is made invisible to
  the A-read (GDEF ligature class + `IgnoreLigatures`). The width now costs no glyphs (D36).
- **Cost:** a short sum takes about 75 µs instead of 35 µs, because every sum now carries 170 rods.
  A 169+169-digit sum takes about 4 ms, inside one screen frame (D36; after D52/D53 a 160+160-digit sum takes about 9 ms and a short sum about 240 µs).

### Smaller font (until the multiplication grid)
- At `90c18a4`: 1,537 glyphs instead of 2,074. The Regular WOFF2 was 15.5 KB instead of 19.2 KB
  (D36 gave 1,524 and 15.3 KB before `ss01` was added). The multiplication grid (below, D43) made the font
  larger again: now 2,239 glyphs, 97 lookups (20 top-level), GSUB 127,548 B and Regular WOFF2 20,776 B
  (`build/GlyphCalc-Regular.stats.json`). It is still smaller than v1 in lookups (v1: 117) but not in glyphs.

### Faster, still fail-closed reveal
- **Before:** REVEAL tried one rule per distance from `=`, so its cost grew with the square of the
  result length per glyph.
- **After:** SEAL (the last forward pass) seals the whole result and makes only its last glyph
  visible. REVEAL then uncovers the result from right to left. The cost is fixed per glyph. An
  aborted shaping still shows no result, never a wrong one (D36, D33).

### Guard rule for `= ` followed by another sum
- **Before:** in `2+2=  1-<170 digits>=`, the second sum was too long, so the first `=` was guarded
  and nothing computed.
- **After:** any well-formed + or − sum after `= ` releases the guard, even one too long to compute
  itself. So `2+2=` shows `4` there. `2+2= 5` is unchanged: no result (D36).

### Cost per sum no longer grows with the width (D38)
- **Before:** on HarfBuzz 2.6.4, `1+1= 1+1= 1+1=` showed results for the first two sums only. Each
  sum made about 350 internal calls (550 for −), and that old version allows 64 per character.
  v1 computed 60 packed sums on the same build.
- **After:** a rod above both numbers is blanked as soon as the carry is known, and the sealing pass
  skips blank rods. The calls now grow with the number of result digits, not with the width.
  Packed lines are correct on all six HarfBuzz versions tested (2.6.4 to 15.2.0), both fonts.
- **Still true:** HarfBuzz 2.x also limits the output size. On 2.6.4, a line of many one-digit sums
  can show no result at all (measured: 48 to 51 and 71 to 77 sums of `1+1= `). Never a wrong
  digit.
- **Minus sign:** it now sits on the blank rod just before the first digit.

### `ss01`: results drawn as soroban rods (D39)
- **Before:** results were always underlined 7-segment digits.
- **After:** with `font-feature-settings: "ss01"` each result digit is a soroban rod (one heaven
  bead worth 5, four earth beads worth 1). `−`, `r` and `E` stay as they were. It is display
  only: the lookup that draws the beads only reads finished digits. The calculating lookups are
  still `rlig` only.
- **Cost:** 10 glyphs, about 70 bytes of GSUB.

### Spaces of any number (D40)
- **Before:** the checks that stop `1 000+1=` and `2+2= 5` from computing looked back at most 8
  spaces. `1` + 9 no-break spaces + `000+2=` gave `2`.
- **After:** two glyphs that look like a space pass the answer along any run of spaces. 100 spaces
  work. No new lookup, same cost per glyph.

### Right-to-left scripts (D41)
- **Before:** on HarfBuzz 2.7 and older (old Linux apps, not browsers), text in Arabic, Hebrew and
  other right-to-left scripts reaches the font reversed. An expression typed backwards after such
  text computed a false line (`=99+21` showed `111=99+21`).
- **After:** Strict does not calculate in any right-to-left script, on any engine. Regular still
  does, which is correct from HarfBuzz 2.8 and documented as a limit before that.

### A signed or decimal answer after `=` is left alone (D42)
- **Before:** `3-5=-2` showed `3-5=-2-2`, `7-9= -2` showed `7-9=-2 -2`, `2+2=.5` showed `2+2=4.5` and
  `1+1=+2` showed `1+1=2+2`. The font treated the written answer as a new number to guard against.
- **After:** `=` followed, directly or across spaces, by `+ - − .` and a digit is not computed. The line
  stays as typed. `2+2=-` and `1+1=-x` still compute, and `2+2= 3+5=` still computes both.
- **Why it was missed:** the test oracle had the same gap, so no test could fail. Found by the v2 syntax study.

### N×N multiplication (D43)
- **Before:** `×` took a one-digit B and A up to 20 digits. `12×34=` and `512*512=` stayed as typed.
- **After:** A and B of 1 to 20 digits each, with `*` or `×`. `512*512=262144`, and 20 nines times 20 nines
  shows all 40 digits. An operand over 20 digits shows no result, as before.
- **How:** the font builds a soroban-style grid after the `=`, one row of cells per digit of B, filled and
  added up by five new Type 8 lookups (MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_CARRY, MUL_READ). GDEF ligature
  and mark views keep every read at a fixed distance. The v1 one-digit path is removed (its 10 nested MB_*
  lookups, the multiplier broadcast and the `×` rules in COPY_A, LOCAL and RIPPLE).
- **Cost:** 2,239 glyphs (was 1,537), 97 lookups (was 102), GSUB 127,548 B (was 53,932 B), Regular WOFF2
  20.8 KB (was 15.5 KB). HarfBuzz 2.6.4 nested calls per character: `1×1=` 19.5% of the budget, `512*512=`
  12.3%, 20 × 20 digits 6.1%; the worst line in the font is now `÷` `17/5=` at 23.1%. Sanitizer 6.38% (was
  11.6%). Chrome layout: `512*512=` 0.33 ms, 20 × 20 digits 3.8 ms. Growth at most 21.9×.
- **Side effect:** `2+2= 3*12=` now computes (36; in Regular also the 4).
- **Not checked:** DirectWrite.

### Coverage means reachable coverage (D44)
- **Before:** the coverage test reported about 86% of GSUB mappings observed and did not say which of the rest were impossible and which were a test gap. It listed only 40 examples.
- **After:** every unobserved mapping is listed. `tests/coverage_unreachable.py` holds the ones that cannot fire, in 8 families, each with a reason (for example MUL_CSA's 1,350 cells whose carry-in sum exceeds 9 + a, proved by a row induction and checked on 200,000 products). `tests/coverage_reach.py` adds inputs for the rare reachable ones.
  The test fails if observed and unreachable overlap, if a listed mapping is not defined, or if reachable coverage is below 100%.
- **Found:** 15 reachable mappings had never been observed: test gaps, none produced a wrong output. At D53, after the syntax work: 13,608 of 13,608 reachable mappings observed, 3,085 proven unreachable.

### Structural invariants are tested (D45)
- **Before:** several HANDOFF invariants were prose only; HANDOFF said "checked in CI".
- **After:** `tests/test_invariants.py` checks them with fontTools on all three fonts, from the TTF and the decoded WOFF2 (288 checks at D53): feature registration, GLUE first, SEAL last, no `morx`/COLR, zero advances, contiguous wildcard ID ranges, GDEF classes, empty RTL script records in Strict, LCD equal to Regular. It runs in `run_all.sh` right after OTS.
- **Found:** WILD_READ takes 3 glyph-ID ranges, not 1 or 2; its bound was amended to 3. Sanitizer use is unaffected (6.38% worst at the time).

### v3 research (D46)
- Three measured prototypes recommended for v3, not in v2: multi-digit division (K = 4), tiered rods for + and − (`12+30=` 81 to 14 µs), and `=?` for an expression without a result. See [versions/v3.md](versions/v3.md).

### The abort sweep covers the whole pipeline (D47)
- **Before:** each line swept a fixed 600 burner counts, so 70 to 90% of the aborts landed in the burners and GLUE, TAG, CONFIRM, SEAL and REVEAL got 0 to 7 samples each.
- **After:** per line, truncated fonts find each lookup's abort threshold and up to 32 budgets per lookup are shaped, plus 10 fine burner groups; every long line must hit each op-charging lookup. 169-digit lines were added (160-digit since D52).
- **Limit found next:** it runs on uharfbuzz 15.0 only, so it cannot see an engine with different abort rules (D51).

### RT4, final red-team round 1 (D48)
- Three attackers on `main` at `80d0e45` reported the findings in D48, each with a disposition: fix (D49 to D51), document (host rules), or not a bug. One finding was corrected on review: Chrome's PDFs were fine and the real breakage was in Quartz-made PDFs (D49).
- **Lesson:** two engine facts the project relied on had changed or were never tested (Type 8 running after an abort, and the print path's text extraction). The abort sweep must run per engine version.

### PDF text layer, small caps and vertical text (D49)
- **Before:** WebKit/Safari and Firefox on macOS made PDFs whose text layer was garbage for computed lines, typed digits included (WebKit 4 of 16 lines correct, Firefox 4 of 16, PDFKit 0 of 16). Synthesized small caps split the run (`0x10+1=` showed 11). Upright vertical text drew `12+30=` 7,040 px tall.
- **After:** every glyph the cmap does not reach is exported as `uniXXXX.<internal name>` (typed-character states keep their code point; rods, padding, grid cells and results use U+0020), so a drawn result never enters the text layer: WebKit 16/16, Firefox 16/16, PDFKit exact. The new `tests/test_pdf_text.py` checks Chrome, WebKit and Firefox.
  Small caps run display-only lookups under `smcp`, `pcap`, `c2sc`, `c2pc`, so a letter keeps its glyph and `0x10+1=` shows nothing. vhea/vmtx give a vertical advance of 1 em only to visible glyphs: `12+30=` is 320 px tall.
- **Host rules documented:** one font file with no `unicode-range` slicing and `font-synthesis: none` (C-4); Chrome canvas needs `textRendering = "optimizeLegibility"` (C-5); `white-space: nowrap` or an NBSP after `=` for WebKit's line breaks (C-6). WebKit still draws this font sideways in upright vertical text (cosmetic).
- **Cost:** Regular WOFF2 20,776 to 21,984 B; TTF 182,724 to 208,896 B; GSUB +176 B.

### Misread fixes (D50)
- **Before:** `10 - 3+2=5`, `1 + 2*3=6`, `2+2≠5` (drew 2+2=4 with a slash, then 5), `2+2=–4`, `2·3+4=7`, `√4+1=5`, `𝟏29+871=900`, letters drawn like digits (O, l, S), en and ideographic spaces and TAB that did not count as spaces, and in Strict `2+2=5+1=` using the first `=` as a sentinel.
- **After:** all show no result. An operator, dash or sign before A with spaces after it is no longer a left boundary; `≠ ≮ ≯` have their own glyphs; a written answer starting with any visible glyph guards `=`; 162 new look-alike glyphs (signs, currency, foreign digits) block an operand and never compute; `O Q l I i S G` are redrawn and `tests/glyph_distinctness.py` requires a full stroke between every letter and digit (52 of 52 pairs, closest T~7 at 141 px); U+2000 to U+2006, U+205F, U+3000 and TAB are space-like; in Strict `=` after a digit is not a start marker.
- **Tests:** `tests/rt4_cases.py` has 185 hand-written lines, run on HarfBuzz, the six-version matrix and CoreText; the pre-fix fonts fail 107 (Regular) and 73 (Strict). 22 browser rows, PDF lines with `≠`, `€`, a dash, a superscript and Devanagari.
- **Cost:** +162 glyphs, GSUB +792 B, Regular WOFF2 21,968 to 25,408 B, no measurable slowdown.
- **New documented limit:** WebKit (SHY, ZWSP) and Firefox (ZWSP) split the run, so Regular can show 900 for `1`, SHY, `29+871=`; Strict shows nothing.

### Pending blocks on HarfBuzz 15.2 and newer (D51)
- **Before:** the design assumed Type 8 lookups still run after a budget abort. HarfBuzz 15.2.0 stops every lookup, so an abort inside REVEAL left truncated numbers (`129+871=000`, `3-5=2`, `512*512=62144`); a 656,700-character line showed 29,595 false products. The uharfbuzz 15.0 sweep could not see it.
- **After:** sealed digits that were not revealed draw as an underlined block (▮; crossed by a white X since D54) instead of a digit (14 glyphs, one more since D53); a REVEAL rule re-hides sealed glyphs after a cut SEAL. A finished shaping never contains a block.
  The promise is now: an expression shows its correct result, nothing, or pending blocks possibly followed by the true last digits of its result; never a number that isn't its result.
- **Tests:** `tests/test_abort_engines.py` aborts at every op inside SEAL and REVEAL, and at 24 samples inside every other lookup, on real HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0. At D51: 0 wrong against 5,094 for the pre-fix control on 15.2.0; at D53 (bigger corpus): 0 wrong, 5,948 for the control.
- **Cost:** +1 glyph, +50 B GSUB, no measurable time change. The suite grows by about 2 minutes.
- **Documented, not fixed:** Firefox shapes in pieces of 32,760 characters; dense lines are slow; CoreText runs no GSUB over 10,240 UTF-16 units (fail-closed). Host rule: keep lines that hold expressions under 10,000 characters.

### Decimals, a signed first number and chains (D52, D53)
- **Before:** + and − took two unsigned integers. `1.5+2=`, `-3+5=` and `12-4+7=` stayed as typed.
- **After:** chains of 2 to 4 operands joined by `+ - −`, left to right; decimals with up to 8 fraction digits; a sign (`-` or `−`) on the first operand only. The result is exact and keeps the longest operand's fraction length: `1.50+2.5=4.00`, `0.5-0.5=0.0`, never `-0`; `1.5+2.25-0.75=3.00`.
  Two ASCII `-` operators in one chain give no result, so dates and phone numbers (`2024-12-23=`, `555-123-4567=`) stay inert; `10-2-3=` needs `−`. Malformed numbers (`.5`, `1.`, `1.2.3`), a comma decimal, a sign or decimal with × or ÷, mixed chains (`2+3*4=`) and a fifth operand show no result.
- **How:** TAG and CONFIRM number the operands from the right; PAD_OPERANDS pads each fraction to 8 digits; FETCH_1 to FETCH_4 each add one operand's digit into the rods as a signed column sum, at distance R + t + 2, with the operands already read hidden as GDEF ligatures; NORMALIZE turns the sums into digits and carries. FETCH_A and FETCH_B are gone.
  The integer width W is now 160 (was 169), so the 169-rod frame is unchanged.
- **Cost (Regular):** 2,812 glyphs, 135 lookups, GSUB 167,644 B, WOFF2 about 30.4 KB (was 25.6 KB). On HarfBuzz 15: `1+1=` 51 to 208 µs, `12+30=` 58 to 238 µs, 160 + 160 digits 3,985 to 9,015 µs; × and ÷ unchanged. Packed `1+1=` uses 25.8% of the op budget (was 6.7%). CoreText growth 48.25× (cap 128×).
- **Accepted platform limit:** a packed `1+1= ` grows 48.25×, so on HarfBuzz 2.x a line of 43 or more packed sums shows nothing (fail-closed). v3's tiered rods are the fix.
- **Evidence (D53):** invariants 288/288; HarfBuzz 287,320 (Regular) and 287,364 (Strict) cases, 0 aborts; real-engine abort sweep 2.6.4 to 15.2.0: 0 wrong; coverage 13,608/13,608; browsers 91/89/82; PDF text 26/26 and 17/17; version matrix 12/12. The orchestrator's full re-run on merged main was in progress when this entry was written.
- **Bug found during integration:** an overflow of 161 digits left normalised rods undecoded (LOCAL needed the overflow flag). Fixed.

### Round-2 red team: misread fixes (D54)
- **Before:** a signed chain started after any space run (after `(2+3)`, `a`, `5`, `x!`, at the start of a run, and after Firefox's no-break-space split: `5\u00a0-1.5+2=` computed `-1.5+2=`). Greek, Cyrillic, `∞`, fractions, Roman numerals, full-width punctuation and curly quotes were uncovered and ended the run. Full-width, ideographic and Arabic points and separators were not guarded. `7-9=(-2)`, `5-8=[-3]`, `2+2=$-3+5=` and `7-9=–.5` computed. `1 = 2+3=` computed, and in Strict `2 = 3+4=` used the `=` as a start marker. The pending block was solid, so `▮.5` could pass for a digit beside a point.
- **After:** a signed first operand needs a space or `=` right before it in the same run; a space licenses it only after the text start, `=`, a word of 2 or more letters with no digits (8-letter look-back) or `, ; : ?`. ` -3+5=` and `Balance -3+5=` compute; `-3+5=` at the very start of a run (Regular) and `(2+3) -3+5=` do not. New TAG state glyph `spS`.
  285 inert covered glyphs and 11 look-alike points and separators never compute and join the written-answer guard (`=` + any visible glyph + an optional sign or point + a digit gives no result). Prose equality ("digit, spaces, `=`") is not a start marker, in both fonts. The pending block is an underlined block crossed by a white X.
- **Tests:** new suites `rt5` (110 hand-written cases) and `sign-context`; signed chains in Regular get a leading space in every generator, witness, browser row and PDF line. Evidence on `ff9d695`: attack_a 163/163 and a 20,000-line Decimal fuzz with 0 wrong; 100,000 context-fuzz lines × 2 fonts with 0 mismatches; HarfBuzz 290,447 (Regular) and 290,476 (Strict) cases; coverage 13,611/13,611; browsers 97/95/86; version matrix 12/12; abort sweeps 0 WRONG (pending blocks on 15.2.0 only). Orchestrator verification on merged main `5d98de4`: `sh tests/run_all.sh` ALL GREEN in 2,415 s, real Safari 86/86 included, the abort-engines step ran (4,115 and 4,102 uharfbuzz aborted runs, 0 wrong; real engines 139,561 budget-cut shapings in 12 sweeps, 0 wrong; the pre-D50 control shows 5,948 wrong).
- **Cost:** glyphs 2,812 to 3,109; GSUB Regular 167,644 to 169,202 B, Strict 168,086 to 169,642 B; TAG 80 to 84 rules, CONFIRM 77 to 91 (Regular) and 80 to 94 (Strict); WOFF2 Regular 30,236 to 35,416 B, Strict 35,448 B, LCD 35,540 B. Speed within noise (6% or less); CoreText growth unchanged (48.25×).
- **Documented, not fixed:** an uncovered character (CJK, emoji, `➖`) still ends the run (`字 -3+5=` computes); Firefox's unsigned no-break-space split (`1\u00a0000.5+1=` shows `1.5` in Regular, nothing in Strict); the word look-back is 8 letters; `(2+3) = 5+1=` and `2*3*4= 5+1=` still compute; WebKit box widths on leading-space signed rows (host rule `word-break: keep-all`); a word joiner inside a decimal fails closed.

### Unchanged
- `×` and `÷` (A and B up to 20 digits for ×, one digit for ÷) and the three fonts.
- Every invariant in `docs/invariants.md`, plus the additions listed there for D45 to D51.

### Still open
- RT5 is done and fixed in D54; the orchestrator's full re-run on merged main after D54 is ALL GREEN. Windows (DirectWrite) results are not in. Release v2.0 is dated 2026-12-23. See [versions/v2.md](versions/v2.md) sections 14 and 15.

---

## v2.0 → v2.1: exact decimal division (D55, D55a)

### Exact decimal division with a repetend bar (D55)
- **Before (v2.0):** `÷` by one digit gave quotient and remainder: `17/5=3r2`, `10/3=3r1`, `22/7=3r1`.
- **After (v2.1, user decision 2026-12-23: "use the bar and keep 3r2"):** the exact decimal in standard form (shortest pre-period, minimal repetend), with a bar over the repeating digits: `17/5=3.4`, `15/5=3`, `7/8=0.875`, `10/3=3.3̅`, `1/6=0.16̅`, `22/7=3.1̅4̅2̅8̅5̅7̅`. `÷0` gives `E`, a longer operand shows no result, as before. The remainder form `3r2` comes back with the stylistic set `ss02`.
- **How:** the fraction depends only on the divisor and the final remainder (36 pairs with a remainder). REM_INSERT (Type 2, called from REMAINDER) writes the point and the whole fraction in one substitution, so it is written whole or not at all. Plain digits are `h{v}`, barred digits `hBar{v}` (only 1 to 8 exist), the point `hDivPt{r}` carries the remainder. Visible barred digits are the digit, the underline and a zero-advance `overbar` helper glyph. The Q-state machine, SEAL and REVEAL are unchanged. `ss02` adds REMFORM_JOIN (Type 4) and REMFORM_SPLIT (Type 2) between ZEROS and SEAL, on hidden glyphs, which turn the fraction back into `r` and the remainder.
- **Fail-closed:** a cut REM_INSERT loses its output, so SEAL never runs; a cut after SEAL shows pending blocks or blocks followed by the true last digits (`▮▮▮▮5̅7̅`), never `3.1` or a bar-less `3.3`. The pending family grows from 14 to 30 glyphs (`hsBar1` to `hsBar8`, `hsDivPt1` to `hsDivPt8`).
- **Tests:** a `div-decimal` suite (20,920 lines per font) and an `ss02` remainder check; 24 abort sweeps (6 versions × 2 fonts × plain and `ss02`) with 0 WRONG; invariants 318/318; HarfBuzz 471,909 (Regular) and 471,954 (Strict) cases, 0 aborts; CoreText 3,163/3,163; coverage 13,663/13,663 (3,113 unreachable); browsers 100/98/89 and real Safari 89/89; version matrix 12/12; 24 abort sweeps with 185,723 cut shapings. Controls fail as required (v1 1,096 wrong of 26,444, pre-D50 6,198 wrong on 15.2.0). Verified by the orchestrator's full `sh tests/run_all.sh` on main, real Safari included: ALL GREEN (an earlier sub-agent run on `298a2c1` was ALL GREEN too).
- **Cost (Regular):** glyphs 3,109 to 3,166; lookups 135 to 137; GSUB 169,202 to 170,848 B; TTF 328,012 to 332,012 B; WOFF2 35,416 to 36,240 B (Strict 36,624 B, LCD 36,352 B). Speed within noise (`22/7=` 20.4 to 21.3 µs).

### A Type 4 ligature is not abort-atomic on HarfBuzz 12 and newer (D55a)
- **Before:** the first `ss02` design joined the visible point and fraction after REVEAL, assuming one ligature substitution is atomic.
- **Finding:** on 15.2.0 that gave 72 WRONG (uharfbuzz: `99999999999999999999÷7=14285714285714285714r11̅4̅2̅8̅5̅7̅`). From HarfBuzz 12.0, `ligate_input` charges the work budget through `merge_clusters` and the glyph-flag code; an abort there resets the pass but keeps the input array, and the ligature glyph already written in place stays while the removal of the other components is lost. HarfBuzz 11 and older charge only nested calls, so 2.6.4 showed 0 WRONG.
- **After:** `ss02` runs on hidden glyphs before SEAL, so a cut leaves only invisible glyphs and SEAL never runs. 0 WRONG on all six versions.
- **Rule:** no ligature, and no multi-glyph Type 4, may touch visible glyphs (`docs/invariants.md`). Measured (engine sweep and source reading), not proven.

### Unchanged
- `+`, `−`, chains, `×`, the guards, Strict and LCD, and every invariant in `docs/invariants.md` except the pending allow-list (now 30 glyphs) and the new ligature rule.

---

## v2.1 → v3.0 (released 2026-12-24, tag `v3.0`)

### Release: metadata and license (D61)
- **Before (RC):** the fonts had no copyright, designer, manufacturer or license strings, and the repo had no license file.
- **After:** copyright "Copyright 2026 miri-san-so", designer and manufacturer "miri-san-so", the SIL Open Font License 1.1 (name IDs 13 and 14, https://openfontlicense.org), and `OFL.txt` at the repo root and in `glyphcalc/`. The designer and vendor URLs are empty while the repo is private.
- **Cost:** only the `head` and `name` tables differ from the tested RC fonts. WOFF2 sizes: Regular 58,592 B (RC 58,228 B), Strict 58,912 B, LCD 58,888 B; TTF 492,356 / 492,852 / 492,924 B.
- **Checks:** invariants 393/393, canary OK, HarfBuzz 148,457/148,457, CoreText 3,580/3,580. The full suite is the RC run with real Safari: ALL GREEN, 0 SKIPPED.
- **User decisions:** drawing D for `=?`; dates such as `12/25=` compute (`0.48`); `2+2=X 5` stays a documented limit; OFL 1.1 under miri-san-so; v3.0 tagged and merged into `main`.

### Tiered rods for + and − (D56 draft, `research/v3-tiers-v2.md`)
- **Before (v2.1):** every `+` / `−` expression carried the whole 169-rod frame: `1+1=` grew to 193 glyphs (48.25x, 38.8x in Strict), the largest CoreText growth of any operator.
- **After:** PAD gives each expression a short tier of 29 rods (W1 = 20 integer digits + 8 fraction digits + 1). An integer part longer than 20 digits makes FETCH write `ovf1`; EXPAND (Type 2) adds the other 140 rods, UNHIDE makes the operands readable again and FETCH_1L to FETCH_4L read the long columns. W = 160 is unchanged. `1+1=` is now 53 glyphs (13.25x; Strict 10.8x); the worst growth is now `×` (21.25x).
- **Cost (Regular):** glyphs 3,166 → 3,405 (3,407 with the keycap fix), lookups 137 → 143, GSUB 170,848 → 189,228 B, WOFF2 36,240 → 38,912 B.
- **Variant builds:** `build_font.py --tier1-digits 0 --variant-name NAME --output-dir DIR` builds v2's single frame; its GSUB, GDEF, cmap, glyf and hmtx are byte-identical to v2.1's. `run_all.sh --tiers-dir DIR` runs every step on a variant build.
- **Proof (D59 re-run):** the model loads the tiered pipeline; the v3.0 Regular font is PROVEN at n = 3 and n = 8 and the model validated at n = 3 (0 mismatches). Small tiered frames where both tiers work are proven too. `research/v3-proof.md` §12.

### `=?` for an expression without a result (v3 item 2.8, D57 draft, `research/v3-qmark-v2.md`)
- **Before (v2.1):** a recognised expression that got no result (an operand over its limit, an aborted shaping, CoreText's growth cap) showed a bare `=`, the same as text that is not an expression.
- **After:** CONFIRM's `=` states and the sealed `=` draw `=?` in the `=`'s own cell (a condensed `=` and a full-height `?`, drawing `stacked:D`; no layout change). A new Type 8 lookup REVEAL_EQ after REVEAL turns the `=` plain only next to a visible result glyph, so a plain `=` stands only next to the full, correct result. Copy, paste and PDF text still read `=`.
- **Measured (v3.0 run):** 0 plain `=` next to anything but the full correct result and 0 `=?` on a non-expression in all 24 engine sweeps (HarfBuzz 2.6.4 to 15.2.0, both fonts, plain and `ss02`) and both uharfbuzz sweeps; every cut in the tiered passes and NORMALIZE leaves `=?`. HarfBuzz suites 468,901 (Regular) and 468,946 (Strict) lines checked with the mark, 0 mismatches; CoreText, browsers, live typing and PDF text pass.
- **Limits:** a bare `=` remains for aborts in GLUE, TAG and CONFIRM and for `×` / `÷` with A over 20 digits; on HarfBuzz 15.2 and newer a `=?` can stand next to the full, correct result; visual only.
- **Cost (Regular, against `--qmark off`):** +2 glyphs (3,409), +1 lookup (144, 35 top-level), GSUB +44 B (189,272 B), WOFF2 39,336 B. `build_font.py --qmark off --variant-name NAME --output-dir DIR` builds the v2.1 `=` (its GSUB, GDEF, glyf, hmtx, cmap and post tables are byte-identical to the tiered font without the mark); the other drawings stay buildable (`--qmark wide|stacked|stacked:A|B|C`).
- **Proof (D59 re-run at n = 3):** the proof now shows a `=?` glyph as `=` plus a mark, so a mark left next to a result breaks it (removing REVEAL_EQ from the model: 27 / 27 shapes refuted). Shipped Regular PROVEN (27 shapes), small frames W3, W3/W1 1 and W3/W1 2 PROVEN (overflow shapes expect `=?`), mutation checks as expected. `research/v3-proof.md` §13.

### Division by a two-digit divisor (v3 item 2.1, D58 draft, `research/v3-div-v2.md`)
- **Before (v2.1):** `/` and `÷` took a one-digit divisor; `1000/37=` showed nothing.
- **After:** A of 1 to 20 digits ÷ B of two typed digits (leading zero allowed, `100/07=`) runs a non-restoring long division on a grid of Type 8 passes, with 8 fraction phases after the integer phases. Display (option (c), the user's decision): the exact decimal with the repetend barred when the expansion ends or repeats within 8 fraction digits (`1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`, `84/12=7`), otherwise the first 8 digits, truncated, and the cut marker `…` (`1/97=0.01030927…`). `5/00=E`; a three-digit B shows nothing; one-digit B keeps D55; `ss02` shows `q r rem` for every division (`1000/37=27r1`). The marker is written first, so no cut (abort, CoreText cap) can show a truncated decimal without it; its sealed form draws three small squares, not a digit block.
- **Lookups:** 19 new top-level lookups (KDIV_COPY, KDIV_EXPAND, KDIV_FILL_B, KDIV_CASCADE, KDIV_QREAD, KDIV_RREAD, KDIV_EQ0 to KDIV_EQ8, KDIV_DECIDE, KDIV_STATUS, KDIV_FREAD between MUL_READ and LOCAL; KDIV_FORM under `ss02` after CONFIRM); the comparison passes use mark filtering sets. With `=?`, the grid's recognised `=` draws `=?` too.
- **Cost (Regular, against `--div-digits 0`):** glyphs 3,409 → 4,004, lookups 144 → 163 (35 → 54 top-level), subtables 744 → 2,042, GSUB 189,272 → 303,166 B, WOFF2 39,336 → 58,100 B. Worst growth 59.6× (`1/10=`, target 64×, cap 128×); a grid division takes 0.6 to 1.7 ms on HarfBuzz 15 and is the heaviest line in HarfBuzz 14.x's op budget (about 22%, `research/v3-div-v2.md` §6.4); on HarfBuzz 2.x a line of about 23 to 28 or more short two-digit divisions is blank (output cap, D38, fail-closed).
- **Variant builds:** `build_font.py --div-digits 0 --variant-name NAME --output-dir DIR` builds without the grid; its GSUB, GDEF, glyf, hmtx, cmap, post and COLR tables are byte-identical to the v3.0 fonts before the grid (MEASURED).
- **Measured (v3.0 run):** `run_all.sh --no-safari --parallel` ALL GREEN, 0 SKIPPED (HarfBuzz 471,949 / 471,994 lines, 0 failures, 0 aborts; coverage 20,237 / 20,237 reachable; forced aborts 0 WRONG, 0 MISLEADING, 0 FALSE_MARK, and every cut inside a KDIV_* lookup leaves `=?`; the 24 engine sweeps, 378,122 cut shapings, the same; 8 sanitizer walks fit, 12.46% / 12.48% of the subtable cap; CoreText 3,580 / 3,580, worst growth 59.6×; browsers, PDF, live typing and the outline decoder pass); `test_div_v2` K = 2 145,943 lines per style, 0 failures, 0 aborts.
- **Proof (D59 re-run at n = 3):** the model loads the 48 `rlig` lookups, the grid's included (KDIV_FORM is display-only); shipped Regular PROVEN (27 shapes), validated AGREE (3,696,300 shapings, 96,000 per-lookup snapshots, 0 disagreements); the W3 frame and W3 with W1 = 1 and 2 PROVEN (45 shapes each); mutation checks all as expected. `research/v3-proof.md` §14.

### Keycap and VS16 are inert covered glyphs (RT6-A A2, RT6-B B2)
- **Before:** U+20E3 was uncovered, so in Regular it was a valid left boundary (`1⃣000/7=` showed `0`, `12⃣22+1=` showed `23`); VS16 was transparent to HarfBuzz's context matching (`1️000/7=` showed `1000/7`).
- **After:** both are covered like D54's inert glyphs (the keycap as a key frame, VS16 with no outline and no advance): `1⃣000/7=`, `1⃣+1=`, `1️000/7=` and `1️⃣2+3=` show nothing; a space after a keycap bullet computes (`1️⃣ 2+3=5`). New hand-written suite `rt6` (16 cases).

### Hidden default-ignorables are inert covered glyphs (RT7 F1, `research/RT7-fix.md`)
- **Before:** HarfBuzz does not skip the Mongolian free variation selectors or the TAG characters in GSUB but draws them with no width. Uncovered, each was an invisible boundary inside one run: `1234\u180b5678+1=` showed `12345678+1=5679` and `2+2=\u180b5` showed `2+2=45`, in both fonts, on every HarfBuzz.
- **After:** U+180B..U+180D, U+180F and U+E0020..U+E007F map to one glyph with no outline and no advance, inert like VS16: they show nothing. The Oracle's default-ignorable range now includes U+180F (HarfBuzz 15.2). New hand-written suite `rt7` (27 cases).
- **Cost (Regular):** +1 glyph (4,005), 0 lookups, 0 subtables (2,042; Strict 2,045; 8 sanitizer walks still fit), GSUB +2 B, TTF +1,252 B, WOFF2 +128 B.
- **Measured:** RT7's F1 sweep 0 WRONG on 2.6.4, 3.4.0, 14.2.1 and 15.2.0 (before 636 Regular, 18 Strict); CoreText no longer splits at any of the 100.
- **Docs:** the README's host rules and Known limits now carry RT7's measured browser and CoreText tables (F2 to F10): per-host split characters, Strict and written answers after a split, no no-break space after `=` in rule 2, word joiner, keycap fix and emoji fallback, `=?` gaps, right-to-left without isolation.

### Smaller fixes
- `build/*.stats.json`: `longest_backtrack` / `longest_context` are measured on the compiled rules (175 / 176), no longer a formula (174 / 175).
- `test_hb_versions.py`: the Arabic note says exactly what is tolerated on HarfBuzz ≤ 2.7 (Regular: a WRONG only on the 10 backwards-typed lines; Strict: none).
- The outline decoder reads a cmap-reached empty glyph (VS16) as its typed character.

### Still planned


See [versions/v3.md](versions/v3.md): division by three or more digits (K = 3 and 4 break the 64× growth target,
`research/v3-div-v2.md` §6.3), precedence and brackets, formal verification, and the multi-board fallback. D46
measured three prototypes for it (tiered rods, `=?`, multi-digit division); all three are in v3.0.

---

## v3.0 → v3.1 (released 2026-12-24, tag `v3.1`; D62)

Figures labelled MEASURED were measured on the v3.1 candidate (`research/v3-compact.md`, `research/v3-size.md`); sizes are from the shipped fonts.

### Division by a three-digit divisor
- **Before (v3.0):** a divisor of one or two digits. `1000/123=` showed nothing.
- **After (D62):** a divisor of one to three digits (K = 3). The display is unchanged (D58, option (c)): the exact decimal with
  the repetend barred, or 8 cut digits and `…`. `1000/123=8.1̅3̅0̅0̅8̅`. `ss02` shows the remainder form (`1000/123=8r16`). A divisor of
  four or more digits shows nothing.
- **How:** two grid trims make the grid fit the 64x growth target at K = 3. A is no longer padded to 20 digits for a grid
  division (a nested lookup KDIV_UNPAD_A), and no phase carries a dividend glyph (110 glyphs replace 10). K = 3 without the
  trims grows 68.8x.
- **Why not 4 digits:** `1/10=` at K = 4 grows 72.4x with the trims built (MEASURED) and 64.8x with every trim on paper. Target 64x.

### GSUB compaction
- **After:** Type 8 subtables with the same contexts and disjoint inputs are merged, and runs of Type 6 format 3 subtables become
  one class-based subtable. Regular: 2,042 subtables at K = 2 become 1,894; at K = 3 with the trims, 1,990 (2,157 without
  compaction), which keeps 8 sanitizer walks (12.15% of the cap).
- **Behaviour is identical (MEASURED):** 911,565 shapings, 0 differences; the same op costs on 6 HarfBuzz versions (182,741 cuts,
  0 differences).
- **It does not make the file smaller.** WOFF2 is +660 B on v3.0 Regular. It frees subtable room for K = 3.

### Unique short glyph names
- **Before:** every non-cmap glyph was named `uniXXXX.<internal name>` (D49).
- **After:** the same glyphs are named `uXXXX.<n>` (for example `u0020.1`), all unique. They save about 1.6 KB of WOFF2 against
  v3.0-style names on the same GSUB (MEASURED). PDF text extraction works on Chrome, Safari, Firefox and PDFKit; PostScript output
  draws the right glyphs. The build writes a glyph-ID map (`glyphcalc/build/GlyphCalc-<style>.glyphids.json`, never shipped)
  that the tests use.
- **Rejected:** shared names (`uniXXXX`, repeated; about -4 KB). Red team RT8-N: PostScript output drew wrong or missing results
  (`129+871=1000` printed as `129+871=` plus a row of `1`s; 91 of 142 runs wrong) and Apple FontValidator rejected the font.
  Post format 3 (no names) was rejected earlier: it breaks PDF copy from Safari and Firefox on macOS (D49 C-1).
- **New guards:** invariant 4c (unique names that read as the right PDF text), invariant 12 (Apple FontValidator, 0 failures and
  0 warnings on all three TTFs), and a PostScript leg in `test_pdf_text`.

### Fractions with a 3-digit denominator
- `1/128= inch` shows `0.0078125` and `640/480=` computes (RT8 K1), the same policy as dates without a year (D61). Dates with a
  year still do not compute.

### Cost
- Every grid division is about 35% slower (MEASURED): `1000/37=` 0.82 → 1.10 ms. This includes 2-digit divisions.
- The worst op share on HarfBuzz 14.2.1 goes from 22.0% to 28.9%.
- On HarfBuzz 2.x fewer long divisions fit on one line. They fail closed (blank, never a wrong digit).
- Worst growth 63.2x (`1/10=`; target 64x, cap 128x).
- Regular: glyphs 4,005 → 4,126, GSUB 303,168 → 317,464 B, WOFF2 58,592 → 59,720 B (+1,128 B). v3.1 is slightly larger than v3.0.
- A divisor longer than 3 digits (`5/0007=`) shows a bare `=`, not `=?` (RT8 K3).
- Worst growth 63.2x is reached by any one-digit A over a two-digit B (`9/99=`; RT8 K8).

### Unchanged
Version 3.100 and the font metadata (miri-san-so, OFL 1.1, D61). `+`, `−`, `×`, `=?`, chains, decimals and the guards behave as in v3.0.

### Still planned
A divisor-sized grid, so 2-digit divisions keep v3.0 speed. Precedence, brackets, the multi-board fallback, DirectWrite. Test hygiene: the tests hard-code an old scratch path (pre-existing since v1); make them use `tempfile`.
