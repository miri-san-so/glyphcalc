# v3 item 2.8, round 2: `=?` for an aborted expression, on the v2.1 engine

Branch `v3-qmark` (from `main` at tag `v2.1`). Status: **design + prototype behind a build flag; not shipped.**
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
  over their limit or after an abort. Measured in §8.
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

Results: §9 (filled in after the measurements).
