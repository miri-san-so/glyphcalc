# v4 C1: the running-total register for × (D67, v4 work in progress)

Branch `v4-mul`, from `v4-merge80` (19596c7, v3.4 plus 80 merged subtables). v4 work in progress, not merged, not a release.
Built from the C1 gate prototype (every gate GO; session notes, not in the repo). Division is replaced separately (D68,
branch `v4-div`); this branch does not touch division code.

Labels: **MEASURED** = run on this branch's fonts on this Mac. **PROVED** = argued here and checked by a model or the font.
**ESTIMATE** = arithmetic only. **INFERRED** = read from source or docs.

---

## 0. Summary

| Question | Answer |
|---|---|
| What changed | `×` no longer builds a grid of \|B\| rows of N+1 cells. It keeps **one row of 2N+1 cells** after `=` and adds a·b_p·10^p into it place by place (§1). 62 top-level lookups replace the grid's 4. |
| Same output? | **Yes, on every line checked.** check4 mul-equal 4,164,991 lines and regression 151,350 lines against the v3.4 fonts (Regular and Strict, plain, ss01 and ss02): 0 differ, 0 wrong (MEASURED). |
| Faster? | **20 × 20: 4.5 times faster** (1,460 → 325 µs); 4 × 4 3.0×, 9 × 9 3.8×, 1 × 20 3.2×, 20 × 1 2.3× (MEASURED, §6). With the shared glyph-ID layout (§6.1) every non-`×` line is within −5% to +1% of v3.4 and no register lookup walks it (MEASURED). |
| Subtables | x lane **274** (budget 310). Regular 1,921 → **2,033**, Strict 1,922 → **2,034** (limit 2,048: still 8 sanitizer walks, 12.5%). |
| Glyphs | 3,970 → **6,542** (+2,572: the register's cell families, §3) plus 890 layout fillers = 7,432 IDs. TTF 497,144 → 573,464 B, WOFF2 59,984 → 64,772 B (Regular; 63,400 B without the layout). |
| Fail-closed | test_abort_safety WRONG 0 (both styles); cut4 on five engines: 400,849 cuts, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK (MEASURED, §4). |
| Old grid | `--mul-grid ripple` rebuilds the v4-merge80 Regular and Strict TTF and FEA **byte for byte** (MEASURED with `cmp`, `SOURCE_DATE_EPOCH=1798000000`). `--mul-grid csa --variant-name X` still builds v3.3's grid. |

---

## 1. Design

PAD writes, after the confirmed `=` of `×` (`eqX`):

    eqX  mZ × N (cells 2N .. N+1)  mBLT (cell N)  mBL × N (cells N-1 .. 0)  mEND

Cell 0 is next to `mEND`. A is padded to N digits as before; CONFIRM's B digits are the `bx*` row heads (GDEF ligatures).

| Lookup (in LookupList order) | Type, flag, subtables | What it does |
|---|---|---|
| MUL_LOAD_A | 8, IgnoreLigatures IgnoreMarks, 14 | Cell k < N reads a_k at view distance N+3 (`mM{a}_0`); the cell just above A's top digit (a pad cell, or `mBLT` when \|A\| = N) becomes the window's top cell `mM0_0`; the cells above it become `mZ` (a GDEF mark). |
| MUL_B_OPEN | 1, –, 1 | Every `bx*` becomes `mBo{v}`, a base glyph that draws v, so the register's view sees B. |
| per place p = 0 .. N-1: MUL_SHIFT_p (p ≥ 1) | 6 Format 2, –, 1 | A cell `mC` takes `a` from its right neighbour (`MULR_SHIFT{v}`), so A moves one cell up; the window's bottom cell (right neighbour `mF` or `mEND`) retires to `mF{d}` (`MULR_RETIRE`); the `mZ` just above the window becomes its new top cell `mM0_0`. |
| MUL_XB_p | 6 Format 2, IgnoreLigatures IgnoreMarks, 1 | For p ≥ 1 the open B digit next to `eqX` (b_{p-1}) is used up first (`MULR_TAKE_B`: `mBo` → `mBd`, a ligature, so the view skips it). Then the window's top cell reads the open digit next to `eqX`, b_p, and writes `mL` (B's top place) when the multiplication operator stands left of b_p, else `mP`; every other window cell copies x from its left neighbour. Once B is used up nothing matches. |
| MUL_ACC_p | 8, –, 10 (ACC_0: 9) | One subtable per carry-in c: s = r + a·x + c. `mP{x}_{a}_{r}` → `mC{carry}_{a}_{digit}`; `mL` → `mK{carry}_{digit}` (final). |
| MUL_REG_READ | 8, –, 1 | The completion chain: from `mEND` leftwards, `mF` / `mK` / `mZ` become the product rod digits `xr{d}` only next to `mEND` or an `xr`; `eqX` becomes `eqXV` only next to an `xr`, so only when every cell of the expression is final. |

