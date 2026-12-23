# GlyphCalc

A font that does arithmetic. Type `129+871=` in GlyphCalc and you see `129+871=1000`. The
expression stays as typed and the font itself draws the result after `=`, underlined. There is
no JavaScript, plug-in or app logic: all the arithmetic happens in the font's OpenType `GSUB`
table (feature `rlig` only; the optional `ss01` only changes how results are drawn) while the text is shaped.

![GlyphCalc test page rendered in Chrome](tests/reports/screens/chrome-test.png)

## The three fonts

| font | file | left boundary of an expression | result style |
|---|---|---|---|
| **GlyphCalc** (Regular, default) | `fonts/GlyphCalc-Regular.{ttf,woff2}` | *loose*: the start of the text run, a space, or any character that is not a digit, letter, `.`, `,`, `=`, operator or other printable ASCII | underlined digits |
| **GlyphCalc Strict** | `fonts/GlyphCalc-Strict.{ttf,woff2}` | *strict*: a `=` or a space must come right before the first number, in the same run. Never computes in a right-to-left-script run (see the limitations) | underlined digits |
| **GlyphCalc LCD** | `fonts/GlyphCalc-LCD.{ttf,woff2}` | loose, like Regular | COLRv0 "LCD" digits over a faint ghost 8 (plain underlined digits where COLR is not supported) |

All three fonts draw the result as soroban rods when the stylistic set `ss01` is on (see "Try it"). Regular and Strict have no COLR table. Use **Strict** where a browser or app may split the text
into several shaping runs (see the limitations below): it then shows no result instead of
computing the part after the split.

## Try it

- **In a browser:** open `demo/index.html` (Chrome, Firefox or Safari). Type into the big field,
  for example `12+30=`, `7-9=`, `12×9=` or `17÷5=`, or click an example. The radio buttons
  switch between the three fonts. The page works offline from `file://`.
- **On macOS:** double-click a `.ttf` in `fonts/` and choose *Install Font*. Then pick it in
  TextEdit (Format > Font > Show Fonts, in a rich-text document), Pages, Keynote and so on. Keep
  each expression on one line: these apps shape every wrapped line separately.
- **On a web page** (rules from `research/03`, section 4.2.1; the demo uses exactly these):

  ```html
  <link rel="preload" href="GlyphCalc-Regular.woff2" as="font" type="font/woff2" crossorigin>
  <style>
    @font-face { font-family: "GlyphCalc"; src: url("GlyphCalc-Regular.woff2") format("woff2");
                 font-display: block; }
    .glyphcalc { font-family: "GlyphCalc"; unicode-bidi: isolate; white-space: pre;
                 overflow-wrap: normal; word-break: keep-all; letter-spacing: normal;
                 text-transform: none; }
  </style>
  <span class="glyphcalc" dir="ltr">129+871=</span>
  <textarea class="glyphcalc" dir="ltr" wrap="off"></textarea>
  ```

  To draw the result as soroban rods instead of underlined digits, add
  `font-feature-settings: "ss01";` to the `.glyphcalc` rule. `ss01` only changes how a finished
  result is drawn: a heaven bead worth 5 and four earth beads worth 1 per digit. It never changes what
  the result says, and `−`, `r` and `E` keep their normal form. With it off you get underlined digits.

  Wait for `document.fonts.load('1em "GlyphCalc"')` before showing the text. Highlight parts of
  an expression with `color` or `background` only: a change of weight, size or font splits the
  shaping run.

## Syntax

| you type | you see | notes |
|---|---|---|
| `129+871=` | `129+871=1000` | addition, A and B up to **169** digits each |
| `3-5=` / `3−5=` | `3-5=-2` | subtraction (ASCII `-` or U+2212 `−`), up to 169 digits each, negative results |
| `12*34=` / `12×34=` | `12×34=408` | multiplication, A and B **1 to 20 digits each** (D43); `512*512=262144`, 20 nines × 20 nines gives all 40 digits |
| `17/5=` / `17÷5=` | `17÷5=3r2` | division by **one** digit: quotient, then `r` and the remainder (no `r0`) |
| `7÷0=` | `7÷0=E` | division by zero |
| `total 64+36= ok` | `total 64+36=100 ok` | expressions inside other text; a space ends an expression |
| `12+30= 7-9= 6×7=` | `12+30=42 7-9=-2 6×7=42` | several expressions separated by spaces (or no-break spaces) |
| `=129+871=` | `=129+871=1000` | in **Strict**, start with `=` or a space; `129+871=` at the start of a run is left alone |

