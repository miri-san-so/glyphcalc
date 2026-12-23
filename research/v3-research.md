# v3 research: evidence for the v3 agenda

Track: turn `docs/versions/v3.md` from an agenda into evidence. Pick the 2 or 3 most valuable items by
user value × feasibility, and for each give a measured prototype or a proof that it is infeasible.
Branch `v3-research`, based on 80d0e45 (main after D43). Every prototype is a separate generator under
`research/artifacts/v3/` that imports `glyphcalc/src` and changes nothing there.

Toolchain (as in `research/v2-multiply.md`):
- python3, fontTools/feaLib, uharfbuzz (HarfBuzz 15.0)
- six ops-instrumented HarfBuzz builds (2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0)
- the RT2 sanitizer-patched `hbshape-<version>` builds
- CoreText through `glyphcalc/build/ctbatch` (macOS 14.6)

Status labels: **VERIFIED** = built and tested against Python big integers. **ESTIMATE** = argued on
paper, not built. **NOT DONE** = not attempted in this track.

Baseline (main, D43, `glyphcalc/build/GlyphCalc-Regular.stats.json`): 2,239 glyphs, 97 lookups
(20 top-level), 400 subtables, 1,442 rules, GSUB 127,548 B, WOFF2 20,776 B (Regular), worst +/-
growth 43.5× (`1+1=`), longest backtrack 172.

---

## 0. Summary

| Item | Verdict | One-line reason |
|---|---|---|
| 1. Division by a multi-digit divisor (A ÷ B, B up to K digits) | **ADOPT-IN-V3 (K = 4)** | VERIFIED: 5 new lookups, one Type 8 grid pass; 0 wrong in 482,332 HarfBuzz cases over K = 2, 4, 8 (exhaustive \|A\| ≤ 3 × \|B\| ≤ 2 included) and 1,777 CoreText lines; 0 WRONG in 29,674 aborted shapings; all 6 HarfBuzz versions agree; K = 4 keeps every budget with ≥ 2× headroom. |
| 2. Cheaper FETCH (tiered rods for + and −) | **ADOPT-IN-V3 (W1 = 20)** | VERIFIED: short sums ~5.7× faster, worst +/− growth 43.5× → 8.1×, D38's HarfBuzz 2.x packed-line limit gone; 267,574/267,574 exhaustive, 0 WRONG in 96,160 aborted shapings; +3 lookups, +0.4 KB WOFF2. Long sums barely change. |
| 5. `=?` for an aborted expression | **ADOPT-IN-V3** | VERIFIED: +1 lookup, +42 B GSUB, no timing change; 0 WRONG in 103,790 aborted shapings, and every expression without a result shows `=?` instead of a bare `=`. |
| 3. Precedence / × with decimals | **NOT DONE (deferred)** | Depends on v2 chains, decimals and negative operands, which are being integrated on another branch (syntax-integrate). Building on the old syntax would be thrown away. |
| 4. DirectWrite | **NOT DONE** | Needs Windows results from the user; desk research alone cannot decide 2.5 (multi-board). |
| Paper: division as a finite transducer | **INFEASIBLE for K ≥ 2** | ~10^(2K)/2 states: K = 2 needs 4,950 states and ~49,500 rules; K = 3 needs ~500,000 glyph states, over the 65,535 glyph cap. |
| Paper: binary-split FETCH | **Not worth it** | Each read still pays its distance; splitting the scan gains at most 1.4 to 1.6×. Tiering (item 2) attacks the distance itself. |

The three prototypes were built and measured **separately**, each against main. Combining them is not
measured. They touch different lookups (division: TAG/CONFIRM/PAD, COPY_A and 5 new grid lookups;
tiers: FETCH and 3 new lookups; `=?`: the `=` glyphs and one lookup after REVEAL), so no conflict is
expected, but a merged build must re-run the full suite. WOFF2 sizes differ slightly between the
reports (20,776 to 20,964 B for the same baseline) because each prototype rebuilt the baseline
itself; compare deltas within a table, not across tables.