ZEROS, SEAL and REVEAL are v3.4's with three small hooks: ZEROS blanks the leading zeros after `eqXV` (as after `eqX`
before), its new rule `sub @MR_OPEN @XR_ALL' by dead` kills a rod digit next to an open register cell (a B of more than N
digits, §4), and SEAL's `@EQ_SEALABLE` holds `eqXV`. OVERFLOW_ANY no longer holds `ovfX` (no top rod). GDEF: `mBd*` are
ligatures, `mZ` is a mark.

**Work per place.** The window at place p is cells p .. p+\|A\| (\|A\|+1 cells). Cells below it are `mF` (outside the coverage
of SHIFT, XB and ACC), cells above are `mZ` marks (XB skips them, SHIFT tests each once). A place costs \|A\|+2 nested calls in
SHIFT and \|A\|+1 in XB; ACC, LOAD_A and READ make none. Places p ≥ \|B\| find nothing in coverage.

**Bounds (PROVED, the same lemma as `research/mul-ripple.md` §2).** carry-in c ≤ x by induction along the window (the bottom
cell's carry-in is 0; c ≤ x gives s ≤ 9 + 9x + x = 10x + 9, so the carry out is ≤ x), so s ≤ 99 (the builder raises if a sum
would reach 100). At place 0 every r is 0, so c ≤ x − 1 and ACC_0 has no carry-in 9 subtable. The window's top cell holds
a = 0 and r = 0 when its place starts, so its carry out is 0 and nothing leaves the window; \|A\| + \|B\| ≤ 2N keeps cell 2N
unused.

### 1.1 The redesign that fits the sanitizer limit

The first build (checkpoint 1, e70f3e9) tagged B's digits with their place (`MUL_TAG_B`: 20 Type 8 subtables writing
`mB{p}_{v}`). That gave 294 x subtables and totals of 2,053 (Regular) and 2,054 (Strict), over the 2,048 that keeps
8 sanitizer walks (INFERRED: 16,384 / 2,053 leaves 7 full walks). The shipped design (checkpoint 2) needs no position tags: MUL_B_OPEN opens every B
digit (1 subtable), and MUL_XB_p uses up b_{p-1} itself (`MULR_TAKE_B`, nested, merged into XB's existing subtable by
`gsub_compact`), so the open digit next to `eqX` is always b_p. ACC_0 also dropped its carry-in 9 subtable. 274 subtables,
totals 2,033 / 2,034 (MEASURED).

## 2. The build flag and the build checks

- `build_font.py --mul-grid {register,ripple,csa}`, default `register` (`constants.MUL_GRID_CHOICES`, `DEFAULT_MUL_GRID`).
- `ripple` may build under the shipped name (`constants.MUL_GRID_SHIPPED_NAME`), so that `--mul-grid ripple` reproduces the
  v4-merge80 fonts byte for byte; `csa` still needs `--variant-name`.
- **Format 2 assertion** (`mul_register.check_compiled`, run after feaLib and again after compaction): every MUL_SHIFT_p and
  MUL_XB_p subtable must be Type 6 Format 2, so a silent Format 3 fallback of feaLib fails the build (MEASURED: 39 of 39).
- **Budget assertion:** the x lane (top-level lookups plus the nested lookups they call) must be at most
  `constants.MULR_SUBTABLE_BUDGET` = 310 subtables, or the build fails. `build/*.stats.json` reports it as `mul_subtables`.
