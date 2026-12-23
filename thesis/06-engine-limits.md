# Chapter 6. Engine limits and disagreements

Source convention: `[research/NN §x]`, `[Dn]` DECISION-LOG entry, `[RTn-m]` red-team objection, `[v1 §x]` and
`[v2 §x]` for docs/versions/v1.md and v2.md. Numbers for v2 are those of the release candidate (main
26f049f: D43 plus D49 to D53) unless marked "D43" or "80d0e45"; the reports are the orchestrator's full re-run
on 97d7099, which has the same fonts [D53]. v1 values are quoted as reference points.

Contribution 4 of the thesis is a map of the real limits of deployed engines and of the places where they
disagree [PLAN §9 item 4]. This chapter is that map. Most limits fail **silently**: no error, no warning,
and the text either shows unanswered or shows an intermediate state. That is the reason the limits are a
research result and not only an engineering note.

Engines and versions referred to: HarfBuzz 2.6.4 to 15.2.0 (hb-shape 14.2.1 and uharfbuzz 15.0.0 for most
tests), Chrome 159, Firefox 151, Safari 17.6 on macOS 14.6.1 and CoreText [research/01 §1; research/02;
research/03; RT2]. DirectWrite was **not tested**.

---

## 6.1 Summary table

"Silent" means that neither the engine nor the browser reports anything and the page renders normally.

