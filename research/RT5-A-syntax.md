# RT5-A: misreads in the v2 syntax (final red team, round 2, attacker A)

**Target:** `main` at `97d7099` (v2 syntax: decimals with F = 8, a signed first operand, + − chains of up to
M = 4 operands, the hyphen guard, the widened answer guards of D50, D51 pending blocks). Fonts
`glyphcalc/fonts/GlyphCalc-{Regular,Strict}.ttf`, display maps in `glyphcalc/build/`.

**Promise under attack:** each expression shows its correct result, nothing, or pending blocks (HarfBuzz ≥ 15.2
aborts only), never a wrong-looking number. "Wrong-looking" includes lines where the font matches the Oracle
but the policy itself is wrong.

**Reproduction:** `python3 research/artifacts/rt5/attack_a.py`. It shapes 163 lines with both fonts
(uharfbuzz), prints the decoded line and the Oracle's verdict, and compares with
`research/artifacts/rt5/attack_a-observed.json`. All 163 reproduce.
- `--hb-versions` runs the same lines through the six patched HarfBuzz drivers (2.6.4, 3.4.0, 8.0.0, 11.0.0,
  14.2.1, 15.2.0). Result: **0 disagreements** on 163 lines × 2 fonts, so every finding holds on every version.
- `--fuzz N` checks random signed decimal chains of 2–4 operands against Python's `Decimal` (not the
  Oracle): 8,994 shapings, 0 wrong.

**Notation:** `⟦…⟧` is a computed (underlined) result. Inputs are Python string escapes. A leading space is
Strict's start marker.

## Summary (ranked by severity × likelihood)

| ID | Finding | Class | Fonts | Severity | Likelihood |
|---|---|---|---|---|---|
| R5-A1 | `(2+3) -3+5=` shows `2` (a reader expects 5). After a space, a glued sign starts a chain even when the space follows an operand-ending glyph other than a digit: `)` `]` `!` `\|` `%` `½` or a variable letter | ORACLE-GAP, **new with the signed first operand** | both, every HarfBuzz version | high | medium |
| R5-A2 | `π-0.14+1=` shows `0.86`, `½-1+1=` shows `0`, `π-3+5=` shows `2`. A character the font does not cover, directly before the sign, is a valid left boundary | ORACLE-GAP, **new with the signed first operand** | Regular | high | low-medium |
| R5-A3 | `1+1=．5` shows `1+1=2．5` (reads 2.5); `1．5+2=` shows `7`; `1，000+1=` shows `1`; `1٫5+2=` shows `7`. Full-width, Arabic and dot-leader decimal points and separators are not covered | ORACLE-GAP (RT4-A4 residual; RT4-A recommended U+066B/066C, D50 did not add them) | `=．5` both; the left-boundary lines Regular | high | medium (Chinese/Japanese IME punctuation) |
| R5-A4 | `7-9=(-2)` shows `7-9=-2(-2)`; `2+2=€-3+5=` shows `4`. `=` + visible glyph + sign or point + digit is not guarded | ORACLE-GAP (same root as the known `2+2=$-3+5=`) | both | low-medium | low-medium |
| R5-A5 | Strict: ` 1+1 =2+3=` shows `5`, ` 2+2 =5+1=` shows `6` (A8 residual: `=` after **spaces** after a digit is still a sentinel). Both: ` 2+2 = 5+1=` shows `6` (a run-on "2+2 = 5+1 = 6") | INCONSISTENT (Strict) / ORACLE-GAP | Strict / both | medium | low |
| R5-A6 | The hyphen guard is ASCII-only: `2024-12−23=` and `2024−12−23=` show `1989` | NOT-A-BUG (argued) | both | — | very low |
| R5-A7 | ` 3-5= -2-2-2=` shows `-2` for the first `=` (a taggable but invalid chain releases the guard); ` 3-5= − 2` shows `-2 − 2` | COSMETIC | both | low | low |

Every finding has font == Oracle: there is no font-vs-Oracle mismatch anywhere in this round (163 hand lines,
150,000 structured random lines with signs, points, chains and contexts, and the Decimal fuzz).

