# 02: Shaping engines other than HarfBuzz (CoreText/Safari, DirectWrite, others)

Track owner: coretext-dwrite research agent. Date: 2026-12-23.
Environment: macOS 14.6.1 (23G93), Safari 17.6 (WebKit 605.1.15), Swift 5 (`/usr/bin/swiftc`),
Python 3.12 + fontTools 4.53.1 (feaLib), HarfBuzz `hb-shape` 14.2.1 for comparison.

Evidence labels:
- **VERIFIED**: tested here, with the command and the font given below.
- **SOURCED**: comes from a linked source.
- **INFERRED**: my reasoning, not tested.

---

## 0. Decision summary (most important first)

1. **VERIFIED. CoreText matches HarfBuzz on every GSUB semantic the baseline design needs.**
   - Type 8 lookahead sees output from the same pass (tested up to 5,000 glyphs).
   - Type 6 backtrack sees output from the same pass (tested up to 5,000 glyphs).
   - An `ignore` rule stops later rules and later subtables.
   - Type 2 inserts 21, 101, 255, 256 and 1000 glyphs.
   - 120 and 650 lookups run in LookupList order.
   - calt and liga lookups are merged and run by lookup index, not by the order they are referenced.
   - Inline class-to-class rules work.
   - Extension (Type 7) wrapping works.
   - 600 rules in one subtable work.
   - Fonts with only a DFLT script, only a latn script, or both all work.

   Of 43 asserted cases, CoreText passes 42 and HarfBuzz passes 43. The only CoreText failure is the deliberate 20,000-glyph insertion stress test (see item 7). Across all 66 cases, including 23 info probes, CoreText and HarfBuzz give identical glyphs in 65. Safari 17.6 matches the CoreText CLI on every case (measured by width). **AAT `morx` is not needed to make the design work on Apple platforms.**
2. **VERIFIED. Do not ship `morx` next to GSUB.** If a font has a `morx` table, CoreText and HarfBuzz 14.2.1 both ignore GSUB completely. This holds for horizontal text, and the font in our test even had a GSUB rule on a different glyph. HarfBuzz's code agrees (SOURCED): `apply_morx = has morx && (horizontal || !has GSUB)`. A `morx` table would therefore replace the GSUB machine in Safari, in Chrome's HarfBuzz and in every other HarfBuzz app. The only engine left on GSUB would be DirectWrite.
3. **VERIFIED. Safari breaks the shaping context at U+0020 SPACE.**
   - A rule that looks across a space applies in the CoreText CLI and in HarfBuzz, but not in Safari. This holds even with `text-rendering: optimizeLegibility`.
   - U+00A0 NO-BREAK SPACE keeps the context.
   - Canvas `measureText` keeps the context.

   Design consequence: the expression must not contain spaces. In Safari, "preceded by a space" looks the same as "start of run". The CONFIRM rule already treats those two cases the same way, so it stays correct.
4. **VERIFIED. Line wrapping breaks the context.** This happens in Safari, in CoreText `CTFramesetter`, and in AppKit TextKit 1 (the TextEdit stack). Each line after the first is reshaped on its own. In web pages, use `white-space: nowrap` on calculator text.
5. **VERIFIED. In Safari, CSS can switch calt off. The required features cannot be switched off this way.**
   - These turn `calt` (and `liga`/`clig`) off: `font-variant-ligatures: none`, `font-variant-ligatures: no-contextual` (calt only), and `text-rendering: optimizeSpeed`.
   - `letter-spacing` turns off `liga` and `clig`, but not `calt`.
   - None of these touch `rlig`, `rclt`, `ccmp`, `locl` or `rvrn`.

   Workaround: register the calculator lookups under **`rclt`** (or `rlig`) in addition to, or instead of, `calt`. Both engines merge rclt and rlig into the same stage as calt (VERIFIED).
6. **VERIFIED. CoreText has a hard cutoff at 10,240 UTF-16 units.**
   - If the attributed string given to a default `CTTypesetter`, `CTLine` or `CTFramesetter` is longer than 10,240 code units, CoreText applies no GSUB at all. That includes Type 1 lookups, and it holds even when the long text is split into paragraphs inside one framesetter.
   - `kCTTypesetterOptionAllowUnboundedLayout = true` removes the cutoff.
   - Safari is not affected (12,001-character runs were shaped), and neither is TextKit 1.
   - Only native apps that call CoreText directly on huge strings are at risk.