- The code is in `glyphcalc/src/mul_register.py`; `gsub_program.py`, `constants.py`, `glyph_inventory.py` and the front end
  (PAD, ZEROS, SEAL) have small, separated `if` blocks for register mode.

x lane subtables (MEASURED, Regular and Strict): MUL_LOAD_A 14, MUL_B_OPEN 1, MUL_XB_* 20, MUL_ACC_* 199 (9 + 19 × 10),
MUL_SHIFT_* 19, MUL_REG_READ 1, nested lookups 20 (20 lookups after compaction): **274**.

## 3. Size (MEASURED, `build/*.stats.json`, `SOURCE_DATE_EPOCH=1798000000`)

| font | glyphs | lookups / top-level | subtables | GSUB | TTF | WOFF2 |
|---|---|---|---|---|---|---|
| Regular | 7,432 (3,970) | 167 / 112 (109 / 54) | 2,033 (1,921) | 323,328 B (325,850 B) | 573,464 B (497,144 B) | 64,772 B (59,984 B) |
| Strict | 7,432 (3,970) | 167 / 112 (109 / 54) | 2,034 (1,922) | 326,660 B (328,832 B) | 576,832 B (500,160 B) | 65,168 B (59,756 B) |
| LCD | 7,432 (3,970) | 167 / 112 (109 / 54) | 2,033 (1,921) | 323,328 B | 574,032 B (497,712 B) | 65,020 B (59,624 B) |

(v4-merge80 in brackets.) 7,432 = 6,542 glyphs + 890 empty layout fillers (§6.1). `--glyph-layout natural` builds the 6,542-glyph
order without them (Regular GSUB 321,570 B, TTF 552,312 B, WOFF2 63,400 B; byte for byte v4-mul 0474ca0): the layout costs
WOFF2 +1,372 B Regular, +1,420 B Strict, +1,052 B LCD, and GSUB +1,758 B (+2,108 B Strict). Before F/S (§6.1) it was 6,736 IDs
(194 fillers) and +692 B of WOFF2. The new glyphs are the cell families: `mM` 100, `mP` and `mL` 1,000 each, `mC` 1,000, `mK` 100,
`mF` 10, `mBo` / `mBd` 20, plus `mZ`, `mBL`, `mBLT`, `mEND`, `eqXV`; the grid's `xf`, `xs`, `topX`, `rodX` and `ovfX` are not made.
GSUB is 4,280 B smaller. Room under the 2,048 budget: 15 (Strict 14), from 127 / 126.

## 4. Verification (all MEASURED)

Every row below was re-run on the build with the shared glyph-ID layout (§6.1), except test_coverage, which was not re-run. Its
rules and output are unchanged: check4 passes, and 48,009 shapings per style match the natural order (INFERRED unchanged).
Logs: `research/artifacts/v4-mul/layout/`.

