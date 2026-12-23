# RT4-A: text-level misreads and policy holes (final red team, round 1, attacker A)

**Target:** `main` at `80d0e45` (D43 build: N×N multiply, N = 20; + and − at W = 169), fonts
`glyphcalc/fonts/GlyphCalc-{Regular,Strict}.ttf`.

**Promise under attack:** "correct or no result, never wrong-looking". A line is wrong-looking when the font draws
digits that a reasonable reader takes as a false or unintended answer. That includes lines where the font matches
the Oracle but the Oracle's policy is itself wrong, as in D42.

**Reproduction:** `python3 research/artifacts/rt4/attack_a.py`. It covers every input below: 133 lines, each
shaped with Regular, Strict and Strict with a leading space. It prints what a reader sees and compares it with
`attack_a-observed.json`; all 133 lines reproduce.
- `--hb-versions` adds the six patched HarfBuzz builds (2.6.4 to 15.2.0).
- `--screenshots` renders the key lines in headless Chrome and Firefox: `attack_a-chrome.png` and
  `attack_a-firefox.png`, in `research/artifacts/rt4/`.

**Notation:** `[[…]]` is a computed (underlined) result. `\u0304` stands for the font's single generic
combining-mark glyph, which draws a short bar above its base whatever the mark is. "Strict+sp" means the line with
Strict's start marker, a leading space.

**Engines used:**
- uharfbuzz (HarfBuzz 15.0) in-process.
- The six patched HarfBuzz drivers (`tests/hb_versions/build/bin` of the main checkout).
- Chrome and Firefox, headless.
- CoreText was **not** run, because the brief excludes the shared CoreText batch helper. CoreText statements below
  are inferences from its documented fallback behaviour (README, "CoreText vs HarfBuzz on accents") and are marked
  as such.
- No shaping aborted.

## Summary (ranked by severity × likelihood in real text)

| # | finding | class | fonts / engines | severity | likelihood |
|---|---|---|---|---|---|
| A1 | `1 + 2*3=` shows `6`, `10 - 3+2=` shows `5`: an operator, then spaces, then A computes only the right operand | ORACLE-GAP | **both fonts, every engine** (Chrome, Firefox, all 6 HarfBuzz) | high | medium-high |
| A2 | `2+2≠5` shows `2+2=45`; `1+1≠3` shows `1+1=23`. HarfBuzz decomposes `≠` into `=` + U+0338, the font computes, and the slash becomes a generic bar | WRONG (font ≠ oracle) | Regular, and Strict after a space; every HarfBuzz version and **Chrome**. Firefox is fine; CoreText is inferred fine. Both fonts draw `a≠b` as `a=̄b` | high | medium |
| A3 | `3-5=–2` shows `-2–2`; `5+3=$9` shows `8$9`; `1+1=>2` shows `2>2`. A written answer starting with an en dash, a currency sign, a bracket, a comparison or a decimal comma does not guard `=` | ORACLE-GAP (a D42 recurrence) | both fonts, every engine | medium | medium |
| A4 | `2·3+4=` shows `7`, `10–3+2=` shows `5`, `1⁄2+1=` shows `3`: a look-alike operator the font does not cover ends the run | ORACLE-GAP | Regular (Strict shows no result), every engine | high | low-medium |
| A5 | The letters O, l and S are drawn exactly like 0, 1 and 5: `2+2=OK` reads `2+2=40K`, `1+1=S` reads `1+1=25` | WRONG-looking glyphs | both fonts, every engine | high | low |
| A6 | `1 000+1=` with an EN SPACE shows `1`; `2+2=　5` with an IDEOGRAPHIC SPACE shows `4`. U+2000–2006, U+205F and U+3000 are not `SPACE_LIKE_CHARS` | INCONSISTENT | **Firefox** wrong (screenshot); HarfBuzz/Chrome guard them; CoreText inferred wrong | high | low |
| A7 | A tab is not a space: `2+2=⇥5` shows `2+2=4⇥5`; `1⇥000+1=` shows `1` | ORACLE-GAP | both fonts (the `1⇥000` case in Regular only), every engine | medium | low-medium |
| A8 | Strict computes the last link of a run-on chain: ` 2+2=5+1=` shows `6`, ` 1+1=2+3=` shows `5` | INCONSISTENT / ORACLE-GAP | Strict only | medium | low |
| A9 | `𝟏29+871=` (mathematical bold 1) shows `900`. Digits the font does not cover end the run in front of A | ORACLE-GAP | Regular only | medium | low |
| A10 | A combining mark right after `=` does not guard it: `2+2=` + CGJ + `5` shows `2+2=45` | ORACLE-GAP + INCONSISTENT (HarfBuzz 2.6.4 vs ≥ 3.4) | both fonts | medium | very low |
| A11 | The Oracle and decoder model default-ignorables and decomposed marks wrongly. The font is safer than the Oracle, but no test covers these inputs | TEST-TOOL | n/a | n/a | n/a |
| A12 | The README still documents one-digit `×` (`12×34=` is in the "left alone" list, but it computes 408). "`x=12+3=` (Strict)" in the same list reads as if Strict leaves it alone; it computes 15 | DOC | n/a | low | n/a |

