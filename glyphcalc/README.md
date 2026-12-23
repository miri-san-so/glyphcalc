# GlyphCalc

A font that does arithmetic. Type `129+871=` in GlyphCalc and you see `129+871=1000`. The
expression stays as typed and the font itself draws the result after `=`, underlined. There is
no JavaScript, plug-in or app logic: all the arithmetic happens in the font's OpenType `GSUB`
table (feature `rlig` only) while the text is shaped.

![GlyphCalc test page rendered in Chrome](tests/reports/screens/chrome-test.png)

## The three fonts

| font | file | left boundary of an expression | result style |
|---|---|---|---|
| **GlyphCalc** (Regular, default) | `fonts/GlyphCalc-Regular.{ttf,woff2}` | *loose*: the start of the text run, a space, or any character that is not a digit, letter, `.`, `,`, `=`, operator or other printable ASCII | underlined digits |
| **GlyphCalc Strict** | `fonts/GlyphCalc-Strict.{ttf,woff2}` | *strict*: a `=` or a space must come right before the first number, in the same run | underlined digits |
| **GlyphCalc LCD** | `fonts/GlyphCalc-LCD.{ttf,woff2}` | loose, like Regular | COLRv0 "LCD" digits over a faint ghost 8 (plain underlined digits where COLR is not supported) |

Regular and Strict have no COLR table. Use **Strict** where a browser or app may split the text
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

  Wait for `document.fonts.load('1em "GlyphCalc"')` before showing the text. Highlight parts of
  an expression with `color` or `background` only: a change of weight, size or font splits the
  shaping run.

## Syntax

| you type | you see | notes |
|---|---|---|
| `129+871=` | `129+871=1000` | addition, A and B up to 20 digits |
| `3-5=` / `3−5=` | `3-5=-2` | subtraction (ASCII `-` or U+2212 `−`), negative results |
| `12*9=` / `12×9=` | `12×9=108` | multiplication by **one** digit, A up to 20 digits |
| `17/5=` / `17÷5=` | `17÷5=3r2` | division by **one** digit: quotient, then `r` and the remainder (no `r0`) |
| `7÷0=` | `7÷0=E` | division by zero |
| `total 64+36= ok` | `total 64+36=100 ok` | expressions inside other text; a space ends an expression |
| `12+30= 7-9= 6×7=` | `12+30=42 7-9=-2 6×7=42` | several expressions separated by spaces (or no-break spaces) |
| `=129+871=` | `=129+871=1000` | in **Strict**, start with `=` or a space; `129+871=` at the start of a run is left alone |

Results are underlined (a bar below the baseline), so a computed result can never be mistaken
for typed text. Leading zeros in operands are allowed (`007+005=12`); results have none.

**Left alone (no result rather than a wrong one).** Anything not matching the syntax is shown
exactly as typed. That includes:

- `1+2=3` and `2+2= 5`: `=` followed by a digit or a second `=`, or by up to 8 spaces (or no-break
  spaces) and then a digit that does **not** start another valid expression (`2+2= 5`, `2+2= 5+5`,
  `2+2= 1 000+1=` stay untouched; `1+1= 2+2=` computes both)
- `1 000+1=`, `1 000+1=` (no-break space), `1 000+1=` (narrow no-break space): a digit followed
  by up to 8 spaces invalidates the following number, so a thousands group is never read as an
  operand
- `0x10+1=`, `1e5+1=`, `l29+871=`, `4:30+1=`, `1'000+1=`, `1’000+1=`, `a1+1=`, `x=12+3=` (Strict)
- a number touching any printable ASCII character other than a space, full-width digits
  (`１２`), or combining marks
- `1.5+2=`, `1+2+3=`, `12×34=`, `-5+3=` (negative first operand), operands over 20 digits

Each of the 67 red-team (RT1) inputs is a regression test with the exact expected line for both
fonts (`tests/rt1_cases.py`). The full input rule is the `Oracle` class in `tests/testlib.py`.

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
- **Space runs of any length.** The space guards look through any number of spaces (D37, two state
  glyphs `spG` / `spD` carry the answer along the run): `2+2=` followed by 100 spaces and `5`, or
  `1` + 100 spaces + `000+2=`, give no result. All space kinds (space, NBSP, thin, figure ...) share
  one glyph and behave the same.
- **CoreText vs HarfBuzz on accents.** HarfBuzz decomposes `é` into `e` + a combining mark (both
  covered, so `é12+3=` is left alone); CoreText takes `é` from a fallback font, which ends the
  run, so `é12+3=` computes `15` there. Both behaviours are tested and neither is wrong.