| Check | Result |
|---|---|
| check4 `mul-equal` (Regular, Strict; plain, ss01, ss02) | 4,164,991 lines, 0 differ from v3.4, 0 wrong (exhaustive 0..999 × 0..999, random 1..20-digit operands, width pairs, overflow, packed, prose, malformed, mixed contexts) |
| check4 `regression` | 151,350 lines, 0 differ, 0 wrong |
| test_invariants | 384 / 384 (Format 2, wildcard ranges incl. MRW_LOAD in 1 range, GDEF with `mBd*` ligatures and `mZ` mark, lookup types and flags) |
| test_harfbuzz `--exhaustive` | Regular 471,988 / 471,988, Strict 472,033 / 472,033, 0 aborts |
| test_abort_safety | Regular 16,825 aborted shapings, Strict 16,785: WRONG 0, MISLEADING 0, FALSE_MARK 0; every long `×` line hits MUL_LOAD_A, MUL_XB_0 and MUL_ACC_0 (and place 1 for a B of 2+ digits) |
| cut4 (HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 15.2.0; Regular, Strict; plain, ss02) | 399,693 cuts (400,849 before the layout): 0 WRONG, 0 MISLEADING, 0 FALSE_MARK; pending blocks only on 15.2.0 |
| measure_sanitizer_budget | 8 full walks, 12.5% (Regular and Strict; subtable cap 12.41% per walk) |
| test_hb_versions | 12 / 12 (2.6.4 .. 15.2.0, both styles), worst sanitizer budget 10.71% (2.6.4; 10.73% before the layout) |
| test_coretext (Apple CoreText, macOS 14) | Regular and Strict 3,580 / 3,580 against the oracle, glyph streams identical to HarfBuzz 3,571 / 3,571, `=?` marks 646 / 646 (Strict 246 / 246); worst growth ratio 63.2× Regular, 52.83× Strict (division, unchanged; limit 64×, cap 128×); `1*2=` 85 → 65 glyphs (21.25× → 16.25×) |
| op share of `×`, worst line (rt4probe, unlimited budget, 800 length-pair lines + packed lines) | 2.6.4 **38.02%** (20 × 20 nines; v3.4 17.03%), 3.4.0 / 8.0.0 / 11.0.0 2.38%, 14.2.1 **6.90%** (six packed `9×9=`; v3.4 36.62%), 15.2.0 0.54% |
| test_coverage | PASS both styles: 374,306 / 374,306 reachable mappings observed, 293,005 proven unreachable of 667,311 defined, 0 reachability failures, 0 wrong, 0 aborted (Regular 133,992 lines, 5,135 s; Strict 134,021 lines, 4,935 s). The register's share: 359,466 reachable, 287,908 claimed, of 647,374. v3.4: 19,392 / 19,392 of 26,289 on 115,603 lines |
| `--mul-grid ripple` rebuild | Regular, Strict and LCD TTF, WOFF2 and FEA identical to v4-merge80 19596c7 (`cmp`; no lane, so no layout) |
| test_glyph_blocks | 20 / 20 (`--natural-dir`, `--baseline-dir` v3.4; peak RSS 224 MB): the residue partition on the font's IDs, 890 fillers as planned, the same glyph names and clusters as `--glyph-layout natural` on 16,003 lines × plain, ss01, ss02 (48,009 shapings per style, 0 differ), and on prose the walk set of v3.4 (check 5) |

On 2.6.4 to 11.x nested calls count against the budget, and the register makes |A|+2 of them in each SHIFT and |A|+1 in each
XB, so its worst share there is higher than the grid's (which made none); 38% stays under the prototype's 50% gate. On 12 and
later the register is far cheaper than the grid.

### 4.1 GDEF changes

Compared by source glyph name, v4-merge80 against v4-mul (`build/*.glyphids.json` and the GDEF table of the Regular and
Strict fonts, MEASURED):

| GDEF item | Change |
|---|---|
| Class of any glyph that exists in v4-merge80 | **none** (0 of the 3,307 shared glyphs changes class) |
| New ligatures (class 2) | `mBd0` .. `mBd9` (10): a used-up B digit, skipped by MUL_LOAD_A and MUL_XB_p (IgnoreLigatures) |
| New mark (class 3) | `mZ` (1): a register cell above the window, skipped by MUL_LOAD_A and MUL_XB_p (IgnoreMarks) |
| New base glyphs (class 1) | 3,224: `mP*`, `mL*`, `mC*` 1,000 each, `mM*` and `mK*` 100 each, `mBo*` and `mF*` 10 each, `mBL`, `mBLT`, `mEND`, `eqXV` |
| Glyphs not made in register builds | 663 grid glyphs: `xfP/Q/R*`, `xsP/Q/R*` (100 each), `xbLb/Lt/Mb/Mt/T/U*` (10 each), `topX`, `rodX`, `ovfX`; 533 base, 130 marks, used only by the grid's MUL_* lookups; `--mul-grid ripple` still makes them |
| Mark filtering sets | **unchanged** (2 sets, 1 and 72 glyphs, the same glyphs); the register adds no set and uses none |
| Mark attachment classes | unchanged (none on new glyphs) |

Class counts: base 3,201 → 5,892, ligature 565 → 575, mark 203 → 74. Shared IgnoreMarks / IgnoreLigatures lookups only
see `mZ` and `mBd*` on `×` lines after the confirmed `=`, where check4 found the visible output unchanged.

## 5. Coverage model (`tests/coverage_mul_register.py`)

The register defines 647,374 non-identity mappings in its 62 lookups (MEASURED, Regular). test_coverage needs every
one of them either observed or claimed unreachable with a reason, so the register gets its own model, in the way of D65's
ripple claims and `coverage_div.py`:

- **Local states.** At place p, window cell k holds a = a_{k-p}, r = digit k of A·(B mod 10^p) and the carry c of cell k−1.
  Places 0 and 1 are searched exhaustively (an automaton over the digits of A: place 0 tracks the row's carry and the last
  two digits of A; place 1 the carries of row 0 and of the place-1 row and the last two digits of A; every x and b_0).
  Places ≥ 2 are bounded by the arithmetic alone (r, r' ≤ 9, c' ≤ x). The bound is reached: B = B'·10^(p−1) makes place p
  behave as place 1 of B', and the 29 MUL_SHIFT states the bound allows beyond place 1 have literal place-2 witnesses
  (`PLACE_TWO_WITNESSES`, found by a random search of the arithmetic). Counts: place 0 has 460 ACC, 1,200 SHIFT and 91
  RETIRE states; place 1 5,500, 5,561 and 505; places ≥ 2 5,500, 5,590 and 505.
- **Claims** (`register_claims`), from the rule families of `mul_register.py`, not from the font: XB_0 and ACC_0 inputs
  with r ≠ 0 (at place 0 every running digit is 0), ACC_0 carry-ins above x − 1, ACC_p (p ≥ 1) carry-ins above x, and the
  MUL_SHIFT_p cells no search or bound produces. That is 287,908 claimed mappings; the other 359,466 are reachable (MEASURED: test_coverage's extraction of the Regular font against the model, 0 claims observed, 0 claims not defined).
- **Witness lines** (`register_lines`, suite `register`, 18,389 lines): greedy walks through the place-0 and place-1
  automata that hit every state (a breadth-first path for the few a walk misses), the place-1 lines repeated at every place
  p (B'·10^(p−1)), the place-2 witnesses at every place ≥ 2, and all-zero lines of every \|A\| for MUL_LOAD_A.
  `simulate_line` (a cell-by-cell simulation of one line) checks when the lines are built that they write every reachable
  mapping and nothing else; it also matches the font's traced mappings line by line on 6,000 lines (3,000 witnesses, 3,000
  random lines with \|B\| up to 23; 0 mismatches, MEASURED).

## 6. Speed (MEASURED, `research/artifacts/v4-mul/`)

Method: `research/artifacts/v4-mul/bench4.py`, which reuses the plan-3.5 bench (`bench.py`: same cases, seed 35, the same
correctness checks of every timed line, the same decoding of the other font). uharfbuzz 0.57.0 (HarfBuzz 15.0.0), no features,
the four fonts interleaved per run, warm-up 10, 301 timed runs per font per line, per line the median, per case the median over
5 random pairs (one line for the two named products). Only `hb.shape` is timed. "Theirs" is the other arithmetic font of the
plan-3.5 bench (shaped only). v3.4 is the released Regular (`old34`). The host was shared (load average about 10 on 10 cores),
so read the columns against each other, not as absolute figures; a first run with 101 runs gave the same ratios within 5%.

| case | v3.4 µs | theirs µs | **v4-mul Regular µs** | v4-mul Strict µs | v3.4 / v4 | theirs / v4 | output glyphs v3.4 / v4 | checks |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `4x4` | 231.3 | 386.7 | **77.8** | 77.8 | 2.97 | 4.97 | 151 / 68 | OK |
| `9x9` | 499.6 | 472.2 | **132.4** | 131.9 | 3.77 | 3.57 | 261 / 73 | OK |
| `20x20` | 1,459.8 | 651.4 | **324.6** | 321.0 | 4.50 | 2.01 | 503 / 84 | OK |
| `1x20` | 422.3 | 425.7 | **131.1** | 131.1 | 3.22 | 3.25 | 503 / 84 | OK |
| `20x1` | 230.8 | 522.2 | **98.9** | 99.0 | 2.33 | 5.28 | 85 / 65 | OK |
| `123456789×987654321=` | 512.5 | 482.2 | **138.8** | 138.4 | 3.69 | 3.48 | 261 / 73 | OK |
| `125125*12512521=` | 331.1 | 416.2 | **102.1** | 102.2 | 3.24 | 4.08 | 239 / 72 | OK |
| `125125×12512521=` | 331.0 | 415.8 | **102.2** | 102.0 | 3.24 | 4.07 | 239 / 72 | OK |
| `3+3` | 88.3 | 329.0 | **90.1** | 91.5 | 0.98 | 3.65 | 57 / 57 | OK |
| `3-3` | 78.4 | 335.0 | **80.1** | 81.4 | 0.98 | 4.18 | 57 / 57 | OK |
| `20+20` | 291.5 | 353.3 | **294.1** | 294.8 | 0.99 | 1.20 | 91 / 91 | OK |
| `20-20` | 230.2 | 346.3 | **232.8** | 233.5 | 0.99 | 1.49 | 91 / 91 | OK |
| `20/1` | 70.0 | 821.0 | **71.8** | 72.0 | 0.98 | 11.44 | 45 / 45 | OK |
| `20/3` | 1,636.6 | 797.0 | **1,700.9** | 1,702.1 | 0.96 | 0.47 | 867 / 867 | OK |
| `3/2` | 568.3 | 601.8 | **637.2** | 635.4 | 0.89 | 0.94 | 374 / 374 | OK |

(Strict lines get one leading space, its boundary rule.) Every timed line of every font is correct (63 of 63 per font).
The `×` buffer is now 3N + \|B\| + 4 glyphs (A padded to N, the operator, B, `=`, 2N+1 cells and `mEND`: 84 for 20 × 20, from 503).
"v4-mul" is ahead of the other font on every `×` case, 20 × 20 included (2.0×), where v3.4 was 0.45×.

### 6.1 The cost on other lines, and the shared glyph-ID layout

**Before the layout (v4-mul 0474ca0, MEASURED):** `+` and `−` were 1 to 2 µs slower and grid divisions 4% to 12% slower. The
register lookups do not run on those lines, but HarfBuzz skips a lookup without walking the buffer only when the lookup's
glyph digest misses the buffer's digest (`hb-ot-layout.cc`, `hb_ot_map_t::apply`). The digest is three 64-bit masks of the
glyph ID shifted by 4, 0 and 6 (`hb-set-digest.hh`). The shift-6 mask keys on the residue (ID >> 6) & 63, which repeats every
4,096 IDs. The register's `mC` cells at IDs 3,735 .. 4,734 alias IDs 0 .. 639 (digits, `+`, `=`), so 19 register lookups walked
every `+` line, and 61 of 62 walked `1000/37=`. Controls: without the register lookups in `rlig`, and the ripple build, both
time like v3.4.

**The fix (`glyph_blocks.py`, branch `v4-layout`, research/v4-glyph-blocks.md):** `mul_register.layout_categories` tags the
×-only glyphs M (confirmed × operators, `mBL mBLT eqX eqXV`, `bx*`, `mBo* mBd*`, every register cell, `xr*`). MUL_ACC's 2,000
product cells `mP* mL*` are a sub-category `M/P`. The one-digit division and the grid are D. A junction keeps MUL_LOAD_A's
wildcard (`pad aV* | opV_x mBL mBLT eqX`) one ID range. Result: 6,736 IDs (194 fillers), 2 laps, residues F 16 / M 11 /
M/P 17 / D 20.

**F/S (v4-layout 7369ebd):** that layout put the front end's states on the letters' residues, so `a`×400 walked CONFIRM,
PAD, FETCH_1..4, NORMALIZE and ZEROS: 103 µs against v3.4's 25, `hello world` 5.7 against 1.5 (the lead's MEASURED
table). Every untagged glyph that plain text never carries is now `F/S`: 7,432 IDs (890 fillers), residues F 5 / F/S 15 /
M 16 / M/P 16 / D 12. Prose walks exactly v3.4's lookups (test_glyph_blocks check 5). MEASURED against v3.4 (time_ops,
two runs): fox ×10 +0%, `a`×400 +4% to +5%, `hello world` +7% to +10% (+0.15 µs); calculator lines −7% to +3%; `7*5=`
−61%. The prose overhead is the skip check of the 58 extra top-level lookups, not the layout (research/v4-glyph-blocks.md
§2). The table below is the run before F/S. check4 mul-equal and regression on the F/S build: 0 differ, 0 wrong.

