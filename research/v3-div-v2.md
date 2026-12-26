# v3 item 2.1 on the v2.1 engine: division by a multi-digit divisor

Branch `v3-div` (from main = v2.1, D55, b2920fe + explainer 06c42cb). Status: **in the v3.0 fonts with K = 2
(merged onto `v3-rc`, §11; D58 draft)**; before the merge: design + prototype of display option (c) behind a
build flag (§1, §3, §4; measured in §6). The user chose display option (c)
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
K is the largest that keeps the worst growth ≤ 64× (`docs/invariants.md` target).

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
- **Lookups**: 18 new top-level lookups between MUL_READ and LOCAL (KDIV_COPY, EXPAND, FILL_B, CASCADE,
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
  sign-context, answer-guard, noise, RT1/RT4/RT5 suites passes on the K = 2 fonts of option (c)
  (and passed on the K = 4 fonts of option (a)), and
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
Type 8 passes (TAG, the seventeen grid Type 8 passes, REVEAL), KDIV_FORM (Type 1) and the context-free
Type 2 rules (PAD, KDIV_EXPAND) are direct and never charged there. MEASURED (§6.6, and RT6-B B8 on
the option (a) build): on 2.6.4 only CONFIRM, ZEROS and SEAL are ever hit among the division lookups;
on 14.2.1 every grid Type 8 pass is hit but KDIV_EXPAND never is. Rows marked "unreachable by op
budget" can only be stopped by the output cap (max_len), handled in §4.1 item 4.

| cut inside | ≤ 11.x | 12.0 – 15.1 | ≥ 15.2 |
|---|---|---|---|
| TAG (8) | not charged | runs to the end | tags draw as the typed characters; nothing later runs → typed text only |
| CONFIRM (6) | a refused call can leave a tag unconfirmed or unreverted; every later nested call is refused too (ZEROS, SEAL), so nothing is sealed; the grid passes (direct) run on what exists and write hidden glyphs only → typed text | the pass stops, no later forward pass runs (PAD, EXPAND, ZEROS, SEAL); the Type 8 passes run on what exists, hidden; no SEAL, so no END and nothing sealed → typed text | typed text only |
| KDIV_FORM (1, `ss02`), PAD (2) | **unreachable by op budget** (direct); max_len only (§4.1 item 4) | **unreachable by op budget** (0 hits on 14.2.1, §6.6); max_len only | typed text plus hidden glyphs → typed text (PAD 72–209 hits per sweep on 15.2.0) |
| KDIV_COPY / FILL_B / CASCADE / QREAD / RREAD / EQ0–8 / DECIDE / STATUS / FREAD (8) | **unreachable by op budget** (0 hits in the 2.6.4 sweeps, §6.6); max_len only | the budget can run out inside them (360 hits each on 14.2.1, §6.6): the pass still runs to the end, every later forward pass (ZEROS, SEAL) is skipped → typed text | hidden glyphs only; nothing later runs → typed text |
| KDIV_EXPAND (2) | **unreachable by op budget**; max_len only | **unreachable by op budget** (0 hits on 14.2.1, §6.6; RT6-B B8); max_len only | hidden glyphs only → typed text (88–183 hits per sweep on 15.2.0) |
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
   expression shows its typed text. CoreText skips every later lookup past 128× growth (`docs/invariants.md`),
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
lookup incl. the eighteen grid lookups) and the engine sweeps on 2.6.4, 14.2.1 and 15.2.0 with the
rt4probe binaries (every op of SEAL and REVEAL, sampled ops in every other lookup), plain and `ss02`;
the judge expects the marker's pending form `⋯` (never a block) at the marker's position.

## 5. Cost estimate (before measuring)