7. **VERIFIED. CoreText has a glyph-growth limit of 128 × the input length, and crossing it silently stops all GSUB.**
   - The limit is 128 × L, where L is the number of input characters. The abacus agent measured this independently with `hb-shape --shaper=coretext`.
   - The step that crosses the limit is still applied, but **every later lookup is skipped**. That includes non-Type-2 lookups, so raw intermediate glyphs come out and nothing reports an error.
   - What counts is the **largest intermediate glyph count** at any stage, not the final count. With a short input this limit is small: `1+1=` allows only 512 glyphs.
   - Padding operands to a fixed N with Type 2 breaks short inputs once L + padding + slots > 128 × L. HarfBuzz has no such limit in these tests. Safari behaves like CoreText.
8. **VERIFIED. In RTL paragraphs, bidi splits the expression into separate runs and the calculation fails.** Wrapping the expression in LRI…PDI (U+2066…U+2069) fixes it in CoreText.
9. **DirectWrite** (native Windows apps and Word; Chrome, Edge and Firefox use HarfBuzz) is covered in §6. It ignores `morx`, so GSUB is the only option for DirectWrite anyway.

---

## 1. Method

- Each test font isolates one semantic. All fonts share one glyph order:
  - `.notdef`, a–z, the digits, `plus`, `equal` and `space` are in the cmap;
  - `s1`…`s700` and `morxonly` are not in the cmap and can only be reached through GSUB;
  - every glyph has a **unique advance of 100 + glyph id** units.
- CoreText results come from `ctshape.swift`. It builds a `CTLine` from an `NSAttributedString`, reads the glyphs of each `CTRun`, and gets glyph names with `CGFont.name(for:)` (the font has a post table with names). It also prints the font of each run, so any font fallback would show up.
- HarfBuzz results come from `hb-shape --no-positions --no-clusters`.
- Safari results come from a page served by a local Python HTTP server.
  - The page loads each font with the `FontFace` API and measures `getBoundingClientRect().width` at 1000 px, where 1 unit = 1 px. It does this for 7 CSS variants and also with canvas `measureText`.
  - It POSTs the numbers back to the server. Because every advance is unique, the width tells us which result Safari produced: the CoreText CLI result (`CT`), the HarfBuzz result (`HB`), or plain cmap glyphs with no GSUB (`raw`). Tolerance is max(0.4 px, 1e-4 × width).
  - Safari was not running before the tests. The harness closed only its own tabs (`osascript ... close tabs whose URL contains localhost:<port>`) and then quit Safari, so no windows were left open.
- Harness location: `/Users/miri/Desktop/apps/font-calculator/research/02-coretext-directwrite-harness/`. It holds `build_fonts.py`, `run_tests.py`, `ctshape.swift`, `safari_test.py`, `safari_extra.py`, `unbounded_probe.swift` and `textkit_probe.swift`.

### Commands
```sh
cd research/02-coretext-directwrite-harness
python3.12 build_fonts.py                       # writes fonts/*.ttf
swiftc -O ctshape.swift -o ctshape              # CoreText CLI shaper
python3.12 run_tests.py > results_table.md      # CoreText vs HarfBuzz matrix (+ results.json)
python3.12 safari_test.py                       # Safari width-based check of every case x CSS variant
python3.12 safari_extra.py                      # Safari: >10240 chars, context across spaces, wrapped lines
swiftc -O unbounded_probe.swift -o unbounded_probe && ./unbounded_probe fonts/TRsub.ttf
swiftc -O textkit_probe.swift -o textkit_probe && ./textkit_probe fonts/TRsub.ttf
./ctshape fonts/TRsub.ttf 'a{120}b' --unescape  # ad-hoc; also --features calt=0, --tracking 5, --split-color N
```
`safari_test.py` uses port 18931 and `safari_extra.py` uses 18932, because 8765 was already taken on this machine.

---

## 2. Test fonts (feaLib source)

All fonts start with `languagesystem DFLT dflt; languagesystem latn dflt;`, except the script probes.

