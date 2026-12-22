# 03 — Browser integration: how Chrome 159 and Firefox 151 feed text to the shaper

Track: what breaks a "computational" GSUB font in real browsers (run segmentation, line breaking,
CSS, editing, performance, font loading). Safari is covered by `02-coretext-directwrite.md`.

Environment: macOS 14 (Darwin 23.6), Google Chrome 159.0.8154.113, Firefox 151.0.2, fontTools 4.53.1,
hb-shape 14.2.1. Every browser run used a fresh profile in the scratch dir, headless, DPR 1.

Evidence labels:
- **VERIFIED**: reproduced in a headless screenshot or a JS measurement in the named browser.
- **SOURCED**: read in browser or OTS source; the permalink is given.
- **INFERRED**: reasoning only, not tested.

Source snapshots read:
- Chromium @ `0d7bfd0800fb6dd28581087badfca5df1f193d00` (2026-12-14). Links below use
  `https://github.com/chromium/chromium/blob/<sha>/...`.
- Gecko (mozilla-firefox/firefox) @ `a7e2219c438f305ad65f3a031d2b8b63f5e55a9c` (2026-12-22).
- OTS (khaledhosny/ots) @ `a87547d323c6a1db59ea061d27ce61b0d4a95324` (2026-12-19).

Scratch root (abbreviated as `$BI` below): `/private/tmp/claude-501/s/953631655332/scratchpad/browser-integration/`

---

## 0. Most decision-relevant findings

1. **Chrome does not compute the result while you type, unless every glyph of an incomplete expression is in a successful contextual match (VERIFIED, SOURCED).**
   - With the current prototype (`prototype/build/GlyphCalc-N20.ttf`), typing `99999999999999999999+1=` with real key events into `<textarea>`, `<input>` or `contenteditable` shows **no result in Chrome**. Firefox shows it in all three.
   - Cause: Chrome's LayoutNG `ReusingTextShaper` reuses the old `ShapeResult` up to the previous safe-to-break offset, then reshapes only the tail.
   - "Safe to break" is read from HarfBuzz's `HB_GLYPH_FLAG_UNSAFE_TO_BREAK`. An incomplete expression like `…+1` matches no lookup, so it carries no unsafe flags. When `=` is typed, Chrome reshapes only `1=`, and the TAG pass never sees the operands.
   - **Fix, verified:** prepend one "glue" lookup that matches every adjacent pair of raw expression glyphs with an identity substitution (§4.3). With it, the same typing sequences compute correctly in Chrome in all three editors, including mid-expression edits, guard cases and backspace.
   - The same stale result appears in a plain `<div>` when JS calls `textNode.appendData("=")`.
2. **Register all lookups under exactly one feature: `rlig` (VERIFIED, SOURCED).**
   - `rlig` survives `letter-spacing` != 0, `font-variant-ligatures: none`, `text-rendering: optimizeSpeed`, and vertical upright text in both browsers.
   - `calt` is turned off by Chrome for any letter-spacing (even `0.001px`), for `optimizeSpeed`, and for `no-contextual`. `liga`/`clig` are turned off by letter-spacing in both browsers. `calt`, `liga`, `clig` and `rclt` are all off in `text-orientation: upright`.
   - **Do not register the same lookups under several tags.** The prototype uses both `calt` and `rlig`. When the run's script resolves to Arabic, HarfBuzz's Arabic shaper puts `rlig` and `calt` in different stages, so the whole pipeline runs twice and the result is printed twice (`129+871=10001000`).
   - That doubling was VERIFIED in Chrome (Arabic text before the expression, even inside `<bdi dir=ltr>`), in Firefox (`lang=ar`), and with `hb-shape --script=arab`.
3. **Line wrapping inside an expression kills the result in Chrome but not in Firefox (VERIFIED, SOURCED).**
   - Chrome reshapes each line fragment separately at unsafe break points. Firefox breaks the already-shaped run without reshaping.
   - Natural break opportunities: none in `12345+678=`, but there is one **after ASCII `-` before a digit** (`1-2345678=` breaks at offset 2), in both browsers.
   - `overflow-wrap: anywhere|break-word` (the `<textarea>` default) and `word-break: break-all` allow a break between any two characters.
   - **Rule:** `white-space: pre` / `nowrap`, or `<textarea wrap=off>`, on every surface that shows expressions. Prefer U+2212 for minus.
4. **Shaping-context boundaries (VERIFIED, SOURCED).**
   - **Kept in both browsers:** spans that only change color, `position:relative`, `::first-letter` or `::first-line` color, JS-split text nodes, comments, `<wbr>`, soft hyphen.
   - **Split in both browsers:** inline padding, margin or border at an internal edge, `vertical-align`, a font change (bold or italic, even when synthetic, or a font-size change), `inline-block`, tab, characters missing from the font (fallback), bidi direction changes.
   - **Spaces:** both browsers shape across spaces when the space glyph appears in some GSUB lookup. The exception is Chrome `<canvas>`, which always splits at spaces.
   - **Rule:** each expression must be one unstyled text run in an LTR-isolated element (`dir=ltr` plus `unicode-bidi: isolate`), with every character it can contain present in `cmap`.