---

## 1. Division by a multi-digit divisor

Prototype: `research/artifacts/v3/div/` (`build_div_font.py`, `test_div.py`, `measure_div.py`,
`abort_div.py`, `test_div_coretext.py`, `div_simulation.py`; edited copies `div_gsub_program.py`,
`div_glyph_inventory.py`; reports in `results/`). The font is the shipping font with `/` and `÷`
replaced: A has 1 to N = 20 digits (as now), B has 1 to K digits, and the result is
`quotient r remainder` (remainder hidden when 0), or `E` for B = 0.

### 1.1 Why not a transducer, and why not SRT

- A finite transducer that reads A left to right needs a state per (remainder, B) pair: about
  10^(2K)/2 states (K = 1: 45; K = 2: 4,950 states and ~49,500 rules; K = 3: ~500,000, over the
  65,535 glyph cap). **INFEASIBLE for K ≥ 2.** This is why v1/v2 stop at one digit.
- research/05 §7 says restoring division is not raster-causal in a forward pass: a quotient digit
  needs the sign of a full-row comparison, a right-to-left dependency. That is true for forward
  (Type 6) passes. In a **Type 8** pass the order is reversed: a row whose least significant cell is
  on the right is computed right to left, so its most significant cell, which holds the sign in
  ten's complement, is the last cell written. The next row is placed to the left of it and can read
  that sign at a fixed distance. So one Type 8 pass can run a whole long division, and no SRT
  selection table is needed. (v3.md §2.1 question 1 is therefore moot.)

### 1.2 Design (non-restoring, binary weights, one Type 8 pass)

For each digit of A (one *phase*), five rows of K+2 cells:

| row | operation | weight |
|---|---|---|
| 1 | subtract (always) | 8B |
| 2, 3, 4 | subtract if the row before is ≥ 0, else add | 4B, 2B, B |
| 5 (correction) | add B if row 4 is negative, else copy | B |

Values are ten's complement over K+2 digits; a row is negative when its top digit is ≥ 5 (|value| <
16B < 10^(K+2)/2). Carries are signed, in [−8, 8]. The quotient digit is
`8 ± 4 ± 2 ± 1 − [row 4 < 0]`, carried in a head glyph between rows. Row 1 of phase t reads the
remainder of phase t−1 shifted one column (× 10) plus the dividend digit. Checked first in Python on
the cell level (`div_simulation.py`: 20,000 random cases per K ∈ {1, 2, 3, 4, 8} and exhaustive
A < 200 × B < 120; carries stay in [−8, 8], quotient digits in 0..9).

Layout after expansion, left to right:

```
A(20, padded)  ÷  [phase of a_0] .. [phase of a_top]  null..null  B(K, padded)  =  q_20..q_1  r  rem_K..rem_1
phase:  [row 5: c_{K+1}..c_0] h4 [row 4] h3 [row 3] h2 [row 2] h1 [row 1] a
```

The phase of the most significant digit is the rightmost, so Type 8's right-to-left order is the
order of long division. Lookups (all new ones are constant in N and K):

| lookup | type | what |
|---|---|---|
| TAG / CONFIRM / PAD | existing, extended | tag B digits by position (1..K), B = 0 chain → `E`, pad B to K, insert N slots after `÷`, quotient/remainder rods after `=` |
| COPY_A | Type 8 (replaces the one-digit copy) | slot t reads A digit t at distance 2t; padding → a null (mark) |
| DIV_EXPAND | Type 2 | each copied digit becomes its phase block (5K+15 glyphs) |
| DIV_FILL_B | Type 8, IgnoreMarks | every cell gets its b_j: first row reads B at K+1, every other row copies at the row stride K+3 |
| DIV_CASCADE | Type 8 | every cell and head of every phase, in one pass (409 rules) |
| DIV_QREAD | Type 8, IgnoreLigatures | quotient rod p reads head 4 of phase p at distance 2(N−p+1) |
| DIV_RREAD | Type 8, IgnoreLigatures | remainder rod j reads final-row cell j at distance 2N+K+2 |
| ZEROS | existing, extended | leading quotient zeros → blank; zero remainder → `r` and remainder blank; leading remainder zeros → an empty result glyph, so REVEAL's chain is unbroken |

