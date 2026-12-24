# v3 item 2.8, round 2: `=?` for an aborted expression, on the v2.1 engine

Branch `v3-qmark` (from `main` at tag `v2.1`). Status (2026-12-24): **merged onto `v3-rc` (the tiered v3.0 engine) as
the default of all three fonts, drawing `stacked:D`; `--qmark off` builds the old `=` (§14). Not tagged.** Sections 1
to 13 are the round-2 work on the v2.1 engine, kept as written.
Every number in this note is marked **measured** (with the command or report that produced it) or
**estimated**.

The first prototype (`research/artifacts/v3/qmark/`, research/v3-research.md §3) was built on the D43 engine,
before the v2 syntax (D52/D53), the HarfBuzz 15.2 fail-closed rework (D51), the round-2 misread fixes (D54) and
v2.1 (D55, D55a). This round re-does the design on the v2.1 pipeline, answers the open questions of the first
round, and measures it with the shipped test harness instead of a side harness.

## 1. Problem

Fail-closed (D33, D51) means an expression whose shaping was cut shows its `=` and nothing after it. That looks
exactly like "this is not an expression". The reader cannot tell "the font gave up" from "the font did not see
a sum". The same is true for an operand over its limit (a 161-digit `+` operand, a 21-digit `×` multiplier):
the line shows a bare `=`.

## 2. What the v2.1 pipeline looks like at the `=`

The `=` passes through these glyphs (glyph_inventory.py, gsub_program.py):

| stage | glyph | meaning |
|---|---|---|
| typed | `equal` | any `=` |
| TAG (Type 8) | `eqAT` / `eqDT` | a digit (or `digit ÷ digit`) is left of it and no guard fired: a *candidate* |
| CONFIRM (Type 6) | `eqC` (+ − chain), `eqX` (×), `eqD0`..`eqD9` (÷ by d) | the whole expression passed the left-boundary and syntax checks: **recognised** |
| CONFIRM | `equal` again | candidate rejected (bad left boundary, hyphen guard, `÷` by 2+ digits, A of × or ÷ over N, ...) |
| PAD .. ZEROS | unchanged | computing; over-limit + − and × with B > N end as `dead` rods |
| SEAL (last forward pass) | `eqDone` | SEAL reached this `=` (also for an over-limit expression, whose rods are `dead`) |
| REVEAL (Type 8) | unchanged | result uncovered right to left from the END glyph SEAL wrote |

Measured on main (uharfbuzz 15.0): `129+871=` ends as `eqDone bq bq bq res1 res0 res0 res0 bq...`; a 161-digit
sum and `5×` a 21-digit B end as `eqDone` followed by `dead` glyphs; a 21-digit A of `×` ends as a plain `equal`.

## 3. Design (prototype, `build_font.py --qmark`)

1. **Recognised `=` draws `=?`.** The confirmed states `eqC`, `eqX`, `eqD0`..`eqD9` and `eqDone` (13 glyphs)
   draw `=` followed by an **underlined `?`**, advance 1200 (two cells). The underline is the result underbar:
   the `?` sits in the first result cell and reads as "result: ?". It also separates the font's mark from a `?`
   the user typed (`x=?` typed shows a plain `?`).
2. **TAG candidates stay plain.** `eqAT` and `eqDT` keep drawing `=`. They are not yet recognised: CONFIRM turns
   most of them back into `equal` (dates `2024-12-23=`, `x1=`, `10-2-3=`). Marking them would put a `?` on text
   that is not an expression whenever an abort lands in TAG or CONFIRM.
3. **REVEAL_EQ** (new, Type 8, `IgnoreLigatures`, rlig only), right after REVEAL:
   `rsub eqDone' @VISIBLE_FINAL by eqShown;`
   `eqShown` is a new glyph drawn as a plain `=`, advance 600. With `IgnoreLigatures` the leading blanks `bq`
   (GDEF ligatures) are skipped, so the lookahead glyph is the leftmost result glyph.
4. **Copy and paste stay `=`.** Every `=?` glyph keeps the display text `=`, so its exported post name is
   `uni003D.<name>` (D49 C-1) and every PDF text layer reads `=`. The marking is a separate list in the display
   map (`qmark_glyphs`), used only by the tests.
5. New glyphs are placed **last** in the glyph order (after `pendingBlock`, the bar and the ss02 ligatures), so
   no existing glyph ID moves: `eqShown` and the outline helper `qmarkTail` (the underlined `?`, shifted one
   cell, zero advance, a component only, like `pendingBlock`).
6. The default build is unchanged: without `--qmark` the generator emits exactly main's program and glyphs
   (checked by md5 of the release fonts rebuilt with `SOURCE_DATE_EPOCH=1798000000`).
7. **Two drawings** (added after the PDF measurement, §9.6): `--qmark` / `--qmark wide` is the drawing above
   (two cells); `--qmark stacked` draws a small `?` **above** the `=` in the same cell (like U+225F `≟`),
   advance unchanged. The GSUB, GDEF, cmap, post and glyph order of the two are byte-identical (measured), so
   every shaping result in §9 holds for both; only outlines and advances differ. The display map carries
   `qmark_style` and `qmark_cells` (cells the mark adds: wide 1, stacked 0) for the width checks.
8. **One-cell design variants** `--qmark stacked:A` .. `stacked:D` (§13): the qmarkTail outline draws the whole
   mark, its own `=` included, in one cell; the same GSUB again. **D is the recommended drawing.**

Why REVEAL_EQ is safe: a plain `=` requires `eqDone` next to a visible result glyph. REVEAL makes a sealed glyph
visible only when its right neighbour is visible (D36), starting from the END, so "the leftmost result glyph is
visible" implies "every result glyph is visible". And SEAL writes the END of an expression only after sealing
every glyph before it, so a visible END implies that every computing pass finished for that expression (D33,
D51). So `eqShown` implies the full, correct result.

## 4. Cut-point table

Engine classes (test_abort_engines.py docstring, D51):
- **≤ 11.x**: an exhausted budget refuses further nested calls; every lookup keeps running.
- **12.0 – 15.1**: the forward pass at the abort stops (made substitutions stay; a cut Type 4 ligature leaves
  its components, D55a); later forward passes are skipped; Type 8 passes run to the end.
- **≥ 15.2**: every pass stops at the abort glyph, Type 8 included, and no later lookup runs.

What one expression shows, by the lookup running at the cut (E = the expression; "left/right of the cut" is
by position in the line):

