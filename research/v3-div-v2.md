# v3 item 2.1 on the v2.1 engine: division by a multi-digit divisor

Branch `v3-div` (from main = v2.1, D55, b2920fe + explainer 06c42cb). Status: **design (§1–§5) +
prototype behind a build flag (§6, measured)**. Nothing here changes the default fonts: with the flag
off, `SOURCE_DATE_EPOCH=1798000000` builds of Regular, Strict and LCD are md5-identical to the committed
v2.1 fonts (MEASURED, §6.1).

Labels: **MEASURED** = built and run on this machine; **ESTIMATE** = argued on paper. Every number in
this note carries one of the two.

## 0. Question

The v3 research prototype (`research/artifacts/v3/div/`, research/v3-research.md §1) did `A ÷ B` with
B of up to K digits on the D43 engine: one Type 8 grid pass runs a whole non-restoring long division.
It replaced the one-digit path and showed `q r rem`. Its numbers there (MEASURED on the D43 engine):
K = 4: 0 wrong in 482,332 HarfBuzz cases, 0 WRONG in 29,674 aborted shapings, worst 14.2.1 ops share
11.2%, growth 32.7×.

v2.1 changed what one-digit division shows (D55): the exact decimal with a repetend bar
(`22/7=3.1̅4̅2̅8̅5̅7̅`), and the remainder form `3r2` only under `ss02`. The v2 syntax (D52–D54) also
changed TAG and CONFIRM (signed first operand licensing, written-answer guards, prose equality,
covered look-alikes).

So: can the grid be ported onto the v2.1 engine so that `1000/37=` works, without touching what a
one-digit division does, without breaking the D54 guards, and fail-closed on every engine family?
And what should a multi-digit division display?

## 1. Design on the v2 frame

### 1.1 What is kept, what is new

- **A one-digit B keeps the v2.1 path unchanged** (D55 decimal, `ss02` remainder form, Q-state
  machine, REM_INSERT). The grid is used only for 2 ≤ |B| ≤ K. This keeps `17/5=3.4` and its cost
  (the D43 prototype made `1/1=` 6–9× slower; here it stays as it is, MEASURED §6.3).
- **A**: 1..N = 20 integer digits, as for one-digit division (D52: decimals and signs are + − only).
- **B**: 2..K digits, leading zeros allowed (`100/07=14r2`), B = 0 of any length → `E`
  (`5/00=E`). |B| > K → no result, exactly as today for |B| ≥ 2.
- **Glyphs**: a separate `kd*` family for the grid's B digits, operator and '=' (so no shipped rule
  sees them), cells, heads, rods; appended after **all** shipped glyphs, so no shipped glyph ID moves.
  One new result glyph family: `hNull` / `hsNull` / `resNull`, the empty result glyph (a leading zero
  of the remainder after `r`), sealed and revealed like a digit (§1.4).
- **Lookups**: 6 new top-level lookups (KDIV_COPY, KDIV_EXPAND, KDIV_FILL_B, KDIV_CASCADE,
  KDIV_QREAD, KDIV_RREAD), all between MUL_READ and LOCAL, constant in N and K. TAG, CONFIRM, PAD
  and ZEROS get extra rules; SEAL and REVEAL get the `hNull` family in their classes. No other
  shipped lookup changes.

### 1.2 Layout and passes (the D43 prototype, ported)

Non-restoring division with binary trial weights: per digit of A one *phase* of five rows of K+2
cells (rows 8B, ±4B, ±2B, ±B, correction), four row heads and one dividend glyph, 5K+15 glyphs.
Ten's complement over K+2 digits, negative when the top digit is ≥ 5, signed carries in [−8, 8]; the
quotient digit is the partial sum carried in head 4. The most significant phase is the rightmost
block, so every Type 8 pass meets the phases in long-division order.

```
A(N, padded)  op  [block slot 1] .. [block slot |A|]  null..null  B(K, padded)  =  q_N .. q_1  r  rem_K .. rem_1
block:  [row 5: c_{K+1} .. c_0] h4 [row 4] h3 [row 3] h2 [row 2] h1 [row 1] dividend
```