## R5-A1 (high × medium): an operand-ending glyph, spaces, then a signed chain

v1 never computed `X -3+5=`: A (`3`) followed a covered `-`. With the signed first operand, the sign is the
leftmost element, and its left boundary is a space run. D40/A1 block that run only after a digit, an operator,
a look-alike or dash, a math sign, or `x` after a digit. Every other glyph before the spaces lets the signed
chain start, including glyphs that end an operand:

| input | both fonts show | a reader expects |
|---|---|---|
| `' (2+3) -3+5='` (also without the leading space, and with `\u2212`) | `⟦2⟧` | 5 |
| `' a+b -3+5='`, `' f(x) -3+5='`, `' y -3+5='` | `⟦2⟧` | an expression in a, b, x, y |
| `' 3! -3+5='` | `⟦2⟧` | 8 |
| `' \|-5\| -3+5='` | `⟦2⟧` | 7 |
| `' [2] -1+1='` | `⟦0⟧` | 2 |
| `' x -1.5+0.5='` | `⟦-1.0⟧` | x − 1.0 |
| `' 50% -0.5+1='` | `⟦0.5⟧` | unclear, not 0.5 |
| `' \u00bd -1+1='` | `⟦0⟧` | 0.5 |
| `' \u03c0 -3+5='` | `⟦2⟧` | π + 2 |

Controls, already blocked: `' 5 -3+5='`, `' 2+3 -3+5='`, `' 2x -3+5='`, `' x\u00b2 -3+5='`, `' 5\u00b0 -3+5='`,
`'(2+3)-3+5='`. A word label still computes, as intended: `' Balance -3+5='` shows `⟦2⟧`.

Asymmetric spacing (`a -3`) is common in casual typing, and `(…) -n+m=` is a natural way to write a longer sum.
The display reads as a false total of the whole line.

**Suggested fix (font + Oracle):** give a *signed* chain a stricter space-run boundary than an unsigned one. A
space run before a tagged sign (SGT) is no left boundary when the glyph before the run is:
- in `SPACE_RUN_BLOCKER` (as now), or
- an operand-ending glyph: `) ] } ! | %` and `‰ ′ ″` (the last three are already math signs), or
- a single letter, i.e. a letter whose own predecessor is a space, the line start or a blocker. This uses the
  same one-glyph-more context as `TIMES_LETTER`, generalised to all ASCII letters, but only for the sign case.

`Balance -3+5=` keeps computing. In `testlib.Oracle.left_boundary_ok`, apply this set when `chain.sign_char` is
set. Regression lines: the table above.

## R5-A2 (high × low-medium, Regular): an uncovered character right before the sign

In Regular, a character the font does not cover is a valid left boundary: browsers fall back to another font,
which starts a new run. For an unsigned A this is the known A9/RT2 residual (`π3+5=8`). With the sign, the
line reads as one arithmetic expression, and v1 showed nothing for all of these:

| input | Regular shows | a reader expects |
|---|---|---|
| `'\u03c0-0.14+1='` | `⟦0.86⟧` | ≈ 4.0 |
| `'\u03c0-3+5='`, `'\u03b1\u22123+5='` | `⟦2⟧` | π + 2, α + 2 |
| `'\u00bd-1+1='` | `⟦0⟧` | 0.5 |
| `'\u221e-1+1='` | `⟦0⟧` | ∞ |
| `'\u216b-3+5='` (Roman numeral twelve) | `⟦2⟧` | 14 |
| `'\u0445-3+5='` (Cyrillic х) | `⟦2⟧` | x + 2 |
| `'\uff09-3+5='` (full-width `)`), `'\u201d-3+5='` | `⟦2⟧` | — |

Strict shows nothing on all of them, because no start marker precedes the sign.

**Suggested fix:**
- Cover the characters that end a math operand, as RT4-A blockers that draw and never compute:
  - Greek U+0391–03C9;
  - ∞ U+221E;
  - vulgar fractions U+00BC–00BE and U+2150–215F;
  - Roman numerals U+2160–2188;
  - full-width brackets U+FF08, FF09, FF3B, FF3D;
  - U+2026;
  - curly quotes U+201C and U+201D.

  They join `BAD_PREDECESSOR`, so the sign is no longer leftmost-valid after them.
