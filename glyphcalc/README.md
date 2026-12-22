# GlyphCalc

A font that does arithmetic. Type `129+871=` in GlyphCalc and you see `129+871=1000`. The
expression stays as typed and the font itself draws the result after `=`. There is no
JavaScript, plug-in or app logic: all the arithmetic happens in the font's OpenType `GSUB`
table while the text is shaped.

![GlyphCalc test page rendered in Chrome](tests/reports/screens/chrome-test.png)

## Try it

- **In a browser:** open `demo/index.html` (Chrome, Firefox or Safari). Type into the big field,
  for example `12+30=`, `7-9=`, `12×9=` or `17÷5=`. The page loads `fonts/GlyphCalc-Regular.woff2`
  through a relative `@font-face`, so it works offline from `file://`.
- **On macOS:** double-click `fonts/GlyphCalc-Regular.ttf` and choose *Install Font*. Then pick
  GlyphCalc in TextEdit (Format > Font > Show Fonts, in a rich-text document), Pages, Keynote
  and so on. Keep each expression on one line: these apps re-shape every wrapped line on its own.
- **On a web page:**

  ```css
  @font-face { font-family: "GlyphCalc"; src: url("GlyphCalc-Regular.woff2") format("woff2"); }
  .calc { font-family: "GlyphCalc"; white-space: nowrap; word-break: keep-all; }
  ```

  `white-space: nowrap` keeps an expression on one line. Safari needs `word-break: keep-all`
  (see the limitations below). Chrome and Firefox don't need it, and it does no harm there.

## Syntax

| you type | you see | notes |
|---|---|---|
| `129+871=` | `129+871=1000` | addition, A and B up to 20 digits |
| `3-5=` / `3−5=` | `3-5=-2` | subtraction (ASCII `-` or U+2212 `−`), negative results |
| `12*9=` / `12×9=` | `12×9=108` | multiplication by **one** digit, A up to 20 digits |
| `17/5=` / `17÷5=` | `17÷5=3r2` | division by **one** digit: quotient, then `r` and the remainder (no `r0`) |
| `7÷0=` | `7÷0=E` | division by zero |
| `1+2=3` | `1+2=3` | `=` followed by a digit: left alone, so ordinary text is not changed |
| `12+30= 7-9=` | `12+30=42 7-9=-2` | several expressions per line, and expressions inside other text |

Leading zeros in operands are allowed (`007+005=12`), and the result never has leading zeros.
Anything malformed is shown exactly as typed. That includes `1.5+2=`, `1+2+3=`, `12×34=`,
`-5+3=`, operands longer than 20 digits, and expressions preceded by a digit, `.`, `,`, `=` or
an operator. The full input rule is the regular expression in `tests/testlib.py`.

Glyphs: `0-9 + - − * × / ÷ = . , r E`, space and NBSP, in a monospace 7-segment style. Result
glyphs are COLRv0: the lit digit is drawn in the text colour over a faint "ghost 8" (grey, 9%
alpha), like an LCD. Renderers without COLR show the plain digit.

## Known limitations

- **No spaces inside an expression.** Browsers end the shaping run at a space, so `1 + 2 =` is
  not computed. Write `1+2=`.
- **One line.** If a line break falls inside an expression, each part is shaped separately and
  nothing is computed. In Chrome, with `word-break: break-all`, the result can even be wrong.
  Use `white-space: nowrap`. The result itself never wraps.
- **Safari / WebKit:**
  - WebKit splits the shaping run after an ASCII hyphen-minus, even with `nowrap`, so `3-5=` is
    not computed unless the element has `word-break: keep-all` (or `line-break: strict`). The
    true minus sign `−` always works.
  - WebKit shapes each HTML element separately, so `<b>12</b>+3=` is not computed in Safari
    (Chrome and Firefox compute it).
  - WebKit's synthetic bold adds a gap at each invisible padding glyph. Use the regular weight.
- **Accessibility, copy and paste** see only what was typed (`129+871=`). The result is drawn by
  the font and is not part of the text. Screen readers will not read it.
- **Limits:** 20 digits per operand; `×` and `÷` take a single-digit second operand; no decimals,
  negative first operands, chains, precedence or parentheses (see `research/DECISION-LOG.md`,
  D20, for the roadmap).
- Not tested: DirectWrite (Windows apps, Office) and Android/iOS text stacks other than WebKit.

## How it works (short)

This is the "fixed-frame" engine from `research/06-arithmetic-designs.md` (decision D19): nine
lookups, whatever the operand length. Every lookup is wrapped in Type 7 (Extension) and
registered under `rlig`, `rclt` and `calt` for `DFLT` and `latn`. So turning off `calt` (which
browsers do with letter-spacing or `font-variant-ligatures: none`) does not stop it.

| # | lookup | type | job |
|---|---|---|---|
| 1 | TAG | 8 (right to left) | find `A op B =`; tag each digit with its position; guard `=` followed by a digit |
| 2 | CONFIRM | 6 | check the left boundary; revert malformed chains to the typed glyphs; record the operator |
| 3 | PAD | 2 | pad A and B to exactly 20 digits with invisible zeros; insert typed result slots after `=` |
| 4 | COPY_A | 6 | every slot reads its digit of A from a **fixed** distance back (up to 43 glyphs) |
| 5 | COPY_B | 6 | `+`/`−` slots read their digit of B the same way and form the column sum/difference |
| 6 | LOCAL | 6 | `−`: sign of the result; `×`: broadcast the multiplier; `÷`: remainder transducer |
| 7 | RIPPLE | 8 | carry (`+`, `×`) and borrow (`−`) in one right-to-left pass |
| 8 | REMAINDER | 6+2 | `÷`: append `r` and the remainder |
| 9 | ZEROS | 6 | blank leading zeros; put `-` before a negative result |