Results are underlined (a bar below the baseline), so a computed result can never be mistaken
for typed text. Leading zeros in operands are allowed (`007+005=12`); results have none.

**Left alone (no result rather than a wrong one).** Anything not matching the syntax is shown
exactly as typed. That includes:

- `1+2=3` and `2+2= 5`: `=` followed by a digit or a second `=`, or by any number of spaces (or no-break
  spaces) and then a digit that does **not** start another valid expression (`2+2= 5`, `2+2= 5+5`,
  `2+2= 1 000+1=` stay untouched; `1+1= 2+2=` computes both)
- `1 000+1=`, `1 000+1=` (no-break space), `1 000+1=` (narrow no-break space): a digit followed
  by any number of spaces invalidates the following number, so a thousands group is never read as an
  operand
- `0x10+1=`, `1e5+1=`, `l29+871=`, `4:30+1=`, `1'000+1=`, `1’000+1=`, `a1+1=`, `x=12+3=` (Regular; Strict computes `x=12+3=15`, a true equation)
- a number touching any printable ASCII character other than a space, full-width digits
  (`１２`), or combining marks
- `1.5+2=`, `1+2+3=`, `3×4×5=`, `-5+3=` (negative first operand), `+`/`−` operands over 169 digits and `×`/`÷` operands over 20 digits (no result)

Each of the 83 red-team (RT1) inputs is a regression test with the exact expected line for both
fonts (`tests/rt1_cases.py`: 83 entries, `RT1_CASES`). The full input rule is the `Oracle` class in `tests/testlib.py`.

Glyphs: digits, `+ - − * × / ÷ = r E`, all printable ASCII (14-segment style, so ordinary text
around an expression renders in GlyphCalc), full-width digits, the space, no-break space
(U+00A0), narrow no-break space (U+202F) and the other fixed-width spaces (all drawn with the
space glyph). Every internal glyph has zero advance and no outline.

## Known limitations

- **Run splits.** The font only sees one shaping run. If a browser or app splits an expression
  into several runs, Regular computes the part after the split (for example `000+1=` in
  `1 000+1=`), and Strict shows nothing for it. Measured cases:
  - **Firefox** splits a run at a no-break space when the run contains no ordinary space, so in
    Regular `1 000+1=` with U+00A0 shows `1`. Strict shows no result there (tested).
  - **Safari / WebKit** shape each HTML element separately (`=<b>1</b>29+871=`), and split after
    an ASCII `-` unless the element has `word-break: keep-all`. WebKit *paints* a line with
    ordinary spaces as one run (correct, checked on the screenshots), but its line layout
    *measures* each word separately, so the box width of `1 000+1=`, `2+2= 5` and similar can
    be one cell off (more or less trailing space). The test page lists these as known.
  - Chrome and Firefox compute across plain `<span>`s, a colour change and a link inside A, but
    split at a size change and at `<wbr>` (Strict then shows nothing; tested on the test page,
    rows 52-55). WebKit splits at all four.
- **GLUE glues spaces.** The first lookup matches every adjacent pair of expression glyphs
  *including spaces* as a no-op. This makes HarfBuzz mark them unsafe-to-break, so Chrome
  re-shapes the whole expression while you type, and it makes Firefox shape across ordinary
  spaces. Spaces are included on purpose (the brief said "not space"): the guards
  "digit, spaces, operand" and "`=`, spaces, digit" need context across spaces, and without
  space in a lookup Firefox shapes word by word.
- **One line.** A line break inside an expression splits the run (see above). Use
  `white-space: pre` or `nowrap`; the result itself never wraps.