```fea
# (a) TRsub: Type 8 ripple, R->L; lookahead must see substituted glyphs
lookup RIPPLE_RTL { reversesub a' [b c] by c; } RIPPLE_RTL;
feature calt { lookup RIPPLE_RTL; } calt;

# (b) TChainFwd: Type 6 ripple, L->R; backtrack must see substituted glyphs
lookup TO_C { sub a by c; } TO_C;
lookup RIPPLE_LTR { sub [b c] a' lookup TO_C; } RIPPLE_LTR;
feature calt { lookup RIPPLE_LTR; } calt;

# (c) TIgnore
lookup IGNORE_SAME_SUBTABLE { ignore sub z a'; sub a' by c; } IGNORE_SAME_SUBTABLE;
lookup IGNORE_SEPARATE_SUBTABLE { ignore sub y e'; subtable; sub e' by f; } IGNORE_SEPARATE_SUBTABLE;
feature calt { lookup IGNORE_SAME_SUBTABLE; lookup IGNORE_SEPARATE_SUBTABLE; } calt;

# (d) TMulti: e->f*21, g->f*101, h->f*255, i->f*256, j->f*1000, plus Type 2 called from a chain rule
lookup EXPAND { sub e by f f f ... ; sub g by f ... ; ... } EXPAND;     # generated
lookup EXPAND_IN_CONTEXT_INNER { sub k by k m m m; } EXPAND_IN_CONTEXT_INNER;
lookup EXPAND_IN_CONTEXT { sub x k' lookup EXPAND_IN_CONTEXT_INNER; } EXPAND_IN_CONTEXT;
lookup AFTER_EXPAND { sub b f' by c; sub c f' by c; } AFTER_EXPAND;    # ripple over inserted glyphs

# (e) TOrder120 / TOrder650: STEPk { sub s(k-1) by s(k); } (s0 = a), all referenced in calt
lookup ORDER_X { sub q by r; } ORDER_X;      # defined first (lower index)...
lookup ORDER_Y { sub p by q; } ORDER_Y;
feature calt { ... lookup ORDER_Y; lookup ORDER_X; ... } calt;   # ...but referenced second
lookup PAIR1_CALT { sub d by e; } PAIR1_CALT;  lookup PAIR1_LIGA { sub b by d; } PAIR1_LIGA;
lookup PAIR2_LIGA { sub u by v; } PAIR2_LIGA;  lookup PAIR2_CALT { sub t by u; } PAIR2_CALT;
# feaLib keeps the reference order in FeatureRecord.LookupListIndex ([.., 121, 120, ..]), so the test is meaningful.

# (f) TInline
lookup INLINE_CLASS { sub [x y] [a e]' [z w] by [c f]; } INLINE_CLASS;

# TFeatures: one probe per feature tag (calt a, rlig b, ccmp d, liga e, clig f, rclt g, dlig h, locl i,
#   salt k, ss01 l, rvrn m, kern n, init o, isol p, frac q, pnum r, tnum t, onum u, zero v, swsh w)
lookup PROBE_calt { sub a by s1; } PROBE_calt;  feature calt { lookup PROBE_calt; } calt;   # etc.

# TScriptDflt / TScriptLatn / TScriptBoth: only the language systems differ
lookup SCRIPT_PROBE { sub [a one plus] by [s1 s2 s3]; } SCRIPT_PROBE;

# TMorxPrec: GSUB calt a->c plus morx noncontextual a->morxonly
# TMorxOnly: morx only.  TMorxPlusOther: morx a->morxonly, GSUB calt b->c
# TExtension: RIPPLE_RTL and a Type 6 ripple, re-wrapped as LookupType 7 (verified in the raw bytes;
#   feaLib ignores `useExtension` unless offsets overflow, so build_fonts.wrap_lookups_in_extension forces it)
# TManyRules: lookup PRE { sub a by s599; }  lookup MANY_RULES { sub s1 b' by d; ... sub s599 b' by c; ... sub s600 b' by d; }
# TSpaceCtx: sub b space a' by c;   reversesub d' space [e f] by f;
# TDigitRipple: reversesub [one plus]' [equal s9] by s9;
# TStages: for F in ccmp rvrn locl rlig rclt liga kern clig, two pairs of lookups that tell
#   "same stage, merged by lookup index" apart from "F runs in its own earlier or later stage"
# TSkip: lookup SKIP_TWO { ignore sub a' a'; sub a' by c; }  lookup MULTI_INPUT { sub e' lookup TO_C e'; sub e' by f; }
# TMultiFeature: lookup NOT_IDEMPOTENT { sub a by b; sub b by c; sub c by d; } referenced by calt, rclt and rlig
```
TSpaceCtx, TDigitRipple, TStages, TSkip and TMultiFeature were built with one-off calls to
`build_fonts.build_font(name, LANGSYS + fea)`, using exactly the fea above. The other fonts come from `build_fonts.py main()`.

