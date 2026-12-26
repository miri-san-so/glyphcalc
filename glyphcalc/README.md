# GlyphCalc

A font that does arithmetic. Type `129+871=` in GlyphCalc and you see `129+871=1000`. The
expression stays as typed and the font itself draws the result after `=`, underlined. There is
no JavaScript, plug-in or app logic: all the arithmetic happens in the font's OpenType `GSUB`
table (feature `rlig` for every computing lookup; the optional display features `ss01`, `ss02`, `smcp`,
`pcap`, `c2sc` and `c2pc` only change how text is drawn, never what a result says) while the text is shaped.

![GlyphCalc test page rendered in Chrome](tests/reports/screens/chrome-test.png)

**The promise (D51).** An expression shows its correct result, nothing, or pending blocks (▮), possibly
followed by the true last digits of its result. It never shows a number that isn't its result. Blocks
appear only when HarfBuzz 15.2 or newer stops shaping part-way through a very long line (see "Abort safety");
on every other engine the choice is a correct result or nothing. Since v3.0 a recognised `=` that has no result
yet draws `=?` (one cell), and a plain `=` stands only next to the full, correct result (D57 draft; "`=?`" below). The promise is about what the font draws
for the text it is given. A host that splits the text into several shaping runs changes the input itself;
the "Host rules" below, and the Strict font, exist for that.

This is v4.0 (released 2026-12-26, tag `v4.0`, Version 4.000; release notes in `docs/releases/v4.0.md`). Against v3.4 it multiplies operands of up to 20 digits with a one-row running-total register (D67, `research/v4-mul-register.md`; 62 top-level lookups, a 20 × 20 product is 84 glyphs instead of 503), divides by divisors of **2 to 20 digits** with serial long division (D68, `research/v4-div-serial.md`; a divisor of 1 digit is unchanged), and frees 80 subtables (D66, `research/v4-merge80.md`). For `+`, `−`, `×` and division by 1 to 3 digits the font draws the same glyphs as v3.4 (`×`: 4,316,341 lines against v3.4, 0 differ, 0 wrong; MEASURED). Speed (MEASURED, uharfbuzz, median, v3.4 and v4.0 interleaved): 20 × 20 digits 1,153.5 → 257.5 µs (about 4.5 times faster), `9×9` 402.2 → 107.9 µs, `÷` 20 / 3 digits 1,284.8 → 408.1 µs; `+` and `−` within about 2% of v3.4. The font has 9,552 glyph IDs (170 are empty fillers of the shared glyph-ID layout), 428 lookups (373 top-level), 1,385 subtables (Strict 1,386) and 66,424 B of WOFF2 (Regular). Known limits new in v4.0: the sanitizer margin is 7 extra full walks, not 8 (14.29% of the binding limit), and on HarfBuzz 2.6.4 a short line with a long divisor can use up to 99.41% of that engine's operation budget (fail-closed); see "Known limits" and "Speed".

v3.4 (release date 2026-12-25, tag `v3.4`, Version 3.400) was the same output as v3.3 on every line tested (8,451,518 lines) with faster long multiplication (D65, `research/mul-ripple.md`). Each cell of the `×` grid takes its carry from its right neighbour in the same row, so a cell leaves MUL_CSA final, MUL_CARRY is gone (`×` is four lookups) and the 110 MUL_CSA rules, ordered by measured frequency, fail at the first glyph they test when the carry is wrong. No new glyphs (3,970; the 200 `xc_*` glyphs are not made), 2,001 subtables. Speed (MEASURED against the v3.3 tag, uharfbuzz): `7×5=` 290 → 119 µs (−59%), `7391×5026=` 433 → 190 µs (−56%), `739184620×502648193=` 1,004 → 388 µs (−61%), `73918462057391846205×5=` 348 → 187 µs (−46%), `5×73918462057391846205=` 485 → 309 µs (−36%), `125125*12512521=` 616 → 259 µs (−58%); `129+871=` (67 → 66 µs) and `1000/37=` (443 → 447 µs) did not move (MEASURED, uharfbuzz, Regular, median of 301 interleaved runs against the v3.3 tag). `--mul-grid csa` rebuilds v3.3's grid byte for byte. v3.3 (released 2026-12-25, tag `v3.3`, Version 3.300) was the same output as v3.2 with two division speed extras (D64): a null-slot pre-pass (KDIV_NULLS runs before KDIV_COPY and nulls the unused grid slots in one walk each) and a K = 2 dummy column (a 1- or 2-digit divisor runs in the K = 3 blocks with a dummy top column, so CASCADE computes 4 of 5 columns). MEASURED alone: `1000/37=` 518 → 490 µs and 482 → 459 µs. Combined speed: `1000/37=` 496 → 443 µs (−10.6%), `1/97=` 491 → 442 µs (−10.1%), `17/50=` 348 → 306 µs (−12.0%), `1000/123=` 469 → 447 µs (−4.8%), `999/999=` 559 → 534 µs (−4.4%); `12345678901234567890/999=`, `129+871=` and `512*512=` unchanged within ±0.5% (MEASURED, uharfbuzz, median of 301 interleaved runs against the v3.2 tag). v3.2 (Version 3.200) was the same font as v3.1 with the division subtables ordered by measured frequency (D63), so grid divisions run faster (`1000/37=` 845 → 495 µs, MEASURED; faster than v3.0). v3.1 (Version 3.100) added division by a **three-digit** divisor (D62; "Division by three digits" below), grid trims and GSUB compaction to make it fit, and unique short post glyph names (`uXXXX.<n>`; about -1.6 KB of WOFF2 against v3.0-style names). Fractions in prose with a 3-digit denominator compute (`1/128= inch` → `0.0078125`). Everything else is v3.0. What v3.0 changed against v2.1:
tiered rods for `+` and `−` (D56 draft, `research/v3-tiers-v2.md`; "How it works" below), the keycap fix (U+20E3 and
VS16 are inert covered glyphs, RT6-A A2 / RT6-B B2; it does not reach Chrome and Firefox on macOS, see Known limits),
HarfBuzz's hidden default-ignorables covered as inert glyphs (RT7 F1, `research/RT7-fix.md`), `=?` for an expression without a result (D57 draft,
`research/v3-qmark-v2.md`; "`=?`" below), division by a **two-digit** divisor (D58 draft, `research/v3-div-v2.md`;
"Division by two digits" below) and measured backtrack figures in the stats. The size and test
figures below are the v3.0 run's (`tests/reports/*.json`); sections not about those five keep their v2 wording and
sources. Every figure comes from `research/DECISION-LOG.md` (D36 to D55), `research/v3-tiers-v2.md`, `research/v3-qmark-v2.md`,
`research/v3-div-v2.md`,
`build/*.stats.json` or `tests/reports/*.json`; where two sources differ, the text says which one it uses.

## The three fonts

| font | file | left boundary of an expression | result style |
|---|---|---|---|
| **GlyphCalc** (Regular, default) | `fonts/GlyphCalc-Regular.{ttf,woff2}` | *loose*: the start of the text run, a space, or any character that is not a digit, letter, `.`, `,`, `=`, operator or other printable ASCII | underlined digits |
| **GlyphCalc Strict** | `fonts/GlyphCalc-Strict.{ttf,woff2}` | *strict*: a `=` or a space must come right before the first number, in the same run; a `=` directly after a digit does not count (D50 A8). Never computes in a right-to-left-script run (see the limits) | underlined digits |
| **GlyphCalc LCD** | `fonts/GlyphCalc-LCD.{ttf,woff2}` | loose, like Regular | COLRv0 "LCD" digits over a faint ghost 8 (plain underlined digits where COLR is not supported) |

All three fonts draw the result as soroban rods when the stylistic set `ss01` is on (see "Try it"). Regular and Strict have no COLR table. Use **Strict** where a browser or app may split the text
into several shaping runs (see the limits below), or where the text is untrusted: it then shows no result instead of
computing the part after the split.

## Try it

- **In a browser:** open `demo/index.html` (Chrome, Firefox or Safari). Type into the big field,
  for example `12+30=`, `7-9=`, `1.5+2.25-0.75=`, `12×9=` or `17÷5=`, or click an example. The radio buttons
  switch between the three fonts. The page works offline from `file://`.
- **On macOS:** double-click a `.ttf` in `fonts/` and choose *Install Font*. Then pick it in
  TextEdit (Format > Font > Show Fonts, in a rich-text document), Pages, Keynote and so on. Keep
  each expression on one line: these apps shape every wrapped line separately.
- **On a web page** (the full list of rules is under "Host rules"):

  ```html
  <link rel="preload" href="GlyphCalc-Regular.woff2" as="font" type="font/woff2" crossorigin>
  <style>
    @font-face { font-family: "GlyphCalc"; src: url("GlyphCalc-Regular.woff2") format("woff2");
                 font-display: block; }
    .glyphcalc { font-family: "GlyphCalc"; unicode-bidi: isolate; white-space: pre;
                 overflow-wrap: normal; word-break: keep-all; letter-spacing: normal;
                 text-transform: none; font-synthesis: none; }
  </style>
  <span class="glyphcalc" dir="ltr">129+871=</span>
  <textarea class="glyphcalc" dir="ltr" wrap="off"></textarea>
  ```

  To draw the result as soroban rods instead of underlined digits, add
  `font-feature-settings: "ss01";` to the `.glyphcalc` rule. `ss01` only changes how a finished
  result is drawn: a heaven bead worth 5 and four earth beads worth 1 per digit. It never changes what
  the result says, and `−`, `r`, `E` and the decimal point keep their normal form. With it off you get underlined digits.

  Wait for `document.fonts.load('1em "GlyphCalc"')` before showing the text. Highlight parts of
  an expression with `color` or `background` only: a change of weight, size or font splits the
  shaping run.

## What it computes

| you type | you see | notes |
|---|---|---|
| `129+871=` | `129+871=1000` | addition |
| `3-5=` / `3−5=` | `3-5=-2` | subtraction (ASCII `-` or U+2212 `−`), negative results |
| `1.5+2.25=` | `1.5+2.25=3.75` | decimals, up to **8 fraction digits** per operand (D52) |
| `1.50+2.5=` | `1.50+2.5=4.00` | the result keeps the longest operand's fraction length; `0.5-0.5=0.0`; never `-0` |
| ` -3+5=` / ` −3+5=` | ` -3+5=2` | only the **first** operand may be signed, with no space after the sign. A leading sign needs a space or `=` before it in the same run, and that space must follow the start of the text, a word, `=` or `, ; : ?` (D54). `-3+5=` at the very start of a run shows nothing (Regular) |
| `12-4+7=` | `12-4+7=15` | chains of **2 to 4 operands** joined by `+ - −`, evaluated left to right |
| `1.5+2.25-0.75=` | `1.5+2.25-0.75=3.00` | decimals and a chain together (checked on the shipped Regular font with HarfBuzz 15) |
| `12*34=` / `12×34=` | `12×34=408` | multiplication, A and B **1 to 20 digits each** (D43; since v4.0 one running-total register row of 41 cells, D67); `512*512=262144`, 20 nines × 20 nines gives all 40 digits |
| `17/5=` / `17÷5=` | `17÷5=3.4` | division by **one** digit (unchanged since v1), A up to 20 digits: exact decimal; repeating digits drawn with a bar (`22÷7=3.1̅4̅2̅8̅5̅7̅`); `ss02` shows the remainder form `3r2` (D55) |
| `1000/123=` / `17/250=` | `1000/123=8.1̅3̅0̅0̅8̅` / `17/250=0.068` | since v3.1, division by **three** digits (D62): the same display as below; `ss02` shows `8r16` |
| `1000/37=` / `17/50=` | `1000/37=27.0̅2̅7̅` / `17/50=0.34` | since v3.0, division by **two** digits (D58 draft): the exact decimal, repetend barred, when the expansion ends or repeats within 8 fraction digits; `84/12=7` |
| `1/97=` | `1/97=0.01030927…` | otherwise the first 8 fraction digits, **truncated** (not rounded), and the cut marker `…`; `ss02` shows `0r1` (`1000/37=27r1`) |
| `1/1250=` / `1/1234=` | `1/1250=0.0008` / `1/1234=0.00081037…` | since v4.0, division by **4 to 20** typed digits (D68), A up to 20 digits: the exact decimal when it ends within 8 fraction digits, with no marker; otherwise 8 truncated digits and the cut marker `…` (`0.00000000…` when all 8 are 0). No repetend bars. A remainder of 0 shows the integer. `ss02` shows `q r rem`. A divisor of any length up to 20 whose digits are all 0 shows `E`; more than 20 typed digits (leading zeros count) shows no result; a divisor computes by value (`1/0001=1`) and the display style follows the typed length |
| `7÷0=` | `7÷0=E` | division by zero |
| `total 64+36= ok` | `total 64+36=100 ok` | expressions inside other text; a space ends an expression |
| `12+30= 7-9= 6×7=` | `12+30=42 7-9=-2 6×7=42` | several expressions separated by spaces (or no-break spaces) |
| `=129+871=` | `=129+871=1000` | in **Strict**, start with `=` or a space; `129+871=` at the start of a run is left alone |