5. **Performance is fine for a demo but grows superlinearly.**
   - Laying out 1,000 random expressions (Chrome, Firefox): N20 prototype with 20-digit operands 175 ms / 204 ms; N50 946 ms / 1,108 ms; N100 3.66 s / 4.0 s.
   - The same fonts without GSUB: 3–16 ms.
   - One N100 keystroke: Chrome about 2–5 ms (forced full reshape of one 201-character line). Firefox's first edit in a 100-line textarea costs about 0.4–0.5 s. Live typing is cheap otherwise.
6. **Font loading: there is no OTS obstacle in either browser (VERIFIED, SOURCED).**
   - Chrome passes GSUB/GPOS/GDEF/COLR/CPAL through OTS unchanged.
   - Firefox release builds do not validate OTL tables at all (`gfx.downloadable_fonts.otl_validation = 0`).
   - All of these loaded and shaped in both browsers: 10,007 lookups, 65,107 glyphs with a 131 KB GSUB using Extension lookups, chain nesting depth 64, COLRv0 and COLRv1, as both TTF and WOFF2.
   - The real limit is HarfBuzz's nesting cap: at depth 65 the nested lookup is silently skipped. With Chrome's experimental HarfRust shaper the whole run renders empty.

---

## 1. Results matrix (Chrome 159 vs Firefox 151)

"OK" means the probe computation saw the whole expression. "split" means a shaping boundary was observed there.

| # | Condition | Chrome | Firefox | Evidence |
|---|---|---|---|---|
| 1 | Plain `129+871=` | OK | OK | VERIFIED `shots/segmentation-P-space-*.png` |
| 2 | 20,001-char run, one line | OK (one HarfBuzz call: the back-ripple reaches the first digit) | OK | VERIFIED `shots/space-heuristic-*.png`, `segmentation-long-*.png` |
| 3 | Spaces, font WITHOUT space in GSUB | split (by construction) | split | VERIFIED |
| 4 | Spaces, space glyph IN GSUB (calt/liga/clig/rlig/ccmp, or GPOS kern) | OK (shaped across) | OK | VERIFIED `shots/space-heuristic-*.png`, `space-len-*.png` |
| 5 | Same, `<canvas>` `fillText` | **split at every space** | OK | VERIFIED `shots/canvas-zoom.png`; SOURCED §3.1 |
| 6 | NBSP U+00A0 not in cmap | OK (space glyph substituted) | **split** | VERIFIED `shots/zoom-zw.png` |
| 7 | ZWSP U+200B | OK | **split** | VERIFIED `shots/zoom-zw.png` |
| 8 | ZWJ U+200D | **split** (around `+`) | OK | VERIFIED `shots/zoom-zw.png` |
| 9 | Soft hyphen, `<wbr>`, HTML comment, JS `splitText` | OK | OK | VERIFIED |
| 10 | Tab (`white-space:pre`) | split | split | VERIFIED |
| 11 | Character missing from font (`x`, U+00D7) | split (fallback) | split | VERIFIED |
| 12 | `<span>` same style / color / `position:relative` / `letter-spacing:0` | OK | OK | VERIFIED |
| 13 | `<span>` with padding, margin, or border on an internal edge; `vertical-align` | split | split | VERIFIED; SOURCED (Chrome) §3.2 |
| 14 | `<b>`, `<i>` (synthetic), font-size change, `inline-block` | split | split | VERIFIED |
| 15 | `::first-letter` / `::first-line` color | OK | OK | VERIFIED `shots/lines-both.png` |
| 16 | `dir=rtl` container | split (`=` is a separate RTL run, no result) | split | VERIFIED |
| 17 | Hebrew word before the expression (LTR paragraph) | **OK**: digits (level 2) and `=` (level 0), both LTR, shaped together | **split**, no result | VERIFIED `shots/zoom-zw.png`, `proto-both.png` |
| 18 | Arabic word before, no isolation | split, no result | split, no result | VERIFIED `shots/proto-both.png` |
| 19 | Arabic word before, expression in `<bdi dir=ltr>`, prototype (calt+rlig) | **result doubled** (script=Arab) | OK | VERIFIED `shots/proto-both.png` |
| 20 | `lang=ar` on the expression, prototype (calt+rlig) | OK | **result doubled** | VERIFIED `shots/proto-both.png`, `multi-both.png` |
| 21 | Devanagari / CJK / emoji word before | OK | OK | VERIFIED |
| 22 | `letter-spacing` != 0 (including 0.001px and -1px) | calt, liga, clig OFF | liga, clig OFF (calt stays on; 0.001px is ignored) | VERIFIED `shots/css-*.png`; SOURCED §3.3 |
| 23 | letter-spacing + `font-feature-settings: "calt" 1` | calt back ON | ON | VERIFIED |
| 24 | letter-spacing + `font-variant-ligatures: normal / contextual` | still OFF | liga still OFF | VERIFIED |
| 25 | `font-variant-ligatures: none` | calt, liga, clig OFF | calt, liga, clig OFF | VERIFIED |
| 26 | `font-variant-ligatures: no-contextual` | calt OFF | calt OFF | VERIFIED |
| 27 | `text-rendering: optimizeSpeed` | calt, liga, clig OFF | no effect | VERIFIED; SOURCED §3.3 |
| 28 | `text-rendering` geometricPrecision / optimizeLegibility, `font-kerning:none`, `tabular-nums`, `small-caps`, `uppercase`, `word-spacing`, `text-align: justify` | no effect | no effect | VERIFIED |
| 29 | `font-variant-position: super` | no effect | synthesized smaller glyphs, still computes | VERIFIED |
| 30 | `text-transform: full-width` | no effect (not applied) | **broken**: digits become U+FF1x, fallback font | VERIFIED |
| 31 | `writing-mode: vertical-rl` (sideways) | OK | OK | VERIFIED |
| 32 | `text-orientation: upright` | calt, liga, clig, rclt OFF; rlig, ccmp, locl, rvrn ON | same | VERIFIED `shots/css-*.png` |
| 33 | rlig / ccmp / locl / rvrn under any of the CSS above | ON (only `font-feature-settings: '<tag>' 0` disables) | ON | VERIFIED |
| 34 | Wrap inside the expression (break-all, overflow-wrap, textarea default) | **result lost** (each line reshaped) | result kept (moves to line 2 with `=`) | VERIFIED `shots/lines-both.png`; SOURCED §3.4 |
| 35 | `white-space: nowrap` / `pre`, `<textarea wrap=off>` | OK | OK | VERIFIED |
| 36 | Typing into textarea / input / contenteditable (prototype) | **no result** | OK | VERIFIED `shots/live-G.png` |
| 37 | Same with the glue lookup (§4.3) | OK, including mid-edits | OK | VERIFIED `shots/live-GR.png`, `edit-mid-chrome.png` |
| 38 | Caret, hit-testing, selection over the `=`+result cluster | one wide character; normal caret movement | same | VERIFIED §2.4 |
| 39 | Copy (`Selection.toString`) | source text only | source text only | VERIFIED |
| 40 | `<canvas>` / SVG `<text>` with prototype | OK | OK | VERIFIED `shots/canvas-both.png` |
| 41 | 3,000 / 10,007 lookups; 65,107 glyphs; nesting 64; COLRv0/v1; WOFF2 | load and shape | load and shape | VERIFIED §2.6 |
| 42 | Chain nesting depth 65+ | nested lookup skipped; with HarfRust (`--enable-blink-features=HarfRustShaping`) the text vanishes (width 0) | skipped | VERIFIED |