| cut in | ≤ 11.x (refused nested calls) | 12.0 – 15.1 | ≥ 15.2 |
|---|---|---|---|
| GLUE, TAG | TAG (Type 8, no nested calls) always runs; once calls are refused, CONFIRM's rules stop firing and `eqAT` stays: **bare `=`, nothing** | TAG is Type 8 and finishes; the abort stops CONFIRM: **bare `=`, nothing** | E untagged or `eqAT`: **bare `=`, nothing** (signal gap) |
| CONFIRM | as above | E left of the cut: `=?`, nothing; E right of it: **bare `=`**, nothing | same |
| PAD .. ZEROS, REMFORM (ss02) | rods incomplete; SEAL may still run on others | `=?`, nothing (SEAL skipped; REVEAL finds no END; REVEAL_EQ sees no `eqDone`) | `=?`, nothing |
| SEAL | refused seal calls: re-hidden by REVEAL (D51), `=?`, nothing | E left of the cut: `=` + full result (SEAL done, REVEAL and REVEAL_EQ run); at the cut: re-hidden, `=?`, nothing; right: `=?`, nothing | E left of the cut: `=?` + blocks + last digit; at the cut: `=?` + blocks; right: `=?`, nothing |
| REVEAL | never cut (no nested calls) | never cut (Type 8 finishes) | E right of the cut: `=?` + full correct result; at the cut: `=?` + blocks + true last digits; left: `=?` + blocks + last digit |
| REVEAL_EQ | never cut | never cut | E right of the cut: `=` + full result; left of it: `=?` + full correct result |
| BEADS (ss01), CAPS, CLOSURE | `=` + result | `=` + result (F7: some digits not beads) | `=` + result (F7) |

Reading the table against the rule "a plain `=` never sits next to anything but the full, correct result":
- **Plain `=` + blocks or + partial digits: impossible** on every engine class (REVEAL_EQ runs only after REVEAL
  finished on 15.2, and only next to a visible leftmost result glyph elsewhere).
- **`=?` + full correct result: possible** on ≥ 15.2 (cut in REVEAL or REVEAL_EQ). Harmless: the result shown is
  the right one and the mark only says "unsure".
- **Bare `=`, nothing, on a recognised expression: possible** when the cut is in GLUE, TAG or CONFIRM before the
  `=` was confirmed. This is the old behaviour (a gap in the signal, never a wrong number). In natural shaping it
  needs a budget exhausted by the three cheapest passes (each costs a constant per glyph, the budget is 4096 ops
  per glyph on 12+), so only the forced sweeps reach it (estimated; the sweeps measure how often).
- **`=?` on text that is not an expression: impossible.** Only confirmed `=` glyphs draw it, and CONFIRM confirms
  an `=` only after its leftmost element passed the left-boundary rule in the same left-to-right pass.

## 5. Interactions

| feature | effect |
|---|---|
| D54 written-answer guard (`2+2=5`, `7-9=(-2)`, `2+2=$-3+5=`) | TAG keeps the `=` as `equal` (first matching rule), so it is never a candidate and never `=?`. Same for prose equality `1 = 2+3=` (RT5-A5) and `≠`. |
| Strict | identical mechanism; Strict confirms fewer `=` (start marker rule), and never computes in RTL-script runs (D41): there nothing is confirmed, so nothing is marked. |
| chains, signed chains | `eqC`; the sign slot becomes `bq` (skipped) or the visible minus (a VISIBLE_FINAL glyph), so `-3+1=` reveals `=-2`. A leading sign at the run start (RT5-B1) is not a chain: no mark. |
| `ss02` (D55) | REMFORM_JOIN/SPLIT run before SEAL on hidden glyphs; a cut there (D55a leftovers) stops SEAL: `=?`, nothing. The remainder form's leftmost glyph is a visible digit: REVEAL_EQ fires as in the decimal form. |
| `ss01` beads | BEADS runs after REVEAL_EQ, on visible digits only; REVEAL_EQ never sees a bead. |
| several expressions per line | per expression, as in the cut table; with one cut, every expression left of it is in one row and every one right of it in another. |
| over-limit + − (integer part > 160 digits) | recognised (`eqC`), ZEROS kills the rods (`dead`), SEAL makes `eqDone`: **`=?`**. |
| over-limit × with B > 20 digits (A ≤ 20) | recognised (`eqX`), the grid's top rod overflows (`dead`): **`=?`**. |
| over-limit × or ÷ with A > 20 digits | TAG tags only 20 A digits (`AO` on the 21st) and CONFIRM reverts the whole expression: **bare `=`** (open item of round 1; see §5.1). |
| ÷ by two or more digits (`100/25=`) | not a v2.1 expression (TAG never tags it): bare `=`. v3 §2.1 (multi-digit division) makes it compute. |
| chains of 5+ operands, fractions over 8 digits, `10-2-3=` | not recognised (CONFIRM reverts): bare `=`. The Oracle calls them "not an expression" too. |

### 5.1 A over 20 digits

Closing this gap means a new "over-limit" state family that CONFIRM propagates left to right from the `AO`
glyph: `AO` → `aOver{d}` (10 digit look-alikes), the A tags right of it → `aOver{d}`, the operator → `opOver` (one
per × / ÷ operator glyph), B → `aOver{d}`, and `eqAT`/`eqDT` → `eqOver` (draws `=?`, never sealed). Estimated
cost: about 20 glyphs, 6 CONFIRM rules, and every new state must join the guard and boundary classes that list
the digit and `=` forms (`DIGIT_ANY`, `EQUAL_ANY`, `BAD_PREDECESSOR`, `SPACE_RUN_BLOCKER`, ...).
The left boundary of such an A is *not checkable*: TAG stops counting at 21 digits, so the font cannot tell
`x1234...(25 digits)×5=` (not an expression) from ` 1234...×5=`. Marking it would put `=?` on text that is
not an expression in the Oracle's sense. **Not built in this round**: the cost is in the most guarded part of
the font (RT4/RT5 misreads), and the benefit is a mark on a case that v3 §2.1 (multi-digit division, which
replaces the ÷ path) will change anyway.

## 6. Layout, copy and paste, accessibility

