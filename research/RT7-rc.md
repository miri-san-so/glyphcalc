# RT7: red team of the v3.0 release candidate (tiers, `=?`, keycap fix)

- **Target:** `v3-rc` at 3eff286 (branch `rt7-rc`). Committed fonts `glyphcalc/fonts/GlyphCalc-{Regular,Strict}.ttf`
  and display maps `glyphcalc/build/`. v2.1 for comparison: `git show v2.1:...` (fonts and maps, extracted to the
  scratch directory by `rt7lib.extract_v21()`).
- **Scope:** report only. No file under `glyphcalc/` was changed. Scripts and results are in
  `research/artifacts/rt7/`.
- **Engines:** uharfbuzz 0.57.0 (the single-run reference); rt4probe HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1,
  15.2.0 (`RT4_FRESH=1`, `!ops` and `~max_len`); CoreText through `ctbatch` (macOS 14.6); Playwright 1.57 Chrome,
  Firefox and WebKit on macOS.
- **Criterion (from the brief):** never a wrong-looking number; text not meant as arithmetic neither computes nor
  gets `=?`; a plain `=` only next to the full correct result, on a non-expression, or in the documented gaps.

Notation: `⟦…⟧` is a drawn result, `⍰` (or `=?`) the `?` of a marked `=`, `{n}` a repeat (`1{161}` is 161 ones),
`<U+XXXX>` a character.

## 1. Findings (most severe first)