---

## 2. Experiments and results

### 2.1 Probe fonts (make the shaping context visible)

Built with `$BI/tools/build_probe.py`: 7-segment digits plus `+ - * / . ,`, `=`, a marker square, and decorated variants. One lookup set is registered under a chosen tag:

- **BACK** (Type 8, right-to-left): a ripple that starts at `=` and adds a notch (top right) to every operand glyph it reaches. If the first digit has a notch, the run was not split to the right of it.
- **FORWARD** (Type 6, left-to-right; the backtrack sees already-substituted output): the first glyph of a shaping context gets an **overline**, and every following glyph an **underline**. An overline in the middle of an expression marks a context boundary.
- **INSERT_CHAIN** (Type 6 calling Type 2): an `=` that the forward ripple reached gets 5 marker squares inserted, in the `=` cluster.

Probe feature code (generated; classes abbreviated):

```fea
@BASE   = [zero one two three four five six seven eight nine plus hyphen asterisk slash period comma];
@BASE_B = [zero.b one.b ... comma.b];
@PLAIN  = [@BASE space(optional) @BASE_B equal equal.b];   # expanded literally in the real file
@PLAIN_U = [<each @PLAIN glyph>.u];  @PLAIN_S = [<each @PLAIN glyph>.s];
lookup BACK { rsub @BASE' [equal @BASE_B] by @BASE_B; } BACK;
lookup TO_U { sub @PLAIN by @PLAIN_U; } TO_U;
lookup TO_S { sub @PLAIN by @PLAIN_S; } TO_S;
lookup FORWARD {
    sub [@PLAIN_U @PLAIN_S] @PLAIN' lookup TO_U;   # continuation
    sub @PLAIN' lookup TO_S;                       # context start
} FORWARD;
lookup INSERT_MARKERS {
    sub equal.u by equal.u marker marker marker marker marker;
    sub equal.b.u by equal.b.u marker marker marker marker marker;
} INSERT_MARKERS;
lookup INSERT_CHAIN { sub [equal.u equal.b.u]' lookup INSERT_MARKERS; } INSERT_CHAIN;
feature calt { script DFLT; language dflt; lookup BACK; lookup FORWARD; lookup INSERT_CHAIN;
               script latn; language dflt; lookup BACK; lookup FORWARD; lookup INSERT_CHAIN; } calt;
```

Variants in `$BI/fonts/`:
- `probe-{calt,liga,clig,rlig,ccmp,rclt,locl,rvrn}.ttf`: one tag each.
- `probe-*-space.ttf`: the space glyph is in the ripple.
- `probe-calt-space-kern.ttf`: adds a GPOS kern pair with space.
- `probe-multi.ttf`: the same lookups under rlig, ccmp, calt and locl.
- `probe-calt-zw.ttf`: zero-advance markers.
- `probe-colr0.ttf`, `probe-colr1.ttf`: COLR versions.
- Stress fonts: `stress-L{1000,3000,10000}`, `stress-G{30000,65000}`, `stress-N{1..100}` (nesting depth).
- Real prototype copies: `GlyphCalc-N{20,50,100}.{ttf,woff2}`, `GlyphCalc-N*-noGSUB.ttf`, and `GlyphCalc-N20-ripple.ttf` (prototype plus the glue lookup).