- If the glyph budget is a concern, cover these at least for the sign case: a leading sign can then require a
  covered, non-blocking predecessor, or the line start.
- Document the residual: a fallback split at an uncovered character still makes a run start, so
  `<uncovered>-3+5=` cannot be fixed in browsers for every code point. Strict is the safe choice.

## R5-A3 (high × medium): decimal points and separators the font does not cover

With decimals shipped, a reader takes `2．5` and `2٫5` as decimal numbers. None of these points or separators
is covered, so:
- they are not bad predecessors (left boundary);
- the RT4-A3 `GUARD_VISIBLE` rule (`=` + visible glyph + digit) never sees them, because it only lists covered
  glyphs.

| input | Regular | Strict | a reader sees |
|---|---|---|---|
| `' 1+1=\uff0e5'` (full-width full stop) | `1+1=⟦2⟧．5` | same | **1+1 = 2.5** |
| `' 1+1=\uff0e\uff15'` (all full-width) | `⟦2⟧．５` | same | 1+1 = 2.5 |
| `' 1+1= \uff0e5'` | `⟦2⟧ ．5` | same | 1+1 = 2 .5 |
| `' 1+1=\u20245'` (one dot leader), `' 1+1=\ufe525'` | `⟦2⟧․5` | same | 1+1 = 2.5 |
| `'1+1=\u066b5'` (Arabic decimal separator) | `⟦2⟧٫5` | none (RTL run) | 1+1 = 2.5 |
| `'1\uff0e5+2='`, `' 3\uff0e14+1='` | `⟦7⟧`, `⟦15⟧` | none | 3.5, 4.14 |
| `'1\uff0c000+1='` (full-width comma), `' 12\uff0c345+1='` | `⟦1⟧`, `⟦346⟧` | none | 1001, 12346 |
| `'1\u3001000+1='` (ideographic comma) | `⟦1⟧` | none | 1001 |
| `'1\u066b5+2='`, `'-1\u066b5+2='`, `'1\u066c000+1='` | `⟦7⟧`, `⟦7⟧`, `⟦1⟧` | none | 3.5, 0.5, 1001 |
| `'1\u20245+2='`, `'1\ufe525+2='` | `⟦7⟧` | none | 3.5 |

Controls, guarded: the covered look-alikes (`' 1+1=\u00b75'`, `' 1+1=,5'`, `'1\u00b75+2='`, `'1,000+1='`).

**Likelihood:**
- Chinese IMEs emit `，` (U+FF0C) for `,` by default in Chinese mode, with half-width digits, so
  `1，000+1=` is ordinary Chinese text.
- Japanese IMEs have a "，．" punctuation setting, common in academic writing, that types `．` (U+FF0E) for
  `.` with half-width digits.
- RT4-A recommended covering U+066B and U+066C (RT4-A-misreads.md, A4 fix list). D50 added only U+02BC.

**Suggested fix:**
- Add these to `LOOKALIKE_CHARS` (`SEPARATOR_LOOKALIKE_CHARS`): U+FF0E, FF0C, 3001, 3002, 066B, 066C, 060C, 2024,
  FE52, FE50, 201A.
- They become bad predecessors and enter `GUARD_VISIBLE`, which fixes `=．5`.
- Add U+FF0E, 066B, 2024 and FE52 to the across-spaces `SIGN_POINT` set as points: `1+1= ．5`.
- The Oracle follows through `CMAP_ENTRIES`. `SIGN_POINT_CHARS` also needs the point look-alikes in
  `signed_number_at`'s point branch.

## R5-A4 (low-medium): `=`, a visible glyph, then a sign or point, then a digit

This has the same root as the already-known `2+2=$-3+5=`. `GUARD_VISIBLE` needs the digit right after the
visible glyph, and `signed_number_at` needs the sign right after `=`. Variants that the fix for the known case
should cover:

| input | both fonts show |
|---|---|
| `' 7-9=(-2)'`, `' 7-9=(\u22122)'` | `7-9=⟦-2⟧(-2)`: reads "-2(-2)" |
| `' 5-8=[-3]'` | `5-8=⟦-3⟧[-3]` |
| `' 2+2=\u20ac-3+5='` | `2+2=⟦4⟧€-3+5=` (the € twin of the known case) |
| `' 7-9=\u2013.5'`, `' 7-9=\uff0d.5'` | `7-9=⟦-2⟧–.5` (dash + point + digit) |
| `' 3-5=\u2796 2'`, `' 3-5= \u27962'` | `-2➖ 2`. U+2796 HEAVY MINUS is uncovered, see R5-A3's fix method |

Control: `' 7-9=(2)'` is guarded.

**Suggested fix:** guard `=` when it is followed by one visible glyph, then a glyph of `SIGN_POINT`, then a digit.
That is one more lookahead glyph in the same TAG rule. `(-2)` is how accountants and textbooks write a negative
answer.

## R5-A5 (medium × low): `=` after spaces after a digit

- **Strict (INCONSISTENT with D50's A8 fix):** `=` directly after a digit is no start marker, but `=` after
  *spaces* after a digit still is:
  - `' 1+1 =2+3='` shows `⟦5⟧`;
  - `' 2+2 =5+1='` shows `⟦6⟧`;
  - `' 2+2 =-3+5='` shows `⟦2⟧`;
  - `' 2*3 =6+1='` shows `⟦7⟧`.

  Regular shows nothing on all four (`=` is a bad predecessor).

  **Fix:** in the A8 rule, treat `=` preceded by spD (a space run after a digit) like `=` after a digit. The
  spD chain already marks those spaces.
- **Both fonts (ORACLE-GAP, pre-existing D35 policy):**
  - `' 2+2 = 5+1='` and `' 2 + 2 = 5+1='` show `⟦6⟧`;
  - `' 2+2 = -3+5='` shows `⟦2⟧`.

  The first `=` cannot compute, because of the space before it. So the line reads as the run-on claim
  "2+2 = 5+1 = 6", which A8 called wrong-looking.

  **Fix (policy):** a space run after `=` is a left boundary only when that `=` is not preceded, directly or
  across spaces, by a digit, unless the `=` closes an expression that computes (`1+1= 2+2=` must keep working).
  Lower priority than the rest.

## R5-A6 (NOT-A-BUG, argued): the hyphen guard is ASCII-only

`'2024\u221212\u221223='` and `'2024-12\u221223='` show `⟦1989⟧`. `'10\u22122-3='` and `'10-2\u22123='` show
`⟦5⟧`, while `'10-2-3='` and `'2024-12-23='` show nothing. Every computed value is the correct arithmetic of
what is typed, and U+2212 is the mathematical minus: no date format, keyboard or autocorrect writes it in a
date. `rt1_cases.py` already pins the all-U+2212 line. The asymmetry, where `10-2-3=` shows nothing but
`10-2−3=` computes, is a cost of the guard and not a false answer.

## R5-A7 (COSMETIC)

- `' 3-5= -2-2-2='` and `' 3-5= -7-2-2='` show `3-5=⟦-2⟧ -2-2-2=`. The D36 policy releases the guard for a chain
  that TAG accepts but CONFIRM rejects (here the hyphen guard), so a written answer followed by a dash run no
  longer guards. The number shown is correct.
- `' 1+1= - 2'`, `' 3-5= \u2212 2'` and `' 1+1=-\u00a05'` show `⟦2⟧ - 2` and similar: a written answer with a
  spaced sign is not recognised. Same class as `2+2= (4)` (RT1-3 worksheet blanks). Correct number shown.

## Checked and NOT a bug

Every line below matches the Oracle in both fonts, and the Oracle's reading is the right one:
- **Decimals:**
  - `1.50+2.5=4.00`, `0.5-0.5=0.0`, `-0.5+0.5=0.0` (no −0), `-0+0=0`, `-0.0+0=0.0`, `0.1+0.2=0.3` (exact), `1-1.25=-0.25`,
    `-1.5-1.5=-3.0`, `0.00000001-0.00000002=-0.00000001`.
  - F = 8 passes and F = 9 shows nothing in any operand position (`0.000000001+0=`, `1.123456789+1=`,
    `1+1.999999999=`).
  - W = 160 passes, with an 8-digit fraction and with four signed W-digit operands. W = 161 shows nothing in the
    first, last or middle position, and no shorter suffix chain computes.
  - Leading zeros (160 zeros + `.0`) and a 161-digit leading-zero operand behave.
- **Number formats:**
  - Versions, IPs and dotted dates: `v1.2+3=`, `1.2.3+1=`, `10.0.0.1+1=`, `192.168.1.1-5=`.
  - Thousands separators: `1,234.5+1=`, `1 234.5+1=` with space, NBSP, NNBSP or thin space, `1'234.5+1=`, `1’234.5+1=`.
  - European formats: `1.234,5+1=`, `2,5+1,5=`.
  - Time, money and percent: `12:30+1=`, `$1.50+2.25=`, `1.5€+2=`, `€1.50+2=`, `50%+10=`.
  - Scientific notation: `1.5e3+1=`, `1e-3+1=`.
  - Bare and trailing points: `1.+2=`, `1+.5=`, `.5+1=`, `-.5+1=`, `−.5+1=`.
  - Fractions with digit groups: `0.333\u202f333+1=` and `1.5\u202f0+1=` show nothing.
  - All of these show nothing.
- **Signs and chains:**
  - `1+-2=`, `1--2=`, `1-−2=`, `1+−2=`, `–5+3=`, ` 1 + -3+5=`, ` 5 * -3+5=` and ` 5 × −3+5=` show nothing.
  - Five operands show nothing, signed or not, with no suffix computed. `-1+2+3+4=` shows 8.
  - `2+3×4=`, `2×3+4=`, `2+3*4=` and `12÷4+1=` show nothing (no precedence is guessed).
- **Written answers:**
  - `1.5+1=2.5`, `-3+5=2`, `1+1= -2`, `1+1=−2`, `1.5+1= 2.50`, `1+1=-.5`, `1.5+1=.5` and `1+1= .5` are all guarded.
  - `1+1= -3+5=` computes both, as designed. `2+2=-3+5=` shows nothing.
- **Strict sentinels:** `=-3+5=` and `x=-1.5+1=` compute in Strict only, as designed.
- **Debatable but fine:**
  - `' 12.30+1='` shows `13.30`. A dotted time reads the same, and any calculator agrees.
  - `' 1. 5+2='` shows `7`: a numbered list item.
  - `' π≈3.14+1='` shows `4.14`: true for what is written after ≈.
  - `'1\u20623+4='` (INVISIBLE TIMES, default-ignorable) shows `17`, which is the sum of the `13+4` the reader sees.
- **ss01 beads:** six signed and decimal lines decode the same as without ss01, in both fonts.
- **HarfBuzz versions:** 2.6.4–15.2.0 agree with uharfbuzz on all 163 lines in both fonts, including the
  4 × 160-digit signed decimal chain (no aborts at the default budget).
- **Random:**
  - 150,000 structured lines (signed chains of 1–5 operands with decimals, in 27 left contexts × 21 right
    contexts, some lines with a second chain; a scratch run, not part of attack_a.py) gave 0 font-vs-Oracle mismatches in either font, with 54,225
    results shown.
  - 20,000 signed decimal chains against `Decimal` gave 0 wrong.

## Suggested regression lines

Add each table above to `rt4_cases.py`, or to a new `rt5_cases.py`, with the post-fix expectations: R5-A1, A2,
A3, A4 and A5 lines → `NO_RESULT`; the controls as observed. The Oracle changes:
- `left_boundary_ok` takes a stricter set when the chain is signed (A1);
- `CMAP_ENTRIES` grows (A2, A3);
- `right_guard_ok` gains the two-glyph prefix (A4);
- the Strict `=` rule reads across spaces (A5).
