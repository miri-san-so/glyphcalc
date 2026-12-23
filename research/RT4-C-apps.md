# RT4-C: Red-team attack on real app and browser contexts (final round 1, attacker C)

The promise under attack: **in real apps the reader sees the correct result or no result, never a
wrong-looking one; and the font never corrupts the user's text** (copy/paste, search, accessibility).

Build under test: `main` at `80d0e45` (v2 with D43 multiplication), the shipped
`glyphcalc/fonts/GlyphCalc-{Regular,Strict}.{ttf,woff2}`. Date 2026-12-23, macOS 14.6.

Engines:
- **Chrome 159.0.8154.113** (the installed app, headless, driven by Playwright 1.57).
- **Firefox 144.0.2** (Playwright build 1497; not the installed Firefox 151).
- **WebKit 26.0** (Playwright build 2227).
- **System WebKit** (the Safari 17.6 engine, WKWebView through `glyphcalc/build/webkit_snapshot`):
  screenshots only, used to confirm the WebKit findings on the engine users actually have.
- uharfbuzz (HarfBuzz 15) with `glyphcalc/tests/testlib.py` for the shape-level checks.

Everything is reproduced by `research/artifacts/rt4/attack_c.py` (see "Reproduction" at the end). Raw
reports: `research/artifacts/rt4/results/`. Screenshots: `research/artifacts/rt4/screens/`.

## Method: how a browser rendering was classified

I did not judge pixels by eye alone. `attack_c.py build` makes a **diagnostic copy** of each font:
identical, except that each visible result glyph (`res0`…`res9`, `resMinus`, `resRem`, `resErr`, `bead0`…`bead9`)
gets its own advance, 600 + 10 × code units. It also makes a copy with **no GSUB** (the "off twin").
Every case is rendered three times on one page: in the real font (for the screenshot), in the diagnostic
font, and in the off twin. Shaping never changes the advance of a typed glyph (`attack_c.py selfcheck`:
0 differences over 11 lines × 2 fonts × ss01 on/off). So the width difference, in font units, is exactly
the total advance of the result glyphs that were drawn.

That number is then compared with:
- what a correct font must show (the project's `testlib.Oracle` on the whole text, with default-ignorable
  characters such as SHY removed because the reader does not see them), and
- what HarfBuzz draws, with the same diagnostic font, for **every** way of cutting the text into at most
  two or three shaping runs.

So each verdict also says *which* run split explains the drawing (for example `['0x', '10+1=']` shows `11`).
Every case also has a screenshot, and I checked each finding by eye.

Verdicts:
- `CORRECT`: the expected result is drawn.
- `UNTOUCHED` / `NO-RESULT`: nothing is drawn (safe).
- `PARTIAL`: only some of the correct results are drawn (safe).
- `WRONG`: a result is drawn that the font's own rules say must not be there, or that is not the true value.
- `WRONG-LOOKING`: the font follows its documented policy, but a reader reads the expression differently
  (finding C-3).

Severity classes, as asked:
- WRONG
- MISLEADING
- TEXT-CORRUPTION
- ACCESSIBILITY
- COSMETIC
- NOT-A-BUG

## Summary