- **Space runs of any length.** The space guards look through any number of spaces (D40, two state
  glyphs `spG` / `spD` carry the answer along the run): `2+2=` followed by 100 spaces and `5`, or
  `1` + 100 spaces + `000+2=`, give no result. All space kinds (space, NBSP, thin, figure ...) share
  one glyph and behave the same.
- **CoreText vs HarfBuzz on accents.** HarfBuzz decomposes `é` into `e` + a combining mark (both
  covered, so `é12+3=` is left alone); CoreText takes `é` from a fallback font, which ends the
  run, so `é12+3=` computes `15` there. Both behaviours are tested and neither is wrong.
- **Accessibility, copy and paste, search** see only what was typed (`129+871=`). The result is
  drawn by the font and is not part of the text. Screen readers will not read it. Worksheets
  that need the answer in the text should not use GlyphCalc.
- **Limits:** `+` and `−` take up to 169 digits per operand; `×` takes up to 20 digits in **each** operand (D43);
  `÷` takes up to 20 digits and a single-digit second operand. A longer operand shows no result. No decimals,
  negative first operands, chains, precedence or parentheses (the syntax extensions are in progress, see
  `docs/versions/v2.md` section 12).
- **Multiplication cost (D43).** On modern HarfBuzz the cost of a product grows as q·N² (q digits in B, N = 20), mostly
  in MUL_CSA. Median shaping time in the test run: `512*512=` 0.36 ms, 20 digits × 20 digits 4.6 ms
  (`harfbuzz-Regular.json`, `mul_512` and `mul_grid`); D43 measured Chrome layout at 0.33 ms and 3.8 ms for the same two
  lines. A page with many 20 × 20 products will re-shape noticeably on each edit. A cheaper MUL_CSA is described in
  `research/v2-multiply.md` section 7 and not built. Overflow (B over 20 digits) shows no result, like any operand over the cap.
- **Signed or decimal text right after `=`** (`3-5=-2`, `7-9= -2`, `2+2=.5`) is an answer already written
  down: the line stays as typed (D42; before it, the font added a second result, `3-5=-2-2`).
- **A `+` or `−` costs about 170 glyphs.** `1+1=` becomes 174 glyphs, 43.5 times its length
  (`tests/reports/coretext-Regular.json`). CoreText's cap is 128 times, so every expression stays inside it.
- **HarfBuzz 2.x output cap (D38).** HarfBuzz 2.x limits the shaped output to about
  `max(32 × input length, 8192)` glyphs (3.x and later: 64 and 16,384). A one-digit sum grows 35 times,
  so a line made of many one-digit sums can overflow. Measured on HarfBuzz 2.6.4 with `1+1= ` repeated:
  48 to 51 and 71 to 77 copies show **no result on the whole line**; 44 to 47, 52 to 70, 78 and 79 compute
  every sum (my run with `tests/hb_versions/build/bin/hbshape-2.6.4`). Never a wrong digit. No browser
  ships HarfBuzz 2.x.
- **Right-to-left scripts on HarfBuzz 2.7 and older (D41).** These versions reverse a run in a
  right-to-left script (Arabic, Hebrew, Syriac, Thaana and more) before it reaches the font.
  **Strict** therefore never computes in such a run, on any engine (all 31 RTL script tags are
  registered with an empty language system). **Regular** computes there, which is correct from
  HarfBuzz 2.8, but on 2.7 and older an expression **typed backwards** after RTL text computes a false
  line (`=99+21` shows `111=99+21`; 10 of 10 test lines on 2.6.4, `reversed_wrong_known_limit` in
  `tests/reports/hb-versions.json`). Browsers are not affected; native apps on older Linux (Ubuntu 22.04
  ships HarfBuzz 2.7.4) can be. Use Strict there.
- **Packed lines on old HarfBuzz.** HarfBuzz 2.6.4 allows 64 internal calls per input character. The
  engine's calls now grow with the number of result digits, not with the 169-digit width (D38), so packed
  lines of short sums compute on all six HarfBuzz versions tested, 2.6.4 to 15.2.0 (104 packed lines per
  version and font, all correct, `tests/reports/hb-versions.json`), apart from the output cap above.