The six HarfBuzz versions agree on every line except one (A10's CGJ line). Every finding except A2 (HarfBuzz
only) and A6 (non-HarfBuzz only) holds on every HarfBuzz version and in both browsers.

---

## A1 (high × medium-high): "operator, spaces, A" computes the right operand alone

**Inputs and what both fonts show** (Regular, Strict, and Strict+sp are identical, on all six HarfBuzz versions, in
Chrome and in Firefox):

| input | shows | a reader expects |
|---|---|---|
| `'1 + 2*3='` | `1 + 2*3=[[6]]` | 7, or nothing |
| `'10 - 3+2='` | `10 - 3+2=[[5]]` | 9 |
| `'1 + 2+3='` | `1 + 2+3=[[5]]` | 6 |
| `'100 - 20+5='` | `100 - 20+5=[[25]]` | 85 |
| `'8 / 2+2='`, `'8 \xf7 2+2='` | `…=[[4]]` | 6 |
| `'2 \xd7 3+4='`, `'2 * 3+4='` | `…=[[7]]` | 10 |
| `'- 5+3='`, `'\u2212 5+3='` | `…=[[8]]` | −2 |
| `'1 +\xa02*3='` (NBSP) | `…=[[6]]` | 7 |
| `'2*3 + 4*5='` | `…=[[20]]` | 26 |
| `'=1 + 2*3='` | `…=[[6]]` | 7 |
| `'2 x 3+4='` | `…=[[7]]` | 10 (letter x used as times) |

**Why it happens.** The left boundary rule (Oracle `left_boundary_ok`, TAG/CONFIRM, D35/D40) treats a space as a
valid boundary unless a digit comes before the spaces. An **operator** before the spaces is accepted. Without
spaces the same lines are safe: in `1+2*3=` the `+` is a bad predecessor, so the line shows nothing. Mixed spacing
undoes the chain guard and the precedence guard. Spacing low-precedence operators while keeping `*` tight is the
usual way people write `2 + 3*4`, so this is the most likely wrong-looking line in ordinary text. **Strict is no
protection here**, because a space is its start marker.

**Expected:** no result (the line is a chain).

**Fix (touches D35, D40, Oracle):**
- Add an "operator, spaces, A" rule next to the "digit, spaces, A" rule of D40.
- CONFIRM already carries `spD` rightwards along a space run that starts after a digit. Start the same chain (or a
  second state glyph) after any operator glyph: `+ - − * × / ÷`, and after A4's look-alike blockers once they are
  covered. A tag that follows such a run is invalid.
- Cost: O(1) per glyph and no new lookup. The order is unchanged.
- Oracle: `text[before_spaces] in DIGIT_ANY_CHARS + ALL_OPERATOR_CHARS` → invalid.
- D35 is unaffected: `1+1= 2+2=` has `=` before the space, not an operator.
- Residual: `2 x 3+4=` (letter x). Either add `x`/`X` when they stand between "digit, spaces" and "spaces", or
  document it.
