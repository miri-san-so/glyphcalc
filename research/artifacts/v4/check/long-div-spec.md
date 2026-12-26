# Display spec for division by a 4..20-digit divisor (GlyphCalc v4.0)

Scope: what v3.4 shows for a division whose exact decimal does not fit (section 1, read from the code and MEASURED by shaping
the v3.4 fonts with uharfbuzz 0.57, glyph IDs decoded through the display map), the same rule written for 4..20-digit divisors
(section 2), the oracle that implements it (section 3, `long_div_oracle.py`), and the decisions (section 4).
Sources: `glyphcalc/src/div_grid.py`, `gsub_program.py`, `constants.py`, `research/v3-div-v2.md` 1.5-1.7 and 3,
`research/DECISION-LOG.md` D58, D61, D62, and `glyphcalc/tests/testlib.py` (`cut_decimal_quotient`, `compute_result`), which is
the v3.4 oracle. That oracle agreed with the shaped v3.4 fonts on every line the checker has run so far (see check4 output).

## 1. What v3.4 shows today for a 1..3-digit divisor (MEASURED)

Plain style, the result after `=`:

| case | shows | example (v3.4 output) |
|---|---|---|
| whole quotient (remainder 0) | the integer only, no point, no fraction | `84/12=7`, `100/10=10`, `12/012=1`, `0/37=0` |
| fraction ends or repeats within 8 digits (pre-period + period <= 8) | integer, `.`, the exact decimal; every repetend digit is one **barred** glyph (digit + overbar) | `1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`, `1/256=0.00390625` |
| anything else (pre-period + period > 8) | integer, `.`, **8 digits truncated** (never rounded), then the cut marker `…` | `1/97=0.01030927…`, `1/81=0.01234567…`, `1/512=0.00195312…` (true 0.001953125) |

Glyphs and positions:
- digits are `res0`..`res9`; the point is `resPoint` (after a 2-3 digit divisor; `resDivPt1` after a 1-digit divisor; both display `.`);
  a barred digit is one glyph `resBar<d>` (display `d` + U+0305); the cut marker is the single glyph `resCut` (U+2026 outline,
  with the result underline); `r` is `resRem`; the error letter is `resErr` (`E`).
- the marker is the **last** result glyph, directly after the 8th fraction digit, no space; the 8 digits before it are plain
  (not barred). It appears exactly when pre-period + period > 8 (D58). A terminating decimal of exactly 8 digits (`1/256`) has no marker.
- a zero integer part shows as `0` then the point (`0.01030927…`); a dividend of 0 is the integer `0` (`0/37=0`).
- digits are the true expansion cut after 8 digits (`1/97` = 0.010309278..., shown `0.01030927…`).
- the invisible parts (`bq` cells, `pad`, `resNull`) draw nothing and are not part of the visible text.

`ss02` (the remainder form, D55; `KDIV_FORM` for 2..3-digit divisors, D58 1.7): `q`, or `q r rem` when the remainder is not 0, from
`divmod(A, B)`: `1000/37=27r1`, `1/97=0r1`, `17/50=0r17`, `007/3=2r1`, `84/12=7`. A zero quotient shows `0` (`0r1`). The remainder
has no leading zeros (hidden `resNull` rods pad it). It never shows a decimal or a marker.

Division by zero: `E` for any all-zero divisor of 1..3 digits (`7/0=E`, `7/00=E`, `7/000=E`, `0/000=E`), in plain and in `ss02`.

Typed length counts, value computes: a divisor with leading zeros is its value (`5/007=0.7̅1̅4̅2̅8̅5̅`, `12/012=1`, `7/013=0.5̅3̅8̅4̅6̅1̅`), but
its **typed length** must be 1..3: `1/0001=` shows nothing. The same holds for A: up to 20 typed digits, leading zeros included
(`00000000000000000001/3=0.3̅` computes, 21 typed digits show nothing).

Over-long operands: an A of 21+ digits, or (v3.4) a divisor of 4+ digits, shows a bare `=` (no result, and no `=?` for the divisor
case, RT8 K3). `A/B` with a written answer after `=` is a written answer and computes nothing (`1/37=5`). `÷` behaves as `/`.
Strict style: identical with the sentinel `=` before the expression. 1-digit divisors keep their own path (D55): the exact decimal with
barred repetend (`1/7=0.1̅4̅2̅8̅5̅7̅`), never a marker (pre-period + period <= 6).

## 2. The rule for 4..20-digit divisors (DECIDED by the orchestrator, `decisions.md`; the only correct form)

Typed divisor length L = 4..20, typed dividend length 1..20 (leading zeros count toward the typed length; the value is used, so
`/0001` divides by 1).