- **Not built** (optional extras): a visible "?" box for intermediate glyphs, because it
  contradicts the rule that every internal glyph is blank and zero-width (that rule is what
  makes an aborted shaping show nothing rather than garbage).
- Not tested: DirectWrite (Windows apps, Office) and Android text stacks. The multiplication grid relies on
  `IgnoreLigatures IgnoreMarks` on Type 8 lookups and a backtrack of 2N+2 = 42 glyphs, neither checked there
  yet (D43); the Windows kit (`tests/windows/`) now includes `12×34=`, `512*512=` and 20 × 20 digits.

## Abort safety (decisions D33, D37): both fonts are **fail-closed**

HarfBuzz has an operation budget (`max_ops`). When a long line exhausts it, HarfBuzz stops
running the remaining forward lookups (Type 8 lookups still run). A font whose last passes are
forward could then show a half-computed, wrong result. GlyphCalc is built so that this cannot
happen:

- every computed glyph stays an invisible zero-width state until the very end;
- **SEAL** (the last forward lookup) turns the `=` of every finished expression into `eqDone`,
  seals the hidden result glyphs and makes only the last one visible;
- **REVEAL** (Type 8, so it still runs after an abort) uncovers the sealed glyphs right to left from
  that visible end. SEAL can only have started if every earlier pass finished.

So an aborted expression shows the typed text and no result, never wrong digits. CoreText's
growth cap (128× the input length) has the same effect, and the worst growth (43.5×) is below it.

**Proof by forced abort** (`tests/test_abort_safety.py`): the test font carries 13 switchable
"burner" lookup groups in front of the program (1, 2, 4, … 4096 aliased passes, under the feature
tags `cv01` to `cv13`; they were `ss01` to `ss13` before `ss01` became a real feature), so a single font
can burn any budget from 0 to 8,191 passes. For 26 lines (all four operators, maximum lengths,
several expressions per line, plus 169-digit `+` / `-` lines and a 20 x 20 `x` line), the shipped fonts
are swept through EVERY lookup of the pipeline (D46): truncated copies of the font give the burner count at
which the abort first lands in each lookup, up to 32 budgets per lookup are shaped, and 10 extra "fine"
burner groups (`cv14` to `cv23`, which match only a trailing `~`) place aborts inside lookups cheaper than
one coarse step. The report lists the hits per lookup, and every long line must hit each lookup that
charges ops for it. The v1 control keeps the old sweep (the next 600 budgets above the first abort).
Each expression on a line is classified on its own. Table from the pre-D46 sweep (the shipped fonts
now show 2,412 / 2,386 aborted shapings, still 0 wrong; see `tests/reports/abort-safety-*.json`):

| font | aborted shapings | correct | no result | partial | **wrong** | class |
|---|---|---|---|---|---|---|
| GlyphCalc (Regular) | 15,626 | 614 | 15,002 | 10 | **0** | fail-closed |
| GlyphCalc Strict | 15,626 | 611 | 15,006 | 9 | **0** | fail-closed |
| negative control: pre-rework v1 font (`tests/fixtures/v1-control/`) | 15,626 | 607 | 14,229 | 0 | **790** | unsafe |

(`tests/reports/abort-safety-*.json`.) **Partial** means a line of several expressions where every
expression shows either exactly its result or none, with at least one of each, because the abort cut
SEAL part-way along the line. No digit shown is wrong. **Wrong** means some expression shows digits
that are not its result.

Examples the v1 control showed: `1-99999999999999999999=0`, `17/5=0000000000003r2`.

## How it works (short)

For `+` and `−` the font uses result **rods** (decision D36, research/05 §4.1). After the `=` it
inserts a `stop` glyph (the top rod) and 169 rods. Rod *k* reads its digit of B at the fixed distance
W+2 and its digit of A at the fixed distance W+3, whatever the lengths of A and B. The B digits are
GDEF ligatures and the A read ignores ligatures, which is what keeps that distance fixed. No padding is
needed, so the width costs no glyphs. `÷` still uses the padded fixed frame of
`research/06-arithmetic-designs.md` (decision D19), with A padded to 20 digits.