| # | Finding | Class | Engines | Regular | Strict | Owner |
|---|---|---|---|---|---|---|
| C-1 | Chrome print-to-PDF **loses typed characters** from the PDF text layer: `512*512=` copies as `␀12*␀␀…` | **TEXT-CORRUPTION** | Chrome | yes | yes | font × Skia PDF |
| C-2 | Synthesized **small caps** split the run at each letter: `0x10+1=11`, `1e5+1=6`, `a1+1=2` | **WRONG** | Chrome, Firefox, WebKit 26, Safari 17.6 | yes | safe | font (fix verified) |
| C-3 | Non-ASCII math signs before A count as a run start: `√4+1=5`, `2·3+1=4`, `–5+3=8`, `1·5+2=7`, `1⁄2+1=3` | **WRONG-LOOKING** | all, and HarfBuzz alone | yes | safe | font policy (oracle agrees, so no test can catch it) |
| C-4 | Google-Fonts-style `unicode-range` **slicing** reopens the RT1-2 blockers: `1２9+871=880`, `1̇29+871=900` | **WRONG** | all three | yes | safe | deployment rule |
| C-5 | Chrome `<canvas>` shapes word by word, so **every space guard fails**: `2+2= 5` shows `2+2=4 5`; `7-9= -2` shows `7-9=-2 -2` | **WRONG** | Chrome | yes | **yes** | engine |
| C-6 | WebKit/Safari: a **line break after `= `** drops the right guard: `2+2=4` with `5` on the next line, `12×34=408` with `56` on the next line | **WRONG** | WebKit 26, Safari 17.6 | yes | **yes** | engine (host rule) |
| C-7 | `text-orientation: upright`: the result is drawn about **170 em below** the expression (no `vmtx`) | MISLEADING | Chrome, Firefox (WebKit: garbled sideways) | yes | yes | font (fixable) |
| C-8 | WebKit hit-testing: a click on the drawn result puts the caret **before** `=`; Backspace then edits B (`129+871=` becomes `129+87=`, answer 216) | MISLEADING (UX) | WebKit | yes | yes | engine |
| C-9 | Smaller visual oddities: letter-spacing and justify skip the result, SVG `textLength` overflow, WebKit bidi-override mirror, WebKit canvas `measureText` ≠ `fillText` | COSMETIC | various | | | |
| — | Live typing (14 scenarios × 3 editors × 3 engines), IME, 15 CSS properties, SVG `textPath`/`rotate`, `field-sizing` | NOT-A-BUG (verified safe) | | | | |

Known classes re-confirmed but not counted as new: RT1-1 and RT1-4 line wraps inside A (`1 000+1=`
wrapped, a SHY break in A), RT1-5 copy/find/a11y, and RT1-10 (WebKit SVG has no GSUB).

**What survives:** in my cases, Strict turns C-2, C-3 and C-4 into "no result" in every engine. Live typing
held in all three engines. The cases that defeat Strict are C-1 (PDF), C-5 (Chrome canvas) and C-6 (WebKit wrap).

---

## C-1 (TEXT-CORRUPTION): Chrome's print-to-PDF loses the typed characters, not just the result

**HTML** (`attack_c.py pdf`): one `<p>` per line, `font-family: GlyphCalc` (real WOFF2), `white-space: pre;
unicode-bidi: isolate`, 28 px. Printed with Chrome `page.pdf()`, which is the same Skia PDF backend
as Ctrl+P → "Save as PDF".

**Observed** (the PDFKit text layer, which is what Preview/Safari copy gives; `pdfminer.six` gives the same):

| typed (DOM) | drawn in the PDF | PDF text layer (`␀` = U+0000) |
|---|---|---|
| `129+871=` | `129+871=1000` ✓ | `129+871␀␀␀␀␀` (`=` lost) |
| `12+30= 7-9= 6×7=` | ✓ | `12+30␀␀␀ 7-9␀␀␀ 6×␀␀␀␀` (the `7` of `6×7` is lost) |
| `512*512=` | `512*512=262144` ✓ | `␀12*␀␀␀␀␀␀␀␀␀␀` (A's first digit, all of B and `=` are lost) |
| `=12×34=` (Strict) | ✓ | `=␀2×␀␀␀␀␀␀` (`1`, `34=` lost) |
| `99999999999999999999+1=` | ✓ | `…+1␀␀…` (`=` lost) |
| `2+2= 5` (no result) | ✓ | `2+2= 5` (intact) |

- Drawing: `research/artifacts/rt4/screens/chrome-print-page1.png`. PDF: `results/chrome-print.pdf`.
  Report: `results/pdf-chrome.json`.

**Expected:** the PDF text layer is the typed text (`512*512=`). The README and RT1-5 say only that the
*answer* is missing from copy/search/PDF.

**Why it is new:** RT1 saw `129+871=\x00` on the prototype, where the typed glyphs stayed one per
character. In v2 the engine inserts its working glyphs into the cluster of a typed character:
- the `=` cluster now holds `eqDone` plus about 170 rods;
- for `×`/`÷`, PAD and the D43 grid insert padding and grid cells into the clusters of A's first digit
  and of every B digit.

Skia's PDF backend writes a Unicode mapping only for glyphs that it can pair 1:1 with a character, so
every multi-glyph cluster becomes NULs. The result is a PDF whose visible text cannot be found:
- searching it for "512" fails;
- copy and paste gives `␀12*`;
- a PDF screen reader reads garbage.

This is worse than "the answer is not text": **the user's own expression is corrupted.**

**Owner:** the font's design (multi-glyph clusters on typed characters) × an engine limitation (Skia PDF
ToUnicode). Firefox's print path was not tested (Playwright cannot print in Firefox).