### 2.2 Run segmentation (Q1)

- Pages: `$BI/pages/segmentation-P-calt.html`, `segmentation-P-space.html`, `segmentation-long.html`, `space-heuristic.html`, `space-len.html`, `canvas.html`.
- Screenshots: `$BI/shots/segmentation-P-*-{chrome,firefox}.png`, `space-heuristic-*.png`, `space-len-*.png`, `zoom-zw.png`, `canvas-zoom.png`.

Results:

- **Whole expression = one run:** VERIFIED in both browsers, up to 20,001 characters on one line. There is no maximum run length.
- **Spaces:** in normal HTML layout, both browsers shape across spaces as soon as the space glyph appears in any GSUB lookup (any tag) or a GPOS lookup. Chrome canvas splits at every space even then: `<canvas>` uses Blink's word-by-word path, and `ComputeCanShapeWordByWord()` returns true when the canvas font has no typesetting features.
- The design's `<A><op><B>=` syntax contains no spaces, so this matters only for the CONFIRM step ("predecessor is space or nothing"). When the shaper splits at the space, CONFIRM sees "nothing", which the design also accepts.
- **Font fallback:** a character missing from the font always ends the context (both browsers). Firefox additionally splits at NBSP and ZWSP when they are missing from the font. Chrome substitutes the space glyph for NBSP and skips ZWSP. Chrome splits around ZWJ (emoji-sequence segmentation, INFERRED).
- **Element boundaries:** same-font spans are shaped across in both browsers.
  - Chrome breaks shaping at an open or close tag with non-zero inline padding, margin or border, or with a non-baseline `vertical-align`. This is CSS Text 3 §boundary-shaping (SOURCED §3.2). Firefox behaves the same (VERIFIED).
  - A left border at the *start* of the expression does not break anything, because nothing precedes it. A right border after `129` splits `129|+871=`.
- **Bidi:** an RTL paragraph, or Arabic/Hebrew before the expression without isolation, splits off `=` (bidi class ON) as a separate run in both browsers.
  - Chrome shapes adjacent items with the same *direction* together even across embedding levels. So in an LTR paragraph, `שלום 129+871=` still computes in Chrome, but not in Firefox.
  - When the preceding strong script is Arabic, Chrome passes `script=Arab` for the Common-script digits even inside `<bdi dir=ltr>`. This triggers HarfBuzz's Arabic shaper and the multi-stage duplication (§2.3).

### 2.3 Feature tags and CSS (Q3)

- Page: `$BI/pages/css.html` (35 CSS conditions × 8 tags); `$BI/pages/multi.html`.
- Screenshots: `$BI/shots/css-{chrome,firefox}.png`, `multi-both.png`, `proto-both.png`.
- Conclusions are in matrix rows 22–33.

| Tag | letter-spacing (Ch / Fx) | f-v-lig:none | no-contextual | optimizeSpeed (Ch) | upright vertical | per-tag `ffs 0` |
|---|---|---|---|---|---|---|
| calt | OFF / on | OFF | OFF | OFF | OFF | OFF |
| liga, clig | OFF / OFF | OFF | on | OFF | OFF | OFF |
| rclt | on / on | on | on | on | OFF | OFF |
| **rlig** | on / on | on | on | on | on | OFF |
| ccmp, locl, rvrn | on / on | on | on | on | on | OFF |

**Choose `rlig`:**
- It is always on and its documented purpose is "required". HarfBuzz applies it for all scripts (INFERRED: HarfBuzz default shaper feature list).
- `ccmp`, `locl` and `rvrn` were equally robust here. But `rvrn` is semantically a variations feature and runs in its own early stage. `ccmp`/`locl` are the right tags for different jobs, and other engines may treat them differently (see 02).

**Do not double-register:**
- `probe-multi.ttf` (the same lookups under rlig, ccmp, calt and locl) survives every CSS condition, including `font-feature-settings: 'rlig' 0, 'ccmp' 0`.
- But with `--script=arab` it inserts 15 markers instead of 5 (`hb-shape` and Firefox `lang=ar`). The prototype (calt+rlig) doubles its result in the same contexts.
- If redundancy is wanted anyway, every lookup must be idempotent: the final glyph alphabet must be disjoint from every lookup's input coverage. Not tested; INFERRED.

### 2.4 Line breaking and editing (Q2, Q4)

- Pages: `$BI/pages/lines.html`, `breaks.html` + `$BI/tools/breaks.js`, `edit.html`, `edit-control.html`, `live.html`.
- Screenshots: `$BI/shots/lines-both.png`, `edit-typed.png`, `select-both.png`, `live-G.png`, `live-GR.png`, `edit-mid-chrome.png`, `typing-visual-both.png`, `dom-update-both.png`, `harfrust.png`.

**Break opportunities** were measured with a zero-width box and per-character `Range` rects. The results are identical in Chrome and Firefox (VERIFIED):