- **Width.** `=?` is two cells. When a result appears, the `?` cell becomes the first result digit, so text after
  the expression moves by (k − 1) cells for a k-glyph result, instead of k cells without the mark: the mark makes
  the shift one cell smaller, never larger. In live typing of a valid expression the `=` never passes through
  `=?` (the shaping of the keystroke that types `=` finishes the result), so the mark only appears for operands
  over their limit or after an abort. Measured in §9.5. (Stacked drawing: no shift at all, §9.6.)
- **Copy, paste, PDF.** The text is the typed text: the `=?` glyph is the `=` character's glyph; its post name is
  `uni003D.<name>`, so Quartz PDFs and Chrome PDFs read `=`. The result is not in the text layer either (D49 C-1).
- **Accessibility.** The mark is visual only. Screen readers, search, copy and paste see `=`, exactly as they do
  not see the result. A reader who cannot see the glyphs gets no signal. This is the honest limit of a font: it
  cannot add text. The docs must say so.
- **A typed `=?`.** A user can type `=?` (`x=?`). The font's mark has the result underline; a typed `?` does not.
  This makes them distinguishable by eye, not by text.

## 7. Test plan (shipped harness, extended)

- `testlib`: the display map carries `qmark_glyphs`; `decode_glyphs(..., mark_qmark=True)` decodes a `=?` glyph
  as `=` + U+E000 (a sentinel); `Oracle.unfinished_equals(text)` lists the recognised `=` that have no result
  (over-limit + − and × with B > N, with every boundary and guard rule of `expressions`), and
  `Oracle.render(..., mark_qmark=True)` puts the sentinel after them.
- `test_harfbuzz`: every existing check unchanged (the sentinel is off there, a `=?` decodes as `=`). For a font
  with `qmark_glyphs`, every suite line is decoded a second time with the sentinel and must equal the marked
  Oracle rendering: 0 `=?` on a valid expression, `=?` exactly on the unfinished ones.
- Abort sweeps (`test_abort_safety`, `test_abort_engines`): the existing outcome classes are unchanged. For a
  font with `qmark_glyphs`, each expression is also classified by its `=`:
  `no_result_marked` (`=?`, nothing: the signal works), `result_marked` (`=?` + full correct result: harmless),
  `pending_marked` (`=?` + blocks), `no_result_unmarked` (bare `=`, nothing: the gap; counted, attributed to its
  lookup), `result_plain` (normal), and two failures: `MISLEADING` (a plain `=` next to blocks, partial digits or
  dead glyphs) and `FALSE_MARK` (a `=?` on an `=` the Oracle does not recognise).
- `REVEAL_EQ` is swept densely (every op) like SEAL and REVEAL.
- CoreText, browsers (known-width rows), live typing, PDF text: run on the prototype fonts.

## 8. Cost estimate (before measuring)

| item | estimate |
|---|---|
| glyphs | +2 (`eqShown`, `qmarkTail`) |
| lookups | +1 top-level (REVEAL_EQ, Type 8, 1 subtable) |
| GSUB | about +50 B |
| WOFF2 | about +100 B (two small outlines) |
| speed | one extra Type 8 pass, a coverage test per glyph: under 2% on short lines |
| sanitizer | unchanged within noise |
| CoreText growth | unchanged (no insertion) |

Results: §9.

## 9. Results (measured on this machine, 2026-12-23/24; reports in `research/artifacts/v3/qmark-v2/results/`)

All runs: targeted, at most 2 processes. "main" = the v2.1 fonts rebuilt from this branch with
`SOURCE_DATE_EPOCH=1798000000` (md5-identical to the repo fonts). "wide" / "stacked" = `--qmark` / `--qmark stacked`.
Fonts and trees: `research/artifacts/v3/qmark-v2/make_test_tree.sh DEST [wide|stacked]`.

### 9.1 Default build unchanged (measured)

The branch's default build is byte-identical to main for TTF, WOFF2, FEA and display map, all three styles
(md5, re-checked after the stacked change). `--qmark` (wide) is also byte-identical to the first prototype build.
The default `tests/browser/test.html` regenerates byte-identical (106 rows).

### 9.2 Cost (measured; `measure_qmark.py`, build statistics)

| | main | wide | stacked |
|---|---|---|---|
| glyphs | 3,166 | 3,168 | 3,168 |
| lookups (top level) | 137 (28) | 138 (29) | 138 (29) |
| subtables Regular / Strict | 641 / 644 | 642 / 645 | 642 / 645 |
| GSUB bytes Regular / Strict | 170,848 / 171,288 | 170,892 / 171,332 (+44) | same as wide |
| TTF bytes Regular | 332,012 | 332,420 (+408) | 332,372 (+360) |
| WOFF2 bytes Regular / Strict / LCD | 36,240 / 36,624 / 36,352 | 36,304 / 36,540 / 36,464 | 36,504 / 36,736 / 36,604 |
| worst + − growth (D29) | 48.25× | 48.25× | 48.25× |

WOFF2 moves by −84 to +264 B: the two outlines plus brotli noise (Strict wide is *smaller* than main).

Speed, uharfbuzz 0.57 (HarfBuzz 15.0), main vs wide Regular shaped alternately in one process, median
(measured; second run with 1,500 rounds, long lines 150):

| line | main µs | wide µs | ratio (run 2) | ratio (run 1) |
|---|---|---|---|---|
| `1+1=` | 299.3 | 299.7 | 1.001 | 1.000 |
| `129+871=` | 440.9 | 441.3 | 1.001 | 1.039 |
| `22/7=` | 38.5 | 38.6 | 1.004 | 1.003 |
| `512*512=` | 482.9 | 484.8 | 1.004 | 1.001 |
| 160 + 160 digits | 15,713 | 16,257 | 1.035 | 1.084 |
| 20 × 20 digits | 6,503 | 6,730 | 1.035 | 1.000 |
| 50 × `12+30=` | 19,258 | 19,072 | 0.990 | 0.932 |
| prose (no `=`) | 62.7 | 63.1 | 1.005 | 0.999 |

Short lines: ≤ 0.5 %. Long lines: −7 % to +8 % between runs on a shared machine, i.e. no cost above the noise.
Sanitizer budget (D21, `test_invariants` check 9 on the stacked build, uharfbuzz): 4.00 % of the binding limit,
GSUB dropped after 25 extra full walks: the same as main (4.0 %, 25; `tests/reports/sanitizer_budget.json`).
Subtables 642 / 16,384 (main 641).

### 9.3 Correctness, no aborts (measured)

