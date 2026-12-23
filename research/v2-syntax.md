# v2 syntax: decimals, a negative first operand, left-to-right chains

Status: research and prototype (HANDOFF §3 item 4).

> **Superseded in part by the shipped integration (D52/D53).**
> - The marks trl/byd/blk and IgnoreMarks in §3.5 became the GDEF ligature `bq` and other lookup flags in the font.
> - §7 row 53 no longer holds: Strict now shows nothing for `1+1=-3+5=` (D50 A8).
> - D52/D53 and `glyphcalc/src/gsub_program.py` are authoritative. Branch `worktree-agent-aae9ec5e4fef22de9`, based on 4ebbed3 (D36/D37).
Prototype: `research/artifacts/v2-syntax/` (new files only; `glyphcalc/src` is imported, not edited).

## 0. Summary

One new engine replaces the D36 `+ −` front end: a **signed multi-operand decimal accumulator**. It
handles `1.5+2.25=`, `-3+5=`, `-3-5=`, `1+2+3=` and `12-4+7=` with the same rods and passes. `×` and `÷`
do not change.

- **Correctness:** 0 failures in both boundary modes. Each run checks 63 hand-written misread cases, 110
  RT1/split cases, 3,000 random valid lines and 30,000 adversarial strings against a new Python oracle.
  That is about 33,000 lines per mode and preset, over five presets. HarfBuzz had 0 aborts.
- **CoreText:** 1,681 lines per mode, all equal to the oracle. Glyph sequences match HarfBuzz on every
  line except the one combining-mark line, which `test_coretext` does not compare either.
- **Fail-closed (D33/D37):** 11,438 forced-abort shapings across 19 lines per mode. None was WRONG, and
  every outcome was CORRECT, NO RESULT or PARTIAL.