| # | Limit | Engine and version | How it fails | Silent? | How GlyphCalc defends | Source |
|---|---|---|---|---|---|---|
| 1 | Sanitizer subtable count: 16,384 or more subtables summed over the LookupList (aliases count again) | HarfBuzz 3.4 and later (`HB_SANITIZE_MAX_SUBTABLES`) | Whole GSUB dropped; text shows unchanged | Yes | Few lookups and subtables. The build budget-checks. v1 used 2.2% of the subtable cap; v2 (D43) used 400 subtables per walk, 2.44%; the release candidate uses 621 per walk, 3.79% (Strict 624, 3.81%), so 26 more complete walks would fit | research/01 §7.4; D23; RT2 follow-up; v2 §10; report: sanitizer_budget.json |
| 2 | Sanitizer byte budget: 64 × GSUB bytes (8× and one op per check in 2.6.4 and 2.7); aliased bodies charged per reference | HarfBuzz 2.8 and later (64×); 2.7 and earlier (8×) | Whole GSUB dropped | Yes | CI asserts under 25% of budget on the worst formula, using RT2's patched builds of six versions. v1 measured 2.2 to 4.8%; v2 (D43) at most 6.36% (Regular) and 6.38% (Strict); the release candidate at most 8.15% (Regular) and 8.16% (Strict), all on 2.6.4; 3.50 to 4.78% on the other five versions | research/01 §7.4; D21; RT2; v2 §10; report: hb-versions.json |
| 3 | Glyph order changes sanitizer cost: a wildcard class spread over many ID ranges is charged per range | HarfBuzz, all versions tested | Whole GSUB dropped (a random glyph order was 10.8× over budget on the multiplier; moving 60 glyphs dropped it) | Yes | Glyph IDs are ordered so wildcard classes are contiguous ranges; checked in CI | RT2 (PARTLY, "Biggest lever") |
| 4 | Shaping budget `max_ops`: max(4,096·len, 65,536) in 12.0 to 15.1; max(65,536·len, 524,288) in 15.2+; max(1,024·len, 16,384) in 3.4 to 11.x | HarfBuzz, by version | 12.0 to 15.1, abort: later forward lookups skipped, type 8 still runs, partial buffer returned. 15.2 and later, abort: every later lookup skipped, type 8 included, and the current lookup stops (D51). Before 12.0, only the nested call is skipped | Yes (`hb_shape()` ignores the failure flag) | Design target is the strictest shipped budget (12.0 to 15.1). v1 had headroom of at least 5.4× for packed runs; the D43 peak is 42.2% of the 14.2.1 budget (`9×` followed by 11 digits), headroom about 2.4× [D43]; × is unchanged in the release candidate, and a packed `1+1=` now uses 25.8% of the HarfBuzz 15 budget per expression (6.7% before the chain passes) [D53]. Abort classes below | research/01 §7.1, §7.3; research/05 §1.2; D32; RT2 follow-up |
| 5 | Partial aborts: an abort can land mid-pass | HarfBuzz 12.0+ | 12.0 to 15.1: half-applied forward pass; type 8 passes still complete. 15.2+: the pass in which the abort lands stops half-way, type 8 included, and nothing runs after it | Yes | Every font is abort-exact or fail-closed, never unsafe. Tests assert `hb_shape_full` success, and force aborts. On 15.2+ a cut SEAL or REVEAL leaves pending blocks (▮), never a number (D51, Section 6.3.4) | D32, D33, D51; research/05 §1.2 |
| 6 | `max_len`: max(64·len, 16,384) in 3.4 to 11.x; max(256·len, 65,536) in 12.0 to 15.1; max(512·len, 65,536) in 15.2+ | HarfBuzz | The whole output of the lookup that overflows is discarded; shaping fails | Yes | Glyph growth kept well below; fixed frames inserted only after validation | research/01 §5, §7.1 |
| 7 | Nesting depth: 6 in 2.6.4, 64 from 3.4 | HarfBuzz | Depth 65 aborts all later forward lookups (12.0+); with Chrome's experimental HarfRust shaper the whole run renders empty | Yes | Nesting depth 1, no recursion | research/01 §9.3; research/03 §2.6 and row 42; D23 |
| 8 | Input sequence of a rule capped at 64 glyphs | HarfBuzz, CoreText | A longer rule never fires | Yes | Long windows only in backtrack or lookahead | research/01 §9.2; research/02 §5; D5 |
| 9 | Offset16 in type 8 and format-3 subtables | OpenType format; fontTools packer | Span limited to about 32,700; W = 33,000 would not build (the build did not finish in more than 9 minutes) | No (build time) | Width limits per font. Release candidate: + and − up to 160 integer and 8 fraction digits per operand (169 rods); × A and B up to N = 20 digits; ÷ A up to 20 digits, B one digit. The longest backtrack is 175 glyphs (FETCH_4), far below the Offset16 span | research/05 §9; D6; D36; D43; D52, D53 |
| 10 | LookupList Offset16: about 6,550 distinct lookups ideal; fontTools fails near 3,346 distinct Extension lookups | Format and packer | Build error. Not a format cap: Geist Mono Highlight ships 3,603 lookups | No | Constant-pass designs use few lookups | research/01 §7.5; D13 |
| 11 | **CoreText growth cap**: if the glyph count at any stage exceeds 128 × the input length, every later lookup is skipped | CoreText and Safari 17.6 (HarfBuzz has no such limit in these tests) | Raw intermediate glyphs shown; worst case is the shortest valid input (`1+1=` allows 512 glyphs) | Yes | Per-operation width limits: ÷1 digit 254, ×1 digit 253, +/− 169, N×N × 127, long division 39 (D29, for the theory-track designs). At D43 v2 shipped + and − at W = 169, the D29 width; with rods, `1+1=` peaked at 174 glyphs, 43.5× (Strict 35.0×). In the release candidate the 169 rods carry 160 integer and 8 fraction digits, and `1+1=` grows to 193 glyphs, 48.25× (Strict `=1+1=` 38.8×), inside the 64× target and the 128× cap. The worst product is `1*2=` at 21.25× (Strict 17.2×; the D43 prototype's worst was 21.9×). CoreText oracle: 2,402 / 2,402 per font at D43; 3,055 / 3,055 in the release candidate, streams 3,046 / 3,046 | D29; research/02 §4.3; D31; D36; D43; D53; v2 §5, §10; report: coretext-*.json |
| 12 | CoreText typesetter cutoff at 10,240 UTF-16 units | Raw `CTTypesetter`, `CTLine`, `CTFramesetter`. Not Safari, not TextKit 1 | No GSUB at all, type 1 included, unless `kCTTypesetterOptionAllowUnboundedLayout` | Yes | Documented host constraint | research/02 §0.6, §4.2 |
| 13 | Run splitting at inline markup, line wrap, fallback, bidi, and others (Section 6.4) | Chrome, Firefox, Safari | Missing result, or a **wrong** answer when a valid-looking suffix remains. The v2 syntax adds split points: after a decimal point (`1.5+1=` read as `5+1=`), before a sign (Firefox NBSP: `5␣-1.5+2=` draws `0.5`, RT5-B B1), and Firefox's 32,760-character cut inside a decimal (RT5-B B2) | Yes | Strict font; host rules; blockers. D54 fixed the signed-chain cases (a sign needs an in-run space); the Firefox unsigned NBSP split remains | RT1-1; D18, D27; research/03; research/v2-syntax §6; RT5-B |
| 14 | `rlig` and `calt` run in different stages under the Arabic shaper | HarfBuzz when script resolves to Arabic (Chrome with Arabic text nearby; Firefox with `lang=ar`) | Pipeline runs twice; `129+871=10001000` | Yes | `rlig` only; regression test | D25; RT2-1; research/03 §0 item 2 |
| 15 | Chrome reuses old shaping for edited text | Chrome (LayoutNG `ReusingTextShaper`) | Typing `…+1=` shows no result | Yes | First lookup (GLUE) makes adjacent pairs of expression glyphs a no-op match, flagging them unsafe-to-break | D26; research/03 §0 item 1, §3.2, §4.3 |
| 16 | AAT `morx` disables GSUB | CoreText and HarfBuzz 14.2.1 (horizontal text) | GSUB ignored entirely | Yes | No `morx` table, ever | D16; research/02 §0.2 |
| 17 | Spaces: Safari breaks the shaping context at U+0020; Chrome and Firefox shape across spaces when the space glyph appears in GSUB | Safari; Chrome; Firefox | Context lost in Safari | Yes | No ordinary spaces inside a sum; CONFIRM treats "after space" like "start of run"; v1 guard accepts spaces between sums (D35); v2 guards look through space runs of any length (D40) | research/02 §0.3; research/03 §1 rows 3 and 4; D18, D35, D40 |
| 18 | Safari splits shaping at the line-break opportunity after an ASCII hyphen-minus, even with `nowrap` | WebKit / Safari 17.6 | `3-5=` does not compute. RT5-B, WebKit in Playwright without `keep-all`, on the release-candidate fonts: chain lines with an ASCII `-` are drawn correctly, but the inline box is measured from the separately shaped pieces and is up to 3 cells too narrow or too wide (`1000-1+1=`), so following content can overlap the result (B3, layout only) | Yes | `word-break: keep-all`; U+2212 unaffected | D18 addendum; RT5-B |
| 19 | Line wrap inside an expression: Chrome reshapes each line fragment; Firefox moves the shaped result as a unit; Safari and TextKit reshape each line | Chrome, Safari, TextKit; Firefox differs | Result lost or wrong | Yes | `white-space: nowrap` or `pre`; `<textarea wrap=off>` | research/03 §2.4 and row 34; research/02 §4.2; RT1-4 |
| 20 | Safari splits runs at every inline element, including colour-only spans | Safari 17.6 (WebKit, not raw CoreText) | Wrong answer (`29+871=900`) | Yes | Strict font; host rule: one plain text node | RT1-1; D18 addendum |
| 21 | Forced-colours mode refuses colour fonts for digits (digits are emoji-capable) | Chrome (and Firefox with `font-variant-emoji: emoji`) | Digits fall back to another font; expression splits | Yes | No COLR in the default fonts | RT1-6 |
| 22 | Subsetting: `hb-subset` closure drops state glyphs; feature-whitelist subsetting removes the GSUB features | `hb-subset` 14.2.1; `pyftsubset` with `--layout-features` | No result (fail-closed), or no computation at all | Yes | README: use `pyftsubset` defaults only. Canary runs after subsetting | D34; RT1-8; RT2-4 |
| 23 | Packed runs: thousands of expressions in one run share one budget | HarfBuzz 14.2.1 (2,000 `1/7=` in one run) | Prototype divider div160: no digits, about 160 visible "?" state glyphs per expression (that prototype drew its states as "?"; fail-closed). Shipped fonts: state glyphs are empty and zero-width, so an exhausted expression shows no result | Visible (prototype); yes (shipped fonts) | v1 headroom 5.4× or more; v2 per-expression cost tracked (D38), packed lines 132 / 132 on six HarfBuzz versions at D43. Release candidate: 172 / 172 on 3.4.0 and later; on 2.6.4, 170 correct and 2 blank, because packed `1+1= ` grows 48.25×, past 2.x's 32× output cap, so lines of 43 or more packed units show nothing (D52, fail-closed) | RT2-2; RT2 follow-up; D38; D52; v2 §10; report: hb-versions.json |
| 24 | Old system HarfBuzz (2.7 and earlier) reverses Arabic-script LTR runs | HarfBuzz 2.7.x, e.g. Ubuntu 22.04, Debian 11, RHEL 9 (an inference) | A forward expression shows no result (fail-closed). A backwards-typed one computes a false line: `=99+21` reaches the font as `12+99=` and shows `111=99+21`. Before D41, Strict also showed `=12+3=` as `42=12+3=` (wrong on 4,481 of 10,296 lines) | Yes | D41: Strict registers all 31 RTL script tags with an empty default language system, so it never computes in an RTL-script run on any engine. Regular keeps computing (correct from 2.8); the backwards-typed case on 2.7 and earlier is a documented limit of Regular (10 of 10 such lines on 2.6.4). No browser ships HarfBuzz 2.7 or older | RT2 follow-up residual 1; D41; v2 §8 |
| 25 | OTS validation | Chrome passes GSUB and GDEF through. Firefox release does not validate OTL tables; Nightly validates and may drop the table | Possible silent GSUB loss on Nightly (INFERRED, not tested) | Yes | OTS check (`python -m ots`) in CI | research/03 §2.6 |
| 26 | DirectWrite: type 8 support, context caps, default features | Windows native apps, Word | **Unknown** | n/a | Listed as unsupported until tested. The shipped multiplier needs `IgnoreLigatures IgnoreMarks` on Type 8 lookups and a 42-glyph backtrack; the chain passes need `IgnoreLigatures` on Type 8 lookups and backtracks of 172 to 175 glyphs. A Windows test kit exists, no results yet `[[v2: Windows DirectWrite results]]` | research/02 §6; D15; v2 §11 |
| 27 | **A Type 4 ligature is not abort-atomic**: from HarfBuzz 12, `ligate_input` charges the op budget, and a cut leaves the ligature glyph plus the leftover components | HarfBuzz 12.0 to 15.2 (not 2.6.4 to 11.x) | A visible ligature shows a wrong-looking line (72 WRONG on 15.2.0 with the first `ss02` design) | Yes | No ligature and no multi-glyph Type 4 on visible glyphs: `ss02` joins hidden glyphs before SEAL (Section 6.3.5) | D55a |

---

## 6.2 Sanitizer budgets and the silent whole-GSUB drop

Before shaping, HarfBuzz sanitizes the font tables. Two budgets can reject the entire GSUB table without a
message [research/01 §0 findings D and E; §7.4].

**Subtable count (VERIFIED).** The count is `HB_SANITIZE_MAX_SUBTABLES` = 0x4000 = 16,384. It is summed over
every LookupList entry, so aliased entries count again. 1,023 lookups of 16 subtables (16,368) worked, and
1,024 of 16 (16,384) dropped the GSUB. 16,383 aliased single-subtable lookups worked and 16,384 did not
[research/01 §7.4; D23].

**Byte budget (VERIFIED).** The budget is 64 × the GSUB size (HarfBuzz 2.8 and later) [RT2]. The sanitizer
charges a shared subtable once per reference, so many references to a small shared body exhaust it. A 2 KB
body aliased 65 times worked and 129 times dropped the GSUB. fontTools' own removal of duplicate rule
records triggers the same failure: 1,000 "distinct" 300-rule passes compiled to 13.9 KB and were rejected
[research/01 §7.4, §8]. Earlier text in the project treated this as sharing being "free" [D21]; D23 refines it
to "aliased bodies count per reference".

**Version table (RT2, six patched builds, 2.6.4 to 15.2.0).** For HarfBuzz 2.8 and later, budget = 64 × GSUB
bytes. For 2.7 and earlier, 8 × bytes with one op per check. Ubuntu 22.04, Debian 11 and RHEL 9 reportedly
ship 2.7.4 (an inference). Measured usage of the budget:

- fixed-frame addition: 5 to 7 %
- divider: about 2 %
- N×N multiplier: 25 % at N = 20 and 33 % at N = 30
- transport design at N = 100: 86 to 98 %, and **dropped** on 2.6.4
- HarfBuzz 15.2 spends about 35 % more than 14.2.1 [RT2].

**The biggest lever is glyph order.** The multiplier's margin depends on one wildcard class sitting in few
glyph-ID ranges. Moving 60 glyphs dropped the GSUB. A random glyph order was 10.8× over budget. WOFF2, the
fontTools version, type 7 wrapping and `pyftsubset` had no effect [RT2].

**Defence.**

- Few lookups and a constant-pass design (D19, D28). The transport design hit the drop at N ≈ 62 when
  unpacked and N ≈ 162 when packed [D22].
- The build asserts sanitizer usage below 25 % on the worst formula, including the 8× budget of 2.7 and
  earlier. Glyph order is a design parameter checked in CI [RT2 verdict PARTLY CONCEDED].
- A canary test fails the build if `1+1=` does not compute, also after OTS, WOFF2 and subsetting [PLAN §7].
- The canary has limits. It catches a whole-GSUB drop but not context-dependent failures (Arabic text,
  packed runs, subset truncation, misread input). CI therefore adds the Arabic, packed-run, subsetting and
  misread-input suites over six HarfBuzz versions [RT2 "Canary limits"].
- Result for the shipped v1 fonts: 2.2 to 4.8 % used; with perturbed glyph order at most 7.1 %, a margin of
  at least 14× [RT2 follow-up]. For the v2 fonts (D43): 6.36 % (Regular) and 6.38 % (Strict) on 2.6.4,
  3.45 and 3.46 % on 3.4.0, and 2.45 to 2.46 % on 8.0.0, 11.0.0, 14.2.1 and 15.2.0 [v2 §10]. The perturbed
  glyph-order measurement was not repeated for v2.

---

## 6.3 Shaping budgets, partial aborts and abort safety

### 6.3.1 Budgets by version

| HarfBuzz | max_len | max_ops | Nesting | Source |
|---|---|---|---|---|
| 2.6.4 (2019-10) | max(32·len, 8,192) | max(64·len, 1,024) | 6 | research/01 §7.1 |
| 3.4 to 11.x | max(64·len, 16,384) | max(1,024·len, 16,384) | 64 | research/01 §7.1 |
| 12.0 to 15.1 (including 14.2.1) | max(256·len, 65,536) | max(4,096·len, 65,536) | 64 | research/01 §7.1 |
| 15.2 and main | max(512·len, 65,536) | max(65,536·len, 524,288) | 64 | research/01 §7.1 |

`len` is the number of input characters. Inserted glyphs do not raise the budget [research/01 §7.1].

**Charges in 12.0 to 15.1** [research/01 §7.2; research/05 §1.2]: one per nested call, plus the span of each
successful context match when the span is at most 255. Not charged: walking the buffer, skipping glyphs,
failed matches, plain type 1, 2 and 4 substitution outside a chain. In 15.2 and later, `len/16` per pass and
`skipped/32` are charged as well.

**Measured exhaustion** [research/01 §7.3]: 6,000 chained passes that fire on every glyph cost exactly 2 ops
per firing glyph per pass. With an input of 9 characters, 4,096 passes completed out of 6,000. With 101
characters, half a pass persisted.

**Where the budget bites for the constructions.**

- 4-pass adder: about 1 to 2 % of the budget at W = 200 [research/05 §11; D32].
- Two-view multiplier: W ≤ 32 clean; W = 40 aborts on short inputs; W = 50 aborts on everything; cost about
  W³; the 16,384-subtable cap also limits it to W ≤ 132 [D32].
- Soroban grid, 7-pass prototype (D30, superseded, never shipped): aborts from W ≈ 24 on HarfBuzz 12.0 to
  15.1 [D30; research/05 §6.3].
- Shipped grid multiplier (D43: five Type 8 lookups, N = 20): no grid lookup makes a nested call, so
  HarfBuzz 11 and earlier charge it nothing. On 12.0 to 15.1 the cost is O(q·N²), mostly MUL_CSA; the peak
  for the whole font is 42.2 % of the 14.2.1 budget (`9×` followed by 11 digits) [D43; v2 §3.9].
- Release-candidate chain passes (D53: FETCH_1 to FETCH_4, NORMALIZE): no nested call either. Each fetch
  pass matches a window of about R = 169 glyphs per rod, so a packed `1+1=` costs 25.8 % of the HarfBuzz 15
  budget per expression, against 6.7 % for the D36 adder [D53]. RT5-B measured 46 µs per character for
  packed `1+1= ` on HarfBuzz 15, the slowest of its five packed forms [RT5-B].

### 6.3.2 What a failed run looks like

From 12.0, running out of `max_ops`, hitting the nesting limit or exceeding `max_len` sets
`buffer->successful = false` [research/01 §0 finding H].

- Every later *forward* lookup does nothing. `apply_forward` loops while `successful`.
- In 12.0 to 15.1, Type 8 lookups still run, because `apply_backward` has no such check.
- In 15.2 and later they do not: `apply_backward`, the stage loop and the loop over the nested lookup records
  of one rule all check `buffer->successful`, so after an abort no lookup of any type runs, and the lookup
  in which the abort lands stops where it is [D51, from the 14.2.1 and 15.2.0 sources]. The first red-team
  round found this (RT4-B F1): on 15.2.0 the 80d0e45 font showed the true trailing digits of a cut REVEAL
  as a shorter number (`129+871=000`), 5,094 WRONG of 19,801 aborted shapings [D48; D51].
- Single substitutions made in place before the failure survive. Insertions of the failing lookup are
  discarded, because they sit in a separate output buffer that is not synchronised after failure.
- `hb_shape()` ignores the return value of `hb_shape_full()`, so applications get the partial buffer
  [research/01 §7.3, SOURCED].
- In 11.x and earlier, only the exhausted nested call returns false and shaping carries on [research/01 §7.2].

An abort can land in the middle of a forward pass [D33; research/05 §1.2].

**Consequence for designs that are linear in a fixed width (D38).** Before 12.0, only nested calls are
charged, and running out refuses them one by one with no error. Single substitutions and Type 8 lookups
keep running. The first v2 adder made one nested call per rod for all W + 1 = 170 rods in three forward
passes (ZEROS, SEAL, and LOCAL for −). That cost about 350 ops per short sum against a budget of 64 per
character, so on 2.6.4 a line of three `1+1= ` sums showed only two results.

The run stayed fail-closed. `max_ops` only decreases and SEAL is the last forward pass, so a result is
sealed only if every earlier nested call in the buffer succeeded. It was still a regression from v1. The fix
moves all work on rods without digits into Type 8 lookups (no nested call), and has SEAL step over the
leading blanks with `IgnoreLigatures`. Nested calls per expression became proportional to the result
digits.

The lesson generalises. On engines that charge per nested call, the cost of a construction must be
measured per *character of input*, not per expression. A fixed-width frame of empty work is paid for by
every short expression on the line.

2.x also caps output at max(32·len, 8,192) glyphs. A line made only of about 48 or more one-digit sums
exceeds it, because each grows 35×. The whole line then shows no result. This is fail-closed, recorded as
a platform limit in D38. In the release candidate a packed `1+1= ` grows 48.25×, above 32×, so the line
length at which 2.x shows nothing drops to 43 packed units (D52); the version matrix records 2 such lines
as `blank_over_hb2_buffer_cap` on 2.6.4 [report: hb-versions.json].

### 6.3.3 The abort-safety taxonomy

Every GlyphCalc font belongs to one class [D33; research/05 §1.2]:

1. **Abort-exact.** All passes after any possible abort point are type 8, so they run to completion and the
   digits are right. Example: `129+871=` on the W = 32,000 adder gave `1000` while `hb_shape_full` reported
   failure. Of 25 aborted 50×50-class multiplications, 17 were still correct and none wrong [D32].
2. **Fail-closed.** Digits become visible only in a final forward pass, which is skipped after an abort.
   There is no answer, never a wrong one. The shipped v1 and v2 fonts, including the D43 grid multiplier,
   which writes only hidden glyphs before SEAL. With several expressions on a line, an abort inside SEAL
   leaves some expressions with exactly their result and the rest with none; D37 names this PARTIAL and
   counts it as fail-closed. The v2 forced-abort sweep: 15,626 aborted shapings per font, 0 WRONG [D37;
   v2 §10]. Release candidate: 4,115 (Regular) and 4,102 (Strict) uharfbuzz aborts with per-lookup thresholds,
   and 139,561 budget-cut shapings on six real HarfBuzz versions, 0 WRONG (141,092 at the pre-D54 RC) [D54; Chapter 4 §4.10.3].
2b. **Fail-closed with pending blocks (HarfBuzz 15.2+, D51).** The same fonts on an engine that stops every
   lookup at an abort: an expression shows its result, nothing, or pending blocks (▮) possibly followed by
   the true last glyphs of its result, never a number that is not its result. Pending outcomes were 10,203
   (Regular) and 11,277 (Strict) of the 15.2.0 sweeps, 0 WRONG; a control with the pre-D50 font gave 5,948
   WRONG [report: abort-engines.json, abort-engines-control.json].
3. **Unsafe.** A type 8 pass turns a half-finished forward pass into visible digits: a plausible wrong
   number. Forbidden.

Rule: every font is abort-exact or fail-closed [D33]. A type 8 revealing pass is safe only if everything it
reads was also produced by type 8 passes. The safety net must not be the design point, because browsers
ignore the failure flag and the behaviour is engine-internal [research/05 §1.2].

Internal state glyphs in the shipped fonts are empty and zero-width (no outline, advance 0), so an abort
that leaves intermediate glyphs shows nothing extra: the expression simply has no result [D33; v1 §4; v2 §3.6]. v1 §4 records that this is why a visible "?"
box was not built.
The "⁇" display name of the state glyphs exists only for the test harness, which decodes glyph streams to
text. Some research prototypes (for example the div160 divider of row 23) drew state glyphs as visible "?"
boxes with a 600-unit advance; the shipped fonts do not.

### 6.3.4 Why the reveal cannot be made atomic (D51)

Class 2b exists because no font can hide the intermediate states of a reveal from an engine that may stop
anywhere.

**Claim 6.1 (no atomic reveal).** Assume (H1) an abort can stop shaping between any two glyph substitutions,
and nothing runs afterwards (HarfBuzz 15.2+); (H2) an L-glyph result becomes visible through substitutions
that each replace one glyph, or through one multi-glyph operation (Type 4 ligature, Type 2 multiple
substitution) whose output depends only on its input glyphs; (H3) glyph IDs are 16-bit. Then for results of
five or more digits, some reachable intermediate state of the reveal is visible, so it must be drawn so that
it cannot be read as a number.

*Argument.* With one-glyph substitutions, an abort can fall between any two of them (H1), so every prefix of
the sequence of visibility changes is a possible final state. To make the whole reveal one step, a single
Type 4 or Type 2 operation would have to produce the visible result from hidden glyphs; its output is fixed
by its input glyphs (H2), so the hidden form must already distinguish every possible result value: about
10^L distinct glyphs or glyph sequences per length, mapped by one rule each. For L ≥ 5 that is more than
the 65,536 glyph IDs (H3) allow in one font, and for shorter results it would multiply the glyph count by
orders of magnitude. So the intermediate states exist, and the only safe choice is to draw them as non-numbers:
the pending block. ∎ D51 states the argument in words ("would need one glyph to encode the whole result");
the count and the five-digit threshold are this chapter's.

**Status:** ARGUED. (H1) is SOURCED from the 15.2.0 code and observed in the abort-engines sweeps; (H2)
follows from the OpenType lookup types; the step "one rule per result value" is a counting argument, not a
proof that no cleverer encoding exists, which is why the claim is ARGUED and not PROVEN.

**Test requirement (D32).** Harnesses must assert that `hb_shape_full` succeeded. An earlier "0 failures at
50×50" was masked by aborts that still printed correct digits, and was withdrawn.

### 6.3.5 A Type 4 ligature is not abort-atomic (D55a)

Section 6.3.4 argued that a reveal made of many substitutions cannot be atomic. It is natural to ask whether one
Type 4 ligature, a single substitution, is. On HarfBuzz 12 and newer it is not.

**Finding (D55a).** The first design of `ss02` (the remainder form of v2.1) joined the *visible* decimal point and
fraction of a division result into one glyph after REVEAL. The engine sweep (`test_abort_engines`) showed 72 WRONG
on 15.2.0. In uharfbuzz, `99999999999999999999÷7=` gave `14285714285714285714r11̅4̅2̅8̅5̅7̅`: the ligature glyph for `r1`, then the
barred fraction digits that should have been consumed.

**Cause, from the HarfBuzz source.** From 12.0, `ligate_input` charges `max_ops` through `merge_clusters` and the
glyph-flag code. An abort there sets `successful = false`, and `sync()` resets the pass while keeping the input
array. The ligature glyph has already been written in place over the first component, so it stays; the removal of
the other components is lost. A cut ligature therefore shows its ligature glyph followed by the leftover components.
HarfBuzz 11 and older charge `max_ops` only on nested calls, so a direct ligature is never cut there; HarfBuzz
2.6.4 showed 0 WRONG.

**Consequence for design.** A ligature, or any multi-glyph Type 4, must never act on visible glyphs. GlyphCalc
runs `ss02` (REMFORM_JOIN, Type 4, and REMFORM_SPLIT, Type 2) on hidden glyphs between ZEROS and SEAL. A cut there
leaves only invisible glyphs, and the abort also stops SEAL, so the expression shows nothing. With this change the
sweep gives 0 WRONG on all six versions, plain and with `ss02`.

**Status:** MEASURED (an engine sweep on six versions plus a reading of the source), not PROVEN: the argument about
`ligate_input` is from reading the code of the versions listed, and no theorem covers other engines. This is a
general result about the engine, not about division; it extends Claim 6.1's lesson that every intermediate state
must be non-numeric. The rule is in HANDOFF §2.

---

### 6.3.6 What RT6 and RT7 added (v3.0)

- **Where a budget cut can land.** Inside EXPAND (and UNHIDE) the HarfBuzz op budget can cut only on 15.2 and newer. On
  2.6.4 to 11.0 they make no nested call and are charged no ops, and on 14.2.1 they are not charged either. Only the
  output cap (max_len) stops there, and RT6-A and RT6-B found 4,374 and 1,020 such stops per style, all no result,
  0 WRONG [RT6-A A7, RT6-B B8; MEASURED]. The abort argument of Chapter 4 §4.10 names the cap, not the budget.
- **Hidden default ignorables.** HarfBuzz marks CGJ, the Mongolian free variation selectors (U+180B to U+180D, U+180F)
  and the TAG characters (U+E0020 to U+E007F) as hidden: it draws them with no advance and no outline, but does not
  skip them when it matches GSUB rules. The font covered CGJ but not the others, so such a character ends the
  expression for GSUB and is invisible to the reader: `123<TAG SPACE>4+1=` draws `1234+1=5`, and `1234<FVS1>5678+1=`
  draws `12345678+1=5679`. Regular showed 636 of 2,550 such lines wrong on every engine (identical on v2.1), Strict 18
  (only the written-answer form). No host split is involved, so Strict does not protect. This is the largest RT7 finding
  [RT7 F1; MEASURED; the fix covers the characters as inert glyphs, D60].
- **Emoji fallback.** The keycap fix of v3.0 does not reach Chrome and Firefox: both draw `1\uFE0F\u20E3` with an
  emoji font and split the run at the font change, so the digit after it starts a new expression [RT7 F2; MEASURED].
- **CoreText line limits.** CoreText applies no substitution on a 25,000-character line [RT6-A A5], and over 10,240 UTF-16
  units a bare `=` stands where `=?` would be [RT7 F7]. Both are host limits and fail closed.
- **Op budget on HarfBuzz 14.x.** The division grid is the heaviest line in the budget there (about 22% of
  `max(4096 · len, 65,536)`) [MEASURED]; on 2.x, short lines of two-digit divisions hit the output cap at 23 to 28
  copies (D38).

## 6.4 Run splitting, line wrap, and browser disagreement

A GSUB rule cannot see across a shaping-run boundary, and it cannot distinguish "start of run" from "start
of text". If the boundary falls inside operand A, the font sees a valid suffix such as `29+871=` and shows the
sum for it. The reader sees `129+871=` followed by a plausible wrong answer. This is inherent to every GSUB
design, not a bug in one font [RT1-1, verdict CONCEDED].

### 6.4.1 What splits a run (summary of research/03 §1 and RT1-1)

| Condition | Chrome 159 | Firefox 151 | Safari 17.6 |
|---|---|---|---|
| Colour-only span, `position: relative`, `::first-letter` colour | kept | kept | **split** (WebKit splits at every inline element; raw CoreText does not) |
| Bold, italic, font-size change, `inline-block`, font change | split | split | split |
| Inline padding, margin or border at an inner edge; `vertical-align`, `letter-spacing` on one digit | split | split | split (RT1-1 measured padding and `letter-spacing`) |
| `<wbr>` | **split** per RT1; "kept" per research/03 row 9 | split | split |
| ZWSP | kept | **split** | split |
| ZWJ | **split** | kept | split |
| WJ (U+2060) | kept | split | split |
| Soft hyphen | kept | kept | split |
| NBSP not in cmap | kept (space glyph substituted) | **split** | kept |
| Tab, character missing from the font | split | split | not measured in the cited sources (a different font for one digit splits in all three, RT1-1) |
| `dir=rtl`; Arabic word before, without isolation | split | split | (bidi runs first in every engine; inferred) |
| Hebrew word before, LTR paragraph | kept | **split** | n/a |
| Wrapped line inside an expression | result lost or wrong | result moves with `=` | each line reshaped alone |

Sources: research/03 §1 rows 3 to 21, 34; RT1-1 table; research/02 §4.2; D18 addendum; D27. Table cells for
Safari that read "inferred" are not measured in the cited source.

**Conflicts between sources.** Three sources disagree and the later DECISION-LOG entry wins:

- research/03 row 12 and D27 say colour-only spans are safe; RT1-1 measured that Safari splits at them.
  D27's text was corrected by RT1-1 ("D27 is corrected: colour-only spans are NOT safe in Safari").
- research/03 row 9 lists `<wbr>` as kept; RT1-1 measured a split in all three browsers.
- research/03 rows 3 and 4 say Chrome and Firefox shape across ordinary spaces when the space glyph appears
  in GSUB, while D18 and PLAN §6 rule 1 say "all three browsers break at U+0020". research/02 §0.3 verified the
  split for Safari only. For Chrome and Firefox follow research/03; the host rule "no spaces inside a sum"
  is still adopted as the cautious rule.

### 6.4.2 Misreading number notation

A digit followed by a space, `1 000+1=`, `1e5+1=`, `4:30+1=`, `0x10+1=`, and full-width digits were misread
as shorter operands. Most are run splits (letters and full-width digits are absent from a narrow font);
the rest were missing blocker rules [RT1-2]. Fixes: a digit then a space (or NBSP, or NNBSP) invalidates the
operand; the font carries all printable ASCII and full-width digits so they stay in the run and block the
match; U+202F maps to the space glyph [RT1-2]. Residual in v1: `1` followed by nine or more NBSPs then `000+2=`
computes 2, because the guard looks back only 8 spaces (contrived) [RT2 follow-up residual 2]. Closed in v2:
two space-like state glyphs let the guards look through space runs of any length, at O(1) per glyph and
with no new lookup; `1` + 100 spaces + `000+2=` shows no result [D40; v2 §7].

### 6.4.3 Mitigation: two fonts

Because no font can see across a style change, the project ships two fonts [RT1-1]:

- **Regular**, loose syntax (`129+871=`), the user's chosen default. Shows a wrong answer when a split leaves
  a valid-looking suffix.
- **Strict**, which requires a leading marker in the same run (`=129+871=` or a leading space). Every split
  becomes "no result", never a wrong one.

Residuals that remain even with Strict: right-side splits (`1+1=<b>3</b>`), which are RT1-1 mirrored;
Firefox splitting at NBSP when a line has no ordinary space, giving a wrong `1 000+1=1` in Regular
[RT1-3; RT2 follow-up]. The v2 syntax widened the Regular-only part of this residual: a split after a
decimal point (`1.5+1=` read as `5+1=`), and, in Firefox, an NBSP split before a sign, so that `5␣-1.5+2=`
draws `0.5` and `10␣-3+5=` draws `2` in Regular; Chrome, WebKit and Strict show nothing [research/v2-syntax
§6; RT5-B B1]. D54 closed the signed case with a rule that a leading sign needs an in-run space; an unsigned decimal after the split (`1\u00a0000.5+1=` shows `1.5` in Regular, nothing in Strict) remains open. A third residual, Strict showing `=12+3=` as `42=12+3=` in Arabic-script runs on
HarfBuzz 2.7 and earlier, is closed: Strict never computes in a right-to-left-script run (D41). On those
versions Regular still computes backwards-typed expressions in such runs as a false line (row 24); this is
a documented limit of Regular, and Strict is the font to use there [D41; v2 §8].

---

## 6.5 Safari and CoreText

CoreText matched HarfBuzz on every GSUB semantic the design needs: output-sensitive type 6 backtrack and type
8 lookahead to 5,000 glyphs, `ignore` rules, type 2 insertions of 1,000 glyphs, 650 chained lookups, type 7,
class-to-class rules, 600 rules in a subtable. 42 of 43 asserted cases passed in CoreText and 43 of 43 in
HarfBuzz; across all 66 cases 65 gave identical glyphs [research/02 §0.1; D15].

Where CoreText differs:

- **128× growth cap (D29).** A lookup runs only if the current glyph count is at most 128 × L, where L is the
  number of input characters. The lookup that crosses the limit still finishes, but every later lookup is
  skipped, including non-type-2 ones. The count that matters is the largest intermediate count at any stage,
  not the final count. For `1+1=` that is 512. Boundary test: `1/1=` computes at N = 250 (peak 503 glyphs) and
  fails at N = 260 (peak 524) in CoreText, while HarfBuzz still works [research/02 §4.3; D29]. The exact
  formula is INFERRED from data points; the comparison is strictly "greater than". Maximum N per operator
  for the worst case `1?1=`: ÷ one digit 254, × one digit 253, + and − 169, N×N × 127, long division 39
  [D29; research/02 §7]. The theory track's W ≈ 200 for addition is therefore unsafe in Safari [D29].
  The shipped v2 adder uses W = 169, the D29 width for + and − (D36). With rods, `1+1=` peaks at 174 glyphs
  (43.5×; Strict `=1+1=` 175 glyphs, 35.0×), inside the design target of 64× and the cap of 128×. The worst
  product in the CoreText report is `1*2=`, 85 glyphs (21.25×; Strict 17.2×) [v2 §5; D36; D43]. In the
  release candidate the same 169 rods hold 160 integer and 8 fraction digits, and the operands are padded to
  F = 8 fraction glyphs first, so `1+1=` peaks at 193 glyphs (48.25×; Strict `=1+1=` 194 glyphs, 38.8×), still
  inside 64× [D52; D53; report: coretext-*.json]. The CoreText checks (3,163 / 3,163 lines per font, glyph
  streams equal to HarfBuzz on 3,154 / 3,154) ran on macOS CoreText; real Safari 17.6 passed the in-page check on
  the release build, 86 / 86 (Chapter 5).
- **10,240 UTF-16 unit cutoff** for raw CoreText typesetting; Safari and TextKit 1 are unaffected
  [research/02 §0.6].
- **Space.** Safari breaks context at U+0020 even with `optimizeLegibility`; NBSP keeps it [research/02 §0.3].
- **Hyphen-minus.** WebKit splits at the break opportunity after an ASCII hyphen-minus, even with
  `white-space: nowrap`. `word-break: keep-all` fixes it (11 of 11 hyphen cases compute afterwards)
  [D18 addendum].
- **Inline elements.** WebKit does not shape across inline elements, so each expression must be one text
  node [D18 addendum; WebKit bug 289997 as cited in research/02 §6].
- **CSS and features.** In Safari, `font-variant-ligatures: none`, `no-contextual` and `text-rendering:
  optimizeSpeed` switch `calt` off. `rlig`, `rclt`, `ccmp`, `locl` and `rvrn` stay on [research/02 §0.5,
  §4.1].
- **Bidi.** In an RTL paragraph, bidi splits the expression into runs. LRI to PDI, or `unicode-bidi: isolate;
  direction: ltr`, fixes it [research/02 §0.8].
- **`morx`.** See Section 6.7.

Nothing about CoreText's nesting limit was measured [RT3 §6 asks for it; research/02 does not report it].

---

## 6.6 The `rlig` and `calt` Arabic double application

The first prototype registered every lookup under both `calt` and `rlig` (later D17 added `rclt`). This was a
mistake with a clear mechanism [D25; research/03 §0 item 2; RT2-1]:

- In the default shaper, `rlig`, `calt` and the other features fall into one stage. A lookup in several
  features runs once there. The coretext agent verified this (a non-idempotent lookup listed under `calt`,
  `rclt` and `rlig` ran once) [research/02 §7 item 2].
- When the run's script resolves to Arabic, HarfBuzz's Arabic shaper runs `rlig` and `calt` in **different
  stages**. Every lookup then runs twice and the result prints twice: `129+871=10001000`, `12*34=408408`
  [D25; RT2-1].
- Seen in Chrome (Arabic text before the expression, even inside `<bdi dir=ltr>`, because Chrome passes
  `script=Arab` for the Common-script digits), in Firefox (`lang=ar`) and with `hb-shape --script=arab`
  [research/03 §1 rows 19, 20].
- A probe font with one lookup set under four tags inserted 15 markers instead of 5 under `--script=arab`
  [research/03 §2.3].

**Defence.** Register under `rlig` only. `rlig` survives `letter-spacing`, `font-variant-ligatures: none` and
`text-rendering: optimizeSpeed` in Chrome, Firefox and Safari [D25; research/03 §0 item 2; research/02 §4.1].
A regression test covers the Arabic case, and the RT2 follow-up found the doubling gone on all six HarfBuzz
versions [RT2 follow-up].

**Conflict between sources.** research/02 §7 (and D17) recommended `rlig` plus `rclt` plus `calt`; research/03
§0 recommended exactly one tag. D25 resolved this in favour of `rlig` only, "because it satisfies both agents'
constraints".

---

## 6.7 `morx` disables GSUB

If a font has an AAT `morx` table, CoreText and HarfBuzz 14.2.1 ignore GSUB for horizontal text. The test
font had a GSUB rule on a different glyph than the `morx` rule, and GSUB was still ignored. HarfBuzz source
agrees: `apply_morx = has morx && (horizontal || !has GSUB)` [research/02 §0.2, VERIFIED + SOURCED; D16].

An earlier decision (D11) kept `morx` as a Safari fallback, based on glyph-machine's MD5 in Safari. D16
reversed it. CoreText runs the GSUB correctly, so a fallback is not needed, and a `morx` table would replace
the GSUB machine in Safari, in Chrome's HarfBuzz and in every other HarfBuzz application. Only DirectWrite
would stay on GSUB. If `morx` is ever needed, it must go into a separate font file [D16]. Another reason not
to ship `morx`: browsers that run web fonts through OTS may drop it, so the same web font would use `morx` in
Safari and GSUB in Chrome [research/02 §5, INFERRED].

---

## 6.8 Chrome reshapes edited text

Chrome's LayoutNG `ReusingTextShaper` reuses the old shape result up to the previous safe-to-break offset
and reshapes only the tail. "Safe to break" comes from HarfBuzz's `HB_GLYPH_FLAG_UNSAFE_TO_BREAK`. An
incomplete expression such as `…+1` matches no lookup, so it carries no unsafe flag. When `=` is typed,
Chrome reshapes only `1=`, and the TAG pass never sees the operands. With the first prototype, typing
`99999999999999999999+1=` with real key events showed no result in Chrome in a `<textarea>`, an `<input>` and a
`contenteditable`; Firefox showed it in all three [research/03 §0 item 1, VERIFIED, SOURCED; D26].

The same stale result appears in a plain `<div>` when JavaScript calls `textNode.appendData("=")`. Replacing
the whole text, appending a separate text node or changing `font-size` renders correctly [research/03 §2.4].

**Defence (D26; research/03 §4.3).** A first GLUE lookup matches every adjacent pair of raw expression
glyphs and replaces each with itself. Every successful context match sets the unsafe-to-break flag on its
span. With GLUE, `hb-shape --show-flags` shows the flag on every glyph after the first, and Chrome reshapes
the whole expression on each edit. Space is deliberately excluded, so separate expressions stay reusable.
Verified in Chrome for live typing in all three editors, backspace and mid-expression edits. A negative
control (GLUE removed) fails all 17 cases, so the test detects the bug [D34].

Related findings: the first keystroke in a textarea holding 100 lines of N = 100 expressions costs 413 to
497 ms in Firefox, and a keystroke costs about 2 to 5 ms in Chrome [research/03 §2.5].

---

## 6.9 Other limits recorded elsewhere

- **OTS.** Chrome passes GDEF, GPOS, GSUB, COLR and CPAL through OTS unchanged ("Let HarfBuzz handle how to
  deal with broken tables"). Firefox release does not validate OTL tables; Nightly validates and drops a bad
  table without rejecting the font. All of 10,007 lookups, 65,107 glyphs, nesting 64 and COLRv0 and v1 loaded
  and shaped in Chrome and Firefox [research/03 §2.6]. D22 had reported that OTS "rejects padding sequences
  longer than the glyph count, so the font does not load at all". That finding came from the standalone OTS
  check in the spike and conflicts with the Chrome passthrough result; follow research/03 for browser
  behaviour and keep `python -m ots` in CI for other consumers. See author notes.
- **Font loading.** Chrome shortens the `font-display: block` period on slow connections, so a raw
  `129+871=` may flash without a result [research/03 §2.6].
- **Copy, caret, find.** The result glyphs belong to the `=` cluster: caret and selection treat `=` plus its
  result as one character, copy returns the source text only, and find-in-page cannot find the result
  [research/03 §2.4; RT1-5].
- **Performance.** About 0.12 to 0.18 µs per glyph per pass on HarfBuzz 15.0; 14.2.1 is 1.1 to 1.5× slower
  [research/01 §8]. A 1,000-expression page costs 175 ms (Chrome) at 20-digit operands for the first
  prototype, and the shipped v1 fonts take 95 ms for 1,000 short expressions [research/03 §2.5; RT2
  follow-up]. Per-expression cost, not per-glyph cost, is the metric to report, because fixed frames are
  internally about N times longer than they look [RT2-8]. v2 (D43 build, HarfBuzz 15, median per line):
  `12+30=` 78 µs, 20 + 20 digits 537 µs, `512*512=` 359 µs, 20 × 20 digits 4.6 ms, `÷` 73 µs; a 169 + 169
  sum took 2.6 to 4.1 ms on the pre-grid build. A short sum is about 2× slower than v1 because every sum
  carries 170 rods. Chrome layout: `512*512=` 0.33 ms, 20 × 20 digits 3.8 ms [v2 §5; D43].
- **Chrome wrap slowdown.** Chrome shows super-linear slowdown for wrapping paragraphs of many expressions
  (10,000 short ones take about 4 s); `nowrap` brings it to about 30 ms [RT2 follow-up residual 4].
- **WebKit SVG.** Safari has no GSUB in SVG text [RT1 objection 10].
- **Vertical text.** Blank glyphs get a default vertical advance of about 1 em without `vmtx` [research/03
  §2.7, INFERRED].

---

## 6.10 The spec's silence

The thesis treats the following as findings about the standard and not only about the engines:

1. The specification does not state that a forward chained rule's backtrack sees already-substituted glyphs.
   Every construction here depends on it [RT3-8; research/04 §3 row 5].
2. It does not cap, or state, the maximum length of backtrack and lookahead, while HarfBuzz and CoreText cap
   the input sequence at 64. The asymmetry makes long reach possible [research/02 §5; research/01 §9.2].
3. It does not define what happens when a client runs out of work budget. HarfBuzz 12.0 to 15.1 skip
   forward lookups but still run type 8 lookups; 15.2 and later stop every lookup; 11.x and earlier carry on;
   CoreText has a separate growth cap with a different effect [research/01 §0; D29; D51]. The change in 15.2
   turned a fail-closed font into one that showed wrong-looking numbers without any change to the font
   (Section 6.3.2): an engine's undocumented abort behaviour is part of every safety argument that uses it.
4. It does not say which edits split a run. Browsers disagree (Section 6.4).
5. The spec forbids empty multiple-substitution sequences; HarfBuzz accepts them and deletes
   [research/05 §1.2 table].
6. DirectWrite semantics are not documented and were not tested [research/02 §6].

---

## Author notes for Chapter 6

**Contradictions found** (full list is in the report to the lead):

- D22 and research/03 §2.6 on OTS and long type 2 sequences.
- research/01 §7.3 (and the earlier text of §6.3.2) say Type 8 lookups run after an abort; true for 12.0 to
  15.1, false for 15.2 and later (D51). Corrected in this revision, with Chapter 3 §3.5.
- D51 was written with 13 sealed glyphs drawn as blocks; there are 14 since D53 (`hsPoint`; RT5-B B6). The
  entry now notes this, but still speaks of a "13-glyph allow-list".
- D53 gives 11,277 pending outcomes on 15.2.0: that is Strict; Regular was 11,273 then and is 10,203 after D54 [report: abort-engines.json].
- RT5-B's summary says about 478,000 per-op cuts; its table sums to 481,283.
- D18 and PLAN §6 rule 1 versus research/03 on spaces.
- research/03 row 9 versus RT1-1 on `<wbr>`; research/03 row 12 and D27 versus RT1-1 on colour spans in Safari.
- research/05 §1.2 versus research/01 on abort semantics by version.
- D22 states a wrong result (`=111112`) when Chrome breaks a line inside an expression under `break-all`;
  research/03 row 34 says "result lost". RT1-4 measured wrong answers in Chrome for the default textarea wrap.
  Both are possible depending on whether a valid suffix remains.

**Rows with an INFERRED basis**: row 24 (which distributions ship 2.7.x), row 25 (Nightly), Safari cells in the
Section 6.4.1 table marked inferred, and the vertical-text item.