Limits of `+` and `−` (D52, D53): up to **160 digits before the point** and 8 after it, in each
operand, and 2 to 4 operands. A result can have 161 integer digits (160 nines plus 1 gives a 1 and 160 zeros; checked on the shipped Regular font).
An operand with 161 integer digits, a ninth fraction digit or a fifth operand shows no result.
`×` and `÷` take no decimals, no sign and no chains (a `÷` divisor is 1 to 20 typed digits, see the table). For the remainder form (`17÷5=3r2`, as in v1 and v2.0) set `font-feature-settings: "ss02";`. It changes only how a finished `÷` result is drawn and runs before SEAL (D55, D55a); `10/3` shows `3r1`.

Results are underlined (a bar below the baseline), so a computed result can never be mistaken
for typed text. Leading zeros in operands are allowed (`007+005=12`); results have none.

**A worked decimal chain.** `1.5+2.25-0.75=`, shaped with the shipped Regular font in uharfbuzz (HarfBuzz 15); the
final stream is 204 glyphs. TAG and CONFIRM tag the three operands from the right. PAD_OPERANDS pads each fraction to
8 digits with invisible zeros so the points line up. PAD adds the rod frame (169 rods) after the `=` (this trace is v2.1's; since v3.0 PAD adds the 29-rod short tier, so the stream is shorter). FETCH_1 to FETCH_3 each
read one operand's digit into every rod as a signed column sum; an operand that has been read is hidden from the next pass.
NORMALIZE turns the sums into digits and carries, and RIPPLE, ZEROS, SEAL and REVEAL finish as for any sum. The visible result
is `3`, the point and `00`: the longest operand (`2.25`) has two fraction digits, so the result keeps two. `docs/versions/v2.md`
(section 3.4b) has the stream after each lookup.

**Left alone (no result rather than a wrong one).** Anything not matching the syntax is shown
exactly as typed. That includes:

- **Written answers.** `1+2=3` and `2+2= 5`: `=` followed by a digit or a second `=`, or by any number of spaces (or no-break
  spaces) and then a digit that does **not** start another valid expression (`2+2= 5`, `2+2= 5+5`,
  `2+2= 1 000+1=` stay untouched; `1+1= 2+2=` and `1+1= -3+5=` compute both). `=` followed directly by any visible glyph and then a digit,
  or across spaces by a sign, point (including the look-alikes `．`, `٫`, `․`, `﹒`), dash (`– —`), currency sign and so on (`3-5=-2`, `2+2=.5`, `2+2=$4`, `2+2= –4`), guards the `=` too (D42, D50 A3).
  Since D54, `=` + any visible glyph + an optional sign or point + a digit gives no result (`7-9=(-2)`, `5-8=[-3]`, `2+2=$-3+5=`, `7-9=–.5`).
  Still computing: `1+1=-x`, `2+2=-`, `1+1=)`, `2+2=?`, `7+5= ____`.
- **Dates, phone numbers, version numbers.** Two ASCII `-` operators in one chain give no result: `2024-12-23=` and
  `555-123-4567=` stay inert. `10-2-3=` shows nothing; `10-2−3=` and `10−2−3=` compute (5). A single `10-2=` still computes.
- **Thousands groups and other number formats.** `1 000+1=` (space, no-break space or narrow no-break space): a digit followed
  by any number of spaces invalidates the following number. `0x10+1=`, `1e5+1=`, `l29+871=`, `4:30+1=`, `1'000+1=`, `1’000+1=`,
  `a1+1=`, `x=12+3=` (Regular; Strict computes `x=12+3=15`, a true equation). Full-width, ideographic and Arabic separators and points (`1，000+1=`, `1٬000+1=`, `1、000+1=`, `1．5+1=`) are never a separator or a point; there is no result (D54).
- **Malformed numbers.** `.5+1=`, `1.+1=`, `1.2.3+1=`, a comma decimal `1,5+2=`, a ninth fraction digit.
- **Signs and operators in the wrong place.** A sign after a space or an operator: `- 5+3=`, `10 - 3+2=`, `1 - -3+5=`, `2+2= –3+5=` (en dash). `√`, `±`, `°`,
  primes, or `x`/`X` right before an operand (D50 A1). A signed chain after spaces that follow an operand end, a single letter, a digit or a symbol gives no result: `(2+3) -3+5=`, `a -3+5=`, `5 -3+5=`, `x! -1+2=`. `Balance -3+5=` and `Total: -1+3=` compute. Prose equality `2 = 3+4=` or `1 = 2+3=` gives no result in both fonts (D35 refined by D54).
- **Mixed or unsupported forms.** `2+3*4=`, `1.5*2=`, `-3*4=`, `3*4*5=`, `1+2+3+4+5=` (five operands); precedence and parentheses.
- **Look-alikes (D50).** Characters that look like a digit or an operator but are not one (`·`, `√`, `𝟏` mathematical digits, Arabic-Indic
  digits, superscripts, `O` or `l` for `0` or `1`, `≠`) are drawn in the same 14-segment style and never compute. `2+2≠5` is not read as `2+2=`. Since D54, Greek, Cyrillic, `∞`, vulgar fractions (`½`), Roman numerals (`Ⅻ`), full-width punctuation, curly quotes and guillemets are covered too (285 glyphs) and never compute; a number touching them shows no result.
- A number touching any printable ASCII character other than a space, full-width digits (`１２`), or combining marks.
- `+`, `−` operands over 160 integer digits, `×`/`÷` operands over 20 digits and `÷` divisors over 20 typed digits.

Each of the 151 red-team (RT1) inputs and 185 RT4 inputs is a regression test with the exact expected line for both
fonts (`tests/rt1_cases.py`: `RT1_CASES`, 151 entries; `tests/rt4_cases.py`: `RT4_CASES`, 185 entries; an earlier version of this file said 83 RT1 inputs). RT5, RT6 and RT7 add 110, 16 and 27 such lines (`tests/rt5_cases.py`, `rt6_cases.py`, `rt7_cases.py`). The full input
rule is the `Oracle` class in `tests/testlib.py`.

Glyphs: digits, `+ - − * × / ÷ = r E` and the point, the barred digits and the division point (D55), all printable ASCII (14-segment style, so ordinary text
around an expression renders in GlyphCalc), 162 look-alike signs, dashes, currency signs and foreign digits (D50), full-width digits,
the space, no-break space (U+00A0), narrow no-break space (U+202F), the fixed-width spaces U+2000 to U+2006, U+205F, U+3000 and TAB (all drawn with the
space glyph), 285 inert script, number-form and punctuation glyphs and 11 point/separator look-alikes (D54), and since v3.0 the
combining keycap U+20E3 (drawn as a key frame) and VS16 U+FE0F (no outline, no advance) as inert glyphs too: `1⃣000/7=`,
`1⃣+1=` and `1️000/7=` show nothing in HarfBuzz and CoreText (RT6-A A2, RT6-B B2; Chrome and Firefox on macOS draw a digit
before VS16 with the emoji font, so the fix does not reach them, RT7 F2). Since v3.0 the characters HarfBuzz hides but
does not skip are covered too, all by one glyph with no outline and no advance: the Mongolian free variation selectors
U+180B to U+180D and U+180F and the TAG characters U+E0020 to U+E007F (100 code points; CGJ U+034F already uses the
combining-mark glyph). Uncovered, each was an invisible boundary inside one run: `1234\u180b5678+1=` drew
`12345678+1=5679` and `2+2=\u180b5` drew `2+2=45`, in both fonts (RT7 F1). Now they show nothing. The font has 4,005 glyphs (since v3.0 including `eqShown` and the
`=?` outline helper, D57, and 595 glyphs of the two-digit division grid, D58 draft: its cells, rods and states, the
barred 0 and 9, and the cut marker `…`). Every internal glyph has zero advance and no outline, except the 32 pending-block glyphs (D51, D53, D55, D58), which are only
visible when HarfBuzz 15.2 or newer stops shaping part-way. The cut marker's sealed form draws three small squares,
not a digit block, so a cut decimal cannot read as a longer number while it is pending.

## Host rules

Every rule below was found by a test. A page or app that follows them gets the behaviour in this README. One that does not may get no result or, with Regular, a wrong-looking result when the host splits a number.

1. **One font file. Never slice by `unicode-range`** (D49, RT4 C-4). Slicing splits the font, and the blockers for full-width digits and combining marks go missing. Use `font-synthesis: none` (no fake bold or italic).
2. **One line, no wrap after `=`.** Use `white-space: nowrap` or `pre`. WebKit shapes each wrapped line alone and drops the trailing space, so after a break behind `= ` the right-hand guard is lost (D49 C-6); a wrapped line also loses the `=?` (RT7 F8). Between `=` and a written answer type an ordinary space or a narrow no-break space (U+202F): both held in Chrome, Firefox, WebKit and CoreText (RT7). **Do not use a no-break space (U+00A0) there.** Firefox splits the run at it when the line has no ordinary space, and then both fonts compute the written answer: `2+2=\u00a05` shows `2+2=4 5` in Regular and Strict (RT7 F4). Add `word-break: keep-all`: Safari splits after every `-` otherwise.
3. **One plain text node per expression.** No `<span>` that changes size, weight or font, no `<wbr>`, inside an expression; highlight with `color` or `background` only. Chrome and Firefox compute across plain spans, a colour change and a link inside A; WebKit splits at all of them.
4. **Chrome canvas: set `ctx.textRendering = "optimizeLegibility"` (or `"geometricPrecision"`).** By default Chrome shapes canvas text word by word and every space guard is blind: `2+2= 5` shows 4 in both fonts (D49 C-5, measured). Without the setting, canvas is an unsupported host.
5. **Keep lines that hold expressions under 10,000 characters** (D51). Dense product lines cost about 0.1 ms per character (a 100,000-character line took 10 s of layout in Chrome and 2.3 s per keystroke in Firefox). Firefox shapes in pieces of 32,760 characters and can cut mid-number. CoreText applies no GSUB on a line over 10,240 UTF-16 units (it then shows no result). HarfBuzz 15.2 can show pending blocks on very long lines. No font-side cap exists, because GSUB has no counter.
6. **Printing and PDF: use a tagged PDF and an ActualText-aware reader.** Chrome's Ctrl+P and `--print-to-pdf` write tagged PDFs with the typed text in `/ActualText` spans, which PDFium, PDFKit, Acrobat and MuPDF read correctly. pdfminer and pypdf ignore ActualText and show NULs, and no font can change that; an untagged Chrome `page.pdf()` has no ActualText (D49). PDFs made by Quartz (WebKit, Safari and Firefox on macOS) read correctly through the font's post names, except emoji pieces: their text layer drops a skin tone (WebKit, Firefox) and Firefox's drops VS16, so `1\ufe0f000/7=` copies as `1000/7=` (RT7 F10, cosmetic). The result is never in the text layer: a PDF holds only what was typed.
7. **Right-to-left text: isolate the expression** with `unicode-bidi: isolate; direction: ltr`. Use **Strict** if the page may run on HarfBuzz 2.7 or older. Without the isolation (`direction: rtl` on the line) the `=` takes the paragraph direction and leaves the run: a valid sum shows nothing and an over-limit sum shows a bare `=` instead of `=?` (RT7 F8, Chrome, Firefox, WebKit). Isolating the whole line, Arabic word included, is not enough: after an Arabic letter the digits are Arabic numbers (bidi rule W2). Isolate the expression alone. (RT7 did not run that form in browsers.)
8. **Load with `font-display: block`, regular weight.** Do not subset with a feature whitelist (it strips the rules); use `pyftsubset`, or do not subset.
9. **Use Strict for untrusted text and for any host that splits runs.** Every browser and CoreText split runs at some invisible characters; the measured lists are under "Run splits" in Known limits. A split inside an operand is invisible, so in Regular the part after it computes and the line can show a **wrong-looking number** (`1234\u200d5678+1=` shows `12345678+1=5679` in Chrome). Strict shows no result there: it holds against splits inside operands (RT7 F3, every host). Strict does **not** hold against a written answer after a split character: `2+2=5\ufe0f`, `2+2=\u200b5` and `2+2=5\u200d` show `2+2=45` in both fonts in the hosts listed below (RT7 F4). No font rule can see across a split. Keep such characters out of text next to an `=`.
10. **Display features:** `ss01`, `ss02`, `smcp`, `pcap`, `c2sc` and `c2pc` are the only features besides `rlig`, and none can change a result. With small caps or petite caps (real or synthesized) letters draw as full-size capitals and `0x10+1=` still shows nothing (D49 C-2, fixed).
11. **WebKit: `word-break: keep-all`, or write minus as U+2212 `−`.** Without one of them WebKit measures the box of `3-5=` word by word and the width can be off (RT5-B B3). Rule 2 already asks for `keep-all`.

## Known limits

- **Run splits.** The font only sees one shaping run. If a browser or app splits an expression
  into several runs, Regular computes the part after the split (for example `000+1=` in
  `1 000+1=`), and Strict shows nothing for it. A split right after `=` hides a written answer from the
  guard in **both** fonts. Invisible characters measured by RT7 (`1234X5678+1=` and `2+2=X5` / `2+2=5X`,
  macOS, `research/RT7-rc.md` F3 and F4):

  | Host | splits inside a number (Regular computes the tail; Strict shows nothing) | written answer computes after it (both fonts) |
  |---|---|---|
  | Chrome | ZWJ, ZWNJ, VS15, VS16, RLM | VS15 or VS16 after the answer, a keycap, RLM before it |
  | Firefox | ZWSP, WJ, VS16, BOM, NBSP (a line with no ordinary space) | NBSP, ZWSP, WJ, RLM before it; a skin tone after it |
  | WebKit | ZWJ, ZWNJ, ZWSP, WJ, SHY, U+180E, VS1, VS14, VS15, VS17, LRM, U+2061 to U+2064, BOM, U+1D173 | ZWSP, SHY, WJ, ZWJ, RLM, U+180E before it; VS15 after it (and TAG DIGIT ONE or CANCEL TAG, measured before the RT7 fix) |
  | CoreText | ZWJ, ZWNJ, U+180E (and the visible skin tones, U+20DD, U+20E0) | ZWJ or a skin tone after it, U+180E before it (CANCEL TAG too before the RT7 fix) |

  The browser columns were measured on the release candidate before the RT7 fix and not re-run since; the fix only
  covers characters, so it can remove a split, not add one. The width of a split is zero, so the line reads `12345678+1=5679` or `2+2=45`. Since the RT7 fix CoreText no longer
  splits at TAG DIGIT ONE or CANCEL TAG inside a number (covered); it drops the TAG space, capital letters and
  punctuation before shaping, and the line then computes what is drawn. Measured cases in more detail:
  - **Firefox** splits a run at a no-break space when the run contains no ordinary space, so in
    Regular `1 000+1=` with U+00A0 shows `1`. Strict shows no result there (tested). An unsigned decimal is also affected: `1\u00a0000.5+1=` shows `1.5` in Regular and nothing in Strict. A signed chain after the split shows nothing (D54). Firefox also splits at ZWSP and, in very long lines, at 32,760 characters (host rule 5).
  - **Safari / WebKit** shape each HTML element separately (`=<b>1</b>29+871=`), split at a soft hyphen (SHY) and a zero-width space (ZWSP), and split after
    an ASCII `-` unless the element has `word-break: keep-all`. In Regular `1`, SHY, `29+871=` can show 900; Chrome shows 1000 and Strict shows nothing (D50). WebKit *paints* a line with
    ordinary spaces as one run (correct, checked on the screenshots), but its line layout
    *measures* each word separately, so the box width of `1 000+1=`, `2+2= 5` and similar can
    be one cell off (more or less trailing space). The test page lists these as known.
  - Chrome and Firefox compute across plain `<span>`s, a colour change and a link inside A, but
    split at a size change and at `<wbr>` (Strict then shows nothing). WebKit splits at all four.
- **A signed chain must start after a space (B1).** `-3+5=` at the very start of a run shows nothing (D54).
- **Uncovered characters** (CJK, emoji, `➖`) still end the run: `字 -3+5=` computes (D54).
- **The word look-back is 8 letters** (D54).
- **Prose equality is narrow.** `(2+3) = 5+1=` and `2*3*4= 5+1=` still compute; only "digit, spaces, `=`" counts as prose equality (D54).
- **Division shows a bar, not text.** The barred digits and the cut marker `…` of a division are drawn by the font (bars for divisors of 1 to 3 digits, since v4.0 the marker also for 4 to 20); copy, search and PDF text see only what was typed (`22/7=`, `1/97=`). The bar needs the font's own digits: a host that replaces the result glyphs breaks it. `ss02` shows the remainder form, and with `ss02` on the decimal never appears (D55).
- **No ligature may touch visible glyphs (D55a).** From HarfBuzz 12, a Type 4 ligature cut by the budget leaves its ligature glyph plus the leftover components. `ss02` therefore joins hidden glyphs before SEAL, so a cut shows nothing.
- **Word joiner.** A word joiner (U+2060) between the digits of a decimal shows no result in Firefox and WebKit (RT5-B B5): fail-closed there only. Between the digits of an integer it splits the run in Firefox and WebKit, and Regular computes the tail: `1234\u20605678+1=` shows `12345678+1=5679` (RT7 F3). Strict shows nothing.
- **The keycap fix does not reach Chrome and Firefox on macOS (RT7 F2).** There a digit followed by VS16 is drawn by the emoji font, so the run splits before GlyphCalc sees VS16. In Regular `1\ufe0f000/7=` shows `1000/7=0`, `12\ufe0f3+1=` shows `123+1=4`, and `1\ufe0f\u20e32+3=` draws a keycap and `2+3=5`. WebKit, CoreText and HarfBuzz apps show nothing; Strict shows nothing in all three browsers.
- **An invisible covered character beside the space after `=` (RT7 fix).** VS16, CGJ and the hidden default-ignorables guard a written answer only directly after `=`. Next to the space before the answer they do not: `2+2=\u180b 5`, `2+2= \u180b5`, `2+2=\ufe0f 5` and `2+2= \u034f5` show `2+2=4 5` in both fonts (with a start marker in Strict), on every HarfBuzz and in uharfbuzz. The font sees a visible glyph there. 402 of 29,820 to 29,925 lines per font in the RT7 fix sweep, all of this one form (`research/RT7-fix.md`).
- **HarfBuzz 2.6.4 skips VS16 (RT7 F9, cosmetic).** It skips VS16 in GSUB matching, so `1\ufe0f000/7=` computes `1000/7` there. VS16 has no outline, so the line reads as a correct `1000/7=142.857142…`. 3.4.0 and later show nothing.
- **Firefox 32,760-character cut inside a decimal.** The cut can land inside a decimal number (RT5-B B2). Covered by the 10,000-character rule (host rule 5).
- **WebKit vertical text.** In upright vertical text Chrome and Firefox are fixed (D49: the vertical advance is 1 em for a visible glyph and 0 for the others, so `12+30=` at 40 px is 320 px tall, not 7,040). WebKit draws this font sideways in upright vertical text for any string, plain digits included: cosmetic.
- **Pending blocks (▮).** On HarfBuzz 15.2 or newer, a shaping that exhausts its budget stops every later lookup, and sealed digits that were not revealed draw as an underlined block crossed by a white X (D54) instead of a digit, so it cannot pass for a digit beside a point (D51). Blocks are non-numeric by design and never survive a finished shaping. A 656,700-character line showed 29,595 pending expressions and 14,185 blank ones on 15.2.0, and 0 wrong.
- **GLUE glues spaces.** The first lookup matches every adjacent pair of expression glyphs
  *including spaces* as a no-op. This makes HarfBuzz mark them unsafe-to-break, so Chrome
  re-shapes the whole expression while you type, and it makes Firefox shape across ordinary
  spaces. Spaces are included on purpose: the guards
  "digit, spaces, operand" and "`=`, spaces, digit" need context across spaces, and without
  space in a lookup Firefox shapes word by word.
- **Space runs of any length.** The space guards look through any number of spaces (D40, three state
  glyphs `spG` / `spD` / `spS` carry the answer along the run; `spS` is D54): `2+2=` followed by 100 spaces and `5`, or
  `1` + 100 spaces + `000+2=`, give no result. All space kinds (space, NBSP, thin, figure, en, ideographic ...) share
  one glyph and behave the same.
- **A trailing unfinished expression** after `= ` hides every result before it on that line until its `=` is typed (RT4 F8, usability).
- **CoreText vs HarfBuzz on accents.** HarfBuzz decomposes `é` into `e` + a combining mark (both
  covered, so `é12+3=` is left alone); CoreText takes `é` from a fallback font, which ends the
  run, so `é12+3=` computes `15` there. Both behaviours are tested and neither is wrong. `=e` + U+0301 + `5` is guarded only when precomposed (D50).
- **Accessibility, copy and paste, search, PDF text** see only what was typed (`129+871=`). The result is
  drawn by the font and is not part of the text. Screen readers will not read it. Worksheets
  that need the answer in the text should not use GlyphCalc.
- **Size limits:** `+` and `−` take up to 160 digits before the point, 8 after, 4 operands; `×` takes up to 20 digits in **each** operand (D43);
  `÷` takes up to 20 digits and a second operand of **one to 20** typed digits (two since v3.0, three since v3.1, four to 20 since v4.0; `1/1234=` shows `0.00081037…`, `5/00=` and an all-zero divisor of any length up to 20 show `E`). More than 20 typed divisor digits (leading zeros count) shows no result; `=?` is unchanged. No decimals or sign with `×` and `÷`, no chains of `×` or `÷`, no
  precedence or parentheses (v3, `docs/versions/v3.md`).
- **Multiplication cost (D43, D65, D67).** Since v4.0 `×` runs on a running-total register (D67): a 20 × 20 product shapes in 257.5 µs against 1,153.5 µs for v3.4 (MEASURED, uharfbuzz, median, interleaved; the Speed section has the other lines). The register's nested calls make HarfBuzz 2.6.4 to 11.x charge 2·|A|+3 ops per place, so the op share of `×` on 2.6.4 went from 8.50% to 38.02% (14.2.1: 36.62% to 3.90%; MEASURED, RT12 addendum). The paragraph below is v3.4's grid, kept as history. On modern HarfBuzz the cost of a v3.x product grows as q·N² (q digits in B,
  N = 20). v3.4's row-ripple MUL_CSA (D65, `research/mul-ripple.md`) tests the carry of the right neighbour first, so a
  rule that does not apply fails after one glyph test: 3,804 → 1,210 µs (−68%, 3.1 times faster) for 20 digits × 20 digits and
  341 → 154 µs (−55%) for `512*512=` (uharfbuzz, interleaved medians, MEASURED against the v3.3 tag). D43 measured Chrome
  layout at 0.33 ms and 3.8 ms for `512*512=` and 20 × 20 with v2's grid. A page with many 20 × 20 products still
  re-shapes noticeably on each edit. The next costs are MUL_FILL_A (long lines) and MUL_READ (short lines).
- **A `+` or `−` costs about 190 glyphs (D53).** `1+1=` becomes 193 glyphs in Regular, 48.25 times its length
  (`tests/reports/coretext-Regular.json`; Strict 38.8×). CoreText's cap is 128 times, so every expression stays inside it; the target is 64×.
- **HarfBuzz 2.x output cap (D38, D52).** HarfBuzz 2.x limits the shaped output to about
  `max(32 × input length, 8192)` glyphs (3.x and later: 64 and 16,384). A packed `1+1= ` unit grows 48.25×, so on 2.x
  **a line of 43 or more packed one-digit sums shows no result at all**. Never a wrong digit. `test_hb_versions` reports these as
  `blank_over_hb2_buffer_cap` (2 of 172 packed lines per font on 2.6.4, none on later versions). Whether such a line computes can depend on the buffer's earlier use (RT4 F5). No browser
  ships HarfBuzz 2.x. The real fix is v3's tiered rods (D46).
- **Right-to-left scripts on HarfBuzz 2.7 and older (D41).** These versions reverse a run in a
  right-to-left script (Arabic, Hebrew, Syriac, Thaana and more) before it reaches the font.
  **Strict** therefore never computes in such a run, on any engine (all 31 RTL script tags are
  registered with an empty language system). **Regular** computes there, which is correct from
  HarfBuzz 2.8, but on 2.7 and older an expression **typed backwards** after RTL text computes a false
  line (`=99+21` shows `111=99+21`; 10 of 10 test lines on 2.6.4, `reversed_wrong_known_limit` in
  `tests/reports/hb-versions.json`). Browsers are not affected; native apps on older Linux (Ubuntu 22.04
  ships HarfBuzz 2.7.4) can be. Use Strict there. Browsers also put Arabic-Indic digits in separate bidi runs (D50).
- **Other residuals from RT4** (fail-closed or cosmetic): `2+2=/=5` shows 4, which reads as 4 ≠ 5; clicking the drawn answer in WebKit edits operand B (caret placement, C-8); after an abort on HarfBuzz 12 to 15.x, `ss01` results can draw as 7-segment digits instead of beads (F7); HarfBuzz's op counter overflows at 524,288 and 2,097,152 characters, never wrong (F9); TAB handling in browsers depends on `white-space` (D50).
- **`=?` gaps (D57 draft).** A bare `=` (no mark, no result) is still possible when an abort lands in GLUE, TAG or CONFIRM, before the `=` is recognised (measured in the forced sweeps only), and for `×` / `÷` with A over 20 digits (TAG cannot see them). (In v3.x a `÷` divisor longer than 3 digits also showed a bare `=`, `5/0007=`, RT8 K3; since v4.0 that divisor computes.) CoreText applies no GSUB on a line over 10,240 UTF-16 units, so an over-limit expression there shows a bare `=` (at 10,240 units it still shows `=?`; RT7 F7; host rule 5 keeps lines under 10,000 characters). A run split can lose the mark: a split inside an over-limit operand or right before `=` shows a bare `=` (`1{161}+1\u200b=` in Firefox and WebKit, RT7 F6). A split can also add one: when it cuts a written answer off, the font sees `1{161}+1=` alone and draws `=?` beside the answer (`1{161}+1=5\ufe0f` in Chrome, `1{161}+1=\u200b5` in Firefox and WebKit, `1{161}+1=5\u200d` in CoreText; RT7 F5). On HarfBuzz 15.2 and newer a `=?` can stand next to the full, correct result (an abort in REVEAL or REVEAL_EQ). The mark is visual only: copy and paste and the PDF text layer read `=`.
- **Two-digit division (D58 draft).** A result that neither ends nor repeats within 8 fraction digits is cut, not
  rounded: `1/97=0.01030927…`; the `…` is part of the result (underlined), a typed `…` is not. About 38% of random
  two-digit divisions are cut (`research/v3-div-v2.md` §3). A grid division grows up to 59.6× (`1/10=`; target 64×, cap
  128×), so on HarfBuzz 2.x (v3.x figures; v4.0's worst division growth is 18.4×) a line of about 23 to 28 or more short two-digit divisions shows nothing (the 2.x output cap,
  D38, fail-closed). A division costs 0.6 to 1.7 ms on HarfBuzz 15 and is the heaviest line of the font in HarfBuzz
  14.x's op budget (about 22% for ten `1/97=` on one line). Dates such as `12/25=` compute (`0.48`; decided for the release, D61), and since v3.1 so do fractions in prose with a 3-digit denominator (`1/128= inch` → `0.0078125`, `640/480=`; RT8 K1); dates with a year still do not. Since v3.1 a divisor of three digits works; v3.1 made grid divisions about 35% slower and v3.2 recovered it (`1000/37=` 845 → 495 µs, MEASURED; v3.0 about 620 to 640 µs); a line of 10 or more twenty-digit divisions by two or three digits shows nothing on HarfBuzz 2.6.4 at certain counts only (windows such as 10, 15, 22 to 23, not a fixed limit; every other engine computed all 80; RT8 K4), and the 14.x worst op share is about 29% (D62). Worst growth 63.2×, reached by any one-digit A over a two-digit B (`9/99=`; RT8 K8). This paragraph describes v3.x's grid. Since v4.0 a divisor of 4 to 20 digits computes on the serial register (D68) and the worst growth is 18.4× (CoreText, MEASURED; target 64×), so the counts above are v3.x's and were not re-run for v4.0.
- **HarfBuzz 2.6.4 long-divisor allowance (v4.0).** On HarfBuzz 2.6.4 a short line with a long divisor (for example `8/0000000000009=`, a divisor typed with leading zeros) uses up to **99.41%** of that engine's operation budget (1,018 of 1,024 ops), because the 1,024-op minimum binds on short lines. No tested line crossed 100% (about 216,000 leading-zero divisions plus 28,234 candidates; all of RT12's 3,502 lines per style are correct on 2.6.4), and a line that did cross would show nothing (fail-closed; 281,878 forced cuts gave 0 WRONG). Divisors of 2 and 3 digits peak at 58.79% there. On 3.4.0 to 11.0.0 the same line is 6.21%, on 14.2.1 9.83% and on 15.2.0 the worst line is 0.90% (Regular; MEASURED, `docs/releases/v4.0.md`). Glyph output on 2.6.4 is identical to 15.2.0 on `1000/1234=` and on a 20-digit by 20-digit division.
- **Sanitizer margin: 7 walks (v4.0).** GSUB is dropped after 7 extra full aliased walks, at 14.29% of the binding limit (the byte budget, 64 × GSUB size), in all 3 styles (`tests/reports/sanitizer_budget*.json`). That is under the 25% threshold but below the 8 walks v3.4 kept. The new `×` register's MUL_ACC Type 8 lookups cost about 804 KB of walk work per walk against 74 KB for v3.4's MUL_CSA (ESTIMATE).
- **Scripts and `ss02` (v4.0).** A line with Greek, Cyrillic, Devanagari or other script digits touches the glyph-ID blocks 2 to 7 that the serial division keeps clear, so it loses the pass skipping on that line (slower, not wrong). With U+061C or an Arabic-Indic digit in the line, `ss02` is not applied to a division (v3.4 does the same; the number stays correct; RT12).
- **Not tested:** DirectWrite (Windows apps, Office) and Android text stacks. The Type 8 lookups rely on `IgnoreLigatures IgnoreMarks` with a longest backtrack of 175 glyphs and a longest context of 176 (`build/*.stats.json`), and the chain passes on `IgnoreLigatures` with reads up to 175 glyphs away; none is checked there
  yet (D43, D53). The Windows kit (`tests/windows/`) lists `12×34=`, `512*512=`, 20 × 20 digits and decimal and chain lines. Also not tested: live screen readers and Chrome Translate. Google Docs cannot load the font.

