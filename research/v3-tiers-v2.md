# v3 item 2.7 on the v2 engine: tiered rods for + and − with chains, decimals and a signed first operand

Branch `v3-tiers` (from main = v2.0 + explainer). Status: **design (this section) + prototype behind a
build flag (§6, measured)**. Nothing here changes the default fonts.

Labels: **MEASURED** = built and run on this machine; **ESTIMATE** = argued on paper. Every number in
this note carries one of the two.

## 0. Question

The v3 research prototype (`research/artifacts/v3/tiers/`, research/v3-research.md §2) tiered the
D43 engine: A + B and A − B, two unsigned integer operands, read by FETCH_B / FETCH_A. Its results
there (MEASURED on the D43 engine): `12+30=` 81 → 14 µs, worst +/− CoreText growth 43.5× → 8.1×,
packed lines on HarfBuzz 2.6.4 all correct.

v2 replaced that engine (D52/D53): chains of up to M = 4 operands, F = 8 fraction digits (every
operand padded to F fraction glyphs, so the fraction rods are always there), a signed first operand,
FETCH_1..FETCH_4 reading at distance R + t + 2 with operands < t hidden as GDEF ligatures, and
NORMALIZE turning signed column sums into digits and carries. Frame R = W + F + 1 = 169.

Can a short tier of R1 = W1 + F + 1 rods (W1 = 20, so R1 = 29) be read by FETCH_1..4, with an EXPAND
to the full 169-rod frame only when some operand has more than W1 integer digits?

## 1. Why the D43 design does not port directly

The D43 prototype ran FETCH_B and FETCH_A on the short tier, then EXPAND, then FETCH_B_L and FETCH_A_L
on the long tier. It could do that because both operands were still visible to the long reads.

In v2, FETCH_t hides operand t (GDEF ligature `dH*`, `ptH`, `padH`) so that FETCH_{t+1} reads operand
t+1 at a constant distance whatever the length of operand t. After the short tier every operand is
hidden. A long read of operand t needs exactly the v2 geometry: operands < t hidden, operand t visible.
GDEF classes are per glyph, and IgnoreLigatures is all or nothing, so the long tier cannot see
operand t among the other hidden operands.

Alternatives considered and rejected:

| idea | why not |
|---|---|
| Hidden operands as GDEF **marks**, the long reads with a per-operand mark filtering set | HarfBuzz (and CoreText) zero the advance of GDEF marks. The hidden operand glyphs ARE the operand on screen (`dH*` keep the digit's look and width), so the operands would collapse. |
| Expand first: decide "long" before FETCH_1 with a probe | The probe can see "operand t has > W1 integer digits" cheaply (look back R1+1 glyphs from the operator or `=` to its right), but carrying that bit to `=` across operands of variable length needs a "long" variant of every operand glyph (×2 the chain front end). |
| Interleave: FETCH_t, EXPAND_t, FETCH_tL per operand | Once a frame is expanded, the short reads of the later operands are geometrically wrong (the long rods sit between `=` and the low rods), and the low rods of a short frame and of an expanded frame are the same glyphs. |
| High rods to the right of rod 1 (no shift of the low rods) | The result would display its digits in the wrong order; GSUB cannot reorder. |
| Long rods in the shared `rv*` family | The first long rod (column R1+1) has a short rod as its right neighbour, whose live/exhausted flag is stale (from FETCH_4), so the exhaustion shortcut would fire wrongly; and every short rod of every expression would enter the long lookups' coverage. |

## 2. Design

Pipeline of + and − (new lookups in bold; everything else as in D53):

```
TAG CONFIRM PAD_OPERANDS PAD(short) COPY_A
FETCH_1 .. FETCH_4      short tier: R1 = W1+F+1 = 29 rods, distance R1+t+2; hide operand t as hd{t}*
**EXPAND**              Type 2, top level: ovf1 -> topL vL x (R-R1)          (expanded frames only)
**UNHIDE**              Type 1: hd{t}* -> cd{t}* / cp{t}P / pad{t}             (every chain operand)
**FETCH_1L .. FETCH_4L**  long tier: columns R1+1..R+1, distance R+t+2; re-hide operand t as dH*
NORMALIZE (+ the long rod family)  MUL_*  LOCAL RIPPLE REMAINDER ZEROS SEAL REVEAL ...
```

### 2.1 Short tier (every + / − expression)

- PAD inserts `sgnSlot stopC slotC × R1` after `eqC` (main inserts R = 169 slots).
- FETCH_t is main's FETCH_t with W = W1: distance R1 + t + 2, same rules, same WILD_t.
- Two changes:
  - The top rod (column R1+1 = integer column W1+1) reading a digit writes **`ovf1`** ("this
    expression needs the long tier"), not `ovfC`. `ovf1` is not an input of any FETCH rule, so it
    stays through the remaining short passes.
  - Operand t is hidden as a **per-operand, signed** ligature family `hd{t}{P|N}_{v}`, `hpt{t}`,
    `hpad{t}` (main: the shared `dH{v}`, `ptH`, `padH`), so UNHIDE can restore it.
- After FETCH_4 every short frame is complete: rods 1..R1 hold the signed column sums of all operands.
  In a frame that will expand they hold the correct low columns too (the low columns do not depend on
  the tier).

### 2.2 EXPAND (question: does any operand overflowing trigger the expansion for all of them?)

Yes. The frame is per expression, not per operand: rod k reads glyph k of every operand at
R + t + 2, so all operands share one geometry. One `ovf1` per expression, written by the first
operand whose integer part is longer than W1; later operands see `ovf1` as a frame glyph (it is in
WILD_t) and keep reading rods 1..R1 normally.

EXPAND is a **top-level** Type 2 lookup with one rule:

```
sub ovf1 by topL vL vL ... vL;      # R - R1 = 140 long slots
```

Afterwards the frame is `eqC sgnSlot topL vL_R .. vL_{R1+1} rod_R1 .. rod_1`. Rod k sits at
`eqC + R + 3 − k` for every k, exactly as in main, so the long reads use main's distance R + t + 2.
The low rods move, but they are finished. No nested call (HarfBuzz 2.x's nested-call budget, D38, is
not touched), and no marker on `=` or the sign slot is needed.

### 2.3 UNHIDE and the long tier

- **UNHIDE** (Type 1, no lookup flag, so it sees the ligatures) maps `hd{t}{s}_{v}` → `cd{t}{s}_{v}`,
  `hpt{t}` → `cp{t}P`, `hpad{t}` → `pad{t}` for every t, in every expression. Each pair of glyphs
  looks the same (digit, point, blank), so nothing visible changes.
- **FETCH_tL** (Type 8, IgnoreLigatures, WILD_t): main's FETCH_t restricted to the long rods:
  - inputs: a **long rod family** `vL`, `nrXL`, `rvL{a}_{L|X}` (a = −36..36), and `topL`/`topLX`;
  - exhaustion only through long exhausted states (`ROD_EXHAUSTED_L`): the first long rod (column
    R1+1) has a short rod on its right, never in that class, so it always attempts its read;
  - 19 digit rules (signed value), the top rod `topL` reading a digit = real overflow `ovfC` (D36,
    ZEROS makes the expression dead), "nothing found" → exhausted;
  - no padding or point rules: columns > R1 = 29 are integer columns;
  - last rule: re-hide operand t into main's final `dH*`/`ptH`/`padH`.
- In a short frame no glyph of the long family exists, so FETCH_tL only re-hides operand t
  (O(1) per operand glyph). Geometry of FETCH_tL: operands < t hidden (re-hidden by FETCH_{<t}L),
  operand t visible (UNHIDE): exactly main's FETCH_t.

### 2.4 NORMALIZE and carries across the tier boundary

NORMALIZE (Type 8, R→L) is unchanged except that its input classes also list the long family:
`rvL{a}` normalises like `rv{a}`, `vL`/`nrXL` like the never-real slot (carry → digit, else `bq`),
`topL`/`topLX` like the top rod. The tier boundary is invisible to it: rod R1+1 (long family) reads
the carry of rod R1 (short family, normalised) from the CARRY_c class of its right neighbour, as any
rod does. In a short frame, the top rod `stopC` at column R1+1 absorbs the final carry
(`99999999999999999999+1=` has 21 digits), as `stopC` at column R+1 does in main.

### 2.5 LOCAL, ZEROS, the D51 pending blocks, SEAL and REVEAL

- After NORMALIZE an expanded frame and a main frame are the same glyphs at the same positions
  (normalised rods and `bq`). LOCAL, RIPPLE, ZEROS, SEAL, REVEAL and the 14 pending-block glyphs are
  unchanged.
- Defence in depth: `ovf1` joins `OVERFLOW_ANY` (ZEROS: `ovf1` → `dead`, and the dead cascade covers
  every result glyph after it) and LOCAL's `UNDECIDED_LEFT` (as `ovfC`, D53). An `ovf1` can only
  survive if EXPAND did not run; §3 shows SEAL then cannot run either, but if it did, the expression
  would die instead of showing its low 20 digits.

### 2.6 Wildcard ranges (WILD_t still 2 ID ranges)

One class WILD_t serves both tiers: the frame block (main's `eqC sgnSlot stopC stopX ovfC slotC nrX
ptrL ptrX rv*` plus the new `ovf1 topL topLX vL nrXL rvL*`, appended inside the block), operators
1..t−1, operand t. The extra members are harmless: a short window exists only before EXPAND, when no
long glyph exists; a long window runs from a long rod leftwards through long rods, `topL`, `sgnSlot`,
`eqC`, the operators and operand t, and never meets a short rod. Glyph order: the new frame glyphs go
right after `rv*`, inside the block, so `frame + oV*` stays one range and operand t the second (bound
2, D45/D53). The per-operand hidden family `hd*` is in no wildcard class.

### 2.7 Cost (ESTIMATE; §6 has the measurements)

| | main (D54) | tiered, W1 = 20 |
|---|---|---|
| glyphs | 3,109 | +240 (MEASURED +239): long family 146 + `vL nrXL topL topLX ovf1` + 88 per-operand hidden − 0 (the 12 shared ones stay) |
| top-level lookups | 26 | 32 (+EXPAND, UNHIDE, FETCH_1L..4L) |
| GSUB | 169,202 B | about +8 to +12 KB (MEASURED +18.4 KB): the long FETCH rules have main's backtrack length; the short FETCH adds 4 × ~25 rules × 32 slots |
| growth `1+1=` | 48.25× (4 + 18 padding + 2 + 169) | (4 + 18 + 2 + 29) / 4 = **13.25×** |
| worst +/− growth | 48.25× | 13.25× (`1+1=`); a 21-digit operand: (24 + 18 + 2 + 169)/24 = 8.9×; `1+1+1+1=`: 9.4× |
| packed `1+1= ` on 2.x | 48.25× → blank from 43 units (D52) | ~10.8× per unit, under the 32× cap: should be all correct |
| short FETCH read distance | 172..175 | 32..35 (5.4× shorter) |
| short sum (ops) | 4 FETCH passes × ~11 live rods × rules × 172 | ~5× less in FETCH; plus 6 cheap passes over the operand glyphs |
| 160 + 160 | main | ≈ 0.85× of main (low 29 rods at the short distance), plus UNHIDE/EXPAND |

The fraction padding (F + 1 = 9 glyphs per operand) is now the larger part of a short sum's growth;
tiering the fraction rods is a separate question (not attempted).

## 3. Abort argument: what is visible after a cut at every point

Facts used (D33, D51, test_abort_engines): every computed glyph is empty and zero-width until SEAL,
except (a) operand glyphs that keep the typed look and (b) the 14 pending blocks SEAL writes. Engines:
≤ 11.x refuse nested calls once the budget is gone but run every lookup; 12.0–15.1 skip the
remaining forward lookups but finish every Type 8 pass; ≥ 15.2 stop every lookup at the abort glyph.

| cut lands in | glyphs that may be left | visible | why it cannot be wrong |
|---|---|---|---|
| TAG … PAD (short frame) | as main | typed text | as main |
| FETCH_1..4 (short) | rods, `ovf1`, a mix of `cd*` and `hd*` | typed text | `hd*` draw exactly what `cd*` draw; rods and `ovf1` are empty and zero-width |
| EXPAND | some expressions expanded, some with `ovf1` | typed text | `topL`, `vL` are empty and zero-width |
| UNHIDE | a mix of `hd*` and `cd*` | typed text | same look |
| FETCH_tL | long rods half read, operands a mix of `cd*`, `dH*` | typed text | long rods are empty and zero-width |
| NORMALIZE … ZEROS | as main | typed text | nothing sealed |
| SEAL, REVEAL | as main (D51) | result, nothing, or blocks + true last digits | unchanged by the tiers |

What makes SEAL safe is that it can only seal an expression whose every earlier pass finished:

1. **12.0–15.1.** A cut before SEAL skips every later forward lookup, SEAL included. The Type 8 passes
   that still run (FETCH_tL, NORMALIZE, RIPPLE, REVEAL) only move hidden states; REVEAL uncovers
   nothing without a sealed END. A cut inside EXPAND leaves `ovf1` in the unexpanded expressions;
   FETCH_tL does not cover `ovf1`, so it stays until the end.
   Which engines can stop inside EXPAND or UNHIDE (RT6-A A7, MEASURED): on HarfBuzz 2.6.4 to 14.2.1 the op
   budget never cuts there. ≤ 11.x charge only nested calls, which they make none of, and 14.2.1 charges the
   Type 1 / Type 2 tier lookups no ops: 0 of the 144,364 budget cuts on 14.2.1 landed in them. On those
   engines only the output cap (max_len) can stop the shaping inside EXPAND. RT6-A swept every max_len on
   expanding lines over the six versions and both styles: 4,374 shapings stopped inside EXPAND (their output
   still holds `ovf1`), all showing no result, 0 WRONG, 0 pending. The op budget reaches EXPAND and UNHIDE
   only on ≥ 15.2 (point 2; §6.5).
2. **≥ 15.2.** Nothing runs after the cut, so no SEAL after it; inside SEAL/REVEAL D51 applies.
3. **≤ 11.x.** EXPAND, UNHIDE and FETCH_tL make no nested call, so a spent budget cannot skip them:
   they always run in full. The budget only refuses nested calls, and refusal is monotone (once
   refused, every later call is refused), so an expression is sealed only if ZEROS, LOCAL and the
   earlier passes ran for it, as in main (D51's re-hide covers a SEAL cut).
4. **Unexpanded `ovf1` reaching ZEROS** (impossible by 1–3; kept as a second line): `ovf1` → `dead`,
   the cascade kills the result, LOCAL treats `ovf1` as undecided. The expression shows nothing.
5. **CoreText growth cap / HarfBuzz 2.x buffer cap.** Growth falls from 48× to ~13×; past a cap the
   later lookups are skipped or the buffer errors, which is D29 / D38's "no result".

So the tiers add states only before NORMALIZE, all empty or look-alike, and change nothing in the
sealing path. The D51 promise is unchanged: the correct result, nothing, or pending blocks possibly
followed by the true last digits.

## 4. Questions from the brief, answered

- **EXPAND with up to 4 operands:** one expansion per expression, triggered by whichever operand is
  first found long; all operands then share the long frame (§2.2).
- **NORMALIZE and carries across the tier boundary:** unchanged mechanism; one more rod family in
  its input classes (§2.4).
- **D51 pending blocks, SEAL/REVEAL:** untouched (§2.5).
- **WILD_t:** still 2 ID ranges, one class per t for both tiers (§2.6) MEASURED: WILD_1..4 = 2 ranges each (§6.2).
- **Abort in the middle of EXPAND on 15.2:** every expression shows only its typed text (EXPAND's
  outputs are empty and zero-width, and nothing after the cut runs) (§3). MEASURED: the 15.2.0 engine
  sweep cut inside EXPAND 155 times and inside UNHIDE 367 times, 0 WRONG (§6.5).

## 5. Prototype

Behind a build flag: `python3 glyphcalc/src/build_font.py --boundary loose --tier1-digits 20
--output-dir <dir>`. Without the flag the generator emits exactly main's program (checked by
comparing the feature file and GSUB bytes with a main build). Details and commands in §6.

## 6. Results

All MEASURED on this machine (macOS, 10 cores, shared: load average 8 to 25 during the runs, so the
timings are medians of interleaved runs, main and tiers alternating). Size, timing and ops were
measured today for both fonts. The main column of the correctness and abort tables is main's committed
report (`glyphcalc/tests/reports/`, D54, same machine); those suites were run today on the tiers font only. "main" is this branch built
without `--tier1-digits` (FEA identical and GSUB/GDEF/glyf/hmtx/cmap/post byte-identical to a build of
main); "tiers" is `--tier1-digits 20`. Raw reports: `research/artifacts/v3/tiers-v2/results/`.

Build commands:

    python3 glyphcalc/src/build_font.py --boundary loose --output-dir <dir>/default
    python3 glyphcalc/src/build_font.py --boundary loose --tier1-digits 20 --output-dir <dir>/tiers

### 6.1 Size (MEASURED, build statistics)

| | main | tiers | change |
|---|---|---|---|
| glyphs | 3,109 | 3,348 | +239 (estimate +240) |
| top-level lookups / all lookups | 26 / 135 | 32 / 141 | +6 |
| subtables | 639 | 741 | +102 |
| GSUB | 169,202 B | 187,578 B | +18,376 B (+10.9 %; estimate was +8 to +12 KB: too low) |
| WOFF2 | 35,468 B | 38,248 B | +2,780 B (+7.8 %) |
| worst sanitizer budget (6 HarfBuzz versions) | 8.12 % (2.6.4, main's D54 report) | 7.95 % (2.6.4) | the 2.x budget is 8 × table bytes, so it grows with the table |
| Strict | 3,109 glyphs, GSUB 169,642 B | 3,348 glyphs, GSUB 188,018 B | same deltas |

### 6.2 Correctness (MEASURED)

| suite | main (D54) | tiers |
|---|---|---|
| test_harfbuzz `--exhaustive` (uharfbuzz 15.0.0) | 290,447 / 290,447 | **290,447 / 290,447**, 0 aborts (3 min 42 s) |
| tier boundary suite (`test_tier_boundary.py`: operand lengths 1, W1−1, W1, W1+1, W1+2, 2·W1, W−1, W, W+1 for `+ - −`; 3/4-operand chains with the long operand in every position, with fractions and signs; packed lines; 2,000 random chains straddling W1) | (not run) | **2,930 / 2,930** |
| test_coretext (macOS CoreText) | 3,163 / 3,163; streams = HarfBuzz 3,154 / 3,154 | **3,163 / 3,163; 3,154 / 3,154** |
| test_hb_versions (2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0): 5,000 lines each | 5,000 / 5,000 each | **5,000 / 5,000 each, 6 / 6 PASS** |
| packed lines, HarfBuzz 2.6.4 | 170 / 172 (2 blank over the 2.x buffer cap, D38) | **172 / 172** (no blank line) |
| packed lines, 3.4.0 … 15.2.0 | 172 / 172 | 172 / 172 |
| test_invariants (`tests/test_invariants.py --tiers-dir DIR`: tier lookup list, types and flags, tier inventory; GDEF ligature class = main's set + `hd{t}*`, `hpt{t}`, `hpad{t}`) | 291 / 291 (3 styles) | **190 / 190** with `--skip-sanitizer` (Regular + Strict, TTF + WOFF2; first run through a wrapper: Regular 91 / 91 with the sanitizer check); WILD_1..4 still **2 ID ranges** (341..350 glyphs, main 190..); uharfbuzz sanitizer 4.55 % (main 4.00 %) |

### 6.3 Speed and growth (MEASURED, uharfbuzz 15.0.0 in process, median of 41 interleaved runs)

| line | main µs | tiers µs | speed-up | main glyphs/char | tiers glyphs/char |
|---|---|---|---|---|---|
| `1+1=` | 253.0 | 57.6 | 4.4× | 48.25× | 13.25× |
| `12+30=` | 294.2 | 68.1 | 4.3× | 32.50× | 9.17× |
| 20 + 20 digits | 1,463 | 280 | 5.2× (main's min 1,174: 4.2×) | 5.50× | 2.17× |
| 21 + 21 digits (long tier) | 1,229 | 484 | 2.5× | 5.30× | 5.30× |
| `123+456-789−1011=` (4 operands) | 464.8 | 118.2 | 3.9× | 13.18× | 4.94× |
| ` -12.5+3.25-0.75−1.125=` | 442.3 | 118.4 | 3.7× | 9.48× | 3.39× |
| 160 + 160 digits | 9,018 | 7,507 | 1.2× | 1.59× | 1.59× |
| `12+30=` × 50 in one line | 15,976 | 3,562 | 4.5× | 28.08× | 8.02× |
| `1+1=` × 50 in one line | 14,659 | 3,041 | 4.8× | 38.95× | 10.84× |

A second run (`results/measure_tiers_v2-run2.json`) under heavier load (load average ~22, every time 1.3× to
2.4× higher) gave the same picture: speed-up by median 3.6× to 4.8× for the short lines and chains, 2.7× for
21 + 21, 1.2× for 160 + 160 (by minimum 3.8× to 5.7×, 2.6×, 1.1×).

CoreText worst growth per operator (test_coretext): `+ - −` 48.25× → **13.25×**; `* ×` 21.25× and
`/ ÷` unchanged (not tiered).

### 6.4 HarfBuzz op budget (MEASURED with the rt4probe binaries, unlimited budget)

Ops the engine charges, and the share of its default budget max(FACTOR × length, MIN):

| line | 2.6.4 … 11.0.0 (nested calls only) | 14.2.1 main → tiers | 15.2.0 main → tiers |
|---|---|---|---|
| `1+1=` | 13 → 13 | 5,283 (8.1 %) → 1,103 (1.7 %) | 5,433 → 1,149 |
| `12+30=` | 20 → 20 | 5,676 (8.7 %) → 1,218 (1.9 %) | 5,838 → 1,270 |
| 4-operand chain | 52 → 52 | 11,282 (16.2 %) → 3,071 (4.4 %) | 11,475 → 3,168 |
| 160 + 160 digits | 1,126 → 1,126 | 35,025 (2.7 %) → 37,221 (2.8 %) | 48,729 → 50,720 |
| `1+1=` × 50 | 748 → 748 | 264,346 (25.9 %) → 55,346 (5.4 %) | 271,999 (1.7 %) → 57,997 (0.4 %) |

On ≤ 11.x the counter only charges nested calls, which the tiers do not add (EXPAND, UNHIDE and
FETCH_tL make none), so the budget there is unchanged; on 14.2.1 a line of short sums now uses about a
fifth of the budget it used.

### 6.5 Abort safety (MEASURED)

| sweep | main (D54 report) | tiers |
|---|---|---|
| test_abort_safety (uharfbuzz 15.0.0, a cut after every lookup; tier lines added: 99…9 (W1 nines)+1, 10^W1 − 1, 1 − 10^W1, a 4-operand chain with a long second operand, a long decimal, a signed long first operand, a mixed line) | 4,115 aborts: correct 146, no result 3,949, partial 20, pending 0, **WRONG 0** | 3,695 aborts: correct 150, no result 3,526, partial 19, pending 0, **WRONG 0**; every new lookup hit (FETCH_1L 169, FETCH_2L 77, FETCH_3L 34, FETCH_4L 32; EXPAND and UNHIDE are plain Type 2 / Type 1 lookups that charge no ops, so no abort lands inside them; a cut before them skips them on 12–15.1, and the Type 8 FETCH_tL that still run then find no long rod) |
| Cuts inside EXPAND / UNHIDE by engine (RT6-A A7, branch `rt6-tiers`, research/RT6-A-tiers.md) | n/a | Op budget: 0 on 2.6.4 to 11.0.0 and 0 of 144,364 cuts on 14.2.1; on 15.2.0 EXPAND 134 / 135, UNHIDE 285 / 290 (Regular / Strict). max_len: 4,374 stops inside EXPAND over 2.6.4 to 15.2.0, Regular and Strict, all no result, **WRONG 0**, pending 0 |
| test_abort_engines, HarfBuzz 15.2.0 (stops every lookup at the abort; per-op cuts, 24 samples per lookup; main's 43 lines + 7 tier lines) | 27,861 aborts: correct 1,158, no result 16,500, pending 10,203, **WRONG 0** | 29,386 aborts: correct 1,047, no result 17,977, partial 150, pending 10,212, **WRONG 0**; cuts inside EXPAND 155, UNHIDE 367, FETCH_1L..4L 684 / 714 / 468 / 604 |
| test_abort_engines, HarfBuzz 2.6.4 (refuses nested calls once the budget is spent) and 14.2.1 (skips forward lookups, finishes Type 8) | 2.6.4: 4,310 aborts, WRONG 0; 14.2.1: 22,917 aborts, WRONG 0 | 2.6.4: 5,158 aborts (correct 120, no result 4,728, partial 310), **WRONG 0**; 14.2.1: 24,727 aborts (correct 3,298, no result 19,584, partial 1,845), **WRONG 0**, pending 0 on both; cuts inside FETCH_1L..4L on 14.2.1: 616 / 658 / 329 / 318 |

### 6.6 Verdict

**ADOPT WITH CHANGES.** It pays off with chains, not only for A + B:

- Short sums and chains are **3.7× to 4.8× faster** in uharfbuzz (`1+1=` 253 → 58 µs, a 4-operand chain
  465 → 118 µs, 50 sums in a line 16.0 → 3.6 ms) and cost **~4.7× fewer ops** on HarfBuzz 14.2.1 / 15.2.0
  (50 × `1+1=` used 25.9 % of the 14.2.1 budget, now 5.4 %). MEASURED.
- Worst + / − growth **48.25× → 13.25×** on HarfBuzz and CoreText, and the two HarfBuzz 2.6.4 packed lines
  that main blanks over the 2.x buffer cap now show their results (172 / 172). MEASURED.
- Long operands are not slower: 21-digit operands are 2.5× faster than main, 160 + 160 digits 1.2× faster
  in time, with +4 % ops on 14.2.1 / 15.2.0 (EXPAND + UNHIDE + the second FETCH family). MEASURED.
- Cost: +239 glyphs, +6 top-level lookups, GSUB +18.4 KB (+10.9 %), WOFF2 +2.8 KB (+7.8 %). MEASURED.
- Correctness and fail-closed hold on everything run: exhaustive 290,447 / 290,447, CoreText, six HarfBuzz
  versions, the tier boundary suite, the forced-abort sweep and the engine sweeps on 2.6.4, 14.2.1 and 15.2.0 (0 WRONG). MEASURED.

Changes needed before it can ship as the default (none of them done on this branch):

1. Decision-log entry (draft D56 in §7) and `docs/invariants.md` invariant update: the GDEF ligature class grows by
   the short tier's hidden operands (`hd{t}*`, `hpt{t}`, `hpad{t}`), and the top-level lookup list gains
   EXPAND, UNHIDE, FETCH_1L..4L. Done on this branch: `tests/test_invariants.py --tiers-dir DIR` holds a
   tiered build to both (the default fonts are checked exactly as before).
2. Make the tier the default (W1 = 20, or tuned),
   then remove the flag, and keep the tier lines added to test_abort_safety / test_abort_engines.
3. The full `tests/run_all.sh` (not run here, by instruction), including Strict and LCD exhaustive, browsers
   (DirectWrite / Chrome / Firefox / Safari are untested here), the engine sweep on 3.4.0, 8.0.0, 11.0.0 and on Strict, and
   the docs, explainer and release figures (growth, sizes, timings).
4. Optional, separate: the fraction padding (F + 1 = 9 glyphs per operand) is now the bigger part of a
   short sum's growth (18 of 53 glyphs in `1+1=`); tiering it is not attempted here.

### 6.7 After merging main v2.1 (D55, b2920fe) into `v3-tiers` (MEASURED, cheap checks only)

- The tiered lookup lists are now derived from main's (`constants.TIERED_TOP_LEVEL_LOOKUPS`,
  `TIERED_FORWARD_LOOKUPS`), so D55's ss02 pair REMFORM_JOIN / REMFORM_SPLIT sits between ZEROS and SEAL
  in both builds (34 top-level lookups with tiers, 28 without). They are display lookups, so, as in main,
  they are not in the forward list.
- Default build with `SOURCE_DATE_EPOCH=1798000000`: all six fonts (Regular, Strict, LCD; TTF and WOFF2)
  are md5-identical to main's committed v2.1 fonts.
- Sizes: main 3,166 glyphs, GSUB 170,848 B, WOFF2 36,240 B; tiers 3,405 glyphs, GSUB 189,224 B, WOFF2
  38,904 B. The deltas are unchanged: +239 glyphs, +6 lookups, +102 subtables, GSUB +18,376 B.
- test_invariants `--skip-sanitizer`: default 318 / 318, the same names, statuses and detail text as main's
  committed report; tiers (Regular + Strict) 210 / 210.
- test_canary: default (Regular, Strict, LCD) and `--tiers-dir` (Regular, Strict) OK on every path: uharfbuzz
  TTF / WOFF2, the hb-shape CLI, OTS, the outline decoder, pyftsubset, hb-subset and CoreText.
- Spot check, default and tiers, uharfbuzz and CoreText: `22/7=`, `17/5=` (and `3r2` with ss02),
  ` -3+5=`, 21 + 21 digits, a 4-operand chain, a signed decimal chain, `99999999999999999999+1=`, `1+1=`,
  and an ss02 line `22/7= 17/5= -3+5=`. 0 mismatches.
- Tier boundary suite on the merged tiers build: 2,930 / 2,930.

### 6.8 Full suite on the tiers build (MEASURED, 2026-12-24, after merging v2.1)

`SOURCE_DATE_EPOCH=1798000000 sh tests/run_all.sh --tiers-dir DIR --no-safari` runs sequentially (this branch
adds `--tiers-dir`; see the script's header). It builds GlyphCalcTiers-Regular, -Strict and -LCD (W1 = 20) into
DIR and runs every step of run_all.sh on them:
- `GLYPHCALC_TIERS_DIR` makes `constants.font_paths` name the tiered builds;
- the browser servers serve them at the shipped fonts' URLs;
- reports go to `research/artifacts/v3/tiers-v2/results/run_all-tiers/`.

The first attempt stopped at the browser step: Firefox gave "no report received", the known flake. The
step's single re-run passed. The remaining steps then ran with the same commands and the same stop-at-first-failure
rule (`run_all_rest.sh`). Wall time was 57 min 31 s (00:26:21 to 01:23:52), including 2 min 15 s between the failed
browser step and its re-run. The machine was shared with two other test runs (load average up to 50).

The main v2.1 column is main's committed reports (`glyphcalc/tests/reports/`, b2920fe).

| step | time | tiers | main v2.1 |
|---|---|---|---|
| build (3 styles) + OTS × 3 | 8 s | 3,405 glyphs each; OTS OK × 3 | 3,166 glyphs; OTS OK |
| structural invariants | 4 s | 318 / 318 (Regular, Strict, LCD; LCD == Regular) | 318 / 318 |
| canary (8 paths) | 31 s | OK (Regular, Strict, LCD) | OK |
| HarfBuzz exhaustive Regular / Strict | 140 s / 143 s | 471,909 / 471,909 and 471,954 / 471,954, 0 aborts | same counts |
| CoreText Regular / Strict | 18 s / 15 s | 3,163 / 3,163 each, streams = HarfBuzz 3,154 / 3,154; worst growth 21.25× / 17.2× (now ×; + and − 13.25× / 10.8×, i.e. `1+1=` makes 53 glyphs, not 193) | 3,163 / 3,163; worst 48.25× / 38.8× (+ and −) |
| forced-abort Regular / Strict | 191 s / 209 s | fail-closed: 4,715 / 4,644 aborts, WRONG 0, pending 0 | fail-closed: 5,191 / 5,159, WRONG 0 |
| forced-abort v1 control | 68 s | unsafe, as required (1,096 WRONG of 26,444) | identical |
| outline decoder (full, pyftsubset, hb-subset, distinctness) | 204 s | 0 failures | 0 failures |
| coverage Regular and Strict (tier-aware model) | 378 s | reachable 17,735 / 17,735 each (defined 22,480, proven unreachable 4,745), 0 wrong lines | 13,663 / 13,663 (16,776, 3,113) |
| sanitizer budget Regular / Strict | 303 s / 407 s | 4.55 % / 4.76 % (22 / 21 full walks fit) | 4.0 % / 4.0 % (25) |
| browsers (Chrome, Firefox, WebKit; no Safari) | 52 s + 28 s re-run | Chrome 100 / 100, Firefox 98 / 98, WebKit 89 / 89 (same known engine limitations as main); demo screenshots | same, plus Safari 89 / 89 |
| PDF text layer (Chrome, WebKit, Firefox) | 16 s | 27 + 18 lines per engine, 0 failures | 0 failures |
| Chrome live typing + GLUE-less control | 68 s | 0 genuine failures; the control fails 32 cases (detects the bug) | identical |
| HarfBuzz version matrix (6 versions × 2 styles) | 445 s | PASS; packed 172 / 172 on every version, 2.6.4 included; worst sanitizer 7.90 % (2.6.4) | PASS; 2.6.4 packed 170 / 172 (2 blank over the 2.x cap); 8.06 % |
| abort engines (6 versions × 2 styles × plain / ss02) | 500 s | 199,329 aborts, WRONG 0 (pending blocks only on 15.2.0) | 185,723 aborts, WRONG 0 |
| abort engines pre-D50 control | 88 s | WRONG 6,198 on ≥ 15.2, as required | identical |

LCD is covered by the build, OTS, invariants (check 8: GSUB, GDEF and cmap byte-identical to Regular), the
canary and the demo page in the browsers. The other steps cover Regular and Strict only, as on main.

What changed in the harness for this run (default behaviour unchanged; checked with default invariants
318 / 318, and main's coverage claims and witness lines byte-identical to origin/main):
- `run_all.sh --tiers-dir`;
- `GLYPHCALC_TIERS_DIR` and `GLYPHCALC_REPORTS_DIR` in constants;
- `GLYPHCALC_SCRATCH_DIR` and `GLYPHCALC_BROWSER_PORT` (for this run only; on v3-rc they gave way to main's
  fast-tests isolation, per-process scratch and a free port);
- `testlib.served_font_path`;
- test_invariants and test_coverage use the build's own lookup list;
- coverage_chain / coverage_unreachable model the tiers:
  - the short FETCH targets;
  - FETCH_1L..4L on the long family, with the hides after UNHIDE;
  - NORMALIZE's long family;
  - `ovf1 -> dead` in ZEROS, abort-only;
  - long-tier witnesses at integer column W1 + 2.

## 7. Draft decision-log entry (D56)

For the orchestrator to copy into DECISION-LOG.md; not entered there from this branch.

**D56: tiered + / − rods on the v2 chain engine (v3 item 2.7).** Status: **PROPOSED**, prototype on
`v3-tiers` behind `build_font.py --tier1-digits 20`; not the default.

- **Before.** Every + / − expression (up to M = 4 operands, F = 8 fraction digits, signed first operand)
  gets the full frame of R = W + F + 1 = 169 rods, and FETCH_1..4 read at distance R + t + 2 = 171..174
  from each rod. `1+1=` grows to 48.25 glyphs per character; a line of 50 short sums costs 25.9 % of the
  HarfBuzz 14.2.1 op budget; on HarfBuzz 2.6.4 two packed lines of the test family blank over the 2.x
  buffer cap (D38).
- **After.** PAD writes a short frame of R1 = W1 + F + 1 = 29 rods; the short FETCH_1..4 read at
  distance 31..34. Only when a top short rod reads a digit (`ovf1`, an operand with more than W1 integer
  digits) does EXPAND (Type 2) insert the remaining R − R1 = 140 slots for that expression; UNHIDE (Type 1)
  restores its operands, and FETCH_1L..4L (Type 8, IgnoreLigatures; main's geometry on the long rod family)
  read the long columns, re-hiding each operand as main's `dH*`, `ptH`, `padH`. NORMALIZE handles both rod
  families, so carries cross the tier boundary unchanged. `ovf1` is in OVERFLOW_ANY (ZEROS → `dead`) and
  is undecided for LOCAL. SEAL, REVEAL and the D51 pending blocks are untouched.
- **Invariant change 1: top-level lookup list.** Gains EXPAND, UNHIDE, FETCH_1L..FETCH_4L, between FETCH_4
  and NORMALIZE (constants.TIERED_TOP_LEVEL_LOOKUPS; 26 → 32). Reason: the long reads need operand t
  visible and operands < t hidden (main's geometry), but after the short tier every operand is hidden, and
  an IgnoreLigatures lookup cannot match a ligature input, so restoring the operands has to be its own
  Type 1 pass (UNHIDE) before the Type 8 long reads; the expansion must be a separate Type 2 pass because
  only a multiple substitution can insert the 140 slots. EXPAND and UNHIDE are forward and make no nested
  call; SEAL is still the last forward pass, so the D33 / D51 ordering guarantees are unchanged.
- **Invariant change 2: GDEF ligature class.** Adds the short tier's per-operand hidden operands
  `hd{t}{P|N}_{v}`, `hpt{t}`, `hpad{t}` (t = 1..4; 88 glyphs) to dH*, ptH, padH, bq and bx*. Reason: the
  short FETCH_{t+1} must skip operands ≤ t (IgnoreLigatures, as in main), and UNHIDE must know which
  operand and sign each hidden glyph came from to restore it; main's shared `dH*` carry neither. Marks were
  rejected (HarfBuzz and CoreText zero their advance, and the hidden glyphs are what the operand shows).
  They draw exactly like the confirmed operand glyphs, so a cut between FETCH and UNHIDE shows the typed text.
- **Evidence (MEASURED, §6).** Exhaustive test_harfbuzz 290,447 / 290,447; tier boundary suite
  2,930 / 2,930; CoreText 3,163 / 3,163 with streams identical to HarfBuzz; test_hb_versions 6 / 6 versions,
  packed 172 / 172 on every version (2.6.4 included); test_invariants `--tiers-dir` 190 / 190, WILD_1..4
  still 2 glyph-ID ranges; forced-abort sweep 3,695 aborts and engine sweeps 2.6.4 / 14.2.1 / 15.2.0
  (5,158 / 24,727 / 29,386 aborts, 155 of them inside EXPAND on 15.2.0): 0 WRONG. Independent red team
  RT6-A (branch `rt6-tiers`, research/RT6-A-tiers.md): 315,863 per-op budget cuts on Regular and Strict over
  the six engines, 0 WRONG, no misread caused by the tiers, tiers = main on every engine. The op budget can
  cut inside EXPAND / UNHIDE only on ≥ 15.2 (0 of 144,364 cuts on 14.2.1 landed there). On 2.6.4 to 14.2.1
  only max_len can stop there: 4,374 such stops, all no result, 0 WRONG (A7). Full suite on the tiers build (§6.8):
  ALL GREEN; every step matches or beats main v2.1, coverage 100 % of the reachable mappings with the tier-aware
  model, version-matrix packed lines 172 / 172 on 2.6.4 (main 170 / 172), engine sweep 199,329 aborts, 0 WRONG. Speed (uharfbuzz,
  interleaved medians): `1+1=` 253 → 58 µs, 4-operand chain 465 → 118 µs, 50 sums per line 16.0 → 3.6 ms,
  160 + 160 9.0 → 7.5 ms; + / − growth 48.25× → 13.25× (HarfBuzz and CoreText); ops on 14.2.1 / 15.2.0
  ~4.7× fewer for short sums, +4 % for 160 + 160, unchanged on ≤ 11.x.
- **Cost (MEASURED).** +239 glyphs (3,109 → 3,348), +6 top-level lookups, +102 subtables, GSUB +18.4 KB
  (+10.9 %), WOFF2 +2.8 KB (+7.8 %); worst sanitizer budget 8.12 % → 7.95 % (2.6.4; the 2.x budget scales
  with table size), uharfbuzz sanitizer 4.00 % → 4.55 %. One more state family to keep in the abort
  argument (§3).
- **Status (2026-12-24):** W1 = 20 is the default engine of all three fonts on `v3-rc` (Version 3.000; the flag
  stays for variant builds, `--tier1-digits 0` is v2's single frame); real Safari is still to be run by the
  orchestrator. The earlier to-do list follows for the record: make W1 = 20 the default, drop the flag, and fold
  the tier expectations of test_invariants into the default invariants and `docs/invariants.md`; update docs,
  explainer and release figures.