---

## 3. The CoreText shaper (`ctshape.swift`)

The full source is in the harness directory. These are the parts that matter:

```swift
let fontDescriptor = CTFontManagerCreateFontDescriptorFromData(fontData as CFData)   // not registered system-wide
let coreTextFont = CTFontCreateWithFontDescriptor(finalDescriptor, pointSize, nil)   // optional kCTFontFeatureSettingsAttribute
let attributedText = NSMutableAttributedString(string: text, attributes: [kCTFontAttributeName: coreTextFont])
let typesetLine = CTLineCreateWithAttributedString(attributedText)
for glyphRun in CTLineGetGlyphRuns(typesetLine) as! [CTRun] {
    CTRunGetGlyphs(glyphRun, CFRange(location: 0, length: glyphCount), &glyphIdentifiers)
    let glyphName = graphicsFont.name(for: glyphIdentifier)     // CGFont from CTFontCopyGraphicsFont
    // run font = CTRunGetAttributes(glyphRun)[kCTFontAttributeName] -> exposes fallback
}
```
Output uses run-length encoding, for example `[c*120|b]`, followed by one `# run font=... glyphs=N` line per run.

---

## 4. Results matrix

`CT` = CoreText CLI, `HB` = hb-shape 14.2.1, `Safari` = default CSS, decoded from the measured width. Glyph lists are written `x;y` rather than `x|y`.

| id | semantic | input | expected | CT | HB | Safari |
|---|---|---|---|---|---|---|
| a1–a4 | Type 8 lookahead sees same-pass output, N = 1/101/1000/5000 | `a{N}b` | `c*N;b` | PASS | PASS | = CT |
| a5 | Type 8, chain broken by x | `aaxab` | `a*2;x;c;b` | PASS | PASS | = CT |
| a6 | calt explicitly off | `aab` | `a*2;b` | PASS | PASS | n/a |
| a7 | calt with `kCTTrackingAttributeName` = 5 | `aab` | `c*2;b` | PASS | PASS | n/a |
| b1–b3 | Type 6 backtrack sees same-pass output, N = 101/1000/5000 | `ba{N}` | `b;c*N` | PASS | PASS | = CT |
| b4 | Type 6, no trigger | `xaa` | unchanged | PASS | PASS | = CT |
| c1/c2 | `ignore` in the same lookup blocks / passes | `za`, `xa` | `z;a`, `x;c` | PASS | PASS | = CT |
| c3/c4 | `ignore` in an earlier subtable blocks / passes | `ye`, `xe` | `y;e`, `x;f` | PASS | PASS | = CT |
| d1–d5 | Type 2 inserts 21/101/255/256/1000 glyphs | `e`,`g`,`h`,`i`,`j` | `f*K` | PASS | PASS | = CT |
| d6 | 20 × (1000-glyph Type 2) | `j{20}` | `f*20000` | **FAIL**: `f*3000;j*17` | PASS | = CT (truncated) |
| d7/d8 | Type 2 called from a chain rule, with / without context | `xk`, `yk` | `x;k;m*3`, `y;k` | PASS | PASS | = CT |
| d9 | later lookup ripples over inserted glyphs | `bg` | `b;c*101` | PASS | PASS | = CT |
| e1/e2 | 120 / 650 chained lookups in one feature | `a` | `s120` / `s650` | PASS | PASS | = CT |
| e3 | LookupList order wins over feature-reference order | `p` | `q` | PASS | PASS | = CT |
| e4/e5 | calt and liga lookups merged, run by index | `b`, `t` | `d`, `u` | PASS | PASS | = CT |
| f1–f3 | inline class-to-class in a chain rule | `xaz`,`yew`,`xa` | `x;c;z`,`y;f;w`,`x;a` | PASS | PASS | = CT |
| h1–h7 | DFLT-only / latn-only / both; letters, digits-only, mixed | `a`,`1+1`,`a1` | substituted | PASS | PASS | = CT |
| i1 | morx a→morxonly + GSUB a→c | `a` | n/a | `morxonly` | `morxonly` | = CT |
| i3 | morx a→morxonly + GSUB b→c | `ab` | n/a | `morxonly;b` (**GSUB ignored**) | same | = CT |
| j1/j2 | Type 8 / Type 6 inside Extension (Type 7), N = 200 | | | PASS | PASS | = CT |
| k1 | 600 rules in one Format 1 chain subtable; the 599th fires | `ab` | `s599;c` | PASS | PASS | = CT |