- **Accessibility, copy and paste, search** see only what was typed (`129+871=`). The result is
  drawn by the font and is not part of the text. Screen readers will not read it. Worksheets
  that need the answer in the text should not use GlyphCalc.
- **Limits:** 20 digits per operand; `×` and `÷` take a single-digit second operand; no decimals,
  negative first operands, chains, precedence or parentheses.
- **Not built** (optional extras): a visible "?" box for intermediate glyphs, because it
  contradicts the rule that every internal glyph is blank and zero-width (that rule is what
  makes an aborted shaping show nothing rather than garbage); `ss01` soroban digits.
- Not tested: DirectWrite (Windows apps, Office) and Android text stacks.

## Abort safety (decision D33): both fonts are **fail-closed**

HarfBuzz has an operation budget (`max_ops`). When a long line exhausts it, HarfBuzz stops
running the remaining forward lookups (Type 8 lookups still run). A font whose last passes are
forward could then show a half-computed, wrong result. GlyphCalc is built so that this cannot
happen:

- every computed glyph stays an invisible zero-width state until the very end;
- **SEAL** (the last forward lookup) turns the `=` of every finished expression into `eqDone`;
- **REVEAL** (Type 8, so it still runs after an abort) shows the result glyphs only next to an
  `eqDone`. SEAL can only have run if every earlier pass finished.

So an aborted expression shows the typed text and no result, never wrong digits. CoreText's
growth cap (128× the input length) has the same effect, and the worst growth is far below it.

**Proof by forced abort** (`tests/test_abort_safety.py`): the test font carries 13 switchable
"burner" lookup groups in front of the program (1, 2, 4, … 4096 aliased passes, under `ss01` to
`ss13`), so a single font can burn any budget from 0 to 8,191 passes. For 20 lines (all four
operators, maximum lengths, several expressions per line), the test finds the largest budget
without abort and then shapes every one of the next 600 budgets, each of which aborts:

| font | aborted shapings | correct result | no result | **wrong** | class |
|---|---|---|---|---|---|
| GlyphCalc (Regular) | 12,020 | 82 | 11,938 | **0** | fail-closed |
| GlyphCalc Strict | 12,020 | 79 | 11,941 | **0** | fail-closed |
| negative control: pre-rework v1 font (`tests/fixtures/v1-control/`) | 12,020 | 6 | 11,235 | **779** | unsafe |

Examples the v1 control showed: `1-99999999999999999999=0`, `17/5=0000000000003r2`.

## How it works (short)

This is the "fixed-frame" engine of `research/06-arithmetic-designs.md` (decision D19): 13
top-level lookups, whatever the operand length, all wrapped in Type 7 (Extension) and registered
under `rlig` for `DFLT` and `latn` (decision D25: no `calt`/`rclt`, so turning those off does
nothing, and `rlig` cannot be turned off by `font-variant-ligatures`).

| # | lookup | type | job |
|---|---|---|---|
| 0 | GLUE | 6 | no-op match on every adjacent pair of expression glyphs (unsafe-to-break, live typing) |
| 1 | TAG | 8 (right to left) | find `A op B =`; tag each digit with its position; guard `=` followed by `=`, a digit, or spaces and a digit that is not an A tag (an A tag there is the start of another valid expression, so `1+1= 2+2=` computes both) |
| 2 | CONFIRM | 6 | check the left boundary (loose or strict) and "digit, spaces" before A; revert malformed chains; record the operator |
| 3 | PAD | 2 | pad A and B to exactly 20 digits with invisible zeros; insert typed result slots after `=` |
| 4 | COPY_A | 6 | every slot reads its digit of A from a **fixed** distance back |
| 5 | COPY_B | 6 | `+`/`−` slots read their digit of B the same way and form the column sum/difference |
| 6 | LOCAL | 6 | `−`: sign of the result; `×`: broadcast the multiplier; `÷`: remainder transducer |
| 7 | RIPPLE | 8 | carry (`+`, `×`) and borrow (`−`) in one right-to-left pass |
| 8 | REMAINDER | 6+2 | `÷`: append `r` and the remainder |
| 9 | ZEROS | 6 | blank leading zeros; put `-` before a negative result; normalise to hidden final digits |
| 10 | SEAL | 1 | `=` of every finished expression becomes `eqDone` (last forward pass) |
| 11 | REVEAL | 8 | hidden final digits within N+2 glyphs after `eqDone` become visible, underlined digits |
| 12 | CLOSURE | 3 | `zero` → alternates [`zero`, every other glyph]; `rlig` picks alternate 0, a no-op. It exists for subsetters: hb-subset's GSUB closure is depth-limited and otherwise drops ~400 deep pipeline glyphs, silently losing long results |