**Suggested fix:**
1. Insert working glyphs only into the `=` cluster, never into a typed digit's cluster. The `×`/`÷`
   frame could hang off `=` the way the `+`/`−` rods do. Then only `=` and the result are lost.
2. Add a CI step that prints the browser test page to PDF and asserts the extracted text equals the
   DOM text with the `=` signs removed.
3. Document now: "printing to PDF from Chrome corrupts the copyable text of `×`/`÷` expressions and drops every `=`".

Severity: **MAJOR** (silent corruption of user text, in the most common way documents leave a browser).

---

## C-2 (WRONG): synthesized small caps split the run between letters and digits

**HTML** (rows A1–A12 of `attack_c.py cases`; every host rule kept: one text node, `unicode-bidi:
isolate`, no spaces in the expression):

```html
<span class="glyphcalc" style="font-variant-caps: small-caps">0x10+1=</span>
```

| case | CSS | Chrome 159 | Firefox 144 | WebKit 26 | Safari 17.6 engine | Strict |
|---|---|---|---|---|---|---|
| A1 `0x10+1=` | `font-variant-caps: small-caps` | **`0x10+1=11`** | **11** | **11** | **11** | no result |
| A2 `1e5+1=` | small-caps | **`6`** | **6** | **6** | **6** | no result |
| A3 `a1+1=` | small-caps | **`2`** | **2** | **2** | **2** | no result |
| A5 `0x10+1=` | `all-small-caps` | **11** (digits shrunk too) | **11** | no result | — | — |
| A6 `0x10+1=` | `petite-caps` | **11** | **11** | **11** | — | — |
| A8 `0x10+1=` | `p::first-line { font-variant: small-caps }` | no result | **11** | no result | — | — |
| C7 `0x10+1=` | canvas `ctx.fontVariantCaps = "small-caps"` | **11** | **11** | no result | — | — |
| A4 `total 64+36= ok` | small-caps | 100 ✓ | 100 ✓ | 100 ✓ | — | ✓ |
| A9 | small-caps + `font-synthesis: none` | no result | no result | no result | — | — |
| A7/A10 | `unicase` on `0X10+1=` / `text-transform: uppercase` | no result | no result | no result | — | — |

- Screenshots:
  - `screens/{chrome,firefox,webkit}-A1-smcp-hex-R.png`, `…-A2-…`, `…-A3-…`
  - `screens/firefox-A8-firstline-smcp.png`
  - `screens/system-webkit-key-cases.png` (top three rows)
- In each the letter is drawn smaller and a correct-looking underlined answer follows.

**Expected:** no result. RT1-2 was answered by drawing every ASCII letter in GlyphCalc, so that
`0x10+1=`, `1e5+1=` and `a1+1=` stay in one run and are rejected (README "Left alone").

**Mechanism:** GlyphCalc has no `smcp`. Every engine therefore synthesizes small caps: it upper-cases
the lowercase letters and shapes them as a **separate, scaled run**. The digits after the letter then start
a new run, and the loose boundary accepts "start of run". This is RT1-1 again, but triggered by a
property on the *whole element*. No markup inside the expression is needed, and the README host rules
do not forbid it. Small caps are common typography: headings, `::first-line` openers, "Smallcaps" theme
utilities.