| Text | Break before offset |
|---|---|
| `12345+678=`, `1−2345678=` (U+2212), `1‑2…` (U+2011), `1×2`, `1÷2`, `1*2`, `1/2`, `1:2`, `1^2`, `1%2`, `1.2`, `1,2`, `(1+2)*3=`, `12+3=45` | none |
| `1-2345678=` (ASCII hyphen-minus) | **2** (after `-`) |
| `1 + 2 =` | at every space |
| any text with `overflow-wrap:anywhere` or `word-break:break-all` | between every pair of characters (U+2011 and NBSP excepted) |

**Wrapped lines:**
- Chrome: when a line ends inside the expression, line 1 loses the BACK notches and line 2 starts a new context. `=` on line 2 has no result.
- Firefox: the result survives. The `=` cluster and all its glyphs move to line 2 intact.
- A cluster cannot be broken, so a long result overflows the line instead of wrapping.

**Caret, selection, hit-testing.** contenteditable, 28 px, `12345678=` plus 5 visible markers; the values are identical in both browsers:
- The `=` range is 100.8 px wide (6 glyphs × 16.8 px). Caret x before `=` is 149.4; after `=` it is 250.2 (after the markers).
- `caretPositionFromPoint`: the first half of the cluster maps to offset 8 (before `=`), the second half to offset 9.
- `Selection.modify("move","backward","character")` from the end gives 8, 7, 6, the same as a control font without GSUB. Real ArrowLeft in a textarea gives the same in both.
- Backspace at the end removes `=` and the whole result. The selection highlight covers the whole cluster.
- Zero-advance inserted glyphs (`probe-calt-zw.ttf`) all paint on top of each other at the `=` position and do not widen the cluster. Their ink overflows the caret area.
- Copy: `Selection.toString()` returns `12345678=`. The result is not text, so it cannot be copied, found with find-in-page, or read by screen readers (the last two INFERRED).
- (Harness note: WebDriver BiDi ArrowLeft into a Firefox contenteditable was a no-op even with a control font, so `selection.modify` was used there instead.)

**Live re-render while typing (prototype `GlyphCalc-N20`):**
- Real CDP/BiDi key events typing `99999999999999999999+1=`:
  - Chrome: no result in `<textarea>`, `<input>` or `contenteditable`.
  - Firefox: correct `100000000000000000000` in all three.
- `execCommand("insertText")` shows the same Chrome failure (`typing-visual-both.png`).
- In a plain `<div>`, `textNode.appendData("=")` fails in Chrome. Replacing the whole text (`textContent`, `.value`), appending a separate text node, or changing `font-size` afterwards all render correctly. A full reshape fixes it.
- `GlyphCalc-N20-ripple.ttf` (the prototype plus the glue lookup of §4.3) computes correctly in Chrome for:
  - live typing in all three editors;
  - `123+877=5`: guard, so no result (correct);
  - backspace after `=`;
  - inserting `8` into B mid-expression, giving `123+8877=9000`;
  - a second expression after a space (`…=1000 1+1=2`).
- Behaviour is unchanged under Chrome's experimental HarfRust shaper (`--enable-blink-features=HarfRustShaping`): `harfrust.png`.

### 2.5 Performance (Q5)

- Page: `$BI/pages/perf.html`, scripts `$BI/tools/perf.js`, `typing-perf2.js`, `typing-check.js`.
- Method: insert 1,000 `<div>`s, each holding a fresh random expression, and time `appendChild` plus a forced `offsetHeight`. Median of 5 trials after warm-up. Values are ms for 1,000 expressions.

| Font (lookups) | Operand digits | Chrome | Firefox |
|---|---|---|---|
| GlyphCalc-N20 (151) | 20 | 175 | 204 |
| GlyphCalc-N20 | 5 | 78 | 84 |
| GlyphCalc-N50 (211) | 50 | 946 | 1,108 |
| GlyphCalc-N100 (311) | 100 | 3,655 | 4,013 |
| N20 without GSUB | 20 | 3 | 5 |
| N100 without GSUB | 100 | 7 | 16 |
| Probe (3 lookups) | 20 | 8 | 10 |

- Cost per expression is about 0.18 ms at 20 digits, 0.95 ms at 50 and 3.7 ms at 100: superlinear, as expected from about N passes over a run of length about 2N. `hb-shape` alone gives the same order (N100: about 7 ms per expression including process I/O).
- Keystrokes:
  - Chrome: typing `=` after a 100-digit `A+B` costs about 1.8 ms, and a full `value` replacement 4.8 ms.
  - Firefox: about 7–8 ms.
  - Firefox's first keystroke in a textarea or contenteditable holding 100 lines of N100 expressions costs 413–497 ms. Later keystrokes have a median of 4 ms. The cause (the whole text run is reshaped on the first edit) is INFERRED.
  - Chrome stays under 1.5 ms there. That it reuses unchanged lines is INFERRED from §3.2.
- **Rule:** keep each expression in its own block (one line per element) for large documents. Budget about 4 ms per 100-digit expression per layout.

### 2.6 Font loading and OTS (Q6)