Each operator has its own slot glyphs, and the wildcards of the long reads match only glyphs
that can occur inside that operator's expression. So neighbouring expressions on a line cannot
affect each other. Glyph IDs are ordered so that each wildcard class is one or two ID ranges,
which keeps the HarfBuzz sanitizer cost low (see below).

Font: 1,971 glyphs, 111 lookups (9 in the features, the rest nested), 359 subtables,
GSUB 51 KB, TTF 118 KB, **WOFF2 18 KB**.

## Test results (2026-12-23, this Mac: macOS 14.6, Safari 17.6)

| suite | result |
|---|---|
| HarfBuzz 15.0 (uharfbuzz): 3,000 random cases each for `+`, `−`, `×`, `÷` (lengths 1-20, all-9s, zeros, leading zeros, both operator spellings, ÷0) | 12,000 / 12,000 |
| HarfBuzz: edge cases from research/06 and /07, plus signs, unicode operators, separators | 120 / 120 |
| HarfBuzz: 2-4 expressions per line; expressions inside text; 3,000 random noise lines | 5,000 / 5,000 |
| HarfBuzz: exhaustive, every `+`/`−` pair of 1-2-digit operand strings and every `×`/`÷` case with a 1-3-digit A | 46,400 / 46,400 |
| hb-shape 14.2.1 CLI, random sample of the above | 2,500 / 2,500 |
| `calt` off, `calt`+`rlig` off, `calt`+`rclt` off: still computes | 12 / 12 |
| CoreText (Swift `ctbatch`): oracle check / glyph-for-glyph identical to HarfBuzz | 1,592 / 1,592 and 1,336 / 1,336 (larger run: 8,934 / 8,934) |
| Browsers, in-page width check of 30 rows (`tests/browser/test.html`) | Chrome 30/30, Firefox 30/30, Safari 28/28, system WebKit 28/28 (the 2 rows skipped in WebKit are the documented limitations) |
| OTS (the sanitizer Chrome and Firefox run on web fonts), TTF and WOFF2 | pass; GSUB, COLR and CPAL kept, and the sanitized font still computes |
| GSUB-drop canary (HarfBuzz TTF, decoded WOFF2, hb-shape, after OTS, CoreText) | 25 / 25; a negative control with the GSUB dropped fails as intended |

**Sanitizer headroom (decision D21).** HarfBuzz silently discards the whole GSUB if its sanitizer
runs out of budget. `tests/measure_sanitizer_budget.py` appends aliases of the entire lookup
program until that happens. The GSUB survives **45 complete re-walks** before it is dropped, and
the limit that stops it is the 16,384-subtable cap. So the font uses 2.2% of the subtable budget
and less than 2.2% of the byte budget.

**Speed (HarfBuzz 15, one line):** `12+30=` 31 µs; a 20-digit + 20-digit sum 134 µs; 20-digit `×`,
`÷` or `−` 68-80 µs.

Screenshots (checked by eye): `tests/reports/screens/chrome-test.png`, `firefox-test.png`,
`webkit-test.png`, and `chrome-demo.png`, `firefox-demo.png`, `webkit-demo.png`.

## Rebuild and test

Requirements: Python 3.12 with `fonttools`, `uharfbuzz`, `brotli`, `opentype-sanitizer`
(`pip3 install --user fonttools uharfbuzz brotli opentype-sanitizer`); `hb-shape`
(`brew install harfbuzz`); Xcode command-line tools (`swiftc`); Chrome and Firefox in
/Applications.

```sh
python3 src/build_font.py               # -> fonts/GlyphCalc-Regular.ttf + .woff2, build/*.fea/.json
sh tests/run_all.sh                     # build + OTS + canary + HarfBuzz + CoreText + budget + browsers
sh tests/run_all.sh --no-safari         # skip the one Safari window
```

Individual steps: `tests/test_canary.py`, `tests/test_harfbuzz.py --exhaustive`,
`tests/test_coretext.py`, `tests/measure_sanitizer_budget.py`, `tests/browser/run_browsers.py`.
Every step writes a JSON report to `tests/reports/`. `src/build_font.py --max-digits N` builds
other widths (N=4 was used to test the boundary cases densely).

## Files

```
src/constants.py         shared names, paths, limits
src/glyph_outlines.py    7-segment drawing (adapted from prototype/)
src/glyph_inventory.py   every glyph: name, what it shows, outline it reuses, result or not
src/gsub_program.py      generates the GSUB program (feature-file text)
src/build_font.py        builds the TTF/WOFF2 (COLR ghost, Type 7 wrapping, stats)
fonts/                   GlyphCalc-Regular.ttf, GlyphCalc-Regular.woff2
demo/index.html          the demo page
tests/                   oracle + HarfBuzz, CoreText, canary, budget, browser tests and reports
```