`×` builds a soroban grid after the `=` (decision D43, `research/v2-multiply.md`): one row of 21 cells per digit
of B, each cell holding its B digit and reading one digit of A and the cells of the row before it from fixed
distances. The five MUL_* lookups add the cells up (carry-save, every cell sum at most 99), ripple the carries along
the top row and let each of 40 result rods read its column. They are all Type 8 and make no nested calls, so
HarfBuzz 2.6.4 to 11.x charge the grid nothing (D43). The B row heads are GDEF ligatures, and the blank
upper cells and carry-save body cells are GDEF marks, which is what keeps every read at a fixed distance.

There are 20 top-level lookups (97 in all, with the nested ones), all wrapped in Type 7 (Extension). Nineteen are
registered under `rlig` for `DFLT` and `latn` (decision D25: no `calt`/`rclt`, so turning those off does nothing, and
`rlig` cannot be turned off by `font-variant-ligatures`). The twentieth, BEADS, is registered under
`ss01` only and is display only (decision D39). The list below is in the order of `constants.TOP_LEVEL_LOOKUPS`.

| # | lookup | type | job |
|---|---|---|---|
| 0 | GLUE | 6 | no-op match on every adjacent pair of expression glyphs (unsafe-to-break, live typing) |
| 1 | TAG | 8 (right to left) | find `A op B =`; tag digits (A of `×` and `÷`, and B of `÷`: with their position; `+`, `−` and B of `×`: without, D43); guard `=` followed by `=`, a digit, or spaces and a digit that is not an A tag; carry the space-run mark leftwards (D40) |
| 2 | CONFIRM | 6 | check the left boundary (loose or strict) and "digit, spaces" before A; revert malformed chains; record the operator; give each B digit of `×` a row kind (L, M, T or U) and turn its head into a GDEF ligature (D43); carry the space-run mark rightwards (D40) |
| 3 | PAD | 2 | `×`, `÷`: pad A to exactly 20 digits with invisible zeros. `÷`: insert typed result slots. `×`: insert 21 grid cells after each B row head and turn `=` into `eqX`, `topX` and 40 `rodX` (D43). `+`, `−`: insert the `stop` glyph and 169 rods, no padding |
| 4 | COPY_A | 6 | `÷`: every slot reads its digit of A from a **fixed** distance back |
| 5 | FETCH_B | 8 | `+`, `−`: rod *k* reads b_k at distance W+2; once B is exhausted so is every rod to the left |
| 6 | FETCH_A | 8, IgnoreLigatures | `+`, `−`: rod *k* reads a_k at distance W+3 and forms the column sum or difference; a rod above both operands becomes `sxx` / `dxx` |
| 7 | MUL_FILL_A0 | 8, IgnoreLigatures IgnoreMarks | `×`: row 0 (next to `=`) reads each digit of A at a fixed view distance (D43) |
| 8 | MUL_FILL_A | 8 | `×`: every other row copies A from the row to its right |
| 9 | MUL_CSA | 8 | `×`: carry-save cell sums, each at most 99 (101 rules) |
| 10 | MUL_CARRY | 8 | `×`: ripple the carries along the top row (21 rules) |
| 11 | MUL_READ | 8, IgnoreLigatures IgnoreMarks | `×`: rod *c* reads column *c* at distance 2N+2 (13 rules); the top rod reads a cell only if B has more than 20 digits, which gives overflow |
| 12 | LOCAL | 6 | `−`: sign of the result; `÷`: remainder transducer |
| 13 | RIPPLE | 8 | carry (`+`) and borrow (`−`) in one right-to-left pass; blanks `sxx` / `dxx` rods and the top rod directly (D38) |
| 14 | REMAINDER | 6+2 | `÷`: append `r` and the remainder |
| 15 | ZEROS | 6 | blank leading zeros (for `×` the `xr0` rods become the blank `bq`); put `-` on the blank rod before a negative result's first digit; normalise to hidden final digits; an overflowed `+`/`−`/`×` becomes `dead` |
| 16 | SEAL | 6, IgnoreLigatures | `=` of every finished expression becomes `eqDone`; seal the result and make its last glyph visible (last forward pass) |
| 17 | REVEAL | 8 | sealed glyphs left of a visible one become visible, right to left, one rule |
| 18 | BEADS | 1, `ss01` only | draws each finished result digit as a soroban rod |
| 19 | CLOSURE | 3 | `zero` → alternates [`zero`, every other glyph]; `rlig` picks alternate 0, a no-op. It exists for subsetters: hb-subset's GSUB closure is depth-limited and otherwise drops ~400 deep pipeline glyphs, silently losing long results |

