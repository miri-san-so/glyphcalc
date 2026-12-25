# v2 multiplication: the LSB-first Type 8 soroban grid (N×N)

> **v3.4 update (`research/mul-ripple.md`):** MUL_CSA now ripples the carry along each row (s = digit of the row
> below + a·b + carry of the right neighbour), so MUL_CARRY and the `xc` family are gone from the shipped fonts. The
> carry-save grid described here is still built by `build_font.py --mul-grid csa --variant-name NAME`.

Track: HANDOFF §3 item 3, "soroban grid N×N, N ≤ 16; measure cost per expression".
Prototype: `research/artifacts/v2-mul/`. It is a separate generator that imports `glyphcalc/src` and
changes nothing there. It is based on commit 4ebbed3 (v2 adder D36, abort test D37), and all its
measurements are on that base.
Toolchain:
- python3, fontTools/feaLib, uharfbuzz (HarfBuzz 15.0)
- six ops-instrumented HarfBuzz builds (`hbops/`, 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0)
- the RT2 sanitizer-patched `hbshape-<version>` builds
- CoreText through `glyphcalc/tests/coretext/ctbatch.swift` (macOS 14.6)

Status labels: **VERIFIED** = built and tested against Python big integers. **ESTIMATE** = argued on
paper, not built.

---

## 0. Summary