The one-digit REMAINDER lookup and the nested DIV/REM lookups are removed. Everything stays hidden
until SEAL/REVEAL, so D33 fail-closed holds unchanged.

### 1.3 Results (VERIFIED)

Size and build (`build/*.stats.json`; baseline main D43 in the first column):

| | main D43 | K = 2 | K = 4 | K = 8 |
|---|---|---|---|---|
| glyphs | 2,239 | 2,236 | 2,278 | 2,362 |
| lookups (top-level) | 97 (20) | 41 (24) | 41 (24) | 41 (24) |
| subtables | 400 | 1,223 | 1,227 | 1,235 |
| rules | 1,442 | 1,494 | 1,520 | 1,572 |
| GSUB bytes | 127,548 | 188,242 | 191,394 | 197,980 |
| WOFF2 bytes | 20,776 | 30,516 | 30,912 | 31,484 |
| feaLib compile | 0.41 s | 0.38 s | 0.40 s | 0.44 s |

(Type 8 allows one rule per subtable, so the subtable count is the number of Type 8 rules; the
sanitizer counts below show that this is cheap.)

Correctness, uharfbuzz (HarfBuzz 15.0), against Python big integers (`test_div.py`):

| suite | K = 2 | K = 4 | K = 8 Regular | K = 8 Strict |
|---|---|---|---|---|
| random A ÷ B (1..20 and 1..K digits, biased to 9s, 0s, powers of 10) | 3,000/3,000 | 3,000/3,000 | 3,000/3,000 | 1,000/1,000 |
| every (\|A\|, \|B\|) pair × 3 | 120/120 | 240/240 | 480/480 | 480/480 |
| edges (B = 0 at every length, all 9s, powers of 10, A < B, A = 0, leading zeros) | 33/33 | 55/55 | 99/99 | 99/99 |
| overflow (\|B\| = K+1, K+2; \|A\| = 21: no result) | 60/60 | 60/60 | 60/60 | 60/60 |
| several expressions per line, mixed with + − × | 200/200 | 200/200 | 200/200 | 200/200 |
| exhaustive: A of 1..3 digits × B of 1..2 digits (both glyphs for \|A\| ≤ 2) | 134,200/134,200 | 134,200/134,200 | 134,200/134,200 | not run |
| the whole `test_harfbuzz.py` regression (add, sub, mul, div, lengths, maxlen, edge, RT1, multi, guard, text, noise) | 17,844/17,844 | 17,844/17,844 | 17,844/17,844 | 13,554/13,554 (one third of the cases, plus strict-splits) |
| aborted shapings | 0 | 0 | 0 | 0 |