- **Constraints:**
  - Growth: 48.3× worst case (`1+1=`, 64× target).
  - Sanitizer (measured with RT2's instrumented builds): 12.6% on HarfBuzz 2.6.4 and 4.9% on 8.0–15.2
    (limit 25%).
  - HarfBuzz 2.6.4 ops: about 16 nested calls per packed `1+1=` expression, against 350 for the
    shipped font and a 320 budget.
  - HarfBuzz 12–15.1 ops: about 5,600 per expression, which is 27% of the budget (shipped: 12.5%).
- **New fixes:** the guards close all 7 misreads the shipped Regular shows on the suite, such as
  `3-5=-2`, which shows `3-5=-2-2` today.
- **Recommendation:** ship decimals, a negative first operand and `+ −` chains in v2, with M = 4 and
  F = 8. Defer `× ÷` with decimals or signs, operator precedence and mixed chains to v3 (section 8).

## 1. Grammar

```
additive  = [sign] number (addop number){1..M-1} "="          M = 4 operands
number    = digit{1..WI} ( "." digit{1..F} )?                F = 8, WI = R - (F+1) = 160
addop     = "+" | "-" | "−"(U+2212)
sign      = "-" | "−"                                        (no unary "+")
multiplic = digit{1..N} ("*"|"×"|"/"|"÷") digit "="          v1 unchanged
```

These are the decisions on the cases the brief asks about. Section 7 has 63 cases with the expected
output.

| Input class | Decision | Reason |
|---|---|---|
| `1.=`, `1.+2=`, `.5+1=` | no result | a point needs a digit on both sides |
| `1.2.3+1=`, `1+2.3.4=`, `192.168.1.1+1=` | no result | a second point is a bad left neighbour (v1 rule), or there is no operator next to the operand |
| fraction longer than F (`1.123456789+1=`) | no result | the point is not tagged, so the operand looks like `123456789` with a point on its left (bad predecessor) |
| `1,5+2=`, `1,000.5+1=`, `1 000.5+1=` | no result | a comma is never a decimal separator. A comma or a space before the first operand is a bad left boundary (v1 digit-spaces rule) |
| `-3+5=`, `-3-5=`, `−3−5=` | computed | the sign belongs to the leftmost operand only |
| `x-3+5=`, `5 -3+5=`, `--3+5=`, `+3+5=` | no result | the sign itself must pass the v1 left-boundary rule. `+` is never a sign |
| `5--3=`, `5+-3=` | no result | a negative operand right of an operator is not accepted |
| `-3=` | no result | a single signed number is not an expression |
| `-3×4=`, `1.5×3=`, `2+3*4=`, `2*3+1=` | no result | no signs, decimals or mixing with `× ÷` in v2 |
| `1+2+3+4=` | computed | left to right, at most M = 4 operands |
| `1+2+3+4+5=` | no result | M+1 operands: the leftmost tagged operand has an operator on its left |
| `12-4+7=`, `1-2+3-4=` | computed | ASCII hyphens are not adjacent |
| `2024-12-23=`, `555-123-4567=`, `10-2-3=` | no result | **hyphen guard**: two consecutive ASCII `-` operators. `10−2−3=` (U+2212) computes |
| `3-5=-2`, `2+2=-4`, `2+2=.5` | no result | **sign/point guard**: `=` followed by `[sign][point]digit` |
| `2+2= -5`, `2+2= -3=` | no result | `= spaces [sign][point]digit` keeps the guard |
| `2+2= -3+5=`, `2+2= 1.5+1=` | both computed | the guard is released when the signed or decimal number starts an expression the font tags (D36 policy) |

Result format: the exact decimal sum, with scale equal to the longest fraction among the operands (the
`bc`/Python `Decimal` rule). Examples: `1.50+2.5=4.00`, `0.1+0.2=0.3`, `19.99+0.01=20.00`. Exactly one
zero stays before the point (`1.5−2=-0.5`), and there is never a `-0` (`0.5-0.5=0.0`, `-0+0=0`). The sum
of up to 4 operands of 160 integer digits is exact (`99…9.99999999 × 4`).

## 2. Oracle changes (diff-ready spec)

The new oracle is `research/artifacts/v2-syntax/oracle_v2.py`, class `OracleV2(testlib.Oracle)`. With no
features switched on it matches `testlib.Oracle` exactly. That was checked on all RT1 cases in both
modes and on 120,000 random lines. To integrate, move it into `glyphcalc/tests/testlib.py` as follows.

1. **Constructor:** new arguments `integer_digits` (WI), `fraction_digits` (F), `chain_operands` (M)
   and a `features` set. Each feature can be switched off on its own: `decimals`, `negative_first`,
   `chains`, `hyphen_guard`, `sign_guard`.
2. **`expressions(text)`:** replace the `CANDIDATE_PATTERN` scan with a scan over every `=`.
   - If `multiplicative_at(text, i)` matches (`digits op digit =` with `× * ÷ /`), apply the v1 checks
     unchanged.
   - Otherwise call `parse_additive(text, i)`. It reads the chain **right to left** and is maximal: an
     addop with an ASCII digit right before it is always an operator. It parses each number as
     `digits [. digits]`, accepting a point only between two digits. A sign directly left of the
     leftmost number is consumed when `negative_first` is on.
   - The chain must pass `chain_is_valid`: the operand count is at most M, each integer part has
     1..WI digits, each fraction has at most F digits, and the hyphen guard holds.
   - `left_boundary_ok` runs at the chain start (the sign, or else the first digit) and
     `right_guard_ok` at the end.
3. **`number_follows(text, i)` (new):** a digit, or with `sign_guard` on, `[sign][point]digit`.
   `right_guard_ok` uses it both directly after `=` and after 1..K space-like characters.
4. **`starts_expression(text, i)`:** the number after `= spaces` releases the guard when it is the
   leftmost element of a chain that is **taggable** and whose own `=` is not guarded, or of a v1
   multiplicative expression that fits.
   - Taggable means operand count ≤ M and every fraction ≤ F, which is what TAG can see.
   - Integer width and the hyphen guard are CONFIRM-level checks, so they do not keep the guard
     (`2+2= 1-…160 digits…=` releases it, as in D36).
5. **`chain_result(chain)` (new):** `Decimal` arithmetic at 1,000-digit precision, quantized to the
   longest fraction, with `-0` folded to `0`.
6. **`make_oracle(...)`:** a convenience factory, used by the tests and by `starts_expression`.

## 3. GSUB mechanism

Top-level pipeline at M = 4, F > 0 (19 lookups; the shipped font has 14):

```
GLUE  TAG  CONFIRM  PAD_OPERANDS  PAD  COPY_A  FETCH_1  FETCH_2  FETCH_3  FETCH_4
NORMALIZE  LOCAL  RIPPLE  REMAINDER  ZEROS  SEAL  REVEAL  CLOSURE
```

The frame is created by PAD after a confirmed `=`:
`eqC sgnSlot stopC slotC×R` (R = 169, the same number of rods as v1).

### 3.1 TAG (Type 8, right to left)

TAG tags each operand of a chain **by its index t counted from the right** (t = 1 is the last operand):

- `xT{t}_{v}`: a digit right of the point, or of an integer operand.
- `xI{t}_{v}`: a digit left of a tagged point.
- `ptT{t}`: a point, tagged only when 1..F `xT{t}` digits follow it up to `=` or operator t−1
  (F × M rules).
- `oT{t}_{raw}`: an addop with a raw digit on its left and an operand-t tag on its right. The digits
  on its left become operand t+1.
- `sgT_{raw}`: a `-` or `−` left of an operand with t ≥ 2. The operator rules come first, so a hyphen
  with a digit on its left is an operator, never a sign.

There is no operator tag for t = M. Operand M+1 therefore stays raw, and CONFIRM later finds operand M
with a raw operator on its left and reverts the whole chain. TAG also holds the guards: `=` followed by
a digit-like glyph, `[sign|point]` followed by digit-like, `sign point digit-like`, and the same three
after 1..K spaces with raw signs and points. A tagged sign or operand on the right releases the guard,
the same mechanism as D36.

### 3.2 CONFIRM (Type 6, left to right)

1. **Continuations** come first. A tag whose left neighbour is already confirmed is not the leftmost
   element. It becomes `cd{t}{s}_{v}`, where s is the **term sign** of the digit:
   - P: plus or first operand;
   - H: after an ASCII hyphen;
   - N: after `−` or after a leading sign.

   A confirmed operator gives the operand on its right its sign, and a confirmed sign gives sign N.
2. **Operators:** `cd{t+1}H oT{t}_hyphen → hyphen` is the hyphen guard. Otherwise `cd{t+1}* oT{t} → oV{t}`.
3. **`=`:** `cd1* eqT → eqC`.
4. **Leftmost element** (`FIRSTABLE`: the signs and the digits of operands t ≥ 2): a bad predecessor or
   "digit then spaces" reverts it. Otherwise it is confirmed (loose), or confirmed only after a space or
   `=` (strict).
5. Every other leftover tag reverts. Since each element needs a confirmed left neighbour, one revert
   cascades through the rest of the chain. Index-1 digits can never be first, so a confirmed chain
   always has at least 2 operands.

### 3.3 Decimals: PAD_OPERANDS, then constant-distance reads

The rods must read operand t at the **same distance** for every column, so every operand is padded to
exactly F fraction glyphs. The operator (or `=`) right of operand t looks back at most F+1 glyphs (a
Type 6 rule plus a nested Type 2):

- a confirmed point and j digits: insert F−j `pad{t}` glyphs (or none when j = F);
- an integer: insert `vpt{t}` and F pads.

This is O(operands) nested calls. Every operand then ends with its point in column F+1, and its
integer digits sit above column F+1.

### 3.4 Chains: FETCH_t (Type 8, IgnoreLigatures), one pass per operand index

- In pass t, rod k reads glyph k of operand t, counted from the operand's right end, at the constant
  distance **R+t+2**. Between them lie:
  - k−1 glyphs of operand t;
  - t visible glyphs (operators t−1..1 and `=`; operands 1..t−1 were hidden by earlier passes);
  - the sign slot;
  - the stop rod;
  - R−k rods.
- The backtrack is R+t+1 wildcards. The wildcard class is frame + operators < t + operand-t glyphs,
  which fills two contiguous glyph-ID ranges.
- Rod states are `rv{a}_{L|X}`, with an accumulator a ∈ [−9M, 9M]. L means live in this pass and X
  means exhausted.
- **Rule order:**
  1. exhaustion: the right neighbour is exhausted, so this rod is too (span 2, no long walk);
  2. pad: the rod stays live, value unchanged;
  3. point: the rod becomes the point rod;
  4. 19 signed-digit rules, d = s·v;
  5. the stop rod reading a digit becomes overflow (the integer part was too long);
  6. fallback: exhausted.
- The pass ends by turning operand t into **GDEF ligatures** (`dH{v}`, `ptH`, `padH`). They still
  render as the typed digits but are invisible to the later IgnoreLigatures passes. This keeps
  distances constant without any glyph deletion.

### 3.5 NORMALIZE, sign, borrow, display

- **NORMALIZE (Type 8, right to left)** turns each column sum x plus carry into a signed digit with
  truncated division: `e = x − 10·trunc(x/10)`, `|carry| ≤ M−1`, giving `ne{e}_{c}`. The point column
  passes its carry through (`ptc{c}`).
  - Rods no operand reached become **GDEF marks**:
    - `trl`: trailing, when only pads were there (`1.5+1=` uses 1 of 8 fraction columns);
    - `byd`: beyond, left of the highest digit;
    - except that a final carry creates a digit (`ne{c}_0`).
  - Marks are zero-width and empty, and every later forward pass uses **IgnoreMarks**. LOCAL, ZEROS
    and SEAL therefore fire once per *real* digit instead of once per rod. This is what brings the
    2.6.4 ops from 350 down to about 16 per expression (section 5).
- **LOCAL (Type 6, IgnoreMarks):** v1 subtraction logic. The sign of the result is the sign of the
  first non-zero signed digit from the left. The point takes state U/P/M.
- **RIPPLE (Type 8, IgnoreMarks):** v1 magnitude-with-borrow. The point passes the borrow and learns
  the sign from its right neighbour while it is still undecided.
- **ZEROS (Type 6, IgnoreMarks):**
  - an overflow rod kills the frame (`dead` cascade);
  - the sign slot becomes `−` or a blank mark;
  - leading zeros become blank marks, except the one before the point;
  - finals are normalized to the shared hidden result glyphs plus `hPoint`.
- **SEAL / REVEAL / CLOSURE:** v1/D36, with IgnoreMarks and the point added (`hsPoint`, `resPoint`).

### 3.6 Negative first operand

This needs no extra machinery. A leading sign only sets the term sign of operand M' (the leftmost) to N.
Rods accumulate signed sums, and LOCAL/RIPPLE already handle a negative total (v1 subtraction). The cost
is 2 TAG rules, a few CONFIRM rules and the `sgT/sgV` glyphs.

### 3.7 Fail-closed

Fail-closed is unchanged: SEAL is the last forward lookup and REVEAL the only reveal. Nothing visible is
written before SEAL, because operands stay typed digits, pads and frame glyphs are zero-width, and the
sign slot stays blank until SEAL. Section 4 gives the measurements.

## 4. Prototype results

Presets (R = 169, so WI = 160 when F = 8):

- `full`: F = 8, M = 4, every feature.
- `pairs_dec`: F = 8, M = 2.
- `chains_int`: F = 0, M = 4, signs.
- `v1equiv`: F = 0, M = 2, no new features. It checks that the engine reproduces v1 exactly.

### Correctness

Each cell below covers 63 misread cases + 110 RT1/split lines + 3,000 random valid lines + 30,000
adversarial lines:

| Preset / mode | Failures | Aborts |
|---|---|---|
| full loose / strict | 0 / 0 (plus 63/63 hand-written expectations) | 0 / 0 |
| pairs_dec loose | 0 | 0 |
| chains_int loose / strict | 0 / 0 | 0 / 0 |
| v1equiv loose | 0 | 0 |

On the shipped Regular and Strict, the same runner and the same oracle with all features off give 0
failures. This validates the harness.

### Forced abort (`verify_v2syntax.py`, D33 burner font, per-expression classification)

19 lines per mode with 300 burner counts each:

| Mode | Correct | No result | Partial | WRONG | Verdict |
|---|---|---|---|---|---|
| loose | 347 | 5,360 | 12 | 0 | fail-closed |
| strict | 345 | 5,363 | 11 | 0 | fail-closed |

### Costs

| | Shipped Regular | full | pairs_dec | chains_int | v1equiv |
|---|---|---|---|---|---|
| Glyphs | 1,524 | 2,093 | 1,817 | 2,006 | 1,762 |
| Lookups (all / top-level) | 101 / 14 | 136 / 19 | 118 / 16 | 103 / 17 | 101 / 15 |
| GSUB bytes | 54,120 | 94,940 | 61,946 | 84,316 | 55,752 |
| WOFF2 bytes | 15,296 | 20,852 | 18,196 | 18,336 | 16,384 |
| Max growth, HarfBuzz (`1+1=`) | 43.5× | 48.25× | 48.25× | 43.75× | 43.75× |
| Max growth, CoreText | 43.5× | 48.25× | – | – | – |
| Sanitizer, HarfBuzz 2.6.4 (8× budget) | 11.6% | 12.6% | 10.9% | 12.6% | – |
| Sanitizer, HarfBuzz 3.4.0 | 4.9% | 6.9% | 6.1% | 6.9% | – |
| Sanitizer, HarfBuzz 8.0–15.2 | 3.0% | 4.9% | 4.3% | 5.0% | – |
| 2.6.4-style nested calls, `12+30=` | 352 | 21 | 21 | 19 | 19 |
| 2.6.4-style nested calls, packed `1+1= ` | 350 / expr (budget 320) | 16 | 16 | 14 | 14 |
| HarfBuzz 15 ops / expr, packed `1+1= ` | 2,563 (12.5%) | 5,595 (27.3%) | – | 2,412 (11.8%) | – |
| HarfBuzz 15 ops / expr, packed `1+2+3+4= ` | – | 9,621 (26.1%) | – | 2,793 (7.6%) | – |
| HarfBuzz time, `12+30=` | 97 µs | 266 µs | 192 µs | 218 µs | 152 µs |
| HarfBuzz time, 160+160 digits | 2.7 ms | 7.4 ms | 7.7 ms | 7.1 ms | 7.5 ms |
| HarfBuzz time, 4 × widest decimals | 4.2 ms | 19.7 ms | 9.7 ms | 18.6 ms | 9.0 ms |

How each row was measured:

- **Sanitizer:** RT2's instrumented builds (`redteam-robustness/hb/patch.py`) on all six versions,
  report in `reports/sanitizer-instrumented-hb.txt`.
- **2.6.4-style nested calls:** buffer diffs per Type 6 lookup. Type 8 is free on 2.6.4.
- **HarfBuzz 15 ops:** burner calibration (`measure_ops_hb15.py`), which includes the span charges of
  Type 8 matches.
- **Times:** uharfbuzz 0.57 / HarfBuzz 15.0.0, median of 15 runs.

What the numbers say:

- **2.6.4 budget.** Per expression, the cost is now proportional to the digits typed, not to W,
  because the mark rods are skipped. Packed runs of short sums, which exceed the 2.6.4 budget with
  today's font, have about 20× headroom.
- **HarfBuzz 12–15.1.** The remaining W-scaled cost is the span charge of FETCH reads: each pad, point
  or digit read is one match of span ≈ R. Decimals read F+1 extra columns per operand, so the cost per
  expression is about 2.2× the shipped font (27% of the budget at worst). Above that, the abort test
  shows it is fail-closed.
- **Shaping time** is 2–5× the shipped font. This is an inference not measured per lookup: each
  *failed* FETCH rule walks the R+t+1 wildcard window before reaching the deciding glyph. Moving the
  pad and point rules ahead of the 19 digit rules halved the decimal case (649 → 266 µs). The worst
  line tested (4 × 169-digit decimals) takes 20–24 ms.

## 5. Why the costs scale the way they do

- **Growth.** `1+1=` grows 4 → 193 glyphs:
  - 2 operands × (F+1) = 18 padding glyphs;
  - 2 new frame glyphs (sign slot, stop; `eqC` replaces the typed `=`);
  - R = 169 rods.

  The ratio is 48×, under the 64× target. In general `1+1=` becomes 175 + 2(F+1) glyphs with R fixed at
  169, so M has no effect on growth. F = 16 would give 52× and F = 24 would give 56×. The 64× target
  allows F ≤ 39, so growth is not what limits F: HarfBuzz 12–15.1 ops are (section 4).
- **Nested calls (2.6.4).**
  - GLUE: one per adjacent pair of covered glyphs.
  - CONFIRM: one per typed glyph.
  - PAD_OPERANDS: one per operand.
  - LOCAL, ZEROS, SEAL: one per *result digit*.

  Nothing scales with R.
- **Sanitizer.** Per FETCH pass there are about 29 subtables with decimals (about 26 without), each
  with a backtrack of R+t+1 coverage references. The wildcard classes are two contiguous ID ranges, so
  each coverage is two RangeRecords. Measured on 2.6.4, going from M = 2 to M = 4 adds 1.7 points
  (`pairs_dec` 10.9% → `full` 12.6%), or about 0.85 points per FETCH pass.

## 6. Limitations found

- **The hyphen guard blocks real chains with ASCII hyphens** (`10-2-3=`). This is the price of never
  computing dates or phone numbers. The user must type `−` (U+2212) or reorder. Document it in the
  README.
- **Run splits.** If an app splits the text run right after the point, Regular sees `5+1=` and shows
  `1.5+1=6`. This is the same class as RT1's split after a digit, and the same answer applies: Strict
  shows nothing. Decimals do not add a new class, only a new split point.
- **Shaping time** is 2–5× the shipped font on long operands. It is not a correctness issue, but it
  matters on low-end devices. Options are listed in section 9.
- **`2+2= 1-[161 digits]=`** releases the guard, but the second expression is invalid (too wide), so
  `2+2=4` is shown next to a number. This is the existing D36 policy, unchanged.

## 7. Misread test cases (63)

These are written for F = 8, M = 4 and WI = 160 with every feature on. The machine-readable copy is
`research/artifacts/v2-syntax/misread_cases.py`. "Shipped Regular today" is the D36 font at 4ebbed3 on
HarfBuzz 15. Strict shows a result only after a space or `=`, and these rows have no prefix.

| # | Input | v2 Regular (loose) | v2 Strict | Shipped Regular today | Why |
|---|---|---|---|---|---|
| 1 | `1.=` | no result | no result | no result | point without fraction digits, no operator |
| 2 | `1.+2=` | no result | no result | no result | point must be followed by a digit |
| 3 | `.5+1=` | no result | no result | no result | point needs a leading digit; also the run split of 1.5+1= after '1' |
| 4 | `1.2.3+1=` | no result | no result | no result | version string: second point is a bad left neighbour |
| 5 | `1+2.3.4=` | no result | no result | no result | two points in the last operand: no operator next to it |
| 6 | `192.168.1.1+1=` | no result | no result | no result | IP address |
| 7 | `v1.2+1=` | no result | no result | no result | letter before A |
| 8 | `$1.50+2=` | no result | no result | no result | currency sign before A (covered ASCII) |
| 9 | `1.5e3+1=` | no result | no result | no result | scientific notation |
| 10 | `1e-3+1=` | no result | no result | no result | exponent sign is not a leading sign ('e' before it) |
| 11 | `1.123456789+1=` | no result | no result | no result | fraction of 9 digits > F = 8 |
| 12 | `1,5+2=` | no result | no result | no result | European decimal comma is ambiguous |
| 13 | `1,000.5+1=` | no result | no result | no result | comma thousands separator |
| 14 | `1 000.5+1=` | no result | no result | no result | space thousands separator |
| 15 | `1 000.5+1=` | no result | no result | no result | no-break-space thousands separator |
| 16 | `x-3+5=` | no result | no result | no result | minus after a letter (x-3) is not a sign |
| 17 | `a -3+5=` | `a -3+5=2` | `a -3+5=2` | no result | sign after a space is a valid start |
| 18 | `5 -3+5=` | no result | no result | no result | digit, space, sign: thousands-style rule |
| 19 | `--3+5=` | no result | no result | no result | double sign |
| 20 | `+3+5=` | no result | no result | no result | unary plus is not accepted |
| 21 | `5--3=` | no result | no result | no result | negative right operand is not accepted |
| 22 | `5+-3=` | no result | no result | no result | negative right operand is not accepted |
| 23 | `-3=` | no result | no result | no result | a single signed number is not an expression |
| 24 | `-3×4=` | no result | no result | no result | negative A only for + and - |
| 25 | `-3+5=` | `-3+5=2` | no result | no result | negative first operand |
| 26 | `-3-5=` | `-3-5=-8` | no result | no result | negative first operand, one hyphen operator |
| 27 | `−3−5=` | `−3−5=-8` | no result | no result | U+2212 sign and operator |
| 28 | `=-3+5=` | no result | `=-3+5=2` | no result | strict sentinel before a sign |
| 29 | `1.5×3=` | no result | no result | no result | decimal A with x is deferred |
| 30 | `2+3*4=` | no result | no result | no result | no precedence: never 20 or 14 |
| 31 | `2*3+1=` | no result | no result | no result | mixed x and + chain is not accepted |
| 32 | `2024-12-23=` | no result | no result | no result | ISO date: two consecutive ASCII hyphen operators |
| 33 | `2024−12−23=` | `2024−12−23=1989` | no result | no result | U+2212 chain is arithmetic |
| 34 | `23.12.2024=` | no result | no result | no result | dotted date has no operator |
| 35 | `23.12.2024-1=` | no result | no result | no result | dotted date: A = 12.2024 follows a point |
| 36 | `12:30-1=` | no result | no result | no result | time |
| 37 | `555-123-4567=` | no result | no result | no result | phone number: two consecutive ASCII hyphens |
| 38 | `10-2-3=` | no result | no result | no result | hyphen guard also blocks a real chain: type U+2212 |
| 39 | `10−2−3=` | `10−2−3=5` | no result | no result | U+2212 chain |
| 40 | `1+2+3+4+5=` | no result | no result | no result | 5 operands > M = 4 |
| 41 | `1+2+3+4=` | `1+2+3+4=10` | no result | no result | 4-operand chain |
| 42 | `12-4+7=` | `12-4+7=15` | no result | no result | left to right, one hyphen |
| 43 | `1-2+3-4=` | `1-2+3-4=-2` | no result | no result | hyphens not consecutive |
| 44 | `3-5=-2` | no result | no result | `3-5=-2-2` **(misread)** | author's answer with a sign (v1 shows 3-5=-2-2) |
| 45 | `1-2=-1` | no result | no result | `1-2=-1-1` **(misread)** | author's answer with a sign |
| 46 | `2+2=-4` | no result | no result | `2+2=4-4` **(misread)** | author's (wrong) answer with a sign |
| 47 | `2+2= -5` | no result | no result | `2+2=4 -5` **(misread)** | space then a signed number |
| 48 | `2+2=.5` | no result | no result | `2+2=4.5` **(misread)** | point and digit right after '=' |
| 49 | `2+2= -3+5=` | `2+2=4 -3+5=2` | `2+2= -3+5=2` | `2+2=4 -3+5=` | a signed expression after '= ' releases the guard |
| 50 | `2+2= -3=` | no result | no result | `2+2=4 -3=` **(misread)** | a signed number that is not an expression keeps the guard |
| 51 | `2+2= 1.5+1=` | `2+2=4 1.5+1=2.5` | `2+2= 1.5+1=2.5` | no result | a decimal expression after '= ' releases the guard |
| 52 | `2+2= 1.123456789+1=` | no result | no result | no result | fraction > F is not tagged: guard holds, second is invalid |
| 53 | `1+1=-3+5=` | no result | `1+1=-3+5=2` | `1+1=2-3+5=` **(misread)** | sign right after '=' guards; strict reads '=' as sentinel |
| 54 | `0.1+0.2=` | `0.1+0.2=0.3` | no result | no result | exact decimal, no binary rounding |
| 55 | `1.50+2.5=` | `1.50+2.5=4.00` | no result | no result | scale = max fraction length |
| 56 | `0.5-0.5=` | `0.5-0.5=0.0` | no result | no result | zero keeps its scale, no sign |
| 57 | `-0.5+0.5=` | `-0.5+0.5=0.0` | no result | no result | no negative zero |
| 58 | `-1.25-0.75=` | `-1.25-0.75=-2.00` | no result | no result | negative decimal result |
| 59 | `19.99+0.01=` | `19.99+0.01=20.00` | no result | no result | carry through the point |
| 60 | `1.5−2=` | `1.5−2=-0.5` | no result | no result | negative result below one keeps 0 |
| 61 | `3.14+1=` | `3.14+1=4.14` | no result | no result | v1 left this alone; v2 computes it |
| 62 | `-0+0=` | `-0+0=0` | no result | no result | integer zero, no sign |
| 63 | `5+1=` | `5+1=6` | no result | `5+1=6` | run split of 1.5+1= after the point: Regular shows 6 (limitation), Strict nothing |

## 8. Ship in v2 or defer to v3

| Feature | Recommendation | Why |
|---|---|---|
| `+ −` decimals, F = 8 | **ship v2** | 0 failures. Growth is 48× and sanitizer use is 12.6% on 2.6.4. Most user value (money, measures) |
| Negative first operand | **ship v2** | almost free (section 3.6). Needs the sign guard |
| `+ −` chains, M = 4 | **ship v2** | 0 failures. Raises HarfBuzz 12–15.1 cost per character only through the pad reads |
| Hyphen guard, sign/point guard | **ship v2** | the guards remove all 7 shipped misreads on the suite and keep dates and phone numbers inert |
| Mixed-separator locales (`1,5`, `1 000,5`) | defer v3 | ambiguous without a locale. A `ss` feature could pick a comma decimal later |
| `× ÷` with decimals or a negative first operand | defer v3 | needs point alignment in COPY_A and the divider, plus sign logic in MB/DIV. Separate cost study |
| Precedence (`2+3*4=`) / mixed chains | defer v3 (or never) | needs a second accumulator stage. v2 shows no result, which is safe |
| F > 8 | defer | growth allows F ≤ 39, but every extra fraction digit adds one span-R read per operand to the HarfBuzz 12–15.1 ops |
| M > 4 | optional | by extrapolation from M = 2 → 4: M = 6 adds 2 FETCH passes, about 280 glyphs, about 1.7 points of the 2.6.4 sanitizer budget and about 4,000 HarfBuzz 15 ops per 6-operand chain. Not built |

## 9. Integration plan

Main is reworking FETCH_A, LOCAL, RIPPLE, ZEROS and SEAL. The prototype was built against 4ebbed3, so
integrate in this order:

1. **Oracle first.** Move `OracleV2` into `testlib.py` behind the feature flags (section 2) and keep
   `Oracle` as the features-off instance. All v1 tests must stay green. This was already shown on
   120k lines.
2. **Glyph inventory.** Add `inventory_v2syntax.build_inventory_v2` families to `glyph_inventory.py`.
   - Keep each FETCH_t wildcard (frame, operators < t, operand t) in contiguous ID ranges.
   - Mark glyphs (`trl`, `byd`, `blk`) need the GDEF *mark* class.
   - Hidden operand glyphs need the GDEF *ligature* class.
3. **Generator.** Replace the `+ −` parts of `emit_tag`, `emit_confirm`, `emit_pad` and
   FETCH_B/FETCH_A with `gsub_v2syntax.emit_*`. Add NORMALIZE, and switch LOCAL, RIPPLE, ZEROS, SEAL
   and REVEAL to the IgnoreMarks versions.
   - If main's new LOCAL/RIPPLE/ZEROS/SEAL keep the D36 contracts (signed digits in, hidden finals
     out), the v2 versions differ only in the IgnoreMarks flag, the point states and the sign slot.
   - Port them as a diff on top of main's versions rather than as a replacement.