- Page: `$BI/pages/load.html` + `$BI/tools/load.js` (FontFace API `load()`, then width measurement to prove GSUB survived).
- Results in both browsers, VERIFIED:
  - `status: "loaded"`, and GSUB applied (10-glyph width), for 1,007 / 3,007 / 10,007 lookups, 30,107 and 65,107 glyphs (GSUB 131 KB, 17 Extension subtables), TTF and WOFF2.
  - COLRv0 ghost digits (prototype) and COLRv1 `PaintGlyph`+`PaintSolid` render in both (`shots/colr-both.png`, `load-*.png`).
  - Nesting: depth 64 works and depth 65 or more is silently skipped (HarfBuzz `HB_MAX_NESTING_LEVEL`). Under HarfRust, depth 65 or more renders nothing.
- **Chrome** (SOURCED: `web_font_decoder.cc` `BlinkOTSContext::GetTableAction`): returns `TABLE_ACTION_PASSTHRU` for CBDT, CBLC, COLR, CPAL, CFF2, sbix, STAT, the variation tables, and **GDEF, GPOS, GSUB**, with the comment "Let HarfBuzz handle how to deal with broken tables." OTS therefore never inspects the arithmetic tables.
- **Firefox** (SOURCED: `StaticPrefList.yaml`): `gfx.downloadable_fonts.otl_validation` is 0 in RELEASE_OR_BETA ("no validation") and 1 in Nightly ("validate … but drop table without rejecting font"). A Nightly user could lose GSUB on a validation error without the font failing (INFERRED). Nightly was not tested.
- **OTS hard limits** (SOURCED, `src/ots.h`): `OTS_MAX_DECOMPRESSED_FILE_SIZE 300 * 1024 * 1024` and `OTS_MAX_DECOMPRESSED_TABLE_SIZE 150 * 1024 * 1024` (WOFF2), plus 1 GiB raw. Tables OTS does not know are dropped (`TABLE_ACTION_DROP`, `src/ots.cc`). Format limits remain: 65,535 glyphs and lookups.
- **font-display:** Chrome printed the console intervention "Slow network is detected … Fallback font will be used while loading" (chromestatus 5636954674692096). On slow connections Chrome shortens the `font-display: block` period, so raw `129+871=` may flash without a result. Delayed fonts (0–4 s, swap or block) still rendered correctly after loading (`shots/delay-*.png`).

### 2.7 Other degradations (Q7)

- **No separate digit runs:** Chrome does not shape digits separately from operators (VERIFIED: the ripple crosses `+`, `=`, `.`, `,`, `*`, `/`).
- **Neutral or no effect:**
  - `font-variant-numeric: tabular-nums` (adds `tnum`, harmless unless the font defines it).
  - Synthetic bold and italic of the whole expression. Only a style change *inside* it splits the context.
- **Firefox `text-transform: full-width`:** breaks the computation (matrix row 30).
- **Vertical text:** the prototype's zero-width blanks get a default vertical advance of about 1 em without `vmtx`, which pushes the result about 21 em down (INFERRED from the empty screenshot; `hb-shape --direction=ttb` computes correctly). Add `vhea`/`vmtx` with zero advance for internal glyphs if vertical text matters.
- **Inputs:** `<input type=password>` and `-webkit-text-security` render bullets, so nothing is computed. `type=number` rejects `=` (INFERRED). Use `type=text` with `inputmode="text"` and `autocomplete=off spellcheck=false autocorrect=off autocapitalize=off`.

---

## 3. Source citations (SOURCED)

### 3.1 Chrome word-by-word heuristic (canvas / legacy path)

- `third_party/blink/renderer/platform/fonts/shaping/harfbuzz_face.cc`, `HarfBuzzFace::HasSpaceInLigaturesOrKerning`: for every lookup it runs `ot_layout_lookup_collect_glyphs(face, tag, i, glyphs…)` and checks `set_has(glyphs, space)`. GPOS is checked only when `features.Has(TypesettingFeature::kKerning)`, and GSUB only when `kLigatures` is set. https://github.com/chromium/chromium/blob/0d7bfd0800fb6dd28581087badfca5df1f193d00/third_party/blink/renderer/platform/fonts/shaping/harfbuzz_face.cc#L616-L690
- `platform/fonts/font_fallback_list.cc`, `ComputeCanShapeWordByWord`: `if (font_description.GetTypesettingFeatures().empty()) { return true; }` … `return !platform_data.HasSpaceInLigaturesOrKerning(features);` (L300–L314). This is why canvas splits at spaces even when the font uses the space glyph.
- LayoutNG normal text does not use this path. It shapes whole item ranges in `InlineNode::ShapeText` (§3.2).

### 3.2 Chrome shaping across elements, reuse, ShapeCache

`core/layout/inline/inline_node.cc` at the same sha:
- **`ShouldBreakShapingBeforeBox` / `ShouldBreakShapingAfterBox`** (L500–L532): `(style.MayHavePadding() && !style.PaddingInlineStart().IsZero()) || (style.MayHaveMargin() && …) || style.BorderInlineStartWidth() || style.VerticalAlign() != EVerticalAlign::kBaseline` → break. The source comment links https://drafts.csswg.org/css-text-3/#boundary-shaping.
- **`ShouldBreakShapingBeforeText`** (L479–L498): breaks on a font change, `item.Direction() != start_direction`, or `!item.EqualsRunSegment(start_item)` (script/orientation segment).
- **Shaping loop** (around L1650–L1690):
  - "Do not shape across control characters (line breaks, zero width spaces, etc)";
  - "Break shaping at ZWNJ so that it prevents kerning".
  - Empirically, ZWSP did not split in Chrome 159 HTML layout; that comment may refer to a different item type.