Further probes, all VERIFIED:

| probe | CoreText | HarfBuzz | Safari |
|---|---|---|---|
| Features applied by default, GSUB only (TFeatures) | calt, rlig, ccmp, liga, clig, rclt, locl, rvrn, **kern** (GSUB lookups under `kern` are applied!) | identical | identical |
| Not applied by default | dlig, salt, ss01, init, isol, frac, pnum, tnum, onum, zero, swsh | identical | identical |
| Stages (TStages) | rvrn runs in an earlier stage; ccmp, locl, rlig, rclt, liga, clig, kern and calt are merged and run by lookup index | identical | n/a |
| Where the next match starts (TSkip) | after an `ignore a' a'` match or a multi-glyph input match, matching resumes after the whole input sequence (`aa`→`a;a`, `aaa`→`a;a;c`, `eee`→`c;e;f`) | identical | n/a |
| Foreground-colour attribute change inside the text | context is kept (the CTRun is split, but shaping spans both parts) | n/a | n/a |
| 5000-glyph ripple, time | about 2 ms; 650 lookups × 1000 glyphs ≈ 215 ms | | |

### 4.1 Safari CSS sensitivity (width-decoded; `raw` = no GSUB)

| case | default | optimizeLegibility | optimizeSpeed | `font-feature-settings:'calt' 1` | `font-variant-ligatures:none` | `no-contextual` | `letter-spacing:1px` | canvas |
|---|---|---|---|---|---|---|---|---|
| calt lookups (a*, b*, d*, e*, h*, j*, k1) | shaped | shaped | **raw** | shaped | **raw** | **raw** | shaped | shaped |
| liga / clig probe | shaped | shaped | raw | shaped | raw | shaped | **raw** | shaped |
| rlig, rclt, ccmp, locl, rvrn, kern probes | shaped | shaped | **shaped** | shaped | **shaped** | **shaped** | shaped | shaped |
| morx fonts (i1–i3) | morx | morx | morx | morx | morx | morx | morx | morx |

### 4.2 Safari / CoreText layout-level probes (VERIFIED)

| probe | CoreText CTLine | CTFramesetter | TextKit 1 | Safari 17.6 |
|---|---|---|---|---|
| 10,240 chars | shaped | shaped | shaped | shaped |
| 10,241 to 50,001 chars, one paragraph | **no GSUB at all** (Type 1 too) | **no GSUB** | shaped | shaped |
| 9,001 + `\n` + 3,001 chars | n/a | **no GSUB in either paragraph** | shaped | n/a |
| same, with `kCTTypesetterOptionAllowUnboundedLayout` | shaped | n/a | n/a | n/a |
| 3,001-char ripple wrapped over 7 lines | n/a | line 1 keeps the full-paragraph result; lines 2–6 raw; line 7 ripples on its own (`c*485;a*2425;c*90;b`) | same pattern (`c*475;a*2375;c*150;b`) | Type 8: only the last line rippled. Type 6: only line 1. **Each line is reshaped alone.** |
| context across U+0020 (`b a`, `d e`) | shaped | n/a | n/a | **raw (context broken)**, also with optimizeLegibility |
| context across U+00A0 NBSP | shaped | | | **shaped** |
| context across U+0020 via canvas `measureText` | | | | shaped |
| `11+11=` after a Hebrew or Arabic letter (RTL paragraph) | **split into separate runs (`11`, `+`, `11`, `=`); no ripple** | | | (INFERRED: same, because bidi runs before shaping in every engine) |
| same, inside LRI…PDI | shaped | | | INFERRED: works; use `<bdi dir=ltr>` or `unicode-bidi: isolate; direction: ltr` |