Nesting depth is 1 (far below HarfBuzz's limit of 64). Glyph IDs are ordered so that each
wildcard class is a few ID ranges, which keeps the sanitizer cost low. The GDEF ligature class holds
the confirmed B digits of `+` and `−`, the row heads of `×` and the blank `bq`; the GDEF mark class holds the
blank upper cells and the carry-save body cells of the `×` grid (D43).

| font | glyphs | lookups (top-level) | subtables | rules | GSUB | TTF | WOFF2 |
|---|---|---|---|---|---|---|---|
| Regular | 2,239 | 97 (20) | 400 | 1,442 | 127,548 B | 182,724 B | 20,776 B |
| Strict | 2,239 | 97 (20) | 401 | 1,443 | 127,786 B | 183,000 B | 20,984 B |
| LCD | 2,239 (13 COLR) | 97 (20) | 400 | 1,442 | 127,548 B | 182,972 B | 20,872 B |

(`build/*.stats.json` and `fonts/`.) Longest backtrack 172, longest context 173. At `90c18a4`, before the multiplication grid
(D43), the fonts had 1,537 glyphs, 102 lookups (15 top-level) and a Regular GSUB of 53,932 B. The grid added 702 glyphs and
more than doubled the GSUB, with 5 fewer lookups in all: the 10 nested MB_* lookups of the v1 multiplier are gone and
the five MUL_* lookups are new.

## Test results (2026-12-23, this Mac: macOS 14.6, HarfBuzz 15.0)

D43 records `sh tests/run_all.sh --no-safari` as **ALL GREEN** on merged `main` (fonts built in commit `70b5a0f`,
logged in `80d0e45`). The numbers below are read from `tests/reports/*.json` in the working tree; I did not re-run
the suite when writing this file.

| suite | Regular | Strict |
|---|---|---|
| HarfBuzz (uharfbuzz), total; every shaping also asserted abort-free | **267,574 / 267,574, 0 aborts** | **267,618 / 267,618, 0 aborts** |
| … exhaustive: every operand pair of 1 to 2 digits for all seven operator characters, every 3-digit A with a 1-digit B for `* × / ÷`, and every 3-digit A with a 2-digit B for `*` (D43) | 224,700 | 224,700 |
| … length-pair suite (`lengths`: every length pair, several operator spellings) | 10,425 | 10,425 |
| … random 3,000 per operator (`×`: A and B of 1 to 20 digits); 60 max-length; 776 edge; 83 RT1 (hand-written expected lines); 9,000 `=`-space-guard fuzz lines; multi-expression, text and noise lines | all pass | all pass, plus 44 strict run-split lines |
| … `rlig` off: untouched; `calt`/`rclt` off: still computes; Arabic context: result printed once; GSUB features are `rlig` (computing) and `ss01` (display) | see `harfbuzz-*.json` `feature_variants` | same |
| hb-shape CLI (HarfBuzz 14.2.1), random sample | 2,500 / 2,500 | 2,500 / 2,500 |
| CoreText (Swift `ctbatch`): oracle / glyph streams identical to HarfBuzz | 2,402 / 2,402 and 2,311 / 2,311 | 2,402 / 2,402 and 2,311 / 2,311 |
| CoreText worst growth ratio (limit 64×, cap 128×) | 43.5× (`1+1=`, `1-2=`, 174 glyphs); `1*2=` 21.25× (85 glyphs); `7/3=` 11.25×; `9÷3=` 10.75×. Multiplication growth is at most 21.9× (D43, `research/v2-multiply.md`) | 35.0× (`=1+1=`); `=1*2=` 17.2×; `=7/3=` 9.2× |
| Independent **outline decoder** (reads only outlines, no glyph names or tables): full font | 13,944 / 13,944 | 13,988 / 13,988 |
| … pyftsubset and hb-subset copies (defaults, all code points) | 208 / 208 each | 208 / 208 each |
| Lookup/rule coverage (traced per lookup with HarfBuzz's message callback; D44: every unobserved mapping is proven unreachable in `tests/coverage_unreachable.py`) | 9,281 / 10,767 mappings observed (86.2%); 1,486 proven unreachable; reachable coverage 9,281 / 9,281 = 100%; every lookup fires; 68,564 lines, 0 wrong | 9,281 / 9,281 reachable; 68,608 lines, 0 wrong |
| Forced-abort sweep (above) | fail-closed, 0 wrong of 15,626 (614 correct, 15,002 no result, 10 partial) | fail-closed, 0 wrong of 15,626 (611 correct, 15,006 no result, 9 partial) |

The v1 control font: 790 wrong of 15,626 (unsafe), as before. Every unobserved mapping is listed in
`tests/coverage_unreachable.py` with a reason it cannot fire (D44); MUL_CSA has the most (1,350 cells whose carry-in
sum exceeds 9 + a, impossible by a row induction), and the test fails if any of them is ever observed.

| other checks | result |
|---|---|
| HarfBuzz version matrix (`tests/test_hb_versions.py`, `tests/reports/hb-versions.json`): six builds 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0, both fonts, 500 cases per family | verdict PASS: 12 / 12 runs. Correctness 4,635 / 4,635 (Regular) and 4,679 / 4,679 (Strict) per version, 0 aborts. Packed lines 132 / 132 correct per version and font. Sanitizer budget used: 6.36% (Regular) / 6.38% (Strict) on 2.6.4, 3.45 / 3.46% on 3.4.0, 2.45 to 2.46% on 8.0.0 to 15.2.0 (limit 25%) |
| … Arabic-script lines (183 per run) | Regular correct on 3.4.0 to 15.2.0; on 2.6.4 the 10 backwards-typed lines compute (known limit, D41). Strict shows no result on every version, 0 wrong |
| Sanitizer headroom (decision D21, `tests/measure_sanitizer_budget.py`) | both fonts survive 40 extra complete re-walks before HarfBuzz would drop the GSUB; one walk is 400 (Regular) or 401 (Strict) subtables, 2.44 to 2.45% of the 16,384 cap |
| Browsers, in-page width check (`tests/browser/test.html`, `tests/reports/browsers.json`) | Chrome 56/56; Firefox 55/55 + 1 known (width); WebKit 51/51 + 3 known (2 width, 1 no result). Safari 17.6: 51/51 + 3 known (same rows as WebKit) |
| Chrome **live typing** via CDP (character by character, backspace, edit in the middle), both fonts (`live-typing.json`) | 0 genuine failures. The negative control with GLUE removed fails 28 (required); the demo page without its `@media` rule fails 8 / 8 (informational, see note) |

OTS (the sanitizer Chrome and Firefox run on web fonts) on all three WOFF2 and the GSUB-drop canary
(`tests/test_canary.py`) are steps of `run_all.sh`; `run_all.sh` stops at the first failure, and the
D43 entry records it as green. Their own report files are not in `tests/reports/`.

Note on the demo: its `@media (max-width: 600px)` rule happens to make Chrome restyle the
textarea on every input, which re-shapes the whole line and masks the stale-prefix bug even
without GLUE. The live-typing test therefore also types into the demo with that rule deleted,
where only GLUE keeps the results correct. Pages should not rely on such accidents.

**Speed (HarfBuzz 15, median per line):** from the test run in `harfbuzz-Regular.json` (commit `70b5a0f`): `12+30=`
(`short_add`) 78 µs; 20-digit + 20-digit (`add`) 537 µs; random `×` (`mul`, A and B of 1 to 20 digits) 398 µs;
`512*512=` 359 µs; 20 digits × 20 digits (`mul_grid`) 4.6 ms; `÷` 73 µs. The earlier figures from my run on `90c18a4`
(`12+30=` 56 µs, 20 + 20 digits 330 µs, 169 + 169 digits 2.6 ms, `7-9= ` × 20 1.3 ms) were not repeated on the grid build, so
the two sets come from different machine loads and do not compare. The decision log gives 75 µs, 535 µs and 4.1 ms for
the first three on a busier run (D36); v1 was 35 µs and 155 µs.

Screenshots (checked by eye, including the max-length and negative digits):
`tests/reports/screens/{chrome,firefox,webkit}-test.png`, `{chrome,firefox,webkit}-demo.png`,
`chrome-typing-{Regular,Strict,control}.png`, `chrome-typing-demo-{Regular,Strict}.png`,
`chrome-typing-demo-no-media-rule-{Regular,Strict,Control}.png`. I did not re-check them for this
file.

## Rebuild and test

Requirements: Python 3.12 with `fonttools`, `uharfbuzz`, `brotli`, `opentype-sanitizer`,
`Pillow` (`pip3 install --user fonttools uharfbuzz brotli opentype-sanitizer pillow`);
`hb-shape` and `hb-subset` (`brew install harfbuzz`); Xcode command-line tools (`swiftc`);
Chrome and Firefox in /Applications. For the HarfBuzz version matrix: `sh tests/hb_versions/build_harfbuzz.sh`
(about a minute, needs network and clang++ or g++) builds the six patched HarfBuzz versions into
`tests/hb_versions/build/bin/`. Without them `run_all.sh` prints a loud SKIPPED line for that step.

```sh
python3 src/build_font.py                       # all three fonts -> fonts/, build/*.fea/.json
python3 src/build_font.py --boundary strict     # one font: --boundary loose|strict [--colr]
sh tests/run_all.sh                             # build + every test below (a few minutes)
sh tests/run_all.sh --no-safari                 # skip the one Safari window
```

Individual steps (each writes a JSON report to `tests/reports/`):
`tests/test_invariants.py [--skip-sanitizer]` (structural invariants of every font, TTF and WOFF2: runs right after the OTS step),
`tests/test_canary.py`, `tests/test_harfbuzz.py --style Regular|Strict --exhaustive`,
`tests/test_coretext.py --style …`, `tests/test_abort_safety.py --style … [--control]`,
`tests/test_outline_decoder.py`, `tests/test_coverage.py`, `tests/measure_sanitizer_budget.py`,
`tests/browser/run_browsers.py`, `tests/browser/live_typing.py`, `tests/test_hb_versions.py`.
`src/build_font.py --max-digits N` builds other widths (N=4 was used to test boundaries densely).
`tests/test_coverage.py` also checks that every defined mapping is observed or listed (with a one-line proof) in `tests/coverage_unreachable.py`, and that no listed mapping is ever observed; `tests/coverage_reach.py` holds the extra inputs for the rare reachable ones.

## Files

```
src/constants.py           shared names, paths, limits, character sets
src/glyph_outlines.py      7-segment digits and operators, underline bar (adapted from prototype/)
src/segment_glyphs.py      14-segment outlines for the printable ASCII text glyphs
src/bead_glyphs.py         soroban rod outlines for ss01 (D39)
src/glyph_inventory.py     every glyph: name, what it shows, outline it reuses, advance
src/gsub_program.py        generates the GSUB program (feature-file text), loose or strict
src/build_font.py          builds the TTF/WOFF2 (Type 7 wrapping, optional COLR, stats)
fonts/                     GlyphCalc-{Regular,Strict,LCD}.{ttf,woff2}
demo/index.html            the demo page
tests/testlib.py           oracle (Oracle class), decoder, HarfBuzz helpers
tests/rt1_cases.py         the 83 red-team inputs with expected lines for both fonts
tests/outline_decoder.py   independent decoder that reads glyph outlines only
tests/fixtures/v1-control  the pre-rework font, negative control for the abort test
tests/browser/             test page, browser runner, live-typing test (CDP)
tests/test_hb_versions.py  six-version HarfBuzz matrix: sanitizer budget, correctness, packed lines, Arabic
tests/hb_versions/         build script, patches and probe for the six HarfBuzz versions
tests/windows/             notes and test page for the Windows / DirectWrite check (no results yet)
tests/reports/             JSON reports and screenshots
```