| pass | type | what (distances in the pass's own view) |
|---|---|---|
| TAG (shared) | 8 | `digit op digit×L =` with L = 2..K: '=' → `kdEqT`; B digits → `kdT{v}_{p}` (position from the right); operator → the v2.1 operator tag |
| CONFIRM (shared) | 6 | operator → `kdOp_{raw}` when A is valid (the v2.1 A checks run first); B confirmed left to right (`kdF`/`kdFz` first digit, `kdV`/`kdVz`, a zero chain for B = 0); '=' → `kdEq` / `kdEq0`; every unconfirmed tag reverts to its raw glyph |
| PAD (shared) | 2 | B padded to K (`kdpad`, GDEF ligature); N slots after the operator; N quotient rods, the `r` rod, K remainder rods after `kdEq`; `hErr` after `kdEq0` |
| KDIV_COPY | 8 | slot t reads A position t at distance 2t; A padding → null slot (a mark) |
| KDIV_EXPAND | 2 | each copied slot → its phase block (slot 1 gets the final correction row) |
| KDIV_FILL_B | 8, IgnoreMarks | each cell gets b_j: first row reads B at K+1, the others copy at the row stride K+3 |
| KDIV_CASCADE | 8 | every cell and head of every phase in one pass; row 1 reads the previous phase at K+4 |
| KDIV_QREAD | 8, IgnoreLigatures | quotient rod p reads head 4 of slot p at 2(N−p+1) |
| KDIV_RREAD | 8, IgnoreLigatures | remainder rod j reads final-row cell j at 2N+K+2 |
| ZEROS (shared) | 6 | leading quotient zeros → blank `bq` (left of the result); `r` rod → `hRem` if the remainder ≠ 0, else blank; leading remainder zeros after `hRem` → `hNull`; rods → hidden digits `h{v}` |
| SEAL, REVEAL (shared) | 6 / 8 | unchanged rules; the `hNull` family joins SEALABLE / SEALED_DIGIT / HIDDEN_FINAL / VISIBLE_FINAL |

Every grid glyph is zero-advance and hidden; the B digits, operator and '=' forms draw as the typed
characters (as the v2.1 tags do). Nothing a reader can see changes before SEAL.

### 1.3 K and the limits on A and B

- N = 20 (A), unchanged. K is a build parameter (`--div-digits K`, K ≥ 2). Cost per extra divisor
  digit (MEASURED, §6.1): +21 glyphs, +2 subtables, +~1.1 KB GSUB, +~150 B WOFF2.
- What limits K is not the font size but the per-shaping work and growth, which grow linearly in K:
  the grid has |A| × (5K+15) glyphs (ESTIMATE from the layout; MEASURED in §6.3 / §6.4).
- **Recommended K = 4** (as in the D43 prototype). §6 gives the numbers for K = 2, 4, 8.

### 1.4 The empty result glyph `hNull` (why ZEROS needed a new glyph)

A remainder with leading zeros (`10001/1000=10r1`: remainder rods `0 0 1`) must show `10r1`. If the
leading zeros became blanks (`bq`, a GDEF ligature) SEAL (IgnoreLigatures) would walk across them, but
REVEAL (no lookup flag) would stop at them: `rsub @SEALED_DIGIT' @VISIBLE_FINAL` needs the glyph right
after it to be visible-final. The first port gave REVEAL `IgnoreLigatures` in the flagged build; that
changed a shipped pass's view for every expression, so it was replaced by `hNull`: a result glyph that
is hidden (zero advance), sealed (`hsNull`) and revealed (`resNull`) like a digit. **All three forms
draw nothing.** The first version drew `hsNull` as a D51 pending block; the 15.2.0 engine sweep then
showed 520 WRONG (MEASURED, §6.6): a cut REVEAL of `1/10=` (`0r1`, rods `0 r ∅ ∅ ∅ 1`) showed
`▮▮▮▮▮1`, five blocks before the true last digit of a three-character result, which reads as a
longer number. With an empty `hsNull` a cut shows exactly one block per character still to be
revealed (`▮▮1`), as for every v2.1 result. The result is one unbroken run `1 0 r ∅ ∅ 1`, SEAL and
REVEAL work on it exactly as on a v2.1 result, and REVEAL keeps its v2.1 rules and flags.

## 2. How TAG and CONFIRM recognise `A/B=` and `A÷B=` without breaking the D54 guards

- **TAG** (Type 8, right to left) adds one rule per L = 2..K, after the one-digit `eqDT` rule:
  `rsub @RAW_DIGIT @OP_RAW_DIV @RAW_DIGIT×L equal' by kdEqT`. It fires only when exactly L raw digits
  sit between a division sign and '=' and a raw digit precedes the sign; for |B| > K no rule matches.
  Then `rsub @RAW_DIGIT' kdEqT by @KDT_1`, `rsub @RAW_DIGIT' @KDT_p by @KDT_{p+1}` tag B right to left,
  and `rsub @RAW_DIGIT @OP_RAW_DIV' @KDT_ALL by @OPT_DIV` tags the sign **with the same operator tag
  as a one-digit division**. So every A-side guard of v2.1 (the A length limit, the D42 left-boundary
  rule in Regular and the start marker in Strict, the D54 word / look-alike / prose-equality guards)
  runs on it unchanged, because those rules look at the operator tag and A, not at B.
- **Guard classes** get the new glyphs where they stand for "a digit" or "an '='":
  DIGIT_LIKE and GUARD_AFTER_SPACES += `@KDT_ALL`; DIGIT_ANY += `@KDV_ALL`; the D50/D54 word-start and
  EQUAL_ANY classes += the grid '=' forms; BAD_PREDECESSOR += `@KDOP`. So a tagged B digit still counts
  as a digit for the written-answer guard (D42: `1000/37=27` is a written answer and computes nothing),
  and a grid '=' still counts as an '=' for prose equality (`5 = 1000/37=` stays untouched in Strict).
- **CONFIRM** (Type 6, left to right): the v2.1 rules that revert an invalid A's operator run
  **first**; then `sub @OPT_DIV' @KDT_ALL by @KDOP` confirms the grid operator. B is confirmed left to
  right behind `@KDOP` (`kdF`/`kdFz`, then `kdV`/`kdVz`), and every B tag or `kdEqT` that is not behind
  a confirmed operator reverts to its raw glyph (`sub @KDT_ALL' by @RAW_PER_KDT`, `sub kdEqT' by
  equal`). A reverted line is byte-for-byte what v2.1 shows for it (no result).
- **Evidence (MEASURED, §6.2):** the whole `test_harfbuzz.py` regression incl. the guard, text,
  sign-context, answer-guard, noise, RT1/RT4/RT5 suites passes on the K = 4 fonts, and
  `test_div_v2.py` puts multi-digit divisions into 22 left × 18 right guard contexts
  (`a`, `1 `, `= `, `2+2= `, `Balance `, `−`, `.`, `(`, `$`, `r1`, `(-2)`, ` 22/7=` …): 1,980/1,980 per K.

## 3. Display options

The core computes the integer quotient q and remainder r for every |B| ≤ K. What to show:

| option | multi-digit B shows | one-digit B shows | `ss02` |
|---|---|---|---|
| **(a)** remainder form | `1000/37=27r1`, `84/12=7`, `1/10=0r1` | v2.1 decimal (`17/5=3.4`) | remainder form for all |
| **(b)** exact decimal when it fits | `1000/37=27.0̅2̅7̅`, `84/12=7`, `1/10=0.1`; `1/17=0r1` (period 16 does not fit) | v2.1 decimal | remainder form for all |
| **(c)** long division to F = 8 digits | as (b) when a period is found within 8 digits; otherwise the 8 digits **plus a truncation marker** (`1/17=0.05882352…`) | v2.1 decimal | remainder form for all |

No option ever shows a truncated decimal without a marker.

### 3.1 How often the exact decimal fits (MEASURED in Python, 200,000 random A/B per width, `fitstats.py`)

A fraction r/B has a pre-period μ (the larger exponent of 2 and 5 in B / gcd) and a period λ (the
order of 10 modulo the rest); option (b) shows it when μ + λ ≤ 8 (every one-digit B satisfies
μ + λ ≤ 6, so (b) generalises v2.1 exactly).

| |B| | divisors where every fraction fits | random A/B shown as a decimal by (b) (incl. remainder 0) |
|---|---|---|
| 2 | 53 / 90 (58.9%) | 61.7% |
| 3 | 169 / 900 (18.8%) | 22.6% |
| 4 | 294 / 9,000 (3.3%) | 5.4% |

So (b) at |B| = 4 shows the remainder form ~95% of the time, and the reader sees two different
forms for divisions that look alike (`1000/37=27.0̅2̅7̅`, `1000/38=26r12`). That mixed display is the
main UX cost of (b); (c)'s cost is a lossy (marked) display for the same ~95%.

### 3.2 What (b) and (c) cost (ESTIMATE, with the compute part MEASURED in §6.5)

Both need the fraction digits, i.e. 8 more phases of long division with dividend digit 0 after the
last integer phase: +8 × (5K+15) glyphs per division, whatever the remainder (the layout is fixed
before the remainder is known; a second EXPAND after CASCADE could insert them only when r ≠ 0, but
that costs a second FILL_B and CASCADE and does not help the worst case `1/10=`).

On top of the fraction phases:

- (b) needs **period detection**: the remainder after fraction phase j, r_j, repeats an earlier r_i
  (i < j) for the first time at j = μ + λ. Comparing r_j with r_{j−p} for p = 1..8 costs one Type 8
  pass per p over K+2 cells (an equality chain over the final rows in an IgnoreLigatures view, row
  stride K+3, distance p × (K+3)), each leaving a per-phase flag; then one DECIDE pass (μ = first
  repeat phase − p, λ = p; terminating when r_t = 0) and a DISPLAY pass that writes point, plain and
  barred rods or falls back to the remainder form. ESTIMATE: +10 to +12 lookups, ~300 to 400 rules,
  +40 glyphs (barred 0 and 9 are new: v2.1 has barred 1–8 only; their sealed forms join D51's family).
- (c) needs the same fraction phases, the same period detection (to know when the bar applies), and
  a truncation marker glyph (+1 sealed, +1 visible). Same cost as (b) ± 1 lookup.

| (ESTIMATE unless noted) | (a) (prototype) | (b) | (c) |
|---|---|---|---|
| extra glyphs over v2.1 (K = 4) | +533 (MEASURED) | ~+575 | ~+577 |
| extra top-level lookups | +6 (MEASURED) | ~+17 | ~+18 |
| grid glyphs per division | \|A\| × (5K+15) | (\|A\| + 8) × (5K+15) | same as (b) |
| growth `1/10=`, K = 4 | 21× (MEASURED, §6.3) | ~80× (compute part MEASURED §6.5) | same as (b) |
| growth `1/10=`, K = 2 / 3 | 18× / 20× | ~62× / ~71× | same |
| fits the 64× CoreText growth target | every K ≤ 8 | only K = 2 | only K = 2 |
| work per short division | §6.3 | ~9× of (a) for \|A\| = 1 (§6.5) | same |
| UX | one rule for \|B\| ≥ 2; differs from \|B\| = 1 (`17/5=3.4` vs `17/50=0r17`) | exact everywhere, but two forms for look-alike divisions | always a decimal, often marked as cut |
| new work | done | ~1 to 2 days + red-team | (b) + marker |

## 4. Abort argument: what is visible after a cut at every point

Engine families (D33, D51, D55a): **≤ 11.x** charges ops only on nested lookup calls, and a refusal is
monotone (every later nested call is refused, so SEAL, which runs its substitutions through nested
calls, does nothing afterwards); **12.0–15.1** stops the forward pass at the cut, runs no later forward
pass, but runs every Type 8 pass to the end; **≥ 15.2** stops everything at the cut.

Invariant used throughout: before SEAL, every glyph the new rules write is either **hidden** (zero
advance: cells, heads, dividends, slots, nulls, pads, rods, `h*`, `hNull`, `bq`) or **draws as the
character that was typed** (`kdT*`, `kdF*`, `kdV*`, `kdOp_*`, `kdEq*` draw as the digit, the sign and
'='). No new rule is a ligature or a multi-glyph Type 4 (D55a); the Type 2 rules (PAD, KDIV_EXPAND)
replace a glyph by itself plus hidden glyphs, or a hidden glyph by hidden glyphs.

Which rules can be cut where: on ≤ 11.x only substitutions made through a nested lookup call, i.e.
the contextual (Type 6) rules of CONFIRM, ZEROS and SEAL (and the shipped contextual passes); the
Type 8 passes (TAG, the five grid Type 8 passes, REVEAL) and the context-free Type 2 rules (PAD,
KDIV_EXPAND) are direct and never charged there.

| cut inside | ≤ 11.x | 12.0 – 15.1 | ≥ 15.2 |
|---|---|---|---|
| TAG (8) | not charged | runs to the end | tags draw as the typed characters; nothing later runs → typed text only |
| CONFIRM (6) | a refused call can leave a tag unconfirmed or unreverted; every later nested call is refused too (ZEROS, SEAL), so nothing is sealed; the grid passes (direct) run on what exists and write hidden glyphs only → typed text | the pass stops, no later forward pass runs (PAD, EXPAND, ZEROS, SEAL); the Type 8 passes run on what exists, hidden; no SEAL, so no END and nothing sealed → typed text | typed text only |
| PAD (2) | not charged | if charged: the pass is cut or reset, no later forward pass → typed text | typed text plus hidden glyphs → typed text |
| KDIV_COPY / FILL_B / CASCADE / QREAD / RREAD (8) | not charged | run to the end; a forward cut anywhere before them stops SEAL → typed text | hidden cells only; nothing later runs → typed text |
| KDIV_EXPAND (2) | not charged | if charged: cut or reset; no later forward pass → typed text | hidden glyphs only → typed text |
| ZEROS (6) | refusal → SEAL refused too → typed text | stops; no SEAL → typed text | hidden glyphs only → typed text |
| SEAL (6; rules unchanged, `hNull` added) | refused after any earlier cut; cut inside: sealed glyphs without END, then REVEAL (runs) re-hides them (`rsub @SEALED_DIGIT' @HIDDEN_FINAL`, `hsNull` → `hNull` included) → typed text | same as ≤ 11: no END, REVEAL re-hides → typed text | sealed glyphs draw as pending blocks, never as digits (`hsNull` draws nothing); no END → blocks only, one per sealed character |
| REVEAL (8; rules unchanged, `hNull` added) | runs to the end | runs to the end | right to left from END: blocks, then the true tail of the result (`10001/1000=` shows `10r1`; cut: `▮▮▮1`, `▮▮r1`; sealed and revealed `hNull` both draw nothing, so there is one block per character not yet revealed and what follows the blocks is the true tail) |

So after any cut a grid division shows its correct result, nothing, or pending blocks possibly
followed by the true last glyphs of its result: the D51 policy, unchanged. `ss02` does not touch grid
results (they have no point or fraction), so the D55 REMFORM passes see nothing new.

**Measured (§6.6):** the uharfbuzz forced-abort sweep (burner passes, abort moved through every
lookup incl. the six grid lookups) and the engine sweeps on 2.6.4, 14.2.1 and 15.2.0 with the
rt4probe binaries (every op of SEAL and REVEAL, 24 samples in every other lookup), plain and `ss02`.

## 5. Cost estimate (before measuring)

ESTIMATE from the layout and the D43 prototype: +6 lookups, ~+530 glyphs (K = 4), GSUB +~75 KB (Type 8
allows one rule per subtable: ~900 grid subtables), WOFF2 +~12 KB; per-shaping work for a grid
division ~|A| × (5K+15) glyphs through six passes; `1/1=`, `17/5=`, `22/7=` and every non-division
line unchanged (they never reach a grid rule except the class checks in TAG/CONFIRM). Growth formula
(prototype layout, with |B| = 2): (3N + 2K + 3 + |A|(5K+14)) / (|A| + 4) → 21× for `1/10=` and 31.3×
for the widest case at K = 4.

## 6. Results

PENDING