- Regression lines: the table above.

## A2 (high × medium): `≠` becomes `=` and a result appears before the author's number

**What HarfBuzz does.** GlyphCalc has no glyph for U+2260 `≠`, but it covers both parts of its canonical
decomposition: `=`, and U+0338 through the 0300–036F combining-mark range. HarfBuzz's normaliser therefore
decomposes `≠` into `=` + U+0338 and keeps it in the run, the same mechanism the README describes for `é`. Chrome
shapes with the primary font first and falls back only for `.notdef`, so it keeps GlyphCalc's output. TAG sees
`A op B =` followed by a mark, not a digit, so the `=` is not guarded.

| input | Regular | Strict | Strict+sp | Firefox (both) |
|---|---|---|---|---|
| `'2+2\u22605'` (2+2≠5) | `2+2=[[4]]\u03045` reads **2+2=45** | `2+2=\u03045` reads **2+2=5** | `2+2=[[4]]\u03045` | `2+2≠5` |
| `'1+1\u22603'` | `1+1=[[2]]\u03043` reads **1+1=23** | `1+1=\u03043` | `1+1=[[2]]\u03043` | `1+1≠3` |
| `'2\xd73\u22605'` | `2×3=[[6]]\u03045` reads **2×3=65** | `2×3=\u03045` | `2×3=[[6]]\u03045` | `2×3≠5` |
| `'2+2\u2260'` | `2+2=[[4]]\u0304` | `2+2=\u0304` | computes | `2+2≠` |
| `'2+2=\u03385'` (explicit NFD) | `2+2=[[4]]\u03045` | `2+2=\u03045` | computes | the same, explicitly decomposed |
| `'1+1\u2260 3'` | `1+1=[[2]]\u0304 3` | no result | computes | `1+1≠ 3` |
| `'a\u2260b'`, `'3\u226e2+1='` | `a=\u0304b`, `3<\u03042+1=` (no result) | the same | the same | correct |

- The pattern is the same on all six HarfBuzz versions and in Chrome (`attack_a-chrome.png`, rows A2): the slash
  is drawn as a short bar above the next glyph.
- Firefox matches fonts per character before shaping and takes `≠` from a fallback font, so it shows the line
  correctly (`attack_a-firefox.png`).
- CoreText (inferred): `≠` goes to a fallback font, so the line is correct. The explicit `=` + U+0338 form would
  compute there too.
- Even without a computation, **the font turns a true statement into a false one**: Strict `2+2≠5` reads
  `2+2=5`. In Regular the computed `4` sits right before the author's `5`, so the line reads as the false
  equation `2+2=45`.
- `≠` written without spaces is common in mathematical text: `x≠0`, `1+1≠3`, Orwell's `2+2≠5`.
- The Oracle does not model this decomposition, so the font differs from the Oracle. This is a genuine **WRONG**
  that no test exercises.

**Fix (touches RT1-2 coverage, D42 right guard, README "accents" note):**
1. Map U+2260 (and U+226E `≮`, U+226F `≯`) to real glyphs: `=`, `<`, `>` with a slash. HarfBuzz then never
   decomposes them. They are not `=`, so `2+2≠5` is not a candidate.
2. Right guard: TAG leaves `=` alone when it is followed by a combining-mark glyph. That covers the explicit NFD
   form, A10, and any future decomposition.
3. Oracle and tests: add `≠ ≮ ≯` and `=` + mark lines to the RT1 cases.
4. Consider whether one shared "bar" glyph for every mark in U+0300–036F is right at all. It draws U+0338 and
   U+0336 (strike-through, used for "s̶t̶r̶i̶k̶e̶" text) as an overbar, so struck-out numbers look un-struck.

## A3 (medium × medium): written answers that D42 does not recognise