- **`ReusingTextShaper`** (L153+, "re-uses existing shape results for items that haven't changed"):
  - `CopyItemBefore()` reuses `item.shape_result_->SubRange(start_offset, safe_end_offset)`, where `safe_end_offset = GetLastSafeToReuse(...)`, i.e. `CachedPreviousSafeToBreakOffset(end_offset - skip)` (L905–L960).
  - The only protection is "To handle kerning, e.g. "AV", we should not reuse last glyph" (crbug.com/1129710).
  - This is the mechanism of finding 0.1.
- **NG ShapeCache:** `InlineNode::IsNGShapeCacheAllowed` (L1477+) caches shapes keyed by text, locale, font features and direction. It is deterministic and harmless.
- **Safe-to-break source:** `platform/fonts/shaping/shape_result.cc` L1527–L1533: "The HB_GLYPH_FLAG_UNSAFE_TO_BREAK flag is set for all glyphs in a given cluster…", `return (flags & HB_GLYPH_FLAG_UNSAFE_TO_BREAK) ? SafeToBreak::kUnsafe : SafeToBreak::kSafe;`

### 3.3 Chrome letter-spacing and text-rendering

`platform/fonts/shaping/font_features.cc` (around L52–L88):

```cpp
bool default_is_off = description.TextRendering() == TextRenderingMode::kOptimizeSpeed;
bool letter_spacing = description.LetterSpacing() != 0;
if (letter_spacing || (common == disabled || (common == normal && default_is_off))) { no_liga; no_clig; }
if (letter_spacing || (contextual == disabled || (contextual == normal && default_is_off))) { no_calt; }
```

Gecko `gfx/thebes/gfxFont.cpp` (around L670–L700): `disableOptionalLigatures` adds `liga`, `clig`, `dlig` and `hlig` = 0 (not `calt`). It is applied "if non-zero letter-spacing is in effect". Low-level `font-feature-settings` tags "come last and therefore take precedence".
https://github.com/mozilla-firefox/firefox/blob/a7e2219c438f305ad65f3a031d2b8b63f5e55a9c/gfx/thebes/gfxFont.cpp

### 3.4 Chrome line breaking reshapes at unsafe boundaries

`platform/fonts/shaping/shaping_line_breaker.cc` (around L530–L545): "If the previous valid break opportunity is not at a safe-to-break boundary reshape between the safe-to-break offset and the valid break offset". Also L290–L311: the line start is reshaped from the break to the next safe-to-break offset.

### 3.5 Gecko word cache

`gfx/thebes/gfxFont.cpp`:
- **`gfxFont::SplitAndInitTextRun`** (around L3917–L4060): "If spaces can participate in shaping … need to shape without using the word cache which segments textruns on space boundaries": `if (canParticipate) { if (aRunLength > wordCacheCharLimit || HasSpaces(...)) return ShapeTextWithoutWordCache(...) }`.
- **Word boundaries:** `IsBoundarySpace` is `' '` or `0x00A0`, plus `gfxFontGroup::IsInvalidChar`. Words longer than `wordCacheCharLimit` are shaped "directly into the textrun".
- **`SpaceMayParticipateInShaping`** (L1650+) and `CheckForFeaturesInvolvingSpace` (L1471+) check GSUB lookups per script, and non-kerning GPOS.
- **Prefs** (`modules/libpref/init/StaticPrefList.yaml`): `gfx.font_rendering.wordcache.charlimit` = 32 and `…wordcache.maxentries` = 10000.

### 3.6 OTS

- `src/ots.cc` `GetTableAction`: default action is `TABLE_ACTION_DROP` unless the tag is in `supported_tables` (which includes GDEF, GPOS, GSUB, CPAL and COLR).
- `TABLE_ACTION_SANITIZE_SOFT` path: "We're dropping the table (having reported whatever errors we found), but do not return failure".
- `src/ots.h`: `OTS_MAX_DECOMPRESSED_FILE_SIZE 300 * 1024 * 1024`, `OTS_MAX_DECOMPRESSED_TABLE_SIZE 150 * 1024 * 1024`.
- https://github.com/khaledhosny/ots/blob/a87547d323c6a1db59ea061d27ce61b0d4a95324/src/ots.cc
- Chrome bypasses all of this for the layout tables (§2.6).

### 3.7 HarfRust in Chrome

`platform/runtime_enabled_features.json5`: `name: "HarfRustShaping", status: "test"` (crbug.com/427409139), so it is not enabled in stable Chrome 159. Shaping code already calls through `hb_shim::` with `IsHarfRustEnabled()`. Re-test if that status changes.

---

## 4. Rules the final font and demo must follow

### 4.1 Font