## Abort safety (D33, D37, D47, D51): both fonts are **fail-closed**

HarfBuzz has an operation budget (`max_ops`). When a long line exhausts it, HarfBuzz stops
running lookups. Which ones stop depends on the version, and D51 (RT4 B-F1) found that this had changed:

| HarfBuzz | after a budget abort |
|---|---|
| 2.6.4 to 11.x | a nested call over the budget is refused silently; REVEAL still finishes (D38, D51) |
| 12 to 15.1 | forward lookups stop, Type 8 lookups still run; REVEAL still finishes |
| **15.2 and newer** | **every lookup stops, Type 8 included**, so an abort can land inside SEAL or REVEAL |

GlyphCalc is built so that none of these can show a wrong number:

- every computed glyph stays an invisible zero-width state until the very end;
- **SEAL** (the last forward lookup) turns the `=` of every finished expression into `eqDone`,
  seals the hidden result glyphs and makes only the last one visible;
- **REVEAL** (Type 8) uncovers the sealed glyphs right to left from that visible end. SEAL can only
  have started if every earlier pass finished;
- on 15.2 and newer, sealed digits that were not revealed draw as **pending blocks (▮)**: 30 glyphs, the sealed digits `hs0` to `hs9`, `hsMinus`, `hsRem`, `hsErr` (D51, 13 glyphs), `hsPoint` (D53) and, for the division fraction, `hsBar1` to `hsBar8` and `hsDivPt1` to `hsDivPt8` (D55), each an underlined block crossed by a white X (D54), so it cannot pass for a digit beside a point, at digit width. A REVEAL rule also re-hides the sealed glyphs of an expression whose SEAL was cut, on engines that keep running Type 8.
  An atomic reveal is impossible on 15.2: every visibility change is its own substitution and an abort can land between any two, so every intermediate state is made non-numeric.