Nesting depth is 1 (far below HarfBuzz's limit of 64). Glyph IDs are ordered so that each
wildcard class is a few ID ranges, which keeps the sanitizer cost low.

| font | glyphs | lookups (top-level) | subtables | GSUB | TTF | WOFF2 |
|---|---|---|---|---|---|---|
| Regular | 2,074 | 117 (13) | 407 | 59,854 B | 119,268 B | 19,220 B |
| Strict | 2,074 | 117 (13) | 408 | 59,896 B | 119,344 B | 19,352 B |
| LCD | 2,074 (13 COLR) | 117 (13) | 407 | 59,854 B | 119,516 B | 19,104 B |

## Test results (2026-12-23, this Mac: macOS 14.6, HarfBuzz 15.0, Safari 17.6)

`sh tests/run_all.sh` ran everything below in about 4 minutes: **ALL GREEN**.

| suite | Regular | Strict |
|---|---|---|
| HarfBuzz (uharfbuzz), total; every shaping also asserted abort-free (`hb_shape_full`) | **162,077 / 162,077, 0 aborts** | **162,117 / 162,117, 0 aborts** |
| … exhaustive: every `+ - −` pair of operand strings of length ≤ 2, every `* × / ÷` case with A of length ≤ 3 | 124,700 | 124,700 |
| … every (\|A\|, \|B\|) length pair 1..20 × 7 operator spellings × 3 | 8,400 | 8,400 |
| … random 3,000 per operator; 45 max-length; 336 edge (incl. 21/22-digit operands with every leading digit); 67 RT1 (hand-written expected lines); 9,000 `=`-space-guard fuzz lines; multi-expression, text and noise lines | all pass | all pass, plus 40 strict run-split lines |
| … `rlig` off: untouched; `calt`/`rclt` off: still computes; Arabic context (`script=Arab`, `lang=ar`, the expression run after and between Arabic words): result printed once; GSUB features are exactly {`rlig`} | 29 / 29 | 29 / 29 |
| hb-shape CLI (HarfBuzz 14.2.1), random sample | 2,500 / 2,500 | 2,500 / 2,500 |
| CoreText (Swift `ctbatch`): oracle / glyph streams identical to HarfBuzz | 1,919 / 1,919 and 1,839 / 1,839 | 1,919 / 1,919 and 1,839 / 1,839 |
| CoreText worst growth ratio (limit 64×, cap 128×) | 15.75× (`1+1=`, `1-2=`); `1*2=` 11.0×; `7/3=` 11.25×; `9÷3=` 10.75× | 12.8× (`=1+1=`); `=1*2=` 9.0×; `=7/3=` 9.2× |
| Independent **outline decoder** (reads only outlines, no glyph names or tables): full font | 10,331 / 10,331 | 10,371 / 10,371 |
| … pyftsubset and hb-subset copies (defaults, all code points) | 205 / 205 each (all 2,074 glyphs kept) | 205 / 205 each |
| Lookup/rule coverage (traced per lookup with HarfBuzz's message callback) | 5,177 / 5,657 mappings observed (91.5%), every lookup fires, all 840 (\|A\|,\|B\|) pairs; 55,831 lines, 0 wrong | same |
| Forced-abort sweep (above) | fail-closed, 0 wrong of 12,020 | fail-closed, 0 wrong of 12,020 |

The 480 mappings never observed are all unreachable by construction: 440 RIPPLE cells for a
multiplication carry ≥ the multiplier (carry ≤ d−1 always), 30 CONFIRM cells for a 20th digit
with another valid digit to its left (a 21st digit becomes an overflow tag instead), and 10 ZEROS
cells for a carry or borrow out of the top slot (the frame has one spare slot).

| other checks | result |
|---|---|
| OTS (the sanitizer Chrome and Firefox run on web fonts), all three WOFF2 | pass |
| GSUB-drop canary: 3 fonts × 8 paths (HarfBuzz TTF, decoded WOFF2, hb-shape, after OTS, outline decoder, pyftsubset, hb-subset, CoreText) × 7 expressions incl. two 20-digit ones | 168 / 168 |
| Browsers, in-page width check (`tests/browser/test.html`, 59 rows, both fonts) | Chrome 53/53; Firefox 52/52 + 1 known (NBSP split); WebKit 48/48 + 3 known; Safari 48/48 + 3 known (WebKit word-by-word layout width; paint verified on the screenshot). Visual rows checked by eye, incl. an Arabic word before / around `12+30=` with `lang=ar`: `42` printed once in Chrome, Firefox and WebKit |
| Chrome **live typing** via CDP (`Input.insertText` character by character, key events, `appendData`; textarea, contenteditable, appended text node; Backspace then `=` again; edit in the middle), both fonts | test page 34 / 34; **the demo page's own textarea** 14 / 14 as shipped and 14 / 14 with its `@media` rule removed. The negative control with GLUE removed fails 17 / 17 on the bare editors (required) and 7 / 7 in the demo without the `@media` rule (informational, see note) |

Note on the demo: its `@media (max-width: 600px)` rule happens to make Chrome restyle the
textarea on every input, which re-shapes the whole line and masks the stale-prefix bug even
without GLUE. The live-typing test therefore also types into the demo with that rule deleted,
where only GLUE keeps the results correct. Pages should not rely on such accidents.

**Sanitizer headroom (decision D21).** HarfBuzz silently discards the whole GSUB if its sanitizer
runs out of budget. `tests/measure_sanitizer_budget.py` appends aliases of the entire lookup
program until that happens. Both fonts survive **40 complete extra re-walks** before the GSUB is
dropped, and the limit that stops them is the 16,384-subtable cap: one walk uses 407 (Regular)
or 408 (Strict) subtables, **2.5% of the cap**.

**Speed (HarfBuzz 15, median per line):** `12+30=` 35 µs; 20-digit + 20-digit 155 µs;
20-digit `−`, `×` or `÷` 89-101 µs.

Screenshots (checked by eye, including the max-length and negative digits):
`tests/reports/screens/{chrome,firefox,webkit}-test.png`, `{chrome,firefox,webkit}-demo.png`,
`chrome-typing-{Regular,Strict,control}.png`, `chrome-typing-demo-{Regular,Strict}.png`,
`chrome-typing-demo-no-media-rule-{Regular,Strict,Control}.png`.

## Rebuild and test

Requirements: Python 3.12 with `fonttools`, `uharfbuzz`, `brotli`, `opentype-sanitizer`,
`Pillow` (`pip3 install --user fonttools uharfbuzz brotli opentype-sanitizer pillow`);
`hb-shape` and `hb-subset` (`brew install harfbuzz`); Xcode command-line tools (`swiftc`);
Chrome and Firefox in /Applications.

```sh
python3 src/build_font.py                       # all three fonts -> fonts/, build/*.fea/.json
python3 src/build_font.py --boundary strict     # one font: --boundary loose|strict [--colr]
sh tests/run_all.sh                             # build + every test below (~3 minutes)
sh tests/run_all.sh --no-safari                 # skip the one Safari window
```

Individual steps (each writes a JSON report to `tests/reports/`):
`tests/test_canary.py`, `tests/test_harfbuzz.py --style Regular|Strict --exhaustive`,
`tests/test_coretext.py --style …`, `tests/test_abort_safety.py --style … [--control]`,
`tests/test_outline_decoder.py`, `tests/test_coverage.py`, `tests/measure_sanitizer_budget.py`,
`tests/browser/run_browsers.py`, `tests/browser/live_typing.py`.
`src/build_font.py --max-digits N` builds other widths (N=4 was used to test boundaries densely).

## Files

```
src/constants.py           shared names, paths, limits, character sets
src/glyph_outlines.py      7-segment digits and operators, underline bar (adapted from prototype/)
src/segment_glyphs.py      14-segment outlines for the printable ASCII text glyphs
src/glyph_inventory.py     every glyph: name, what it shows, outline it reuses, advance
src/gsub_program.py        generates the GSUB program (feature-file text), loose or strict
src/build_font.py          builds the TTF/WOFF2 (Type 7 wrapping, optional COLR, stats)
fonts/                     GlyphCalc-{Regular,Strict,LCD}.{ttf,woff2}
demo/index.html            the demo page
tests/testlib.py           oracle (Oracle class), decoder, HarfBuzz helpers
tests/rt1_cases.py         the 50 red-team inputs with expected lines for both fonts
tests/outline_decoder.py   independent decoder that reads glyph outlines only
tests/fixtures/v1-control  the pre-rework font, negative control for the abort test
tests/browser/             test page, browser runner, live-typing test (CDP)
tests/reports/             JSON reports and screenshots
```