| suite | main | wide |
|---|---|---|
| test_harfbuzz --exhaustive Regular | 471,909 / 471,909, 0 aborts | 471,909 / 471,909, 0 aborts; `=?` 1,992 seen = 1,992 expected, 0 next to a result, 0 mismatches (468,879 lines) |
| test_harfbuzz --exhaustive Strict | 471,954 / 471,954, 0 aborts | 471,954 / 471,954, 0 aborts; 1,793 = 1,793, 0, 0 (468,924 lines) |
| test_harfbuzz (3,000/operator) Regular, stacked | | 148,378 / 148,378, 0 aborts; 2,047 = 2,047, 0, 0 |
| CoreText Regular | 3,163 / 3,163, streams = HarfBuzz 3,154 / 3,154 | 3,563 / 3,563 (+400 over-limit lines), streams = HarfBuzz 3,554 / 3,554; 645 = 645, 0, 0 |
| CoreText Strict | 3,163 / 3,163, 3,154 / 3,154 | 3,563 / 3,563, 3,554 / 3,554; 245 = 245, 0, 0 |
| CoreText growth (D29) | 48.25× / 38.8× | 48.25× / 38.8× |

"`=?` seen = expected" means: every recognised `=` without a result draws `=?`, and no other `=` does (Oracle
`unfinished_equals`, both decoders). The edited harness still passes on main's fonts (test_harfbuzz 200/operator
92,066 / 92,066; CoreText 2,058 / 2,058).