So an expression shows its correct result, nothing, or blocks followed by the true last digits of its result. CoreText's growth cap (128× the input length) has the same effect, and the worst growth (21.25× since v3.0; 48.25× in v2.1) is below it.

**`=?` (v3.0, D57 draft, `research/v3-qmark-v2.md`).** CONFIRM's `=` states for a recognised expression (`eqC`, `eqX`,
`eqD0` to `eqD9`) and the sealed `eqDone` draw `=?` in the `=`'s own cell: a condensed `=` and a full-height `?` side
by side (drawing `stacked:D`, advance unchanged, so nothing moves when the result appears). REVEAL_EQ (Type 8,
`IgnoreLigatures`, right after REVEAL) turns a sealed `=` into the plain `eqShown` only when the glyph after it is a
visible result glyph. So a plain `=` stands only next to the full, correct result, and an expression that gets no
result (an operand over its limit, an abort after CONFIRM, CoreText's cap) shows `=?`; the exceptions are the bare-`=` gaps listed under "Known limits". The display text of every `=`
state stays `=` (post names `uni003D.*`). Measured on v3.0 (all 24 engine sweeps and both uharfbuzz sweeps): 0 plain
`=` next to anything but the full correct result, 0 `=?` on a non-expression; cuts in the tiered passes (FETCH_1 to
FETCH_4, EXPAND, UNHIDE, FETCH_1L to FETCH_4L) and NORMALIZE all leave `=?`, and the bare-`=` gap is only for cuts
in GLUE, TAG and CONFIRM. `src/build_font.py --qmark off --variant-name NAME --output-dir DIR` builds the v2.1 `=`;
`--qmark wide|stacked|stacked:A|stacked:B|stacked:C` the other drawings of the design pass.

**Proof by forced abort.**

1. `tests/test_abort_safety.py` (uharfbuzz, HarfBuzz 15.0 only): the test font carries 13 switchable "burner" lookup groups in front of the program (1, 2, 4, … 4096 aliased passes, under the feature
   tags `cv01` to `cv13`), plus 10 "fine" groups (`cv14` to `cv23`) that place aborts inside cheap lookups. For the corpus (all four operators, maximum lengths, several expressions per line, 160-digit `+` / `−` lines, `1+2+3+4=` and a 160-digit signed decimal four-operand chain, a 20 × 20 `×` line), truncated copies of the font find the burner count at which the abort first lands in each lookup, and up to 32 budgets per lookup are shaped. Every long line must hit each ops-charging lookup of its operators.
2. `tests/test_abort_engines.py` (D51): the same idea on the **real engines**, HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0, built with a budget-override probe (`tests/hb_versions/build_abort_probes.sh`). It aborts at every op inside SEAL and REVEAL and at 24 samples inside every other op-charging lookup, decodes each output twice (display map and outlines) and requires the two to agree. It fails on any WRONG, on any block before 15.2, and on any lookup it did not hit. The negative control, the pre-D50 font in `tests/fixtures/d50-control/`, must show WRONG on 15.2.
   Correctness tests on one engine version do not cover another version's abort semantics, so this sweep must run per engine version.

Each expression on a line is classified on its own. **Partial** means a line of several expressions where every expression shows either exactly its result or none, with at least one of each. **Wrong** means some expression shows digits that are not its result. **Pending** (counted as no result) means blocks are shown.

| sweep (current corpus; `tests/reports/`) | aborted shapings | correct | no result | partial | pending | **wrong** |
|---|---|---|---|---|---|---|
| uharfbuzz 15.0, Regular (`abort-safety-Regular.json`) | 5,191 | 158 | 5,004 | 29 | 0 | **0** |
| uharfbuzz 15.0, Strict | 5,159 | 143 | 4,987 | 29 | 0 | **0** |
| negative control: pre-rework v1 font (`tests/fixtures/v1-control/`) | 26,444 | | | | 0 | **1,096** (unsafe) |
| real HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, Regular / Strict (`abort-engines.json`; same result on each) | 5,113 / 5,364 | 120 / 73 | 4,710 / 5,008 | 283 / 283 | 0 | **0** |
| real HarfBuzz 14.2.1, Regular / Strict | 24,917 / 26,250 | 3,164 / 3,432 | 19,264 / 20,329 | 2,489 / 2,489 | 0 | **0** |
| real HarfBuzz 15.2.0, Regular / Strict | 30,116 / 31,405 | 1,205 / 903 | 18,009 / 18,524 | 0 / 0 | 10,902 / 11,978 | **0** |
| `ss02` sweeps, 2.6.4 to 11.0.0, Regular / Strict | 1,530 / 1,542 | 0 / 0 | 1,500 / 1,512 | 30 / 30 | 0 | **0** |
| `ss02`, 14.2.1 | 4,372 / 4,414 | 340 / 340 | 3,626 / 3,668 | 406 / 406 | 0 | **0** |
| `ss02`, 15.2.0 | 5,001 / 5,052 | 78 / 78 | 3,461 / 3,512 | 0 / 0 | 1,462 / 1,462 | **0** |
| negative control: pre-D50 font on 15.2.0 (`abort-engines-control.json`) | | | | | | **5,948** |

(Blocks occur on 15.2.0 only. Older figures in D47 and D51 are from smaller corpora: 2,412 and 2,386 aborted shapings before the syntax work; on 15.2.0 5,094 wrong for the control.)

Examples the v1 control showed: `1-99999999999999999999=0`, `17/5=0000000000003r2`. The pre-D50 font showed `129+871=000`, `3-5=2` and `512*512=62144` on 15.2.

## How it works (short)

For `+` and `−` the font uses result **rods** (D36, research/05 section 4.1; decimals and chains in D52 and D53). After the `=` it
inserts a sign slot, a `stop` glyph (the top rod) and a frame of **169 rods** (v2; since v3.0 the frame comes in two tiers, see "Tiered rods" below): R = W + F + 1, with W = 160 integer digits and F = 8 fraction digits (R is the same 169 as before; W shrank from 169 to 160 to make room for the fraction). Each operand's fraction is padded to F digits so the points line up. FETCH_1 to FETCH_4 are Type 8 lookups with `IgnoreLigatures`: FETCH_t reads operand t's digit into every rod from a fixed distance (R + t + 2) and adds it to the rod's signed column sum. An operand that has been read becomes a GDEF ligature, so the next pass skips it and the distances stay fixed whatever the lengths. NORMALIZE turns the signed sums into a digit and a carry (truncated division); LOCAL, RIPPLE, ZEROS, SEAL and REVEAL then run as before.

**Tiered rods (v3.0, D56 draft, `research/v3-tiers-v2.md`).** PAD gives every `+` / `−` expression only a short tier of
R1 = W1 + F + 1 = 29 rods (W1 = 20 integer digits), so a short sum carries 29 rods instead of 169 (`1+1=` grows 13.25x
instead of 48.25x). FETCH_1 to FETCH_4 read the short tier; operand t is hidden into its own family (`hd{t}*`, `hpt{t}`,
`hpad{t}`). When the short top rod reads a digit (an integer part longer than 20 digits), FETCH writes `ovf1`; EXPAND
(Type 2) turns it into the long top rod and 140 more rods, UNHIDE (Type 1) makes the operands readable again, and
FETCH_1L to FETCH_4L read the long columns 30..170. W = 160 is unchanged. `src/build_font.py --tier1-digits 0
--variant-name NAME --output-dir DIR` builds v2's single frame (its GSUB, GDEF, cmap, glyf and hmtx are byte-identical to
v2.1's). A `÷` with a one-digit B still uses the padded fixed frame of
`research/06-arithmetic-designs.md` (D19), with A padded to 20 digits.

**Division by three digits (v3.1, D62).** The grid of the next paragraph runs with K = 3: each phase block has 5K + 15 glyphs and the trial rows are K + 2 = 5 cells wide. Two trims keep the growth under 64×: a grid division does not pad A to 20 digits (a nested lookup, KDIV_UNPAD_A), and no phase carries a dividend glyph (row 1's first cell carries the digit). GSUB compaction (merged Type 8 subtables, class-based Type 6 contexts) takes the subtables from 2,157 to 1,990 so that 8 sanitizer walks still fit. It changes no shaping (MEASURED: 911,565 shapings, 0 differences). Glyph names: every non-cmap glyph is `uXXXX.<n>` (rods, grid and results `u0020.<n>`), all unique, with a glyph-ID map written beside the build for the tests. Shared names (`uni0020` repeated, about -4 KB) were rejected: PostScript output drew wrong results and Apple FontValidator rejected the font (RT8-N).

**Division by two digits (v3.0, D58 draft, `research/v3-div-v2.md`; K = 2 in v3.0, K = 3 since v3.1; v3.x's grid, replaced in v4.0 by the serial register above).** A `÷` whose B has two typed digits runs a
non-restoring long division on a grid of Type 8 passes. TAG writes the grid's own `=` (`kdEqT`, then `kdEq` after
CONFIRM, drawn `=?` like every recognised `=`). PAD lays out one phase block per digit of A plus 8 fraction phases,
each with the trial rows 8B, ±4B, ±2B, ±B and a correction row over K + 2 = 4 ten's-complement cells. A row is
computed least significant cell first, so the sign of a trial (its top cell) is written last and the next row,
to its left, can read it: KDIV_CASCADE runs the whole division in one Type 8 pass. QREAD reads the quotient
digits. EQ0 to EQ8, DECIDE and STATUS compare the remainders of the fraction phases to find where the expansion
ends or repeats. FREAD then writes the exact fraction (repetend barred), or the 8 digits and the cut marker `…`.
FREAD writes the marker first, so a cut decimal can never show without it. The final-row cells are GDEF marks,
and each comparison pass sees them through its own mark filtering set (`UseMarkFilteringSet`), so every read is
at a fixed distance (59 glyphs at most). `ss02` (KDIV_FORM, after CONFIRM) lays out `q r rem` instead.
`src/build_font.py --div-digits 0 --variant-name NAME --output-dir DIR` builds the fonts without the grid.

Through v3.4 `×` built a soroban grid after the `=` (D43, `research/v2-multiply.md`): one row of 21 cells per digit
of B, each cell holding its B digit and reading one digit of A and the cells of the row before it from fixed
distances. Since v3.4 four MUL_* lookups do it (`research/mul-ripple.md`): MUL_CSA adds each cell up from the digit
of the row below and the carry of its right neighbour in the same row (every cell sum at most 99, so every row is
resolved in that one pass), and MUL_READ lets each of 40 result rods read its column. v3.3's carry-save grid, with
MUL_CARRY rippling the top row, is `build_font.py --mul-grid csa --variant-name NAME --output-dir DIR`. They are all Type 8 and make no nested calls, so
HarfBuzz 2.6.4 to 11.x charge the grid nothing. The B row heads are GDEF ligatures, and the blank
upper cells and the body cells after MUL_CSA are GDEF marks, which is what keeps every read at a fixed distance.

**v4.0 `×` register (D67, `research/v4-mul-register.md`).** The shipped `×` is a running-total register instead
of the grid. PAD writes one row of 2N+1 cells after the `=`; MUL_LOAD_A loads A into it and then, for each place p of B,
MUL_SHIFT_p moves A one cell up (and retires the bottom cell as a final digit), MUL_XB_p hands b_p to the window and
MUL_ACC_p adds r + a·b_p + carry in one right-to-left pass; MUL_REG_READ turns the finished row into the result rods and
marks the `=` done only when every cell is final. 62 top-level lookups and 274 subtables (the grid's lookups 11 to 15
below are the `--mul-grid ripple` build's). The same visible output as v3.4 on every line checked.
A 20 × 20 product shapes about 4.5 times faster (1,153.5 → 257.5 µs in the final bench, MEASURED). A product is final only when every cell is final, so an unfinished register never seals (D33); the sum of every cell stays at most 99 (PROVED, the carry lemma of D65). The shared v4 glyph-ID layout (`src/glyph_blocks.py`,
research/v4-glyph-blocks.md) gives the register's glyphs digest residues of their own, so HarfBuzz skips every register lookup
on other lines, and prose walks exactly v3.4's lookups: calculator lines time within −7% to +3% of v3.4, prose within
+0.15 to +1 µs, the skip checks of the extra top-level lookups (MEASURED on the branch build).
test_coverage models the register in `tests/coverage_mul_register.py`.

**Serial long division (v4.0, D68, `research/v4-div-serial.md`).** A `÷` whose B has 2 to 20 typed digits runs on one long-division register of |B| + 1 cells, walked through 28 places (20 integer, 8 fraction), instead of the grid described below (`build_font.py --div-path grid` rebuilds the grid division). 280 serial passes advance a completion token that sits right after `=` and is removed only by the last one, so SEAL is blocked until the walk is complete (fail-closed). Skipping any one of the 280 passes shows no result (MEASURED, model of a refused lookup). The display is under "What it computes"; `ss02` shows `q r rem`.

**Shared glyph-ID layout (v4.0, `src/glyph_blocks.py`, `research/v4-glyph-blocks.md`).** HarfBuzz skips a lookup when the digest of its coverage misses the digest of the glyphs in the buffer, and one part of the digest keys on the glyph ID's 64-ID block number modulo 64. The builder gives each lane (front end, register, division) block residues of its own, with empty zero-width filler glyphs between, so no register lookup walks a line that has no `×`, and prose walks exactly v3.4's lookups (`tests/test_glyph_blocks.py`, 20 / 20). `build_font.py --glyph-layout natural` builds the inventory's own order instead.

The table below is v3.4's lookup order; v4.0 has 373 top-level lookups (428 in all, `build/*.stats.json`): the `×` rows 11 to 15 are replaced by the register's 62 top-level lookups, the grid division rows by the serial passes, and the `+` and `−` lookups are untouched. Through v3.4 there were 54 top-level lookups (163 in all since v3.0, with the nested ones), all wrapped in Type 7 (Extension) (`build/*.stats.json`: `lookup_count_top_level` 54, `lookup_count_total` 163; v2.1 had 28 and 137; v3.4 has 54 and 165, since MUL_CARRY is gone, where v3.3 had 55 and 166). Forty-eight are
registered under `rlig` for `DFLT` and `latn` (D25: no `calt`/`rclt`, so turning those off does nothing, and
`rlig` cannot be turned off by `font-variant-ligatures`). The other six are display-only, each under its own feature (D39, D49, D55, D58): BEADS under `ss01`, KDIV_FORM, REMFORM_JOIN and REMFORM_SPLIT under `ss02`, CAPS_LOWER under `smcp` and `pcap`, CAPS_UPPER under `c2sc` and `c2pc`. Display lookups come from the `constants.DISPLAY_FEATURES` allow-list and are disjoint from `rlig`; `test_invariants` and `test_harfbuzz` assert it. The table lists the `rlig` lookups in the order of `constants.TOP_LEVEL_LOOKUPS`; rules are Regular's `rule_counts_top_level`.

| # | lookup | type | rules | job |
|---|---|---|---|---|
| 0 | GLUE | 6 | 1 | no-op match on every adjacent pair of expression glyphs (unsafe-to-break, live typing) |
| 1 | TAG | 8 (right to left) | 88 | find `A op B =` and chains; tag operands t = 1..4 from the right; guard `=` followed by a visible glyph, a sign, a point, `=`, or spaces and a digit that does not start a valid expression; carry the space-run mark leftwards (D40) |
| 2 | CONFIRM | 6 | 100 (Regular), 103 (Strict) | check the left boundary (loose or strict) and the glyphs before A; revert malformed chains and numbers; record the operator; row kinds for `×` (D43); carry the space-run mark rightwards |
| 2a | KDIV_FORM | 1 | 1 | `ss02` only: the grid's `=` takes the `q r rem` layout (D58 draft) |
| 3 | PAD_OPERANDS | 6 | 36 | `+`, `−`: pad every operand's fraction to F = 8 glyphs |
| 4 | PAD | 2 | 279 | `×`, `÷`: pad A to 20 digits; `÷`: result slots (two-digit B: the phase blocks, quotient, fraction and marker rods); `×`: grid cells, `eqX`, `topX`, 40 `rodX`. `+`, `−`: sign slot, `stop` and the 169-rod frame |
| 5 | COPY_A | 6 | 10 | `÷`: every slot reads its digit of A from a fixed distance back |
| 6-9 | FETCH_1 to FETCH_4 | 8, IgnoreLigatures | 29 each | `+`, `−`: rod k adds operand t's digit into its signed column sum at distance R + t + 2; the operand read becomes a GDEF ligature |
| 9a-9f | EXPAND, UNHIDE, FETCH_1L to FETCH_4L | 2, 1, 8 IgnoreLigatures | see `build/*.stats.json` | v3.0 tiers: `ovf1` → long top rod + 140 rods; operands readable again; the long columns read as FETCH_t does (D56 draft) |
| 10 | NORMALIZE | 8 | 31 | `+`, `−`: column sums to a signed digit and a carry |
| 11 | MUL_FILL_A0 | 8, IgnoreLigatures IgnoreMarks | 10 | `×`: row 0 reads each digit of A at a fixed view distance |
| 12 | MUL_FILL_A | 8 | 10 | `×`: every other row copies A from the row to its right |
| 13 | MUL_CSA | 8 | 110 | `×`: row-ripple cell sums since v3.4 (`research/mul-ripple.md`): digit of the row below + a·b + carry of the right neighbour, each at most 99; the carry is the first glyph tested |
| 14 | MUL_CARRY | 8 | 21 | `×`: v3.3 and `--mul-grid csa` builds only (ripple the carries along the top row); the shipped fonts have none since v3.4 |
| 15 | MUL_READ | 8, IgnoreLigatures IgnoreMarks | 13 | `×`: rod c reads column c at distance 2N+2; the top rod reads a cell only on overflow |
| 15a-15s | KDIV_COPY, KDIV_EXPAND, KDIV_FILL_B, KDIV_CASCADE, KDIV_QREAD, KDIV_RREAD, KDIV_EQ0 to KDIV_EQ8, KDIV_DECIDE, KDIV_STATUS, KDIV_FREAD | 8 (EXPAND 2); FILL_B IgnoreMarks; QREAD to FREAD IgnoreLigatures + a mark filtering set | 220, 20, 21, 409, 220, 20, 6 + 8 × 23, 11, 14, 171 | v3.0 `÷` by two digits (D58 draft): copy A, expand the phase blocks, fill the B rows, run the long division, read the quotient and the remainder, compare the fraction remainders, decide exact / repeating / cut, write the fraction or the cut marker |
| 16 | LOCAL | 6 | 60 | `+`, `−`: sign of the result and the overflow flag `ovfC` (D53); `÷`: remainder transducer |
| 17 | RIPPLE | 8 | 14 | carry (`+`) and borrow (`−`) in one right-to-left pass; blanks rods above both operands directly (D38) |
| 18 | REMAINDER | 6 | 2 | `÷`: append the point and the exact fraction, repetend barred (D55); REM_INSERT (Type 2) writes the whole fraction in one substitution |
| 19 | ZEROS | 6 | 21 | blank leading zeros (and a point with no fraction); put `-` on the blank rod before a negative result's first digit; normalise to hidden final digits; an overflowed result becomes `dead` |
| 19a | REMFORM_JOIN, REMFORM_SPLIT | 4, 2 | 1 each | `ss02` only: hidden fraction → `r` + remainder, before SEAL (D55; on hidden glyphs because of D55a) |
| 20 | SEAL | 6, IgnoreLigatures | 3 | `=` of every finished expression becomes `eqDone`; seal the result and make its last glyph visible (last forward pass) |
| 21 | REVEAL | 8 | 2 | sealed glyphs left of a visible one become visible, right to left (D33); since D51 also re-hides the sealed glyphs of an expression whose SEAL was cut |
| 21a | REVEAL_EQ | 8, IgnoreLigatures | 1 | v3.0 `=?` (D57 draft): a sealed `=` (`eqDone`, drawn `=?`) next to a visible result glyph becomes the plain `eqShown` |
| 22 | CLOSURE | 3 | 1 | `zero` → alternates [`zero`, every other glyph]; `rlig` picks alternate 0, a no-op. It exists for subsetters: hb-subset's GSUB closure is depth-limited and otherwise drops deep pipeline glyphs, silently losing long results |
| | BEADS, CAPS_LOWER, CAPS_UPPER | 1 | 1 each | display only (REMFORM_JOIN and REMFORM_SPLIT above run before SEAL): `ss01` beads; `smcp`/`pcap` a-z to A-Z; `c2sc`/`c2pc` A-Z identity |

Nesting depth is 1 (far below HarfBuzz's limit of 64). Glyph IDs are ordered so that each
wildcard class is a few ID ranges, which keeps the sanitizer cost low (each chain wildcard WILD_t takes 2 ranges; WILD_READ takes 3, amended in D45). The GDEF ligature class holds
the chain operands already read (`dH*`, `ptH`, `padH`), the row heads of `×` and the blank `bq`; the GDEF mark class holds the
blank upper cells and the carry-save body cells of the `×` grid (D43, D53). Since v3.0 the division grid adds its row
heads and B digits to the ligature class and its null slots, final-row cells and comparison states to the mark class;
its read and comparison passes use mark filtering sets (D58 draft).

Post names (D49): every glyph the cmap does not reach is exported as `uniXXXX.<internal name>`. States of a typed character use that character's code point; rods, padding, grid cells and results use U+0020. A drawn result therefore never enters the text layer of a Quartz-made PDF. Shaping never reads glyph names.

Size experiments (research/v3-size.md; never the default build): `build_font.py --output-dir DIR --post-format shared` writes the post names without the `.<internal name>` suffix (WOFF2 -3.7 to -4.2 KB, PDF text unchanged) and `--post-format 3` writes none (PDF text from Quartz breaks). Both write `<font>.glyphids.json` beside the font; the test harness reads it (`constants.load_glyph_id_names`) and decodes by glyph ID.

Division order (v3.2, D63, `research/grid-b.md`): the division lookups try KDIV_CASCADE's carries and digits, and each KDIV_FREAD fraction rod's hidden rule, in order of measured frequency (`build_font.py --grid-order frequency`, now the default). Every output, op count and the subtable count are as in v3.1. The divisor-sized grid was not built (`research/grid-a.md`: 2,422 subtables, over 2,048).

## Size

| font | glyphs | lookups (top-level) | subtables | rules | GSUB | TTF | WOFF2 |
|---|---|---|---|---|---|---|---|
| Regular, v4.0 | 9,552 (170 fillers) | 428 (373 top-level) | 1,385 | 70,816 (`rule_count_total`) | 376,956 B | 674,720 B | 66,424 B |
| Regular, v3.4 | 3,970 | 165 (54 top-level) | 2,001 | 3,618 | 326,302 B | 497,596 B | 60,192 B |
| Regular, v3.3 | 4,170 | 166 (55 top-level) | 2,013 | 3,630 | 325,588 B | 501,480 B | 60,768 B |
| Regular, v3.2 | 4,126 | 164 (54) | 1,990 | 3,582 | 317,464 B | 491,696 B | 59,832 B |
| Strict, v4.0 | 9,552 (170 fillers) | 428 (373 top-level) | 1,386 | 70,819 (`rule_count_total`) | 380,288 B | 678,088 B | 66,932 B |
| Strict, v3.4 | 3,970 | 165 (54 top-level) | 2,002 | 3,621 | 329,308 B | 500,636 B | 60,104 B |
| Strict, v3.3 | 4,170 | 166 (55 top-level) | 2,014 | 3,633 | 328,594 B | 504,524 B | 60,900 B |
| Strict, v3.2 | 4,126 | 164 (54) | 1,991 | 3,585 | 320,470 B | 494,740 B | 60,100 B |
| LCD, v4.0 | 9,552 (33 COLR) | 428 (373 top-level) | 1,385 | 70,816 (`rule_count_total`) | 376,956 B | 675,288 B | 66,576 B |
| LCD, v3.4 | 3,970 (33 COLR) | 165 (54 top-level) | 2,001 | 3,618 | 326,302 B | 498,164 B | 60,228 B |
| LCD, v3.3 | 4,170 (33 COLR) | 166 (55 top-level) | 2,013 | 3,630 | 325,588 B | 502,048 B | 60,820 B |
| LCD, v3.2 | 4,126 (33 COLR) | 164 (54) | 1,990 | 3,582 | 317,464 B | 492,264 B | 59,772 B |

(`build/*.stats.json`; v4.0 rows: the shipped Version 4.000 fonts, `SOURCE_DATE_EPOCH=1798000000`; 663 and 662 subtables below the 2,048 budget, 7 sanitizer walks (see Known limits); the rule count is the stats file's `rule_count_total` and is not the figure counted in the older rows. v3.4 rows: growth against v3.3 WOFF2 -576 B Regular, -796 B Strict, -592 B LCD (MEASURED against the v3.3 tag's 60,768 / 60,900 / 60,820 B), GSUB +714 B, MUL_CSA 110 subtables (101 at v3.3) and MUL_CARRY's 21 gone, 47 (Strict 46) below the 2,048 budget; MUL_CARRY's 200 `xc` glyphs are built only for `--mul-grid csa`. v3.3 rows are the combined build (growth against v3.2: WOFF2 +936 B Regular, +800 B Strict, +1,048 B LCD (MEASURED against the v3.2 tag's 59,832 / 60,100 / 59,772 B)); the pre-pass alone was +22 subtables and WOFF2 +508 B Regular, the dummy column alone +44 glyphs and about +0.6 KB (MEASURED alone). v3.2 figures: WOFF2 +112 B Regular, +192 Strict, +64 LCD against v3.1, only Brotli compressing the reordered tables; the other columns are v3.1's and unchanged. v3.1 figures below: WOFF2 Regular 59,720, Strict 59,908, LCD 59,708 B. v3.0 was 4,005 glyphs, 163 (54) lookups, 2,042 subtables, GSUB 303,168 B, TTF 492,356 B and WOFF2 58,592 B for Regular. v3.1 adds the K = 3 grid with its trims and compaction (about +2.6 KB of WOFF2, MEASURED on the candidate) and the unique short names (about -1.6 KB). v3.1 is slightly larger than v3.0 (WOFF2 Regular +1,128 B, Strict +996, LCD +820). The notes below on v3.0's sizes stay as history.) The v3.0 release sizes are a little larger than the release candidate's (Regular WOFF2 58,228 B) because of the name strings (copyright, license); the shaping tables are byte-identical. The stats file gives longest backtrack 175 and longest context 176, measured on the compiled rules since v3.0 (before, a formula in `build_font.py` gave 174 and 175). The RT7 fix (one glyph for 100 hidden default-ignorables) costs +1 glyph, 0 lookups, 0 subtables, 0 rules, GSUB +2 B and TTF +1,252 B (Strict +1,256 B; the cmap's format 12 needs one group per TAG character); WOFF2 +128 B (Strict +252 B, LCD +472 B). v3.0 before the RT7 fix (tiered rods, keycap fix, `=?`, two-digit division) against v2.1: +838 glyphs, +26 lookups, GSUB +132,318 B, WOFF2 +21,860 B. The division grid alone (against `--div-digits 0`, the same tiered engine with `=?`): +595 glyphs, +19 lookups, subtables 744 → 2,042, GSUB +113,894 B, WOFF2 +18,764 B. `=?` alone (against `--qmark off`, the same tiered engine): +2 glyphs, +1 lookup, +1 rule, GSUB +44 B, TTF +284 B (WOFF2 +424 B in the release build; WOFF2 sizes of the two builds differ by a few hundred bytes with the timestamp, so read that figure loosely). History of Regular: v1 2,074 glyphs and 19.2 KB WOFF2; D43 (grid) 2,239 glyphs, 20.8 KB; D49 (post names, vhea/vmtx) TTF 208,896 B, WOFF2 22.0 KB; D50 (+162 glyphs) 25.4 KB; D51 +1 glyph, +50 B GSUB; D52/D53 (chain passes) 30.3 KB; D54 (+297 glyphs, mostly outlines) 35.4 KB; D55 (+57 glyphs: barred digits, fraction state, 16 pending blocks; +2 lookups) 36.2 KB. Release fonts for v2.1 are Version 2.100; the v3.0 release-candidate fonts are Version 3.000. The release fonts (Version 2.000) are built with `SOURCE_DATE_EPOCH=1798000000` and are byte-identical across builds; a build without it varies by about 150 B in WOFF2.

## Speed

v4.0 against v3.4 (MEASURED, quiet machine, uharfbuzz, no features unless stated, interleaved, 101 runs × 5 random lines per case, median µs; the line names give digit counts, not digits; v4.0 Strict is within 1 to 2% of Regular). v3.4 shows no result for divisors of 4 or more digits, by design.

| case | v3.4 µs | v4.0 µs | v3.4 / v4.0 |
|---|---:|---:|---:|
| × 4×4 | 186.5 | 63.2 | 2.95 |
| × 9×9 | 402.2 | 107.9 | 3.73 |
| × 20×20 | 1,153.5 | 257.5 | 4.48 |
| × 1×20 | 319.5 | 99.7 | 3.20 |
| × 20×1 | 181.6 | 78.1 | 2.33 |
| × `123456789×987654321` | 407.0 | 111.5 | 3.65 |
| × `125125*12512521` | 262.0 | 80.0 | 3.28 |
| `3+3` | 67.5 | 69.0 | 0.98 |
| `3-3` | 59.9 | 61.4 | 0.98 |
| `20+20` | 220.9 | 223.0 | 0.99 |
| `20-20` | 181.5 | 183.0 | 0.99 |
| ÷ 20 / 1 digits | 53.3 | 53.7 | 0.99 |
| ÷ 20 / 3 | 1,284.8 | 408.1 | 3.15 |
| ÷ 3 / 2 | 459.5 | 325.0 | 1.41 |
| ÷ 10 / 5 | no result | 339.0 | n/a |
| ÷ 20 / 4 | no result | 322.5 | n/a |
| ÷ 20 / 10 | no result | 476.8 | n/a |
| ÷ 20 / 20 | no result | 670.3 | n/a |

Long divisions, v4.0 plain / v4.0 `ss02` (`q r rem`), µs: 10 / 5 digits 355.9 / 327.0; 20 / 4 346.9 / 322.8; 20 / 10 492.8 / 441.8; 20 / 20 692.2 / 607.7 (second run). Other lines against v3.4 on the merged build (`time_ops`, MEASURED): `1000/37=` −26% to −27%, `1000/123=` −23% to −24%, `7*5=` −60%, `17/5=` 0%; `129+871=` +2% to +3% (+1 to 2 µs), `1.5+2=` +3%, `2+3+4=` +3% to +4%, 20-digit `−` +2%; prose: `hello world` +40% (+0.65 µs absolute), `a×400` +8% (+2.2 µs), `fox×10` +2%. Most of the prose cost is the lookup count (373 top-level lookups against 48 in v3.4).

Op share per engine (MEASURED, RT12 addendum, Regular, worst line; share = ops ÷ max(factor × input code points, minimum)):

| engine | worst line | worst share | `×` | `÷` plain / `ss02` | `+` and `−` |
|---|---|---:|---:|---|---:|
| 2.6.4 | `8/0000000000009=` (1,018 of 1,024 ops) | 99.41% | 38.02% | 99.41% / 68.75% | 7.77% |
| 3.4.0, 8.0.0, 11.0.0 | `8/0000000000009=` | 6.21% | 2.38% | 6.21% / 4.30% | 0.49% |
| 14.2.1 | `8/0000000000000000009=` (6,439 ops) | 9.83% | 3.90% | 9.83% / 8.73% | 4.84% |
| 15.2.0 | `1000/37=` | 0.90% | 0.43% | 0.94% / 0.67% | 0.47% |

Strict worst: 2.6.4 94.14%, 3.4.0 to 11.0.0 5.88%, 14.2.1 9.43%, 15.2.0 0.80%. The 2.6.4 engine counts ops differently, so compare percentages with v3.4 on the same engine only.

v3.4 figures follow as history.

Multiplication (v3.4, MEASURED against the v3.3 tag, uharfbuzz, median, interleaved): `7×5=` 290 → 119 µs (−59%), `7391×5026=` 433 → 190 µs (−56%), `739184620×502648193=` 1,004 → 388 µs (−61%), `73918462057391846205×5=` 348 → 187 µs (−46%), `5×73918462057391846205=` 485 → 309 µs (−36%), `125125*12512521=` 616 → 259 µs (−58%); `129+871=` (67 → 66 µs) and `1000/37=` (443 → 447 µs) did not move (MEASURED, uharfbuzz, Regular, median of 301 interleaved runs against the v3.3 tag). 20 × 20: 3,804 → 1,210 µs (−68%, 3.1 times faster); `512*512=`: 341 → 154 µs (−55%). At v3.3 MUL_CSA took 3,308 µs of a 3,813 µs 20 × 20 product (MEASURED). Worst op share of `×`: 2.6.4 8.50% (8.50% at v3.3), 14.2.1 36.62% on `999×99999999999=` (36.97% at v3.3), `×` lines (MEASURED by the mul checker and by RT11's digit hill climb). Division (v3.3, MEASURED alone against v3.2, uharfbuzz, median, interleaved): the null-slot pre-pass, `1000/37=` 518 → 490 µs (KDIV_COPY 35 to 37 µs becomes KDIV_NULLS about 6 µs plus KDIV_COPY about 1 µs; 20-digit dividends unchanged); the K = 2 dummy column, `1000/37=` 482 → 459 µs. Combined: `1000/37=` 496 → 443 µs (−10.6%), `1/97=` 491 → 442 µs (−10.1%), `17/50=` 348 → 306 µs (−12.0%), `1000/123=` 469 → 447 µs (−4.8%), `999/999=` 559 → 534 µs (−4.4%); `12345678901234567890/999=`, `129+871=` and `512*512=` unchanged within ±0.5% (MEASURED, uharfbuzz, median of 301 interleaved runs against the v3.2 tag). Worst op share: 2.6.4 16.6% (11.6% at v3.2), 14.2.1 29.14% (28.91% at v3.2). Division (v3.2, MEASURED, uharfbuzz 15, median, interleaved): `1000/37=` 845 → 495 µs (v3.1 → v3.2; v3.0 about 620 to 640 µs), `1/97=` 668 → 484 µs, `1000/123=` 835 → 475 µs; `129+871=` unchanged at 68 µs. The table below is older.

Median per line on HarfBuzz 15. Not re-measured for v3.0; the tiered rods' timings are in `research/v3-tiers-v2.md`. The `+` and `−` figures are D53's (measured before and after the chain passes); the working-tree report was written during a loaded run, and its `short_add` is 256 µs against D53's 238 µs for `12+30=`. The `×` and `÷` figures are from `tests/reports/harfbuzz-Regular.json`, and D53 says they are unchanged.

| line | before D52/D53 | v2 release candidate |
|---|---|---|
| `1+1=` | 51 µs | **208 µs** |
| `12+30=` | 58 µs | **238 µs** |
| 160 digits + 160 digits | 3,985 µs | **9,015 µs** |
| `×`, A and B of 1 to 20 digits (random) | 397 µs (D50) | 389 µs |
| `512*512=` | 359 µs (D43) | 351 µs |
| 20 digits × 20 digits | 4.6 ms (D43) | 4.4 ms |
| `÷`, one-digit B | 73 µs (D50) | 75 µs |

Packed `1+1=` uses 25.8% of HarfBuzz 15's op budget per expression (was 6.7%). v1 was 35 µs for a short sum. CoreText growth: 48.25× Regular, 38.8× Strict (target 64×, cap 128×).

## Test results

**v4.0 (Version 4.000).** The run behind the shipped fonts passed every step (MEASURED, `docs/releases/v4.0.md`; `tests/reports/*.json` are from that run, and the shipped fonts differ from the tested ones only in the `head` and `name` tables):

| check | result |
|---|---|
| invariants | 426 / 426 with the sanitizer at 7 walks (fast set 423 / 423) |
| HarfBuzz 15.0 (uharfbuzz), exhaustive | Regular 471,988 / 471,988, Strict 472,033 / 472,033, 0 aborts |
| CoreText | Regular 3,583 / 3,583 (worst growth 18.4×), Strict 3,583 / 3,583 (15.5×), glyph streams identical to HarfBuzz |
| HarfBuzz version matrix (2.6.4 to 15.2.0, both fonts) | 12 / 12; sanitizer budget 2.6.4 5.63%, 3.4.0 15.05%, 8.0.0 / 11.0.0 / 14.2.1 14.12%, 15.2.0 14.22% (Regular; limit 25%) |
| `×` against v3.4 (check4 `mul-equal` and `regression`) | 4,316,341 lines, 0 differ, 0 wrong |
| `÷` against v3.4 (check4 `div-equal`) and long divisors (`div-long`) | about 2.12M lines per style, 0 differ, 0 wrong; 104,132 long-divisor lines, 0 differ, 0 wrong |
| forced cuts on real HarfBuzz 2.6.4 to 15.2.0 (cut4) | Regular 277,930 and Strict 280,065 cuts, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK; pending blocks only on 15.2 |
| abort safety | uharfbuzz burners: 0 WRONG in both styles, the v1 control UNSAFE (1,096 of 26,444) as required; real engines: 1,079,166 budget-cut shapings, 0 WRONG, the pre-D50 control detected (6,198 WRONG on 15.2) |
| coverage (D44) | Regular 188,911 lines, 0 wrong, reachable 1,628,322 / 1,628,322, 803,023 proven unreachable; Strict 188,940 lines, the same reachable figures |
| red team RT12 (`research/RT12-v4.md`) | SHIP on correctness: 0 unexplained over the 4 to 20 digit divisor lines; 3,502 lines per style per engine correct on every real HarfBuzz build; 281,878 forced cuts, 0 WRONG |
| `+` and `−` proof | PROVEN for frame W 160, 192 shapes, 37,037,036,296,296,300 inputs covered, 0 broken cell partitions |
| browsers and PDF | Chrome 114 / 114, Firefox 112 / 112, WebKit 103 / 103, Safari 103 / 103 width checks (the same 9 known engine-limitation rows as v3.4); PDF text layer PASS; Chrome live typing 0 genuine failures |
| not run | Windows DirectWrite |

The sections below are the v3.0 release-candidate run, kept as history.

Figures are from `tests/reports/*.json` of the v3.0 release-candidate run (the fonts differ from the release fonts only in the `head` and `name` tables, D61) with `=?` and the two-digit division grid (`v3-rc`, `SOURCE_DATE_EPOCH=1798000000 sh tests/run_all.sh --no-safari --parallel --jobs=3`, 3 worker slots, ALL GREEN in about 28 min (1,655 s for the 22 parallel steps after the build), 0 skipped, on a shared machine; the final RC run with real Safari was also ALL GREEN, 0 SKIPPED). The build in that run reproduced the committed fonts byte for byte. The CoreText report is from a re-run of that step after it learned to measure the grid's inputs (`research/v3-div-v2.md` §11). The two caveats below are from the v2 release candidate and are kept for the record. Two caveats. The reports record fonts built in a sub-agent worktree. D53 records that sub-agent's run as ALL GREEN after the final control fix in `97d7099`; the orchestrator's full re-run on merged main was still in progress when this was written, so this section is the sub-agent run, and a new `run_all.sh` overwrites the reports.

| suite | Regular | Strict |
|---|---|---|
| Structural invariants (`test_invariants.py`: features, lookup order, tables, zero advances with the 30-glyph pending allow-list, no ligature on visible glyphs (D55a), wildcard ranges, GDEF classes, RTL script records, LCD = Regular; TTF and decoded WOFF2) | 390 / 390 checks over the three fonts (the 3 sanitizer checks are skipped here and run as the sanitizer budget steps; since v3.0 one `0q` check per font file that the font, its display map and the build agree on `=?`, and the grid's `0d` checks and mark filtering sets) | |
| HarfBuzz 15.0 (uharfbuzz), total; every shaping also asserted abort-free | **471,949 / 471,949, 0 aborts** | **471,994 / 471,994, 0 aborts** (includes the `div-decimal` suite of 20,920 per font, the `grid-merge` lines and the `ss02` remainder check of 160,560 / 160,576) |
| … `=?` check (v3.0): every line decoded with the mark against the Oracle's marked rendering | 468,919 lines, 2,024 marks = 2,024 expected, 0 next to a result, 0 mismatches | 468,964 lines, 1,834 = 1,834, 0, 0 |
| … exhaustive: every operand pair of 1 to 2 digits for all seven operator characters, every 3-digit A with a 1-digit B for `* × / ÷`, every 3-digit A with a 2-digit B for `*` | 224,700 | 224,700 |
| … exhaustive chains (`exhaustive-chain`) | 10,431 | 10,431 |
| … random 3,000 each: add, sub, mul, div, chain, chain-short, answer-guard; 10,425 length pairs; 776 edge; 77 chain-edge (Strict 62); 153 RT1, 185 RT4, 110 RT5 and 16 RT6 hand-written lines; 20,920 div-decimal lines; 3,000 sign-context lines; 9,000 `=`-space-guard fuzz lines; multi-expression, text and noise lines | all pass | all pass, plus 44 strict run-split lines |
| `rlig` off: untouched; `calt`/`rclt` off: still computes; Arabic context: result printed once; display features disjoint from `rlig` | see `harfbuzz-*.json` `feature_variants` | same |
| hb-shape CLI (HarfBuzz 14.2.1), random sample | 2,500 / 2,500 | 2,500 / 2,500 |
| CoreText (Swift `ctbatch`): oracle / glyph streams identical to HarfBuzz | 3,580 / 3,580 and 3,571 / 3,571 (v3.0 adds the `=?` lines, 646 marks = 646 expected, and the grid's lines) | 3,580 / 3,580 and 3,571 / 3,571 (246 marks = 246) |
| CoreText worst growth ratio (limit 64×, cap 128×) | **59.6× (`1/10=`, the grid)**; `1*2=` 21.25×; `1+1=` 13.25× (48.25× in v2.1); `9÷3=` 10.75× | 49.83× (`=1/97=`); `=1*2=` 17.2×; `=1+1=` 10.8× (38.8× in v2.1) |
| Independent **outline decoder** (reads only outlines, no glyph names or tables): full font | 61,219 / 61,219 | 61,256 / 61,256 |
| … pyftsubset and hb-subset copies (defaults, all code points) | 226 / 226 each | 226 / 226 each |
| Glyph distinctness (`tests/glyph_distinctness.py`, in the outline-decoder step): each letter/digit pair differs by at least one full stroke, 126 px (D50) | 273 / 273 letters (Latin, Greek, Cyrillic, Roman numerals); closest Э~3 at 132 px | same |
| Reachable coverage (`test_coverage.py` with `coverage_chain.py`, `coverage_reach.py`, `coverage_unreachable.py`; D44, D53) | 20,237 / 20,237 = 100% reachable, 6,412 proven unreachable of 26,649 defined mappings (tier-aware model, and since v3.0 a model of the division grid, `tests/coverage_div.py`); 115,023 lines, 0 wrong | 20,237 / 20,237; 115,052 lines, 0 wrong |
| Forced-abort sweep, uharfbuzz 15.0 (above) | fail-closed, 0 wrong of 16,714 aborted shapings (the corpus has the grid's lines since v3.0); `=?`: 0 MISLEADING, 0 FALSE_MARK; every cut in a grid lookup leaves `=?` | 0 wrong of 16,660; 0 / 0 |
| Abort sweep on real HarfBuzz 2.6.4 to 15.2.0 (above) | 24 sweeps in all (6 versions × 2 fonts × plain/`ss02`), 378,122 cut shapings, 0 wrong, 0 MISLEADING, 0 FALSE_MARK; a bare `=` only for cuts in GLUE, TAG and CONFIRM; blocks only on 15.2.0 | same |
| PDF text layer (`test_pdf_text.py`: Chrome CLI, WKWebView createPDF, Firefox BiDi print) | 31 / 31 on each engine (v3.0 adds the grid's lines; `--qmark-lines` ran separately for the `=?` build: 30 / 30) | 21 / 21 on each engine |

The RT7 fix (branch `rt7-fix`, one glyph for the hidden default-ignorables) was checked with single steps, not a
full `run_all.sh`: invariants 393 / 393; HarfBuzz 471,988 / 471,988 (Regular) and 472,033 / 472,033 (Strict), 0 aborts,
with the new `rt7` suite of 27 hand-written lines; CoreText 3,580 / 3,580 each; outline decoder 61,252 and 61,289,
0 failures; canary OK; forced aborts 0 WRONG; coverage 20,237 / 20,237; 8 sanitizer walks fit
(`research/RT7-fix.md`). The table above is the run before the fix.

Both negative controls must fail, so that the tests can see the bugs: the v1 control (1,096 wrong of 26,444 aborted shapings) and the pre-D50 control on 15.2.0 (6,198 wrong).

| other checks | result |
|---|---|
| HarfBuzz version matrix (`tests/test_hb_versions.py`, `hb-versions.json`): six builds 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0, both fonts, 500 cases per family | verdict PASS: 12 / 12 runs. Correctness 5,024 / 5,024 (Regular) and 5,068 / 5,068 (Strict) per version, 0 aborts. Packed lines: 172 per run, all correct on every version, 2.6.4 included (v2.1: 2 blank there, at the 2.x output cap; likely the shorter + / − frame, not separately measured; the packed lines hold no two-digit division, see the limits). Sanitizer budget on the worst formula: 10.84% (Regular), 10.83% (Strict) on 2.6.4; 5.80 to 5.81% on 3.4.0; 4.09 to 4.10% on 8.0.0 to 15.2.0 (limit 25%) |
| … Arabic-script lines (183 per run) | Regular correct on 3.4.0 to 15.2.0; on 2.6.4 the 10 backwards-typed lines compute (known limit, D41). Strict shows no result on every version, 0 wrong |
| Sanitizer headroom (D21, `tests/measure_sanitizer_budget.py`) | one walk is 2,042 (Regular) or 2,045 (Strict) subtables, 12.46% / 12.48% of the 16,384 cap (744 / 747 before the division grid); both survive 8 extra complete re-walks, the gate of `measure_sanitizer_budget.py` (22 and 21 before the grid, 25 in v2.1, 40 at D43). The margin is small: 2,048 subtables is the most that keeps 8 walks |
| Browsers, in-page width check (`tests/browser/test.html`, `browsers.json`) | v3.0 (with the `=?` and division-grid rows): Chrome 114/114; Firefox 112/112; WebKit (WKWebView) 103/103 (width rows, including two leading-space signed rows added at D54, are listed as known); real Safari not run for v3.0 (v2: 17.6, macOS 14.6.1, 89/89) |
| Chrome **live typing** via CDP (character by character, backspace, edit in the middle), both fonts (`live-typing.json`) | 0 genuine failures (v3.0 adds the `=?` and the two-digit division typing cases). The negative control with GLUE removed fails 46 (required) |
| Live typing, informational demo control (`live-typing.json`, `informational_demo_control`) | 12 of 12 cases fail, so the control detects the bug |
| Live typing in Chrome, Firefox and WebKit (RT4-C: 14 scenarios, 3 editors; harness in `research/artifacts/rt4/`, not in `run_all.sh`) | every final state equals a freshly rendered element (D48, on the pre-fix build) |

OTS (the sanitizer Chrome and Firefox run on web fonts) on all three WOFF2 and the GSUB-drop canary
(`tests/test_canary.py`) are steps of `run_all.sh`, which stops at the first failure. Their own report files are not in `tests/reports/`.

Note on the demo: its `@media (max-width: 600px)` rule happens to make Chrome restyle the
textarea on every input, which re-shapes the whole line and masks the stale-prefix bug even
without GLUE. The live-typing test therefore also types into the demo with that rule deleted,
where only GLUE keeps the results correct. Pages should not rely on such accidents.

Screenshots (checked by eye for v1 and at D43; not re-checked for the release candidate):
`tests/reports/screens/{chrome,firefox,webkit}-test.png`, `{chrome,firefox,webkit}-demo.png`,
`chrome-typing-{Regular,Strict,control}.png`, `chrome-typing-demo-{Regular,Strict}.png`,
`chrome-typing-demo-no-media-rule-{Regular,Strict,Control}.png`.

## License

GlyphCalc is licensed under the SIL Open Font License 1.1 (https://openfontlicense.org). Copyright 2026 miri-san-so. The full text is in `OFL.txt` (at the repo root and in this folder). The license and copyright are also stored in the fonts (name IDs 0, 13 and 14). The designer and vendor URLs are empty. The code, tests and documentation are under the MIT License (`LICENSE` at the repo root).

## Rebuild and test

Requirements: Python 3.12 with `fonttools`, `uharfbuzz`, `brotli`, `opentype-sanitizer`,
`Pillow` (`pip3 install --user fonttools uharfbuzz brotli opentype-sanitizer pillow`);
`hb-shape` and `hb-subset` (`brew install harfbuzz`); Xcode command-line tools (`swiftc`);
Chrome and Firefox in /Applications. For the HarfBuzz version matrix: `sh tests/hb_versions/build_harfbuzz.sh`
(about a minute, needs network and clang++ or g++) builds the six patched HarfBuzz versions into
`tests/hb_versions/build/bin/`; `sh tests/hb_versions/build_abort_probes.sh` builds the budget-override probes for the abort sweep on real engines (D51).
Without them `run_all.sh` prints a loud SKIPPED line for those steps.

Scratch files (decoded fonts, throwaway browser profiles, text batches) go to `glyphcalc-<name>-<pid>` folders under the system
temp folder, or under `GLYPHCALC_SCRATCH` if you set it (`testlib.scratch_dir`). Each run removes its own folders when it ends,
and never a folder you passed in through `GLYPHCALC_DECODER_SCRATCH_DIR`, `GLYPHCALC_TYPING_SCRATCH` or `EXPLAINER_WORK`.

```sh
python3 src/build_font.py                       # all three fonts -> fonts/, build/*.fea/.json
python3 src/build_font.py --compact-gsub v3 --variant-name V3Layout --output-dir /tmp/v3layout   # v3.4's subtable layout (2,001) instead of v4-merge80's (1,921; research/v4-merge80.md)
python3 src/build_font.py --mul-grid ripple --output-dir /tmp/ripple   # v3.4's row-ripple × grid instead of v4's register (D67, research/v4-mul-register.md): the v4-merge80 fonts byte for byte
python3 src/build_font.py --div-path grid --variant-name GridDiv --output-dir /tmp/griddiv   # v4-merge80's grid division instead of D68's serial register (research/v4-div-serial.md)
python3 src/build_font.py --boundary strict     # one font: --boundary loose|strict [--colr]
python3 src/build_font.py --glyph-layout natural --output-dir /tmp/natural   # v4 (research/v4-glyph-blocks.md): the inventory's own glyph order instead of the digest-residue layout (a test baseline; no effect on a build without v4 lanes)
python3 src/build_font.py --tier1-digits 0 --variant-name Chain --output-dir /tmp/chain   # a variant engine (v2 single frame)
python3 src/build_font.py --qmark off --variant-name Plain --output-dir /tmp/plain        # no `=?` (v2.1's '='; other drawings: --qmark wide|stacked|stacked:A..C)
python3 src/build_font.py --div-digits 0 --variant-name OneDigitDiv --output-dir /tmp/onediv  # no division grid (one-digit divisors only)
sh tests/run_all.sh --tiers-dir DIR [--parallel] ...  # every step on GlyphCalcTiers-* built into DIR (W1 from GLYPHCALC_TIER1_DIGITS)
sh tests/run_all.sh                             # build + every test below (a few minutes)
sh tests/run_all.sh --no-safari                 # skip the one Safari window
sh tests/run_all.sh --no-safari --parallel      # same checks and reports, steps run concurrently (see below)
sh tests/run_all.sh --no-safari --parallel --quick   # ITERATION ONLY, NOT A RELEASE CHECK
```

Faster runs. `--parallel` builds first, then `tests/run_parallel.py` runs the independent steps
concurrently with N worker slots in all (`--jobs=N`). The default is CPU count - 2. A step starts only if its
estimated memory peak (400 MB a slot) fits in the free RAM. The memory guard re-reads the free RAM every 2 s
while it schedules (`MemoryGuard`), so a suite started beside heavy processes runs more steps as soon as they
free memory. A step that was refused starts only when 400 MB more than it needs are free (hysteresis), and the
estimate of a step started less than 30 s ago still counts on top of the reading. The first step always starts.
`tests/test_run_parallel_memory.py` shows this with a fake memory reader. `measure_sanitizer_budget.py` alone peaks above 1.5 GB. Each step's output goes to
its own log in a temp folder, and at the end the steps are printed in the original order. The first
failing step stops the run and its full log is printed. Steps that share state run one after the other
in one lane: everything that launches Chrome, the three OTS steps, the CoreText users, and the
invariants before the version matrix. The big per-line loops are sharded over spawned worker processes,
each with its own uharfbuzz font: the suites, bead sample and ss02 remainder-form checks of
`test_harfbuzz.py`, the observation loops (with the ss02 pass) of `test_coverage.py`,
`test_outline_decoder.py` (with its ss02 lines), the sweeps (with the ss02 sweeps) and burner-font builds of
`test_abort_safety.py`, and the engines of `test_hb_versions.py`. Each of these scripts takes `--jobs N`, and `GLYPHCALC_JOBS`
sets the default. The default is 1, which is the old in-process loop. Chunks are contiguous and merged
in order, so the reports match the sequential run's, timing fields aside.
The division grid model of `test_coverage.py` (`coverage_div.model_mappings`, all 1,000 divisors) is built once per run
(cached; the witness lines and the unreachable claims share it) and, with `--jobs N`, by N workers over runs of divisors of
equal cost, merged in order. Timings: `research/v4-infra.md`.
`python3 tests/compare_reports.py DIR_A DIR_B --logs LOG_A LOG_B` checks that, ignoring timing keys and path
prefixes. With `--logs` it refuses to compare unless both runs printed ALL GREEN, because a failed run
leaves stale reports that can compare equal.
`--quick` keeps every 10th exhaustive HarfBuzz line and skips the HarfBuzz version matrix. It writes
`exhaustive_sample_every` into `harfbuzz-*.json` and prints NOT A RELEASE CHECK. Never commit its reports.
Rewriting the tests in a compiled language would not pay. A `test_harfbuzz.py` line spends about 710-760 µs in HarfBuzz's shaping (C++) and about 60 µs in the Python decoder and oracle. Python is about 8% of the time, so even free Python would be at most about 1.1x faster.

Individual steps (each writes a JSON report to `tests/reports/`):
`tests/test_invariants.py [--skip-sanitizer]` (structural invariants of every font, TTF and WOFF2: runs right after the OTS step),
`tests/test_canary.py`, `tests/test_harfbuzz.py --style Regular|Strict --exhaustive`,
`tests/test_coretext.py --style …`, `tests/test_abort_safety.py --style … [--control]`,
`tests/test_outline_decoder.py` (also runs `tests/glyph_distinctness.py`), `tests/test_coverage.py`, `tests/measure_sanitizer_budget.py`,
`tests/browser/run_browsers.py`, `tests/test_pdf_text.py` (Chrome, WebKit and Firefox print to PDF), `tests/browser/live_typing.py`,
`tests/test_hb_versions.py`, `tests/test_abort_engines.py [--control]` (abort sweep on the real HarfBuzz 2.6.4 to 15.2.0; needs the probes from `tests/hb_versions/build_abort_probes.sh`).
`src/build_font.py --max-digits N` builds other widths (N=4 was used to test boundaries densely).
`tests/test_run_parallel_memory.py` is the unit test of the memory guard. `tests/test_coverage.py` also checks that every defined mapping is observed or listed (with a reason) in `tests/coverage_unreachable.py`, and that no listed mapping is ever observed; `tests/coverage_reach.py` holds the extra inputs for the rare reachable ones, and `tests/coverage_chain.py` the column model and witness lines for the `+`/`−` chain passes (D53).

## Files

```
src/constants.py           shared names, paths, limits, character sets
src/glyph_outlines.py      7-segment digits and operators, underline bar (adapted from an early prototype)
src/segment_glyphs.py      14-segment outlines for the printable ASCII text glyphs
src/bead_glyphs.py         soroban rod outlines for ss01 (D39)
src/glyph_inventory.py     every glyph: name, what it shows, outline it reuses, advance
src/gsub_program.py        generates the GSUB program (feature-file text), loose or strict
src/mul_register.py        v4.0 `×` running-total register (D67)
src/div_serial.py          v4.0 serial long division by 2 to 20 digits (D68)
src/div_grid.py            the v3.x division grid (`--div-path grid`)
src/glyph_blocks.py        v4.0 shared glyph-ID layout (residues per lane, filler glyphs)
src/gsub_compact.py        v4.0 subtable merges (D66, `--compact-gsub`)
src/script_glyphs.py       inert glyphs for other scripts and look-alikes
src/build_font.py          builds the TTF/WOFF2 (Type 7 wrapping, optional COLR, stats)
fonts/                     GlyphCalc-{Regular,Strict,LCD}.{ttf,woff2}
demo/index.html            the demo page
tests/testlib.py           oracle (Oracle class), decoder, HarfBuzz helpers
tests/rt1_cases.py         the 151 red-team (RT1) inputs with expected lines for both fonts
tests/rt4_cases.py         the 185 RT4 misread inputs (D50), run by test_harfbuzz, test_hb_versions and test_coretext
tests/test_invariants.py   structural invariants (features, order, tables, advances, ID ranges, GDEF, RTL, LCD == Regular)
tests/test_glyph_blocks.py  v4 glyph-ID layout: residue partition, HarfBuzz digest skips on a synthetic font, same output as --glyph-layout natural, prose walks the baseline's lookups (--baseline-dir)
tests/test_abort_engines.py  per-op abort sweep on real HarfBuzz 2.6.4 to 15.2.0 (D51), with the pre-D50 control
tests/test_pdf_text.py     PDF text layer: Chrome, WebKit and Firefox print to PDF
tests/glyph_distinctness.py  every letter/digit pair differs by a full stroke (outlines only; D50)
tests/coverage_chain.py    column model and witness lines for the chain passes; coverage_reach.py extra inputs;
tests/coverage_unreachable.py  every mapping proven unreachable, with its reason (D44, D53)
tests/outline_decoder.py   independent decoder that reads glyph outlines only
tests/fixtures/v1-control  the pre-rework font, negative control for the abort test
tests/fixtures/d50-control the pre-D50 font, negative control for test_abort_engines
tests/browser/             test page, browser runner, live-typing test (CDP)
tests/test_hb_versions.py  six-version HarfBuzz matrix: sanitizer budget, correctness, packed lines, Arabic
tests/hb_versions/         build scripts, patches and abort probes for the six HarfBuzz versions
tests/windows/             notes and test page for the Windows / DirectWrite check (no results yet)
tests/reports/             JSON reports and screenshots
```
