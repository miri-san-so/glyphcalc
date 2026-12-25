# v3.4: the row-ripple multiplication grid (faster long ×)

Branch `mul-ripple` from main at v3.3 (1614876). Design B of `scratchpad/mulplan/shared/theirs.md` §5 ("Design 1,
row-ripple grid"), built under the constraints of `shared/budget.md`. The orchestrator sets the version (3.400); the
fonts in this branch still say 3.300.

Labels: **MEASURED** = run on this branch's fonts. **PROVED** = argued below and checked by a model or the font.
**ESTIMATE** = arithmetic only.

---

## 0. Summary

| Question | Answer |
|---|---|
| What changed | MUL_CSA's cell rule: s = digit(j−1, k'+1) + a·b + carry(j, k'−1), carry tested first (1 glyph test for a wrong rule). MUL_CARRY and its 200 `xc` glyphs are gone. |
| Correct? | **Yes.** 4,027,600 × lines (8,055,200 shapings, plain and ss02, Regular and Strict: exhaustive 0..999 × 0..999 for `*` and `×`, random and every length pair 1..20 × 1..20, 2,000 overflow lines): **0 wrong, 0 visible differences from v3.3**; every 21-digit line shows no result. test_harfbuzz Regular 471,988 / 471,988, Strict 472,033 / 472,033. test_invariants 399 / 399. test_abort_safety Regular: 17,365 aborted shapings, **0 WRONG** (fail-closed). |
| Faster? | **20 × 20: 3.1–3.4×** (4.09 → 1.31 ms in the quieter run); MUL_CSA 4.4× less time; 1 × 1 to 9 × 9: 2.3–3.1×; 20 × 1 1.8×, 1 × 20 1.5×, all nines 2.0×. |
| Subtables | Regular 2,013 → **2,001**, Strict 2,014 → **2,002** (MUL_CSA 101 → 110, MUL_CARRY −21). |
| Bound | s ≤ 10·b + 9 ≤ 99 (carry ≤ b by induction); the leftmost cell has a = 0, d = 0 and carry-in ≤ 9, so no carry out (§2). |
| v3.3 rebuild | `--mul-grid csa --variant-name X`: GSUB, GDEF, glyf, hmtx, cmap byte-identical to v3.3 (both styles). |
| Fail-closed | budget.md §2's eight rules hold (§5): hidden glyphs only, PAD unchanged, no nested calls, overflow → `dead`. |


---

## 1. Design

The grid (D43, `research/v2-multiply.md` §1) is unchanged: one row of N+1 = 21 cells after every digit of B, rows
b_{q-1} .. b_0 from left to right (row 0 next to `=`), cell (j, k') stands for column j + k', k' = N .. 0 left to
right. FILL_A0 and FILL_A still put a = a_{k'} and b = b_j into every cell (`xf{K}_a_b`, K = R body, Q tail, P top
or single row). Only the rule of MUL_CSA changes, and MUL_CARRY goes.

| | v3.3 (`--mul-grid csa`) | v3.4 (`--mul-grid ripple`, default) |
|---|---|---|
| cell sum | s = low(j−1, k'+1) + a·b + high(j−1, k') | s = digit(j−1, k'+1) + a·b + carry(j, k'−1) |
| reads | previous row at distances N+1 and N+2 | right neighbour at distance 1 (same row, already rewritten by this Type 8 pass); previous row at N+1 |
| cell after CSA | carry-save pair `xs{K}_{s%10}_{s/10}` | final digit and carry out, the same glyphs `xs{K}_{s%10}_{s/10}` |
| top row | still carry-save; MUL_CARRY ripples it into `xc_{d}_{c}_{h}` | already final |
| MUL_READ reads | tails `xsQ` (low) and top row `xc` (digit) | tails `xsQ` and top row `xsP` (low = digit) |
| a wrong rule fails | after up to N+2 glyph tests (N wildcards first) | after 1 glyph test (the carry is the first lookahead glyph) |

Rules of the ripple MUL_CSA (all Type 8, input `@XF_ALL'`, 300 glyphs, one subtable each):

```
full:c{C}:d{D}  rsub @XF_ALL' @MCARRY_C @WILD_CSA x (N-1) @LOW_SRC_D  by s = D + a*b + C      (100 rules)
row0:c{C}       rsub @XF_ALL' @MCARRY_C                               by s = a*b + C          (10 rules)
```

- `MCARRY_C` = every `xs{R,Q,P}_*_C` (any kind, low digit any, high digit C); `MCARRY_0` also holds the row heads
  `bxL*`, `bxM*` and `eqX`. These are the right neighbours of a tail: the head of the previous row (the previous row
  of a row j ≥ 1 is L or M, never T) or the `=` after row 0. So a tail always gets carry-in 0.
- `LOW_SRC_D` is v3.3's class (xsR / xsQ with low D; `LOW_SRC_0` also holds the heads `bxL*`, `bxM*`, which the
  leftmost cell k' = N reads: digit 0).
- `WILD_CSA` is v3.3's class (`@BX_ALL @XS_ALL`), now N−1 copies between the carry and the digit.
- Row 0 (L) and the single row (U) have no previous row. Their read at N+1 (and every wildcard past k'+1) lands on
  `eqX`, `topX` or a `rodX`, which no class above holds, so every `full` rule fails and `row0:c{C}` applies:
  s = a·b + C.
- Rows j ≥ 1: the previous row is to the right, so this right-to-left pass has rewritten it already, and every glyph at
  distance 2..N+1 is an `xs*` or a head. A row j ≥ 1 cell therefore always matches exactly one `full` rule (§4), and
  never reaches a `row0` rule.
- No new glyphs. The 200 `xc_*` glyphs of MUL_CARRY are not made in a ripple build (`glyph_inventory`, csa only):
  3,970 glyphs instead of 4,170. Every other glyph keeps its relative order, and the IDs after `xsP_9_9` move down
  by 200.

Build switches (`src/build_font.py`):
- `--mul-grid {ripple, csa}`, default ripple. `--mul-grid csa --variant-name X --output-dir D` is v3.3's grid.
- `--mul-order PATH`: a JSON list of rule keys, most frequent first (§4). The default is the shipped
  `src/mul_order.json` (from agent mul-freq). Any other value needs `--variant-name`.
- `constants.MUL_GRID_STATE` carries both into the inventory and the FEA writer, as `KDIV_GRID_STATE` does for ÷.
- `constants.top_level_lookups()` puts MUL_CARRY after MUL_CSA only in a csa build; `constants.MUL_GRID_LOOKUPS` is
  the ripple list, `MUL_GRID_LOOKUPS_CSA` v3.3's (the pre-D50 control font of `test_abort_engines` uses it).
- The display map names the mode only when it is not the default (`mul_grid`); `testlib.load_display_map` sets
  `widths.mul_grid` from it (a map without the key that lists MUL_CARRY is csa).

**csa rebuilds v3.3 byte for byte (MEASURED).** `--mul-grid csa --variant-name CSA` for Regular and Strict: GSUB,
GDEF, cmap, glyf and hmtx tables are byte-identical to the v3.3 fonts of 1614876, and so is the glyph order. The FEA
text differs only in the variant's name.

## 2. Proofs: s ≤ 99, and the leftmost cell has no carry out

Notation: row j, multiplier digit b = b_j, cells k' = 0 .. N processed right to left by Type 8; d_{k'} = digit of
(j−1, k'+1) (0 for row 0 and for k' = N); c_{k'} = carry out of cell k' (c_{−1} = 0, the tail's right neighbour is
a head or `=`, both in MCARRY_0); a_{k'} ≤ 9, and a_N = 0 because A has at most N digits (L / U rows insert the
k' = N cell already filled with a = 0, FILL_A copies that 0 up through M and T).

**Lemma 1 (carry ≤ b).** For every cell, c_{k'} ≤ b.
By induction on k'. c_{−1} = 0 ≤ b. If c_{k'−1} ≤ b, then s_{k'} = d_{k'} + a_{k'}·b + c_{k'−1} ≤ 9 + 9b + b =
10b + 9, so c_{k'} = ⌊s_{k'} / 10⌋ ≤ b. ∎

**Corollary (s ≤ 99).** s ≤ 10b + 9 ≤ 99, so (s mod 10, s div 10) is a pair of digits and the cell's output is one of
the existing `xs{K}_{low}_{high}` glyphs (`ripple_outputs` also raises at build time if a sum reached 100). The carry
read from the right neighbour is a digit 0..9, which is why MCARRY has ten classes. theirs.md's bound (9 + 81 + 9)
is the weaker form of the same argument.

**Lemma 2 (no carry out of the leftmost cell).** At k' = N, a_N = 0 and d_N = 0 (the cell reads the head of row j−1,
which is in LOW_SRC_0; row 0 reads nothing), so s_N = c_{N−1} ≤ b ≤ 9 and c_N = 0. ∎
The arithmetic reason is the one theirs.md gives: the partial product A·(b_0 + … + b_j·10^j) < 10^N · 10^{j+1}, so it
fits columns 0 .. N+j, and column N+j is row j's leftmost cell.

**Lemma 3 (each row adds a·b_j·10^j).** Let D_j = Σ_{k'} digit(j, k')·10^{k'}. With s_{k'} = digit_{k'} + 10·c_{k'}:
Σ_{k'=0}^{N} s_{k'}·10^{k'} = Σ d_{k'}·10^{k'} + A·b + Σ_{k'=1}^{N} c_{k'−1}·10^{k'}. The left side is
D_j + Σ_{k'=0}^{N} c_{k'}·10^{k'+1}; the carries cancel except c_N·10^{N+1} = 0 (Lemma 2), so
D_j = Σ_{k'} d_{k'}·10^{k'} + A·b = ⌊D_{j−1} / 10⌋ + A·b_j (D_{−1} = 0). Writing V_j = Σ_{i<j} digit(i, 0)·10^i +
D_j·10^j, V_j = V_{j−1} + A·b_j·10^j, so V_{q−1} = A·B: the tails' digits (columns 0..q−2) and the top row's digits
(columns q−1..q−1+N) are the product, which is exactly what MUL_READ already reads (tails `xsQ` low, top row now
`xsP` low). ∎

**Checked (MEASURED).** A Python model of the ripple grid (`scratchpad/ripple/tools/cover.py`) asserts s ≤ 99 and
c_N = 0 on every cell of 80,000 lines (20,000 random 1..20 × 1..20 against Python's product, then 60,000 lines rich
in 9s); it never fails. The font itself is checked in §6.

## 3. Subtables and size (MEASURED, `build/*.stats.json`)

| | v3.3 Regular | v3.4 Regular | v3.3 Strict | v3.4 Strict |
|---|---|---|---|---|
| subtables (all lookups) | 2,013 | **2,001** | 2,014 | **2,002** |
| MUL_FILL_A0 / FILL_A / CSA / CARRY / READ | 10 / 10 / 101 / 21 / 12 | 10 / 10 / **110** / — / 12 | same | same |
| × grid subtables | 154 | **142** | 154 | 142 |
| lookups (top-level) | 166 (55) | 165 (54) | 166 (55) | 165 (54) |
| rules | 3,630 | 3,618 | | 3,621 |
| glyphs | 4,170 | **3,970** | 4,170 | 3,970 |
| GSUB bytes | 325,588 | 326,302 (+714) | 328,594 | 329,308 (+714) |
| TTF bytes | 501,480 | 497,596 | 504,524 | 500,636 |
| WOFF2 bytes | 60,768 | 60,288 (−480) | 60,900 | 60,280 (−620) |

- Both styles stay under the 2,048-per-walk rule (8 walks), with 47 / 46 subtables to spare (35 / 34 in v3.3).
- LCD: 2,001 subtables, GSUB identical to Regular (`test_invariants` check 8).
- MUL_CSA: 100 `full` + 10 `row0` = 110 subtables. `gsub_compact` merges nothing in it (every rule has its own
  context).
- `WILD_READ` is now 216 glyphs in 2 ID ranges (the `xc` block is gone from between `xsP` and `eqX`).
- The ripple MUL_CSA has a span of N+2 = 22 glyphs per `full` match (v3.3: N+3 = 23) and 2 per `row0` match, so the
  span-charged op cost of HarfBuzz 12–15.1 per × cell is a little lower (ESTIMATE; not measured with the probes).


## 4. Rule keys, exclusivity and order

Keys (written for agent mul-freq to `scratchpad/mulplan/rule-keys.md`):
- `full:c{C}:d{D}` (C, D in 0..9): carry C at lookahead 1, digit D at lookahead N+1. 100 keys.
- `row0:c{C}`: carry C at lookahead 1 only. 10 keys.

**Exclusivity (checked at build time, `gsub_program.check_ripple_exclusivity`).** `MCARRY_0..9` are pairwise disjoint
(a glyph `xs{K}_{l}_{h}` has one high digit h; the heads and `eqX` are in MCARRY_0 only), and `LOW_SRC_0..9` are
pairwise disjoint (one low digit; the heads only in LOW_SRC_0). Two different `full` keys differ in C, tested at
position 1, or in D, tested at position N+1, so at most one of them matches a cell: their order cannot change any
output. `row0:c{C}` overlaps every `full:c{C}:d*` (it has no lookahead past position 1) and is exclusive with every key
of another C. So **the only constraint is: `row0:c{C}` after all ten `full:c{C}:d*`**.
`gsub_program.ordered_ripple_keys` enforces it, and also rejects unknown and duplicate keys; keys missing from an
order file follow in the default order (`full:c0:d0 .. full:c9:d9`, then `row0:c0 .. row0:c9`).

**Shipped order.** `src/mul_order.json`, from agent mul-freq (`scratchpad/mulplan/freq/report.md`): all 110 keys
optimised for a 60/25/15 mix of random 1..20-digit lines, 1..6-digit lines and 20 × 20. `full:c0:d0` is first (41.5%
of cells, from A's zero padding), each `row0:c{C}` comes right after its own carry block. It passes the check above.

Per cell, mul-freq's model gives about 15.7 subtables tried and 97 glyph tests on its mix (v3.3: 48.5 and about 970;
ESTIMATE from its simulator, `freq/report.md`). The default order without the file (carry-major) would be 26.3 and
107.6. The measured effect of the whole change is in §7.


## 5. Fail-closed rules (budget.md §2)

| Rule | v3.4 |
|---|---|
| 1. No visible digit before SEAL | MUL_CSA writes the same zero-width, inkless `xs*` glyphs as v3.3; nothing else in the grid changed. `test_invariants` (zero-advance allow-list) passes. |
| 2. Unfinished grid is not sealable | A cell that CSA did not reach stays `xf*`, which is in no MCARRY or LOW_SRC class, so its left neighbour and the row above cannot match a `full` rule either, and a tail or top cell left as `xf*` is in no READ_SRC class: its rod stays `rodX`, which ZEROS never finalises. CSA can be cut only by a HarfBuzz ≥ 15.2 abort, which stops SEAL as well; on 12–15.1 Type 8 passes run to the end, and on ≤ 11 the grid makes no nested calls. As in v3.3, `row0:c{C}` would also fire on a cell whose previous row was not rewritten; that needs a cut inside CSA, i.e. the same 15.2 case. |
| 3. Pending blocks | unchanged (results still come out of ZEROS / SEAL / REVEAL). |
| 4. No ligature or multi-glyph Type 2 on visible glyphs | none added. |
| 5. Growth in the single PAD | PAD is unchanged; MUL_CSA is a single substitution per cell. The buffer of a 20 × 20 line is still 503 glyphs. |
| 6. Overflow ends in `dead` | MUL_READ's top rod still reads a grid cell only when B has more than N digits (`READ_SRC_CELL` = tails + top-row cells, `xsP` instead of `xc`). §6: every 21-digit line shows no result. |
| 7. Per-expression | No read crosses `=`: a row-0 cell's lookahead stops at `eqX`, which only MCARRY_0 holds (and only at position 1). |
| 8. Lookup list | MUL_CARRY removed from `constants.TOP_LEVEL_LOOKUPS` (54 top-level lookups, 48 under rlig). No nested calls added. |

## 6. Verification (MEASURED)

Script: `scratchpad/ripple/tools/verify.py` (4 processes, uharfbuzz 0.57 / HarfBuzz 15.0). Every line is shaped with
the v3.4 font, decoded by `testlib.decode_glyphs` and compared with `testlib.Oracle.render`; the Oracle's answer is
itself compared with `text + str(int(A) * int(B))` (Python's product). Every shaping is repeated on the v3.3 font of
the same style (1614876, from git), and the **visible signature** (outline hash of the decomposed glyph, x advance,
cluster, for every output glyph with ink or a nonzero advance) of the two must be equal. Strict lines start with the
`=` sentinel (as `test_harfbuzz` does). Each line is shaped plain and with `ss02`.

| Suite | Lines (per style: Regular + Strict) | Shapings | Wrong decode | Oracle ≠ Python | Visible signature ≠ v3.3 | No result |
|---|---|---|---|---|---|---|
| exhaustive A, B in 0..999, `*` and `×` | 2,000,000 + 2,000,000 | 8,000,000 | 0 | 0 | 0 | 0 |
| random 1..20 × 1..20 digits (12,000) + every length pair 1..20 × 1..20 as all nines and random (800) | 12,800 + 12,800 | 51,200 | 0 | 0 | 0 | 0 |
| overflow: one operand of 21..24 digits | 1,000 + 1,000 | 4,000 | 0 | (Oracle: no result) | 0 | **4,000 / 4,000** |
| **total** | **4,027,600** | **8,055,200** | **0** | **0** | **0** | |

Wall time 3,365 s on a loaded host (load average 15 to 42 from other agents).

**Coverage equation for MUL_CSA (MEASURED, `scratchpad/ripple/tools/mulcover2.py`, test_coverage's own extractor and
observer, both styles).** MUL_CSA defines 5,700 mappings (3 kinds × 100 (a, b) × 19 carry-in sums 0..18). The ripple
claims (`mul_ripple_family`) are 1,800. The reach suite's × lines alone fire the other **3,900, all of them**:
observed ∪ claimed = defined. No claimed mapping fires on them, nor on 2,000 more random lines rich in 9s. The full
`test_coverage.py` runs (about 80 minutes per style) were started by the orchestrator on 7059523.

Reachable set (the claim's complement; PROVED by Lemma 1, tight by the witnesses): for kinds R and P the carry-in
t = d + c takes every value 0 .. 9 + b; for a tail (Q) t = d takes 0 .. 9. 100 · (10 + b) summed over b gives 1,450
for R and for P, and 1,000 for Q: 3,900.

**Repo tests (MEASURED, reports written to a scratch directory, not to `tests/reports/`).**

| Test | Result |
|---|---|
| `test_invariants.py --skip-sanitizer` (as run_all.sh runs it) | **399 / 399 PASS** (lookup order without MUL_CARRY, zero-advance allow-list, GDEF, WILD_* ranges: WILD_READ 216 glyphs in 2 ranges, LCD = Regular, FontValidator). The sanitizer search (check 9) was started too but did not finish in 55 minutes on the loaded host and was stopped; the subtable count fell, so the 8-walk margin can only have grown. |
| `test_harfbuzz.py --exhaustive`, Regular | **471,988 / 471,988**, 0 aborts (`mul` 3,000, `lengths` 10,425 = every length pair, `exhaustive` 224,700, `maxlen`, `multi`, `edge`, ...) |
| `test_harfbuzz.py --exhaustive`, Strict | **472,033 / 472,033**, 0 aborts. Its own timing (single process, loaded host): `mul_grid` (20 × 20) median 2,380 µs, `mul_512` 171 µs (v3.3's report: 4,642 and 358 µs) |
| `test_abort_safety.py`, Regular (uharfbuzz burner sweep, × lines included) | **17,365 aborted shapings: correct 304, no result 16,999, partial 62, pending 0, WRONG 0 ⇒ FAIL-CLOSED**; `=?` states: MISLEADING 0, FALSE_MARK 0. Cuts landed in MUL_FILL_A0 165, MUL_FILL_A 320, MUL_CSA 326 and MUL_READ 425 times. |
| MUL_CSA coverage equation (above) | defined 5,700 = observed 3,900 + claimed 1,800, both styles |


## 7. Speed (MEASURED)

`scratchpad/ripple/tools/speed.py`: uharfbuzz 0.57 (HarfBuzz 15.0), one process, the two Regular fonts shaped in
turn (interleaved) for every run, median µs per shaping, 20 warm-up runs. The host was loaded by other agents (load
average 15 to 42), so absolute times are inflated and noisy; the ratios hold across both runs.

| Line | v3.3 (101 runs) | v3.4 (101 runs) | speed-up | v3.3 (301 runs, heavier load) | v3.4 (301 runs) | speed-up |
|---|---|---|---|---|---|---|
| 1 × 1 `7×8=` | 283 | 117 | 2.4× | 371 | 154 | 2.4× |
| 4 × 4 `1234×5678=` | 419 | 179 | 2.3× | 813 | 263 | 3.1× |
| 9 × 9 | 977 | 396 | 2.5× | 1,728 | 558 | 3.1× |
| **20 × 20** | **4,094** | **1,308** | **3.1×** | 9,157 | 2,696 | **3.4×** |
| 20 × 1 | 340 | 187 | 1.8× | 498 | 265 | 1.9× |
| 1 × 20 | 487 | 316 | 1.5× | 1,045 | 666 | 1.6× |
| 20 nines × 20 nines | 4,512 | 2,297 | 2.0× | 9,615 | 4,673 | 2.1× |
| `512*512=` | 337 | 150 | 2.3× | 442 | 201 | 2.2× |

Per-lookup profile at 20 × 20 (`88778932879217421809×77929081003390757938=`, `scratchpad/ripple/tools/profile.py` =
mul-profile's `ours_profile.py` with 101 traced runs; message-callback time minus the skipped-lookup floor; same
loaded host, so compare the columns, not the absolute values with profile.md):

| Lookup | v3.3 µs | v3.4 µs |
|---|---|---|
| MUL_CSA | 6,882 | **1,571** (4.4× less) |
| MUL_FILL_A | 576 | 805 (noise: the lookup is unchanged) |
| MUL_READ | 146 | 157 |
| MUL_FILL_A0 | 71 | 74 |
| MUL_CARRY | 11 | — |
| PAD, TAG, CONFIRM, ZEROS, SEAL | ≤ 17 each | ≤ 17 each |
| plain shaping (median of 100) | 8,400 | 2,915 |

At 4 × 4 the order changes: MUL_READ (122 µs, its 2N+2 = 42-glyph backtrack, unchanged) is now the largest lookup, then
MUL_CSA 71 µs and MUL_FILL_A 21 µs. Next targets: MUL_FILL_A (N+1 wildcards per blank cell, about a quarter to a third
of a 20 × 20 line now) and MUL_READ for short lines. All nines stay the slowest case (2×): every carry is large, so
cells walk many carry blocks before theirs.


## 8. Tests changed

- `tests/test_invariants.py`: MUL_CARRY's expected type stays, with a comment (csa builds only); the lookup-order check
  reads `constants.TOP_LEVEL_LOOKUPS`, which no longer has MUL_CARRY. `WILD_READ` now measures 216 glyphs in 2 ranges, inside the existing cap of 2.
- `tests/coverage_unreachable.py`: new claim family `mul_ripple_family` (carry-in d + c > 9 + b, or > 9 for a tail),
  with its proofs `WHY_MUL_RIPPLE` (Lemma 1) and `WHY_MUL_RIPPLE_TAIL`; `csa_family` (v3.3's claim) is used only for a
  csa build (`widths.mul_grid`).
- `tests/coverage_reach.py`: `MUL_RIPPLE_WITNESS_PAIRS`, 198 (A, B) pairs that reach every reachable ripple mapping
  (greedy cover over a model, then checked on the font, §6). Some B have leading zeros: that is the only way a top-row
  cell with b = 0 gets a nonzero digit from the row below (its carry-in is d alone). v3.3's 214 pairs stay in the suite.
- `tests/testlib.py`: `load_display_map` sets `widths.mul_grid`.
- `tests/test_abort_engines.py`: the pre-D50 control font's lookup list uses `constants.MUL_GRID_LOOKUPS_CSA` (that font
  has MUL_CARRY).
- `tests/test_abort_safety.py` needs no change: it names MUL_FILL_A0, MUL_FILL_A, MUL_CSA and MUL_READ only.

## 9. Open risks

1. **DirectWrite is still untested** (as for v3.3). The ripple rule reads one glyph to the right inside the same
   Type 8 pass, after that glyph was rewritten. Type 8 semantics require this (the lookahead sees the already
   substituted glyphs), HarfBuzz and the v3.3 grid already depend on it (FILL_A and CSA read the previous row the same
   way), and CoreText was not re-run on this branch. `test_coretext.py` (CoreText glyph streams against HarfBuzz) should
   run before release.
2. **Version matrix and real-engine abort sweeps not run here**: `test_hb_versions.py` (2.6.4 to 15.2) and
   `test_abort_engines.py` (6 probe builds) are the orchestrator's full-suite run. The grid makes no nested calls and
   writes only hidden glyphs, as before, so no change is expected on ≤ 11; on 12–15.1 the span charge per × match is
   slightly lower; on 15.2 a cut inside MUL_CSA leaves `xf` cells, which nothing seals.
3. **The 14.2.1 op share** (budget.md row 3b: × is the binding line there at 37%) was not re-measured. ESTIMATE:
   unchanged or a little lower (span 22 instead of 23 per matched cell, plus `row0` matches of span 2).
4. **The order file is a frequency model.** A different workload (all 9s) gains least (2.0×). Changing the order never
   changes an output (§4), but a future rule change must keep `ordered_ripple_keys`'s constraint; the build fails
   otherwise.
5. **Glyph IDs move** for everything after the old `xc` block (200 down). Nothing in the repo keys on raw IDs except
   the generated `build/*.glyphids.json`, but any external tool that cached v3.3 glyph IDs would misread.
6. **test_coverage** (about 80 minutes per style) was started by the orchestrator, not by this branch; the MUL_CSA part
   of its equation is checked in §6.