Why `M/P` (MEASURED and emulated): with M as one category, the 2,000 cells covered all 28 M residues. Inside each walked
MUL_ACC (10 subtables, the same coverage), HarfBuzz checks every buffer glyph against the lookup's and each subtable's digest
before the coverage search. `mZ` and the other register glyphs then passed those checks: 9,777 subtable checks on `7*5=`
against 968 in the natural order (emulated, `false_pass.py`), and `7*5=` took 88 µs against 46 (MEASURED). With `M/P` it is
935 (emulated) and 45 µs (MEASURED).

Gate results (MEASURED, uharfbuzz 15.0, 301 interleaved runs, two runs, against the v3.4 release fonts):

| line | v3.4 | v4-mul + layout | change | lookups walked (v3.4) | register lookups walked |
|---|---|---|---|---|---|
| `129+871=` | 69 µs | 69 µs | 0% | 22 (21) | 0 |
| `1000/37=` | 448 | 445 | −1% | 33 (35) | 0 |
| `17/5=` | 21 | 20 | −4% to −5% | 18 (19) | 0 |
| 20-digit `−` | 159 | 161 | +1% | 22 (23) | 0 |
| `1.5+2=` | 53 | 53 | 0% | 22 (23) | 0 |
| `2+3+4=` | 57 | 58 | 0% to +1% | 22 (22) | 0 |
| `1000/123=` | 457 | 455 | −1% | 33 (35) | 0 |
| `7*5=` | 120 | 46 | −62% | 77 (19) | 62 |

