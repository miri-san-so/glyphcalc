# grid-b: the divisor-sized grid (design B) and the subtable-order win (B0)

Branch `grid-b` from the v3.1 tag (5ef173b). Not merged and not tagged. Labels: **MEASURED** means built and run
on this machine; **ESTIMATE** means argued on paper. Fonts were built with `SOURCE_DATE_EPOCH=1798000000`. The
machine was shared with other agents during the runs, so every timing interleaves the fonts run by run.

## 0. Answer in short

- **Where the time goes (MEASURED, §2).** KDIV_CASCADE is about two thirds of a grid division's time: 435 µs
  of 636 µs for `1000/37=` on v3.0, and 573 µs of 859 µs on v3.1. It accounts for 62% of v3.1's slowdown. The
  rest comes from the EQ passes (14%), FILL_B (10%), COPY (10%, the trim's null slots) and FREAD (5%).
- **The main cost, at any K, is the order of the subtables.** Block size and rule count only multiply it. Each CASCADE cell tried
  about 83 failing subtables before its own. The most common carry tags (A0, A1, Sm1) were in the middle of a
  19-tag list, and the digits were tried in the order 0..9, so 9, the most common digit, came last. v3.0 had the
  same order. K = 3 only made each of those failed attempts more numerous (+21% cells) and longer (+1 glyph per
  walk).
- **B0 (`--grid-order frequency`) recovers all of the slowdown and more.** It changes only the order of subtables
  inside groups of mutually exclusive rules: the carries and digits in CASCADE, and the hidden rule first in each
  FREAD rod. The glyphs, the subtable count (1,990 / 1,991), the GSUB size, every output and every op count stay
  the same. Time as a fraction of v3.0's: `1000/37=` 0.78, `1/97=` 0.99, `17/50=` 0.66. As a fraction of v3.1's:
  `1000/123=` 0.57, `1/128=` 0.66, `999/999=` 0.67 (§4.1, MEASURED). **Two-digit divisions are now at or below
  v3.0's time, and three-digit divisions are 33 to 43% faster than on v3.1.**
- **Design B proper (blocks sized to |B|) is not feasible under the sanitizer budget (§3).** CASCADE and FILL_B
  read at the row stride K + 3, and every column is computed and read. No ignore flag, mark filtering set or
  ligature skip can hide a column without also hiding the value it carries. A narrow block therefore needs its own
  CASCADE, FILL_B, EQ, DECIDE, STATUS and RREAD rules: about 760 more subtables (ESTIMATE, from the counts below).
  That gives about 2,750 against the 2,048 that keep 8 sanitizer walks; v3.1 has 58 to spare. After B0, the
  speed it would buy is also small: about 17% fewer cells in CASCADE.

## 1. What reads depend on K (from the lookups)

| lookup | flag / view | read | distance | depends on block width? |
|---|---|---|---|---|
| TAG, CONFIRM | none | B digit positions | per-position rules up to K | width of B only |
| PAD | Type 2 | B padded to K (`kdpad`, ligature); N slots; ss02: K remainder rods | | yes (K rods) |
| KDIV_COPY | none | slot t reads A position t | 2t | no |
| KDIV_EXPAND | Type 2 | the block | 5K + 14 glyphs | yes (the layout) |
| KDIV_FILL_B | IgnoreMarks | copy b from the row to the right; row 1 from the previous phase; first phase reads B | K + 3; K + 2; K | **yes** |
| KDIV_CASCADE (400 subtables) | none | right neighbour; previous row, same column; row 1 from the previous phase's remainder; heads | 1; K + 3; K + 3; K + 3 | **yes** |
| KDIV_QREAD | IgnoreLigatures, marks {null} | head 4 of slot p | 2(N − p + 1) | no (blocks show only head 4) |
| KDIV_RREAD | IgnoreLigatures, marks {null, cells} | slot 1's final-row cell j | 2N + K + 2 | **yes** (K + 2 final cells visible) |
| KDIV_EQ0..8, DECIDE, STATUS | IgnoreLigatures, marks {cells} | the same column `shift` phases away | shift × (K + 3) | **yes** (a phase is K + 2 cells + head 4) |
| KDIV_FREAD | IgnoreLigatures, marks {null} | head 4 of fraction phase k | 2N + 2k + 1 | no |

The v3.1 trims change no distance in QREAD, FREAD or the comparison passes, because those passes ignore
ligatures and the dividend glyphs were ligatures. Here the reads that depend on K read the very cells that would
be removed:

- **CASCADE** computes every cell from its right neighbour (distance 1) and from the same column one row to
  the right (distance = row width + 1). Rows must be laid out row by row: row r's operation depends on the sign of
  row r − 1, which is known only once that whole row is computed. A column-major layout, which would make the
  distances independent of K, therefore breaks the raster order. Hiding a column with a flag hides it from its own
  readers too. Every column of a row is read: the top cell carries the sign that the head reads, and the next
  row's same column reads every cell.
- **Can one rule serve both widths?** A Type 8 subtable has one context (ReverseChainSingleSubstFormat1). The
  wide rule reads `[neighbour, WILD × 4, digit]` and the narrow rule reads `[neighbour, WILD × 3, digit]`. The
  glyph at distance 5 is a digit for the narrow rule and a wildcard for the wide one, so the sequences never
  match and compaction cannot merge them (it needs identical backtrack and lookahead coverages).
- **Keeping only the final rows wide** would leave the comparison passes (EQ, DECIDE, STATUS, RREAD) unchanged:
  r < B, so the narrow block's extra final column is 0. It would still need a complete narrow CASCADE and FILL_B
  (about 430 subtables, ESTIMATE) plus special rules for the extra final cell.

Subtable count of a narrow copy (ESTIMATE from the MEASURED counts of v3.1 Regular: CASCADE 400, FILL_B 31,
EQ1..8 34 each, EQ0 8, DECIDE 11, STATUS 14, RREAD 20) is about 760, which gives about 2,750. Freeing that many
would mean turning QREAD and COPY (220 + 221 subtables of per-position reads) into class-based Type 6. That
changes the lookup type of two abort-critical passes (nested calls can be refused on HarfBuzz ≤ 11). It would
still not be enough, and it is out of scope here. The same budget applies to any design that adds a second set of
grid rules (grid-a's separate K = 2 grid included), unless that set is much smaller than v3.1's.

## 2. Profile: where the time goes (MEASURED)

Method (`research/artifacts/grid-b/profile_lookups.py`): for a font with n top-level lookups, the script builds
n + 1 copies in memory. Copy k keeps, in every feature, only the lookups below the (k+1)-th top-level lookup
(nested lookups stay). The time of lookup k is median(copy k) − median(copy k − 1), with uharfbuzz 0.57
(HarfBuzz 15.0), default features and 31 interleaved runs. Reports are in
`research/artifacts/grid-b/results/profile-v30-v31.json` and `profile-v31-b0.json`. Lookups under 3 µs are
omitted from the table.

`1000/37=` (µs):

| lookup | v3.0 | v3.1 | Δ | B0 (other run†) |
|---|---|---|---|---|
| KDIV_COPY | 8.2 | 30.6 | +22.4 | 33.5 (v3.1 33.3) |
| KDIV_EXPAND | 5.5 | 6.1 | +0.6 | 7.0 |
| KDIV_FILL_B | 39.7 | 63.1 | +23.4 | 66.0 (v3.1 66.8) |
| **KDIV_CASCADE** | **435.3** | **572.9** | **+137.6** | **306.8 (v3.1 625.4)** |
| KDIV_QREAD | 10.2 | 8.3 | −1.9 | 9.7 |
| KDIV_EQ0..EQ8 (sum) | 42.4 | 74.1 | +31.7 | 76 (v3.1 75) |
| KDIV_STATUS | 6.6 | 3.1 | −3.5 | 6.2 |
| KDIV_FREAD | 75.4 | 86.1 | +10.7 | 89.6 before the FREAD order; see §4 |
| grid total | 620.1 | 846.4 | +226.3 | 595.4 (v3.1 913.7) |
| shaping total | 636.2 | 859.0 | +222.8 | 611.3 (v3.1 929.3) |

† The B0 column comes from a second run (B0 with only the CASCADE order, against v3.1) under heavier machine
load. Compare it with the v3.1 figure of the same run, shown in brackets.

`1/97=`: v3.0 497 → v3.1 680 µs; CASCADE 334 → 439. `1000/123=` (v3.1 only): 850 µs, CASCADE 588 (69%).

**The split asked for.** Of v3.1's +223 µs on `1000/37=`:

- CASCADE accounts for +138 µs (62%). Its rule count is unchanged (409 → 400 subtables). Its cells grew from 24
  to 29 per block (+21%), and each failed attempt walks one glyph further (K + 2 instead of K + 1). Block size
  explains about two thirds of CASCADE's growth and context length about one third.
- The EQ passes add +32 µs (14%). Here the rule count did grow: 23 → 34 subtables per pass (K columns), with a
  longer phase stride.
- FILL_B adds +23 µs, from the larger blocks.
- COPY adds +22 µs, from the trim and not from K. With A unpadded, each of the N − |A| null slots fails all 11
  of its rules, and each failure walks back past the whole of A before it reaches the end of the buffer.
- FREAD adds +11 µs.

**Why CASCADE is slow at any K.** Counts of the CASCADE outputs over 300 random divisions (MEASURED,
72,150 cells):

- carry tags: A0 17,660, A1 16,658, Sm1 14,139, S0 5,666, A2 4,191, …, I0 615, and A5..A8 never;
- digits: 9 19,190, 0 15,168, 8 6,853, …, 3 3,551.

v3.1's group "rows 2..5 and final, c_j" (190 subtables) is ordered Sm8..S0, A0..A8, I0 by tag, then 0..9 by
digit. A cell therefore tries on average 8.3 tag groups × 10 subtables, failing at distance 1, then 4.9 failing
walks of K + 2 glyphs. All of these subtables share one input coverage, so HarfBuzz's per-subtable digest rejects
none of them. In frequency order the averages drop to 2.7 tag groups and 2.9 failing walks.

## 3. Design B (narrow blocks): not built

See §1. Verdict: **not feasible** inside the 2,048-subtable limit (8 sanitizer walks). It would need about
760 new subtables (ESTIMATE) for a narrow copy of the stride-reading passes. No ignore-flag trick removes the
column dependence of CASCADE and FILL_B, because every column is both computed and read at fixed distances. What
it would gain after B0 is about 17% fewer CASCADE cells for |B| = 2 (24 instead of 29 per block) and a lower
growth for 2-digit divisions (`9/99=` about 54× instead of 63.2×, ESTIMATE from the block formula). A narrow
grid would bring the worst growth down only if it also covered `1/10=`.

## 4. B0: the subtable order (`--grid-order frequency`, built)

`python3 src/build_font.py --grid-order frequency --variant-name GridB0 --output-dir DIR` (a non-default
`--grid-order` needs `--variant-name`; the default `v31` builds v3.1's GSUB byte for byte). What changes:

1. **KDIV_CASCADE.** Inside every group of mutually exclusive rules, the tags are tried in the order of
   `constants.KDIV_FREQUENT_TAGS` (A0, A1, Sm1, S0, A2, Sm2, A3, Sm4, Sm3, Sm6, Sm5, Sm7, A4, Sm8, I0, then
   A5..A8) and the digits in the order of `KDIV_FREQUENT_DIGITS` (9, 0, 8, 6, 2, 4, 7, 1, 5, 3). This covers
   row 1's c_j, rows 2..4's c_0, row 5 / final's c_0 and rows 2..5 / final's c_j. The groups keep their order,
   and the heads and the context-free c_0 rule are unchanged.
2. **KDIV_FREAD.** Each fraction rod tries its hidden rule first. A rod past the end of an exact decimal then
   walks one rule instead of 21.

Why the output cannot change: inside a group, every pair of rules differs in a context class that is disjoint
(the KOPC tag classes, the KDIG / KDIGF digit classes, the KH sign classes, or KFD_HIDDEN against KFD_SHOWN_v /
KFD_BARRED_v). So for every glyph at most one rule of the group matches, and moving it earlier changes only how
many failing rules HarfBuzz tries first. Compaction then runs as before. The subtable count is the same and
the GSUB is the same size; only the order of the subtables differs.

### 4.1 Measurements

Sizes and budgets (Regular unless noted). The v3.0 and v3.1 figures are the shipped ones (research/v3.1.md §2,
D62). B0 was MEASURED on a shipped-name build of the final B0 code (a scratch copy of `glyphcalc/` with
`DEFAULT_GRID_ORDER = frequency`) and on the `GridB0` variant.

| | v3.0 | v3.1 | **B0** |
|---|---|---|---|
| glyphs / lookups | 4,005 / 163 | 4,126 / 164 | **4,126 / 164** |
| subtables Regular / Strict | 2,042 / 2,045 | 1,990 / 1,991 | **1,990 / 1,991** |
| sanitizer walks (8 needs ≤ 2,048 subtables) | 8 | 8 (12.15% of the cap) | **8** (MEASURED: test_invariants check 9, GSUB dropped after 8 extra full walks, all three styles; 12.15% of the cap) |
| GSUB bytes | 303,168 | 317,464 | **317,464** (the same bytes in a different order; the variant's GSUB is identical to the shipped-name build's) |
| WOFF2 Regular / Strict / LCD | 58,592 / 58,912 / 58,888 | 59,720 / 59,908 / 59,708 | **59,756 / 60,152 / 60,244** (+36 / +244 / +536: brotli on the reordered tables, same TTF size) |
| worst growth | 59.6× | 63.2× | **63.2×** (MEASURED: `1/10=`, `9/99=`, `1/97=` 316 glyphs / 5 characters; every glyph count equals v3.1's) |
| HarfBuzz 14.2.1 worst op share | 22.0% | 28.9% | **28.908%** (MEASURED: the same line, `00000000000/473=`, 18,945 ops, as v3.1 in the same run) |
| ops per line on 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0 | | | **identical to v3.1 on all 114 line × version pairs** (MEASURED, rt4probe). HarfBuzz charges ops per glyph and lookup, not per subtable tried, so every budget cut lands on the same glyph as in v3.1 |
| 2.6.4 packed line, copies before the first blank: `1/97=` / `1000/37=` / `12345678901234567890/77=` | 28 / 23 / none in 80 | 26 / 21 / 10 | **26 / 21 / 10** (MEASURED, same as v3.1; 14.2.1 and 15.2.0: all 80 correct) |

Time per shaping (MEASURED, uharfbuzz 0.57 / HarfBuzz 15.0, `measure_time.py`): median of 501 runs. In every
run each line is shaped once on each font in a rotating order, with a fresh buffer and default features, and only
`hb_shape` is timed. The machine was shared (load average 8 to 9 on 10 cores), so the absolute figures are about
20% above the quiet-machine figures of research/v3-compact.md; compare the columns.
Report: `research/artifacts/grid-b/results/time-v30-v31-B0.json`.

| line | v3.0 µs | v3.1 µs | **B0 µs** | B0 / v3.0 | B0 / v3.1 |
|---|---|---|---|---|---|
| `1000/37=` | 764.7 | 1,020.5 | **598.7** | 0.78 | 0.59 |
| `1/97=` | 593.6 | 806.6 | **586.7** | 0.99 | 0.73 |
| `17/50=` | 641.6 | 862.3 | **424.7** | 0.66 | 0.49 |
| `1/10=` | 566.0 | 759.2 | **327.2** | 0.58 | 0.43 |
| `9/99=` | 633.5 | 854.7 | **544.3** | 0.86 | 0.64 |
| `1000/123=` | (typed text) | 1,006.8 | **574.6** | | 0.57 |
| `1/128=` | (typed text) | 764.3 | **506.8** | | 0.66 |
| `999/999=` | (typed text) | 996.5 | **670.2** | | 0.67 |
| 10 × `1000/37=` in one line | 7,169.7 | 9,655.8 | **5,636.3** | 0.79 | 0.58 |
| `129+871=` (control) | 83.1 | 81.4 | 81.3 | | 1.00 |
| `512*512=` (control) | 406.7 | 404.6 | 404.2 | | 1.00 |

An earlier, quieter run (61 runs, CASCADE order only, before the FREAD order) gave the same picture.
`1000/37=`: v3.0 620, v3.1 829, B0 545 µs. `1000/123=`: v3.1 815, B0 501 µs.

Where the time went, after B0 (`1000/37=`, second profile run, B0 with the CASCADE order only, µs; v3.1 in the
same run in brackets): CASCADE 307 (625), FREAD 90 (89; the FREAD order then took about 75 µs off `1000/37=`
and `17/50=` and nothing off the cut `1/97=`), EQ0..8 76 (75), FILL_B 66 (67), COPY 34 (33).

### 4.2 Correctness (MEASURED, on the B0 fonts)

| check | result |
|---|---|
| `test_div_v2` at K = 3 (random 3,000, lengths 180, edges 57, overflow 60, multi 300, every-b 1,980, exhaustive 134,200, context 1,980, ss02 8,353, with the Fraction property check) | **Regular 150,110 / 150,110, Strict 150,110 / 150,110; 0 failures, 0 aborts** (126,587 / 126,582 Fraction property checks) |
| every `A/B=` with A, B in 0..999 (`exhaustive_div.py`: the Oracle, plus `fractions.Fraction` and a long-division simulation for every grid division), Regular, plain | **1,000,000 / 1,000,000, 0 failures, 0 aborts** (990,000 Fraction property checks) |
| the same with ss02 (remainder form against the remainder Oracle) | **1,000,000 / 1,000,000, 0 failures, 0 aborts** |
| glyph-level identity with v3.1 (`identity_check.py`: random lines of 1 to 3 expressions, all operators, A up to 20 digits, B up to 4, text around them; default, ss02, ss01; glyph IDs, clusters, advances) | **Regular 24,000 shapings, Strict 12,000: 0 differences** |
| `test_invariants` on a shipped-name build of B0 (Regular, Strict, LCD, TTF and WOFF2) | **402 / 402** with the sanitizer (CASCADE order only), **399 / 399** with `--skip-sanitizer` on the final code (FontValidator 0 failures, 0 warnings; post names unique) |
| forced-abort sample, `test_abort_engines` on rt4probe 2.6.4, 14.2.1 and 15.2.0 (Regular; plain and ss02; 8 budgets per lookup and every budget in SEAL / REVEAL) | **93,110 budget-cut shapings: 0 WRONG, 0 MISLEADING, 0 FALSE_MARK**; pending only on 15.2.0 (as v3.1) |

The first sample (B0 with the CASCADE order only) also passed test_div_v2 (150,110 / 150,110 per style) and the
1,000,000-line exhaustive check (plain and ss02, 0 failures). Reports are in `research/artifacts/grid-b/results/`.

## 5. Risks

1. **The op accounting does not move (MEASURED).** The rt4probe op counts equal v3.1's on all 114 line × version
   pairs, because HarfBuzz charges ops per glyph and lookup, not per subtable tried. So every budget cut stops
   on the same glyph as in v3.1. The abort sample (§4.2) agrees: 0 WRONG / MISLEADING / FALSE_MARK. A full
   `run_all` (24 engine sweeps, both styles, browsers, CoreText) has not been run on B0.
2. **The order is tuned to a measured distribution.** Divisions whose cells differ (a long A with a large B)
   gain less. No order can change a result, but a different workload could make the gain smaller.
3. **Only HarfBuzz was timed.** CoreText and DirectWrite may match subtables differently. Their outputs cannot
   change, and their speed was not measured here.
4. **COPY's null slots (+22 µs since the trim) are still slow.** A fix needs an |A|-aware operator from PAD
   (ESTIMATE: 40 glyphs, 20 nested lookups, a new nested-call cut point). It is not worth doing after B0.

## 6. Verdict

**Ship B0; do not build design B.**

- B0 meets the goal with no layout change. Divisions by one or two typed digits are at v3.0 speed or better:
  `1000/37=` 0.78×, `17/50=` 0.66×, `1/10=` 0.58×, `9/99=` 0.86× and `1/97=` 0.99× of v3.0's time. Three-digit
  divisions are 33 to 43% faster than on v3.1. Outputs, op counts, cut points, subtables, sanitizer walks,
  growth and 2.6.4 limits are all unchanged from v3.1; the WOFF2 is within brotli noise (+36 to +536 B).
- The change is two loops in `div_grid.py` behind `--grid-order frequency`. To make it the default, set
  `DEFAULT_GRID_ORDER = GRID_ORDER_FREQUENCY` (the shipped fonts then change only in subtable order). Then run
  `run_all.sh --parallel` and diff against v3.1 with `research/artifacts/v3/compact/diff_engines.py`.
- Design B (narrow blocks for |B| = 2) is not feasible inside 2,048 subtables, and after B0 its speed gain
  would be small (about 17% of CASCADE for |B| = 2). Its one remaining benefit would be growth (2-digit divisions
  about 54× instead of 63.2×), and that is not needed under the 64× target.
- Not done: COPY's null slots (+22 µs since the trim, §5 risk 4); timing on CoreText and DirectWrite; a full
  `run_all` on B0.

## 7. Files

- `glyphcalc/src/div_grid.py`: `ordered_tags`, `ordered_digits`, and the `grid_order` arguments of
  `emit_cascade`, `emit_fread` and `emit_grid_lookups`.
- `glyphcalc/src/constants.py`: `GRID_ORDER_*`, `KDIV_FREQUENT_TAGS`, `KDIV_FREQUENT_DIGITS`.
- `glyphcalc/src/gsub_program.py`, `glyphcalc/src/build_font.py`: the `--grid-order` flag, which needs
  `--variant-name` when it is not the default.
- `research/artifacts/grid-b/profile_lookups.py` (per-lookup profile), `measure_time.py` (interleaved timing),
  `exhaustive_div.py` (every `A/B=` with A, B in 0..999 against the Oracle and Fraction).
- `research/artifacts/grid-b/results/`: profiles, timings, test_div_v2, the exhaustive check, abort sweeps and
  ops / limits.