| Question | Answer |
|---|---|
| Does an N×N multiply fit every budget? | **Yes. VERIFIED for N = 2…24.** 5 new lookups, a constant number for every N, all Type 8 (reverse chain). The grid makes **no nested lookup calls**, so HarfBuzz 2.6.4–11.x charge it 0 ops. |
| Worst ops per expression, HarfBuzz 2.6.4 (target ≤ 64 × its own length) | N=16: 18.5 ops/char (**29%**). N=20: 22.5 (35%). The worst line is `9×8=`, a short expression with a full-width grid. The cost is ZEROS + SEAL, one nested call per product rod. On main, D38 roughly halves it. |
| Worst ops per expression, HarfBuzz 12–15.1 (budget 4096 × length, span-charged) | N=16: 1,158 ops/char (**28%**). N=20: 1,733 (42%). N=24: 2,370 (58%). The peak is `9×<⌊255/(N+1)⌋ digits>=`. HarfBuzz 15.2 is at ≤ 3.7%. |
| Glyph growth (CoreText cap 128×, target 64×; HarfBuzz 2.x buffer cap 32×) | About N + 1.3 per expression. N=16: **17.8×**. N=20: 21.9×. N=24: 25.9×. |
| Sanitizer (< 25% of budget) | **6.3%** on 2.6.4 and 2.45% on ≥ 8.0 (N=16). 398 subtables, far below the 16,384 cap. |
| Correctness | **0 wrong outputs** on HarfBuzz 15 (the only failures, 8 in all, are RT1 line 80's v1 rule, see §4): 76,615/76,620 Regular for N ∈ {2,4,8,12,16} (incl. exhaustive N=2: 24,200/24,200, and the whole v2 regression), 21,995/21,996 Regular N=20, 24,742/24,744 Strict N ∈ {8,16}. All 6 HarfBuzz versions agree on every probed line. **CoreText: 3,258/3,258**, with glyph streams identical to HarfBuzz. |
| Fail-closed | **Yes.** HarfBuzz 15 abort sweep: 12,431 (N=16) and 9,331 (N=20) aborted shapings, **0 WRONG**. Budget exhaustion on 2.6.4, 3.4.0 and 11.0.0 (burner passes 0…80 and 1000…1030): **0 WRONG**. |
| Time per expression (HarfBuzz 14.2.1) | `1×1=` 135 µs, `16×16 digits` 1.7 ms (N=16). The D30 grid takes 0.45 ms and 5.1 ms. |
| Recommendation | **Ship N = 20 for × (= ÷'s existing A ≤ 20).** The shared A position tag then stays as it is, and every budget keeps ≥ 2.3× headroom. N = 16 is the fallback if 14.x headroom must be ≥ 3×; it then needs a separate × A cap (§6). The largest N verified within all budgets is 24. Estimated hard ceiling ≈ 30 (HarfBuzz 2.x 32× buffer cap). |

---

## 1. Layout

`A × B =` with p = |A| ≤ N and q = |B| ≤ N digits. B is little-endian in the grid: the row of
b_0 is next to `=`.

```
a_{N-1} .. a_0  ×  [b_{q-1} row]  ..  [b_1 row]  [b_0 row]  =  top  r_{2N-1} .. r_0
                   T                  M          L             eqX topX rodX × 2N
row  = head b_j (GDEF ligature) + N+1 cells k' = N .. 0 (left to right), b_j baked into every cell
cell (j, k') stands for column c = j + k' of the product
```

- **A** is padded to exactly N digits by the existing PAD rule (`aF → pad`), shared with ÷.
- **Row kinds:**
  - L: row 0, next to `=`, q ≥ 2
  - M: middle rows
  - T: top row, next to the operator
  - U: the single row, q = 1

  CONFIRM assigns the kind from the row's neighbours (op on the left, `eqAT` on the right). PAD
  inserts the row.
- **Pre-filled cell.** The k' = N cell of an L or U row is inserted already filled with a = 0. A
  has at most N digits, so a_N = 0, and every A read then stays inside A's padding.
- **Product rods.** `=` gets a top rod plus 2N product rods. Rod c reads column c.
- **B length.** B has no position tag: it uses the + / − tag `bT`, so its length is free. If
  q > N, the top rod reads a grid cell, which means overflow, and the expression shows `dead`.

## 2. Passes, glyph families, rule counts

All five grid passes run between FETCH_A and LOCAL. All are Type 8, so their order inside the
pipeline does not matter to the forward passes. FORWARD_LOOKUPS is unchanged, and SEAL stays the
last forward pass.

| Pass | Type / flag | Rules | Reads | Writes |
|---|---|---|---|---|
| **MUL_FILL_A0** | 8, `IgnoreLigatures IgnoreMarks` | 10 | a_{k'} at view distance N+2. In the view, B heads (ligatures) and M/T blanks (marks) are hidden, so row 0 sees `A op c_N … c_k'`. | `xb{L,U}…` → `xf{R,Q,P}_a_b` |
| **MUL_FILL_A** | 8, flag 0 | 10 | a from cell (j−1, k') at distance N+2. The previous row is to the right and already filled. | `xb{M,T}…` → `xf…_a_b` |
| **MUL_CSA** | 8, flag 0 | 100 + 1 fallback | low(j−1, k'+1) at distance N+1, high(j−1, k') at N+2 | s = low + a·b + high ≤ 99, stored as the carry-save pair `xs{R,Q,P}_{s%10}_{s/10}` |
| **MUL_CARRY** | 8, flag 0 | 20 + 1 | the top row's right neighbour (already resolved) | `xc{d}_{carry}_{high}` |
| **MUL_READ** | 8, `IgnoreLigatures IgnoreMarks` | 13 | column c at distance 2N+2 from rod c. Body cells xsR are marks, so the view shows `A op top-row tails = top rods`. | `rodX` → `xr{v}`; `topX` → `xr0` or `ovfX` |
| ZEROS (existing) | 6 | +2, −2 | | leading `xr0` → `bq`; `xr{v}` → `h{v}` |

Other rule changes:

- **TAG:** −1 rule (the v1 × eq-tag). The shared `OPT_MULDIV` rule is split into
  `OPT_MUL` (B tagged `bT`) and `OPT_DIV` (`dT`).
- **CONFIRM:** +5 rules (the U, T, L and M heads, and `eqAT → eqX`); −11 v1 `eqM` rules.
- **PAD:** +40 rows (4 kinds × 10 values) and +1 rod rule; −10 v1 slot rules.
- **Removed:**
  - COPY_A's × half (−10)
  - LOCAL's broadcast (−20)
  - RIPPLE's × rules (−90)
  - the 10 MB_* nested lookups

Top-level rule counts at N=16 compared with the base font:

| Lookup | Base | Prototype |
|---|---|---|
| TAG | 39 | 35 |
| CONFIRM | 44 | 38 |
| PAD | 222 | 213 |
| COPY_A | 20 | 10 |
| LOCAL | 77 | 57 |
| RIPPLE | 100 | 10 |
| MUL_* (new) | — | 155 |
| Lookups in total | 101 | 96 |

Glyph families: 914 new, 212 removed, about +700 net. The order keeps every wildcard class to one
or two contiguous ID ranges (RT2).

- **New:**
  - `opV_*`
  - blanks: 6 kinds × 10 b values. `xbLb xbLt xbU` are base glyphs; `xbMb xbMt xbT` are GDEF
    marks.
  - `xf{R,Q,P}` (3 × 100)
  - `bx{L,M,T,U}` (4 × 10, GDEF ligatures)
  - `xs{R,Q,P}` (3 × 100; `xsR` are GDEF marks)
  - `xc` (200)
  - `eqX topX rodX ovfX`
  - `xr0–9`
- **Removed (v1):** `slotM eqMT eqM* ma* sm* rm*`.
- **Display and advance:** all grid cells use `DISPLAY_EMPTY` and have zero advance.

### Correctness

Let V_j = Σ_{i<j} low(i,0)·10^i + Σ_{k'} (low + 10·high)(j,k')·10^{k'+j}. Then:

- V_0 = a·b_0, because the CSA fallback has low_prev = high_prev = 0.
- The CSA step gives V_j = V_{j−1} + a·b_j·10^j. Each cell adds the previous row's low at the same
  column and the previous row's high from one column below. The previous row's tail low (k'=0)
  becomes a final digit.
- Every sum stays ≤ 9 + 81 + 9 = 99, so a pair of digits always holds it.
- high(j, N) = 0 because a_N = 0 and the inputs at k' = N are 0, so nothing is lost off the left
  edge.
- The top row's pairs are resolved by MUL_CARRY's ripple. The final value is Σ tails + top row =
  A·B, with at most 2N digits.

**Distance independence.** Each read is at a constant distance (N+1, N+2 or 2N+2) for every p, q
and k'. Two GDEF views make this possible:

- In the fill view, the A digits are N+2 glyphs left of row 0's cell k', whatever q is.
- In the read view, the tails and the top row line up as one little-endian number ending at `=`.

**Type 8 order.** Reverse chaining processes the buffer from the end. The previous row (to the
right) and the right neighbour are therefore already rewritten when a cell is processed. This is
the raster-scan lemma of research/05 §6.3, mirrored.

### Fail-closed

- The grid only writes hidden zero-width glyphs: nothing visible appears until SEAL/REVEAL (D36).
- If HarfBuzz ≥ 12 aborts during the grid passes, the later forward passes (ZEROS, SEAL) do
  nothing, so the expression shows no result.
- On ≤ 11.x, exhaustion silently refuses later nested calls. The grid makes none, so it always
  completes. ZEROS and SEAL then fail closed exactly as in D38: SEAL is the last forward pass, and
  ops only decrease.
- Overflow (q > N) turns the top rod into `ovfX` ∈ `@OVERFLOW_ANY`, and the expression shows
  `dead` (shared with + and −).
- A > N gets no position tag (shared with ÷), so the expression is untouched.

## 3. Alternatives considered

| Design | Passes | 2.6.4 ops (N=16, worst / char) | 14.x ops (N=16, % of 4096·len) | Growth (N=16) | Time 16×16 (14.2.1) | Verdict |
|---|---|---|---|---|---|---|
| **This grid** (LSB-first, Type 8, GDEF views) | 5 | **18.5 (29%)** | **28%** | **17.8×** | **1.7 ms** | **adopt** |
| D30 abacus grid (prototype-abacus `fea_multiply.py`; MSB-first, forward FILL_A/CSA, rows of 2W cells), VERIFIED here | 7 | 111.4 (**174%**, fails from N=12: 125%) | 47% | 29.6× | 5.1 ms | reject: forward passes charge ~2 nested calls per cell, which breaks the 2.6.4 budget. RT2 also measured 25–33% sanitizer use at N=20/30 inside the full font. |
| Partial-product rods at constant distance, like the adder (rod c sums every a_i·b_j) | 1 + adder | — | — | — | — | impossible as one pass. Rod c would need up to N products, so the rules grow like 10^N (research/08 §6). This grid is that idea split into constant-distance steps per cell. |
| Shift-and-add, one D36 adder per B digit (ESTIMATE) | ≈ 3q + 2 (≈ 50 at N=16) | ≈ q·N calls for the multiplier broadcast (~13/char) + rods | ≈ q × the adder's FETCH cost, O(q·N²) spans | ≈ 2N per row: ~2× this grid | ≈ q × 0.1–0.5 ms | reject: passes scale with N (sanitizer, compile, lookup count), and it needs a 2N-rod adder for every partial product. |
| Two-view shift-and-add (research/05 §6.1) | 2N + 2 (34) | ≈ 0 (Type 8) | ~4N² spans per B digit (ESTIMATE, ≈ 16k ops for 16×16) | linear | — | reject: passes scale with N. Large GSUB arrays unless normalised. |
| Schoolbook with carries (research/06 M2) | 3N + 5 (53) | per-row ripple, nested | — | 2N per row | — | reject: passes scale with N. Carries must settle row by row. |

## 4. Measurements (VERIFIED)

Fonts are Regular, with the + / − adder at W = 169. There is one row per N, and every font is the
whole calculator. "Worst" is the worst ops per character over the corner lines, 200 random lines,
and (for 14.x) a scan of every q.

| N | Glyphs | Subtables | GSUB bytes | WOFF2 | Growth (worst, `1×9…9=`) | 2.6.4 ops/char (% of 64) | 3.4–11 (% of 1024) | 14.2.1 ops/char (% of 4096) | 15.2.0 (% of 65536) | Sanitizer % 2.6.4 / 3.4 / ≥ 8 | `N×N` (all nines) µs, 14.2.1 / 15.2 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 1,866 | 384 | 109,732 | 18,672 | 3.40 | 4.5 (7.0%) | 0.4% | 36.4 (0.9%) | 0.1% | 5.72 / 3.15 / 2.25 | 11.5 / 12.2 |
| 4 | 1,906 | 386 | 111,426 | 18,852 | 5.57 | 6.5 (10.2%) | 0.6% | 93.9 (2.3%) | 0.1% | 5.82 / 3.20 / 2.28 | 40.6 / 45.1 |
| 8 | 1,986 | 390 | 114,986 | 19,344 | 9.73 | 10.5 (16.4%) | 1.0% | 311.9 (7.6%) | 0.5% | 6.01 / 3.29 / 2.34 | 250 / 265 |
| 12 | 2,066 | 394 | 118,866 | 19,948 | 13.80 | 14.5 (22.7%) | 1.4% | 671.8 (16.4%) | 1.0% | 6.16 / 3.36 / 2.40 | 761 / 838 |
| **16** | 2,146 | 398 | 123,066 | 20,108 | **17.84** | **18.5 (28.9%)** | 1.8% | **1,158 (28.3%)** | 1.8% | **6.29** / 3.43 / 2.45 | **1,740 / 1,896** |
| **20** | 2,226 | 402 | 127,672 | 20,456 | 21.87 | 22.5 (35.2%) | 2.2% | 1,733 (42.3%) | 2.7% | 6.40 / 3.49 / 2.49 | 3,628 / 3,848 |
| 24 | 2,306 | 406 | 132,556 | 20,764 | 25.89 | 26.5 (41.4%) | 2.6% | 2,370 (57.9%) | 3.7% | 6.48 / 3.54 / 2.53 | 5,837 / 17,752 (noisy) |

For comparison, the base v2 font (no grid, v1 one-digit-B ×) has:
- 1,524 glyphs, GSUB 54,120 B, WOFF2 15,296 B
- sanitizer 11.6% (2.6.4) / 3.05%. The sanitizer budget is 8× or 64× the GSUB bytes. The CSA's
  101 × 300-entry arrays are large but cheap to check, so the percentage drops while the bytes
  double.
- `12×9=` costs 93 ops (2.6.4) / 812 (14.2.1), 21.6 µs.

**Ops of single expressions at N = 16, with an unlimited budget:**

| Line | 2.6.4 (= 3.4–11) | 14.2.1 | 15.2.0 |
|---|---|---|---|
| `1×1=` | 74 | 1,833 | 1,873 |
| `1×` + 16 nines | 104 | 11,933 | 12,325 |
| 16 nines `×1=` | 104 | 1,953 | 1,997 |
| 16 × 16 nines | 134 | 12,053 | 13,593 |
| `12×34=` | 78 | 3,326 | 3,381 |
| `9×` + 13 digits (14.x peak) | 98 | 18,531 | 18,889 |

**Why 2.6.4 costs 4N + 10:** the cost is the same for every operand, apart from the 2 per extra
digit. ZEROS makes one nested call per product rod (2N), and on this base SEAL makes another 2N.
On main, D38 makes `bq` a ligature that SEAL skips, so the expected cost is about 2N + O(result
digits). That is ≈ 10 ops/char at N=16, not yet measured on main.

**Why 14.x peaks below the longest B:** the ops grow by about q·(N+1)·N spans until the buffer
passes about 255 glyphs (q·(N+1) + 3N ≳ 255). After that they drop (for example, at N=16 by q:
… 17,233, 18,531, 14,689, 11,279, 11,933). Every q was scanned for p ∈ {1, 2, N}.

**Packed lines.** K copies of the 2.6.4-worst unit `1×1=` (or the 14.x-peak unit), K = 1, 10, 100,
400, ran with the NORMAL budget. **Every copy shows its correct result on all six versions.**

| Version | Unit | N=16 | N=20 | N=24 |
|---|---|---|---|---|
| 2.6.4 | `1×1=` | 23.8% | 28.8% | 33.8% |
| 14.2.1 | peak unit, K=50 | 26.7% (14.8 ms) | 39.6% (19.6 ms) | 53.5% (24.8 ms) |

Each cell is the share of the budget used. The cost per expression stays proportional to the
expression's own length.

**Correctness and other engines:**

| Run | Result |
|---|---|
| `test_mul.py --regression`, N ∈ {2,4,8,12,16}, 2,000 random each | 76,615/76,620 |
| Same, Strict, N ∈ {8,16} | 24,742/24,744 |
| Same, N=20, 3,000 random | 21,995/21,996 |
| All six HarfBuzz versions, corners + random | 205/205 per N, identical |
| CoreText `ctbatch`, N ∈ {2,4,8,12,16,20}, corners + edges + 400–600 random + overflow + 60 multi-expression | 3,258/3,258; glyph streams identical to HarfBuzz; max line growth 29× |

- Every `test_mul.py` suite passes: random; lengths (every p, q pair); edges; overflow (A > N,
  B > N, products of 2N digits); multi (200 multi-expression lines); exhaustive N=2; and the whole
  v2 HarfBuzz regression (add, sub, mul, div, lengths, maxlen, edge, multi, guard, text, noise,
  strict-splits).
- **The only failures** are RT1's hand-written `("2+2= 3*12=", NO_RESULT, NO_RESULT)` at
  `tests/rt1_cases.py:80`. It encodes v1's one-digit-B rule. The font now shows 36, which is what
  the updated oracle expects.
- The CoreText max line growth of 29× comes from + lines (the W=169 adder); × alone is ≤ 21.9×.

**Abort and exhaustion:**

| Run | Shapings | Correct | No result | Partial | WRONG |
|---|---|---|---|---|---|
| HarfBuzz 15 sweep, `abort_mul.py`, N=16, 31 lines × 401 abort points | 12,431 | 816 | 11,569 | 46 | **0** |
| Same, N=20 | 9,331 | 321 | 8,965 | 45 | **0** |
| 2.6.4 exhaustion, `abort_mul_old.py`, 0…80 burner passes × 31 lines | 2,511 | 1,708 | 779 | 24 | **0** |
| 2.6.4 exhaustion, N=20 | 2,821 | 1,685 | 1,112 | 24 | **0** |
| 3.4.0 and 11.0.0 exhaustion, burners 1000…1030, each version | 961 | 465 | 481 | 15 | **0** |

Each burner is its own LookupList entry; HarfBuzz merges repeated indices of one feature.

## 5. Recommendation

1. **Adopt this grid.** It is 5 Type 8 lookups, a constant number for every N. Its 2.6.4 cost is
   only the back end's ZEROS and SEAL calls, and on main D38 makes that O(digits).
2. **N = 20**, the largest N with ≥ 2.3× headroom on every budget:

   | Budget | N=20 |
   |---|---|
   | 2.6.4 | 35% |
   | 14.x | 42% |
   | 15.2 | 2.7% |
   | Sanitizer (2.6.4) | 6.4% |
   | Growth | 21.9× (CoreText target 64×, HarfBuzz 2.x cap 32×) |
   | Worst time | 3.6 ms per expression |

   It equals the current ÷ cap (`DEFAULT_MAX_DIGITS = 20`). × and ÷ share A's position tag, so
   nothing changes for ÷.
3. **Ceilings:**
   - N = 24 is verified within all budgets, but at 58% of the 14.x budget.
   - The HarfBuzz 2.x 32× buffer cap allows N ≲ 30.
   - On ops, the 14.x peak passes 100% at about N ≈ 30 (extrapolating ~N^2.3).
4. HANDOFF's "keep N ≤ 16" came from RT2's measurement of the **D30** design: 25–33% sanitizer use
   and Chrome freezes at N=20/30. This design uses 6.4% at N=20 and is about 3× faster per
   expression (`1×1=` 135 vs 453 µs, `N×N` 1.7 vs 5.1 ms at N=16). Still, **re-check Chrome responsiveness at N=20** before release (§7).
5. If the coordinator prefers N = 16 (≥ 3.5× headroom everywhere), × needs its own A ≤ 16 guard
   while ÷ keeps 20. The cheapest way is a × copy of the A position tags. The A digit at position
   N+1 must not exist, otherwise FILL_A0 silently drops a_N. The guard costs about 20 glyphs and 2
   TAG rules.

## 6. Integration plan into `glyphcalc/src`

Port onto main (≥ 782f713, D38/D39), not onto 4ebbed3. Most of the prototype is a straight copy:
`mul_gsub_program.py` and `mul_glyph_inventory.py` are line-level edits of the 4ebbed3 files
(`diff glyphcalc/src/gsub_program.py research/artifacts/v2-mul/mul_gsub_program.py`).

1. **`constants.py`**:
   - Move in `mul_constants.py`'s design constants:
     - `ROW_*`, `CELL_*`, `BLANK_*`, `BLANKS_READING_A/ROW`, `BLANK_TO_CELL`
     - the `PREFIX_*` names
     - `GLYPH_EQ_MUL eqX`, `GLYPH_TOP_ROD_MUL topX`, `GLYPH_ROD_MUL rodX`,
       `GLYPH_OVERFLOW_MUL ovfX`
     - `LOOKUP_FILL_A0/FILL_A/CSA/CARRY/READ`, `LOOKUP_FLAG_VIEW`
   - Insert the five lookups into the top-level order after FETCH_A.
   - Do not move the measurement-only constants (`HB_VERSIONS`, `HBOPS_*`, paths).
   - Remove `GLYPH_EQ_TAG_MUL`.
   - `FORWARD_LOOKUPS` is unchanged.
2. **`glyph_inventory.py`**:
   - Delete `MAX_MUL_CARRY`, `slotM`, `eqMT`, `eqM*`, `ma*`, `sm*`, `rm*`.
   - Add the name helpers `b_confirmed`, `blank_cell`, `filled_cell`, `sum_cell`, `carried_cell`,
     `rod_digit` and `add_grid_cell` (`DISPLAY_EMPTY`, zero advance).
   - In the "[mul only]" slot between `bsV*` and `dV*`, add in order: `opV_*`, A-reading blanks,
     row-reading blanks, `xf R/Q/P`, `bx L/M/T/U`, `xs R/Q/P`, `xc`, `eqX topX rodX ovfX`,
     `xr0–9`.
   - The comment "LAYOUT_MUL / LAYOUT_DIV" becomes "LAYOUT_DIV".
3. **`gsub_program.py`**:
   - **`emit_classes`:**
     - Call `emit_mul_classes` after `RAW_DIGIT`.
     - Drop `ma`, `EQM`, `SM_*`, `MSRC`, `RM_*`, `LAYOUT_MUL`, and `eqMT` in `EQUAL_ANY`.
     - Add `@BX_ALL` to `DIGIT_ANY`.
     - Use `eqX` instead of `@EQM` in `BAD_PREDECESSOR` and `EQ_SEALABLE`.
     - Add `ovfX` to `OVERFLOW_ANY` and `@XR_ALL` to `ADDSUB_STATES`.
   - **`emit_tag`:** split the `OPT_MULDIV` rule (× B uses `@BT`, ÷ keeps `@DT`), and drop the ×
     eq-tag rule.
   - **`emit_confirm`:** add the 5 row-kind rules and drop the `eqM` rules.
   - **`emit_pad`:** add `mul_grid_rows` (40 rules) and `sub eqX by eqX topX rodX×2N`.
   - **Remove:** `MB_*` from `emit_nested_lookups`, × from `emit_copy_a`, the × rules from
     `emit_local` and `emit_ripple`.
   - **New emitters:** `emit_mul_fill_a0`, `emit_mul_fill_a`, `emit_mul_csa`, `emit_mul_carry`,
     `emit_mul_read`, called from `generate_fea` after `emit_fetch_a`.
   - **`emit_zeros`:** `sub [eqX bq] xr0' @XR_ALL by bq` and `sub @XR_ALL' by [h0..h9]`. This
     matches D38: `bq` is a GDEF ligature that SEAL skips.
   - **`emit_gdef`:** add `mul_b_digits()` to the ligatures (the B row heads sit left of `=`, which
     D38's SEAL view already allows), and `mul_mark_cells()` to the marks.
   - **D39 (`ss01` beads)** maps visible result digits, and × now produces the same `h*` / visible
     digits. Verify it, but no change is expected.
4. **Tests:**
   - `testlib.Oracle`: for ×, `operands_ok` / `starts_expression` take B of 1…N digits (it was 1) and
     A ≤ N. Copy `test_mul.MulOracle`.
   - `rt1_cases.py:80`: `2+2= 3*12=` now shows `4` and `36` (as D36 did for its two cases).
   - `test_harfbuzz.py`: widen the mul suite to B ≤ N, and add `test_mul.py`'s lengths, exhaustive
     N=2, overflow and multi suites.
   - `test_abort_safety.test_lines`: add `abort_mul.abort_lines`.
   - `test_hb_versions.py` packed family: add `1×1= ` × {1…400} and the 14.x peak unit
     `9×<⌊255/(N+1)⌋ digits>=`.
   - Move the 2.6.4 exhaustion sweep (`abort_mul_old.py`) into the version matrix.
5. **Docs:**
   - **DECISION-LOG:** add the next D-entry (D43, after D42 took the sign-guard). Trigger: the HANDOFF item.
     Design: this document. Evidence: §4 and the full-suite run after the port.
   - **HANDOFF §3 item 3:** mark it done.
   - **README:** update the operator table (× = N×N).
   - **docs/versions** and **PLAN §6.**
6. **Re-run** `run_all.sh` on the ported build. That covers Chrome, Firefox and WebKit, live typing,
   the version matrix, both abort sweeps and CoreText. Also run the Windows kit (DirectWrite).

## 7. Risks and open items

- **DirectWrite is untested.** The design depends on two things not yet checked there:
  - honouring `IgnoreLigatures IgnoreMarks` on Type 8 lookups, with GDEF-classed marks inserted by
    GSUB;
  - backtrack ≥ 2N+2 = 42 glyphs (N=20).

  CoreText passes with identical glyph streams. Run `tests/windows` on the ported build.
- **Time on modern HarfBuzz.** MUL_CSA tries about 50 of its 100 rules per cell, each with an
  N-step lookahead, so a q × N expression costs O(q·N²). That is 1.7 ms at N=16 and 3.6 ms at
  N=20. A page with many large products re-shapes noticeably on each edit, so check Chrome
  responsiveness.
  - **Possible later fix:** give rows without a previous row (L, U) their own filled-cell kind, so
    their CSA rule matches first. That saves ~100 failed attempts per row-0 cell. Grouping CSA
    rules by low digit would also help.
  - **Update (v3.4, D65):** neither was built. v3.4 replaces the carry-save rule with a row-ripple rule (the carry comes from the right neighbour in the same row), which removes MUL_CARRY and makes a wrong rule fail at its first glyph (`research/mul-ripple.md`). This file describes the v2.0 five-lookup grid.
- **2.6.4 leading zeros.** ZEROS still makes one nested call per leading-zero rod (about 2N − (p+q)).
  Knowing structurally that column c ≥ p+q is empty would need a "padding" flag carried through the
  CSA states. That is not worth it at 29–35% use.
- **The prototype ties × and ÷ to one N.** At N = 20 this is a feature (÷ is unchanged). At any
  other N, ÷'s dividend cap moves with it unless the separate guard of §5.5 is added.

## 8. Reproduce

```sh
V=research/artifacts/v2-mul
python3 $V/build_mul_font.py --widths 2,4,8,12,16,20,24                 # build/GlyphCalcMul-N*-Regular.*
python3 $V/build_mul_font.py --widths 8,16 --boundary strict
python3 $V/test_mul.py --widths 2,4,8,12,16 --cases 2000 --regression   # results/test_mul.json
python3 $V/test_mul.py --widths 8,16 --regression --style Strict --report $V/results/test_mul_strict.json
$V/hbops/build_hbops.sh <dir with harfbuzz-<v>.tar.xz>                   # hbops/bin/hbops-<v>
python3 $V/measure_mul.py --abacus-dir <dir with AbacusMul-W*.ttf> \
    --sanitizer-bin-dir <glyphcalc/tests/hb_versions/build/bin>          # results/measure_mul.json
swiftc -O glyphcalc/tests/coretext/ctbatch.swift -o $V/build/ctbatch
python3 $V/test_mul_coretext.py --widths 2,4,8,12,16 --cases 400
python3 $V/abort_mul.py --width 16 --sweep 400                           # HarfBuzz >= 12 abort sweep
python3 $V/abort_mul_old.py --width 16 --burners 0-80                    # 2.6.4 / 3.4 / 11 exhaustion
```

The D30 comparison fonts come from
`cd prototype-abacus && python3 build_multiply.py --width W --out-dir DIR`.