ESTIMATE from the layout and the option (a) build (§9): +19 top-level lookups (+13 over (a)); ~+600 glyphs at
K = 2 (cell states, summaries, decisions, holders, rods, new result glyphs: +~110 over (a));
the EQ passes are the bulk of the new rules (8 × 10K + small, ~200 at K = 2); FREAD 8 × 22 + 4
(~180); per shaping, every grid division carries (|A| + 8) phases through 17 Type 8 passes, so
`1/10=` should cost about what the first round's fraction-phase experiment cost (362 µs at K = 2)
plus ~30% for the ten comparison and display passes. Growth (the build's formula, exact):
`1/10=` (3N + 46K + 146) / 5; widest (20 digits / |B| = 2) (3N + 46K + 146 + 19 × (5K+15) − 19) / 24.

## 6. Results

Prototype: `glyphcalc/src/div_grid.py` (all grid glyphs and rules) plus hooks in `gsub_program.py`,
`glyph_inventory.py`, `glyph_outlines.py`, `build_font.py` and `constants.py`, all behind `--div-digits K`.
Test tools: `research/artifacts/v3/div-v2/test_div_v2.py` (correctness against the Oracle **and** an
independent check of every single grid division: exact fraction value by `fractions.Fraction`, the
digits by schoolbook long division, the bar exactly over the first repeat, the marker exactly when
pre-period + period > 8), `measure_div_v2.py` (time, growth, ops, packed lines, packed-line limit). The
shipped test scripts take the prototype's K and lookup list from its display map; `testlib.Oracle`
knows the (c) display (`cut_decimal_quotient`: exact when μ + λ ≤ 8, else 8 truncated digits + `…`).
Reports: `research/artifacts/v3/div-v2/results/c/` (option (a): `results/`).

Build: `SOURCE_DATE_EPOCH=1798000000 python3 src/build_font.py --boundary loose|strict [--colr]
--div-digits K --output-dir DIR`. Machine shared with other agents (load average 23–34 during the
timing runs: absolute times are noisy, ratios between fonts measured interleaved are not); at most 3
of this branch's processes at a time.

### 6.1 Size and default build (MEASURED, build statistics)

Default build with the flag off (all three styles, one `build_font.py` call): Regular, Strict and LCD
TTFs md5-identical to the committed v2.1 fonts (`a068b1c4…`, `7aed02e2…`, `c8f14a01…`), WOFF2
`cc70d0f4…`, `2dce4e2c…`, `09d3d534…`. With the flag, all three styles build (the LCD build failed
on the option (a) build, RT6-B B4: `resNull` has no outline and got a COLR layer named ""; empty result
glyphs now get no layers; `resBar0`/`resBar9` light their bar, `resCut` lights `…`).

| Regular | v2.1 (main) | **K = 2** | K = 3 | K = 4 | (a) K = 4 |
|---|---|---|---|---|---|
| glyphs | 3,166 | **3,761** | 3,782 | 3,803 | 3,699 |
| lookups total (top-level) | 137 (28) | **156 (47)** | 156 (47) | 156 (47) | 143 (34) |
| subtables | 641 | **1,948** | 2,040 | 2,132 | 1,556 |
| rules | 1,810 | **3,163** | | | 2,792 |
| GSUB bytes | 170,848 | **283,932** | 295,322 | 307,456 | 246,048 |
| TTF bytes | 332,012 | **463,176** | 475,472 | 488,504 | 424,028 |
| WOFF2 bytes | 36,240 | **55,684** (+53.7%) | 57,028 | 58,896 | 49,836 |
| feaLib compile | 0.74 s | 1.19 s | | | 1.04 s |

Strict K = 2: 1,951 subtables, GSUB 284,390 B, WOFF2 55,740 B. LCD K = 2 / 3 / 4: WOFF2 55,712 /
57,004 / 58,944 B, 33 COLR result glyphs (v2.1: 30). Longest grid rule (backtrack + input + lookahead):
59 glyphs (FREAD's marker rod, 2N + 2F + 3); the EQ8 rules 8(K+3)+1 = 41 / 49 / 57.

### 6.2 Correctness (MEASURED, 0 failures everywhere)

| suite | K = 2 Regular | K = 2 Strict | K = 3 | K = 4 |
|---|---|---|---|---|
| `test_div_v2.py` random (80% with \|B\| ≥ 2, \|A\| 1..20) | 3,000 | 3,000 | 1,000 | 1,000 |
| every (\|A\|, \|B\|) pair × 3 | 120 | 120 | 180 | 240 |
| edges (B = 0 of every length, nines, powers of ten, A < B, A = 0, leading zeros) | 44 | 44 | 57 | 70 |
| overflow (\|B\| = K+1, K+2; \|A\| = 21: no result) | 60 | 60 | 60 | 60 |
| several expressions per line, mixed with + − × | 300 | 300 | 300 | 300 |
| every B from 10 to min(10^K − 1, 9,999) behind a random 20-digit A, B−1, B, B+1 | 180 | 180 | 1,980 | 19,980 |
| **exhaustive: A of 1..3 digits × B of 1..2 digits as typed** (both signs for \|A\| ≤ 2) | 134,200 | 134,200 | 134,200 | 134,200 |
| guard contexts (22 left × 18 right × 5 divisions) | 1,980 | 1,980 | 1,980 | 1,980 |
| `ss02` on every multi-digit line above (remainder form) | 6,059 | 6,059 | 7,183 | 7,269 |
| **total, all passing, 0 aborts** | **145,943** | **145,943** | **146,940** | **165,099** |
| of which independent property checks (single grid divisions) | 124,716 | 124,712 | 124,977 | 143,019 |
| whole `tests/test_harfbuzz.py` (all v2.1 suites, ss01, ss02 on every division) | **148,378 / 148,378** | **148,423 / 148,423** | | |
| CoreText (`test_coretext.py`, macOS 14.6; grid lines, 250 random multi-digit divisions) | 3,432 / 3,432, streams identical 3,423 / 3,423 | 3,432 / 3,432, 3,423 / 3,423 | 3,432 / 3,432, 3,423 / 3,423 | 3,432 / 3,432, 3,423 / 3,423 |
| six HarfBuzz versions 2.6.4 … 15.2.0 (`test_hb_versions.py`) | 5,024 / 5,024 each | 5,068 / 5,068 each | 5,048 / 5,048 each | 5,048 / 5,048 each |
| LCD (`test_div_v2.py` without exhaustive/every-b, 500 random) | 5,282 / 5,282 | | 5,874 / 5,874 | 6,026 / 6,026 |

Requirement 2 (no marker on an exact result, a bar only over a true repetend) is checked by the
exhaustive suite (122,000 single grid divisions, both via the Oracle and the property check) and by
random samples up to 20-digit A and 4-digit B (the property check covers every single division of
the random, lengths, edges and every-b suites). Mutation check of the property check (12 hand-made
wrong displays: a missing marker, a marker on an exact result, a wrong last cut digit, a bar one digit
too long or too short, a repetend written twice, `7.0` for `7`, a marker inside a result): all
flagged; the 8 right displays pass.

### 6.3 Speed and growth (MEASURED, uharfbuzz 15.0.0 in process, median of 41 interleaved runs)

| line | v2.1 | **K = 2** | K = 3 | K = 4 |
|---|---|---|---|---|
| `1/1=` / `17/5=` / `22/7=` (one-digit path) | 15.6 / 25.1 / 28.0 µs | **15.4 / 24.9 / 27.8** | 15.3 / 24.9 / 27.9 | 15.3 / 24.8 / 27.8 |
| `1+1=` (control) | 253 µs, 48.25× | **254, 48.25×** | 254 | 254 |
| `1/10=` (shortest: worst growth) | no result | **596 µs, 59.6×** | 785 µs, **68.8×** | 997 µs, **78.0×** |
| `1/97=` (cut) / `1/12=` | no result | **599 / 614 µs, 59.6×** | 802 / 804 µs, 68.8× | 1,009 / 1,005 µs, 78.0× |
| `1000/37=` | no result | **772 µs, 46.3×** | 1,017 µs, 53.9× | 1,274 µs, 61.5× |
| `84/12=` | no result | **671 µs, 53.7×** | 884 µs, 62.2× | 1,115 µs, **70.7×** |
| `1/256=` / `1/7777=` | | | 801 µs, 57.3× / | 1,001 µs, 65.0× / 1,697 µs, 55.7× |
| 20 digits / 2 digits (widest) | no result | **1.71 ms, 31.4×** | 2.24 ms, 37.3× | 2.79 ms, 43.2× |
| 20 digits / 4 digits | | | | 4.42 ms, 39.9× |
| 10 × `1000/37=` / 10 × `1/97=` in one line | | **10.9 / 9.0 ms** | 15.2 / 11.4 ms | 17.6 / 12.2 ms |
| 16 × 16 multiply (control, shipped) | 3.09 ms | 3.11 | 3.10 | 3.08 |

- **Growth** (glyphs out / characters in) is worst for the shortest division, `1/10=`: the 8 fraction
  phases are there whatever the value. **K = 2: 59.6×, the only K under the 64× target**; K = 3
  68.8×, K = 4 78.0× (both under the 128× CoreText cap). CoreText's own count (`test_coretext.py`)
  agrees: worst `/` line 59.6× (K = 2 Regular), 49.83× (K = 2 Strict, `=9/99=`), 68.8× (K = 3),
  78.0× (K = 4). The build's formula matches every measured count.
- One-digit division and every non-division line: unchanged within noise.
- A grid division costs 0.6–1.7 ms at K = 2 (4–9× option (a)'s K = 2, measured under a different
  load): the price of 8 more phases through 17 Type 8 passes. Ten on one line take 9–11 ms.

### 6.4 HarfBuzz op budgets, sanitizer, packed lines (MEASURED)

Ops with the budget lifted (rt4probe binaries), share of that version's default budget for the line;
worst line among the named lines and 200 random divisions (|A| 1..20, |B| 1..4):

| | v2.1 | **K = 2** | K = 3 | K = 4 |
|---|---|---|---|---|
| 2.6.4 (worst) | 10.25% (`331587661263/4=`) | **11.34%** (10 × `1/97=`) | 11.34% | 11.34% |
| 3.4 / 8.0 / 11.0 (worst) | 0.64% | **0.71%** | 0.71% | 0.71% |
| **14.2.1** (worst) | 12.03% (16 × 16 multiply) | **21.91%** (10 × `1/97=`; `1/10=` 14.1%) | **30.14%** (20-digit / 3-digit) | **41.55%** (20-digit / 3-digit; `1/10=` 29.6%) |
| 15.2.0 (worst) | 1.04% (`1+1=`) | **2.24%** (`84/12=`) | 3.42% | 4.83% |
| sanitizer, worst version (2.6.4), `test_hb_versions` | 8.06% | **11.16%** (Regular and Strict) | 11.51% | 11.95% |

So the grid becomes the 14.2.1 worst line of the font at every K (21.9% at K = 2, about twice v2.1's
worst; the budget is 100%); the sanitizer stays far under its 25% limit.

**Packed lines and the 2.x output cap** (`measure_div_v2.py`, one driver process per line, i.e. a
fresh HarfBuzz buffer; see the note below): 14.2.1 and 15.2.0 compute every packed line (1, 10, 100,
400 copies, up to 10,000 characters) for K = 2, 3, 4. HarfBuzz 2.6.4 caps a line's output at
max(32 × length, 8,192) glyphs (D38); a grid division at K = 2 grows 31–60×, so a line of many
short divisions passes the cap and shows **nothing** (fail-closed, the whole line):

| K = 2, 2.6.4, n copies on one line, n = 1..80 | first blank | correct / blank of 80 | WRONG |
|---|---|---|---|
| `1/97= ` (cut decimal) | **28** | 27 / 53 | 0 |
| `1/10= ` | **28** | 27 / 53 | 0 |
| `1000/37= ` | **23** | 46 / 34 | 0 |
| `12345678901234567890/77= ` (31.4× < 32×) | never | 80 / 0 | 0 |

Above the first blank, some counts compute again (`1000/37=`: 24 of the 58 counts above 22): 2.x
checks the cap only when it has to grow the buffer, and it grows in 1.5× steps, so a line needing up
to ~1.5× the cap can pass. Packed lines at K = 3 / 4 on 2.6.4 blank earlier (K = 4: 10 × the widest
division is blank). v2.1 has the same class (`1+1=` at 48.25×: 2 of the 172 packed lines of
`test_hb_versions` are blank on 2.6.4 for v2.1 and for every K here). 14.2.1 and later have a
512× / 65,536-glyph cap: no packed line reaches it.

**Measurement note (RT6-B B5).** The version driver shapes all its lines with one buffer. Because 2.x
checks the cap only when the buffer grows, a line shaped after a longer one can pass the cap that it
hits in a fresh buffer. The option (a) note reported "100 copies of the widest K = 8 division on 2.6.4:
correct" from such a batch; in a fresh buffer the K = 8 line is blank from 8 copies (RT6-B; corrected
in §9). `measure_div_v2.py` now shapes every packed and limit line in its own process, the
conservative bound. Real applications may reuse buffers, so on 2.x the same line can be blank in one
app and correct in another; both are fail-closed.

### 6.5 Abort safety (MEASURED, K = 2)

uharfbuzz 15.0 forced-abort sweep (`test_abort_safety.py --font/--display`: burner passes, the abort
moved back through every lookup; corpus with 14 grid lines incl. `1/97=`, `1/81=`, `1/12=`, `17/50=`
and a line of three cut and repeating divisions; plain and `ss02`):

| K = 2 | aborted shapings | correct | no result | partial | pending | WRONG |
|---|---|---|---|---|---|---|
| Regular | 14,568 | 170 | 14,357 | 41 | 0 | **0** |
| Strict | 14,373 | 161 | 14,171 | 41 | 0 | **0** |

Every grid lookup was hit (Regular: KDIV_COPY 644, FILL_B 958, CASCADE 960, QREAD 784, RREAD 116, EQ0
123, EQ1–EQ8 207–722, DECIDE 200, STATUS 334, FREAD 352). "Partial": a line of several expressions
where some show their full result and the others nothing.

Engine sweeps (`test_abort_engines.py`, rt4probe 2.6.4 / 14.2.1 / 15.2.0, every op of SEAL and REVEAL,
24 samples in every other charging lookup; plain and `ss02`). The judge accepts a cut decimal's
pending form only with the marker drawn as `⋯` or `…` at its place; digits without it are WRONG:

| K = 2 cuts | 2.6.4 | 14.2.1 | 15.2.0 (pending) | WRONG |
|---|---|---|---|---|
| Regular, plain | 5,961 | 33,304 | 40,798 (12,406) | **0** |
| Regular, `ss02` | 2,384 | 12,577 | 15,307 (2,778) | **0** |
| Strict, plain | 6,228 | 34,697 | 42,147 (13,482) | **0** |
| Strict, `ss02` | 2,412 | 12,679 | 15,420 (2,779) | **0** |

Lookups hit (B8): on 2.6.4 only CONFIRM, ZEROS and SEAL among the division lookups; on 14.2.1 TAG,
CONFIRM, ZEROS, SEAL, REVEAL and every grid Type 8 pass (266–360 each), never PAD or KDIV_EXPAND; on
15.2.0 every lookup incl. PAD (72–209) and KDIV_EXPAND (88–183).

Every budget of single lines on 15.2.0 (`sweep152.py`, Regular): `1/97=` 5,665 budgets → 5,570 no
result, 75 pending, 21 correct, 0 WRONG; `1000/37=` 7,862 budgets → 7,786 / 50 / 26, 0 WRONG. Every
pending `1/97=` is either blocks only (1–10, a SEAL cut) or blocks followed by the true tail, which
always ends in `…` (a REVEAL cut, e.g. `1/97=▮▮▮1030927…`, `1/97=▮.01030927…`). The marker's sealed form `⋯` never
appeared (it is the END, §4.1).

## 7. Verdict

**K = 2** for display option (c): the largest K whose worst growth stays ≤ 64× (59.6×; K = 3 68.8×,
K = 4 78.0×, MEASURED by CoreText and HarfBuzz).

- **Works, and fail-closed.** `1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`, `1/97=0.01030927…`,
  `84/12=7`, `5/00=E`; `ss02` `1000/37=27r1`; one-digit divisions unchanged (D55). 0 failures in
  603,925 `test_div_v2` lines (K = 2, 3, 4, both styles at K = 2; + 17,182 on LCD) incl. 134,200
  exhaustive lines per font; the v2.1 regression (148,378 / 148,423), CoreText and six HarfBuzz
  versions pass; 0 WRONG in 28,941 uharfbuzz and 223,914 engine budget cuts (K = 2, both styles,
  plain and `ss02`).
- **Requirement 1 holds by construction and by measurement**: the marker is written first, is the
  END, and appears before any digit of a cut decimal on every cut (§4.1); 0 WRONG across all sweeps.
- **Cost (the reason for K = 2):** every grid division carries 8 fraction phases: growth 31–60×
  (v2.1's worst line is 48.25×), 0.6–1.7 ms per division (4–9× option (a) at K = 2), 14.2.1 worst
  line 21.9% (v2.1 12.0%), WOFF2 +54% (36.2 → 55.7 KB). On 2.6.4 a line with 23–28 or more short
  grid divisions is blank (fail-closed, D38; 22 `1000/37=` or 27 `1/97=` on one line still compute).
- **K = 2 covers 62% of random 2-digit divisions exactly** and cuts the rest; 3- and 4-digit
  divisors show nothing, as in v2.1.
- **What could let K = 3 fit** (not built; ESTIMATE): sizing the slots and phases to |A| instead of
  N = 20 would remove the null slots and part of the A and quotient padding and bring `1/10=` at
  K = 3 from 344 to ~287–306 glyphs (57–61×); dropping the fraction phases' dividend glyphs saves 8.
  Both need a restructure of PAD/EXPAND and new tests; option (a) at K = 4 (21×) remains the cheap
  alternative.
- **Changes needed before it can ship** (not done here, by design):
  1. Fold the flag into the default build; update `test_invariants` (top-level lookup list, the
     zero-advance allow-list gains `hNull`/`hsNull`/`resNull` and the new `kd*` helpers, the D51
     family gains `hsBar0`/`hsBar9`/`hsCut` and `hsNull` as a glyph that draws nothing),
     `test_coverage` (e.g. `hsCut` never drawn, `resCut` always the END), the outline decoder (done
     here for `pendingCut`), the explainer and README (the `…` rule); then `run_all.sh` incl. browsers
     and DirectWrite.
  2. Merge with `v3-tiers` (D56): both touch TAG/CONFIRM/PAD classes and the top-level lookup list.
- **Open risks.**
  1. **Dates and fractions with a 2-digit second part compute (RT6-B B3, policy).** v2.1's rule
     (`12/5=` computes) now reaches, MEASURED at K = 2: `12/25=` → `0.48`, `12/25= Christmas` →
     `0.48 Christmas`, `31/12=` → `2.583̅`, `3/16= inch` → `0.1875 inch`, `16/10=` → `1.6`, `8/10= good`
     → `0.8 good`, `12/34=won` → `0.35294117…won`, `km/h 12/34=` → `0.35294117…`, `1000/37=>` →
     `27.0̅2̅7̅>`. `99/100=` and `1/100=` do not compute at K = 2 (3-digit B). Not computing (RT6-B,
     same as v2.1, `2024/12/24=` and `100/25=4` rechecked at K = 2): `2024/12/24=`,
     `24/12/2024 =`, `12/24/2024=`, `1/1/2025=`, `a/b/12/34=`, URLs, paths, versions, IPs, `x/24=`,
     `1.2/10=`, `1,000/25=`, `12:00/30=`, `0x10/16=`, written answers (`100/25=4`, `= 4`, `=(4)` …),
     full-width or look-alike slashes. No font-side rule separates `12/25=` from `84/12=`; the
     coordinator is raising it with the user.
  2. **Run splits and the keycap inside A (RT6-B B1, B2; pre-existing).** A ZWSP, NBSP or SHY inside A
     (Firefox, WebKit) or U+20E3 after a digit starts a new A (`1`+ZWSP+`000/37=` → `…=0`); v2.1 does
     the same for one-digit B; the grid widens the reach to 2-digit B. On the v3 fix list (cover
     U+20E3/U+FE0F as inert).
  3. **2.x packed lines** blank from 23–28 short divisions per line (fail-closed, §6.4); the threshold
     depends on the application's buffer reuse.
  4. **14.2.1 budget**: the grid is the new worst line (21.9%); a grid line inside a long document on
     14.2.1 has less headroom than v2.1 had.
  5. Size: WOFF2 +54%, the largest increase so far.
  6. Only uharfbuzz 15.0, six probe builds and CoreText were run; browsers and DirectWrite were not.

## 8. Draft decision-log entry (D58)

## D58. v3: division by a multi-digit divisor (grid, K = 2), long division to 8 fraction digits with a cut marker
- **Before (v2.1):** `/` and `÷` take a one-digit divisor; `1000/37=` shows nothing.
- **After (prototype on `v3-div`, behind `--div-digits K`; default build byte-identical):**
  - A of 1..20 digits ÷ B of 2..K digits (leading zeros allowed) runs the non-restoring long-division
    grid on the v2.1 engine, with 8 fraction phases (dividend 0) after the integer phases.
  - Display (user decision, option (c)): if the remainder repeats or reaches 0 within 8 fraction
    digits (pre-period + period ≤ 8), the exact decimal with the bar over the repetend
    (`1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`, `84/12=7`); otherwise the first 8 digits,
    truncated, and the cut marker `…` (`1/97=0.01030927…`). B = 0 → `E`; |B| > K → no result;
    one-digit B keeps D55; `ss02` shows `q r rem` for every division (`1000/37=27r1`).
  - 19 new top-level lookups: KDIV_COPY, EXPAND, FILL_B, CASCADE, QREAD, RREAD, EQ0–EQ8, DECIDE, STATUS, FREAD
    between MUL_READ and LOCAL; KDIV_FORM (`ss02` only, after CONFIRM). Remainder comparisons run in a
    mark-filtered view (final-row cells are GDEF marks; `UseMarkFilteringSet`), so every rule spells
    out its exact context, ≤ 59 glyphs. SEAL and REVEAL rules unchanged.
  - New result glyphs: barred 0 and 9; the marker `hCut`/`hsCut`/`resCut` (`…` with the underline;
    sealed: three small squares, not a digit block, not a point); the empty `hNull` (`ss02`).
  - **Abort rule:** FREAD writes the marker first (fail-safe: blank only when phase 8 proves an end),
    so it is the last result glyph and SEAL's END; no cut can show a digit of a cut decimal without
    the marker. **Rule (D51 family):** a sealed glyph draws a block iff its revealed form draws a
    character; the marker's sealed form must not read as a digit or a point.
  - **K = 2 by measurement:** worst growth (`1/10=`) 59.6× at K = 2, 68.8× at K = 3, 78.0× at K = 4
    (target 64×, cap 128×).
- **Evidence (K = 2 unless noted, MEASURED):** `test_div_v2` 145,943 lines per style (exhaustive
  |A| ≤ 3 × |B| ≤ 2, independent property check of every single division), 146,940 at K = 3, 165,099
  at K = 4, 0 failures; `test_harfbuzz` 148,378 / 148,423; CoreText 3,432 / 3,432 per style (K = 2, 3,
  4), streams identical; six versions 5,024 / 5,068 each; LCD at K = 2, 3, 4; uharfbuzz forced aborts
  14,568 / 14,373, 0 WRONG; engine sweeps (2.6.4, 14.2.1, 15.2.0, plain and `ss02`) 223,914 cuts,
  0 WRONG, pending only on 15.2.0.
- **Cost (Regular, v2.1 → K = 2):** glyphs 3,166 → 3,761; lookups 137 → 156; GSUB 170,848 → 283,932 B;
  WOFF2 36,240 → 55,684 B. Grid division 0.6–1.7 ms; growth ≤ 59.6×; 14.2.1 ≤ 21.9% (new worst line);
  sanitizer 11.16%. 2.6.4: a line of 23–28 or more short grid divisions is blank (D38, fail-closed).
- **Options not taken:** (a) `q r rem` for |B| ≥ 2 (built, K = 4, 21×, §9); (b) exact decimal or
  `q r rem` (two forms for look-alike divisions). K = 3 and 4 under (c) break the 64× target.
- **Open:** `12/25=` and similar dates compute (policy, with the user); run splits inside A (v3 fix
  list).
- **Status:** PROPOSED; merged onto `v3-rc` as the default of all three v3.0 fonts with K = 2 (§11:
  `run_all.sh --no-safari --parallel` ALL GREEN on the merged fonts). Not tagged; real Safari and DirectWrite not run.


## 9. History: the option (a) build (first round, superseded by (c))

The first round built display option (a) (`q r rem` for |B| = 2..K) behind the same flag, on commits
c5bbf2b … c3dc45b, and recommended it at K = 4. Its MEASURED results (details in git history of this
note and in `research/artifacts/v3/div-v2/results/*.json` without the `c/` prefix):

| option (a) | K = 2 | K = 4 | K = 8 |
|---|---|---|---|
| glyphs / lookups (Regular; v2.1: 3,166 / 137) | 3,657 / 143 | 3,699 / 143 | 3,783 / 143 |
| GSUB / WOFF2 bytes (v2.1: 170,848 / 36,240) | 243,142 / 49,704 | 246,048 / 49,836 | 252,138 / 50,348 |
| `test_div_v2` lines, 0 failures | 145,943 | 168,313 per style | 168,898 |
| growth `1/10=` / widest | 18.2× / 22.8× | 21.0× / 31.3× | 26.6× / 48.3× |
| time `1/10=` / `1000/37=` / widest (uharfbuzz 15.0) | 68 / 196 / 932 µs | 94 / 306 / 1,500 µs | 166 / 551 / 2,670 µs |
| 14.2.1 worst grid share | 6.78% | 10.92% | 24.26% |
| sanitizer (2.6.4) | | 9.65% | 9.87% |

At K = 4 (a) also passed `test_harfbuzz` (148,378 / 148,423), CoreText (3,427 / 3,427 per style), six
HarfBuzz versions, the uharfbuzz forced aborts (7,909 / 7,811, 0 WRONG) and the engine sweeps (86,752 /
89,890 cuts, 0 WRONG). The `hsNull` finding (§1.4) came from that build's 15.2.0 sweep. The first round
also measured the cost of the fraction phases alone (`--div-cost-phases 8`, now removed): `1/10=` 58.2×
/ 362 µs at K = 2, 77.0× / 601 µs at K = 4; 14.2.1 11.3% / 20.4%; 2.6.4 packed 100 × `1000/37=` blank at
K = 4 (fail-closed).


## 10. Ready for v3-rc: the shipped harness on the K = 2 build

After the coordinator accepted option (c) at K = 2, the shipped test harness was made aware of the grid
on `v3-div`, without merging into `v3-rc` yet. Main's default fonts are unchanged: byte-identical with
`SOURCE_DATE_EPOCH=1798000000` (TTF md5 Regular a068b1c4…, Strict 7aed02e2…, LCD c8f14a01…; MEASURED after
every change below).

### 10.1 How the K = 2 build is tested: a test tree

`research/artifacts/v3/div-v2/make_test_tree.sh DEST [K]` copies `glyphcalc/` (no reports, builds or
fonts) and sets `constants.DEFAULT_DIV_DIGITS = K` in the copy. `build_font.py` treats a K equal to
`DEFAULT_DIV_DIGITS` as the shipped build (shipped names, written to `fonts/`; only another K is a
`GlyphCalcDiv` prototype that needs `--output-dir`), so `run_all.sh` and every test run unchanged on the
K = 2 fonts. On `v3-rc` the same one-line change (`DEFAULT_DIV_DIGITS = 2`) is the switch.

### 10.2 Changes to the build (default build unchanged)

- **Result-glyph order.** The grid's result glyphs (`hNull`, `hBar0`, `hBar9`, `hCut` and their sealed and
  visible forms, `div_grid.result_family_entries`) now sit right after their v2.1 families in the
  inventory (hidden, sealed, visible), not at the end. So `HIDDEN_FINAL`, `SEALED_DIGIT` and
  `VISIBLE_FINAL` are one glyph-ID range each again (`test_invariants` check 5); every other `kd*` glyph
  is still appended after all shipped glyphs.

### 10.3 Tests made grid-aware (a default build gets exactly main's checks)

Every test reads the build's lookup list and K from its display map (`top_level_lookups`, `div_digits`),
the pattern `v3-qmark` used (d18fc48).

- **`test_invariants`**: expected lookup list, inner types and flags of the 19 grid lookups (the
  comparison views 0x14 with their mark filtering sets), GDEF classes, wildcard ID ranges, zero-advance
  and D51 pending glyphs (`hsBar0`, `hsBar9`, `hsCut`), LCD layer count, and a new check 0d (K in font
  and map agree; `hsCut` = pending cut + underbar at 600 units; `hsNull` draws nothing, advance 0). On
  main's fonts its output is byte-identical to main's `test_invariants` (318/318).
- **`test_coverage`**: the grid's lines and claims come from `tests/coverage_div.py`, a cell-level model
  of the grid (§10.4). The tracer now splits a run of several glyphs that a multiple substitution
  rewrote inside one cluster (KDIV_EXPAND's slots all carry the operator's cluster) by the lookup's
  defined sequences; a run whose first-glyph attribution is already a defined mapping is left alone, so
  main's observations do not change. `coverage_unreachable` takes the barred-digit claims from every
  divisor the build shows (at K = 2 no barred digit is "only last", so main's `hBar3`/`hBar6` claims
  drop out).
- **Outline decoder**: decodes `…` (resCut) inside the result, the sealed `⋯` (three squares), the barred
  0 and 9 and the empty `resNull`; a typed U+2026 has no underline and stays outside the result, like a
  typed digit. `test_outline_decoder` adds a "div grid" suite (exact, repeating, cut, B = 00, typed `…`
  before and after results, several on one line), each also under ss02, and the same lines on the subset
  fonts; every grid result glyph is decoded alone from its outline.
- **Browsers, PDF text, live typing**: option-(c) rows when the fonts in `fonts/` are a grid build
  (`1000/37=`, `1/97=`, `17/50=`, `84/12= 5/00=`, ss02 `1000/37=`, Strict `=1/97= =1000/37=`; PDF:
  the same plus Strict lines; live typing: `1000/37=`, `1/97=`, `17/50=` in every editor kind and the
  demo). `live_typing` takes `GLYPHCALC_TYPING_SCRATCH` (same text as `v3-qmark`).

### 10.4 The coverage model of the grid (`tests/coverage_div.py`)

A phase is a function of (B, the K+2-digit remainder window it reads, its dividend digit, whether its
correction row is the final row). The model recomputes every cell from the arithmetic of §1.2 (not from
the generator's rules; only the glyph naming is shared), finds every window a dividend prefix can leave
by a breadth-first search from window 0 for every B = 00..99 (B = 0 included: the grid runs there too),
then runs the 8 fraction phases, EQ0..EQ8, DECIDE and STATUS on every slot-1 result it reaches, and the
ss02 remainder rods. Each mapping it writes gets one witness line; every defined mapping of a modelled
lookup it never writes is claimed unreachable. `test_coverage` checks both directions against the font
(model mappings observed, claimed ones never), so a disagreement between model and font fails. Short
claim families cover the rest: CONFIRM/PAD (position 1 never starts B, position K always does, a first
0 is always `kdFz`), SEAL (`hCut` is always the END, `hNull` never last), REVEAL (`hsCut` never exists;
re-hides are abort-only).

| K = 2, `test_coverage --jobs 3` (MEASURED) | Regular | Strict |
|---|---|---|
| lines (incl. ss02 re-shaping of division lines) | 114,477 | 114,506 |
| wrong / aborted | 0 / 0 | 0 / 0 |
| defined (non-identity) mappings | 20,944 | 20,944 |
| claimed unreachable | 4,780 | 4,780 |
| reachable coverage | 16,164 / 16,164 = 100% | 16,164 / 16,164 = 100% |
| reachability failures | 0 | 0 |
| length pairs missing (/ now 1..20 × 1..2) | 0 | 0 |
| time | 112 s | 172 s |

The model itself runs in 27 s (MEASURED). Before the model and the tracer fix the same build had 1,763
reachability failures, among them KDIV_EXPAND's 1,081 slot runs attributed to their first slot.

### 10.5 `run_all.sh --parallel --jobs=3 --no-safari` on the K = 2 test tree (MEASURED)

The fourth run (1,829 s wall) passed 21 of its 22 steps:
- structural invariants 384/384;
- the abort sweep on 2.6.4 … 15.2.0 and its negative control;
- the sanitizer budget, Regular 11.89% and Strict 11.91% of the subtable cap;
- browsers: Chrome 106/106, Firefox 104/104 and WebKit 95/95 width checks, 112 rows;
- PDF text: Chrome, WebKit and Firefox, plus PDFKit;
- canary, CoreText, OTS;
- the HarfBuzz version matrix;
- forced-abort safety and its negative control;
- coverage;
- HarfBuzz exhaustive;
- Chrome live typing: 0 genuine failures, and the control detects the bug.

The outline decoder then failed on 132 ss02 lines. The text was right but the marking was wrong: `715/10=` gave `⟦71r⟧⟦5⟧`, because the empty result glyph hNull inside `71r5` (zero advance, no outline) ended the result run. Blank glyphs now neither end nor start a result. After the fix, `test_outline_decoder` gave 0 failures on the K = 2 tree (Regular 61,188/61,188, Strict 61,225/61,225, subsets 226/226). On main's fonts it also gave 0 failures with main's case counts (61,149 and 61,186; report unchanged except paths and time).

The earlier runs found three harness problems, all fixed on `v3-div`:
- **PDF text.** Quartz PDFKit reads text that follows a result wider than about 8 cells as a second column, on its own line. This is pre-existing: main's fonts do it for `99999999999*99999999999= x`. The grid lines now keep no text after such a result.
- **Live typing control font (a main bug since 0aaabbe).** `live_typing` names its control font per process, but `typing.html` loads the fixed name `GlyphCalc-Control.woff2`. In a fresh scratch folder the control row failed with a NetworkError, and an old folder served a stale file. The handler now serves this process's file under the fixed name. On main's fonts that gives 0 genuine failures and the control detects the bug.
- **Live typing expected width.** The expected width counted U+0305 as a cell. `1000/37=` was expected at 17 cells but takes 14, because the overline draws over its digit. Main's cases have no combining marks, so their numbers do not change.

Main's default fonts with all of this: `test_invariants` output is byte-identical to main's, both `coverage-*.json` reports are identical to main's apart from the time, and the browser test page is unchanged (106 rows).

### 10.6 Merge plan for v3-rc (after tiers and qmark are in)

Facts from `origin/v3-rc` (tiers default ddc0a2b, keycap fix 459bfda), `origin/v3-qmark` (6188b14) and
this branch; conflict counts are dry `git merge-file` runs, not a real merge.

**Order of work.** v3-rc gets tiers (done) and then qmark; v3-div merges last, as a merge of `v3-div` into
`v3-rc` (no rebase: `v3-div` is pushed and shared). Then set `DEFAULT_DIV_DIGITS = 2`, rebuild, and
run the full `run_all.sh --parallel` on the real fonts (the test tree is no longer needed).

**Lookup list (54 lookups with all three):**

    GLUE, TAG, CONFIRM, KDIV_FORM (ss02), PAD_OPERANDS, PAD, COPY_A, FETCH_1..FETCH_4,
    EXPAND, UNHIDE, FETCH_1L..FETCH_4L (tiers), NORMALIZE, MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_CARRY,
    MUL_READ, KDIV_COPY, KDIV_EXPAND, KDIV_FILL_B, KDIV_CASCADE, KDIV_QREAD, KDIV_RREAD, KDIV_EQ0..EQ8,
    KDIV_DECIDE, KDIV_STATUS, KDIV_FREAD, LOCAL, RIPPLE, REMAINDER, ZEROS, REMFORM_JOIN, REMFORM_SPLIT,
    SEAL, REVEAL, REVEAL_EQ (qmark), BEADS, CAPS_LOWER, CAPS_UPPER, CLOSURE

The grid passes stay between MUL_READ and LOCAL; the tier passes stay between FETCH_4 and NORMALIZE;
REVEAL_EQ stays right after REVEAL. They are not interleaved.

**Where the branches collide, and how to resolve each:**

| Area | tiers (v3-rc) | qmark | div (this branch) | Resolution |
|---|---|---|---|---|
| `constants.top_level_lookups` | `(tier1_digits=None)`; main's lists renamed `CHAIN_*`, `TOP_LEVEL_LOOKUPS` = tiered | `(qmark=False)`, REVEAL_EQ after REVEAL | `(div_digits=None)`, splices after CONFIRM / before LOCAL | one function `top_level_lookups(tier1_digits=None, qmark=False, div_digits=None)`: tiered or chain base, then the grid splice (by name, so it works on either base), then REVEAL_EQ; `DISPLAY_KEY_TOP_LEVEL_LOOKUPS` is defined twice (rc, div) and must be defined once |
| TAG, CONFIRM, '=' classes | untouched | no class change | adds grid rules; `EQD` += kdEq, kdEq0, kdEqR; `EQUAL_ANY` += kdEqT | clean. qmark draws `eqDone` as `=?`, and a sealed grid '=' becomes `eqDone`, so the grid gets `=?` after SEAL for free. Decision needed: also draw kdEq / kdEq0 / kdEqR as `=?` (they are the grid's '=' before SEAL; kdEqT stays plain like eqAT/eqDT) |
| PAD | `generate_fea` passes W1 as `addsub_digits` | untouched | `emit_pad(…, div_digits)` adds the grid's rods | signature-only conflict |
| FETCH, NORMALIZE, LOCAL, RIPPLE | long rods, `ovf1` in `UNDECIDED_LEFT`, `OVERFLOW_ANY` | untouched | untouched | clean; tiers do not reach a division's operands (the grid reads `aV` digits and `padA`), to be confirmed by the K = 2 coverage and abort runs after the merge |
| ZEROS | `OVERFLOW_ANY` += `ovf1` | untouched | adds the grid's quotient/remainder rules | clean (different rules) |
| SEAL / REVEAL classes | untouched | REVEAL_EQ reads `@VISIBLE_FINAL` | `HIDDEN_FINAL`, `SEALABLE`, `SEALED_DIGIT`, `VISIBLE_FINAL` from `final_glyph_families(K)`; `emit_reveal` rewritten to use them | keep div's families. `VISIBLE_FINAL` then also has resNull, resCut, resBar0/9; `eqDone' @VISIBLE_FINAL` is still right, because no result starts with resNull (it only follows 'r') or resCut (it only ends one) |
| `glyph_inventory.build_inventory` | tier glyphs inside the chain frame and operand blocks; `tier1_digits` | `qmark_inventory` patches '=' specs and appends eqShown, qmarkTail last | result extras after each v2.1 result loop; kd* at the end | one signature; grid entries are appended before qmark's tail (qmark returns early today: restructure so its two glyphs come after kd*). No class range breaks: tiers stay in their blocks, the result families stay contiguous |
| `build_font.py` (13 conflicts per pair) | `--tier1-digits`, `--variant-name`, `display_payload`, Version 3.000 | `--qmark`, `display_payload` | `--div-digits`, `div_basename` / `is_prototype`, inline display dict | take rc's `display_payload` and `--variant-name`; add `div_digits` (only when set) and qmark keys to it; drop `div_basename` in favour of `variant_basename`; keep div's growth stats |
| `test_invariants` (11 conflicts with rc) | `expected_top_level_lookups()`, `expected_forward_lookups()`, `glyph_specs(stats)`, `--tiers-dir` | `expected_top_level(font)`, `style_inventory(style, stats)`, check 0q | the same two names with other bodies, check 0d, `check_div_views` | same names, different bodies: one `expected_top_level(font)` that reads tier1, qmark and K from the font and its map, one `style_inventory` calling `build_inventory(..., tier1_digits, qmark, div_digits)`; keep 0q and 0d; `check_lookup_order`'s tail is `[REVEAL, REVEAL_EQ?, CLOSURE]` and uses rc's `expected_forward_lookups()` |
| `coverage_unreachable.unreachable_mappings` | `(max_digits, tier1_digits=None)` | untouched | `(max_digits, defined=None)` | the second positional parameter collides: make both keywords, `(max_digits, tier1_digits=None, defined=None)`, and update the one call in `test_coverage.run_style` |
| `test_coverage` | `extract_program(…, top_level)`, `collect_lines(…, tier1_digits)`, `build_options` | untouched | the same `extract_program` change, `split_run`, `defined` to the workers, `coverage_div` | the `extract_program` change is identical; take both other sets |
| `testlib` | `build_options`, `tiers_font_paths`; fallback `CHAIN_TOP_LEVEL_LOOKUPS` | `Oracle.unfinished_equals`, `mark_qmark`, `has_qmark` | `top_level_lookups(display_path)`, `fonts_div_digits`, `cut_decimal_quotient`, `OperandWidths.divisor` | no textual conflict; keep one map reader with rc's fallback; qmark's `unfinished_equals` must count a grid division (2..K digits of B) as finished |
| browsers, PDF, live typing | `--tiers-dir`, keycap rows | `=?` rows, `GLYPHCALC_TYPING_SCRATCH` | grid rows, the same `GLYPHCALC_TYPING_SCRATCH` text | keep all rows. Grid rows' expected text with qmark needs `mark_qmark` (a grid result is a result) |
| `test_abort_safety`, `test_abort_engines` | tier probes | per-'=' abort states | lookup list from the display map | 5 to 9 conflicts, mostly call sites; all three read the list from the display map |
| `run_all.sh` | `--tiers-dir`, `--parallel` | (older base) | main's `--parallel` | take rc's |

**What to measure again after the merge** (the combined font differs from each prototype):
- K = 2 coverage, Regular and Strict.
- `test_invariants`.
- Growth and the 64× target. Tiers change + and −, not the grid's division lines (ESTIMATE: the 59.6× worst division stays).
- The 14.2.1 ops share and the 2.6.4 packed-line limit. Six more passes (tiers) and REVEAL_EQ each walk the long grid buffers.
- The abort sweeps.
- Browsers, PDF and live typing on the final fonts.


## 11. Merged onto v3-rc: the grid is the default of v3.0 (2026-12-24)

`v3-div` was merged into `v3-rc` (3eff286: tiers W1 = 20 and `=?` stacked:D) as a merge commit (8225b63), following
§10.6. Labels as before: MEASURED = run on this machine.

### 11.1 What changed in the merge
- `constants.DEFAULT_DIV_DIGITS = 2`. `build_font.py --div-digits K` follows the rule of `--tier1-digits` and
  `--qmark`: anything but the default needs `--variant-name` and `--output-dir`; `--div-digits 0` builds one-digit
  division only. The GlyphCalc Div naming (`div_basename`, `is_prototype`) is gone, and so is the test tree of §10.1
  (`make_test_tree.sh` is kept for the record).
- One `constants.top_level_lookups(tier1_digits, qmark, div_digits)`: the tiered or chain base, KDIV_FORM after
  CONFIRM, the grid passes before LOCAL, REVEAL_EQ after REVEAL. 54 top-level lookups, 48 under `rlig`.
- Glyph order: the v2.1 glyphs (the grid's result extras inside their families, §10.2), then `eqShown` and
  `qmarkTail`, then the grid glyphs. `qmark_inventory` no longer returns early.
- `=?` and the grid: the grid's confirmed `=` forms kdEq, kdEq0 and kdEqR draw `=?` like eqD. The candidate kdEqT
  stays plain, like eqDT. They are listed in the display map's `qmark_glyphs`. The sealed grid `=` is `eqDone`,
  so REVEAL_EQ needed no change.
- Sanitizer: the merged font had 2,051 / 2,054 subtables, so 8 full walks no longer fit the 16,384 cap and
  `measure_sanitizer_budget` failed its gate (7 walks, 14.29%). KDIV_FREAD's ten context-free rod fallbacks now
  share one subtable at the end of the lookup. No later rule covers a rod whose fallback moved, so the behaviour
  is the same; every suite below ran on the result. That gives 2,042 / 2,045 subtables and 8 walks again
  (12.46% / 12.48%). The margin is small: 2,048 subtables is the limit for 8 walks.
- Harness: `testlib.build_options` is the one display-map reader. `test_invariants` reads W1, the qmark drawing and
  K of the build under test. `unreachable_mappings(max_digits, tier1_digits, defined)`. Browsers, PDF and live
  typing keep both row sets; the demo page in live typing types the grid cases but not the `=?` cases (its pixel
  check has no `=?` state, as on `v3-rc`). The proof model skips KDIV_FORM as a display lookup.
- New interaction lines (`testlib.grid_interaction_lines`), in `test_harfbuzz` (suite `grid-merge`), the abort
  corpus (uharfbuzz forced aborts and the 24 engine sweeps) and CoreText:
  - grid divisions next to `+` / `−` sums on the long tier;
  - A of 20 digits (computes) and 21 digits (not recognised: a bare `=`);
  - an over-limit `×` (`=?`) beside grid results;
  - a typed `…` next to a result and next to the cut marker.
- `test_coretext` measures the grid's growth (`GRID_MINIMAL_INPUTS`: `1/10=`, `1000/37=`, `1/97=`, the widest).

### 11.2 Results on the merged fonts (MEASURED)

`--div-digits 0 --variant-name OneDigitDiv`: GSUB, GDEF, glyf, hmtx, cmap, post and COLR are byte-identical to the
v3-rc fonts before the merge (all three styles).

| | Regular | Strict |
|---|---|---|
| glyphs / lookups (top-level) / subtables | 4,004 / 163 (54) / 2,042 | 4,004 / 163 (54) / 2,045 |
| GSUB / TTF / WOFF2 | 303,166 / 490,356 / 58,100 B | 303,624 / 490,848 / 58,248 B |
| against `--div-digits 0` (v3-rc before the merge) | +595 glyphs, +19 lookups, GSUB +113,894 B, WOFF2 +18,764 B | |

`SOURCE_DATE_EPOCH=1798000000 sh tests/run_all.sh --no-safari --parallel --jobs=3`: 22 steps, 1,655 s wall,
**ALL GREEN, 0 SKIPPED**. The build reproduced the committed fonts. Log:
`research/artifacts/v3/rc/run_all-parallel-no-safari-div.log`.

| step | result |
|---|---|
| invariants | 390 / 390 (sanitizer checks run as their own steps) |
| HarfBuzz 15.0 suites | 471,949 / 471,994 lines, 0 failures, 0 aborts; `=?` check 468,919 / 468,964 lines, 2,024 / 1,834 marks = expected, 0 next to a result; `ss02` 160,560 / 160,576 |
| coverage | 115,023 / 115,052 lines, 0 wrong; reachable 20,237 / 20,237; 6,412 proven unreachable; 0 reachability failures; all length pairs (div 40) |
| forced aborts (uharfbuzz 15.0) | 16,714 / 16,660 aborted shapings, 0 WRONG; `=?` 0 MISLEADING, 0 FALSE_MARK; the bare `=` cases are cuts in GLUE, TAG and CONFIRM (and the burners); **every cut in the 17 KDIV_* lookups that run leaves `=?` or the correct result** (Regular 16,699 marked, 0 unmarked) |
| 24 engine sweeps (2.6.4 … 15.2.0, both fonts, plain and `ss02`) | 378,122 cut shapings, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK; 0 unmarked in any KDIV_* lookup; the gaps are GLUE 43,012, CONFIRM 34,038 and TAG 16,002; pending blocks only on 15.2.0 |
| sanitizer budget | 8 full walks fit (12.46% / 12.48% of the cap); `test_hb_versions` worst 10.84% on 2.6.4 (limit 25%) |
| HarfBuzz versions | 12 / 12 runs pass; 5,024 / 5,068 cases per version; packed lines 172 / 172 correct on every version, 2.6.4 included |
| CoreText (re-run after adding the grid inputs) | 3,580 / 3,580 each; streams identical to HarfBuzz 3,571 / 3,571; worst growth **59.6×** (`1/10=`, Regular), 49.83× (`=1/97=`, Strict); target 64× |
| outline decoder | 61,219 / 61,256; subsets 226 / 226 each |
| browsers | Chrome 114 / 114, Firefox 112 / 112, WebKit 103 / 103 (known limitations only) |
| PDF text | 31 / 31 (Regular) and 21 / 21 (Strict) on Chrome, WebKit and Firefox |
| live typing | 0 genuine failures; the control detects the bug |

`test_div_v2` at K = 2 on the merged fonts: 145,943 lines per style (exhaustive 134,200: A of 1 to 3 digits × B of 1 to 2 digits as typed, §6), 0 failures, 0 aborts, on the final committed fonts (Regular md5 57ac5ee1…).

**Not measured on the merged fonts:** the HarfBuzz 14.2.1 op share and the 2.6.4 packed-line limit for grid
divisions (§6.4 measured them on the v2.1 engine: 21.9%, and a blank line from 23 to 28 short divisions;
ESTIMATE: unchanged, since tiers and REVEAL_EQ do not touch a division's buffer except as one more pass each);
median shaping time of a grid division; real Safari; DirectWrite.

## 12. v3.1: K = 3 is the default (branch `v3.1`, research/v3.1.md)

Built with `--div-digits 3 --div-trim --compact-gsub all` (research/v3-compact.md §1 and §2). MEASURED on the
shipped fonts (`SOURCE_DATE_EPOCH=1798000000`):

| | v3.0 (K = 2) | v3.1 (K = 3, trims, compaction) |
|---|---|---|
| glyphs / lookups / subtables (Regular) | 4,005 / 163 / 2,042 | 4,126 / 164 / 1,990 |
| GSUB (Regular) | 303,168 B | 317,464 B |
| WOFF2 Regular / Strict / LCD | 58,592 / 58,912 / 58,888 B | 59,720 / 59,908 / 59,708 B |
| sanitizer | 8 full walks, 12.46% of the cap | 8 full walks, 12.15% of the cap |
| worst growth | 59.6× (`1/10=`) | 63.2× (research/v3-compact.md §2; target 64×) |

`test_div_v2` at K = 3 on the shipped Regular and Strict: 150,110 lines each (random 3,000, lengths 180, edges 57,
overflow 60, multi 300, every-b 1,980, exhaustive 134,200, context 1,980, `ss02` 8,353), 0 failures, 0 aborts.
Reports: `research/artifacts/v3/div-v2/results/test_div_v2-v3.1-K3-{Regular,Strict}.json`. A four-digit B shows
nothing (`5/1000=`).

The full suite on the v3.1 fonts: research/v3.1.md §4 (ALL GREEN, 0 SKIPPED, 3,725 s wall).