Note on a SOURCED older WebKit bug: [WebKit 203768](https://bugs.webkit.org/show_bug.cgi?id=203768) says "GSUB fails if a string contains only one character" (2019, variable fonts). It does **not** reproduce in Safari 17.6 with static fonts: the single-letter cases e1, e2 and g-* were shaped.

### 4.3 CoreText Type 2 growth limit (VERIFIED)

`ctshape` total glyph count after shaping c×L with Type 2 c→K:

| K | L → total glyphs (insertions done / possible) |
|---|---|
| 1000 | 1→1000 (1/1), 2→1001 (1/2), 8→2006 (2/8), 20→3017 (3/20), 30→4026 (4/30), 40→6034 (6/40), 80→11069 (11/80) |
| 255 | 2→510 (2/2), 3→511 (2/3), 4→766 (3/4), 12→1790 (7/12), 30→4094 (16/30), 40→5374 (21/40) |
| 101 | up to L = 300: all applied (30,300 glyphs) |
| 21 | up to L = 4000: all applied (84,000 glyphs) |

Every data point fits this rule: **a lookup runs only if the current glyph count ≤ 128 × L**, where L is the input length in characters. The lookup that pushes the count over the limit still finishes, but every later step is skipped, not only later Type 2 steps.

Confirmed with TMulti's later ripple lookup `AFTER_EXPAND` (`sub b f' by c; sub c f' by c;`):

| input | L | glyphs after Type 2 | limit 128 × L | CoreText | HarfBuzz |
|---|---|---|---|---|---|
| `bh` | 2 | 256 | 256 | `b;c*255` (ripple ran) | `b;c*255` |
| `bhh` | 3 | 510 | 384 | `b;f*510` (**ripple skipped**) | `b;c*510` |
| `bj` | 2 | 1001 | 256 | `b;f*1000` (**ripple skipped**) | `b;c*1000` |

The abacus agent reproduced this independently with `hb-shape --shaper=coretext`. `0+0=` with 508 glyphs inserted after "=" reaches 512 glyphs and works. With 509 inserted it reaches 513, and the insertion is applied but all later lookups are skipped. `00+0=` reaches 514 glyphs with L = 5 and works. So the limit is a ratio, and the comparison is strictly "greater than". Fonts: `prototype-abacus/build/AbacusCalc-W*.ttf`.

The rule comes from VERIFIED data points, so the exact formula is INFERRED. Safari gives the same truncated result. A design check: for the **shortest valid input**, the largest intermediate glyph count must stay ≤ 128 × its length. For `1+1=` that is 512.

---

## 5. CoreText-specific answers to the brief

- **Does CoreText apply `calt` by default?** Yes (VERIFIED). It also applies rlig, rclt, ccmp, locl, rvrn, liga, clig, and GSUB lookups under `kern`. There is no need to use rlig or ccmp instead of calt. Use `rclt` only to make the font robust against CSS that turns calt off (§4.1).
- **Script and language system.** CoreText shapes text containing only digits and `+` with a font that has only DFLT, only latn, or both (VERIFIED, h1–h7), and so does HarfBuzz. Recommendation: declare both `DFLT dflt` and `latn dflt`, which costs nothing.
- **LookupList order across features.** Yes. Within one stage, lookups from calt, liga, clig, rlig, rclt, ccmp, locl and kern are merged and run in lookup-index order. The feature-reference order is ignored. `rvrn` runs before everything else. All of this is identical to HarfBuzz (VERIFIED e3–e5 and TStages).
- **Feature settings.** Through `kCTFontFeatureSettingsAttribute` with `kCTFontOpenTypeFeatureTag` / `kCTFontOpenTypeFeatureValue`, `calt=0` turns the lookups off (a6). `kCTTrackingAttributeName` does not turn calt off (a7).
- **AAT `morx` versus GSUB.** When `morx` is present, CoreText uses morx only (VERIFIED, i1–i3). HarfBuzz does the same for horizontal text (VERIFIED with hb-shape 14.2.1). SOURCED: harfrust/HarfBuzz `apply_morx = morx.is_some() && (direction.is_horizontal() || gsub.is_none())`, citing harfbuzz#2124 ([harfrust ot_shape.rs](https://docs.rs/crate/harfrust/0.7.0/source/src/hb/ot_shape.rs), [HarfBuzz commit "Only prefer AAT morx for horizontal layout"](https://flutter.googlesource.com/third_party/harfbuzz/+/298c46afbfd48f014243be7d3e6dbba5e69d242d%5E%21)). So a `morx` table is not a safe fallback. It takes over everywhere except DirectWrite.
  - INFERRED: browsers that run web fonts through OTS (Chrome, Firefox) may drop `morx`, and then the same webfont would use morx in Safari but GSUB in Chrome. That is another reason not to ship morx.
- **Context-length limits (VERIFIED with fonts TCtx{60,64,65,128,255,256,300,1000}):**
  - Backtrack and lookahead of 1000 glyphs both fire in CoreText and in HarfBuzz.
  - The **input** sequence (the marked glyphs) is capped at **64 glyphs in both engines**: a rule with 65 or more input glyphs never fires, and no error is reported.
  - So long backtrack or lookahead is portable across Apple and HarfBuzz; long input sequences are not.
  - Test rule shapes: `sub b a{L-1} x' lookup TO_C;`, `sub y' lookup TO_D a{L-1} b;`, and `sub z e' lookup TO_F e'{L-1};`.
- **Limits found:** the Type 2 growth limit (§4.3) and the 10,240-unit typesetter cutoff (§4.2). Nothing else was found: 650 lookups, 600 rules per subtable, 5,000-glyph ripples, Extension lookups and 1000-glyph single insertions all work.

---

## 6. DirectWrite / Uniscribe and other engines

No Windows machine was available, so **nothing in this section is VERIFIED**.

| question | finding | status |
|---|---|---|
| Who shapes on Windows? | Chrome and Edge (Blink) shape with HarfBuzz on every platform, and so does Firefox. The HarfBuzz project lists "Android, Chrome, ChromeOS, Firefox, GNOME, GTK+, KDE, Qt, LibreOffice, OpenJDK, XeTeX, PlayStation, Microsoft Edge, Adobe Photoshop, Illustrator, InDesign, …" as users, and its GitHub page also lists Figma ([harfbuzz.github.io](https://harfbuzz.github.io/), [github.com/harfbuzz/harfbuzz](https://github.com/harfbuzz/harfbuzz), [Wikipedia: HarfBuzz](https://en.wikipedia.org/wiki/HarfBuzz)). | SOURCED (the project's own list; not checked app by app) |
| So what uses DirectWrite? | Native Win32/UWP/WinUI apps and Office (Word, PowerPoint): Office uses Microsoft's own stack (LineServices plus the DirectWrite/Uniscribe OpenType layer), not HarfBuzz. Also Notepad, WordPad and XAML text. | INFERRED (no primary source found for Office's current shaper) |
| Adobe | Photoshop's "Unified Text Engine" keeps AAT shaping "through HarfBuzz" ([Adobe community post](https://community.adobe.com/t5/photoshop-beta-discussions/announcing-the-availability-of-unified-text-engine-in-photoshop-beta/m-p/12381978)). The HarfBuzz project lists Photoshop, Illustrator and InDesign as users. | SOURCED (partly; InDesign/Illustrator depend on which composer is used) |
| Figma (desktop and web) | Listed as a HarfBuzz user, and the renderer is WASM, so it behaves like HarfBuzz rather than CoreText even on macOS. | SOURCED (listing) / INFERRED (behaviour) |
| Apple Pages, Keynote, TextEdit, Notes | CoreText. TextEdit's TextKit 1 stack was tested here: same GSUB results as CoreText, no 10,240 cutoff, context broken at line wraps. | VERIFIED (TextKit 1) / INFERRED (Pages/Keynote) |
| DirectWrite: Type 8 support | No official Microsoft statement found. Wine's re-implementation of DirectWrite added "reverse chain contextual substitution (GSUB lookup 8)" in June 2020 ([wine-cvs](https://www.winehq.org/pipermail/wine-cvs/2020-June/145193.html)), which shows Wine was copying Windows behaviour that apps rely on. A Typedrawers thread says rsub "isn't widely supported"; it worked in CoreText and HarfBuzz, and the commenter had not tested Uniscribe ([Typedrawers](https://typedrawers.com/discussion/comment/45118)). | SOURCED (indirect); **UNKNOWN for Microsoft DirectWrite itself, so this must be tested on Windows** |
| DirectWrite: default features for Latin | Microsoft's standard-script guide lists the features applied by default for standard scripts, including ccmp, locl, rlig, liga, clig and calt ([Developing OpenType Fonts for Standard Scripts](https://learn.microsoft.com/typography/script-development/standard)). `calt` is on by default in DirectWrite, which matches `DWRITE_FONT_FEATURE_TAG_CONTEXTUAL_ALTERNATES` behaviour in practice. | SOURCED (page) / INFERRED (exact default set) |
| DirectWrite: backtrack sees output, ignore semantics, lookup-order merging | The OpenType spec defines these, and Microsoft wrote the spec. Microsoft's OTLS lineage is the reference implementation. | INFERRED |
| DirectWrite: limits (max lookups, insertions, context length) | No published limits found. | UNKNOWN |
| DirectWrite and `morx` | DirectWrite does not implement AAT `morx`. | INFERRED (no Microsoft doc mentions AAT) |
| Spec intent for Type 8 | "Reverse Chaining Contextual Single Substitution … applied in reverse order", introduced for Nastaliq; one-to-one substitution only ([OpenType GSUB spec](https://learn.microsoft.com/typography/opentype/spec/gsub)). | SOURCED |

Known WebKit bugs that matter for "computational" fonts:
- [WebKit 289997](https://www2.webkit.org/show_bug.cgi?id=289997): contextual substitutions break when split across inline elements (also reported for Firefox and Chrome). So the expression must not be split into several `<span>`s.
- [WebKit 229361](https://www2.webkit.org/show_bug.cgi?id=229361): `font-feature-settings` boundaries break contextual shaping.
- [WebKit 236307](https://bugs.webkit.org/show_bug.cgi?id=236307): space-glyph widths are reset after shaping so that measuring word by word matches measuring the whole string. This fits the VERIFIED finding that Safari breaks context at U+0020.
- [WebKit 232293](https://bugs.webkit.org/show_bug.cgi?id=232293): the space glyph is not substituted in the complex text path.
- [Mozilla 761442](https://bugzilla.mozilla.org/show_bug.cgi?id=761442): Firefox's word cache stops shaping across spaces. Firefox now detects fonts whose lookups involve the space glyph and turns the cache off for them. That belongs to the browser-segmentation track; it is noted here because Safari evidently does not do the same.

**Recommended Windows follow-up** (needs a Windows VM). Port `ctshape.swift` to a 60-line C++ program that calls `IDWriteTextAnalyzer::GetGlyphs` with the same fonts and inputs as `run_tests.py`, then run the matrix. The cases that matter most:
- a3/b2: the 1000-glyph ripples;
- c1–c4: the `ignore` rules;
- d2: the 101-glyph insertion;
- e2–e5: lookup order;
- j1/j2: Extension lookups;
- rclt/rlig defaults.

Word for Windows can be checked the same way: type the test strings into Word using the font.

---

## 7. Implications for the baseline design

1. Keep GSUB-only. Do not add `morx` (§0.2).
2. Register every calculator lookup under `rclt` as well as `calt`. Optionally use `rlig` too. Tested in Safari, these features are not turned off by `font-variant-ligatures`, `letter-spacing` or `text-rendering: optimizeSpeed`.
   - HarfBuzz merges them into the same stage, so lookup order is unchanged (VERIFIED in CT and HB).
   - VERIFIED in CT and HB: a non-idempotent lookup (`a→b, b→c, c→d`) listed under calt, rclt and rlig runs **once** (`a`→`b`). It still runs when calt is switched off (`calt=0` gives `b` in both engines). So listing a lookup under several features costs nothing and is safe.
3. Treat the expression as one space-free, unwrapped, LTR-isolated run.
   - Recommend NBSP, or no spaces at all.
   - Recommend `white-space: nowrap` and `unicode-bidi: isolate; direction: ltr`.
   - CONFIRM should treat "preceded by space" exactly like "start of run". Safari turns the first into the second.
4. The `ignore` and skip semantics, the ripple lengths, Extension lookups and lookup counts all hold in CoreText. The design's estimate of about 50 lookups and about 300 rules per pass is far below every limit observed.
5. Slot insertion: CoreText silently skips every later lookup once the glyph count goes above 128 × the input length (§4.3).
   - Check the largest intermediate glyph count against the **shortest** valid input. `1+1=` allows 512 glyphs.
   - K = N+1 ≤ 21 slots is fine.
   - Fixed-width operand padding with Type 2 is fine only while 2N + K + (about 4) ≤ 512. For example, N = 128 padding is already over the limit for `1+1=`.
   - Prefer padding that grows with the input, or insert pad and slot glyphs only as needed.
   - Per-operator limits on N, confirmed by arith-design with `1/1=` (at N=250 the peak is 503 glyphs and it works; at N=260 the peak is 524 and CoreText stops while HarfBuzz computes the result):

     | operation | limit on N |
     |---|---|
     | divide by one digit | ≤ 254 |
     | multiply by one digit | ≤ 253 |
     | add / subtract | ≤ 169 |
     | N×N multiply | ≤ 127 |
     | long division with an N-digit divisor | ≤ 39 |

     See `06-arithmetic-designs.md` §0.
6. Native macOS apps: TextEdit and TextKit work. Raw `CTLine`/`CTFramesetter` users lose all shaping beyond 10,240 UTF-16 units. This is not relevant to normal calculator use.