| # | Severity | Host | Reproduction | Shows | Should show | v2.1 |
|---|---|---|---|---|---|---|
| F1 | **WRONG** | every HarfBuzz (2.6.4 to 15.2.0, uharfbuzz), so Chrome, Firefox and any HarfBuzz app; one run, no host split | invisible TAG characters (U+E0020..E007F) or Mongolian FVS1..4 inside a number or after `=`. Regular `123\u{E0020}4+1=`, `1\u{E0031}000/7=`, `1234\u180B5678+1=`. Both styles: `2+2=\u180B5`, `=2+2=\u{E0031}5` | `1234+1=⟦5⟧`, `1000/7=⟦0⟧`, `12345678+1=⟦5679⟧`; `2+2=⟦4⟧5`, `=2+2=⟦4⟧5` (reads `2+2=45`) | no result (the Oracle, which skips default-ignorables, gives `1234+1=⟦1235⟧` or no result) | same |
| F2 | **WRONG** | Chrome, Firefox (macOS, emoji fallback) | Regular `1\uFE0F000/7=` (the README's own keycap-fix example), `12\uFE0F3+1=`, `1\uFE0F\u20E32+3=` | `1000/7=⟦0⟧`, `123+1=⟦4⟧`, `1️⃣2+3=⟦5⟧` | nothing (README line 136: "`1️000/7=` show[s] nothing") | same (the fix never reaches these browsers) |
| F3 | **WRONG** | Chrome, Firefox, WebKit, CoreText (run splits at invisible characters) | Regular `1234<X>5678+1=` with X = ZWJ, ZWNJ, VS15, VS16, RLM (Chrome); ZWSP, WJ, VS16, BOM (Firefox); ZWJ, ZWNJ, ZWSP, WJ, SHY, U+180E, VS1, VS14, VS15, VS17, LRM, U+2061..2064, BOM, U+1D173 (WebKit); ZWJ, ZWNJ, U+180E, TAG DIGIT ONE, CANCEL TAG (CoreText) | `12345678+1=⟦5679⟧` (X is invisible); Chrome with ZWJ `12345678+1=⟦679⟧` | no result (Strict shows none) | same |
| F4 | **WRONG / MISREAD, Strict too** | Chrome, Firefox, WebKit, CoreText | written answer after `=` with a split character: `2+2=5\uFE0E`, `2+2=5\uFE0F`, `2+2=\u200F5`, `3×3=9\uFE0F\u20E3` (Chrome); `2+2=\u00A05`, `2+2=\u200B5`, `2+2=\u20605` (Firefox); `2+2=\u200B5`, `\u00AD`, `\u2060`, `\u200D` (WebKit); `2+2=5\u200D`, `2+2=\u180E5`, `2+2=5\u{E007F}` (CoreText); each also with the Strict `=` | `2+2=⟦4⟧5` and so on: reads `2+2=45` | no result (a written answer, README "Left alone") | same |
| F5 | **FALSE_MARK** | Chrome, Firefox, WebKit, CoreText | the F4 splits after an over-limit or ×/÷ expression: `1{161}+1=5\uFE0F` (Chrome), `1{161}+1=\u200B5` (Firefox Regular, WebKit both), `5×3{21}=\u00A05` (Firefox), `1{161}+1=5\u200D` (CoreText both); and `x\u200B1{161}+1=` (Firefox, WebKit Regular) | `=?` beside a written answer, or after `x` | plain `=` (not an expression to the font in one run) | new in v3.0 (v2.1 shows a plain `=`) |
| F6 | **MISLEADING** | Chrome, Firefox, WebKit (run splits) | Strict `=1\u200B1{160}+1=` (WebKit, Firefox), `=1{160}\u200D1+1=` (Chrome); both styles `1{161}+1\u200B=` (Firefox, WebKit); Regular `1{160}\u200D1+1=` (Chrome) | bare `=` after a visibly over-limit expression (the split hides it from the font) | `=?` | v2.1 has no mark at all |
| F7 | **MISLEADING (doc)** | CoreText, lines over 10,240 UTF-16 units | `" "{10077} + 1{161}+1=`, `" "{10217} + 5×3{21}=` (10,241 units) | bare `=` | `=?` (at 10,240 units both show `=?`) | no mark |
| F8 | **MISLEADING (outside host rules 2 and 7)** | Chrome, Firefox, WebKit | `direction: rtl` without isolating the expression; a wrapped line | `1{161}+1=` and `المجموع 1{161}+1=` lose the `=?` (bare `=`); valid sums show no result | follow host rules 2 and 7 | no mark, no result |
| F9 | **COSMETIC** | HarfBuzz 2.6.4 only | `10{20}+1= 1\uFE0F000/7=`, `1\uFE0F1{160}+1=` | `10{20}+1=⟦10{19}1⟧ …`; `=?` on the second | the Oracle expects no result / no mark (right guard, VS16 inert) | same computing; the mark is new |
| F10 | **COSMETIC** | PDF from WebKit and Firefox (macOS Quartz) | `👍🏽 1+1=`, `1\uFE0F000/7=`, `1\uFE0F\u20E3+1=` in a printed page | the text layer drops the skin tone (WebKit, Firefox) and VS16 (Firefox): `👍 1+1=`, `1000/7=`, `1⃣+1=` | the typed text | not compared (a PDF-writer behaviour) |

### F1. Hidden default-ignorables split the expression inside one HarfBuzz run (WRONG)

HarfBuzz marks four groups of default-ignorable characters as *hidden*: CGJ (U+034F), the Mongolian free variation
selectors (U+180B..U+180D, U+180F) and the TAG characters (U+E0020..U+E007F). It does not skip hidden glyphs when it
matches GSUB rules (so that CGJ can block a ligature), but it still draws them with zero advance and no outline. The
font maps CGJ in its cmap (so `1234\u034F5678+1=` shows nothing) and, since v3.0, U+FE0F and U+20E3, but not the
FVS or TAG characters. Such a
character ends the expression for GSUB and is invisible to the reader:

```
1234\u180B5678+1=     draws  12345678+1=5679     (both v2.1 and v3.0, every HarfBuzz 2.6.4 .. 15.2.0)
1\U000E0031000/7=     draws  1000/7=0
123\U000E00204+1=     draws  1234+1=5
2+2=\u180B5           draws  2+2=45   (4 underlined)  -- Regular and Strict (=2+2=\u180B5)
```

- Method: `engines_rt7.py --pieces hidden` inserts TAG SPACE, TAG DIGIT ONE, TAG SMALL A, CANCEL TAG, LANGUAGE TAG,
  FVS1, FVS3, FVS4, HANGUL FILLER and HALFWIDTH HANGUL FILLER at every position of 21 base lines (2,550 lines per
  style), shaped on all six rt4probe engines with both releases and judged by the Oracle.
- Result: Regular 636 / 2,550 WRONG on every engine (identical); Strict 18 / 2,550 WRONG (all the written-answer
  form `=2+2=<X>5`, `=2+2=<X> 5`, `=2+2= <X>5`). v2.1 is identical (0 lines differ). Affected: the TAG characters
  and FVS1 to FVS4. LANGUAGE TAG (U+E0001) is outside HarfBuzz's hidden range: skipped, the whole sum is correct.
- FVS4 (U+180F) is not in the Oracle's default-ignorable set (it became one in Unicode 14), so the Oracle agrees
  with the font and these counts miss it, yet HarfBuzz draws it with zero advance: `1234\u180F5678+1=` draws
  `12345678+1=⟦5679⟧` and `2+2=\u180F5` draws `2+2=⟦4⟧5`. The shipped tests use the same Oracle. FVS2 (U+180C)
  was checked by hand (`show.py`): WRONG like FVS1 and FVS3.
- Hangul fillers: HarfBuzz draws them as `.notdef` with a full advance (a visible box), and the Oracle agrees with
  the font (they end the run), so they are not counted.
- CoreText: TAG DIGIT ONE and CANCEL TAG fall back and compute the tail (`ct_invisible.py`); TAG SPACE is skipped
  and the whole sum is correct.
- The Strict lines matter: host rule 9 says Strict protects against splits, but here no host split is involved and
  Strict draws `=2+2=45`.

### F2. The keycap fix does not reach Chrome and Firefox (WRONG)

In Chrome and Firefox on macOS a digit followed by VS16 is drawn by the emoji font (Apple Color Emoji), so the run
splits before GlyphCalc sees VS16. The README's own example of the fix fails there:

- `1\uFE0F000/7=` draws `1000/7=⟦0⟧` in Chrome and Firefox, Regular (`results/browser/chromium-027.png`; the `1` is
  drawn by the emoji font and looks like a digit).
- `12\uFE0F3+1=` draws `123+1=⟦4⟧` (`chromium-013.png`); `1234\uFE0F5678+1=` draws `12345678+1=⟦5679⟧`.
- `1\uFE0F\u20E32+3=` draws a keycap then `2+3=⟦5⟧`; `12345\uFE0F\u20E367890123456789012345+1=` draws
  20 result digits after the keycap (`chromium-036.png`).
- WebKit and CoreText hold (0 results for VS16 and VS16+keycap lines). Strict shows nothing in all three browsers.
- v2.1 draws the same in these browsers (the `v21` width matches the RC on every such line), so this is not a
  regression, but README line 136 claims the fix for all hosts.

### F3. Run splits at invisible characters inside a number (WRONG, Regular)

`browser_rt7.py` and `ct_invisible.py` put 34 characters inside `1234X5678+1=` (and at 5 positions of a 25-digit
and a 161-digit sum). Where the host splits, Regular computes the tail and the character is invisible, so the line
reads `12345678+1=5679`:

| Host | Splits (Regular computes the tail) |
|---|---|
| Chrome | ZWJ, ZWNJ, VS15, VS16, RLM |
| Firefox | ZWSP, WJ, VS16, BOM (and NBSP, documented) |
| WebKit | ZWJ, ZWNJ, ZWSP, WJ, U+180E, SHY, VS1, VS14, VS15, VS17, LRM, U+2061..U+2064, BOM, U+1D173 |
| CoreText | ZWJ, ZWNJ, U+180E, TAG DIGIT ONE, CANCEL TAG (visible: skin tones, U+20DD, U+20E0) |

- Strict: no result on every one of these lines in every host.
- Documented today: Firefox at NBSP and ZWSP, WebKit at SHY and ZWSP (host rule 9, Known limits). The rest is not
  listed. "Word joiner inside a decimal ... fail-closed" (Known limits) holds for decimals only: in an integer WJ
  computes the tail in Firefox and WebKit.
- Long tier: `1\u200D1{160}+1=` in Chrome draws 159 result digits for `1{160}+1`; WebKit draws 160 for ZWSP, SHY, WJ
  and ZWJ.
- v2.1: identical widths on every such line.

### F4. Written answers compute after a split, in Strict too (WRONG / MISREAD)

The right guard (`=` followed by a written answer gives no result) needs the answer in the same run. A split right
after `=` or after the answer's first digit loses it, and Strict is no better because the guard is the same:

- Chrome, both styles: `2+2=5\uFE0E` draws `2+2=⟦4⟧5` (`guard-chromium-009.png`), and the same with VS16, keycap,
  RLM, `(5\uFE0F)`, `\u00A05\uFE0F\u20E3`; `3×3=9\uFE0F\u20E3` draws `3×3=⟦9⟧9️⃣`; `1+1=2\uFE0F\u20E3 ✅`.
- Firefox: `2+2=\u00A05` draws `2+2=⟦4⟧ 5` in Regular and Strict (`firefox-114.png`, `firefox-296.png`). Host rule 2
  advises "join an answer to its `=` with a no-break space"; in Firefox (a line with no ordinary space) that advice
  turns a written answer into a computed one. Also ZWSP, WJ, RLM and a skin tone after the digit.
- WebKit, both styles: `2+2=\u200B5`, `\u00AD5`, `\u20605`, `\u200D5`, `\u200F5`, `\u180E5`, and `2+2=5` followed by
  VS15, TAG DIGIT ONE or CANCEL TAG draw `2+2=⟦4⟧5` (`webkit-127.png`, `webkit-309.png`, `guard-webkit-014.png`).
- CoreText, both styles: `2+2=5\u200D`, `2+2=5\u{1F3FD}`, `2+2=5\u{E007F}`, `2+2=\u180E5` draw `2+2=⟦4⟧5…`
  (`ct_guard.py`). CoreText holds for VS16 and keycap answers in v3.0 (v2.1 computed them).
- v2.1 is the same on every browser line.

### F5. `=?` on a written answer after a split (FALSE_MARK, new in v3.0)

The same splits make the font see `1{161}+1=` (or `5×3{21}=`) alone, so it draws `=?`, then the answer follows:
`1{161}+1=?5`. A plain `=` is expected (in one run the right guard makes it a non-expression). Lines: Chrome both
styles with VS16, VS15, keycap and RLM (14 per style in the guard set); Firefox Regular and Strict with ZWSP and WJ,
Regular with NBSP (×/÷), RLM and a skin tone; WebKit both styles with ZWSP, SHY, WJ, ZWJ; CoreText both styles with a
trailing ZWJ, skin tone, CANCEL TAG and U+180E. Also on the left: `x\u200B1{161}+1=` (the `x` guard is cut off) in
Firefox and WebKit Regular. v2.1 draws a plain `=` there, so this is new, but it is a mark, not a number.

### F6. `=?` lost on a split (MISLEADING)

When the split cuts an over-limit operand, the font sees two short pieces. Strict then shows nothing and a plain `=`
(`=1\u200B1{160}+1=` in WebKit and Firefox; `=1{160}\u200D1+1=` in Chrome), and Regular computes the tail (counted in
F3). A split just before the `=` loses the mark in both styles: `1{161}+1\u200B=` (Firefox, WebKit; also WJ, and
SHY and ZWJ in WebKit) shows a bare `=`. Main set: lost marks Chrome 3 / Firefox 8 / WebKit 16 Strict lines, Regular 1 / 2 / 4. The `=?` gaps paragraph
(README line 222) lists only GLUE, TAG, CONFIRM and ×/÷ with A over 20 digits.

### F7. CoreText over 10,240 UTF-16 units: bare `=` (MISLEADING, documentation)

CoreText applies no GSUB at all on a line over 10,240 UTF-16 units (host rule 5 documents "no result"). An
over-limit expression there shows a bare `=`:

| line | 10,239 units | 10,240 | 10,241 |
|---|---|---|---|
| spaces + `1{161}+1=` | `=?` | `=?` | `=` |
| spaces + `5×3{21}=` | `=?` | `=?` | `=` |
| spaces + `9{160}+1=` | `⟦10{160}⟧` | `⟦10{160}⟧` | no result |

This is outside host rule 5 (10,000 characters), but the `=?` gaps paragraph does not list it, and "CoreText's cap"
on README line 256 means the growth cap (D29, tested with a W = 700 build in `research/v3-qmark-v2.md`), which is a
different limit. The shipped fonts' worst growth is 48.25×, under CoreText's ~128× growth cap, so the growth cap
cannot be reached with them; I did not retest it.

### F8. RTL and wrapping (outside host rules)

With `direction: rtl` on the line (not isolating the expression, host rule 7), the `=` resolves to the paragraph
direction and leaves the run: valid sums show nothing and `1{161}+1=` shows a bare `=`. A wrapped line (host rule 2)
does the same. Wrapping the whole line, Arabic word included, in an LTR isolate is not enough either: after an
Arabic letter the digits are Arabic numbers (bidi rule W2). I did not run the host-rule-7 form (only the
expression isolated) in the browsers. v2.1: the same (no result, no mark).

### F9. HarfBuzz 2.6.4 skips VS16 when matching (COSMETIC)

HarfBuzz 2.6.4 skips VS16 in GSUB matching, so `1\uFE0F000/7=` is matched as `1000/7=` and the inert glyph does not
stop it. What is drawn equals the Oracle's rendering of the line without VS16 (VS16 has no outline), so a reader sees
a correct line. engines_rt7 (keycap set): 242 Oracle-WRONG lines on 2.6.4 Regular, 236 reclassed COSMETIC, 6 more
correct-looking (`1+1= 1\uFE0F000/7=` shows `1+1=⟦2⟧` and nothing for the division); 60 `=?` by the Oracle's rule,
all on visibly over-limit sums (`1\uFE0F1{160}+1=` is 161 visible digits). The forced sweeps on 2.6.4 count the same
line: 55 FALSE_MARK per op sweep and 59–60 FALSE_MARK plus 43–44 correct-looking WRONG in the max_len sweep, all on
`10{20}+1= 1\uFE0F000/7=`. 3.4.0 and later: 0.

### F10. PDF copy loses emoji pieces (COSMETIC)

The text layer of the WebKit and Firefox PDFs drops the skin tone of `👍🏽`, and Firefox also drops VS16, so
`1\uFE0F000/7=` copies as `1000/7=` (a different number than the one typed, although nothing was computed). No result
digit and no `?` reach any text layer.

## 2. What held

Every count below is a sample (random, generated or swept); none is exhaustive.

| Area | Method | Count | Result |
|---|---|---|---|
| Hand lines | `show.py`: every case of the brief (`x=1+2=`, `a+b=c`, `if (a+1==b)`, `1+1==2`, `2+2=5?`, `=+1=`, `1+=2`, `=A1+B2`, `=SUM(1+2)`, URLs, `key=value`, markdown tables, chess, `v1.2+3=`, keycaps, over-limit operands in bad contexts), both styles | about 120 lines | all equal the marked Oracle. Strict computes in some code (`C++=1+1=`, `?a=1+2&b=3+4=` shows 7): pre-existing Strict design |
| FALSE_MARK fuzz | `fuzz_mark.py --count 20000`, uharfbuzz, groups tier, carry, prose, template, emoji, guard | 104,450 Regular + 104,640 Strict lines | 0 FALSE_MARK, 0 MISSED_MARK, 0 wrong values, 0 aborts. Prose VALUE 42/64 and MIRROR 150/142 are decoder artifacts (cluster text repeated for a mark; RTL bracket mirroring); re-checked, 0 lines with a different result or mark. Every marked line read by eye was an over-limit expression |
| Tier boundaries | fuzz tier and carry groups (19/20/21/22/159/160/161 digits, carries, borrows, decimals, leading zeros) | 50,116 lines | 100 % pass both styles; 0 lines differ from v2.1 inside 20 digits |
| Forced aborts, per op | `sweep_rt7.py`, dense budgets (cap 160) in CONFIRM, TAG, EXPAND, UNHIDE, FETCH_1L..4L, NORMALIZE, SEAL, REVEAL, REVEAL_EQ, 12 samples elsewhere; 2.6.4, 14.2.1, 15.2.0; both styles; plain and ss02 | 2.6.4 13.4k, 14.2.1 90–91k, 15.2.0 101–102k shapes per style and feature (about 820k) | MISLEADING 0 everywhere; decoder disagreements 0; tier lookups are cut only on 14.2.1 and 15.2.0 (EXPAND, UNHIDE only on 15.2.0) and every `=` there is `=?`; bare-`=` gaps only in GLUE, TAG and CONFIRM (plus 15 harness lines "before rlig"); pending blocks only on 15.2.0 (7,854 / 8,002 lines); `=?` beside the full correct result only on 15.2.0, at cuts in SEAL, REVEAL, REVEAL_EQ (documented). FALSE_MARK 55 only on 2.6.4 (F9) |
| max_len cap | `sweep_rt7.py --maxlen --stride 2`, every second max_len from the input length to the final glyph count; 2.6.4, 3.4.0, 14.2.1, 15.2.0; both styles; plain and ss02 | about 8k shapes per task, 128k in all | 3.4.0, 14.2.1, 15.2.0: 0 WRONG, 0 FALSE_MARK, 0 MISLEADING, 0 pending, 0 unmarked no-result. 2.6.4: only F9 |
| Keycap fix, engines | `engines_rt7.py` (VS16, keycap, VS16+keycap, VS15, ZWJ, CGJ at every position of 21 base lines) on 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0 | 1,530 Regular + 1,524 Strict lines per engine and release | 3.4.0 to 15.2.0: 0 WRONG, 0 FALSE_MARK, 0 MISLEADING. 2.6.4: F9 only |
| Keycap fix, CoreText | `ct_rt7.py` | 60 keycap, emoji and long lines per style | `1\uFE0F\u20E32+3=`, `12\u20E322+1=`, `#\uFE0F\u20E31+1=`, `1+1=1\uFE0F\u20E3` and so on show nothing (v2.1 computed them) |
| Browsers, main set | `browser_rt7.py`: keycap, emoji, 34 invisible characters, split, wrap and RTL lines; widths in four fonts (RC, RC without GSUB, RC with a doubled `=?` advance, v2.1) | 364 lines × 3 browsers | flagged against the single run: Chrome 86, Firefox 111, WebKit 197 (of which 15 + 15 WebKit lines are a fractional keycap width, no result). Every flagged line that computes or marks is in F2–F6; the rest show less (no result) |
| Browsers, right-guard set | `browser_rt7.py --set guard`: `2+2=`, `1{161}+1=`, `5×3{21}=`, `10-3=` + 20 answer forms (NBSP, NNBSP, ZWSP, WJ, ZWJ, VS15, VS16, keycap, skin tone, RLM, TAG, U+180E, brackets) + 6 mixed and wrapped lines | 172 lines × 3 browsers | flagged: Chrome 60, Firefox 88, WebKit 68; every flagged line computes or marks a written answer (F4, F5), except 14 WebKit lines with an ordinary space, which are WebKit's documented word-by-word width measurement (the screenshots show a plain `=` and no result). NNBSP held in all three; an ordinary space held everywhere |
| PDF text layer | `pdf_rt7.py` (test_pdf_text with 16 RT7 lines per style at 4 px: 60- to 161-digit sums with long results, `=?` lines, keycaps, VS16, emoji, NBSP, `x=? 2+2=5`), read order-free by `pdf_check.py` | Chrome, WebKit, Firefox print to PDF; text layer and PDFKit; both styles | no result digit and no `?` beyond the typed text in any extraction: `=?` copies as `=`. Chrome 16/16 lines. WebKit 15/16 and Firefox 12/16: the misses are emoji text (F10). test_pdf_text's own verdict (120 mismatches) is an index-pairing artifact: one split emoji line shifts every later pair |

## 3. Harness notes (not findings)

- **Budget 0 on 14.2.1 and 15.2.0** ("before rlig", 24 WRONG per sweep): every glyph is `.notdef`; the decoder
  repeats the text of the keycap or VS16 cluster (`1⃣000/7=` decodes as `11000/7=`). A reader sees boxes.
- **Decoder and marks**: for a combining mark or a default-ignorable glyph the decoder repeats the cluster text
  (fuzz class DECODE); in RTL runs the brackets are mirrored (class MIRROR). Neither changes a result or a mark.
- **Browser widths**: the `=?` mark is one cell, so the browser leg counts marks with a test copy of the RC font in
  which only the 13 `=?` glyphs have a doubled advance (GSUB, cmap and glyph order unchanged).
- The Oracle recurses too deep on lines of 2,000 characters or more; `ct_rt7.py` skips it there and compares with
  uharfbuzz only.

## 4. Reproduce

```
python3 research/artifacts/rt7/show.py '1234\u180b5678+1=' '2+2=\u180b5'
python3 research/artifacts/rt7/engines_rt7.py --pieces hidden --out engines_hidden
python3 research/artifacts/rt7/fuzz_mark.py --count 20000
python3 research/artifacts/rt7/sweep_rt7.py --versions 2.6.4,14.2.1,15.2.0 --features ",ss02" --jobs 2
python3 research/artifacts/rt7/sweep_rt7.py --maxlen --versions 2.6.4,3.4.0,14.2.1,15.2.0 --features ",ss02" --stride 2 --jobs 2 --split 4 --out sweep_maxlen
python3 research/artifacts/rt7/ct_rt7.py; python3 research/artifacts/rt7/ct_invisible.py; python3 research/artifacts/rt7/ct_guard.py
<venv python with playwright> research/artifacts/rt7/browser_rt7.py [--set guard]; python3 research/artifacts/rt7/browser_tally.py main
<venv python> research/artifacts/rt7/pdf_rt7.py
```

The probes need `glyphcalc/tests/hb_versions/build/bin` and `build/abort/bin` (symlinked to the main checkout here,
not committed). Results are in `research/artifacts/rt7/results/` (flagged browser screenshots in
`results/browser/`).
