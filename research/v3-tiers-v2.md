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
| glyphs | 3,109 | +240: long family 146 + `vL nrXL topL topLX ovf1` + 88 per-operand hidden − 0 (the 12 shared ones stay) |
| top-level lookups | 26 | 32 (+EXPAND, UNHIDE, FETCH_1L..4L) |
| GSUB | 169,202 B | about +8 to +12 KB: the long FETCH rules have main's backtrack length; the short FETCH adds 4 × ~25 rules × 32 slots |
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
- **WILD_t:** still 2 ID ranges, one class per t for both tiers (§2.6).
- **Abort in the middle of EXPAND on 15.2:** every expression shows only its typed text (EXPAND's
  outputs are empty and zero-width, and nothing after the cut runs) (§3).

## 5. Prototype

Behind a build flag: `python3 glyphcalc/src/build_font.py --boundary loose --tier1-digits 20
--output-dir <dir>`. Without the flag the generator emits exactly main's program (checked by
comparing the feature file and GSUB bytes with a main build). Details and commands in §6.

## 6. Results

(Filled in by step 2.)