Plain: the integer quotient (no leading zeros, `0` when A < B). Remainder 0: the integer only (J1). Otherwise `.` and the fraction
digits, **truncated, never rounded**: if the decimal ends within 8 digits (the remainder reaches 0) it is shown exactly with no marker
(J2: `1/100000000=0.00000001`, `100/10000=0.01`); if not, exactly 8 digits then `…` (`1/12345=0.00008100…`). No repetend bars for
4..20-digit divisors even when the period is short (`1/3333=0.00030003…`); bars stay for 1..3-digit divisors. A cut whose 8 digits are
all zero shows them (J5: `9/10000000000000000000=0.00000000…`).
`ss02`: `q` or `q r rem` as for short divisors. All-zero divisor of any typed length up to 20: `E` (J3). More than 20 typed divisor
digits, or an A of more than 20 typed digits: nothing (J4). `=?` behaviour is v3.4's (J7).

Worked examples (oracle):

| line | plain | ss02 |
|---|---|---|
| `1/12345=` | `0.00008100…` | `0r1` |
| `1/1024=` | `0.00097656…` | `0r1` |
| `100/10000=` | `0.01` | `0r100` |
| `10000/10000=` | `1` | `1` |
| `1/0001=` | `1` | `1` |
| `1/3333=` | `0.00030003…` | `0r1` |
| `1/100000000=` | `0.00000001` | `0r1` |
| `99999999999999999999/1001=` | `99900099900099900.09890109…` | `99900099900099900r99` |
| `5/0000=` | `E` | `E` |
| `1/00000000000000000000007=` (23 typed digits) | nothing | nothing |
| `9/10000000000000000000=` | `0.00000000…` | `0r9` |

The longest plain result is 20 integer digits + `.` + 8 digits + `…` = 30 glyphs.

## 3. The oracle (`long_div_oracle.py`) and how check4 uses it

`long_div_oracle.Policy` has one field per judgement call; `VARIANTS` holds the default plus one alternative per call
(now the decided policy only).
`LongOracle` is `testlib.Oracle` (v3.4's complete input policy: boundaries, guards, packed lines, prose, Strict sentinel) widened to
divisors of 20 typed digits, with `testlib.compute_result` replaced by `patched_compute_result` so a divisor of 4..20 digits follows the
policy and everything else is v3.4's own oracle. `python3 long_div_oracle.py "1/12345="` prints every variant.
check4 `div-long` classifies each line of the new font as `ok` (default policy), `none` (nothing shown), or `wrong`. It also checks the outlines: each visible result glyph must draw the outline of the same
character in v3.4 (table learned from v3.4's own results), so a glyph that is named right but drawn wrong is caught.
Expected glyph sequence: integer digits `res<d>`, `resPoint`, up to 8 x `res<d>`, then `resCut` only when cut.

## 4. Decisions on the former judgement calls (`decisions.md`)

J1 remainder 0: integer only. J2 a decimal ending within 8 digits: exact, no marker; otherwise 8 digits + `…`, no bars. J3 all-zero
divisor up to 20 typed digits: `E`. J4 more than 20 typed divisor digits: nothing; 4..20 typed digits with leading zeros compute by
value. J5 all-zero truncated digits: `0.00000000…`. J7 `=?`: as v3.4. The checker has one policy and no `alt:` class.

Still not decided by anyone (the checker does not look): the pending form of the marker under a forced cut on HarfBuzz >= 15.2 (cut4
applies the D50 rules unchanged; a new serial layout needs its abort argument redone).

## 5. Running the checkers (all in this directory; at most 3 workers; MEASURED run times are in the lead's report)

```
python3 check4.py --old OLD_FONTS --new NEW_FONTS [--mode mul-equal,div-equal,div-long,regression] [--styles Regular,Strict] [--a-step 1]
python3 check4.py --old old34 --new old34 --mode div-long --expect-none      # self-test: v3.4 must show nothing for long divisors
python3 check4.py --old old34 --new old34 --mode div-long --fake exact|round|dropcut|nothing   # oracle self-test
python3 check4.py --old old34 --new old34 --mode div-equal --doctor swap38|droplast|dupdigit               # negative control
python3 cut4.py --font NEW_FONTS [--versions 2.6.4,3.4.0,8.0.0,11.0.0,15.2.0] [--doctor swap38|droplast]
python3 long_div_oracle.py "1/12345="                                                                        # every policy variant
```
OLD_FONTS / NEW_FONTS: a directory with `GlyphCalc-<style>.ttf` (also found under fonts/ or build/) or one TTF; the
`.display.json` and `.glyphids.json` are looked for beside it, in `build/` and in `../build/`. `old34` in this directory is the v3.4
set (`ba4c645`). Budget cuts use `tests/hb_versions/build/abort/bin/rt4probe-<version>` (the budget-override build of the same
HarfBuzz sources as `build/bin/hbshape-<version>`; `hbshape` has no budget switch). Pass criteria: check4 PASS means 0 differ and
0 wrong in mul-equal / div-equal / regression (regression: differ only) and, in div-long, 0 wrong, 0 none, 0 outline mismatch; cut4 PASS means 0 WRONG, 0 MISLEADING, 0 FALSE_MARK, and no pending block before
HarfBuzz 15.2.