D42 guards `=` followed, directly or across spaces, by `+ - − .` and then a digit. Other ways of writing an answer
are not guarded. They show **two answers glued together**, or the font's answer next to a contradicting one, in
both fonts and on every engine (`attack_a-chrome.png` / `-firefox.png`, rows A4):

| input | Regular and Strict+sp show |
|---|---|
| `'3-5=\u20132'` (en dash as minus) | `3-5=[[-2]]\u20132`, which reads `-2–2` |
| `'7-9= \u20132'` | `7-9=[[-2]] \u20132` |
| `'3-5=\u20112'`, `'3-5=\u20122'`, `'3-5=\u20142'`, `'3-5=\ufe632'`, `'3-5=\uff0d2'` | `3-5=[[-2]]…2` |
| `'5+3=$9'`, `'5+3= $9'`, `'3*4=$12'` | `5+3=[[8]]$9`, which reads `8$9` (and contradicts the author's 9) |
| `'5+3=\u20ac9'`, `'5+3= \u20ac9'`, `'2+2=\xa35'` | `5+3=[[8]] €9` |
| `'2+2=,5'` (decimal comma) | `2+2=[[4]],5`, which reads **4,5** (4.5 in most of Europe) |
| `'2+2=\xb75'` (UK decimal point) | `2+2=[[4]]·5`, which reads 4·5 |
| `'1+1=>2'`, `'2+2=<3'` | `1+1=[[2]]>2`, which reads the false `2>2`; `2+2=[[4]]<3` reads `4<3` |
| `'2+2=(5)'`, `'2+2=#5'`, `'2+2=~5'`, `'2+2=/=5'` | `2+2=[[4]](5)` and so on |

These are D42's class: an answer already written down. The en-dash minus is the most likely case, because typeset
and word-processor text uses it for negatives. Currency answers (`=$12`) are common in word problems.

**Fix (D42):**
- Widen `SIGN_POINT_CHARS`/`SIGN_POINT_GLYPHS` to `$ # ( < > ~ , /`.
- Add the dash family U+2010–2015, U+FE63 and U+FF0D, `·`, and `€ £ ¥`. These need cmap coverage first (A4).
- Keep `?` and `_` computing: `2+2=?` and the worksheet blank `7+5= ____` are prompts (RT1-3).
- Generalising: "`=` followed, directly or across spaces, by a non-letter printable character and then a digit" is
  a written answer.

## A4 (high × low-medium): look-alike operators the font does not cover end the run (Regular)

Regular treats any character the font does not cover as a run boundary, which is correct for browser font
fallback. When that character is an **operator or a number separator**, though, the part after it is computed as
if it stood alone. Strict shows no result on every line below.

| input | Regular shows | a reader expects |
|---|---|---|
| `'2\xb73+4='` (· U+00B7, the multiplication dot in German and other European schools) | `[[7]]` | 10 |
| `'2\u22c53+4='` (⋅, LaTeX `\cdot` when copied), `'2\u22193+4='`, `'2\u22173+4='`, `'2\u27153+4='` | `[[7]]` | 10 |
| `'10\u20133+2='` (en dash), `\u2014`, `\u2012`, `\u2011` (non-breaking hyphen), `\u2010`, `\ufe63`, `\uff0d` | `[[5]]` | 9 |
| `'1\u20442+1='` (fraction slash: displays as ½ in many fonts) | `[[3]]` | 1.5 |
| `'3\u22154+1='` (division slash) | `[[5]]` | 1.75 |
| `'1\uff0b2+3='` (full-width plus) | `[[5]]` | 6 |
| `'2\xb75+1='` (UK decimal point, 2·5) | `[[6]]` | 3.5 |
| `'1\u02bc000+1='` (modifier apostrophe as a thousands separator) | `[[1]]` | 1001 |
| `'1+2\uff1d3+4='` (full-width `=`) | `[[7]]` after a false-looking chain | nothing |

This is RT1-2's mechanism. That round covered printable ASCII and full-width digits but no other operator or
separator code points. `√9+2=11` was logged as a known loose-policy residual (RT2 follow-up 3); `2·3+4=7` and
`10–3+2=5` are much more likely variants of it.

**Fix (RT1-2 method):**
- Give these code points visible glyphs. They stay in the run and join `BAD_PREDECESSOR_RAW_GLYPHS`:
  - U+00B7, 22C5, 2219, 2217, 2715, 2716, 2A2F
  - U+2010–2015, FE63, FF0D, FF0B, FF1D
  - U+2044, 2215, 02BC, 2032, 066B, 066C
- About 20 glyphs reuse existing outlines: hyphen or minus for the dashes, a raised period for `·` and `⋅`, slash
  for `⁄` and `∕`. The Oracle follows automatically through `CMAP_ENTRIES`.
- A larger option for the v2 syntax study: accept `·` and `⋅` as `×` and `–` as `−`.

## A5 (high × low): O, l and S are drawn like 0, 1 and 5

The 14-segment text glyphs make `O` identical to `0`, `l` to `1` and `S` to `5`. `B` is close to `8` and `b` to
`6` (screenshot row `0O 1l 5S 8B 6b`). A letter right after `=` does not guard it, so a result followed by such a
letter reads as a longer number. In both browsers:

| input | Regular shows (Strict+sp the same) | it reads |
|---|---|---|
| `'2+2=O'` | `2+2=[[4]]O` | **2+2=40** |
| `'2+2=OK'` | `2+2=[[4]]OK` | **2+2=40K** |
| `'5+5=lO'` | `5+5=[[10]]lO` | **5+5=1010** |
| `'1+1=S'` | `1+1=[[2]]S` | **1+1=25** |

Even without a result the text misleads: Strict draws `2+2=O` as `2+2=0`. The underline separates the result from
the letter only for a reader who knows to look for it.

**Fix (RT1-2 glyphs, `src/segment_glyphs.py`):** give O, l, S, B and b forms that differ from digits, as real
14-segment displays do:
- S with the diagonal middle segments;
- O narrower or with rounded corners;
- l with a foot;
- B with the centre notch.

A guard for "`=` followed by a digit look-alike letter" is a weaker alternative.

## A6 (high × low; INCONSISTENT): space characters missing from `SPACE_LIKE_CHARS`

`SPACE_LIKE_CHARS` holds U+0020, 00A0, 202F and 2007–200A. HarfBuzz's space fallback turns the other `Zs`
characters into the space glyph during GSUB, so the D40 guards hold there:
- EN QUAD to SIX-PER-EM SPACE (U+2000–2006)
- MEDIUM MATHEMATICAL SPACE (U+205F)
- IDEOGRAPHIC SPACE (U+3000)

Firefox has no such fallback: it takes these characters from a fallback font, which splits the run. CoreText
(inferred) does the same. The Oracle models the split, so the font does not match the Oracle on HarfBuzz.

| input | uharfbuzz / 6 HB versions / Chrome | **Firefox** |
|---|---|---|
| `'1\u2002000+1='` | no result | Regular `1 000+1=[[1]]` (**WRONG**) |
| `'2+2=\u20035'` | no result | Regular `2+2=[[4]] 5` |
| `'2+2=\u30005'` | no result | Regular `2+2=[[4]]　5` |

U+3000 is what a Japanese IME inserts for the space key, so `2+2=　5` is plausible.

**Fix (RT1-2's U+202F precedent, D40):** add U+2000–2006, U+205F and U+3000 to `SPACE_LIKE_CHARS`. Their cmap
entries point to the space glyph, which costs nothing and makes every engine behave like HarfBuzz.

## A7 (medium × low-medium): a tab is not a space

| input | Regular | Strict+sp |
|---|---|---|
| `'2+2=\t5'` | `2+2=[[4]]\t5` | `2+2=[[4]]\t5` |
| `'7+5=\t12'` | `7+5=[[12]]\t12` | the same |
| `'1\t000+1='` | `1\t000+1=[[1]]` | no result |

The behaviour is the same on HarfBuzz 2.6.4 to 15.2, in Chrome and in Firefox. Tab-separated answer columns are
common in plain-text worksheets and spreadsheets pasted into editors.

**Fix:**
- Map U+0009 to the space glyph. HarfBuzz and CoreText then see a space.
- Browsers that split runs at a preserved tab cannot be fixed in the font. Document that case under host rules.

## A8 (medium × low): Strict's `=` marker computes the last link of a run-on chain

| input | Regular | Strict+sp |
|---|---|---|
| `'2+2=5+1='` | no result | ` 2+2=5+1=[[6]]` (reads 2+2=6) |
| `'1+1=2+3='` | no result | `[[5]]` |
| `'2\xd73=6\xd74='` | no result | `[[24]]` |
| `'3*4=12+5='` | no result | `[[17]]` ("running total" style) |

Strict accepts `=` as a start marker even when that `=` is the end of an earlier equation with a written answer.
The line then reads as a chained equality whose left end is false (`2+2=…=6`).

**Fix (RT1-1 Strict marker):** accept `=` as Strict's marker only when the `=` is not itself preceded by a digit,
which `x=12+3=` and `=129+871=` satisfy. Alternatively, document running totals as intended; `3*4=12+5=17` is
arguably what the author wants.

## A9 (medium × low): digits the font does not cover, in front of A (Regular)

| input | Regular | reads as |
|---|---|---|
| `'\U0001d7cf29+871='` (𝟏, mathematical bold, from "fancy text" generators) | `[[900]]` | 129+871 → 1000 |
| `'\U0001d7d929+871='` (double-struck 𝟙) | `[[900]]` | same |
| `'\u09673+4='` (Bengali 1), `'\u24603+4='` (circled 1) | `[[7]]` | 13+4 |

Strict shows no result. The Chrome screenshot confirms the `𝟏29+871=900` row.

**Not wrong-looking:**
- `'\xb93+4='` reads as a footnote mark ¹ followed by `3+4=7`.
- `'1\ufe0f\u20e32+3='` is a keycap list bullet followed by `2+3=5` (screenshot).

**Fix:** document it, or block whole Unicode digit blocks (Nd/No) with one "foreign digit" blocker glyph. Drawing
them would misrepresent the script, so documenting with Strict as the remedy is the proportionate answer.

## A10 (medium × very low): a combining mark after `=`

| input | Regular / Strict+sp, HarfBuzz ≥ 3.4 and Chrome | HarfBuzz 2.6.4 | Firefox |
|---|---|---|---|
| `'2+2=\u034f5'` (CGJ) | `2+2=[[4]]\u03045` | `2+2=5` (no result) | `2+2=[[4]]5`, reads **2+2=45** (CGJ hidden) |
| `'1+1=\u03365'` | `1+1=[[2]]\u03045` | the same as ≥ 3.4 | |

This is the only disagreement between HarfBuzz versions in the whole attack. HarfBuzz 2.6.4 treats CGJ as a
skippable default-ignorable; 3.4 and later keep it as a visible mark. The fix is A2's guard 2.

## A11 (test tool): the Oracle and decoder model invisible characters wrongly

1. **Default-ignorables.** The Oracle treats ZWSP, ZWJ, ZWNJ, WJ, SHY, LRM/RLM, BOM, the isolates and VS16 as
   characters the font does not cover, and so as run boundaries. HarfBuzz keeps them in the run, and its
   context-matching iterator skips them:
   - `'1\u200b29+871='`, `'12\xad9+871='` and `'12\u200e9+871='` compute 1000 (the Oracle says 900 or 880).
   - `'2+2=\u200b5'`, `'2+2=\u200d5'`, `'2+2=\ufe0f5'`, `'2+2=\u20605'` and `'129+871=\u200e5'` show no result
     (the Oracle says compute).

   The font is **safer** than its Oracle here, and the visible reading is correct. But no test covers these
   inputs, and the Oracle would fail the font if one did. Firefox and WebKit split at some of these characters
   (RT1-1), so the Oracle needs an engine parameter like `decomposes` (for example `skips_ignorables`).
2. **`decode_glyphs` and decomposed marks.** When a `combiningmark` glyph comes from a precomposed character, the
   decoder overwrites the previous piece with the source character. For `2+2≠5` it overwrites the
   result-close marker and prints `2+2=⟦4≠5`, which shows a `≠` the screen no longer has. The rule should apply
   only when the previous glyph is the mark's own base cluster.
3. **Hidden ignorables.** These shape to the `space` glyph inside a neighbour's cluster, and the decoder prints that
   cluster's first character: `'2+2=\u200d5'` decodes as `2+2==5`. `attack_a.py`'s `visual_decode` shows the
   corrected behaviour.

## A12 (doc)

- `glyphcalc/README.md` is stale after D43:
  - The syntax table still says "multiplication by **one** digit".
  - The "left alone" list still contains `12×34=`, which the font now computes to 408.
  - The limits paragraph still says "a single-digit second operand".
- The same "left alone" list says "`x=12+3=` (Strict)". `rt1_cases.py` line 59 expects Regular to leave it alone
  and Strict to show `15`. Reword it as "(Regular)".

---

## Checked and NOT a bug (with the argument)

**Correct products and multiplication edge cases:**
- **`'1920\xd71080='` shows 2073600.** The product is right, and a screen size is never written with a trailing `=`.
  The `=` is the author's request, so this is a correct answer to what was typed.
- **Multiplication edges all behave:**
  - `2x3=`, `3×4×5=`, `2×-3=`, `1e5×2=`, `4×4 = 16`, `16:9=`, `12×34= 56`, `1,000,000×2=`, `1 000 000×2=`,
    `1_000×2=`: no result.
  - 20 nines × 20 nines: the exact 40-digit product.
  - `0000000000000000000001×2=` (22 digits): no result, more than N digits.
  - `0×5=0`.
  - `2+2= 3*12=` computes both, as D43 intends.
- **`'1/2='` shows `0r1` and `'3/4='` shows `0r3`.** This is the documented quotient-remainder notation, not a false
  number. At most COSMETIC: a reader expecting 0.5 may not know the `r` form, so the README could show `1/2=` as an
  example.

**Text that contains numbers but is fine:**
- **`'9-5='` shows 4.** A time range is never followed by `=`; the font computes what is written.
- **`'€5+3='` shows 8** (Regular), which reads correctly as €5 + 3. `'$5+3='` shows no result, because `$` is a bad
  predecessor.
- **Dates, IPs, versions, units, code:** `2026-12-23=`, `192.168.1.1+1=`, `a[1+1=]`, `1+1==2`, `5+5=10kg`, `2*3=6m`
  are all left alone.
- **`'2>=1+1='` and `'x=12+3='` in Strict** show `2` and `15`. Both are correct readings.

**Invisible and direction characters:**
- **RLO (U+202E).** Chrome applies the bidi algorithm before shaping, and HarfBuzz shapes Latin text in its native
  order, so the font computes exactly what is displayed:
  - `'\u202e=178+921'` displays `129+871=1000`, which is correct-looking.
  - `'\u202e129+871='` displays `=178+921` with no result (screenshot).
  - uharfbuzz without bidi shows otherwise; that is not a real host.
- **Zero-width and soft-hyphen characters inside operands under HarfBuzz** compute the number the reader sees
  (A11). The Firefox and WebKit splits are RT1-1.
- **Worksheet blanks** (`7+5= ____`, `2+2=?`) compute, as RT1-3 intends.

## Suggested regression families

These are for `test_harfbuzz.py` and `rt1_cases.py`; expected lines follow the fixes above.
- operator-spaces-A (A1)
- `≠ ≮ ≯` and `=` + mark (A2, A10)
- the extended D42 prefixes (A3)
- look-alike operators and separators (A4)
- a glyph-distinctness check that the outline decoder cannot confuse O/0, l/1, S/5 (A5)
- every `Zs` character as a separator and as an `=` guard (A6)
- tab (A7)
- Strict chain (A8)
- default-ignorables with an engine parameter in the Oracle (A11)