1. Put every lookup in exactly **one** feature, `rlig`, for scripts DFLT and latn. Never duplicate it under calt, ccmp or locl: that runs twice under the Arabic shaper.
2. Include in `cmap` every character an expression or its neighbourhood may contain: digits, operators, `=`, space, and **U+00A0** (map it to the space glyph; Firefox otherwise falls back and splits there). Map U+2212 to the minus glyph and accept it as an operator.
3. Prepend the **glue lookup** (§4.3) so that incomplete expressions carry `UNSAFE_TO_BREAK` flags. Without it, Chrome never computes while the user types.
4. Keep chain nesting depth at 64 or less (keep it shallow; HarfRust drops the whole run beyond that).
5. Internal and blank glyphs: zero horizontal advance. If vertical text matters, add `vmtx` with zero vertical advance.
6. Inserted result glyphs may be visible and advancing; caret, selection and hit-testing treat them as part of `=` in both browsers. Avoid zero-advance glyphs with ink, since they overprint.
7. Size is not a constraint for browsers: ≤65,535 glyphs, ≤65,535 lookups, WOFF2 is fine, and COLRv0/v1 are fine.

### 4.2 Demo page

1. Expression containers: `dir="ltr"`, `unicode-bidi: isolate`, `white-space: pre` (or `nowrap`), `overflow-wrap: normal`, `word-break: normal`, `letter-spacing: normal`, `text-transform: none`, and `font-feature-settings` that never mentions `rlig`. For `<textarea>`, use `wrap="off"`.
2. No inline padding, margin, border or `vertical-align` inside an expression. No font, weight or size change inside it. Highlighting must use color, background or `text-decoration` only.
3. Load the font with `<link rel=preload as=font type=font/woff2 crossorigin>` and `font-display: block`. Gate the UI on `document.fonts.load('1em GlyphCalc', '0=')`.
4. One expression per block element for large documents. Budget about 4 ms layout per 100-digit expression.
5. Do not rely on copy/paste, find-in-page or screen readers for the result. If needed, provide an `aria-live` text mirror computed in JS.
6. Test matrix for CI screenshots: rows 1, 17–20, 22, 25, 27, 32, 34, 36 and 37 above.

### 4.3 Glue lookup (verified fix for Chrome live typing)

```fea
@RAW = [zero one two three four five six seven eight nine plus hyphen period comma equal];  # all raw expression glyphs, no space
lookup IDENT { sub zero by zero; sub one by one; ... sub equal by equal; } IDENT;   # identity single substitution
lookup GLUE  { sub @RAW @RAW' lookup IDENT; } GLUE;   # matches every adjacent pair => HarfBuzz sets UNSAFE_TO_BREAK
feature rlig { lookup GLUE; ...pipeline lookups... } rlig;   # GLUE must be the first lookup index
```

With the glue lookup, `hb-shape --show-flags` on `129+871` shows `#1` (`UNSAFE_TO_BREAK`) on every glyph after the first; the original prototype shows none. Space is deliberately excluded, so that separate expressions stay independently reusable.

---

## 5. Reproduction

```sh
BI=/private/tmp/claude-501/s/953631655332/scratchpad/browser-integration
cd $BI
python3.12 tools/build_probe.py fonts/probe-rlig.ttf --family "Probe rlig" --tag rlig [--space] [--zero-width-markers]
python3.12 tools/build_stress.py lookups fonts/stress-L3000.ttf 3000 3    # also: glyphs <out> 65000 ; nest <out> 65
python3.12 tools/make_pages.py                                            # segmentation-*.html, css.html, lines.html
python3.12 tools/delay_server.py &                                        # http://127.0.0.1:8766, /slow/<ms>/ prefix delays
node tools/drive.mjs --browser chrome|firefox --url http://127.0.0.1:8766/pages/css.html \
     --shot shots/css-chrome.png --width 1250 --height 1450
node tools/drive.mjs --browser chrome --url "http://127.0.0.1:8766/pages/live.html?font=G#area" \
     --eval tools/focus.js --type "99999999999999999999+1=" --shot shots/live-G-area-chrome.png   # real key events
node tools/drive.mjs --browser firefox --url http://127.0.0.1:8766/pages/perf.html --eval tools/perf.js
node tools/drive.mjs --browser chrome --flags "--enable-blink-features=HarfRustShaping" --url ... # HarfRust
hb-shape fonts/probe-multi.ttf '12+3=' --script=arab --direction=ltr    # 15 markers: multi-stage duplication
```

`tools/drive.mjs` is a dependency-free Node 24 driver. It uses CDP for Chrome and WebDriver BiDi for Firefox, with `--remote-debugging-port=0` and fresh profiles. Options:
- `--eval` / `--eval2`: run JS before and after typing;
- `--type`: real key events (`\b` Backspace, `\u2190` ArrowLeft);
- `--shot`: screenshot;
- `--flags`: extra Chrome flags;
- `--prefs`: Firefox prefs.

Methodological note: an early run used random fixed debugging ports. Two parallel Chrome instances collided, and that produced a false "Chrome splits at spaces" screenshot. The driver now uses port 0, and all results above come from the fixed driver.

## 6. Open items

- Firefox Nightly with `otl_validation=1` was not tested.
- Android Chrome and soft keyboards (IME composition can reshape differently) were not tested.
- Chrome canvas could be used for a JS-free "render the font to an image" path. It works for space-free expressions (VERIFIED, row 40).