**Fix (VERIFIED, cases A13–A17):** a copy of the font with four extra features (`add_caps_features` in
`attack_c.py`):
- `smcp` and `pcap` map a–z to the A–Z glyphs;
- `c2sc` and `c2pc` map A–Z to themselves;
- one Type 1 lookup each, appended after every computing lookup, touching letters only.

Results with that copy:
- In all three engines, `0x10+1=`, `1e5+1=`, `a1+1=` and `all-small-caps` show **no result**.
- `total 64+36= ok` still shows 100.
- No synthesis happens, so there is no run split.

This is a display-only feature, as allowed by D39. It needs a D25/D39 note: it is not under `rlig` and
computes nothing. Alternatively, add a host rule `font-variant-caps: normal; font-synthesis: none` (A9
confirms that `font-synthesis: none` also prevents it). Strict already shows no result.

Severity: **MAJOR for Regular** (wrong answer under ordinary CSS, all engines, host rules kept).

---

## C-3 (WRONG-LOOKING): a math sign the font does not draw, right before A, counts as a run start

**HTML:** `<span class="glyphcalc" style="white-space: nowrap">√4+1=</span>` (rows G1–G9). The same
happens with **uharfbuzz and the font alone** (`attack_c.py shape`, `results/shape-level.json`), so it is the
font's policy, not a browser split:

| typed | Regular shows | a reader expects | Strict |
|---|---|---|---|
| `√4+1=` | **`√4+1=5`** | 3 | none |
| `2·3+1=` (middle dot, the usual European ×) | **`4`** | 7 | none |
| `2⋅3+1=` (U+22C5), `2∙3+1=` (U+2219) | **`4`** | 7 | none |
| `–5+3=` (en dash used as a minus sign) | **`8`** | −2 | none |
| `‐5+3=` (U+2010), `10–4+2=` | **`8`**, **`6`** | −2, 8 | none |
| `1·5+2=` (UK decimal point) | **`7`** | 3.5 | none |
| `1⁄2+1=` (fraction slash) | **`3`** | 1.5 | none |
| `10∕2+3=` (division slash U+2215) | **`5`** | 8 | none |
| `4′30+1=` (prime), `5°30+1=` | **`31`** | untouched (like `4:30+1=`, which RT1-2 fixed) | none |
| `±5+3=` | **`8`** | ambiguous | none |

- Identical in Chrome, Firefox and WebKit: `screens/*-G1-sqrt-R.png` … `*-G9-plusminus-R.png`.
- In the browser the sign is drawn by a fallback font, and that also splits the run.