4. **Tests.**
   - Add `misread_cases.py` to `glyphcalc/tests`.
   - Have `test_harfbuzz.py` and `test_coretext.py` use `OracleV2`, and add the v2 shortest inputs
     (`-1+1=`, `1.5+1=`, `1+1+1+1=`) to the CoreText growth list.
   - Extend `test_abort_safety.test_lines` with `abort_lines` from `verify_v2syntax.py`.
   - Run RT2's six instrumented builds in CI (sanitizer and correctness).
5. **Optimizations** (optional, measured before and after):
   - Split each FETCH pass's digit rules into a cheap "anything readable?" pre-check, so failing
     rules stop walking the window.
   - Or read pads with a shorter window, since they hold no value.
   - Either targets the 2–5× time and the HarfBuzz 12–15.1 span cost.
6. **Docs.** Update the README grammar and the `−` advice for chains, and record decisions:
   - D38: v2 grammar and guards;
   - D39: the mark-rod technique that removes the W-scaling of LOCAL/ZEROS/SEAL. This is worth
     adopting even without v2, because the shipped 2.6.4 packed `1+1=` currently exceeds the 2.6.4
     budget (350 against 320 per expression).

## 10. Files and reproduction

All paths below are under `research/artifacts/v2-syntax/`.

| File | Purpose |
|---|---|
| `syntax_constants.py` | paths (imports `glyphcalc/src` + `tests`), characters, defaults, feature names |
| `oracle_v2.py` | the v2 oracle (section 2) |
| `inventory_v2syntax.py` | `SyntaxParams` and the glyph inventory |
| `gsub_v2syntax.py` | the generator (section 3). Reuses `gsub_program` for `× ÷`, GLUE, REMAINDER and CLOSURE |
| `build_v2syntax.py` | builds TTF, WOFF2, FEA and display map. `python3 build_v2syntax.py --rods 169 --fraction 8 --chain 4` |
| `misread_cases.py` | the 63 cases of section 7 |
| `run_v2syntax.py` | `--preset full\|pairs_dec\|chains_int\|v1equiv --boundary loose\|strict`, `--shipped Regular`, `--baseline` |
| `verify_v2syntax.py` | forced-abort sweep and CoreText (run one at a time: `ctbatch` uses a fixed scratch file) |
| `measure_ops_hb15.py` | HarfBuzz 12–15.1 ops by burner calibration |
| `reports/` | JSON and text results quoted above |
