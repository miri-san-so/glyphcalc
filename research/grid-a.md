# grid-a: a divisor-sized grid (design A), measured against v3.1 and grid-b's B0

Branch `grid-a` from v3.1 (5ef173b). Not merged, not tagged. Labels: **MEASURED** = built and run on this machine
(uharfbuzz 0.57.0 / HarfBuzz 15.x, Regular, `SOURCE_DATE_EPOCH=1798000000`); **ESTIMATE** = derived on paper.

**Verdict: doesn't fit as a separate grid; the variant that fits gains too little on top of B0. Stopped early on the
coordinator's instruction (B0 is the baseline to beat, by more than 15% on 2-digit divisions).**

## 1. Problem

v3.1 runs every grid division (`A/B=`, |B| = 2 or 3) on the K = 3 grid, so 2-digit divisions got about 35% slower
than on v3.0's K = 2 grid. The per-lookup profile (§4) shows why: KDIV_CASCADE is ~70% of a grid division's time.
Each Type 8 rule is one subtable, so a cell tries a few hundred subtables. A K = 3 block computes 5 columns
where K = 2 computes 4.

## 2. Two designs built (`--div-grid`, variant builds only; the default `uniform` is v3.1, byte for byte)

Common to both: CONFIRM gives a 2-digit divisor its own operator (`kd2Op_slash`, `kd2Op_divide`). The first B
digit's position tag is |B|: `sub @OPT_DIV' @KDT_2 by @KDOP_SMALL`, then the old rule for `@KDOP_BIG`. PAD writes
`kd2slot1..20` after it. KDIV_COPY copies the small slots with the same rules, written as two-glyph input classes
(`[kdslot_t kd2slot_t]' by [kdcp_v kd2cp_v]`), so COPY has no extra subtable. KDIV_EXPAND (Type 2, one subtable)
turns `kd2cp*` into the small blocks. From QREAD on, every pass is v3.1's: the K = 3 rules read both grids.

### 2.1 `sized`: a separate K = 2 grid (the brief's design A)

- Blocks of 5K+14 = 24 glyphs with their own cells, filled cells, row-1 c_0 glyphs and head blanks (the `kd2`
  family, +229 glyphs). B is not padded (|B| = K for both grids).
- K = 2 FILL_B rules in KDIV_FILL_B (+30 subtables).
- A second CASCADE, **KDIV_CASCADE2**: the K = 3 rules at K = 2 strides. Its inputs are the small cells, it reads
  the shared CASCADE outputs, and it uses `UseMarkFilteringSet @KMS_CASC2`. That adds about 400 subtables.
- Each small final block starts with a spacer `kd2sp` (a GDEF mark). FILL_B and CASCADE2 skip it. Then **KDIV_SPACER**
  (Type 1) turns it into the zero final cell `kdvF0_I0`, so a K = 2 final row reads `0 0 0 r1 r0` like a K = 3 final
  row. RREAD, EQ0..EQ8, DECIDE, STATUS and FREAD therefore stay shared. A full second set of comparison passes would
  cost about 230 more subtables (ESTIMATE: EQ1..EQ8 at K = 2 are 23 subtables each, plus EQ0, DECIDE, STATUS and
  RREAD).

### 2.2 `shared`: K = 2 inside the K = 3 lookups (the cheapest partial variant)

- A 2-digit divisor's block is v3.1's K = 3 block (29 glyphs, B padded with `kdpad` as in v3.1), except that every
  row's top cell c_{K+1} is a dummy: `kd2x`, or `kd2xF` in a final row.
- FILL_B never fills the dummy; it is only in the FILL_B wildcard class. The K = 3 CASCADE computes c_K .. c_0
  unchanged (b_2 = 0 from the pad); these are exactly the K = 2 grid's 4 cells.
