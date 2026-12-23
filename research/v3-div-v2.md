# v3 item 2.1 on the v2.1 engine: division by a multi-digit divisor

Branch `v3-div` (from main = v2.1, D55, b2920fe + explainer 06c42cb). Status: **design + prototype of
display option (c) behind a build flag (§1, §3, §4; measured in §6)**. The user chose display option (c)
after the first round (option (a), `q r rem`, built and measured; kept in §9). Nothing here changes
the default fonts: with the flag off, `SOURCE_DATE_EPOCH=1798000000` builds of Regular, Strict and LCD
are md5-identical to the committed v2.1 fonts (MEASURED, §6.1).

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

**User decision (after the first round, §9): display option (c).** A divisor of 2..K digits continues
the long division into the fraction for up to F = 8 digits. If the decimal ends, or its repetend is
found within those digits (pre-period + period ≤ 8), the exact standard form with the bar over the
repetend, as D55 does (`1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`); otherwise the first 8 fraction
digits, truncated (not rounded), and the cut marker `…` (`1/97=0.01030927…`). One-digit divisors keep
D55; `ss02` shows the remainder form for every division (`1000/37=27r1`); B = 0 shows `E`; |B| > K shows
nothing. Hard requirements: a truncated decimal never appears without its marker (every abort cut,
max_len, the CoreText cap); an exact result never shows the marker; a bar only over a true repetend;
K is the largest that keeps the worst growth ≤ 64× (HANDOFF §2 target).

## 1. Design on the v2 frame

### 1.1 What is kept, what is new

- **A one-digit B keeps the v2.1 path unchanged** (D55 decimal, `ss02` remainder form, Q-state
  machine, REM_INSERT). The grid is used only for 2 ≤ |B| ≤ K. This keeps `17/5=3.4` and its cost
  (the D43 prototype made `1/1=` 6–9× slower; here it stays as it is, MEASURED §6.3).
- **A**: 1..N = 20 integer digits, as for one-digit division (D52: decimals and signs are + − only).
- **B**: 2..K digits, leading zeros allowed (`100/07=14.2̅8̅5̅7̅1̅4̅`), B = 0 of any length → `E`
  (`5/00=E`). |B| > K → no result, exactly as today for |B| ≥ 2.
- **Glyphs**: a separate `kd*` family for the grid's B digits, operator and '=' (so no shipped rule
  sees them), cells, heads, rods; appended after **all** shipped glyphs, so no shipped glyph ID moves.
  New result glyphs (hidden / sealed / visible, joining SEAL's and REVEAL's families): the empty glyph
  `hNull` (§1.4, `ss02` only), the barred 0 and 9 (`hBar0`, `hBar9`; v2.1 has barred 1–8 only) and
  the cut marker `hCut` / `hsCut` / `resCut` (§1.6).
- **Lookups**: 16 new top-level lookups between MUL_READ and LOCAL (KDIV_COPY, EXPAND, FILL_B, CASCADE,
  QREAD, RREAD, EQ0..EQ8, DECIDE, STATUS, FREAD), all Type 8 except EXPAND (Type 2, context-free), and
  one display lookup KDIV_FORM (`ss02` only, after CONFIRM). TAG, CONFIRM, PAD and ZEROS get extra rules;
  SEAL and REVEAL get the new result glyphs in their classes. No other shipped lookup changes.

### 1.2 Layout and passes

