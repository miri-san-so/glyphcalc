# v3.4: the row-ripple multiplication grid (faster long ×)

Branch `mul-ripple` from main at v3.3 (1614876). Design B of `scratchpad/mulplan/shared/theirs.md` §5 ("Design 1,
row-ripple grid"), built under the constraints of `shared/budget.md`. The orchestrator sets the version (3.400); the
fonts in this branch still say 3.300.

Labels: **MEASURED** = run on this branch's fonts. **PROVED** = argued below and checked by a model or the font.
**ESTIMATE** = arithmetic only.

---

## 0. Summary

{{SUMMARY}}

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

{{SIZE}}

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

{{ORDER}}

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

{{VERIFY}}

## 7. Speed (MEASURED)

{{SPEED}}

## 8. Tests changed

- `tests/test_invariants.py`: MUL_CARRY's expected type stays, with a comment (csa builds only); the lookup-order check
  reads `constants.TOP_LEVEL_LOOKUPS`, which no longer has MUL_CARRY. {{WILD}}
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

{{RISKS}}