Engine budgets (`measure_div.py`; 10 corner lines + 200 random lines per K; ops with the budget
lifted, share = ops / that version's own budget for the line):

| | main (1-digit ÷) | K = 2 | K = 4 | K = 8 |
|---|---|---|---|---|
| worst ops share, 2.6.4 (64 × len, nested calls) | 8.7% | 6.8% | 7.3% | 8.1% |
| worst ops share, 3.4 / 8.0 / 11.0 | 0.54% | 0.43% | 0.46% | 0.51% |
| worst ops share, 14.2.1 (4096 × len, spans) | 1.2% | 7.3% | 11.2% | **25.3%** (`12345678901234567890/7=`) |
| worst ops share, 15.2.0 | 0.15% | 0.6% | 1.0% | 1.8% |
| sanitizer, 2.6.4 / 3.4.0 / ≥ 8.0 (of budget) | 6.4 / 3.5 / 2.5% | 9.0 / 4.4 / 2.9% | 9.1 / 4.4 / 2.9% | 9.4 / 4.5 / 3.0% |
| growth `1/1=` | 10.8× | 22.8× | 26.3× | 33.3× |
| growth worst (20-digit A ÷ 1 digit) | 1.9× | 23.8× | 32.7× | **50.4×** |
| time `1/1=`, 14.2.1 | 9 µs | 54 µs | 85 µs | 152 µs |
| time `17/5=` | 15 µs | 87 µs | 129 µs | 236 µs |
| time 20-digit ÷ 1 digit | 53 µs | 726 µs | 1.26 ms | 2.45 ms |
| time 20-digit ÷ K digits | n/a | 748 µs | 1.24 ms | 2.37 ms |
| all six HarfBuzz versions, normal budget (210 lines) | | 210/210 each | 210/210 each | 210/210 each |

For comparison, the shipped N × N multiply (D43, v2-multiply.md) takes 1.7 ms for 16 × 16 digits and
uses 27% of the 14.x budget at N = 16.

Packed lines (one run with 1, 10, 100, 400 copies, normal budget): every copy correct on every
version, with one exception, the HarfBuzz 2.x output cap of 32 × length (D38):

- K = 2 and K = 4: every packed line computes on 2.6.4 too (a packed `20 digits ÷ 9` grows 31.5×
  at K = 4, just under the cap).
- K = 8: from 8 copies of `20 digits ÷ 9` the 2.6.4 buffer overflows and the line shows no result
  (0 wrong; same fail-closed behaviour as D38's packed `1+1=`).

Forced aborts (`abort_div.py`, the D33/D37 sweep: burner passes in front, the abort point moved back
through every lookup, 400 positions per line, 37 lines incl. the main abort suite):

| | aborted shapings | correct | no result | partial (some expressions of the line) | WRONG |
|---|---|---|---|---|---|
| K = 8 Regular | 14,837 | 424 | 14,393 | 20 | **0** |
| K = 8 Strict | 14,837 | 423 | 14,397 | 17 | **0** |

CoreText (`test_div_coretext.py`, macOS 14.6; corners, edges, 400 random, overflow, 60 multi-expression lines):
K = 2 563/563, K = 4 585/585, K = 8 629/629 correct, with glyph streams identical to HarfBuzz on every
line; maximum growth 23.8×, 32.7×, 50.4×, all under the 128× cap.

### 1.4 Verdict: ADOPT-IN-V3, with K = 4

- **Feasible.** The hard part, choosing the quotient digit, becomes a sign test on the top cell of
  each trial row, which Type 8 order delivers for free. 5 new lookups, constant in N and K;
  the rule count grows by only ~13 per extra divisor digit (PAD, TAG).
- **K = 4 is the recommendation.** Every budget keeps ≥ 2× headroom: 14.x at 11%, 2.6.4 at 7%,
  sanitizer ≤ 9%, growth ≤ 32.7× (under the 64× CoreText target and, packed, under the 2.x 32× buffer
  cap), 1.3 ms worst. K = 8 also passes everything but uses 25% of the 14.x budget, grows 50×, and
  shares D38's 2.x packed-line limit.
- **Costs.** `1/1=` becomes 6 to 9× slower than today's one-digit path (85 µs at K = 4), WOFF2 grows
  by ~10 KB, and short divisions grow 22 to 26× instead of 11×. If that matters, a later option is to
  keep the existing one-digit path for |B| = 1 and use the grid only for |B| ≥ 2 (not built).
- **Integration risks.** (a) The syntax work on syntax-integrate (decimals, negative first operand,
  chains) changes TAG/CONFIRM; the grid's B tagging must be merged with it. A division result inside
  a chain is not defined yet (quotient only?). (b) The remainder display (`q r rem`) keeps the v1/v2
  convention.

---

## 2. Cheaper FETCH: tiered rods for + and −

Prototype: `research/artifacts/v3/tiers/` (`build_tiers_font.py --tier1 10,20,40`, `test_tiers.py`,
`measure_tiers.py`, `abort_tiers.py`, `coretext_tiers.py`; edited copies `tiers_gsub_program.py`,
`tiers_glyph_inventory.py`; numbers in `results/*.json`, commands in `README.txt`). Built by a
sub-agent from this design; baseline = the current source rebuilt.

### 2.1 Problem and bound

The D36 adder reads every digit column at distance W+2 and W+3 with W = 169, so even `12+30=` pays
for 169 rods: 43.5× growth for `1+1=`, 81 µs for `12+30=` (uharfbuzz), and the D38 packed-line limit
on HarfBuzz 2.x (a packed `1+1= ` grows 35×, over the 32× buffer cap). The cost of a read is its
distance (§4.3), so the fix is to make the distance depend on the operands.

### 2.2 Design

- A **short tier** of W1 rods, read at distance W1+2 / W1+3 by the existing FETCH_B / FETCH_A.
- When an operand is longer than W1, the short top rod becomes ovfA1 / ovfS1 and `=` becomes
  eqAL / eqSL. A new Type 2 lookup EXPAND then inserts `stopAL` and the missing W2−W1−1 slots, and
  new FETCH_B_L / FETCH_A_L (Type 8) read at W2 = 169 as today. Column c sits at a fixed distance
  from `=` in both tiers.
- Order: … FETCH_B, FETCH_A, EXPAND, FETCH_B_L, FETCH_A_L, MUL_* …; rlig only; SEAL is still the
  last forward pass, and none of the new glyphs becomes visible, so D33 fail-closed holds (after an
  abort the long reads run on an unexpanded line, but nothing is sealed).
- The new wildcard classes are single glyph-ID ranges (worst 1 range; every existing lookup
  unchanged).

### 2.3 Results (VERIFIED; Regular, W2 = 169, N = 20)

| | baseline | W1 = 10 | **W1 = 20** | W1 = 40 |
|---|---|---|---|---|
| µs, uharfbuzz 15.0 / hbops 15.2: `12+30=` | 80.6 / 44.3 | 10.3 / 5.8 | **14.1 / 8.5** | 23.3 / 13.7 |
| 20+20 digits | 484 / 325 | 303 / 202 | **83 / 61** | 142 / 97 |
| 21+21 | 490 / 340 | 323 / 216 | 166 / 109 | 148 / 102 |
| 40+40 | 899 / 611 | 719 / 496 | 562 / 381 | 261 / 187 |
| 100+100 | 2,172 / 1,515 | 1,953 / 1,404 | 1,824 / 1,305 | 1,587 / 1,099 |
| 169+169 | 3,565 / 2,606 | 3,453 / 2,436 | 3,268 / 2,370 | 3,077 / 2,207 |
| a line of 50 sums | 3,761 / 2,273 | 450 / 278 | 640 / 407 | 1,083 / 675 |
| worst +/− ops share: 2.6.4 / 3.4–11.0 / 14.2.1 / 15.2 | 7.75 / 0.48 / 8.55 / 0.57% | 7.75 / 0.48 / 5.43 / 0.35% | 7.75 / 0.48 / 5.11 / 0.33% | 7.75 / 0.48 / 4.62 / 0.30% |
| `1+1=` ops on 14.2.1 | 8.48% | 0.72% | 1.21% | 2.19% |
| growth `1+1=` | 43.5× | 3.75× | **6.25×** | 11.25× |
| worst growth of any +/− line | 43.5× | 13.1× | **8.08×** | 11.25× |
| packed `1+1= ` × n on 2.6.4 | blank at n = 48, 50, 71, 77 (D38) | all correct | **all correct** | all correct |
| sanitizer 2.6.4 / 3.4.0 / ≥ 8.0 | 6.36 / 3.45 / 2.45% | 6.57 / 3.49 / 2.46% | 6.74 / 3.54 / 2.49% | 7.06 / 3.64 / 2.54% |
| glyphs / lookups / subtables | 2,239 / 97 / 400 | 2,245 / 100 / 458 | 2,245 / 100 / 458 | 2,245 / 100 / 458 |
| GSUB / WOFF2 bytes | 127,548 / 20,964 | 130,490 / 21,472 | 131,370 / 21,376 | 133,130 / 21,464 |

(Timings are medians of 21 runs on a shared, loaded machine. The worst line of the whole font is
unchanged by the tiers: ÷ on 2.6.4 and × on 14.2.1.)

Correctness and safety:

| check | result |
|---|---|
| `test_harfbuzz.py --exhaustive`, W1 = 20 | Regular **267,574/267,574**, Strict **267,618/267,618**, 0 aborts (same count as main) |
| `test_harfbuzz.py`, W1 = 10 and 40 | 42,874/42,874 each |
| `test_tiers.py` (every (\|A\|, \|B\|) pair with lengths in {1, W1−1, W1, W1+1, W1+2, 100, 168, 169, 170}, carry/borrow chains through the tier boundary, leading zeros crossing W1, 1,000 mixed lines) | 3,346/3,346 for baseline, W1 = 10, 20, 40 and 20-Strict |
| six HarfBuzz builds | 200/200 on all six, every font |
| forced aborts (40 lines × 601 positions per font) | W1 = 20: 24,040 aborted shapings, correct 1,225, no result 22,803, partial 12, **WRONG 0**; W1 = 10, 40 and 20-Strict also **0 WRONG** |
| CoreText | 299/299 per font, glyph streams identical to HarfBuzz |

### 2.4 Verdict: ADOPT-IN-V3, with W1 = 20

- Short sums get about 5.7× faster (`12+30=` 14 µs, faster than v1's 35 µs), the worst +/− growth
  drops from 43.5× to 8.1×, and the D38 packed-line limit on HarfBuzz 2.x disappears. Cost: +6
  glyphs, +3 lookups, +3.8 KB GSUB, +0.4 KB WOFF2.
- W1 = 20 matches N = 20 of × and ÷. W1 = 10 sends ordinary 11 to 20-digit numbers to the slow tier
  (20+20 takes 303 µs); W1 = 40 makes short sums 1.65× slower for a gain on 21 to 40 digits only.
- **Limit.** Long sums barely improve (169+169: 3.6 → 3.3 ms): the long tier still costs
  O((W2−W1)·W2). A third tier (for example 20 / 60 / 169) is the next step if long sums matter. At
  W1 = 20, 21+21 costs twice 20+20 (still 3× faster than today).
- Growth is what limits precedence (v3.md §2.2): with tiers a + term costs ~6× instead of 43.5×.

---

## 3. `=?` for an aborted expression

Prototype: `research/artifacts/v3/qmark/` (`build_qmark_font.py` patches glyphcalc/src in memory and
calls `build_font.build_font`; `qmark_normal.py`, `qmark_abort.py`, `qmark_burn.py`,
`qmark_versions.py`, `qmark_coretext.py`, `qmark_measure.py`; reports and a render,
`results/qmark-render.png`, in `results/`). Built by a sub-agent from this design.

### 3.1 Problem

Fail-closed (D33) means an aborted expression shows a bare `=`, which looks the same as "this is not
an expression". The user cannot tell "the font gave up" from "the font did not see a sum".

### 3.2 Design

- Every `=` state glyph that exists before a result is sealed (eqAT, eqDT, eqA, eqS, eqX, eqD*,
  eqDone) is drawn as `=?`: a composite of `equal` and `question`, advance 1200.
- New glyph eqShown, drawn as `=`, advance 600.
- New lookup REVEAL_EQ (Type 8, IgnoreLigatures, rlig only), after REVEAL and before BEADS:
  `rsub eqDone' @VISIBLE_FINAL by eqShown`. The `=` loses its `?` only when the result next to it
  has been revealed, so it rides on the same fail-closed chain: any abort before REVEAL_EQ leaves
  `=?`.

### 3.3 Results (VERIFIED)

| item | result |
|---|---|
| Normal shaping (uharfbuzz 15.0) | 262,044 lines Regular, 262,088 Strict (exhaustive suite included): 0 mismatches against the oracle with `=?` stripped, 0 aborts. Every valid expression (228,606 Regular) shows a plain `=` and its result. |
| `=?` in normal shaping | 1,248 lines Regular (1,320 marks), 1,136 Strict: every one an operand over its limit (+/− over 169 digits, × with B over 20). None on a valid expression, a guard or a boundary rejection. |
| Forced-abort sweep | Regular 15,626 aborted shapings (correct 691, no result 14,925, partial 10, **WRONG 0**); Strict the same with 0 WRONG; short lines at every burner count 0..8191: 34,762, 0 WRONG; packed lines: 37,776, 0 WRONG. |
| Signal coverage | 100%: all 19,687 expressions without a result in the Regular sweep show `=?`; 0 show a bare `=`. |
| HarfBuzz 2.6.4 silent budget exhaustion (forced with 0..120 nested-call burners) | 845 lines correct, 122 no result, 1 partial, 0 WRONG; all 482 expressions without a result show `=?`. |
| Six HarfBuzz builds | 200 lines identical to the oracle on all six; the 132-line packed family (9,232 expressions) correct on all six. |
| CoreText | 206/206 correct, glyph streams identical to HarfBuzz. Past the 128× growth cap (W = 520 and 700 test builds, `1+1=` at 131× to 176×) CoreText skips the later lookups and shows `=?` with no result, never a number. |
| Sanitizer | 6.363% (2.6.4), 3.446% (3.4.0), ~2.45% (≥ 8.0); baseline 6.362 / 3.446 / 2.454%. |
| Size | +1 glyph, +1 lookup, +1 subtable, GSUB +42 B, WOFF2 +68 B (Regular). |
| Time | No measurable change (A/B ratios 0.97 to 1.04, noise). |

### 3.4 Verdict: ADOPT-IN-V3

Almost free (42 bytes of GSUB, one lookup), and it does not weaken fail-closed: in 103,790 aborted
shapings no wrong number appeared, and every expression without a result showed `=?`. Caveats:

- **Gaps.** Lines that TAG does not recognise still show a bare `=`: ÷ or × with A over 20 digits,
  and ÷ with a two-digit B on main (the division grid of §1 removes that last case). An abort inside
  GLUE or TAG itself would also leave a bare `=`; the sweep cannot land there.
- **Layout shift.** `=?` is 600 units wider than `=`, so text after it moves when the result
  appears. Not tested in live typing in Chrome, nor in DirectWrite.
- **Visual only.** Copy and paste and screen readers still see `=`. A literal `=?` typed by the user
  looks like the signal.

---

## 4. Items not built

### 4.1 Precedence and × with decimals (v3.md §2.2)

Deferred. Both depend on v2 chains, decimals and a negative first operand, which another agent is
integrating on branch syntax-integrate. A prototype on today's one-operator syntax would have to be
rebuilt on the new TAG/CONFIRM. What is known: a two-term `a+b×c=` would combine D43's grid (21.9×
growth at N = 20) with the + rods (43.5×; ~6.5× with tiers, §2), so tiering is what makes
precedence affordable for CoreText growth.

### 4.2 DirectWrite (v3.md §2.6)

Not done. It needs results from Windows (Chrome or Edge, Notepad, Word); there is no Windows machine
in this environment, and desk research cannot settle whether DirectWrite caps backtrack. 2.5
(multi-board) stays gated on it.

### 4.3 Paper results

- **FETCH lower bound.** A FETCH that moves a digit across distance d in a Type 8 pass costs about d
  span steps per rule tried, and the + adder's reads are at distance W+2 and W+3 (W = 169) for every
  digit column, so a sum costs O(digits × W) span work however the rules are split. A binary
  decomposition of the scan (fetch from 2^k columns away, k = 0..7) saves rule trials, not distance:
  1.4 to 1.6× in our estimate. Shortening the distance itself (tiers, §2) is the real fix.
- **CSA for ×** (ESTIMATE, not built). D43's MUL_CSA dominates × cost. Pre-combining the low and high
  partial products in one glyph and reading them with a nearest-first discriminator would make about
  5× fewer far scans for ~190 extra rules. Worth a prototype only if × cost becomes the limit.