Non-restoring division with binary trial weights: per digit of A one *phase* of five rows of K+2
cells (rows 8B, ±4B, ±2B, ±B, correction), four row heads and one dividend glyph, 5K+15 glyphs.
Ten's complement over K+2 digits, negative when the top digit is ≥ 5, signed carries in [−8, 8]; the
quotient digit is the partial sum carried in head 4. The most significant phase is the rightmost
block, so every Type 8 pass meets the phases in long-division order. Option (c) adds F = 8 fraction
phases (dividend 0) left of slot 1: phase j = 1..8 computes fraction digit d_j and remainder r_j from
r_{j−1} (r_0 = the integer remainder, slot 1's final row).

```
A(N, padded)  op  [frac 8] .. [frac 1] [slot 1] .. [slot |A|]  null..null  B(K, padded)  =  q_N .. q_1  pt  f_1 .. f_8  mk
                                                                         (ss02: =  q_N .. q_1  r  rem_K .. rem_1)
block:  [row 5: c_{K+1} .. c_0] h4 [row 4] h3 [row 3] h2 [row 2] h1 [row 1] dividend
```

| pass | type | what (distances in the pass's own view) |
|---|---|---|
| TAG (shared) | 8 | `digit op digit×L =` with L = 2..K: '=' → `kdEqT`; B digits → `kdT{v}_{p}` (position from the right); operator → the v2.1 operator tag |
| CONFIRM (shared) | 6 | operator → `kdOp_{raw}` when A is valid (the v2.1 A checks run first); B confirmed left to right (`kdF`/`kdFz` first digit, `kdV`/`kdVz`, a zero chain for B = 0); '=' → `kdEq` / `kdEq0`; every unconfirmed tag reverts to its raw glyph |
| KDIV_FORM (`ss02` only) | 1 | `kdEq` → `kdEqR` (draws '='): PAD lays out the remainder form |
| PAD (shared) | 2 | B padded to K (`kdpad`, GDEF ligature); N slots after the operator; after `kdEq`: N quotient rods, the point rod, 8 fraction rods, the marker rod; after `kdEqR`: N quotient rods, the `r` rod, K remainder rods; `hErr` after `kdEq0` |
| KDIV_COPY | 8 | slot t reads A position t at distance 2t; A padding → null slot (a mark) |
| KDIV_EXPAND | 2 | each copied slot → its phase block; slot 1 → the 8 fraction phases and its own block; slot 1 and the fraction phases end in a final row |
| KDIV_FILL_B | 8, IgnoreMarks | each cell gets b_j: first row reads B at K+1, the others copy at the row stride K+3 |
| KDIV_CASCADE | 8 | every cell and head of every phase in one pass; row 1 reads the previous phase at K+4 (for a fraction phase: a final row) |
| KDIV_QREAD | 8, IgnoreLigatures, marks: null | quotient rod p reads head 4 of slot p at 2(N−p+1) |
| KDIV_RREAD | 8, IgnoreLigatures, marks: null + cells | remainder rod j (ss02 layout) reads slot 1's final-row cell j at 2N+K+2 |
| KDIV_EQ0 .. EQ8 | 8, comparison view | EQ0: r_j = 0?; EQp: r_j = r_{j−p}? (§1.5) |
| KDIV_DECIDE | 8, comparison view | c_{K+1} of each phase: first event so far (§1.5) |
| KDIV_STATUS | 8, comparison view | head 4 of each fraction phase → digit + status; slot 1's head 4 → integer or not (§1.5) |
| KDIV_FREAD | 8, IgnoreLigatures, marks: null | marker rod, fraction rods, point rod → hidden final glyphs, right to left (marker first) |
| ZEROS (shared) | 6 | leading quotient zeros → blank `bq`; quotient rods → `h{v}`; ss02 layout: `r` rod → `hRem` if the remainder ≠ 0, else blank; leading remainder zeros after `hRem` → `hNull` |
| SEAL, REVEAL (shared) | 6 / 8 | unchanged rules; the new result glyphs join SEALABLE / SEALED_DIGIT / HIDDEN_FINAL / VISIBLE_FINAL |

Every grid glyph is zero-advance and hidden; the B digits, operator and '=' forms draw as the typed
characters (as the v2.1 tags do). Nothing a reader can see changes before SEAL.

### 1.3 K and the limits on A and B

- N = 20 (A), unchanged. K is a build parameter (`--div-digits K`, K ≥ 2).
- What limits K is the growth: a grid division has (|A| + 8) × (5K+15) grid glyphs, so the shortest
  line `1/10=` (5 characters) carries 8 fraction phases whatever its value: (3N + 46K + 146) glyphs
  for 5 characters (the build's formula, which matches uharfbuzz's glyph count exactly, MEASURED §6.3)
  → **59.6× at K = 2, 68.8× at K = 3, 78.0× at K = 4**. Only K = 2 keeps the 64× target, so **K = 2**
  (§6.3, §7).

### 1.4 The empty result glyph `hNull` (why ZEROS needed a new glyph; `ss02` layout)

In the remainder form (option (a), now the `ss02` layout) a remainder with leading zeros
(`10001/1000=10r1`: remainder rods `0 0 1`) must show `10r1`. If the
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

### 1.5 The fraction and its decision (option (c))

**Fraction phases.** KDIV_EXPAND writes 8 more phase blocks of dividend 0 left of slot 1 (`kdcpL{v}`
→ 8 fraction blocks + slot 1's block). CASCADE computes them like any phase; row 1 of fraction phase 1
reads slot 1's final row (its class gains the final-row outputs, `KDIGF`). Phase j's head 4 holds d_j,
its final row holds r_j (j = 0: slot 1, the integer remainder).

**Comparison view.** Final-row outputs (`kdvF*`) are GDEF **marks**; the comparison passes use
`IgnoreLigatures` + `UseMarkFilteringSet @KMS_CELLS` (the final-row cell states). There a phase is
`[c_{K+1} c_K c_{K−1} .. c_0] h4`, K+3 glyphs (rows 1–4, heads 1–3 and the dividend are ligatures;
the correction rows of slots 2..|A| are ligatures too). The remainder r_j sits in c_{K−1}..c_0; c_{K+1}
and c_K of a final row are always 0 (r_j < B < 10^K), so they are free to carry state. QREAD and FREAD
use the mark set `{kdnull}`, so the cells are invisible to them and their distances do not grow.

**EQ passes (Type 8, right to left).** EQ0 tests r_j = 0; EQp (p = 1..8) tests r_j = r_{j−p}. Cell
c_i of phase j becomes `kdc{v}_1` if its digit equals the digit in the same column of phase j−p
(p × (K+3) glyphs to the right, already rewritten in this pass, its digit kept) **and** its right
neighbour c_{i−1} is `kdc_1` from this pass; else `kdc{v}_0`. So c_{K−1} holds "all K digits equal",
and c_K records it: EQ0 writes `kdSz` / `kdSn`, EQp overwrites with `kdS{p}` on a match. Every rule
spells out each glyph between the two phases (cells and heads, no wildcards), so a phase j < p, whose
partner position holds a slot holder, '=' or a rod, never matches, and no rule can reach a phase of
another expression. Up to the first event the match is unique (r_0 .. r_{J−1} are distinct and not 0),
so the pass order does not matter there; what EQ writes after the first event is never read.
Longest context 8 × (K+3) = 40 glyphs at K = 2 (56 at K = 4; HarfBuzz's limit is 64).

**DECIDE (Type 8).** c_{K+1} of phase j reads c_{K+1} of phase j−1 (K+3 to the right, already
rewritten): an event or `post` there → `post`; else from its own summary: `pre` (none), `evZ` (r_j = 0:
the decimal ends after d_j), `ev{p}` (r_j = r_{j−p}: the repetend is d_{j−p+1} .. d_j). Slot 1 (j = 0)
has no phase to its right, so it is `pre` or `evZ` (an integer).

**STATUS (Type 8).** Head 4 of fraction phase k becomes `kdfd{d_k}{status}`: H (hidden) if `post`;
P (plain) if `evZ`; B (barred) if `ev{p}`; if `pre`, B when the event phase k+d (d groups to the left)
is `ev{p}` with p > d (k lies inside the repetend), C (cut) for phase 8 (its left neighbour is the
operator) when no event happened at all, else P. Slot 1's head 4 becomes `kdptI` (`evZ`: an integer,
no point) or `kdptF`. Longest context 7 × (K+3) + K + 2 = 37 glyphs at K = 2.

**FREAD (Type 8, `{kdnull}` view).** There a fraction phase shows only its head 4, so `kdfd_k` is k
glyphs left of slot 1's `kdpt`, N glyphs left of '='. Right to left: the marker rod reads `kdfd_8` at
2N+18 (58 glyphs for N = 20) and becomes blank **only** if phase 8's status proves an end (H, P or B),
else `hCut` (also when it finds nothing); fraction rod k reads `kdfd_k` at 2N+2k+1 → `h{d}` (P, C),
`hBar{d}` (B) or blank (H); the point rod reads `kdpt` at 2N+1 → blank (integer) or `hPoint`. The
quotient rods become `h{v}` in ZEROS as in (a). So the hidden result is `q_N..q_1 . d_1..d_e [hCut]`
followed by trailing blanks only: one unbroken run for SEAL and REVEAL, with no empty glyph inside.

Examples (MEASURED, K = 2): `1000/37=27.0̅2̅7̅` (r_3 = r_0: ev3 at phase 3, B for phases 1–3), `1/12=0.083̅`
(r_3 = r_2: ev1 at 3; phase 1: d = 2, p = 1 ≯ 2 → P), `17/50=0.34` (r_2 = 0: evZ at 2), `84/12=7`
(r_0 = 0: no point, all H), `1/97=0.01030927…` and `1/81=0.01234567…` (period 9: no event → C).

### 1.6 The cut marker

`resCut` draws U+2026 `…` (the font's own `uni2026` outline) in the result style with the underline,
display text `…`. Its sealed form `hsCut` draws **three small squares on the baseline** (110 units each,
at the ellipsis dot positions) with the underline, decoded as `⋯` (U+22EF, `DISPLAY_PENDING_CUT`): not a
digit-sized D51 block (a block would read as one more digit, the `hsNull` lesson of §1.4) and not a
point (one dot). In practice `hsCut` is never drawn: the marker is the last result glyph, so SEAL
writes it as the END directly in its visible form (§4); it exists so that the D51 family stays complete.
`hBar0` / `hBar9` (new) follow D55: digit + underline + overbar, decoded as the digit + U+0305; their
sealed forms are D51 blocks, like every sealed digit.

### 1.7 `ss02`

KDIV_FORM (Type 1, registered under `ss02` only, between CONFIRM and PAD) turns `kdEq` into `kdEqR`,
which draws '=' and is in every class `kdEq` is in. PAD gives `kdEqR` the option (a) rods (`r`, K
remainder rods), so `ss02` shows `q r rem` for every grid division (`1000/37=27r1`, `1/97=0r1`); the
fraction phases are still computed but nothing reads them. One-digit divisions keep D55's REMFORM
passes. The test tools treat KDIV_FORM as a display lookup (`constants.KDIV_DISPLAY_LOOKUPS`).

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

## 3. Display

The three options of the first round (§9 has the measured option (a) build):

| option | multi-digit B shows | one-digit B shows | `ss02` |
|---|---|---|---|
| (a) remainder form | `1000/37=27r1`, `84/12=7`, `1/10=0r1` | v2.1 decimal (`17/5=3.4`) | remainder form for all |
| (b) exact decimal when it fits | `1000/37=27.0̅2̅7̅`, `84/12=7`, `1/10=0.1`; `1/17=0r1` (period 16 does not fit) | v2.1 decimal | remainder form for all |
| **(c) long division to F = 8 digits (chosen)** | as (b) when a period is found within 8 digits; otherwise the 8 digits **plus the cut marker** (`1/17=0.05882352…`) | v2.1 decimal | remainder form for all |

No option ever shows a truncated decimal without a marker. **The user chose (c).** The built display
(MEASURED on the K = 2 font): `1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`, `7/96=0.072916̅`,
`1/99=0.0̅1̅`, `84/12=7`, `1/10=0.1`, `100/07=14.2̅8̅5̅7̅1̅4̅`, `1/97=0.01030927…`, `1/81=0.01234567…`,
`5/00=E`; `ss02`: `1000/37=27r1`, `1/97=0r1`. Rule: the shown digits are the true expansion, cut (not
rounded) after 8 digits; the marker appears exactly when pre-period + period > 8.

### 3.1 How often the exact decimal fits (MEASURED in Python, 200,000 random A/B per width, `fitstats.py`)

A fraction r/B has a pre-period μ (the larger exponent of 2 and 5 in B / gcd) and a period λ (the
order of 10 modulo the rest); options (b) and (c) show it exactly when μ + λ ≤ 8 (every one-digit B
satisfies μ + λ ≤ 6, so both generalise v2.1 exactly); otherwise (b) falls back to `q r rem`, (c) shows
8 digits and the marker.

| |B| | divisors where every fraction fits | random A/B shown exactly (incl. remainder 0); the rest is cut under (c) |
|---|---|---|
| 2 | 53 / 90 (58.9%) | 61.7% |
| 3 | 169 / 900 (18.8%) | 22.6% |
| 4 | 294 / 9,000 (3.3%) | 5.4% |

So at the chosen K = 2, about 62% of random two-digit divisions show the exact decimal and 38% show
8 digits and the marker; at |B| = 4 it would be ~95% cut. (b) would show the remainder form instead of
the cut, i.e. two forms for look-alike divisions (`1000/37=27.0̅2̅7̅`, `1000/38=26r12`); (c) always shows
a decimal, marked when it is cut.

### 3.2 What (c) costs (MEASURED, §6)

Option (c) needs 8 more phases of long division with dividend 0 after the last integer phase:
+8 × (5K+15) glyphs per division, whatever the remainder (the layout is fixed before the remainder is
known), plus the comparison passes (§1.5), which add no glyph to the buffer (they reuse the final rows'
cells and head 4), and 10 display rods (point, 8 digits, marker) instead of option (a)'s K+1. The first
round MEASURED the fraction phases alone (`--div-cost-phases 8`, now removed): 58.2× at K = 2, 77.0×
at K = 4 for `1/10=`. The built option (c): 59.6× / 68.8× / 78.0× at K = 2 / 3 / 4 (§6.3).

## 4. Abort argument: what is visible after a cut at every point

Engine families (D33, D51, D55a): **≤ 11.x** charges ops only on nested lookup calls, and a refusal is
monotone (every later nested call is refused, so SEAL, which runs its substitutions through nested
calls, does nothing afterwards); **12.0–15.1** stops the forward pass at the cut, runs no later forward
pass, but runs every Type 8 pass to the end; **≥ 15.2** stops everything at the cut.

Invariant used throughout: before SEAL, every glyph the new rules write is either **hidden** (zero
advance: cells, heads, dividends, slots, nulls, pads, rods, holders, `h*` incl. `hBar0`/`hBar9`/`hCut`,
`hNull`, `bq`) or **draws as the character that was typed** (`kdT*`, `kdF*`, `kdV*`, `kdOp_*`, `kdEq*`
draw as the digit, the sign and '='). No new rule is a ligature or a multi-glyph Type 4 (D55a); the
Type 2 rules (PAD, KDIV_EXPAND) replace a glyph by itself plus hidden glyphs, or a hidden glyph by
hidden glyphs; KDIV_FORM replaces '=' by a glyph that draws '='.

Which rules can be cut where: on ≤ 11.x only substitutions made through a nested lookup call, i.e.
the contextual (Type 6) rules of CONFIRM, ZEROS and SEAL (and the shipped contextual passes); the
Type 8 passes (TAG, the fifteen grid Type 8 passes, REVEAL), KDIV_FORM (Type 1) and the context-free
Type 2 rules (PAD, KDIV_EXPAND) are direct and never charged there.

| cut inside | ≤ 11.x | 12.0 – 15.1 | ≥ 15.2 |
|---|---|---|---|
| TAG (8) | not charged | runs to the end | tags draw as the typed characters; nothing later runs → typed text only |
| CONFIRM (6) | a refused call can leave a tag unconfirmed or unreverted; every later nested call is refused too (ZEROS, SEAL), so nothing is sealed; the grid passes (direct) run on what exists and write hidden glyphs only → typed text | the pass stops, no later forward pass runs (PAD, EXPAND, ZEROS, SEAL); the Type 8 passes run on what exists, hidden; no SEAL, so no END and nothing sealed → typed text | typed text only |
| KDIV_FORM (1, `ss02`), PAD (2) | not charged | if charged: the pass is cut or reset, no later forward pass → typed text | typed text plus hidden glyphs → typed text |
| KDIV_COPY / FILL_B / CASCADE / QREAD / RREAD / EQ0–8 / DECIDE / STATUS / FREAD (8) | not charged | run to the end; a forward cut anywhere before them stops SEAL → typed text | hidden glyphs only; nothing later runs → typed text |
| KDIV_EXPAND (2) | not charged | if charged: cut or reset; no later forward pass → typed text | hidden glyphs only → typed text |
| ZEROS (6) | refusal → SEAL refused too → typed text | stops; no SEAL → typed text | hidden glyphs only → typed text |
| SEAL (6; rules unchanged, new result glyphs added) | refused after any earlier cut; cut inside: sealed glyphs without END, then REVEAL (runs) re-hides them → typed text | same as ≤ 11: no END, REVEAL re-hides → typed text | sealed glyphs draw as pending blocks, never as digits; no END → blocks only, one per sealed character (`1/97=▮▮▮▮▮▮▮▮▮▮`) |
| REVEAL (8; rules unchanged, new result glyphs added) | runs to the end | runs to the end | right to left from END: blocks, then the true tail of the result, which for a cut decimal always ends in `…` (`1/97=▮▮▮▮▮▮▮▮▮▮…`, `▮▮▮1030927…`, `▮.01030927…`) |

### 4.1 Why no cut can show digits without the marker (requirement 1)

1. **The marker is in the hidden result before SEAL, written before any fraction digit.** KDIV_FREAD
   (Type 8, right to left) writes the marker rod first (it is the rightmost rod), then the fraction
   rods, then the point. The marker rod becomes `hCut` unless phase 8's status *proves* an end (H, P or
   B); if it reads nothing at all it becomes `hCut` too (fail-safe: a failed read can add a marker, never
   drop one). FREAD is direct on ≤ 11.x and runs to the end on 12–15.1; on ≥ 15.2 a cut inside it stops
   everything, so SEAL never runs. Hence whenever SEAL runs, the hidden result is complete:
   `h{q}… hPoint h{d}… hCut`, one unbroken run of result glyphs with no blank inside (the integer
   result has blanks only after it, the quotient's leading zeros only before it).
2. **SEAL makes the marker the END.** SEAL seals the run left to right and writes its *last* glyph
   visible (the END, D36). For a cut decimal the last glyph is `hCut`, so the END is `resCut`, `…`.
   A SEAL cut leaves no END: on ≤ 15.1 REVEAL re-hides the sealed glyphs (typed text); on ≥ 15.2 the
   sealed glyphs stay as D51 blocks (no digit visible).
3. **REVEAL ripples right to left from the END.** A cut REVEAL (≥ 15.2) shows blocks, then the true
   tail of the result; the END `…` is visible before REVEAL starts, so every visible digit has the
   marker to its right. Pending blocks count one per hidden character (digits, the point); the marker
   is never a block (its sealed form `hsCut`, three small squares, is not even reached, §1.6).
4. **max_len and the CoreText cap.** Only multiple substitutions grow the buffer: PAD_OPERANDS, PAD,
   KDIV_EXPAND (and the shipped one-digit REM_INSERT and `ss02` REMFORM_SPLIT), all before SEAL. When
   HarfBuzz cannot grow the buffer it sets `successful = false`, and `apply_forward` stops at once on
   every version (`while (... && buffer->successful)`, hb-ot-layout.cc 2.6.4 l. 1808, 15.2.0 l. 1981;
   15.2.0 stops `apply_backward` too, l. 2024): SEAL is a forward pass, so nothing is sealed and the
   expression shows its typed text. CoreText skips every later lookup past 128× growth (HANDOFF §2),
   SEAL included; at K = 2 no line reaches even 64× (§6.3).
5. **An exact result never shows the marker** (requirement 2): status C exists only for phase 8 when
   DECIDE found no event in r_0 .. r_8, and the marker rod is blank exactly when phase 8 is H, P or B.
   A bar is written only for a phase between the repeat partner and the first repeat (B), and that
   repeat is the first one (DECIDE), so the bar is over the shortest repetend after the shortest
   pre-period. Checked exhaustively and by an independent property test (§6.2).

So after any cut a grid division shows its correct result, nothing, or pending blocks possibly
followed by the true last glyphs of its result, which for a cut decimal include the marker: the D51
policy, unchanged, plus requirement 1.

**Measured (§6.6):** the uharfbuzz forced-abort sweep (burner passes, abort moved through every
lookup incl. the sixteen grid lookups) and the engine sweeps on 2.6.4, 14.2.1 and 15.2.0 with the
rt4probe binaries (every op of SEAL and REVEAL, sampled ops in every other lookup), plain and `ss02`;
the judge expects the marker's pending form `⋯` (never a block) at the marker's position.

## 5. Cost estimate (before measuring)

ESTIMATE from the layout and the option (a) build (§9): +17 lookups (+11 over (a)); ~+600 glyphs at
K = 2 (cell states, summaries, decisions, holders, rods, new result glyphs: +~110 over (a));
the EQ passes are the bulk of the new rules (8 × 10K + small, ~200 at K = 2); FREAD 8 × 22 + 4
(~180); per shaping, every grid division carries (|A| + 8) phases through 15 Type 8 passes, so
`1/10=` should cost about what the first round's fraction-phase experiment cost (362 µs at K = 2)
plus ~30% for the ten comparison and display passes. Growth (the build's formula, exact):
`1/10=` (3N + 46K + 146) / 5; widest (20 digits / |B| = 2) (3N + 46K + 146 + 19 × (5K+15) − 19) / 24.

## 6. Results

Prototype: `glyphcalc/src/div_grid.py` (all grid glyphs and rules) plus hooks in `gsub_program.py`,
`glyph_inventory.py`, `build_font.py` and `constants.py`, all behind `--div-digits K`. Test tools:
`research/artifacts/v3/div-v2/test_div_v2.py` (correctness against the Oracle), `measure_div_v2.py`
(time, growth, ops, packed lines); the shipped test scripts now take the prototype's K and lookup list
from its display map (`testlib.Oracle` knows B of 1..K digits; `test_abort_safety --font/--display`;
grid lines in the abort, CoreText and version corpora). Reports: `research/artifacts/v3/div-v2/results/`.

Build (every font below): `SOURCE_DATE_EPOCH=1798000000 python3 src/build_font.py --boundary loose|strict
--div-digits K --output-dir DIR`. Machine shared with other agents (load average 10–20); at most 3 of
this branch's processes at a time.

### 6.1 Size and default build (MEASURED, build statistics)

Default build with the flag off: Regular, Strict and LCD TTFs md5-identical to the committed v2.1
fonts (`a068b1c4…`, `7aed02e2…`, `c8f14a01…`), `.fea` files byte-identical; checked after every source
change on this branch.

| Regular | v2.1 (main) | K = 2 | **K = 4** | K = 8 | K = 4 + 8 fraction phases (§6.5) |
|---|---|---|---|---|---|
| glyphs | 3,166 | 3,657 | **3,699** | 3,783 | 3,699 |
| lookups (top-level) | 137 (28) | 143 (34) | **143 (34)** | 143 (34) | 143 (34) |
| subtables | 641 | 1,552 | **1,556** | 1,564 | 1,556 |
| rules | 1,810 | 2,766 | **2,792** | 2,844 | 2,792 |
| GSUB bytes | 170,848 | 243,142 | **246,048** | 252,138 | 251,648 |
| TTF bytes | 332,012 | 419,320 | **424,028** | 433,728 | 429,628 |
| WOFF2 bytes | 36,240 | 49,704 | **49,836** (+37.5%) | 50,348 | 50,004 |
| feaLib compile | 0.74 s | 0.83 s | 1.04 s | 0.92 s | |

Strict K = 4: 3,699 glyphs, 1,559 subtables, GSUB 246,506 B, WOFF2 49,884 B (v2.1 Strict 171,288 /
36,624). New rules at K = 4: KDIV_CASCADE 409, KDIV_COPY 220, KDIV_QREAD 220, FILL_B 21, EXPAND 20,
RREAD 20; TAG +8, CONFIRM +9, PAD +48, ZEROS +7. Type 8 allows one rule per subtable, so the
subtable count is the Type 8 rule count; the sanitizer numbers below show that this is cheap.

### 6.2 Correctness (MEASURED, 0 failures everywhere)

| suite | K = 2 | K = 4 Regular | K = 4 Strict | K = 8 |
|---|---|---|---|---|
| `test_div_v2.py` random (80% with \|B\| ≥ 2) | 3,000 | 3,000 | 3,000 | 3,000 |
| every (\|A\|, \|B\|) pair × 3 | 120 | 240 | 240 | 480 |
| edges (B = 0 of every length, nines, powers of ten, A < B, A = 0, leading zeros, `100/07=`, `1000/001=`) | 44 | 70 | 70 | 122 |
| overflow (\|B\| = K+1, K+2; \|A\| = 21: no result) | 60 | 60 | 60 | 60 |
| several expressions per line, mixed with + − × | 300 | 300 | 300 | 300 |
| every B from 10 to min(10^K − 1, 9,999) behind a random 20-digit A and behind B−1, B, B+1 | 180 | 19,980 | 19,980 | 19,980 |
| exhaustive: A of 1..3 digits × B of 1..2 digits as typed (both signs for \|A\| ≤ 2) | 134,200 | 134,200 | 134,200 | 134,200 |
| guard contexts (22 left × 18 right × 5 divisions) | 1,980 | 1,980 | 1,980 | 1,980 |
| `ss02` on every multi-digit line above (remainder form, unchanged) | 6,059 | 8,483 | 8,483 | 8,776 |
| **total, all passing, 0 aborts** | **145,943** | **168,313** | **168,313** | **168,898** |
| whole `tests/test_harfbuzz.py` (all v2.1 suites incl. div-decimal, chains, guards, RT1/RT4/RT5, CLI, ss01, ss02 on every division) | | **148,378 / 148,378** | **148,423 / 148,423** | |
| CoreText (`test_coretext.py`, macOS 14.6; + grid lines and 250 random multi-digit divisions) | | 3,427 / 3,427, streams identical 3,418 / 3,418 | 3,427 / 3,427, 3,418 / 3,418 | 3,427 / 3,427 |
| six HarfBuzz versions 2.6.4 … 15.2.0 (`test_hb_versions.py`, incl. multi-digit length corners) | | 5,048 / 5,048 each | 5,092 / 5,092 each | 5,048 / 5,048 each |

Oracle: `testlib.Oracle` (Python big integers, `divmod`), extended for B of 1..K digits (one-digit
B: the v2.1 decimal; 2..K digits: `q r rem`, `r` omitted for remainder 0; B = 0: `E`).

### 6.3 Speed and growth (MEASURED, uharfbuzz 15.0.0 in process, median of 41 interleaved runs)

| line | v2.1 | K = 2 | **K = 4** | K = 8 |
|---|---|---|---|---|
| `1/1=` / `17/5=` / `22/7=` (one-digit path) | 12.9 / 20.3 / 21.8 µs | 12.8 / 20.0 / 21.5 | **12.8 / 20.1 / 21.4** | 13.0 / 20.4 / 21.7 |
| `1+1=` (control) | 211 µs | 212 | **212** | 212 |
| `1/10=` | no result | 68 µs, 18.2× | **94 µs, 21.0×** | 166 µs, 26.6× |
| `1000/37=` | no result | 196 µs, 20.4× | **306 µs, 25.9×** | 551 µs, 36.9× |
| `84/12=` | no result | 115 µs | **174 µs** | 317 µs |
| `12345678901234567890/77=` (widest growth) | no result | 932 µs, 22.8× | **1.50 ms, 31.3×** | 2.67 ms, 48.3× |
| `12345678901234567890/7777=` | | | **1.62 ms, 28.9×** | 2.82 ms |
| `12345678901234567890/77777777=` | | | | 3.06 ms, 38.6× |
| 10 × `1000/37=` in one line | | 1.91 ms | **3.03 ms** | 5.46 ms |
| 16 × 16 multiply (control, shipped) | 2.58 ms | 2.58 | 2.57 | 2.58 |

- One-digit division and every non-division line: unchanged within noise (the grid rules never
  match them).
- CoreText growth (MEASURED, `test_coretext.py`): worst `/` 31.29× (K = 4 Regular), 30.08× (K = 4
  Strict), 48.29× (K = 8), all under the 64× target; the worst line of the font stays `1+1=`
  at 48.25×. The build's formula (§5) matches the measured counts exactly.
- The widest K = 4 division (1.6 ms) is cheaper than the shipped 16 × 16 multiply (2.6 ms).

### 6.4 HarfBuzz op budgets and sanitizer (MEASURED)

Ops with the budget lifted (rt4probe binaries), share of that version's own default budget for the
line. "Worst grid line" is the worst of the named grid lines (`1/10=`, `1000/37=`, `84/12=`, the
widest, 10 × `1000/37=`); the script also ran 200 random divisions (|A| 1..20, |B| 1..4) and reports the
worst line of the whole font, given in brackets where it is not a grid line:

| | v2.1 | K = 2 | **K = 4** | K = 8 |
|---|---|---|---|---|
| 2.6.4, worst grid line | (worst line of the font 10.25%, a one-digit division) | 8.04% | **8.74%** (10 × `1000/37=`) | 10.15% |
| 3.4 / 8.0 / 11.0, worst grid line | | 0.50% | **0.55%** | 0.63% |
| 14.2.1, worst grid line | (worst of the font: 16 × 16 multiply 12.03%) | 6.78% | **10.92%** (10 × `1000/37=`); 10.67% widest | **24.26%** (`…/44=`, the new worst of the font) |
| 15.2.0, worst grid line | (worst: `1+1=` 1.04%) | 0.49% | **0.80%** | 1.66% |
| sanitizer, worst version (2.6.4), `test_hb_versions` | 8.06% | | **9.65%** (Regular and Strict) | 9.87% |

So at K = 4 no version's worst line changes (the grid stays under the shipped worst lines); at K = 8
the grid becomes the 14.2.1 worst line at 24%.

Packed lines (`measure_div_v2.py`, 1/10/100/400 copies up to 10,000 characters, on 2.6.4, 14.2.1,
15.2.0): every copy correct for K = 2, 4, 8, including 100 copies of the widest K = 8 division on
2.6.4. The v2.1 packed suite of `test_hb_versions` shows the same 2 blank `1+1=` lines on 2.6.4 for
v2.1 and the prototype (D38's 2.x buffer cap, fail-closed).

### 6.5 What display options (b)/(c) would cost: the fraction phases (MEASURED)

`--div-cost-phases 8` builds the grid with 8 extra phases of dividend 0 after the last integer phase
(left of it). FILL_B and CASCADE compute them, nothing reads them, so the shown result is unchanged
(`test_div_v2.py` random, lengths, edges, multi: 910/910 correct at K = 4). This measures the compute
part of (b)/(c); the period detection and display rods (§3.2, ~+10–12 lookups) are not built.

| | K = 2 | K = 2 + 8 phases | K = 4 | K = 4 + 8 phases |
|---|---|---|---|---|
| `1/10=` | 68 µs, 18.2× | 362 µs, **58.2×** | 94 µs, 21.0× | 601 µs, **77.0×** |
| `1000/37=` | 196 µs, 20.4× | 512 µs, 45.4× | 306 µs, 25.9× | 851 µs, 60.9× |
| `84/12=` | 115 µs | 423 µs, 52.5× | 174 µs | 699 µs, **69.8×** |
| widest (`…/77=`) | 932 µs, 22.8× | 1.25 ms, 31.1× | 1.50 ms, 31.3× | 2.05 ms, 43.0× |
| 14.2.1 worst grid share | 6.78% | 11.33% | 10.92% | 20.37% |
| 2.6.4 packed 100 × `1000/37=` | correct | correct | correct | **blank** (2.x buffer cap, fail-closed) |
| GSUB / WOFF2 | 243,142 / 49,704 | 247,142 / 49,192 | 246,048 / 49,836 | 251,648 / 50,004 |

So (b)/(c) at K = 4 break the 64× CoreText growth target for every short division (77×; still under
the 128× cap) and make `1/10=` 6.4× slower; at K = 2 the growth stays under 64× (58×). The bytes
are not the issue (+4–5 KB GSUB).

### 6.6 Abort safety (MEASURED)

uharfbuzz 15.0 forced-abort sweep (`test_abort_safety.py --font/--display`: burner passes, the abort
moved back through every lookup; the corpus gains 10 grid lines; plain and `ss02`):

| | aborted shapings | correct | no result | partial | WRONG |
|---|---|---|---|---|---|
| K = 4 Regular | 7,909 | 168 | 7,704 | 37 | **0** |
| K = 4 Strict | 7,811 | 153 | 7,621 | 37 | **0** |

Abort hits per new lookup (Regular): KDIV_COPY 370, KDIV_FILL_B 520, KDIV_CASCADE 538, KDIV_QREAD 478,
KDIV_RREAD 318; ZEROS 272, SEAL 318, REVEAL 43.

Engine sweeps (`test_abort_engines.py`, rt4probe 2.6.4 / 14.2.1 / 15.2.0, every op of SEAL and REVEAL,
24 samples in every other charging lookup; plain and `ss02`):

| K = 4 | 2.6.4 | 14.2.1 | 15.2.0 | WRONG |
|---|---|---|---|---|
| Regular, plain | 5,778 cuts | 28,045 | 34,169 (11,941 pending) | **0** |
| Regular, `ss02` | 2,190 | 7,470 | 9,100 (2,471 pending) | **0** |
| Strict, plain | 6,035 | 29,408 | 35,503 (13,022 pending) | **0** |
| Strict, `ss02` | 2,208 | 7,542 | 9,194 (2,475 pending) | **0** |

Pending blocks only on 15.2.0, as D51 requires. Every charging lookup was hit (the script fails on an
unhit one).

**Finding (MEASURED, fixed):** the first K = 4 build drew the sealed empty glyph `hsNull` as a D51
block. The 15.2.0 sweep showed **520 WRONG** (plain) and **490** (`ss02`) in Regular, e.g. `1/10=`
cut inside REVEAL showed `▮▮▮▮▮1`: five blocks and the true last digit, for the three-character
result `0r1`. Blocks are not digits, but the block count made it read as a six-character result; the
judge (D51) counts that as WRONG. `hsNull` now draws nothing (§1.4); with the GSUB unchanged the same
sweep gives 0 WRONG. Lesson for the D51 family: a sealed glyph must draw a block if and only if its
revealed form draws a character.

## 7. Verdict

**ADOPT WITH CHANGES, display option (a), K = 4.**

- **Feasible on the v2.1 engine, and cheap where it matters.** `1000/37=27r1` works; every one-digit
  division, `ss02`, chain and guard behaves exactly as in v2.1 (148,378 / 148,423 regression lines,
  one-digit timings unchanged). 0 wrong in 651,467 `test_div_v2` lines over K = 2, 4, 8 and both
  styles, 0 WRONG in 15,720 uharfbuzz and 176,642 engine budget cuts (K = 4, both styles, plain and
  `ss02`).
- **K = 4** keeps every budget with headroom and changes no version's worst line: growth 31.3× (64×
  target), 14.2.1 10.9%, 2.6.4 8.7%, sanitizer 9.65% (25% limit), widest 1.6 ms (< the shipped 16 × 16
  multiply). **K = 8 also passes everything** (48.3×, 24.3% on 14.2.1, 3.1 ms) but becomes the 14.2.1
  worst line of the font. Largest K inside the 64× growth target: K = 11 (ESTIMATE from the measured
  formula (343 + 102K) / 24 for the widest line; 14.2.1 share ~33%, linear ESTIMATE from K = 4 and 8).
- **Display: recommend (a)** (`q r rem` for a divisor of 2..K digits, the v2.1 decimal for one digit,
  remainder form for everything under `ss02`). It is exact, never lossy, needs no new display
  machinery, and matches `ss02` and v2.0. Trade-off: two conventions on one page (`17/5=3.4`,
  `17/50=0r17`). The rule the user has to learn: "a one-digit divisor gives the decimal".
  - **(b) is the better display** (exact decimal wherever it fits, which covers 62% / 23% / 5% of
    random divisions for |B| = 2 / 3 / 4), but at K = 4 its fraction phases alone put every short
    division at 70–77× growth (over the 64× target) and make `1/10=` 6.4× slower (MEASURED, §6.5);
    it needs ~10–12 more lookups for period detection and display (ESTIMATE, not built) and shows
    two forms for look-alike divisions (`1000/37=27.0̅2̅7̅`, `1000/38=26r12`). **(b) at K = 2** fits
    the targets (58×) if the user prefers decimals over a longer divisor.
  - **(c)** costs the same as (b) and shows a marked, cut decimal for ~95% of 4-digit divisions:
    not recommended.
- **Changes needed before it can ship** (not done here, by design: the brief asks for a prototype):
  1. The user's display decision (a / b at K = 2).
  2. Fold the flag into the default build; update `test_invariants` (top-level lookup list, the
     zero-advance allow-list gains `hNull`/`hsNull`/`resNull`, the D51 family gains `hsNull` as a
     glyph that draws nothing), `test_coverage` (new reachability claims, e.g. `hsNull` never ends a
     result), the outline decoder and the explainer/README; then `run_all.sh` incl. browsers.
  3. Merge with `v3-tiers` (D56): both touch TAG/CONFIRM/PAD classes and the top-level lookup list
     (both insert before LOCAL; the tools already read the list from the display map).
- **Open risks.** (1) WOFF2 +37.5% (36.2 → 49.8 KB) and GSUB +44%, mostly the 409-rule CASCADE and
  the 220-rule COPY/QREAD: the largest single size increase since v1. (2) A division result inside a
  chain (`1000/37+1=`) stays undefined, as in v2.1. (3) The D38 packed-line cap on 2.x: fine up to K
  = 8 in our packed lines, but the margin shrinks with K. (4) Only uharfbuzz 15.0 and the six probe
  builds were measured; DirectWrite and browsers were not run for the prototype (CoreText was).

## 8. Draft decision-log entry (D58)

## D58. v3: division by a multi-digit divisor (grid, K = 4), remainder form for |B| ≥ 2
- **Before (v2.1):** `/` and `÷` take a one-digit divisor; `1000/37=` shows nothing.
- **After (prototype on `v3-div`, behind `--div-digits K`; default build byte-identical):**
  - A of 1..20 digits ÷ B of 2..K digits (leading zeros allowed) runs the non-restoring long-division
    grid of v3-research §1 on the v2.1 engine: 6 new lookups (KDIV_COPY, EXPAND, FILL_B, CASCADE,
    QREAD, RREAD) between MUL_READ and LOCAL; TAG/CONFIRM/PAD/ZEROS extended with a separate `kd*`
    glyph family; SEAL/REVEAL rules unchanged.
  - Display (pending the user's decision; recommended): `q r rem` (`1000/37=27r1`, `84/12=7`,
    `1/10=0r1`); B = 0 → `E`; |B| > K → no result; one-digit B keeps the D55 decimal; `ss02` shows the
    remainder form for all divisions.
  - New empty result glyph `hNull`/`hsNull`/`resNull` for leading remainder zeros after `r`, so a
    result stays one run for SEAL and REVEAL. All three draw nothing: drawn as a D51 block, the sealed
    form made a cut `0r1` show `▮▮▮▮▮1` (520 WRONG on 15.2.0). **Rule:** a sealed glyph draws a block
    if and only if its revealed form draws a character.
- **Evidence (K = 4 unless noted, MEASURED):** `test_div_v2` 168,313 lines per style (exhaustive
  |A| ≤ 3 × |B| ≤ 2, every B 10..9,999, guard contexts, `ss02`), 145,943 at K = 2, 168,898 at K = 8,
  0 failures; `test_harfbuzz` 148,378 / 148,423; CoreText 3,427 / 3,427 per style, streams identical;
  six versions 5,048 / 5,092 each; uharfbuzz forced aborts 7,909 / 7,811, 0 WRONG; engine sweeps
  (2.6.4, 14.2.1, 15.2.0, plain and `ss02`) 86,752 / 89,890 cuts, 0 WRONG, pending only on 15.2.0.
- **Cost (Regular, v2.1 → K = 4):** glyphs 3,166 → 3,699; lookups 137 → 143; rules 1,810 → 2,792;
  GSUB 170,848 → 246,048 B; WOFF2 36,240 → 49,836 B. `1000/37=` 306 µs, widest 1.6 ms; growth ≤ 31.3×;
  14.2.1 ≤ 10.9%; sanitizer 9.65%. One-digit division and all other lines unchanged.
- **Display options not taken:** exact decimal when it fits (b) and long division to 8 digits with a
  cut marker (c) need 8 fraction phases per division: 77× growth for `1/10=` at K = 4 (MEASURED),
  6.4× slower; (b) fits the 64× target only at K = 2 (58×).
- **Status:** PROPOSED (prototype); display to be decided with the user; not merged.