**CoreText cap** (`coretext_cap.py`, a W = 700 test build where `1+1=` grows past CoreText's ~128× cap, D29):
main shows `1+1=` with nothing after it; wide shows `1+1=?`. Lines under the cap are unchanged.

### 9.4 Abort sweeps (measured)

Per-`=` states (§7): `MISLEADING` (plain `=` + blocks / partial / dead) and `FALSE_MARK` (`=?` on a non-expression)
are failures; `no_result_unmarked` is the gap, attributed to the lookup at the cut.

uharfbuzz forced aborts (HarfBuzz 15.0, class 12–15.1), wide:

| font | aborted shapings | WRONG | result_plain | no_result_marked | no_result_unmarked | unfinished m / u | MISLEADING | FALSE_MARK | gap by lookup |
|---|---|---|---|---|---|---|---|---|---|
| Regular (main: 5,191, WRONG 0) | 5,821 | 0 | 380 | 7,758 | 928 | 411 / 37 | 0 | 0 | GLUE 295, TAG 224, CONFIRM 164, burners 282 |
| Strict (main: 5,159, WRONG 0) | 5,856 | 0 | 353 | 7,684 | 946 | 609 / 61 | 0 | 0 | GLUE 307, TAG 237, CONFIRM 172, burners 291 |

Real engines (`test_abort_engines`, budget cuts at every op, wide; main's cut counts in brackets; the qmark
corpus adds 3 lines and sweeps REVEAL_EQ densely, so the counts grow):

| engine, font | cuts | WRONG | result_plain | result_marked | pending_marked | no_result_marked | no_result_unmarked | MISLEADING / FALSE_MARK | gap by lookup |
|---|---|---|---|---|---|---|---|---|---|
| 2.6.4 Regular | 5,367 (5,113) | 0 | 552 | 0 | 0 | 5,535 | 2,464 | 0 / 0 | GLUE 1,421, CONFIRM 1,181 |
| 2.6.4 Regular ss02 | 1,657 (1,530) | 0 | 65 | 0 | 0 | 2,080 | 777 | 0 / 0 | GLUE 494, CONFIRM 374 |
| 14.2.1 Regular | 32,090 (24,917) | 0 | 20,826 | 0 | 0 | 30,248 | 4,480 | 0 / 0 | GLUE 1,641, TAG 1,642, CONFIRM 1,409 |
| 14.2.1 Regular ss02 | 5,816 (4,372) | 0 | 3,886 | 0 | 0 | 7,435 | 1,419 | 0 / 0 | GLUE 552, TAG 570, CONFIRM 437 |
| 15.2.0 Regular | 38,900 (30,116) | 0 | 9,752 | 7,088 | 14,283 | 30,993 | 4,487 | 0 / 0 | GLUE 1,641, TAG 1,642, CONFIRM 1,416 |
| 15.2.0 Regular ss02 | 6,784 (5,001) | 0 | 2,228 | 1,202 | 2,173 | 8,171 | 1,423 | 0 / 0 | GLUE 552, TAG 570, CONFIRM 441 |
| 2.6.4 Strict | 5,666 (5,364) | 0 | 552 | 0 | 0 | 5,805 | 2,540 | 0 / 0 | GLUE 1,524, CONFIRM 1,241 |
| 2.6.4 Strict ss02 | 1,669 (1,542) | 0 | 65 | 0 | 0 | 2,080 | 789 | 0 / 0 | GLUE 506, CONFIRM 374 |
| 14.2.1 Strict | 33,587 (26,250) | 0 | 21,168 | 0 | 0 | 31,302 | 4,653 | 0 / 0 | GLUE 1,764, TAG 1,749, CONFIRM 1,485 |
| 14.2.1 Strict ss02 | 5,858 (4,414) | 0 | 3,886 | 0 | 0 | 7,435 | 1,461 | 0 / 0 | GLUE 573, TAG 584, CONFIRM 443 |
| 15.2.0 Strict | 40,489 (31,405) | 0 | 9,783 | 7,202 | 15,408 | 31,541 | 4,660 | 0 / 0 | GLUE 1,764, TAG 1,749, CONFIRM 1,494 |
| 15.2.0 Strict ss02 | 6,837 (5,052) | 0 | 2,228 | 1,202 | 2,173 | 8,220 | 1,464 | 0 / 0 | GLUE 573, TAG 584, CONFIRM 447 |

All 12 sweeps and both uharfbuzz sweeps PASS. Against the cut-point table (§4), measured:
- **A plain `=` next to anything but the full correct result: 0** on every engine (MISLEADING 0).
- **`=?` on a non-expression: 0** (FALSE_MARK 0).
- **`=?` + the full correct result** happens only on 15.2 (7,088 / 7,202 `=`; 1,202 with ss02), with the cut in
  REVEAL or REVEAL_EQ, e.g. `129+871=?1000`, `17/5=?3r2`. Zero on 2.6.4 and 14.2.1, as predicted.
- **The bare-`=` gap** occurs only with the cut in GLUE, TAG or CONFIRM (plus the uharfbuzz sweep's burner
  lookups, which run before GLUE), as predicted. 2.6.4 shows no TAG gap (TAG has no nested calls there).
  Share of no-result `=` that carry the mark (`no_result_marked` / all no-result): 87–89 % on 14.2.1, 15.2 and
  uharfbuzz without ss02, 84–85 % with ss02, 69–73 % on 2.6.4.

### 9.5 Layout: browsers, live typing (measured)

Known-width rows (`make_test_page` + `run_browsers --no-safari`; 8 qmark rows added):

| | main | wide | stacked |
|---|---|---|---|
| Chrome (headless) | 100 / 100 | 108 / 108 | 108 / 108 |
| WebKit (WKWebView) | 89 / 89, 9 known | 97 / 97, same 9 known | 97 / 97, same 9 known |
| Firefox 151 (stock, `--screenshot`) | "no report received" this session | no report (3 runs) | 106 / 106, 2 known |
| Gecko 144 (Playwright build, `gecko_rows.py`) | 98 / 98, 2 known | 106 / 106, same 2 known | 106 / 106, same 2 known |

Stock headless Firefox exits before `document.fonts.ready` on this loaded machine, intermittently and with main's
fonts as well; `gecko_rows.py` measures the same page in Gecko by waiting for the page's own report. Safari was
not run (shared machine).

Live typing (Chrome, textarea / contenteditable / appended text node, character by character): wide 132 cases,
stacked 132 cases, **0 genuine failures** each (main: 114 cases, 0); the bare-editor control still detects the
bug. The new edit case types `3×` + 20 sevens + `= end` (product shown), inserts a 21st seven before `=`, then
Backspace:

| cells of the line | within limit | 21st seven typed (`=?`) | Backspace |
|---|---|---|---|
| wide Regular / Strict | 48 / 49 | 29 / 30 | 48 / 49 |
| stacked Regular / Strict | 48 / 49 | 28 / 29 (= main's width) | 48 / 49 |

So " end" jumps 19 cells with wide (20 without the mark) and exactly as on main with stacked. A valid expression
never shows `=?` while typing: the keystroke that types `=` is shaped as a whole (by construction; every typing
case's final state is checked, intermediate states with `=` are only the edit cases). A 161-digit line is wider
than the page, so it is checked in the two width-measured editors only (the textarea pixel check cannot apply to
a scrolled textarea; only this new case is affected).

### 9.6 PDF text and copy (measured)

`test_pdf_text --qmark-lines` (Chrome, WebKit, Firefox print to PDF; each text layer, and Apple PDFKit
re-extraction of the WebKit and Firefox PDFs):

| | main | wide | stacked |
|---|---|---|---|
| Chrome / WebKit / Firefox text layers, Regular / Strict | 30 / 30, 20 / 20 | 30 / 30, 20 / 20 | 30 / 30, 20 / 20 |
| PDFKit (WebKit PDF, Firefox PDF) Regular | 30 / 30, 30 / 30 | **26 / 30, 26 / 30** | 30 / 30, 30 / 30 |
| PDFKit Strict | 20 / 20 | 20 / 20 | 20 / 20 |
| Preview select-all, Regular (lines) | 30 | **28** | 30 |

Every `=?` copies as `=`: no text layer contains a `?` the user did not type. But with the **wide** drawing,
PDFKit (what Preview copies) joins two pairs of lines: `sum …= 3×777…= end` and `12+30= 5*777…= 17/5= x=? 2+2=5`.
The characters are right and in order; two line breaks are lost. PDFKit's own line selections
(`selectionsByLine`) are correct; its text flow is not. Cause, measured: the same fonts with the `=?` glyphs'
advance set back to 600 (the `?` overhanging) extract 30 / 30. A single `=` character drawn over two cells
breaks PDFKit's text reconstruction. The stacked drawing keeps one cell and extracts exactly.

(The 161-digit `+` line is not in the PDF set: wider than the page, Chrome clips it and PDFKit merges it with main's
fonts too. Over-limit `+` ends in the same sealed glyph as `5×` 21 digits, which is in the set.)

### 9.7 Not measured

- DirectWrite (Windows), Safari (shared machine), Firefox print on Windows or Linux.
- `test_invariants` before it knew the qmark build (stacked tree, `results/invariants-stacked.log`): 24 FAIL =
  4 checks × 6 font files, all of them main's counts (28 top-level lookups, main's 3,166-glyph inventory and its
  post names). Fixed in §13.3; `test_hb_versions` measured in §13.3.
- Screen readers: nothing to measure, the mark is not text (§6).

## 10. Verdict: ADOPT WITH CHANGES

The mechanism is right. On every engine class and in every sweep, a plain `=` stands only next to the full,
correct result (0 MISLEADING in 14 sweeps), a `=?` stands only on a recognised expression (0 FALSE_MARK), and the
shaping is unchanged everywhere else (all suites, CoreText streams identical). It costs 2 glyphs, 1 Type 8
lookup, 44 GSUB bytes and no measurable time; the sanitizer budget is unchanged on all six HarfBuzz builds. It
turns most fail-closed bare `=` into a visible "unsure": 84–89 % of no-result `=` on 14.2+ and 15.2, and the
CoreText growth cap case.

The changes:
1. **Ship a one-cell drawing, and of those `stacked:D`** (§13): `=` and `?` side by side, condensed into the `=`'s
   own cell, the `?` at full digit height. The two-cell drawing loses line breaks when a Quartz PDF is copied in
   Preview (26 / 30, measured) and shifts layout by a cell; every one-cell drawing has zero layout change against
   main and exact PDF text (D measured: §13.3). Of the one-cell drawings, D has the tallest `?` (700 units,
   9.8 px at 14 px) and reads as `=?` at 12–14 px in both colour schemes (contact sheet). The first stacked
   drawing (a 265-unit `?` above the `=`) reads as a dot at 20 px and is not recommended.
2. Done in this round: `test_invariants` follows the build (§13.3); `test_hb_versions` passes on D.
3. **Document the limits**: visual only (§6); a bare `=` remains for cuts in GLUE, TAG and CONFIRM and for ×/÷ with
   A over 20 digits (§5.1, not built); on HarfBuzz ≥ 15.2 a `=?` may stand next to a full, correct result.

`=?` can be made unambiguous on 15.2 in the sense of the goal (a plain `=` never sits next to anything else than
the full correct result: measured). The mark itself is not complete on 15.2: it can stand next to a correct result
(harmless) and is missing for cuts before CONFIRM (the old behaviour).

## 11. Open risks

- **Gap before CONFIRM**: 4,692–5,007 bare `=` per non-ss02 sweep on 14.2+ (12–13 % of the no-result and unfinished `=`),
  all with the cut in GLUE, TAG or CONFIRM (measured, forced sweeps). Natural shapings exhaust the budget there
  only for very long lines (estimated).
- **× / ÷ with A over 20 digits**: bare `=` (§5.1). Not built; its left boundary cannot be checked.
- **`=?` + correct result on ≥ 15.2** (7,088 / 7,202 `=` in the sweeps): harmless, possibly confusing.
- **Visual only**: no signal for screen readers, search, copy and paste.
- **D's look**: its `=` is narrower (210 vs 360 units) and starts nearer the previous glyph (x 40 vs 120) than
  every other `=`; it reads as the two characters `=?`, which is the meaning, but a typed `=?` (two cells) and the
  mark (one cell) differ only in width and the underline-free `?`. Judged by eye on the contact sheet, not with
  readers.
- **Not measured**: DirectWrite, Safari, readers' legibility.
- **Stock headless Firefox** gave "no report received" intermittently on this machine (main's fonts too); Gecko
  was also measured through Playwright's build (144).

## 12. Draft decision-log entry (not in DECISION-LOG.md)

Status (2026-12-24): adopted on `v3-rc` as drafted, on the tiered engine (D56); the v3.0 figures are in §14. The entry
is still a draft: DECISION-LOG.md is left to the orchestrator.

> **D57 (draft) — `=?` for an unfinished expression (v3 item 2.8).** A recognised `=` (after CONFIRM: eqC, eqX,
> eqD0..eqD9; and the sealed eqDone) draws `=?` inside the `=`'s own cell: a condensed `=` and a full-height `?`
> side by side (`stacked:D`, advance unchanged). REVEAL_EQ (Type 8, IgnoreLigatures, right after REVEAL) turns a
> sealed `=` next to a visible result glyph into the plain eqShown. The display text stays `=` (post name
> `uni003D.*`), so copy, paste and PDF text read `=`. Measured (research/v3-qmark-v2.md §9 and §13; the sweeps on
> the two-cell build, whose GSUB is byte-identical to D's): 0 plain `=` next to anything but the full correct
> result and 0 `=?` on a non-expression in 14 abort sweeps (uharfbuzz; HarfBuzz 2.6.4, 14.2.1, 15.2.0; Regular
> and Strict; ss02); all suites, invariants (327 / 327) and the six-version matrix pass; +2 glyphs, +1 lookup,
> +44 GSUB bytes, no measurable time, sanitizer budget unchanged; PDF text exact on Chrome, WebKit, Firefox and
> PDFKit; no layout change. Rejected: the two-cell drawing (`=` + underlined `?`: Apple PDFKit loses line breaks
> around it, 26 / 30 lines) and the small `?` above the `=` (a dot at 20 px). Limits: visual only; a bare `=`
> remains for cuts in GLUE, TAG and CONFIRM and for × / ÷ with A over 20 digits; on HarfBuzz ≥ 15.2 a `=?` can
> stand next to the full, correct result.

## 13. Design pass on the one-cell mark (measured)

### 13.1 Drawings

All are one cell (advance 600, like `=`), built with `build_font.py --qmark STYLE`, and share the GSUB of §9
(byte-identical). Shapes in `constants.QMARK_VARIANT_SHAPES`, drawn with the font's hexagonal segment bars.

| style | drawing |
|---|---|
| `stacked` | the plain `=` plus a 265-unit `?` of thin solid bars above it (§3, item 7) |
| `stacked:A` | a lowered, tighter `=` (bars centred at 70 and 220, lower 55 % of the cap height) and a 467-unit `?` above it |
| `stacked:B` | `≟` proportions: the `=` slightly lowered (175 / 335), a 335-unit `?` (about 45 % of the cap height) |
| `stacked:C` | a dashed `=` (each bar in two pieces, centred at 100 / 250) and a 420-unit `?` |
| `stacked:D` | a condensed `=` (x 40–250, at the plain `=`'s heights) and a full-height `?` (x 310–560, 0–700) side by side |

### 13.2 Legibility (`design_sheet.py`; `results/design_sheet.png`, `results/design_sheet_14px_zoom.png`, `results/design_metrics.json`)

Contact sheet: the line `x1=y 129+871= 3×777777777777777777777= end` (a plain `=`, a correct result, the mark) in
each drawing at 12, 14, 16, 20, 24 and 48 px, black on white and white on black (hb-view: HarfBuzz + FreeType).
Metrics at 14 px (own rasterizer: 16× supersampled, box-filtered, no hinting); "diff" is the summed coverage
difference from the plain `=` in fully-different pixels (the plain `=` itself has 9.5 px of ink):

| drawing | diff vs `=` (px) | diff / `=` ink | `?` height (units / px) | ink rows | at 14 px, by eye |
|---|---|---|---|---|---|
| main `=` | 0 | 0 | – | 3 | – |
| wide (two cells) | 20.2 | 2.13 | 830 / 11.6 (with the underbar) | 10 | clear `=?` |
| stacked | 4.6 | 0.49 | 265 / 3.7 | 7 | a dot over `=`; easy to miss |
| A | 21.4 | 2.26 | 467 / 6.5 | 11 | clear `?`; the two `=` bars nearly merge into one thick bar |
| B | 20.9 | 2.20 | 335 / 4.7 | 8 | small `?`; readable at 16 px and up |
| C | 14.9 | 1.57 | 420 / 5.9 | 8 | the dashed `=` reads as dots |
| **D** | 16.1 | 1.70 | **700 / 9.8** | 9 | **reads `=?` at 12 px and up, both schemes** |

Every drawing differs from the `?` glyph by 19.6–22.2 px. A and B differ most from `=` in pixels because they move
the `=` bars; D keeps the `=` where it is and adds the tallest `?`, and is the only one whose `?` is a full-size
`?` at 12–14 px. **Recommendation: D** (A second, if a `=` of normal width matters more than the `?`).
All five remain buildable for the choice.

### 13.3 D measured (fonts from `make_test_tree.sh DEST stacked:D`)

| test | result |
|---|---|
| PDF text (`test_pdf_text --qmark-lines`) | Chrome, WebKit, Firefox text layers 30 / 30 and 20 / 20; PDFKit 30 / 30 and 20 / 20; Preview select-all 30 lines; the only `?` is the typed one |
| browser rows | Chrome 108 / 108; WebKit 97 / 97 (main's 9 known rows); stock Firefox 151 106 / 106 (2 known); Gecko 144 106 / 106 |
| live typing (Chrome) | 132 cases, 0 genuine failures; edit-limit 48 → 28 → 48 cells (Regular), 49 → 29 → 49 (Strict): main's widths |
| outline decoder (`decoder_check.py`) | all 13 marked glyphs decode as `=` + mark; `=`, `?`, `≠` decode as themselves, unmarked, with outlines unlike the mark; a typed `≟` (U+225F, not in the font) decodes to its source character; mixed lines (`x=? 1≟2 2≠3 1=1`, over-limit + and ×) equal the Oracle. Same for wide, stacked, A, B, C |
| `test_outline_decoder` (subset fonts, glyph shapes) | D: 0 failures; main's fonts with the changed decoder: 0 failures |
| `test_invariants` (now qmark-aware) | D: 327 / 327 (main's checks, plus one `0q` check per font file that the font and its display map agree); main's fonts with the new test: 321 / 321 = the committed 318 + the 3 sanitizer checks that report skipped; default build unchanged (md5) |
| `test_hb_versions` (2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0) | 12 / 12 version-font runs PASS; worst sanitizer budget 8.063 % / 8.068 % (Regular / Strict, 2.6.4), identical to main |

`test_invariants` changes (conditional on the build; main's fonts give main's results): the expected top-level
lookups come from the font (REVEAL_EQ present when the font holds eqShown), the inventory from the display map's
`qmark_style`, REVEAL_EQ's inner type (8) and flag (IgnoreLigatures) are listed, and SEAL may be followed by
REVEAL, REVEAL_EQ, CLOSURE in a qmark build only.

## 14. The v3.0 default on the tiered engine (`v3-rc`, measured 2026-12-24)

**Merge.** `v3-qmark` was merged onto `origin/v3-rc` at `23a84b7` (tiered rods W1 = 20 as the default engine, the
keycap fix, the cmap-aware outline decoder, display-map lookup lists, the proof regression). Resolved conflicts:
- `constants.top_level_lookups(tier1_digits, qmark)`: one function; REVEAL_EQ follows REVEAL in either engine.
  `TOP_LEVEL_LOOKUPS` (the shipped list) is the tiered list with REVEAL_EQ, 35 entries.
- `build_font.py --qmark STYLE|off`, default `stacked:D` (`constants.DEFAULT_QMARK_STYLE`). Like a non-default
  `--tier1-digits`, anything but the default needs `--variant-name` (and `--output-dir`), so a variant never
  replaces a shipped font; the "GlyphCalc Qmark" family of the prototype is gone. The display map lists the
  lookups (`top_level_lookups`, with REVEAL_EQ) and the `=?` keys; the test tools take both from there.
- Glyph order: the tier glyphs stay where v3-rc put them; `eqShown` and `qmarkTail` are appended last, so no
  other glyph ID moves (3,409 glyphs).
- `test_invariants`: v3-rc's build-aware approach is kept (`TIERS_BUILD`, set once from the build's stats and
  display map); the `=?` drawing joins it (`KEY_QMARK_STYLE`), the inventory is built with tiers and the drawing,
  and check 0q compares the font, its display map and the build.
- `test_harfbuzz`: the sharded runners return each chunk's `=?` counters, merged into the report.
- `test_abort_safety` / `test_abort_engines`: lookup lists from the display map; the qmark corpus lines when the map
  has the mark; reports keep their style names (no `-qmark` suffix now that the mark is the default). New:
  `qmark_states_by_lookup`, the per-'=' states of every cut keyed by the lookup at the cut.
- Outline decoder: v3-rc's cmap-reached empty glyph rule and the `=?` recognition merged without a conflict.

**Default build (measured).** `SOURCE_DATE_EPOCH=1798000000 python3 src/build_font.py` is reproducible (md5 equal
over two builds, and equal to the font `run_all.sh` built). `--qmark off --variant-name Plain` gives GSUB, GDEF,
glyf, hmtx, cmap, post and the glyph order byte-identical to v3-rc's committed Regular. Cost against that:
+2 glyphs, +1 lookup (144, 35 top-level), +1 rule, GSUB +44 B (189,272 B), TTF +284 B; WOFF2 39,336 B (+424 B against
v3-rc's committed font; WOFF2 size moves by a few hundred bytes with the build timestamp, so this is loose).

**Full run (measured).** `SOURCE_DATE_EPOCH=1798000000 sh tests/run_all.sh --no-safari --parallel`: ALL GREEN, 22
steps, 0 skipped, 862 s for the parallel steps (log `research/artifacts/v3/rc/run_all-parallel-no-safari-qmark.log`;
a first run had skipped the version matrix and the engine sweeps because the HarfBuzz builds were not linked into
this worktree; they were linked from the main checkout and everything re-run). Invariants 324 / 324; HarfBuzz
471,931 / 471,931 and 471,976 / 471,976 with the `=?` check on 468,901 / 468,946 lines (1,988 / 1,798 marks, all
expected, none next to a result); CoreText 3,570 / 3,570 per font, streams identical to HarfBuzz; browsers Chrome
108 / 108, Firefox 106 / 106, WebKit 97 / 97; live typing 0 genuine failures; PDF text 27 / 27 and 18 / 18 (with
`--qmark-lines`, run separately: 30 / 30 and 20 / 20 on Chrome, WebKit, Firefox and PDFKit,
`results/pdf-text-v3.0-default-qmark-lines.json`); hb-versions 12 / 12, worst sanitizer budget 7.90 % / 7.91 %
(2.6.4, same as v3-rc); sanitizer headroom 22 / 21 re-walks; coverage 17,736 / 17,736 reachable.

**Cut-point table on the tiered engine (measured).** The tiered pipeline adds EXPAND (Type 2), UNHIDE (Type 1) and
FETCH_1L..FETCH_4L (Type 8) after the short FETCH_1..FETCH_4, all after CONFIRM. So the prediction of §4 carries
over: a cut in any of them (or in NORMALIZE) leaves the recognised `=` drawn `=?` with no result, and the bare-`=`
gap stays where it was, in GLUE, TAG and CONFIRM. `research/artifacts/v3/qmark-v2/tiers_cut_table.py` reads the
run's reports (`results/tiers-cut-table.json`, `.log`); `tiered + NORMALIZE` counts the `=` at cuts in FETCH_1..4,
EXPAND, UNHIDE, FETCH_1L..4L and NORMALIZE:

| sweep | cuts | WRONG | result_plain | result_marked | pending_marked | no_result_marked | no_result_unmarked | unfinished m / u | MISLEADING / FALSE_MARK | tiered + NORMALIZE: `=` marked / bare | gap by lookup |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2.6.4 Regular | 6,215 | 0 | 647 | 0 | 0 | 6,326 | 2,888 | 231 / 138 | 0 / 0 | none cut | GLUE 1,657, CONFIRM 1,369 |
| 2.6.4 Regular ss02 | 1,657 | 0 | 65 | 0 | 0 | 2,080 | 777 | 201 / 91 | 0 / 0 | none cut | GLUE 494, CONFIRM 374 |
| 14.2.1 Regular | 30,139 | 0 | 14,191 | 0 | 0 | 31,085 | 5,149 | 1,354 / 212 | 0 / 0 | 10,038 / 0 (EXPAND, UNHIDE not cut) | GLUE 1,881, TAG 1,882, CONFIRM 1,598 |
| 14.2.1 Regular ss02 | 5,136 | 0 | 2,346 | 0 | 0 | 6,583 | 1,419 | 1,202 / 140 | 0 / 0 | 1,724 / 0 (EXPAND, UNHIDE not cut) | GLUE 552, TAG 570, CONFIRM 437 |
| 15.2.0 Regular | 36,616 | 0 | 4,633 | 5,724 | 14,088 | 32,062 | 5,157 | 2,202 / 212 | 0 / 0 | 14,105 / 0 (all 11 cut) | GLUE 1,881, TAG 1,882, CONFIRM 1,606 |
| 15.2.0 Regular ss02 | 6,315 | 0 | 1,039 | 971 | 1,942 | 7,878 | 1,423 | 1,784 / 140 | 0 / 0 | 2,980 / 0 (all 11 cut) | GLUE 552, TAG 570, CONFIRM 441 |
| 2.6.4 Strict | 6,517 | 0 | 647 | 0 | 0 | 6,596 | 2,967 | 355 / 225 | 0 / 0 | none cut | GLUE 1,763, CONFIRM 1,429 |
| 2.6.4 Strict ss02 | 1,669 | 0 | 65 | 0 | 0 | 2,080 | 789 | 201 / 91 | 0 / 0 | none cut | GLUE 506, CONFIRM 374 |
| 14.2.1 Strict | 31,806 | 0 | 14,533 | 0 | 0 | 32,309 | 5,322 | 2,259 / 345 | 0 / 0 | 10,760 / 0 (EXPAND, UNHIDE not cut) | GLUE 2,004, TAG 1,989, CONFIRM 1,674 |
| 14.2.1 Strict ss02 | 5,178 | 0 | 2,346 | 0 | 0 | 6,583 | 1,461 | 1,203 / 139 | 0 / 0 | 1,724 / 0 (EXPAND, UNHIDE not cut) | GLUE 573, TAG 584, CONFIRM 443 |
| 15.2.0 Strict | 38,514 | 0 | 4,676 | 5,845 | 15,218 | 32,939 | 5,331 | 3,770 / 347 | 0 / 0 | 14,985 / 0 (all 11 cut) | GLUE 2,004, TAG 1,989, CONFIRM 1,685 |
| 15.2.0 Strict ss02 | 6,371 | 0 | 1,039 | 971 | 1,942 | 7,942 | 1,464 | 1,786 / 140 | 0 / 0 | 3,015 / 0 (all 11 cut) | GLUE 573, TAG 584, CONFIRM 447 |
| uharfbuzz 15.0 Regular | 5,084 | 0 | 218 | 0 | 0 | 6,567 | 1,050 | 323 / 37 | 0 / 0 | 2,926 / 0 (EXPAND, UNHIDE not cut) | GLUE 335, TAG 254, CONFIRM 186, burners 312 |
| uharfbuzz 15.0 Strict | 5,098 | 0 | 211 | 0 | 0 | 6,431 | 1,068 | 517 / 61 | 0 / 0 | 2,940 / 0 (EXPAND, UNHIDE not cut) | GLUE 347, TAG 267, CONFIRM 194, burners 321 |

(3.4.0, 8.0.0 and 11.0.0 ran too, in the same step: their `=` state totals equal 2.6.4's, 0 / 0.) Reading it:
- **MISLEADING 0 and FALSE_MARK 0 in every sweep.** WRONG 0 everywhere.
- **Do the tiered FETCH and NORMALIZE add cut points before CONFIRM? No.** They run after CONFIRM, and every `=`
  at a cut in them is `=?` (0 bare in 14 sweeps). On 2.6.4 to 11.x no cut lands in them at all: those engines
  only refuse nested calls, and these lookups make none. EXPAND and UNHIDE are cut only on 15.2.0 (155 to 204
  cuts per non-ss02 sweep, measured in `lookup_hits`); on 14.2.1 and uharfbuzz 15.0 the prefix costs show they
  charge no ops there, so no budget can end inside them (the sweep requires a hit in every lookup that charges).
- **`=?` + the full correct result** only on 15.2.0 (5,724 / 5,845 `=`; 971 with ss02), cuts in REVEAL or
  REVEAL_EQ, as on v2.1.
- **Mark coverage** (`no_result_marked` / all no-result `=`): 86 % on 14.2.1 and 15.2.0 without ss02, 82–85 % with
  ss02, 69 % on 2.6.4, 86 % on uharfbuzz (v2.1 engine: 87–89 %, 84–85 %, 69–73 %); the tiered engine changes
  the shares only through the different corpus.

**Proof regression at n = 3 (measured; `research/v3-proof.md` §13).** The proof reads `=?` glyphs as `=` plus the
mark, so a `=?` left next to a result is a broken cell. Shipped Regular PROVEN; small frames W3, W3/W1 1, W3/W1 2
PROVEN with the overflow shapes expecting `=?`; mutation checks as expected; removing REVEAL_EQ from the model
refutes all 27 shapes.

**Not done.** Real Safari, DirectWrite, readers' legibility; `prove_chains.py` and the n = 8 proofs were not re-run.