**Why it is wrong-looking:** the README's loose boundary says "any character that is not a digit,
letter, … or other printable ASCII" starts an expression. That works for `€12+30=` and for CJK text
before a sum. But it also accepts signs that are *part of* the number or of the expression. The
`testlib.Oracle` encodes the same rule (`is_covered` → "a character the font does not cover … is a new
run"), so the 267,574 HarfBuzz tests **cannot** flag these lines.

**Fix (font):** draw these characters in the font so that they stay in the run and act as blockers, the
same remedy RT1-2 used for ASCII. The minimum list:
- U+00B1, U+00B7, U+00B0
- U+2010–U+2015
- U+2032–U+2034
- U+2044, U+2215, U+2219, U+221A–U+221C, U+22C5, U+2213
- U+066B, U+066C (Arabic decimal and thousands separators)
- superscript and subscript digits
- the full-width operators U+FF0B, U+FF0D, U+FF1D

Then add these lines to `rt1_cases.py` with "untouched" as the expected line. Strict is already safe.

Severity: **MAJOR for Regular** (plausible wrong answers on ordinary typeset math). Owner: font policy.

---

## C-4 (WRONG): `unicode-range` slicing reopens the full-width and combining-mark blockers

**CSS:** two `@font-face` rules for the same family, as Google Fonts / Fontsource produce them:
- a `latin` slice using Google's exact `latin` `unicode-range`;
- a `rest` slice with the other covered code points.

The slices were built with fontTools `pyftsubset` with `layout_features=["*"]`, so GSUB survives:
`12+30=` still computes, row H1.

```css
@font-face { font-family: "GlyphCalc"; src: url(latin.woff2);
             unicode-range: U+0000-00FF, U+0131, …, U+2212, U+2215, U+FEFF, U+FFFD; }
@font-face { font-family: "GlyphCalc"; src: url(rest.woff2); }
```

| typed | Chrome | Firefox | WebKit | Strict |
|---|---|---|---|---|
| `1２9+871=` (one full-width digit) | **`880`** | **880** | **880** | none |
| `1` + U+0307 + `29+871=` | **`900`** | **900** | **900** | none |

- Screenshots: `screens/*-H2-slice-fullwidth-R.png`, `*-H3-slice-mark-R.png`, and `system-webkit-key-cases.png`.

**Mechanism:** the browser treats each slice as a different font, so a run ends at every slice boundary.
RT1-2's fix ("draw full-width digits and combining marks so they stay in the run") only works when every
covered code point is in **one file**. Slicing is the default of the common font pipelines (Google Fonts,
Fontsource, `next/font`).

**Fix:**
- Add a deployment rule: "never split GlyphCalc by `unicode-range`; ship the single WOFF2"
  (rule 6 today forbids feature whitelists, not slicing).
- Or ship the font with a single `unicode-range` equal to its whole `cmap`.
- Strict is safe.

Severity: **MAJOR for Regular** in "real-world" deployments; NOT a font bug.

---

## C-5 (WRONG, defeats Strict): Chrome canvas shapes word by word, so every space guard fails

**HTML/JS** (rows C1–C9):

```js
ctx.font = '40px "GlyphCalc"';
ctx.fillText("2+2= 5", 6, 46);
```

| text | Chrome | Firefox | WebKit |
|---|---|---|---|
| `2+2= 5` (Regular) / `=2+2= 5` (Strict) | **`2+2=4 5`** / **`=2+2=4 5`** | untouched | untouched |
| `7-9= -2` / `=7-9= -2` (D42 guard) | **`7-9=-2 -2`** (both fonts) | untouched | untouched |
| `1 000+1=` (D40 guard) | **`1 000+1=1`** (Regular); Strict none | untouched | untouched |
| `1+1= 2+2=`, `total 64+36= ok` | ✓ (Strict: no result) | ✓ | ✓ |

- Screenshots: `screens/chrome-C1-canvas-guard-{R,S}.png`, `chrome-C2-…`, `chrome-C3-canvas-signed-S.png`.
- `measureText` agrees with the drawing.

**Mechanism:** research/03 §3.1 (`ComputeCanShapeWordByWord`) noted that canvas text is split at every
space. What is new is the consequence for v2: the D35/D40/D42 right guards look *across spaces*, so
canvas defeats all of them, **in Strict too**. Strict protects only the left edge. Canvas is how chart
libraries, whiteboards and many web editors draw text.

**Fix:**
- Add a host rule: "do not draw GlyphCalc text in a Chrome `<canvas>`; use DOM or SVG text".
- Untested idea: use NBSP between an answer and `=`.
- Engine limitation; document in PLAN §6 "Where it works".

Severity: **MAJOR** (wrong in both fonts, in the engine most people use).

---

## C-6 (WRONG in WebKit/Safari, defeats Strict): a line break after `= ` drops the right guard

**HTML** (rows B1–B6):

```html
<span class="glyphcalc" style="white-space: normal; width: 130px">2+2= 5</span>
```

The box is narrower than the line, so the break falls at the space after `=`.

| typed | Chrome | Firefox | WebKit 26 | Safari 17.6 engine |
|---|---|---|---|---|
| `2+2= 5` / `=2+2= 5` | no result | no result | **`2+2=4` / `5`** (both fonts) | **same** |
| `12×34= 56` / `=12×34= 56` | no result | no result | **`12×34=408` / `56`** (both fonts) | **same** |
| `7-9= -2` | no result | no result | `7-9=-2` / `-2` (the drawn answer happens to agree) | — |
| `1 000+1=` (break at the space) | **`1` / `000+1=1`** (Regular) | no result | **same as Chrome** | **same** |
| `1`SHY`29+871=` (break at the SHY) | **`1-` / `29+871=900`** (Regular) | `1000` ✓ | **900** | **900** |

- Strict shows nothing for the last two rows.
- Screenshots: `screens/webkit-B1-wrap-guard-{R,S}.png`, `webkit-B4-wrap-mul-S.png`, `chrome-B3-…`,
  `chrome-B6-…`, `system-webkit-key-cases.png`.

**Mechanism:** WebKit shapes each line separately once it wraps. The `=` then ends its run and the guard
never sees `5`. Chrome keeps the guard (line 1 shows nothing), and Firefox never reshapes lines. The
host rule (`nowrap`) prevents it. But the break after `= ` is the most natural one in running text
("the answer to 2+2= 5 is wrong"), and Strict does not help, because the split is on the right. This
is RT1-3's "right-side splits are documented" with a concrete, common trigger that the docs do not name.

**Fix:**
- PLAN §6 rule 2 should say explicitly: "a line break after `= ` makes Safari show an answer next to a
  written one, in both fonts".
- Optional: register U+2060/NBSP advice for authors who write answers after `=`.
- Engine limitation.

Severity: **MAJOR** in Safari (both fonts); host-rule violation elsewhere.

---

## C-7 (MISLEADING): vertical upright text draws the result about 170 em away

**HTML:**

```html
<span class="glyphcalc" style="writing-mode: vertical-rl; text-orientation: upright">12+30=</span>
```

(row E2).

**Observed:**
- Chrome and Firefox: the column is 7,040 px tall at 40 px (the off twin is 240 px). The underlined `42`
  is drawn at the very bottom, about 170 em below the `=` (`screens/chrome-E2-vertical-upright.png`).
- WebKit draws the column sideways and garbled (`screens/webkit-E2-vertical-upright.png`).

**Mechanism:** the font has no `vhea`/`vmtx`. So every internal glyph, which has zero width but sits in
the stream about 170 times (the D36 rods), gets a default vertical advance of 1 em. research/03 §2.7
predicted this for the prototype ("about 21 em"); v2's rods make it 8 times worse. The detached `42` can
land beside unrelated text further down a vertical page, which is why I rate it MISLEADING. In
`vertical-rl` with sideways glyphs (E3) and in `sideways-lr` (E4) the result is correct.

**Fix (font):** add `vhea`/`vmtx` with vertical advance 0 for every internal glyph (and 1 em for drawn
ones). Re-test E2.

---

## C-8 (MISLEADING, UX): clicking on the drawn answer in WebKit edits operand B

`<span contenteditable class="glyphcalc">129+871=</span>`. Click at 80 % of the width of the `=1000`
cluster (on the drawn answer), then press Backspace (`attack_c.py ux`, `results/ux-*.json`):

| | Chrome | Firefox | WebKit |
|---|---|---|---|
| caret offset after the click | 8 (after `=`) | 8 | **7 (before `=`)** |
| text after Backspace | `129+871` (answer gone) | `129+871` | **`129+87=`** (answer silently becomes 216) |

A user who clicks on the answer to delete it changes B instead, and the new answer looks just as valid.
Also in all engines:
- selecting the `=` highlights the whole answer, but copies only `=`;
- `window.find('1000')` is false;
- Chrome's accessibility tree holds only `129+871=`.

These last three were conceded in RT1-5 and are unchanged. Engine behaviour; document under "Editing".

---

## C-9 (COSMETIC)

All have screenshots in `screens/`:
- **Spacing:** `letter-spacing: 0.4em` and `text-justify: inter-character` space the typed characters but not
  the answer, which is one cluster (F5, F9). Correct values.
- **SVG `textLength="380"`** (D3): Chrome and Firefox fit the typed text to 380 px, and the answer overflows
  past it. WebKit SVG has no GSUB (RT1-10).
- **`dir=rtl; unicode-bidi: bidi-override`** (E1):
  - WebKit computes and mirrors the whole line to `0001=178+921`, which is consistent when read right to left.
  - Chrome and Firefox show no result.
- **WebKit canvas with `direction = "rtl"`** (C9): `measureText` includes the answer's width but `fillText`
  paints no answer, so right-aligned canvas labels are mispositioned.
- **`font-variant-emoji: emoji`** (F4): Chrome draws the digits in a fallback font and there is no result (safe).

## Verified safe (NOT-A-BUG, with evidence)

- **Live typing in all three engines** (`attack_c.py typing`, `results/typing-*.json`):
  - **Scenarios (14):**
    - prefix insertion of a digit (`29+871=` → `129+871=`), of a letter (`a12+30=`) and in `×`
      (`1512*512=774144`);
    - appending a written answer (`12+30= 5`, `7-9=-2`);
    - replacing the operator;
    - Undo after an edit in the middle;
    - forward Delete at the start;
    - select-all and retype;
    - inserting and removing the space in `1 000+1=`;
    - Strict prefix edits.
  - **Editors (3):** a contenteditable, a `<textarea>` and an `<input>`.
  - Typed with real key events.
  - **Comparison:** every final state equals a freshly rendered element.
    - contenteditable: width-classified against HarfBuzz;
    - textarea and input: pixel-identical.
  - The only flags are WebKit contenteditable widths for lines with spaces. Those come from WebKit's known
    per-word measurement (README "WebKit … measures each word separately"); the painted line is correct
    (`screens/webkit-typing-T3-append-guard-contenteditable.png`).
  - The live-typing suite in the repo covers Chrome only. Firefox and WebKit are now covered too.
- **IME composition in Chrome** (`attack_c.py ime`): composing the whole expression, composing `=` after
  typed operands, and composing a prefix digit are all correct during and after commit.
- **Properties on the whole element:** `tabular-nums slashed-zero`, `diagonal-fractions`, `ss01` (beads),
  `font-variant-position: super`, `text-transform: uppercase`, `word-spacing`, `font-size` 5 px and 160 px,
  a CJK word before the sum with `text-autospace`, `<input style="field-sizing: content">` (it sizes to
  include the answer; Firefox does not support `field-sizing`), SVG `<textPath>` and `rotate`, and
  `vertical-rl` / `sideways-lr` with sideways glyphs all compute correctly.
- `font-display` swap mid-typing was not run. A swap triggers a full reshape, the same as `textContent`
  replacement in research/03 §2.4, so there is no stale state to show (INFERRED).

## Test-infrastructure note

`testlib.Oracle` treats every character missing from `cmap` as "a new run". That includes **default
ignorables** (SHY, ZWSP, ZWJ, WJ). For `1`SHY`29+871=` the oracle expects `900`, while HarfBuzz in one
run (correctly) draws `1000`. For these characters the oracle should strip them before deciding; my
classifier does this. As it stands the oracle would label a browser's wrong `900` as correct.

## Not tested

- Real Safari.app: only its engine, through WKWebView.
- Firefox print-to-PDF.
- Windows/DirectWrite.
- Live screen readers (only Chrome's AX tree).
- Chrome Translate (it rewrites text nodes into `<font>` elements, likely splitting runs; INFERRED).
- Google Docs, which cannot load the font (RT1-9).

## Reproduction

```sh
python3 -m venv --system-site-packages research/artifacts/rt4/tmp/venv
research/artifacts/rt4/tmp/venv/bin/pip install playwright==1.57.0   # matches the cached Firefox 1497 / WebKit 2227
PY=research/artifacts/rt4/tmp/venv/bin/python; S=research/artifacts/rt4/attack_c.py
$PY $S build && $PY $S selfcheck && $PY $S shape
for engine in chrome firefox webkit; do $PY $S cases --engine $engine; $PY $S typing --engine $engine; $PY $S ux --engine $engine; done
$PY $S pdf; $PY $S ime; $PY $S syswebkit      # or: $PY $S all
```

- The script serves the worktree on port 18977 and runs one browser at a time.
- Generated fonts and pages go to `research/artifacts/rt4/tmp/`, which is not committed.
- Case ids map to the rows above: A = small caps, B = wraps, C = canvas, D = SVG, E = direction and
  writing mode, F = whole-element properties, G = math signs, H = slicing.