- Three new CASCADE rules set the dummy from c_K's sign: `kd2x` becomes `kdvo9_I0` after a negative c_K and
  `kdvo0_I0` otherwise (ten's complement over K+1 = 4 digits, the K = 2 algorithm), and `kd2xF` becomes `kdvF0_I0`.
  The row heads then read the K = 2 sign.
- Nothing else changes, so the layout and the glyph count are v3.1's (growth 63.2×). Only 4 of the 5 columns run
  through CASCADE's ~400 subtables.

## 3. Measurements (Regular)

Timing method: `research/artifacts/grid-a/time_grid.py`, uharfbuzz in process. One Font per TTF; each line is shaped
once per font to warm up, then 201 rounds, each shaping the line once per font in turn (interleaved). A fresh
buffer per shaping; only `hb.shape` is timed. Median µs, glyph count in brackets. MEASURED. Raw data:
`research/artifacts/grid-a/time_regular.json`. B0 = grid-b's `--grid-order frequency` (361a0e7, cherry-picked here
as 846d7c1).

| line | v3.0 | v3.1 | **B0** | shared + B0 | sized + B0 | sized (no B0) |
|---|---|---|---|---|---|---|
| `1000/37=` | 642 (370) | 860 (403) | **563** (403) | 541 (403), −3.9% | 504 (351), **−10.5%** | 693 (351) |
| `1/97=` | 499 (298) | 680 (316) | **487** (316) | 466 (316), −4.2% | 438 (279), **−10.1%** | 550 (279) |
| `17/50=` | 537 (322) | 722 (345) | **420** (345) | 407 (345), −3.1% | 386 (303), **−8.1%** | 590 (303) |
| `1000/123=` | (no result) | 838 | **517** | 520 | 516 | 840 |
| `1/128=` | (no result) | 673 | **455** | 457 | 453 | 673 |
| `999/999=` | (no result) | 835 | **648** | 653 | 647 | 836 |
| `129+871=` (control) | 69.4 | 68.0 | 67.9 | 68.1 | 68.1 | 68.2 |
| `512*512=` (control) | 350 | 341 | 341 | 341 | 341 | 341 |

The percentages are against B0. A 3-digit divisor and the controls are unchanged within noise in both modes.
Without B0, `sized` gains 18–20% on v3.1 for 2-digit divisors (`1000/37=` 860 → 693) and `shared` gains 13%
(earlier 61-round run: 847 → 739).

| | v3.1 | B0 | shared + B0 | sized + B0 |
|---|---|---|---|---|
| subtables (MEASURED) | 1,990 | 1,990 | **1,991** | **2,422** |
| sanitizer full walks (by count: floor(16,384 / subtables); ESTIMATE, the binary search not run) | 8 | 8 | **8** | **6 ✗** |
| glyphs / lookups (MEASURED) | 4,126 / 164 | 4,126 / 164 | 4,170 / 164 | 4,355 / 166 |
| GSUB bytes (MEASURED) | 317,464 | 317,464 | 324,158 | 360,968 |
| WOFF2 bytes (MEASURED; ±500 B brotli noise) | 59,720 | 59,648 | 60,248 (+600) | 66,180 (+6,532) |
| worst growth | 63.2× | 63.2× | 63.2× (same layout; ESTIMATE) | 55.8× (`1/97=`: 279 / 5, MEASURED count; 3-digit `1/100=` 52.7×) |

Not measured, because the run stopped early: Strict, the HarfBuzz 14.2.1 op share, 2.6.4 packed long divisions,
the sanitizer binary search, test_invariants, and a forced-abort sweep. Expected (ESTIMATE): the `shared` op share
is at or below v3.1's, since it does no more work per glyph and has the same glyph count. `sized` has fewer glyphs
per 2-digit division (−12%), so 2.6.4's max_len blanks later.

## 4. Where the time goes (MEASURED, `research/artifacts/grid-a/profile_lookups.py`)

Method: for each top-level lookup L, a copy of the font keeps only the features' lookups up to L. The cost of L is
the difference between the medians of consecutive prefixes (41 interleaved rounds, `1000/37=`). Costs in µs; ±10
µs noise.