The register walks no non-`×` line. The same holds on `3-3=`, `20/3=`, `3/2=`, `123/45=`, a 20-digit `+`, `0.5-0.25=`,
`1+2+3+4+5=` and `Total 12+5= ok`, each within −3 to +0 lookups of v3.4. Against v4-mul without the layout, ÷ is −12% and `+`
is −1% to −2%. The `×` lines are unchanged (20 × 20 262 → 263 µs, `4×4=` 45 → 45). Logs: `research/artifacts/v4-mul/layout/`.

### 6.2 Op share (MEASURED, `research/artifacts/v4-mul/ops4.txt`)

rt4probe of each engine with an unlimited budget, every length pair 1..20 × 1..20 (nines and one random line), five packed
lines and D65's worst line `999×99999999999=`, against the engine's budget for the line's length:

| engine | v4-mul worst | v3.4 worst | 20 × 20 nines v3.4 → v4 | `999×99999999999=` v3.4 → v4 |
|---|---|---|---|---|
| 2.6.4 | 38.02% (20 × 20 nines) | 17.03% (six packed `9×9=`) | 6.14% → 38.02% | 8.50% → 18.75% |
| 3.4.0, 8.0.0, 11.0.0 | 2.38% | 1.06% | 0.38% → 2.38% | 0.53% → 1.17% |
| 14.2.1 | 6.90% (six packed `9×9=`) | 36.62% (3 × 11 nines) | 11.79% → 3.54% | 36.62% → 3.84% |
| 15.2.0 | 0.54% | 2.66% | 0.85% → 0.24% | 2.34% → 0.29% |

HarfBuzz up to 11.x counts nested calls, which the grid never made; the register makes 2·\|A\|+3 per place, so its share
rises there and stays under the prototype's 50% gate. From 12 on, where every glyph test counts, the register is 3 to 10
times cheaper than the grid on long products.

## 7. Open points

- 15 (Strict 14) subtables of room under 2,048 is thin. The division replacement (D68) is expected to free the KDIV
  subtables (INFERRED from its plan); until it lands, any new subtable needs a matching saving.
- The register adds 2,572 glyphs and about 3.4 KB of WOFF2; the shared layout adds 890 fillers and 1.4 KB (§3, §6.1).
- The combined v4 font (this register plus D68's serial division on the same layout) is ESTIMATED at about 9,400 glyphs,
  9,600 to 9,850 IDs in 3 laps and 66.8 to 67.5 KB of WOFF2 (+6.6 to +7.3 KB over v3.4's 60,192 B). It is re-measured when
  the two lanes are merged; any big D family whose lookups walk with other D glyphs needs a sub-category like M/P.