| lookup | v3.0 | v3.1 | sized | shared |
|---|---|---|---|---|
| KDIV_FILL_B | 42 | 63 | 51 | 62 |
| KDIV_CASCADE (sized: + CASCADE2) | 464 | 593 | 3 + 423 | 452 |
| KDIV_FREAD | 79 | 85 | 75 | 81 |
| KDIV_COPY | 7 | 32 | 32 | 33 |
| EQ0..EQ8 + DECIDE + STATUS (sum) | ~42 | ~80 | ~78 | ~79 |

CASCADE dominates. `sized` and `shared` cut it by computing 20% fewer cells. B0 cuts it by making each cell find its
subtable sooner. The two effects combine, but the cell saving is worth only 4–10% once B0 is in.

## 5. Correctness (MEASURED, uharfbuzz)

- `test_div_v2` (K = 3), quick suites on `sized`, `shared`, `shared + B0` and `sized + B0`: random 300, lengths 180,
  edges 57, overflow 60, multi 300, ss02 646. **All pass, 0 aborts** (property checks 249 / 120 / 39).
- `test_div_v2` suites exhaustive (every |A| ≤ 3 × |B| ≤ 3 as typed: the 1–3-digit × 1–3-digit check against the
  oracle and the Fraction property check), every-b and ss02 on `shared + B0` and `sized + B0`: each **134,200 / 134,200
  exhaustive (122,000 property checks), 1,980 / 1,980 every-b, 3,980 / 3,980 ss02, 0 failures, 0 aborts**
  (`research/artifacts/grid-a/results/`).
- Not run (early stop): test_invariants (the new `kd2*` glyphs, KDIV_CASCADE2 and KDIV_SPACER would show as expected
  differences in the lookup list and glyph lists), the forced-abort sweep, other engines.

## 6. Verdict

- **`sized` (a whole second K = 2 grid): doesn't fit.** It needs 2,422 subtables, 374 over the 2,048 that keep 8
  sanitizer walks (6 walks). Most of the excess is the second CASCADE (~400 Type 8 subtables, one rule per
  subtable). Type 8 has no class-based format, and K = 2 rules have a different context length from K = 3 rules,
  so compaction cannot merge them. With a full second set of comparison passes it would be about 2,650. It is the
  fastest variant (−8 to −10.5% on B0 for 2-digit divisors), but it pays 6.5 KB of WOFF2 and two sanitizer walks.
- **`shared` (K = 2 inside the K = 3 lookups): fits** (1,991 subtables, 8 walks, +44 glyphs, +0.6 KB WOFF2,
  growth unchanged). It gains only 3–4% on top of B0 (13% on v3.1 without B0).
- Neither clears the bar of more than 15% over B0. **Recommendation: ship B0 alone.** `shared` is a possible small
  add-on later: it carries the risk of new glyphs and a CONFIRM rule for a 3–4% gain.

## 7. Files and commits

- `glyphcalc/src/div_grid.py`: `sized_grid`, `split_grid`, `shared_grid`, `small_name`, the small inventory, classes
  (`emit_small_classes`), FILL_B (`emit_small_fill_b`), `emit_cascade(..., small=True)` (KDIV_CASCADE2),
  `emit_spacer`, `shared_phase_block` and the dummy rules, and the GDEF additions.
- `glyphcalc/src/constants.py`: `DIV_GRID_*`, `KDIV_GRID_STATE`, the `kd2` names, and the lookups added to the
  lookup list.
- `glyphcalc/src/build_font.py`: `--div-grid {uniform,sized,shared}` (needs `--variant-name`, K = 3 and the trims),
  and `sized_growth_ratio`.
- `research/artifacts/grid-a/time_grid.py` (timing), `profile_lookups.py` (per-lookup cost), `time_regular.json`,
  `results/`.
- Build: `SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --boundary loose --div-grid shared
  --grid-order frequency --variant-name GridASB --output-dir DIR`.
