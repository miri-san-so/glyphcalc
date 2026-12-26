# Decision log

How the plan changed over time, and why. Each entry says what it was before, what changed, what
triggered the change, and the evidence. Newest entries are at the bottom. Red-team objections and the
defenses against them are logged here too.

Status labels: **ADOPTED** (now part of the plan), **REJECTED** (considered and dropped),
**OPEN** (still being tested).

---

## D1. Carry propagation: one lookup per digit -> one lookup in total
- **Before (pasted memo):** carry is propagated by unrolling the loop, one GSUB lookup per digit
  position (20 lookups for 20 digits just for the carry).
- **After:** a single Type 8 (reverse chaining) lookup ripples the carry right-to-left across any
  length, because its lookahead sees glyphs already substituted in the same pass.
- **Trigger:** orchestrator analysis of the GSUB spec and HarfBuzz behaviour.
- **Evidence:** Numderline (2019) ships this exact Type 8 behaviour in browsers (research/04).
  HarfBuzz verification pending (research/01).
- **Status:** ADOPTED (pending engine confirmation).

## D2. The real bottleneck: digit alignment, not carry
- **Before:** the memo treated carry as the hard part.
- **After:** the hard part is pairing digit k of A with digit k of B across a variable distance.
- **Trigger:** orchestrator analysis.
- **Status:** ADOPTED.

## D3. Syntax: `=129+871;` (result replaces the expression) -> `129+871=` (result appended)
- **Before (memo):** `=a+b;` renders only the result.
- **After:** typing `a+b=` keeps the expression visible and inserts the answer after `=`
  (Type 2 multiple substitution). Nothing happens if `=` is followed by a digit, so normal text like
  `1+1=2` is untouched.
- **Trigger:** product/UX reasoning: it behaves like a calculator.
- **Status:** ADOPTED (red team to challenge).

## D4. Alignment method: transport passes (N+1 lookups) -> fixed abacus frame (constant lookups)
- **Before (baseline, research/00):** one transport pass per column, about N+1 lookups.
- **After (proposed):** pad both operands to a fixed width W with invisible zeros, so every distance
  is constant; one lookup computes all column sums, one Type 8 lookup ripples the carry, giving a
  constant number of lookups whatever N is.
- **Trigger:** the user's question "does abacus math work?" (abacus = fixed rods).
- **Evidence:** an arith-design helper built a fixed-stride add/multiply font that passes 100% of tests at
  N=8, 20 and 50. Geist Mono Highlight ships a rule with an 8,160-glyph backtrack, which works in browsers.
- **Status:** OPEN (abacus agent measuring; research/08).

## D5. Context-length ceiling: "W <= ~30" -> "backtrack/lookahead not capped at 64"
- **Before:** I assumed HarfBuzz's 64-glyph context limit capped the frame at about 30 digits.
- **After:** the 64 limit appears to apply to the INPUT sequence only. Backtrack worked at 103 glyphs
  in our test, and at 8,160 in Geist Mono Highlight.
- **Trigger:** empirical result from the arith-design helper, and the prior-art teardown of Geist.
- **Status:** OPEN (abacus agent confirming in HarfBuzz source and finding the real ceiling).
- **Update:** VERIFIED by coretext-dwrite. Backtrack and lookahead of 1,000 glyphs fire in both CoreText and
  HarfBuzz 14.2.1. The INPUT sequence is capped at 64 glyphs in both, and longer rules silently never
  fire. Design rule: long windows go in backtrack/lookahead only. DirectWrite unknown.
  -> D5 ADOPTED for HarfBuzz + CoreText.

## D6. Multi-board (limbs) extension
- **Before:** a single frame.
- **After (proposed):** split operands into B boards, each with its own lookup that skips the other
  boards' glyphs using mark-filtering sets; one carry ripple crosses all boards. Lookups = B + constant.
- **Trigger:** the user's idea of two abacus boards.
- **Note:** may become unnecessary if D5 confirms long backtracks are fine. It could still help with
  speed or glyph count.
- **Status:** OPEN (optional; abacus and theory agents).
- **Update (theory, research/05 §9.1):** multi-board is REJECTED for HarfBuzz/CoreText, where uncapped
  backtrack/lookahead already give 3–4 passes. It is kept only as the fallback for an engine that caps
  context (DirectWrite?):
  - Under a 64-glyph cap the best board width is 31, giving L ≈ N/31 against a proven floor of N/313.
  - "Boards of boards" cannot give O(log N) (PROVEN by a cut argument).
  - Multiplication with boards costs ~N²/W_b passes, worse than the 2N+O(N/C) conveyor.
  - The user's two-board soroban idea survives as a v3 DISPLAY/scratch-space idea, not as an engine.
- **Recursion-as-loop:** REJECTED again (also D23). It saves at most ~64×, and exceeding depth silently
  skips all later lookups.
- **Window ceiling:** Offset16 inside Type 8 / format-3 subtables caps a single window at ~32,700 glyphs. The
  padded fixed-frame adder (window 2W+3) tops out at W ≈ 16,300; the unpadded 4-pass adder at W ≈ 32,700.
  In practice D29 (Safari, ~125) and speed bind far earlier.

## D7. Feature tag: calt -> rlig (plus calt)
- **Before:** lookups registered under `calt`.
- **After:** register under `rlig`. Chrome turns off `calt` when letter-spacing != 0; Firefox turns it
  off with `font-variant-ligatures: none`; `rlig` survives both.
- **Evidence:** Chromium font_features.cc and Gecko nsFont.cpp (browser-integration helper),
  Geist Mono Highlight uses a single `rlig` feature (research/04).
- **Status:** ADOPTED.

## D8. Large fonts: wrap lookups in Type 7 (Extension)
- **Before:** not considered.
- **After:** wrap every lookup in Type 7 to avoid 16-bit offset overflow (Fontemon hit about 3,277 lookups).
- **Status:** ADOPTED.

## D9. Memo fact-check correction
- **Before:** I suspected the memo's Sulat article and model-card numbers were fabricated.
- **After:** all are real; the numbers are stale (the model card has since been updated); the memo's
  only real errors are implying the 41K-parameter classifier is what's inside the font, and omitting
  lookup Type 7.
- **Evidence:** research/04.
- **Status:** CORRECTED.

## D10. Platform risk: Safari / CoreText Type 8 support
- **Before:** assumed all engines support Type 8.
- **After:** a 2021 report says CoreText (macOS 10.15) ignored Type 8 entirely. If that is still true on
  current macOS, Safari needs a fallback (avoid Type 8, or ship an AAT `morx` table).
- **Status:** OPEN (coretext-dwrite agent testing on macOS 14).

## D11. Safari risk partly reduced; `morx` confirmed as a real fallback
- **Before (D10):** a 2021 report says CoreText ignored Type 8; Safari might not work at all.
- **After:** glyph-machine (2026) runs long GSUB pipelines (~360 passes for Game of Life) in Chromium,
  Firefox AND WebKit, and runs MD5 in Safari using 2,690 AAT `morx` state machines. So long GSUB pipelines
  do run on CoreText, and `morx` is a proven Safari-only fallback. The Type 8 question specifically is
  still open.
- **Extra rule adopted:** substitute a glyph only when its value actually changes (CoreText is slow at
  glyph replacement).
- **Status:** D10 still OPEN for Type 8; fallback path ADOPTED as contingency.

## D12. Toolchain and test harness
- **Before:** fontTools/feaLib + hb-shape + headless Chrome/Firefox screenshots.
- **After:** keep fontTools (FontForge cannot compile Type 8 `reversesub`), and add a Playwright test
  harness that runs the same cases in Chromium, Firefox and WebKit against a Python reference, as
  glyph-machine does.
- **Status:** ADOPTED.

## D13. Lookup-count ceiling: "~3,277 per font" -> "not a hard cap with Type 7"
- **Before:** prior-art cites Fontemon's ~3,277-lookup estimate as the real ceiling on passes.
- **After:** that estimate comes from 16-bit offsets without Extension lookups. Geist Mono Highlight ships
  3,603 lookups (all Type 7) and OTS has no lookup-count limit (Nightly Firefox's OTS caps at 32,766). The practical
  limit is shaping time, not a format cap. With the abacus frame we need far fewer lookups anyway.
- **Status:** ADOPTED (orchestrator reconciliation of conflicting agent claims).

## D14. Thesis contribution identified
- No peer-reviewed work formalises the computational power of font shaping. Formalising it (a fixed
  cascade of finite-state transducer passes, rational functions, Elgot-Mezei), plus a constant-pass
  fixed-frame construction for bounded width, plus the first arbitrary-precision adder that works in
  unmodified browsers, is a publishable contribution.
- **Status:** ADOPTED as the thesis framing (red team to challenge novelty).
- **Update:** Matthew Skala's blog post "The Terrible Secret of OpenType Glyph Substitution" (2010, updated 2011;
  https://ansuz.sooke.bc.ca/entry/131) already informally likens GSUB rules to finite-state transducers,
  argues termination, and notes Turing completeness IF backward movement existed. It has no formal proofs,
  no citations to transducer theory, no arithmetic, no padding and no long context. So contribution 1 must be
  worded as "first FORMAL treatment" and must cite Skala as the informal precursor.

## D15. D10 resolved: CoreText / Safari run the design's GSUB semantics correctly
- **Before (D10):** Safari might ignore Type 8.
- **After:** on macOS 14.6.1 / Safari 17.6, Type 8 lookahead and Type 6 backtrack see same-pass output
  across 5,000-glyph ripples; `ignore` rules, Type 2 inserts of up to 1,000 glyphs, 650 ordered lookups,
  Type 7 and class-to-class rules all work. CoreText and HarfBuzz produce identical glyphs in 65 of 66 cases.
- **Evidence:** research/02 (VERIFIED with a Swift CoreText harness and Safari width measurements).
- **Status:** D10 CLOSED. DirectWrite (native Windows apps, Office) is still untested: OPEN.

## D16. Revised D11: never put `morx` in the same font
- **Before (D11):** ship `morx` as a Safari fallback.
- **After:** a `morx` table makes CoreText and HarfBuzz IGNORE GSUB entirely. Since CoreText runs our
  GSUB anyway, no `morx`. If ever needed, it would have to be a separate font file.
- **Status:** ADOPTED (supersedes D11's fallback).

## D17. Revised D7: register lookups under rlig + rclt + calt
- **Before (D7):** rlig (+ calt).
- **After:** Safari turns calt off with `font-variant-ligatures: none/no-contextual` and
  `text-rendering: optimizeSpeed`; rclt and rlig survive. A lookup listed under several features still
  runs only once (tested), so listing it under all three costs nothing.
- **Status:** ADOPTED.

## D18. Layout rules every host must follow
- No ordinary spaces inside an expression: Safari, Chrome and Firefox all break shaping at U+0020 (NBSP is fine).
  CONFIRM treats "space before" the same as "start of run".
- Keep each expression on one line: `white-space: nowrap`, because every engine reshapes wrapped lines separately.
- In right-to-left text, isolate the expression with LRI...PDI or `unicode-bidi: isolate; direction: ltr`.
- Raw CoreText (not Safari or TextKit) skips GSUB past 10,240 UTF-16 units unless
  `kCTTypesetterOptionAllowUnboundedLayout` is set; CoreText Type 2 insertion stops at ~128x input length.
- **Status:** ADOPTED (documented constraints).
- **Addendum (v1 builder, VERIFIED in Safari 17.6 and WKWebView):**
  - WebKit splits the shaping run at the line-break opportunity after an ASCII hyphen-minus, even with
    nowrap/pre, `hyphens: none` or optimizeLegibility. So `3-5=` does not compute in Safari by default.
    Fix: `word-break: keep-all` (or `line-break: strict`), after which 11/11 hyphen cases compute.
    U+2212 and the other operators are unaffected.
  - WebKit does NOT shape across inline elements, so in Safari an expression must be a single text node.
    A split that leaves a valid-looking suffix gives a WRONG answer (RT1-1); Strict mode covers this.
  - CoreText CLI/TextKit (TextEdit, Pages) are unaffected: 8,934/8,934 v1 cases match the oracle.
  - Host rule added: calculator text uses `word-break: keep-all`.

## D19. D4 resolved: fixed-frame padding replaces transport passes (ADOPTED)
- **Before (baseline):** N+1 transport passes for addition; N×N multiplication would need ~N² passes.
- **After:** the TAG pass already knows each digit's position, so one Type 2 lookup left-pads each operand
  to exactly N digits with invisible zeros and inserts the result slots. Every slot then reads its column
  from a fixed distance via a long backtrack. Lookup counts:
  - addition: 7, any N
  - divide by one digit: 7, any N
  - multiply by one digit: shared setup + 3
  - N×N multiply: 3N+5 (instead of ~N²).
- **Evidence (VERIFIED, research/06):** 100% pass in HarfBuzz for:
  - division at N = 5–120 (1,018 lines per N)
  - add/multiply at N = 8, 20, 50 (2,150 lines per N)
  - N×N multiply at N = 3–20 (937 lines per N).

  CoreText matched on about 1,500 lines. 50-digit add takes ~0.9 ms; 20×20 multiply takes ~23 ms
  (cost grows ~N³, so cap N×N multiply at about 20).
- **Bugs found and fixed:** the `=` guard must also match already-tagged digits (`8/2=9/3=`); `- / =` before an
  operand must invalidate it.
- **Fallback kept:** if an engine (DirectWrite?) limits backtrack, use multi-pass digit hopping.
- Artifacts are copied to research/artifacts/arith-design/.
- **Layout safety rules adopted:**
  - each operator has its own result-slot glyphs, so one operator's long-read rule cannot fire on another's slots
  - long-read wildcards cover only glyphs that can occur inside an expression, so reads never cross into a neighbouring expression
  - the longest window is 2N+3 (403 glyphs at N=200), well under the verified 1,000.

## D20. Operation roadmap
- **v1 (~17 lookups, ~1,800 glyphs at N=20):** `+`, `−`, multiply by one digit, divide by one digit
  (remainder or decimals), `E` for ÷0, malformed input untouched.
- **v2 (~87 lookups, ~7,500 glyphs):** N×N multiply, decimals for + − ×, negative first operand,
  chained `+`/`−` (up to 4 operands).
- **v3 (research):** long division by multi-digit divisors (4N+7 passes), precedence, parentheses up to depth 2.
- **Status:** ADOPTED as draft roadmap (red team to challenge).

## D21. NEW RISK: HarfBuzz silently drops the whole GSUB when subtables are heavily shared
- **Before:** fontTools dedupes identical subtables by offset sharing; we treated that as a free size win.
- **After:** HarfBuzz's sanitizer has an ops budget proportional to table SIZE (about 64× the bytes it checks).
  It re-checks each shared subtable once per reference. A small GSUB with many references to
  shared rules (for example 1,000 near-identical passes) runs out of budget, and HarfBuzz discards the
  ENTIRE GSUB with no error: text renders unchanged. Seen at P=1000 and P=5000 passes. This is NOT max_ops,
  which was never reached.
- **Mitigation:**
  - prefer the fixed-frame designs, which have few lookups (D19)
  - avoid long chains of identical passes
  - if many passes are unavoidable, make bodies genuinely distinct (padding rules worked up to P=1000)
  - add a CI check that a known expression actually computes in hb-shape, CoreText and each browser,
    so a dropped table is caught immediately.
- **Performance (VERIFIED):** ~172 ns per glyph per pass on HarfBuzz 15 (and 14.2.1 is 1.2–1.5× slower). So a
  ~17-pass calculator costs ~3 µs per glyph; a 30-glyph expression shapes in well under 1 ms.
- **Status:** ADOPTED as a design constraint and a test requirement.

## D22. Baseline (transport) prototype works end to end; it becomes the fallback, not v1
- **Result (VERIFIED, research/07, prototype/):** + and − with the expression visible and the result
  inserted after `=`. It passed:
  - 6,902/6,902 cases at N = 10/20/50/100
  - all 24,200 operand pairs at N = 2
  - 911/911 at N = 200 and N = 400.

  Chrome and Firefox screenshots show all 22 rows correct, including with letter-spacing, `calt` off
  (it survives via rlig), expressions split across spans, and the COLR result colour. I checked the Chrome
  screenshot myself.
- **Deviations the spike made from the baseline:**
  - no position tags (too-long operands are detected afterwards)
  - each pass inserts its result digit after `=`
  - subtraction uses nine's complement
  - one packed subtable per pass (2–3.5× faster).
- **Why it is NOT v1:** shaping time grows ~N² (164 µs at N=20, 54 ms at N=400) and it needs N+1 passes,
  which puts it in the D21 GSUB-drop zone at large N. The fixed-frame designs (D19) use a constant number of
  passes. v1 = fixed-frame engine + the spike's glyph drawing, COLR styling, browser test page and
  GSUB-drop padding.
- **New findings:**
  - D21 confirmed independently: the GSUB is dropped at N=62 (unpacked) or ~N=162 (packed).
  - The browsers' font checker (OTS) REJECTS padding sequences longer than the glyph count, so the font does
    not load at all. Padding must be split into short, distinct pieces.
  - Chrome with `word-break: break-all` shows a WRONG result (`=111112`) when a line breaks inside an
    expression. `white-space: nowrap` is mandatory.
  - Results cannot wrap (they belong to the `=` cluster).
  - Too-long expressions leave invisible zero-width glyphs behind.
  - Firefox does not apply synthetic bold to COLR result digits.
- **Visual issue (orchestrator review):** in 7-segment style the digit 1 on a ghost-8 background looks like a
  faint box; lower the ghost opacity or widen the 1 for v1.
- **Status:** ADOPTED as the reference implementation and fallback.

## D23. HarfBuzz semantics report (research/01): baseline semantics hold, plus hard budgets
- **Confirmed (VERIFIED):** Type 8 = right-to-left transducer and forward Type 6 = left-to-right transducer
  (100,000-glyph ripples); `ignore` rules; Type 2 inserting up to 20,000 glyphs; backtrack/lookahead
  unlimited; input capped at 64.
- **Independent confirmation of D19:** a 3-top-level-lookup adder (TAG, PAIR, CARRY) adds 100-digit numbers
  with 0 mismatches in 2,000 cases.
- **Hard budgets (all failures are SILENT):**
  - ≥ 16,384 subtables in total drops the whole GSUB (HB_SANITIZE_MAX_SUBTABLES).
  - Sanitizer byte budget of 64× the GSUB size; aliased bodies count per reference, which refines D21.
  - max_ops = max(4096·len, 65536) in 12.0–15.1 and max(65536·len, 524288) in 15.2+.
  - ~3,346 distinct lookups is the practical ceiling with the fontTools packer.
- **New risk (MAJOR):** after max_ops, nesting or max_len overflow, forward lookups stop but Type 8 still runs,
  so a half-finished computation can show a WRONG answer. Design rule: big headroom, plus a canary test.
- **feaLib traps:** it silently splits inline substitutions into hidden extra lookups (a 300-rule pass became
  11 lookups) and is slow. Generating GSUB with otTables directly is the fallback.
- **Recursion-as-loop (Litherum style):** works up to 64 iterations, but iteration 65 aborts all later forward
  shaping, so REJECTED as a building block.
- Artifacts: research/artifacts/hb-semantics/ (scripts + fonts; HarfBuzz source clones not copied).
- **Status:** ADOPTED. The constraints were sent to the v1 builder.

## D25. REVISES D7 and D17: register lookups under `rlig` ONLY
- **Before (D17):** rlig + rclt + calt, "a lookup in several features still runs once".
- **After:** rlig only. That claim holds within one stage, but when the script resolves to Arabic (Arabic text
  nearby, `lang=ar`), HarfBuzz runs calt and rlig in DIFFERENT stages, so every lookup runs twice and the
  result prints twice (`=10001000`). Seen in Chrome, Firefox and hb-shape. rlig alone survives every
  CSS condition tested in Chrome, Firefox (research/03) and Safari (research/02).
- **Trigger:** browser-integration agent, which contradicted the coretext agent's D17 advice. The
  orchestrator resolved it in favour of rlig only, because it satisfies both agents' constraints.
- **Status:** ADOPTED; sent to the v1 builder.

## D26. Chrome does not compute while you type (MAJOR, fixed)
- **Before:** we assumed live typing works (Firefox does).
- **After:** Chrome's ReusingTextShaper reuses the old shaping and reshapes only the tail of an edited text,
  so `…+1=` typed into a textarea, input or contenteditable never shows a result. **Fix (VERIFIED):** the first
  lookup makes every adjacent pair of expression glyphs a successful no-op match. That marks them
  unsafe-to-break, so Chrome reshapes the whole expression on every edit. It worked in all three editors,
  including mid-expression edits and backspace.
- **Status:** ADOPTED; sent to the v1 builder with a requirement to test live typing in Chrome.

## D27. More browser rules (research/03)
- Map U+00A0 to the space glyph (Firefox splits there otherwise); U+2212 to minus.
- These cut an expression off from its context, in both browsers: a bold, italic or size change inside it,
  inline padding/margin/border, vertical-align, tabs, characters missing from the font, and an RTL context.
  Colour-only spans are fine.
- Loading is not a constraint: Chrome passes GSUB/GDEF/GPOS/COLR/CPAL through unchanged, and Firefox
  release does not validate them. 10,007 lookups and 65,107 glyphs loaded. Nesting above 64 is silently
  skipped, and Chrome's experimental HarfRust shaper makes the whole text vanish in that case.
- Performance: 1,000 expressions take about 175 ms at N=20 and 3.7 s at N=100 (prototype engine); one
  keystroke takes 2–8 ms.
- Demo rules: preload + `font-display: block`; wait for `document.fonts.load`.
- Artifacts: research/artifacts/browser-integration/.
- **Status:** ADOPTED.

## D28. Theory results (research/05): a 4-pass adder, a proven trade-off, real size ceilings
- **Before:** addition took about 7 passes with glyphs growing with N (D19), and "constant passes"
  had no lower-bound justification.
- **After (VERIFIED + PROVEN):**
  - **4-pass adder:** 106 glyphs and 62 rules, both independent of W. Correct on every test up to
    W = 32,000 digits.
  - **How it works:** B digits are hidden from one lookup via the LIGATURE class with IgnoreLigatures (not
    marks: HarfBuzz zeroes mark advances), so every slot is a constant distance from both its digits, and one
    Type 8 lookup does the column fetch and the carry together.
  - **3-pass variant:** works, but puts invisible slots after every `=`, so it is rejected as a product choice.
  - **Capped-context variant:** 2⌈(W+1)/C⌉+3 passes, the fallback if some engine limits reach to C.
  - **Lower bound (PROVEN):** total context summed over all passes is at least about 0.2·N. Constant
    context forces Θ(N) passes (so the baseline is optimal in that regime); constant passes force linear
    context (so the 4-pass adder is optimal in that regime). The trade-off is tight.
  - **Not Turing complete:** each fixed font computes a rational function with a hard maximum N. Extra passes
    change resource scaling, not power.
  - **Multiplication:** 2W+2 passes, 1,261 glyphs, 0 failures up to 50×50 digits. This improves on research/06's 3N+5.
  - **Real ceiling:** the 16-bit offsets inside Type 8 subtables. W = 32,000 builds; W = 33,000 never finished.
    Old HarfBuzz versions would cap near W ≈ 16,380.
- **Speed ceilings:**
  - within one 16 ms frame: add/sub ≈ 230 digits, multiply ≈ 32–35, long divide ≈ 15–20 (estimate)
  - within 1 s: add ≈ 1,800, multiply ≈ 140–190.
  - `129+871=` takes 1.7 ms even in a W = 1,000 font.
- **Recommendation:** for v2, use the 4-pass adder with W ≈ 200 (it needs a guard for |B| > W) and the
  two-pass-per-digit multiplier with W ≈ 30. v1 stays on the already-verified research/06 engine at N=20,
  to keep tonight's build low-risk.
- **Open questions:** whether addition fits in 2 passes with a constant glyph count; whether long-context
  multiplication can be O(1) or O(log N) passes.
- Artifacts: research/artifacts/theory/.
- **Status:** ADOPTED (the theory section of the plan; the v2 engine choice).

## D29. CoreText growth cap: max ≈ 128× the input length, or ALL later lookups are skipped
- **Before (D18):** "CoreText stops Type 2 insertion at ~128× the input; irrelevant to the design."
- **After (VERIFIED by abacus + coretext agents):** if the intermediate glyph count ever exceeds
  128 × the input length, CoreText/Safari silently skips EVERY later lookup and shows raw intermediate glyphs.
  The worst case is the SHORTEST valid input: `1+1=` (4 chars) allows 512 glyphs.
- **Consequences:**
  - Fixed-N padding with Type 2 breaks Safari above N ≈ 125.
  - Theory's W ≈ 200 recommendation (D28) is UNSAFE for Safari, so v2 caps at W ≈ 100. Larger W needs a
    design that does not pad: the theory adder's slot count still grows with W, so this must be checked.
  - v1 at N = 20 (~65 glyphs per expression) is safe. The builder must assert worst-case growth is under 64×
    and test the minimal inputs on CoreText.
- **Status:** ADOPTED as a hard constraint. It revises D28's W.
- **Update (arith-design, VERIFIED):** the Safari maximum N for each operator, worst case `1?1=`:
  - ÷ one digit: 254
  - × one digit: 253
  - + / −: 169
  - N×N ×: 127
  - long division: 39

  Boundary test: `1/1=` computes at N=250 (peak 503 glyphs) and fails at N=260 (peak 524) in CoreText;
  HarfBuzz still works. v1 (N=20) and the v2 targets (N ≤ 50, N×N ≤ 20) are well inside these.

## D30. Soroban-grid multiplication: 7 passes (abacus agent, via theory §6.2–6.3)
- **Before (D28):** N×N multiply in 2W+2 passes (theory) or 3N+5 (arith).
- **After:** a soroban-style 2-D grid does N×N multiplication in **7 passes**, with ~880 + 20W glyphs and a 2W+2
  window. The buffer grows by a factor of ~N, which is the price. Results:
  - exhaustive tests at W ≤ 3; random tests up to W = 16; passes on CoreText
  - from W ≈ 24 HarfBuzz 15 aborts the run (max_ops), giving a blank result, never a wrong digit.
- **New lemma (PROVEN, theory §6.3, "raster scan"):** a forward pass that reads already-rewritten glyphs at
  fixed offsets behind it evaluates any 2-D local recurrence (cell depends on above/left) in ONE lookup: a
  whole systolic array per pass. This explains why the grid needs only a constant number of passes. A
  candidate thesis contribution.
- **Conjectured:** SRT division in a similar grid would take ~7–8 passes. The conjecture that constant-factor
  buffer growth forces non-constant passes is still OPEN.
- **max_ops discrepancy resolved (orchestrator):** it is version-dependent. max(4096·len, 65536) in HarfBuzz
  12.0–15.1 and max(65536·len, 524288) in 15.2+ (research/01). Design target: the stricter 4096·len, because
  shipped browsers lag. The theory 50×50 multiplier must be re-tested under 15.0.
- **Recommendation:** multiply with the grid for W ≤ 16–20, and shift-and-add above that. v2, not v1.
- **Status:** ADOPTED for v2 planning.

## D31. Abacus track results (research/08, prototype-abacus/)
- **Fixed frame without padding:**
  - The font inserts exactly W+1 rods after `=`, so rod c is always W+2 glyphs after b_c.
  - Temporarily making B, the operator and `=` GDEF marks (IgnoreMarks) puts rod c always W+1 after a_c.
  - So no operand padding is needed, and ONE rule per digit value reads every column.
  - Variants: compact 5 passes, merged 7, split 8.
- **Tests (VERIFIED):** 1.32 M cases at 100% on HarfBuzz 15 (W = 2…1024), hb-shape 14.2.1 and CoreText,
  including all 2,464,200 cases of + and − at W=3. I checked the Chrome screenshot myself: every line is
  correct, including multiplication (31415926×27182818 = 853973398759468 ✓, 129×871 = 112359 ✓).
- **Limits:** cost is O(W²) per expression (2 ms at W=128, 30–60 ms at W=512); W ≲ 3,200 by glyph IDs;
  W ≤ 507 on CoreText (D29); feaLib needs 83 s and 3 GB at W=512.
- **Trade-off versus baseline (N=100):** 3.4× faster for full-width operands, but 4× slower for 1-digit operands,
  because the whole frame is always computed.
- **Verdicts on the unconventional ideas:**
  - bi-quinary / complement rules: picture only
  - residue number system: no (CRT conversion costs more than the adder)
  - unary: no
  - casting out nines: low value
  - slide rule: novelty, not built
  - **drawn soroban result (ss01): BUILT** (one lookup + 10 glyphs, works in Chrome)
  - multiplication via the soroban grid: 7 passes (D30).
- **Safety idea adopted:** draw internal state glyphs as visible "?" boxes, so an engine abort that leaves
  intermediate glyphs is visible instead of silently blank or wrong.
- **Orchestrator synthesis for v2:** take theory's 106-glyph 4-pass adder, abacus's mark trick and its 5-pass
  subtraction, TAG/CONFIRM validation, ss01 beads, and the grid multiplier for W ≤ 16–20.
- **Status:** ADOPTED for v2. The ss01 bead display is a candidate for v1 if cheap.

## D32. Re-tested under the stricter HarfBuzz budget; "abort-immunity" design principle
- **Re-test under HarfBuzz 15.0 (4096·len budget):**
  - 4-pass adder: W = 8–3,000, 0 wrong, 0 aborts. The in-budget limit for short inputs is ~16,000 slots;
    W = 200 uses only 1–2% of the budget.
  - Two-view multiplier: W ≤ 32 is clean; W = 40 aborts on short inputs; W = 50 aborts on everything. Cost ~W³.
    Design target W ≤ 32 (~60–70 with a pointer-glyph optimisation, not built).
  - The 16,384-subtable cap also limits this multiplier to W ≤ 132.
- **Abort-immunity (VERIFIED):** after an abort, HarfBuzz skips later FORWARD lookups but still runs Type 8, and
  insertions already committed survive. A design whose passes after the insertion are ALL Type 8 still
  produces correct digits when aborted:
  - `129+871=` on the W=32,000 adder returned 1000 while hb_shape_full reported failure
  - 17 of 25 aborted multiplications were still correct, and none were wrong.
- **Design principle adopted:** prefer Type 8 for every pass after the insertion, so failures degrade to
  "correct" or "incomplete", never "wrong". Browsers ignore the failure flag, so this is a safety net, not
  a budget. Check the abacus grid's final forward pass.
- **Status:** ADOPTED (v2 design principle; a red-team defense point against "wrong answers").
- **Methodology correction:** the earlier "50×50 multiply, 0 failures" (D28) was masked. Those runs ABORTED
  but still printed correct digits. Every test harness must assert no abort (hb_shape_full success), not just
  check the output. D28's 50×50 claim is withdrawn; the safe limit is W ≤ 32. The abacus grid's final pass is
  forward, so an abort there would show the internal grid instead of the answer; the suggested fix is to
  rewrite it as Type 8. Sent to the v1 builder as a test requirement.

## D33. Multi-board BUILT (the user's idea); abort-safety taxonomy
- **Multi-board (research/08 §6A, prototype-abacus/):**
  - Built and verified at 100% across 13 board configurations (2×4 … 16×16, 4×25) on HarfBuzz 14.2.1 and 15
    and CoreText, plus exhaustive W=3 with 3 boards (2,464,200 cases).
  - Cost is **2B+6 passes**, not B+const: one lookup can use only one mark-filter set, and each operand needs its own.
  - Speed gain is small: 100+100 digits takes 1.17 ms against 1.24 ms for the single frame (and 4.23 ms for the
    baseline). HarfBuzz still steps over every filtered glyph, and max_ops is unchanged.
  - **Value:** insurance for any engine or validator that caps context. Under a 64-glyph cap it gives
    W = 63·B digits in 2B+6 passes (e.g. 252 digits in 14 passes).
  - **Status:** D6 CLOSED. Built and verified, kept as a fallback, not in v1/v2.
- **Abort-safety taxonomy (theory + abacus, research/05 §1.2, research/08 §6.2), VERIFIED by trace:** a HarfBuzz
  budget abort can stop a FORWARD pass partway through (substitutions made so far stay), while Type 8 passes always
  run to completion. Every design is one of three classes:
  1. **Abort-exact:** only Type 8 passes follow any possible abort point, so the answer is still correct
     (theory's adders and multiplier).
  2. **Fail-closed:** digits become visible only in a final forward pass, which is skipped after an abort, so
     there is no answer (all abacus fonts, including the grid multiplier).
  3. **Unsafe:** a Type 8 pass turns a half-finished forward pass into visible digits, giving plausible WRONG
     numbers.
- **Design rule ADOPTED:** every GlyphCalc font must be abort-exact or fail-closed, never unsafe. The class is
  stated per font and checked by tests. This revises D32's "prefer Type 8 everywhere": a Type 8 digit-revealing
  pass is safe only if everything it reads was also produced by Type 8 passes.

## D34. v1 verification evidence (builder's sub-agents; checked by the orchestrator)
- **Chrome live typing (D26 fix):** VERIFIED by automation (CDP) in a textarea, a contenteditable and an
  appendData div, for Regular and Strict: `129+871=`, 20 nines + 1, `3-5=`, `12×9=`, `17/5=`, backspace/retype, and a
  mid-expression edit (`1290+871=2161`). The NEGATIVE CONTROL (GLUE lookup removed) fails all 17 cases, so the
  test really detects the bug. I checked the Regular screenshot myself: every row is correct.
- **Independent oracle:** decoding glyph outlines agrees with the arithmetic oracle and the display map on
  10,331/10,331 (Regular) and 10,371/10,371 (Strict).
- **Coverage:** 150k lines per style; 0 wrong, 0 aborts. Every operand-length pair is exercised (+/−: 400; ×/÷: 20).
  Substitution-mapping coverage is 91%; the remainder is analysed as unreachable states (impossible carry
  combinations, 21st position, overflow tags).
- **Subsetting:** default pyftsubset keeps it computing (205/205). **hb-subset (14.2.1) breaks long expressions:**
  146/205 compute; the failures show NO result (fail-closed, never wrong). hb-subset drops 410 state glyphs,
  probably a GSUB closure limit. README rule: subset with pyftsubset only, or do not subset.
- **Glyph set:** full printable ASCII (14/16-segment style), full-width digits; 110 unique outlines; HarfBuzz
  12,279/12,279 after the change. I checked the proof sheet myself.

## D35. Guard refinement: several sums on a line, separated by spaces (orchestrator review)
- **Before:** the RT1-3 guard (`=` + spaces + digit leaves the `=` alone) stopped `2+2= 5` from reading as a sum,
  but it also blocked `1+1= 2+2=` and `12+30= 7-9= 6×7= 85÷4=`: only the last sum computed. I found this in the
  WebKit screenshot (rows 23/24).
- **After:** the guard fires only when the digit after `= spaces` is NOT A-tagged (not the start of another
  valid expression). Every sum on such a line now computes. `2+2= 5` and `2+2= 1 000+1=` stay untouched.
- **Evidence:**
  - RT1 suite 67/67 (17 new cases); 9,000-line guard fuzz matches the oracle
  - I spot-checked both fonts with hb-shape; the full run_all re-run by me is ALL GREEN:
    - HarfBuzz 162,077 / 162,117, 0 aborts
    - forced aborts: 0 wrong
    - Chrome 53/53, Firefox 52/52, WebKit and Safari 48/48
    - live typing: the control is detected.

## D36. v2 adder: rods read at constant distances for + and − (W = 169), O(1) SEAL/REVEAL
- **Before (v1, D19):** + and − padded both operands to N = 20 with invisible zeros (position tags
  `aT/bT{v}_{p}`, 600 B-side glyphs), then COPY_A/COPY_B read each column at a fixed distance. Width cost
  glyphs (~100 per extra digit) and CoreText growth (3N+4), capping + and − at N ≈ 169 in theory and 20
  in practice. REVEAL tried one rule per distance from `=`: O(N²) work per result glyph.
- **After:**
  - + and − use the research/05 §4.1 idea, adapted to the v1 pipeline. PAD inserts a top rod and W
    rods after `=`, with no operand padding. **FETCH_B** (Type 8) has rod k read b_k at the constant
    distance W+2. **FETCH_A** (Type 8, `IgnoreLigatures`) has rod k read a_k at W+3, because the
    confirmed B digits are GDEF **ligatures** and are invisible to it. The rods then hold exactly the
    v1 column states (`s{t}`, `sd{v}`), so v1's LOCAL (sign), RIPPLE (carry/borrow) and ZEROS run
    unchanged.
  - Exhaustion chains: once a rod finds no digit, every rod to its left is told so by its processed
    right neighbour. So no read ever leaves its own expression.
  - The top rod (column W+1) can only read a digit when an operand has more than W digits, so it is
    the overflow detector. Overflow turns the expression's rods into `dead`, which is never sealed:
    no result, as v1's revert gave.
  - + and − tags carry no position (`aP{v}`, `bT{v}`), so **W costs no glyphs**. × and ÷ keep the padded
    frame at N = 20.
  - **SEAL** (still the last forward pass) seals the result from its `=` rightwards and makes only the
    LAST glyph visible. **REVEAL** (Type 8) uncovers sealed glyphs right to left from that end. Both
    cost O(1) per glyph. Fail-closed still holds: an abort before or inside SEAL leaves no visible end
    glyph, so REVEAL has nothing to start from.
- **Why W = 169:** the research/06 CoreText budget for + and −. With rods, `1+1=` grows to 4 + 170
  glyphs, which is 43.5× (target ≤ 64×, cap 128×, D29). The width is now a build option
  (`--addsub-digits`).
- **Guard policy change (consequence, ADOPTED):** a position-free tag cannot know that a + / − operand is
  too long. So `2+2=  1-<170 digits>=` now computes `2+2=4`: a well-formed + / − expression after
  `= spaces` releases the RT1-3 guard even when it is too long to compute itself. The guard exists for
  `2+2= 5`, which is unchanged. × and ÷ keep the v1 rule: A over N digits is an overflow tag, and the
  guard holds. The oracle (`testlib.Oracle.starts_expression`) states the new rule. Two hand-written RT1
  cases changed because 21-digit sums now compute. Three cases were added (170 digits, and 21 digits
  with ×).
- **Evidence (2026-12-23):**
  - **Engine probe:** CoreText honours `IgnoreLigatures`. Theory's `adder_W20.ttf` gave identical,
    correct glyph streams in CoreText and HarfBuzz.
  - **First build:** 321/321 smoke cases, including 169-digit sums, negatives, overflow at 170 digits
    and the guards.
  - **HarfBuzz suite** (uharfbuzz 15.0, exhaustive), 0 aborts:
    - Regular 164,136/164,138 before the RT1 update, then 39,441/39,441 (non-exhaustive) after it
    - Strict the same
    - the 77 first-run failures were all the guard policy above.
  - **CoreText vs hb-shape 14.2.1:** 69/69 glyph streams identical (random 1–169-digit sums).
  - **Size:** 1,524 glyphs (v1 2,074), 14 top-level lookups (v1 13), 101 lookups in total, GSUB 54,120 B
    (v1 59,854), WOFF2 15.3 KB (v1 19.2 KB).
  - **Speed** (HarfBuzz 15, median per line):
    - `12+30=` 75 µs (v1 35 µs)
    - 20+20 digits 535 µs (v1 155 µs)
    - 169+169 digits 4.1 ms
    - ×/÷ unchanged, 70–80 µs.

    Short sums cost 2–3× v1 because every sum now carries 170 rods. That is the price of W = 169.
  - **Full suite:** pending; the next entry records it.
- **Status:** ADOPTED (v2 engine for + and −).

## D37. Abort test classifies per expression (found by the v2 run)
- **Before:** `test_abort_safety.py` classified each LINE as correct (the oracle's rendering), no result
  (exactly the typed text), or WRONG (anything else).
- **Trigger:** the first full v2 run reported Regular "UNSAFE: 22 WRONG of 12,020". In every case the
  abort landed inside SEAL on a line of several expressions. The expressions left of the abort point
  showed their correct results and the ones to the right showed none, e.g.
  `129+871=1000 3-5=-2 12×9= 17/5=`.
  - v1's SEAL was a one-glyph substitution per `=`, which a forced abort almost never hit.
  - v2's SEAL walks every result rod (D36), so aborts land inside it often.
  - No digit shown was wrong.
- **After:** a fourth class, **PARTIAL**: every expression shows either its exact result or no result,
  with at least one of each. WRONG now means "some expression shows digits that are not its result",
  which is the property D33 promises. The verdict is fail-closed when WRONG = 0.
- **Evidence:**
  - Regular: 12,020 aborted shapings: correct 10, no result 11,988, partial 22, **wrong 0**.
  - Strict: correct 9, no result 11,992, partial 19, **wrong 0**.
  - The v1 negative control is still UNSAFE with 779 wrong, so the test still detects wrong digits.
- **Status:** ADOPTED (test methodology; the README abort table gains the partial column).

## D38. v2 work per expression scales with its digits, not with W (HarfBuzz 2.x packed lines)
- **Trigger:** the HarfBuzz version matrix (`tests/test_hb_versions.py`, 6 patched builds 2.6.4…15.2.0)
  passed on v2. A direct probe of PACKED lines on 2.6.4 then failed: `"1+1= " * 3` showed results for
  the first two sums only. v1.0 computes 60 packed sums on the same build.
- **Cause:**
  - HarfBuzz 2.6.4 sets `max_ops = max(64 × length, 1024)` and charges ONLY nested lookup calls from
    chain/context rules (`hb-ot-layout-gsubgpos.hh` `recurse()`).
  - When `max_ops` runs out it refuses further nested calls SILENTLY. There is no abort flag, and
    other lookups keep running.
  - v2's ZEROS (leading zero → blank), SEAL (walk from `=`) and, for −, LOCAL each made one nested
    call per rod, for all 170 rods. That is about 350 ops per short + sum and 550 per − sum, against
    64 per character.
  - Still fail-closed: ops only decrease, and SEAL is the last forward pass. So an expression is
    sealed only if every earlier nested call in the whole buffer succeeded. The leftovers are the
    zero-width hidden finals: the third sum showed no result.
- **After:**
  1. FETCH_A writes a distinct glyph for a rod above BOTH operands (`sxx` / `dxx`). RIPPLE (Type 8,
     no nested call) turns it, and the top rod, straight into the leading blank `bq`, unless a carry
     arrives.
  2. LOCAL counts `dxx` as "equal so far" without rewriting it.
  3. ZEROS gains `sub bq' @RN_NONZERO by hMinus`, so a negative result's minus lands on the blank
     rod before its first digit. That rod always exists, because the top rod never holds a digit.
  4. `bq` becomes a GDEF **ligature**, and SEAL runs with `IgnoreLigatures`. It steps over leading
     blanks and seals only result glyphs. The other ligatures, confirmed B digits, are always left
     of `=`. `bq` only appears after FETCH_A, so FETCH_A's view is unchanged.
  5. The sealed blank `bqs` is gone, leaving 1,525 glyphs.

  Nested calls per expression are now O(result digits).
- **Evidence (2026-12-23):**
  - 2.6.4 packed probe: `1+1= `, `7-9= `, `9+9=` and `1+1=x` × {1, 10, 40, 47, 100, 200, 400}, a
    40-digit + 1, and 8 packed 169+169 sums all match the oracle. The 4-copy units compute with no
    padding, so each costs ≤ 320 ops. 3.4.0, 8.0.0 and 15.2.0 match the oracle on all lines.
  - HarfBuzz suites: Regular 39,561/39,561 and Strict 39,601/39,601, 0 aborts.
  - Abort sweep (Regular): correct 8, no result 12,005, partial 7, **wrong 0**.
  - Speed on HarfBuzz 15 (interleaved A/B with the previous font, loaded machine): unchanged within
    noise for single sums. `20 × "7-9= "` went from 3.4 ms to 2.4 ms.
  - Full `run_all.sh --no-safari`: **ALL GREEN** (commit ed980e9). It now includes the version matrix
    with the packed-line family: 12/12 version × font runs pass, packed lines correct on all six
    versions, 0 WRONG. Exhaustive HarfBuzz Regular 164,261/164,261. Abort sweeps: Regular and Strict
    0 wrong; v1 control 779 wrong. Chrome 53/53, Firefox 52/52, WebKit 48/48. Live typing: 0 genuine
    failures.
- **Platform limit (documented, not fixed):**
  - HarfBuzz 2.x also caps output at `max(32 × length, 8192)` glyphs (`HB_BUFFER_MAX_LEN_FACTOR 32`;
    64 and 16,384 from 3.x). A packed one-digit sum grows 35× (`1+1= ` → 175 glyphs).
  - A line of about 48 or more one-digit sums with nothing else therefore overflows the buffer on
    HarfBuzz 2.x, and the WHOLE line shows no result (fail-closed).
  - Longer sums grow less. Keeping all packed lines under 32× would need W ≤ 154. Not adopted: the
    case is artificial and safe.
- **Correction (docs pass, measured on 2.6.4):** the buffer-cap limit depends on how the buffer
  happens to grow, so the threshold is not clean. `"1+1= " × n` shows no result on the whole line for
  n = 48–51 and 71–77, and computes every sum for n = 44–47, 52–70, 78 and 79. A line is always either
  fully correct or blank, never wrong.
- **Remaining cost (noted for later):**
  - On modern HarfBuzz the time goes to FETCH_B / FETCH_A: each rod's backtrack scans W+1 wildcard
    positions for each of 10 digit rules, which is O(W²) per expression: ~4.5 ms for 169+169,
    ~0.1 ms for `12+30=`.
  - A cheaper fetch is a v2.x optimisation item.
- **Status:** ADOPTED.

## D39. ss01: results drawn as soroban rods (display only)
- **Before:** results were always drawn as underlined 7-segment digits. The bead outlines existed only in
  the research prototype (`prototype-abacus/`, research/08).
- **After:**
  - With the stylistic set **ss01** on, every visible result digit is drawn as one soroban rod: a
    heaven bead worth 5 and four earth beads worth 1. Beads that count touch the beam. The frame and
    beam run edge to edge, so a multi-digit result reads as one abacus.
  - One Type 1 lookup, BEADS, runs after REVEAL and is registered under ss01 only. It reads only
    finished, visible result digits, so it cannot change what a result says. With ss01 off it never
    runs. `−`, `r` and `E` keep their 7-segment form.
  - Outlines: `src/bead_glyphs.py`, scaled into −200…800 so nothing exceeds usWinAscent and clips
    on Windows. The prototype reached 860.
  - Bead glyphs are raw outlines, so the LCD font gives them no ghost COLR layer.
  - **D25 refined:** every COMPUTING lookup is under `rlig` only. `ss01` exists and holds only the
    display lookups (`constants.DISPLAY_LOOKUPS`). The structural test checks both parts.
  - The forced-abort test switches its burner groups with `cv01…cv13` instead of `ss01…ss13`.
- **Evidence:**
  - All ten rods were rendered and checked by eye: e.g. 6 = heaven down plus one earth up.
  - 3,000-line ss01 sample per style decodes to the oracle, with no 7-segment result digit left and no
    bead without ss01.
  - Abort sweep with the new burner tags: Regular 0 wrong.
  - Cost: 10 glyphs and about 70 GSUB bytes.
  - Full suite: see the D40 evidence.
- **Status:** ADOPTED.

## D40. Space guards look through space runs of any length (residual closed)
- **Before:** TAG and CONFIRM spelled out rules for 1…8 spaces (`MAX_GUARD_SPACES = 8`). So `1` + 9 NBSP +
  `000+2=` computed `2`, and `2+2=` + 9 spaces + `5` computed `4` (HANDOFF residual).
- **After** (built by a sub-agent in its own worktree, reviewed and merged):
  - Two state glyphs, `spG` and `spD`. Both have the space's advance and an empty outline, so they
    look exactly like a space.
  - **TAG (Type 8, right to left):** marks every space that has a guard digit to its right across
    spaces, carrying the mark leftwards through the run. `=` then reads only its neighbour.
  - **CONFIRM (forward):** marks every space that has a digit to its left across spaces, carrying the
    mark rightwards. It restores `spG` to `space`. The A tag then reads only its neighbour.
  - All space-like characters already share the one `space` glyph, so every kind behaves the same.
  - Cost is O(1) per glyph. No new lookups, and the order is unchanged (GLUE is first, rlig only).
  - `spD` stays in the output; the test decoders render both states as the typed character.
- **Evidence (agent run on its branch):**
  - HarfBuzz Regular 39,762/39,762 and Strict 39,802/39,802, 0 aborts.
  - The new `space_run_lines` cover runs of 1, 8, 9, 20 and 100 of 5 space kinds × 8 patterns, plus
    mixed runs.
  - Abort sweep Regular 0 wrong. CoreText Regular 2,299/2,299, with glyph streams identical to
    HarfBuzz.
  - The merged build (D38 + D39 + D40) is verified by the full suite recorded below.
- **Status:** ADOPTED. Residual closed.

## D41. Right-to-left-script runs on HarfBuzz ≤ 2.7: Strict never computes there, Regular documented
- **Before:**
  - The HANDOFF residual read "Strict on HarfBuzz ≤ 2.7 with Arabic LTR shows a wrong order", and the
    version matrix recorded Arabic-script mismatches on 2.6.4 as informational only.
  - Measured now: on 2.6.4, a forward expression in such a run shows NO result (fail-closed).
  - A **backwards-typed** one computes in BOTH fonts. `=99+21` (logical order) reaches the font as
    `12+99=` and shows `111=99+21`, which is false. `=4÷71` shows `1r4=4÷71`.
- **Scope:**
  - Every right-to-left script behaves this way on 2.6.4: Arabic, Hebrew, Syriac, N'Ko, Mandaic,
    Manichaean, Adlam, Hanifi Rohingya and Thaana were measured. Mongolian, Phags-pa, Hangul,
    Devanagari, Khmer, Myanmar and Latin are unaffected.
  - From HarfBuzz 3.4 every case is correct.
  - No browser ships HarfBuzz ≤ 2.7. The exposure is native apps on older Linux, e.g. Ubuntu 22.04
    (HarfBuzz 2.7.4), with an expression typed backwards after RTL text.
- **After:**
  - **Strict** registers every RTL OpenType script tag (`constants.RTL_SCRIPT_TAGS`, 31 tags) with
    an empty default language system (`build_font.disable_rtl_scripts`). A run in those scripts
    never falls back to DFLT, so Strict never computes in it, on any engine.
  - **Regular** keeps computing after Arabic or Hebrew text, which is correct from HarfBuzz 2.8 on.
  - The ≤ 2.7 backwards-typing case is a documented platform limit of Regular.
- **Tests:**
  - `test_hb_versions` adds 10 backwards-typed lines to the Arabic family, and every Arabic line is
    classified per expression. Strict must show no result on all six versions. Regular must have
    0 WRONG on ≥ 2.8; its ≤ 2.7 count of backwards lines is reported as `reversed_wrong_known_limit`.
  - `test_harfbuzz` expects no result for Strict in Arabic-script runs.
- **Evidence:** probe of the rebuilt Strict on 2.6.4 and 15.2.0 with Arab / Hebr / Syrc / Thaa runs:
  every backwards and forward line shows no result. Latin and default runs are unchanged.
  Full suite on the combined D38-D41 build (`run_all.sh --no-safari`): exhaustive HarfBuzz Regular
  167,463/167,463 and Strict 167,503/167,503 (0 aborts, incl. ss01 sample and the new space runs); abort
  sweeps 0 wrong (v1 control 779); outline decoder 0 failures; coverage 0 wrong (BEADS 10/10 observed);
  Chrome 53/53, Firefox 52/52, WebKit 48/48; live typing 0 genuine failures; version matrix 12/12 after
  replacing one unrealistic probe line (`x =5-3 `: a Latin letter inside a script=Arab LTR run, which
  HarfBuzz shapes RTL on every version and no browser produces) with ` =5-3 `. Regular on 2.6.4: 10/10
  backwards lines computed (the documented limit); Strict: 0 on every version.
- **Status:** ADOPTED (Strict). Regular: documented limit.

## D42. A signed or decimal number after `=` guards the `=` (misread fixed)
- **Found by:** the v2 syntax study's misread suite (sub-agent, research/v2-syntax.md). Re-verified on
  main before acting.
- **Before:** the RT1 right guard covered `=` followed by a digit, `=`, or spaces and then a digit. It did
  not cover a written answer with a sign or a point. The oracle encoded the same gap, so no test
  could fail. Both fonts showed:
  - `3-5=-2` as `3-5=-2-2`
  - `7-9= -2` as `7-9=-2 -2`
  - `2+2=.5` as `2+2=4.5`
  - `1+1=+2` as `1+1=2+2`
- **After:**
  - TAG leaves `=` untouched when it is followed, directly or across any run of spaces, by
    `+ - − .` and then a digit. The across-spaces case uses the spG chain of D40.
  - A signed number never starts a valid expression, because a sign is a bad predecessor of A. So
    the guard holds even when an A tag follows the sign: `2+2= -3+5=` shows nothing.
  - `testlib.Oracle.signed_number_at` states the same rule.
  - Unchanged: `2+2=-` (no digit after the sign) and `1+1=-x` still compute, and `2+2= 3+5=` still
    computes both.
- **Evidence:**
  - 9 new hand-written RT1 cases; RT1 79/79 in both fonts.
  - HarfBuzz Regular 42,772/42,772 and Strict 42,812/42,812, 0 aborts.
  - Full `run_all.sh --no-safari`: **ALL GREEN**.
    - Exhaustive HarfBuzz: Regular 167,472/167,472, Strict 167,512/167,512.
    - Abort sweeps: 0 wrong; v1 control 779 wrong.
    - Browsers: Chrome 53/53, Firefox 52/52, WebKit 48/48.
    - Live typing: 0 genuine failures.
    - Version matrix: 12/12.
- **Status:** ADOPTED. When the v2 syntax lands (negative first operand), "unless it starts another
  expression" will release the guard for signed operands, as research/v2-syntax.md specifies.

## D43. v2 multiplication: an N×N soroban grid of Type 8 passes (N = 20, shared with ÷)
- **Before:** × took a one-digit B only (the v1 path: `eqM*` tags, `slotM` rods, `ma*`/`sm*`/`rm*` states, a
  forward LOCAL pass broadcasting the multiplier through nested MB_* calls, RIPPLE for the carries).
  `12×34=` and `512*512=` stayed untouched.
- **After** (designed, prototyped and integrated by an Opus sub-agent; research/v2-multiply.md):
  - **Tagging.** B of × is tagged without positions, like + and −. CONFIRM gives each B digit a row
    kind: L (next to `=`), M, T (next to the operator) or U (single row).
  - **Row heads.** The head of each row (`bx*`) is a GDEF ligature.
  - **PAD.** It inserts N+1 grid cells after each row head, with the multiplier digit baked in. `=`
    becomes `eqX` + `topX` + 2N `rodX`.
  - **Five new Type 8 lookups**, the same five for every N, all run after FETCH_A:

    | Lookup | Flags | What it does |
    |---|---|---|
    | MUL_FILL_A0 | IgnoreLigatures, IgnoreMarks | Row 0 reads each A digit at a fixed view distance |
    | MUL_FILL_A | | Every other row copies A from the row to its right |
    | MUL_CSA | | Carry-save cell sums, each ≤ 99 (101 rules) |
    | MUL_CARRY | | Ripples the carries along the top row (21 rules) |
    | MUL_READ | IgnoreLigatures, IgnoreMarks | Rod c reads column c at distance 2N+2 (13 rules) |

  - **Marks.** Blank upper cells and carry-save body cells are GDEF marks, so the fill and read
    lookups see the rows at fixed distances.
  - **Overflow.** The top rod reads a cell only when B has more than N digits. That gives overflow,
    then `dead`, then no result.
  - **Unchanged.** ZEROS, SEAL and REVEAL work as before. Leading product zeros become the D38 blank
    `bq`, which SEAL skips.
  - **Engine cost.** No grid lookup makes a nested call, so HarfBuzz ≤ 11 charges the grid nothing.
  - **Removed.** The v1 one-digit multiply path. A ≤ 20 is shared with ÷ through the existing
    position tags.
  - **Oracle.** × takes A and B of 1..N digits each. For the space guard, × needs only A ≤ N.
    `2+2= 3*12=` now computes 36, and in Regular also 4.
- **Why this design and not the D30 abacus grid:** the D30 grid, measured at N = 16, needs 174% of
  HarfBuzz 2.6.4's budget (125% already at N = 12). This design stays within every budget for
  N = 2…24, and is about 3× faster.
- **Evidence (2026-12-23):**
  - **Sub-agent's full run on the rebased branch:** `run_all --no-safari` ALL GREEN.
    - HarfBuzz exhaustive: Regular 267,574/267,574 and Strict 267,618/267,618, 0 aborts. This includes
      every 3-digit × 2-digit pair and all 400 × length pairs.
    - CoreText 2,402/2,402 per style, with glyph streams identical to HarfBuzz.
    - Abort sweeps: 0 wrong of 15,626 per style; the v1 control is still unsafe.
    - Browsers: Chrome 56/56, Firefox 55/55, WebKit 51/51.
    - Version matrix: 12/12, packed lines 132/132 per run.
  - **Orchestrator re-check after the merge:**
    - Rebuilt from source: identical sizes.
    - 3,000 random A×B products (1–20 digits each) all equal to Python's.
    - Correct: `512*512=262144`, and 20 nines × 20 nines gives the full 40 digits.
    - No result, as intended: operands over 20 digits, `3×4×5=`, `1.5×2=`, `-3×4=`, `12×34= 56`.
    - Full suite re-run on merged main: **ALL GREEN**.
      - Exhaustive HarfBuzz: Regular 267,574/267,574, Strict 267,618/267,618.
      - Abort sweeps: 0 wrong (Regular partial 10, Strict partial 9); v1 control 790 wrong.
      - Browsers: Chrome 56/56, Firefox 55/55, WebKit 51/51.
      - Live typing: 0 genuine failures.
      - Version matrix: 12/12.
  - **Size:** 2,239 glyphs (was 1,537), 97 lookups, 400 subtables, GSUB 127,548 B. WOFF2 per
    `build/*.stats.json`: Regular 20,776 B, Strict 20,984 B, LCD 20,872 B.
  - **Budgets:**
    - Worst sanitizer use: 6.38%, on HarfBuzz 2.6.4.
    - HarfBuzz 2.6.4 nested calls per character: `1×1=` 19.5%, `512*512=` 12.3%, 20×20 6.1%. The
      worst line in the whole font is now ÷ `17/5=` at 23.1%.
    - HarfBuzz 14.2.1 ops peak: 42.2% of its budget (`9×` followed by 11 digits).
    - Growth: worst × in the CoreText report is `1*2=` at 21.25× (Strict 17.2×); the prototype's
      CoreText worst was 21.9×.
  - **Chrome layout time:** `512*512=` 0.33 ms, 20×20 3.8 ms.
- **Limits:**
  - DirectWrite is untested; the Windows kit now includes `512*512=` and 20×20.
  - Cost on modern HarfBuzz is O(q·N²), mostly from MUL_CSA. A cheaper version is described in
    research/v2-multiply.md §7.
- **Status:** ADOPTED.

## D44. Coverage means reachable coverage: every defined mapping is observed or proven unreachable
- **Before:**
  - `test_coverage.py` reported about 86% of GSUB mappings observed.
  - It never said which unobserved mappings were impossible and which were a test gap.
  - The report listed only 40 examples.
- **After** (Sonnet sub-agent, branch `coverage-reach`):
  - The report lists every unobserved mapping.
  - `tests/coverage_unreachable.py` lists 1,486 mappings that cannot fire, in 8 families, each with a reason.
    Examples:
    - MUL_CSA: 1,350 cells whose carry-in sum exceeds 9 + a.
    - CONFIRM: `aT*_20 -> aV*` (10).
    - LOCAL: `dx* -> sg*P` (10).
    - ZEROS: `state -> dead` (110), plus two single mappings.
    - SEAL/REVEAL: 4 glyphs that are never the last result glyph.
  - `tests/coverage_reach.py` adds a "reach" suite that is never sampled:
    - 214 × pairs from a set cover;
    - all A in 0..99 ÷ 1..9;
    - borrow-chain lines such as `1999-2000=`;
    - over-width lines.
  - The test asserts four things:
    - observed ∪ unreachable = defined;
    - observed ∩ unreachable = ∅;
    - no stale entries;
    - reachable coverage = 100%.
- **MUL_CSA proof** (orchestrator check):
  - In each row the high part of column k is at most a_k, and the low part at most 9.
  - Induction: s ≤ 9 + 9a + a = 10a + 9, so the new high part ≤ a.
  - So carry-in = low + high ≤ 9 + a, and any cell rule with a larger carry-in is unreachable.
  - A separate 200,000-product simulation found 0 violations.
  - The sub-agent's exact Python model of MUL_CSA/MUL_CARRY reproduces the font's observed set and never reaches the
    predicted set in 400k inputs.
- **Evidence:**
  - Regular and Strict: reachable coverage 9,281 / 9,281 = 100%, over 68,564 and 68,608 lines, 0 wrong, 0 aborts.
  - Previously unobserved but reachable: 15 mappings (MUL_CSA/MUL_CARRY, ZEROS, REMAINDER), all test gaps. None
    produced a wrong output.
  - Orchestrator re-runs with other seeds: Regular `--seed 7 --sample-limit 8000 --cases-per-operator 6000` and
    Strict `--seed 11 --sample-limit 8000` both give reachable coverage 9,281 / 9,281, with 0 unreachable mappings
    observed and every × length pair present.
- **Limit:** a much smaller corpus (`--cases-per-operator 200 --sample-limit 1000`) misses some revert rules, and the test
  then fails. That is a sampling gap, so the default corpus size is part of the test.
- **Status:** ADOPTED.

## D45. Structural invariants test; WILD_READ's range bound amended to 3
- **Before:** several `docs/invariants.md` invariants had no direct test.
  - Some were guarded only indirectly, by the sanitizer percentage or end-to-end tests.
  - Others were stated only in prose: feature registration (the D25 check sat inside test_harfbuzz),
    GLUE first and SEAL last, no morx/COLR, zero advances, contiguous wildcard ID ranges (RT2), the GDEF
    classes (D36/D38/D43), Strict's empty RTL ScriptRecords (D41), and LCD = Regular.
  - The thesis chapter 5 review found the gap: HANDOFF said "checked in CI".
- **After:** `tests/test_invariants.py` (Sonnet sub-agent, branch `invariants-test`) checks all of these with
  fontTools.
  - It runs on Regular, Strict and LCD, from the TTF and from the decoded WOFF2: 216 checks.
  - It confirms the WOFF2 round trip is byte-identical, and that LCD's GSUB, GDEF and cmap are
    byte-identical to Regular's.
  - It runs in `run_all.sh` right after OTS (`--skip-sanitizer`, about 1 s), writes `reports/invariants.json`,
    and fails on any violation.
- **Finding:** `@WILD_READ`, MUL_READ's wildcard of 416 glyphs, occupies 3 glyph-ID ranges ([591-601],
  [629-630], [1131-1533]); research/v2-multiply.md said "one or two".
  - Sanitizer use is unaffected: 2.50% on HarfBuzz 15 and 6.38% worst on 2.6.4, against the 25% invariant.
  - The bound for WILD_READ is amended to 3. Every other class keeps its documented bound (1, or 2 for
    LAYOUT_DIV and WILD_FILL_A0).
  - Re-ordering glyph IDs was deferred because two fix branches add glyphs. The test catches any further
    fragmentation they cause.
  - **Update (D52/D53):** the syntax integration's glyph order puts WILD_READ back in 2 ranges, and the bound
    is restored to 2.
- **Abort-sweep review** (same sub-agent; truncated-pipeline thresholds, all 28 corpus lines plus two
  169-digit lines). The 600-step sweep does reach every lookup that charges ops, but thinly:
  - 70–90% of the steps abort inside the burners before GLUE.
  - GLUE, TAG and CONFIRM get 1–2 samples each; SEAL gets 1–7 and REVEAL 0–1.
  - The widest pipeline uses 528 of the 600 steps.
  - The corpus has no W-length line.
  - Improvements follow in their own entry.
- **Evidence:** `test_invariants.py` 216/216 PASS; `test_harfbuzz.py` Regular 42,874/42,874.
- **Status:** ADOPTED.

## D46. v3 research: three measured prototypes recommended for v3 (not shipped in v2)
- **Source:** Opus sub-agent, branch `v3-research`. Write-up: research/v3-research.md and docs/versions/v3.md.
  Prototypes are in research/artifacts/v3/{div,tiers,qmark}/. Each was measured on its own against main 80d0e45.
  No combined build has been tested.
- **Multi-digit division, A ÷ B with B up to K digits:** recommended K = 4.
  - Design: one Type 8 long-division grid of 5 lookups, independent of N and K. Each digit gets
    non-restoring rows (8B, ±4B, ±2B, ±B) and a correction row.
  - Correctness:
    - HarfBuzz: 482,332 cases, 0 wrong.
    - CoreText: 1,777/1,777.
    - Forced aborts: 29,674 shapings, 0 wrong.
  - Cost at K = 4:
    - HarfBuzz 14.2.1 ops: 11.2% of budget.
    - Growth: 32.7×.
    - WOFF2: about 30.9 KB.
    - One-digit ÷ gets 6–9× slower.
  - Infeasible alternative: a finite transducer for K ≥ 2. It needs about 10^(2K)/2 states, which exceeds
    the glyph cap at K = 3.
- **Tiered rods for + and −:** recommended W1 = 20.
  - Design: a short tier of 20 rods, expanded to 169 only when an operand is longer.
  - Speed on HarfBuzz 15:
    - `12+30=`: 81 → 14 µs.
    - 20+20 digits: 484 → 83 µs.
  - Worst growth for + and −: 43.5× → 8.1×. This removes the D38 packed-line limit on HarfBuzz 2.x.
  - Correctness:
    - Exhaustive suites: identical to main.
    - Forced aborts: 96,160 shapings, 0 wrong.
- **`=?` for an expression without a result:** recommended.
  - Design: each `=` shows as `=?` until REVEAL succeeds.
  - Results: 262,044 lines match; forced aborts 103,790 shapings, 0 wrong. Cost: +42 B GSUB.
  - Gaps:
    - × or ÷ with A over 20 digits still shows a bare `=`.
    - Text after `=?` shifts when the result appears; live typing is untested.
    - It is visual only.
  - This reverses the earlier view that a "?" conflicts with abort safety (MORNING): the prototype keeps
    fail-closed behaviour because `=?` is the default and only a successful REVEAL removes the `?`.
- **Deferred:** precedence and decimal × (needs the v2 syntax first); DirectWrite (needs Windows results).
- **Status:** PROPOSED for v3. Not in the v2 fonts: v2's remaining work (RT4 fixes, syntax) changes the
  same front end, and v2 is being stabilised first.

## D47. The abort sweep samples the whole pipeline
- **Before:** the D45 review found that each line swept a fixed 600 burner counts above its first abort.
  - 70–90% of those aborts happened inside the burners, before GLUE ran.
  - GLUE, TAG and CONFIRM got 1–2 samples each, SEAL 1–7 and REVEAL 0–1.
  - There was no 169-digit line, and the widest pipeline left only 72 steps spare.
- **After:** `tests/test_abort_safety.py` (Sonnet sub-agent, branch `abort-sweep`) changes the sweep for the shipped
  fonts:
  - Per line, it builds fonts truncated to the first k lookups of `rlig` to find each lookup's abort threshold.
  - It shapes up to 32 evenly spaced burner counts per lookup, from the first abort to the burner-only threshold,
    and asserts that the threshold is reached.
  - 10 "fine" burner groups (cv14–cv23, matching a trailing `~`) put aborts inside lookups cheaper than one
    coarse step.
  - New lines: 169-digit + and − lines, and a multi-expression 169-digit line.
  - Every line of 20 or more characters must hit each ops-charging lookup of its operators.
  - A lookup that the fine search shows costs no ops is reported as zero-cost: MUL_FILL_A0 on three × lines,
    FETCH_A on the three single 169-digit lines.
  - D37 classification and the v1 control are unchanged.
- **Evidence:**

  | Font | Aborted shapings | Correct | No result | Partial | Wrong |
  |---|---|---|---|---|---|
  | Regular | 2,412 | 125 | 2,275 | 12 | 0 |
  | Strict | 2,386 | 127 | 2,247 | 12 | 0 |
  | v1 control | 15,626 | | | | 790 (UNSAFE, the positive control) |

  - Per-lookup hits in Regular include GLUE 96, TAG 71, CONFIRM 71, SEAL 129 and REVEAL 13.
  - Runtime: Regular 46 s → 97 s, Strict 46 s → 112 s. Building the truncated fonts takes most of it.
- **Limit:** this runs on uharfbuzz (HarfBuzz 15.0) only, so it cannot see a version whose abort semantics differ.
  RT4-B F1 (D48) is exactly that case; see that fix.
- **Status:** ADOPTED.

## D48. RT4, final red team round 1 (3 Opus attackers on main 80d0e45): findings and dispositions
- **Reports:** research/RT4-A-misreads.md, RT4-B-engines.md and RT4-C-apps.md, with reproduction scripts in
  research/artifacts/rt4/. The attackers only reported; fixes are separate branches, each with its own entry
  when merged.
- **Verified by the orchestrator before acting:**
  - A1, A2 and A3 in both fonts.
  - C-1, by its own Chrome print-to-PDF run with pdfminer. That check was itself flawed: the PDF was untagged and
    pdfminer ignores ActualText. See D49.
  - F1, in the HarfBuzz 15.2.0 source (`apply_backward` and the stage loop now stop when `!buffer->successful`;
    14.2.1 has neither check).

| ID | Finding | Fonts | Disposition |
|---|---|---|---|
| B-F1 | HarfBuzz 15.2: an abort stops every later lookup including Type 8 REVEAL, so a partial reveal shows truncated numbers (`129+871=000`); natural on lines > 16,384 chars | both | **fix** (rt4b-fix): visible pending glyph for sealed-unrevealed digits; abort sweep on real 14.2.1/15.2.0 |
| C-1 | print-to-PDF text layer. Reported for Chrome; **corrected in D49**: Chrome writes /ActualText for every multi-glyph cluster (the NULs were an untagged `page.pdf()` read with pdfminer, which ignores ActualText). The real breakage was in Quartz PDFs from WebKit/Safari and Firefox on macOS | both | **fixed** (D49) |
| A1 | operator + spaces before A: `10 - 3+2=5`, `1 + 2*3=6` | both | **fix** (rt4a-fix) |
| A2/A10 | `≠` decomposed to `=` + mark: `2+2≠5` draws 2+2=4 with a slash, then 5; marks after `=` | both | **fix** (rt4a-fix); decoder honesty |
| A3 | written answer after `=` starting with `– $ , >` etc. | both | **fix** (rt4a-fix): generalise D42 |
| A4/C-3/A9 | uncovered look-alike signs or foreign digits split the run: `2·3+4=7`, `√4+1=5`, `𝟏29+871=900` | Regular | **fix** (rt4a-fix): blocker glyphs |
| A5 | letters O l S drawn like 0 1 5 | both | **fix** (rt4a-fix): redraw |
| A6/A7 | en/ideographic spaces and tab not space-like | both | **fix** (rt4a-fix) |
| A8 | Strict: a previous `=` acts as a sentinel (`2+2=5+1=6`, `1+1=2+2=4`) | Strict | **fix** (rt4a-fix) |
| C-2 | synthesized small caps split letters: `0x10+1=11` | Regular | **fix** (rt4c-fix): display-only caps features |
| C-7/B-F3 | vertical upright text: hidden glyphs advance 1 em | both | **fix** (rt4c-fix): vhea/vmtx |
| B-F2 | Firefox shapes runs in 32,760-char pieces; Regular computes a cut tail | Regular | **document**: host rule (shorter lines, or Strict) |
| C-4 | `unicode-range` slicing splits the font | Regular | **document**: ship one file |
| C-5 | Chrome canvas shapes word by word; space guards blind | both | **document**: unsupported host |
| C-6 | WebKit line break after `= ` loses the right guard | both | **document** (font-side mitigation being studied) |
| B-F4 | slow layout on 100k-char product lines (10 s Chrome; 2.3 s/keystroke Firefox) | both | **document** |
| C-8, B-F5–F9, A11, C-9 | caret placement, 2.x buffer-cap history, CoreText > 10,240 units (fail-closed), beads cosmetic, trailing unfinished expression, budget int overflow, oracle default-ignorables, cosmetics | — | document / oracle fix (rt4a-fix) |

- **Not a bug (argued in the reports):** `1920×1080=2073600`; `1/2=0r1`; live typing in Chrome, Firefox and WebKit
  (14 scenarios); IME; most whole-element CSS; and on 2.6.4–14.2.1, aborts at every single op on 17 lines, 0 wrong.
- **Lesson:** two engine facts the project relied on changed or were never tested:
  - Type 8 continuing after an abort, which held up to 15.1 only.
  - The print path's text extraction.
  - Correctness tests in one engine version do not cover abort semantics in another; the abort sweep must run
    per engine version.
- **Status:** OPEN until the fix branches merge; a second, shorter red-team round follows the fixes and the syntax
  extensions.

## D49. RT4-C fixes: PDF text layer, small caps, vertical metrics; app limits documented
- **Source:** Opus sub-agent, branch `rt4c-fix`. Evidence in research/artifacts/rt4/rt4c-fix/.
- **C-1, print to PDF. Mechanism (Skia source plus measurements):**
  - Skia writes a cluster through the ToUnicode map only when the cluster has one glyph. Every multi-glyph cluster is
    wrapped in `/Span <</ActualText (text)>>`.
  - Chrome's PDFs (Ctrl+P and `--print-to-pdf` are tagged by default) are therefore correct in PDFium, PDFKit, Acrobat and
    MuPDF, with the old fonts too.
  - pdfminer and pypdf ignore ActualText, so they show NULs. No font can fix that, because every drawn result glyph adds
    at least one character to a ToUnicode-only text layer.
  - Orchestrator re-check: a tagged Chrome PDF made with the old fonts carries ActualText spans holding the typed
    characters.
  - The real breakage was Quartz-made PDFs (WebKit/Safari createPDF and print; Firefox on macOS). They have no
    ActualText and build ToUnicode from the cmap, then from post glyph names (AGL rules).
  - Old fonts: WebKit 4/16 lines correct, Firefox 4/16, PDFKit 0/16. Computed lines became garbage, typed digits
    included.
  - **Fix:** every glyph the cmap does not reach is exported as `uniXXXX.<internal name>`.
    - A state of a typed character uses that character's code point.
    - Rods, padding, grid cells and all result glyphs use U+0020, so a drawn result never enters the text layer.
    - Shaping never reads names. Tools map names back with `constants.internal_glyph_name()` and
      `testlib.open_font()`.
  - After the fix: WebKit 16/16 and 10/10, Firefox 16/16 and 10/10, PDFKit exact. On Quartz PDFs this holds after
    collapsing whitespace, because result positions are spaces.
  - **New test** `tests/test_pdf_text.py` in run_all:
    - Chrome CLI, WKWebView createPDF and Firefox BiDi print, for Regular (16 lines) and Strict (10 lines).
    - The extractor reads ActualText.
    - Negative control: the old fonts give 94 mismatches.
- **C-2, synthesized small caps:**
  - Display-only Type 1 lookups: CAPS_LOWER (a–z → A–Z) under `smcp`/`pcap`, CAPS_UPPER (A–Z identity) under
    `c2sc`/`c2pc`.
  - D25 is refined. `rlig` holds every computing lookup. Display features come from the `constants.DISPLAY_FEATURES`
    allow-list, each holding only its own letters-only lookups, disjoint from `rlig`. This is asserted in
    test_invariants and test_harfbuzz.
  - `0x10+1=`, `1e5+1=`, `a1+1=` with small caps, petite caps, all-small-caps, `::first-line` and canvas: before WRONG,
    after no result, in Chrome, Firefox and WebKit. `total 64+36= ok` still computes.
  - Cosmetic: small caps draw full-size capitals.
- **C-7 and B-F3, vertical text:**
  - vhea/vmtx: vertical advance is 1 em if and only if the horizontal advance is above 0.
  - `12+30=` at 40 px is 7,040 px tall before, 320 px after, with the result directly under `=`. The × B operand is
    intact.
  - Chrome and Firefox are fixed. WebKit draws this font sideways in upright vertical text for any string, including
    plain digits. That is cosmetic and documented.
- **Documented, not fixable from the font (host rules):**
  - **C-4:** ship one file and never slice by `unicode-range`; use `font-synthesis: none`.
  - **C-5:** Chrome canvas shapes word by word unless `ctx.textRendering = "optimizeLegibility"` or
    `"geometricPrecision"`. Measured: with it, guards work; with `auto`/`optimizeSpeed`, `2+2= 5` shows 4 in both fonts.
  - **C-6:** WebKit shapes each wrapped line alone and drops the trailing space, so the run end carries no
    information. Use `white-space: nowrap` (host rule 2), or join answers to `=` with NBSP.
  - **C-8, C-9:** caret placement and cosmetics.
- **Evidence:** the sub-agent's full run on main 1edbd7f merged: **ALL GREEN**.
  - Invariants 282/282.
  - Exhaustive HarfBuzz: Regular 267,574/267,574, Strict 267,618/267,618.
  - Abort sweep 0 wrong; v1 control 790 wrong.
  - Coverage reachable 9,307/9,307.
  - Version matrix 12/12.
  - Browsers: Chrome 56/56, Firefox 55/55, WebKit 51/51.
  - PDF text: all legs.
  - Live typing: 0 failures.
  - Orchestrator re-run on merged main: **ALL GREEN**, with the same totals. Invariants 282/282, coverage
    9,307/9,307, PDF text on all legs, version matrix 12/12.
- **Size (Regular):** WOFF2 20,776 → 21,984 B; TTF 182,724 → 208,896 B (post names +17 KB, vhea/vmtx +8.9 KB);
  GSUB +176 B; 22 top-level lookups.
- **Status:** ADOPTED.

## D50. RT4-A misread fixes
- **Source:** Opus sub-agent, branch `rt4a-fix`. Findings are in D48 and research/RT4-A-misreads.md.
- **Fixes:**
  - **A1:** these are no longer a left boundary of A when any run of spaces follows them, in both modes:
    - an operator, look-alike operator or dash;
    - √ ∛ ∜ ± ∓ ′ ″ ‴ ° ‰;
    - `x` or `X` after a digit, an operator or spD.

    This extends D40's spD chain and stays O(1) per glyph. `=` does not block, so `1+1= 2+2=` still computes both.
    `10 - 3+2=`, `1 + 2*3=` and `- 5+3=` show nothing.
  - **A2/A10:**
    - ≠ ≮ ≯ have their own glyphs, and `=`+U+0338 composes to ≠.
    - `=` followed directly by a combining mark stays untouched.
    - testlib's decoder and the outline decoder keep marks honest and no longer invent `≠`. The old font now fails
      ` 2+2≠5`.
  - **A3 (generalises D42):**
    - `=` followed directly by any visible glyph and then a digit stays untouched (`@GUARD_VISIBLE`).
    - Across spaces, the sign/point set adds dashes U+2010–2015, U+FE63, fullwidth ± and currency.
    - Still computing: `1+1=-x`, `2+2=-`, `1+1=)`, `2+2=?`, `7+5= ____`.
  - **A4/A9 and C-3:** 162 new glyphs in 14-segment style, placed in the raw-text block so wildcard ranges stay
    contiguous:
    - look-alike operators, dashes, currency, ≠ ≮ ≯, ʼ, roots, ±, primes, ° and ‰;
    - foreign digits drawn like digits: mathematical, super- and subscript, Arabic-Indic, extended Arabic-Indic,
      Devanagari, circled.

    None of them computes. Each is a bad predecessor of A, and the foreign digits guard `=` like any digit.
  - **A5:**
    - O Q l I i S G are redrawn; the digits are unchanged.
    - New `tests/glyph_distinctness.py` (outlines only, in the outline-decoder step): every letter/digit pair must
      differ by at least one full stroke, 126 px.
    - Old font: 46/52 letters pass. New font: 52/52; the closest pair is T~7 at 141 px.
  - **A6/A7:** U+2000–2006, U+205F, U+3000 and TAB are space-like, in both the font and the Oracle.
  - **A8:** in Strict, `=` directly after a digit is not a start marker. ` 2+2=5+1=`, ` 1+1=2+2=` and ` 8/2=9/3=`
    show nothing, while `=12+30=`, ` =12+30=` and `x=12+3=` still compute.
  - **A11:** the Oracle treats uncovered default-ignorables as transparent, matching HarfBuzz.
- **Tests:**
  - `tests/rt4_cases.py` holds 185 hand-written lines, run in test_harfbuzz, test_hb_versions (2.6.4–15.2) and
    test_coretext. The old fonts fail 107 of them in Regular and 73 in Strict; the new fonts pass all.
  - 22 browser rows.
  - PDF lines with ≠, €, a dash, superscript and Devanagari. The PDFKit cross-check compares in NFKD.
- **New documented limit:** WebKit (SHY, ZWSP) and Firefox (ZWSP) split the run, so Regular can show 900 for
  `1\u00ad29+871=`. Chrome shows 1000; Strict shows nothing. This is the same class as the Firefox NBSP split.
- **Residual limits:**
  - Browsers put Arabic-Indic digits in separate bidi runs.
  - `2+2=/=5` shows 4, which reads as 4 ≠ 5.
  - Keycap sequences are not a bug.
  - `=e\u03015` is guarded only when precomposed.
  - TAB handling in browsers depends on `white-space`.
- **Orchestrator spot check on merged main:** every A finding line shows no result in both fonts and matches the
  Oracle; normal lines (`129+871=`, `1+1= 2+2=`, `512*512=`, the 4-operator line) still compute.
- **Evidence:**
  - Sub-agent's run on c46b4e0 + rt4a: ALL GREEN. One Firefox "no report received" flake was rerun alone and passed.
  - Invariants 282/282.
  - Exhaustive HarfBuzz: Regular 267,759/267,759, Strict 267,803/267,803.
  - CoreText: 2,556/2,556 per font; 2,548/2,548 glyph streams identical to HarfBuzz.
  - Abort sweep: 0 wrong.
  - Coverage: 9,307/9,307.
  - Browsers: Chrome 78/78, Firefox 76/76, WebKit 69/69.
  - PDF text: Regular 22/22, Strict 14/14.
  - Version matrix: 12/12.
  - Orchestrator re-run on merged main: **ALL GREEN**, with identical totals, no flakes, browsers 78/76/69.
- **Size (Regular):** 2,401 glyphs (+162); GSUB +792 B; WOFF2 21,968 → 25,408 B; no measurable slowdown
  (535/397/73 µs per add/mul/div line).
- **Status:** ADOPTED.

## D51. Fail-closed on HarfBuzz 15.2+: an abort stops every lookup, so sealed digits draw as pending blocks
- **Found by:** RT4-B F1 (D48). Fixed by an Opus sub-agent on branch `rt4b-fix`.
- **Before:** D33 assumed that Type 8 passes always finish after an abort.
  - HarfBuzz 15.2.0 checks `buffer->successful` in `apply_backward`, in the stage loop and between the nested lookup
    records of one rule (orchestrator check of the 14.2.1 and 15.2.0 sources).
  - So an abort stops REVEAL partway through a result, and nothing runs after it.
  - A cut REVEAL showed truncated numbers: `129+871=000`, `3-5=2`, `512*512=62144`.
  - With the default budget, a 656,700-character line showed 29,595 false products (`=1`).
  - The uharfbuzz 15.0 abort sweep could not see it.
- **After:**
  - The 13 sealed glyphs (`hs0`–`hs9`, `hsMinus`, `hsRem`, `hsErr`) draw a solid underlined block at digit width.
    Since D53 there are 14: `hsPoint`, the sealed result point, joined the family (RT5-B B6).
    They are built from a helper glyph `pendingBlock`, placed last so no glyph ID moves.
  - A new Type 8 REVEAL rule, `rsub @SEALED_DIGIT' @HIDDEN_FINAL → h*`, re-hides the sealed glyphs of an expression
    whose SEAL was cut. That case happens on 12–15.1 after an abort, and on ≤ 11 when a nested call is refused.
  - On those engines REVEAL still finishes, so no block survives and output is unchanged. Without the rule, blocks
    stayed on 2.6.4 (1,320 shapings) and 14.2.1 (5,239).
  - A finished shaping never contains a block.
  - **Policy, refined:** an expression shows its correct result, nothing, or pending blocks (▮), possibly followed by
    the true last digits of its result. It never shows a number that isn't its result. Blocks appear only when
    HarfBuzz ≥ 15.2 stops shaping partway.
  - **Why an atomic reveal is impossible on 15.2:**
    - Every visibility change is a separate glyph substitution, and an abort can land between any two.
    - The only atomic multi-glyph operations (Type 4 ligature, Type 2 expansion) would need one glyph to encode the
      whole result.
    - So every intermediate state must look non-numeric.
  - The zero-advance invariant gains an explicit 13-glyph allow-list (14 since D53, with `hsPoint`), asserted in test_invariants. Blocks export as
    U+0020 names, so they never enter PDF text, and get 1 em vertically (D49).
- **Tests:**
  - `tests/test_abort_engines.py`, in run_all:
    - Budget-override probes of the real 2.6.4–15.2.0 engines, built by `tests/hb_versions/build_abort_probes.sh`.
    - Aborts at every op inside SEAL and REVEAL, and 24 samples inside every other op-charging lookup.
    - Decodes twice, from the display map and from the outlines, and requires the two to agree.
    - New outcome `pending`, counted as no result.
    - Fails on any WRONG, on any block before 15.2, and on any unhit lookup.
    - Negative control: the pre-fix font in `tests/fixtures/d50-control/` must show WRONG on 15.2. The fixture
      folder is named d50 because this entry was drafted as D50; the font predates D51.
  - `test_abort_safety` also classifies `pending`.
- **Evidence** (Regular, per-op sweep; Strict the same):

  | Engine | Before | After |
  |---|---|---|
  | 2.6.4–11.0.0 | 0 WRONG | identical |
  | 14.2.1 | 0 WRONG | identical |
  | **15.2.0** | **5,094 WRONG** of 19,801 | **0 WRONG** (9,405 pending, 9,840 no result, 556 correct) |

  - Natural 656,700-character repro on 15.2.0: 0 wrong (29,595 pending, 14,185 blank).
  - The attacker's sweep: 0 WRONG on 15.2.0 and 14.2.1, with and without ss01.
  - Sub-agent's full run on c46b4e0 + rt4b: ALL GREEN (invariants 288/288).
  - Orchestrator re-run on merged main (rt4a + rt4b, probes built here): `run_all --no-safari` ALL GREEN.
    - Invariants 288/288.
    - Exhaustive HarfBuzz: Regular 267,759, Strict 267,803.
    - Coverage 9,307/9,307 reachable; 1,499 unreachable, including the 13 abort-only re-hide mappings.
    - Browsers 78/76/69; PDF text and live typing pass; version matrix 12/12.
  - That run **skipped** test_abort_engines, because run_all's `ls` over three probe locations failed when one
    did not exist. The check now counts matches instead. Run standalone, it gives:
    - 12/12 version × font sweeps, WRONG 0; 15.2.0 has 9,405/9,406 pending, and no other version has any.
    - The control (pre-fix font) shows 5,094 WRONG on 15.2.0, so the bug is detected.
- **Size:** +1 glyph, +50 B GSUB. No measurable time change, since the rule fires only after an abort. The suite
  gains about 2 minutes.
- **Limit:** a sweep at every single op over all lookups on 14.2.1/15.2.0 was started but not finished; run_all
  covers every op only in SEAL and REVEAL.
- **Other RT4-B findings, now documented:**
  - **F2:** Firefox shapes runs in 32,760-character pieces. Host rule: keep lines under 32,760 characters, or use
    Strict.
  - **F4:** dense product lines are slow (about 0.1 ms per character). Host rule: keep each line that holds
    expressions under 10,000 characters. This also covers F2, F6 and the natural F1 trigger. No cheap font-side
    cap exists, because GSUB has no counter. The real remedies are tiered rods and a cheaper MUL_CSA (D46).
  - **F5:** whether a long packed line computes on 2.x depends on the buffer's earlier allocations. It is fully
    correct or blank, never wrong.
  - **F6:** CoreText runs no GSUB on a line over 10,240 UTF-16 units. Fail-closed.
  - **F7 (cosmetic):** after an abort, `ss01` may show 7-segment digits instead of beads.
  - **F8:** an unfinished expression after `= ` hides every result before it until its `=` is typed.
  - **F9:** the op budget's int overflow; never wrong.
- **Status:** ADOPTED.

## D52. v2 syntax grammar: decimals, a signed first operand, left-to-right + − chains
- **Source:** design and prototype by an Opus sub-agent (research/v2-syntax.md); integrated on branch
  `syntax-integrate` and reconciled with D49–D51.
- **Before:** + and − took two unsigned integers.
  - `1.5+2=`, `-3+5=` and `12-4+7=` stayed untouched.
  - `3.14+1=`, ` 2+2= -3+5=` and `2+2= 1.5+1=` showed no result.
- **After:**
  - Additive expressions are chains of 2 to M = 4 operands joined by `+ - −`, evaluated left to right.
  - Operands may be decimals with up to F = 8 fraction digits.
  - Only the first operand may carry a sign: `-` or `−` directly before its first digit (or before `.digit`), with
    no space after it.
  - The result is exact and keeps the longest operand's fraction length: `1.50+2.5=4.00`, `0.5-0.5=0.0`. It never
    shows `-0`.
  - Integer width W = 160 (was 169), so the rod frame R = W + F + 1 = 169 is unchanged.
  - × and ÷ are unchanged and do not chain.
- **Guards:**
  - **Hyphen guard:** two ASCII `-` operators in one chain give no result, so dates and phone numbers stay inert
    (`2024-12-23=`, `555-123-4567=`). `10-2-3=` needs `−` (U+2212).
  - **With D50:**
    - A sign after spaces and an operator is invalid (A1): `- 5+3=`, `10 - 3+2=` and `1 - -3+5=` show nothing.
    - `=` directly followed by a visible glyph and a digit, or by `[sign].digit`, is a written answer (A3).
    - Across spaces, a raw sign, point, dash or currency sign guards the `=`, unless a valid signed chain starts
      there: `1+1= -3+5=` computes both, `2+2= –3+5=` (en dash) computes neither.
    - In Strict, an `=` directly after a digit is not a sentinel (A8), so Strict now shows nothing for `1+1=-3+5=`.
  - **Rejected (no result):**
    - malformed numbers: `.5`, `1.`, `1.2.3`;
    - a comma decimal: `1,5+2=`;
    - a sign or decimal with × or ÷;
    - mixed chains such as `2+3*4=`, and chains of more than 4 operands.
- **Accepted platform limit (extends D38):** packed `1+1= ` grows 48.25×, past HarfBuzz 2.x's 32× output cap. On 2.x,
  lines of 43 or more packed units show nothing (fail-closed). test_hb_versions reports them as
  `blank_over_hb2_buffer_cap`; a partial or wrong line still fails. Shrinking W to about 126 was rejected; v3's
  tiered rods (D46) are the real fix.
- **Status:** ADOPTED. Evidence is under D53.

## D53. v2 chain mechanism: FETCH_1..4 and NORMALIZE on the 169-rod frame
- **Pipeline:**
  - TAG/CONFIRM tag operands t = 1..M from the right.
  - PAD_OPERANDS aligns each operand's fraction to F.
  - FETCH_1..FETCH_4 add each operand's digit into its rod as a signed per-column sum.
    - Each is Type 8 with IgnoreLigatures, reading at distance R + t + 2.
    - Wildcard WILD_t is the frame, the operators before t and operand t, in 2 ID ranges.
  - NORMALIZE turns the sums into a digit and a carry, using truncated division.
  - LOCAL, RIPPLE, ZEROS, SEAL and REVEAL run as before.
- **Glyph classes:**
  - Operands already read become GDEF ligatures (`dH*`, `ptH`, `padH`), which later FETCH passes skip.
  - Blank `bq` covers rods that are never real, the sign slot, and a point with no fraction.
  - The baV/bsV families and FETCH_A/FETCH_B are gone.
  - `hsPoint` joins the D51 pending-block family.
- **Coverage (D44 model), `tests/coverage_chain.py`:**
  - A column model with operand nesting per column, carry bounds [−(n−1)⁺, (p−1)⁺], and no NORMALIZE output whose
    digit and carry have opposite signs.
  - It proves the unreachable mappings and generates witness lines for everything else.
  - Reachable coverage: 13,608/13,608; 3,085 mappings proven unreachable.
- **Bug found during integration:** LOCAL's UNDECIDED_LEFT needed `ovfC`. Without it, a 161-digit overflow left
  normalised rods undecoded. Fixed.
- **Evidence:** sub-agent's run on 3fe6d8a + syntax, ALL GREEN except the final control step, which was fixed in
  97d7099 and rerun.
  - Invariants 288/288.
  - Exhaustive HarfBuzz: Regular 287,320/287,320, Strict 287,364/287,364.
  - Abort sweep (uharfbuzz): 0 wrong (Regular 4,150, Strict 4,102 aborts).
  - test_abort_engines: 2.6.4–15.2.0, 12 sweeps, 0 WRONG; pending blocks on 15.2.0 only. The corpus includes
    `1+2+3+4=` and a 160-digit signed decimal four-operand chain. The control shows 5,948 WRONG.
  - Coverage 13,608/13,608.
  - Browsers: Chrome 91/91, Firefox 89/89, WebKit 82/82.
  - PDF text: Regular 26/26, Strict 17/17. Live typing: 0 failures.
  - Version matrix 12/12; worst sanitizer 8.15% on 2.6.4.
  - Orchestrator spot check: 23 lines, both fonts, 0 oracle mismatches.
  - Orchestrator's uninterrupted full re-run on merged main (97d7099), `run_all --no-safari`: **ALL GREEN** in about 38 minutes.
    - Identical totals: invariants 288/288; HarfBuzz 287,320 and 287,364; coverage 13,608/13,608.
    - Browsers 91/89/82; PDF text and live typing pass; version matrix 12/12.
    - The abort-engines step **ran**: 12 sweeps, 0 WRONG; pending blocks only on 15.2.0 (Regular 11,273, Strict 11,277). The control
      detected the bug.
    - v1 control: 790 WRONG.
- **Cost (Regular):**
  - 2,812 glyphs; 135 lookups (26 top-level: 23 under `rlig`, plus the 3 display lookups BEADS, CAPS_LOWER and CAPS_UPPER); GSUB 167,644 B; WOFF2 30,304 B (Strict 30,432 B; was 25,556 B).
  - + and − shaping on HarfBuzz 15: `1+1=` 51 → 208 µs, `12+30=` 58 → 238 µs, 160-digit 3,985 → 9,015 µs. × and ÷
    are unchanged.
  - Packed `1+1=` uses 25.8% of the HarfBuzz 15 op budget per expression (was 6.7%).
  - CoreText growth: 48.25× Regular, 38.8× Strict (cap 64×).
- **Status:** ADOPTED.

## D54. RT5 round-2 red team: misread fixes (RT5-A, RT5-B1, RT5-B4)
- **Source:** RT5-A (syntax misreads, branch rt5-syntax) and RT5-B (engines and apps, branch rt5-engines). Fixed on
  `rt5a-fix` (ff9d695), merged to main as 5d98de4.
- **Before:**
  - A signed chain started after any space run: after `(2+3)`, `a`, `5`, `x!`, and at the very start of a run. With
    Firefox's NBSP run split (B1), `5\u00a0-1.5+2=` computed `-1.5+2=`.
  - Greek, Cyrillic, `∞`, vulgar fractions, Roman numerals, full-width punctuation and curly quotes were uncovered.
    They ended the run, so an expression touching them computed (A2).
  - Full-width, ideographic and Arabic points and separators (`．`, `，`, `、`, `٫`, `٬`, ...) were not guarded (A3).
  - Written-answer variants `7-9=(-2)`, `5-8=[-3]`, `2+2=$-3+5=` and `7-9=–.5` computed (A4).
  - Prose equality `1 = 2+3=` computed. In Strict, `2 = 3+4=` used the `=` as a start marker (A5).
  - The pending block was solid, so `▮.5` could pass for a digit beside a point (B4).
- **After (both fonts unless noted; the Oracle in `tests/testlib.py` matches all of it):**
  - **A signed first operand needs a licensing glyph inside the run.** That means a space or `=` right before the
    sign. A space run licenses only after a hard boundary:
    - text start
    - `=`
    - a word of 2 or more letters with no digits (8-letter look-back; Greek and Cyrillic count as letters)
    - `, ; : ?`

    New TAG state glyph `spS` (a space run right before a tagged sign), which CONFIRM resolves to a space or to `spD`.
    In Regular, `-3+5=` at the very start of a run shows nothing; ` -3+5=`, `Balance -3+5=` and `1+1= -3+5=` compute.
  - **285 inert covered glyphs** (Greek, Cyrillic 0400–045F and 0490/0491, `∞`, vulgar fractions, Roman numerals,
    full-width and half-width punctuation, curly quotes, guillemets, `…`, `·`) and **11 look-alike points and
    separators** (U+FF0E, FF0C, 3001, 3002, 066B, 066C, 060C, 2024, FE52, FE50, 201A).
    - They never compute, are never a point or separator, and join the written-answer guard.
    - Each has its own outline. `glyph_distinctness.py` now checks Greek, Cyrillic and Roman numerals against the
      digits.
  - **Written-answer guard:** `=` + a visible glyph + an optional sign or point + a digit gives no result.
  - **Prose equality (D35 refined):** "digit, spaces, `=`" is not a start marker. New CONFIRM rule
    `spD equal space' → spD`.
  - **Pending block:** `pendingBlock` is redrawn as a block crossed by a white X (four triangles), with the same
    advance. It is distinct from the 7-segment 0, `.notdef` and the digits. The decoder takes its signature from
    `pending_block_contours()`.
- **Test-side changes:**
  - Signed chains in Regular get a leading space in the canary, the random, exhaustive and edge generators
    (`signed_chain_prefix`), the coverage witnesses (`coverage_chain.signed_line_start`), the abort corpus, live
    typing, browser rows and PDF lines.
  - New suites: `rt5` (110 hand-written cases, `tests/rt5_cases.py`) and `sign-context` (random contexts around
    signed chains vs the Oracle).
  - The outline decoder reads a decomposed base out of a shared homoglyph outline: Latin `e` shares its outline with
    Cyrillic `е`, so `é` had decoded as `é́`.
  - **PDF fixture:** the line with compatibility and fallback characters (`π-3+5= ½ Ⅻ ж 1，000+1=`) is not in the PDF
    test. PDFKit applies NFKC on extraction (½ → 1⁄2, Ⅻ → XII) and merged the line into the one above; neither is a
    font effect. test_harfbuzz covers those glyphs. The checks on GlyphCalc's own glyphs are unchanged.
  - WebKit rows ` -1.25-0.75=` and ` -3+5=` are `KNOWN_WEBKIT_WORD_WIDTHS`. WebKit draws the result correctly but
    measures the leading space as a separate word (B3).
- **Evidence (sub-agent, on ff9d695):**
  - attack_a: 163/163 lines with font == Oracle; Decimal fuzz 20,000 with 0 wrong.
  - Context fuzz: 100,000 lines × 2 fonts, 0 mismatches.
  - attack_b: nbsp lines give no result as the Oracle says; per-op sweep on 14.2.1 and 15.2.0, 0 WRONG in all 4 runs.
  - Every run_all step green, split over run_all4 and a step-by-step tail after two WebKit rows were marked known:
    - invariants 288/288
    - HarfBuzz Regular 290,447/290,447, Strict 290,476/290,476
    - coverage 13,611/13,611
    - browsers 97/95/86
    - version matrix 12/12, worst sanitizer 8.12% on 2.6.4
    - abort engines ran: 12 sweeps, 0 WRONG; pending on 15.2.0 only (Regular 10,203, Strict 11,277); control 5,948 WRONG
  - **Orchestrator verification on merged main (5d98de4), `sh tests/run_all.sh` including real Safari: ALL GREEN in
    2,415 s.**
    - invariants 288/288; HarfBuzz Regular 290,447/290,447, Strict 290,476/290,476, 0 aborts.
    - CoreText 3,163/3,163 per style, 3,154 streams identical to HarfBuzz; growth 48.25× / 38.8×.
    - Forced-abort safety fail-closed (Regular 4,115 and Strict 4,102 aborted runs); v1 control 790 WRONG.
    - Outline decoder 0 failures; coverage 13,611/13,611 (3,085 unreachable); sanitizer upper bound 4.0%.
    - Browsers Chrome 97/97, Firefox 95/95, WebKit 86/86, Safari 86/86. PDF text and live typing pass.
    - Version matrix 12/12, worst sanitizer 8.12% on 2.6.4.
    - The abort-engines step **ran**: 12 sweeps, 139,561 budget-cut shapings, 0 WRONG. Pending blocks only on
      15.2.0 (Regular 10,203, Strict 11,277). The pre-D50 control shows 5,948 WRONG.
    - Extra sampled per-op sweep (attack_b) on 2.6.4, 3.4.0, 8.0.0 and 11.0.0: 0 WRONG in both fonts.
  - **Release build (v2.0):** `FONT_VERSION` 2.000, built with `SOURCE_DATE_EPOCH=1798000000`. Two builds are
    byte-identical. Against the tested fonts only `head` and `name` differ; every other table is byte-identical.
    On the release fonts: OTS clean for all three WOFF2, canary OK, invariants 291/291. That is 288 plus three
    sanitizer-budget checks, which only run when `sanitizer_budget*.json` already exists; inside run_all they are
    written after the invariants step.
- **Cost:**
  - Glyphs 2,812 → 3,109.
  - GSUB Regular 167,644 → 169,202 B, Strict 168,086 → 169,642 B.
  - TAG 80 → 84 rules; CONFIRM 77 → 91 (Regular), 80 → 94 (Strict).
  - WOFF2 (release build) Regular 35,416 B, Strict 35,448 B, LCD 35,540 B; was 30,236 B (Regular, at 97d7099). Most of
    the growth is outlines. A build without `SOURCE_DATE_EPOCH` varies by about 150 B in WOFF2 because `head.modified` changes.
  - Speed within noise (≤ 6%). CoreText growth unchanged (48.25×).
- **Residuals (documented, not fixed):**
  - An uncovered character (CJK, emoji, `➖`, accented letters in CoreText) is still a hard boundary: `字 -3+5=`
    computes.
  - Firefox's unsigned NBSP split: `1\u00a0000.5+1=` shows `1.5` in Regular (nothing in Strict).
  - The word look-back is 8 letters.
  - `(2+3) = 5+1=` and `2*3*4= 5+1=` still compute: only "digit, spaces, `=`" is prose equality.
  - WebKit box widths on leading-space signed rows (B3; host rule: `word-break: keep-all`).
  - B5: a word joiner inside a decimal fails closed (no result). B6: docs only.
- **Status:** ADOPTED.

## D55. v2.1: exact decimal division with a repetend bar; the remainder form under `ss02`
- **Before (v2.0):** division by one digit gives quotient and remainder: `17/5=3r2`, `10/3=3r1`.
- **After (v2.1, user decision 2026-12-23: "use the bar and keep 3r2"):**
  - Division gives the exact decimal in standard form (minimal repetend, shortest pre-period), with the repeating
    digits drawn with a bar over them: `17/5=3.4`, `15/5=3`, `7/8=0.875`, `10/3=3.3̅`, `1/6=0.16̅`,
    `22/7=3.1̅4̅2̅8̅5̅7̅`. Division by zero, overflow and the 20-digit limit behave as before.
  - The fraction depends only on the divisor d and the final remainder r (36 pairs with r ≠ 0). REM_INSERT (Type 2,
    called from REMAINDER) writes `q{d}_{r}_{v} → q{d}_{r}_{v} hDivPt{r} <fraction>` in one substitution, so the
    fraction is written whole or not at all. The Q-state machine is unchanged.
  - Fraction digits are plain `h{v}` or barred `hBar{v}`. Barred glyphs exist only for the digits 1 to 8 that
    actually repeat. `hDivPt{r}` draws "." and carries r for `ss02`. `hsBar1-8` and `hsDivPt1-8` join the D51
    pending family (now 30 glyphs) and draw the D54 crossed block. The visible `resBar{v}` is the digit, the
    underline and a new zero-advance `overbar` helper glyph.
  - `ss02` (remainder form) adds two lookups that run on the still-hidden result, between ZEROS and SEAL:
    REMFORM_JOIN (Type 4) turns the hidden point and fraction into `hRemForm{r}`, and REMFORM_SPLIT (Type 2) turns
    that into `hRem h{r}`, the v2.0 glyphs. SEAL and REVEAL then show `3r2`. `ss02` is on the D49 display-feature
    allow-list. `ss01` still beads only; barred digits stay 7-segment barred under `ss01`.
  - Oracle: a barred digit is written as the digit plus U+0305 (`constants.CHAR_COMBINING_OVERLINE`); the
    remainder form is `r{r}`. The Oracle computes the decimal independently (gcd, the exponents of 2 and 5, the
    multiplicative order of 10).
- **Fail-closed argument:** REM_INSERT grows the buffer, so a reset loses its output and SEAL never runs; barred
  glyphs are separate glyphs at every stage. SEAL and REVEAL are unchanged, so a cut shows only pending blocks or
  blocks followed by the true last digits (`▮▮▮▮5̅7̅`), never a prefix such as `3.1` or a bar-less `3.3`. Under
  `ss02` only the remainder form, nothing, or its pending forms are accepted; the decimal or a mix counts as WRONG.
- **Evidence (sub-agent, on 298a2c1 = D55 on the D54 base; `run_all --no-safari` ALL GREEN in 43 min 50 s):**
  - invariants 318/318; exhaustive HarfBuzz Regular 471,909/471,909, Strict 471,954/471,954, 0 aborts. They include
    the new div-decimal suite (20,920 per font) and the `ss02` remainder check (160,542 / 160,558).
  - CoreText 3,163/3,163; worst growth unchanged (48.25× / 38.8×, on + and −; `/` is 11.25×).
  - uharfbuzz forced-abort: Regular 5,191 and Strict 5,159 cuts, 0 WRONG; v1 control 1,096 WRONG.
  - Outline decoder 0 failures; barred vs plain digits 8/8 distinct (nearest 360 px, threshold 126 px).
  - Coverage 13,663/13,663 reachable, 3,113 proven unreachable. New claims: `hDivPt{r}` is never the last result
    glyph; `hBar3` and `hBar6` only end a repetend, so they are never sealed.
  - Browsers Chrome 100/100, Firefox 98/98, WebKit 89/89; PDF text, live typing and version matrix 12/12 pass;
    worst sanitizer 8.07% on 2.6.4.
  - test_abort_engines: 24 sweeps (6 versions × 2 fonts × plain/`ss02`), 0 WRONG; pending blocks only on 15.2.0.
    The control shows 6,198 WRONG.
  - After merging v2.0 (da28fda): invariants, canary and a 72-line spot check, 0 mismatches.
  - **Orchestrator verification on main (da28fda, SOURCE_DATE_EPOCH=1798000000), `sh tests/run_all.sh` including
    real Safari: ALL GREEN.**
    - Every step through the sanitizer budget passed in one run (4,107 s under load average 15–22). In that run the
      browser step failed only with Firefox "no report received" (the 5 s report wait). The fast-tests fix
      (25a1c49, a 30 s wait) was cherry-picked, then browsers, PDF text, live typing, the version matrix and both
      abort-engine steps were re-run in order: all green. Fonts were byte-identical to the committed release build
      throughout (md5).
    - invariants 318/318; HarfBuzz Regular 471,909/471,909, Strict 471,954/471,954, 0 aborts.
    - CoreText 3,163/3,163 per style, 3,154 streams identical; growth 48.25× / 38.8×.
    - Forced-abort fail-closed (Regular 5,191 and Strict 5,159 aborted runs); v1 control 1,096 WRONG of 26,444.
    - Outline decoder 0 failures; coverage 13,663/13,663 (3,113 unreachable); sanitizer upper bound 4.0%.
    - Browsers Chrome 100/100, Firefox 98/98, WebKit 89/89, Safari 89/89.
    - PDF text: Chrome, WebKit and Firefox, 27/27 Regular and 18/18 Strict, PDFKit the same. Live typing: 0 genuine
      failures.
    - Version matrix 12/12, worst sanitizer 8.07% on 2.6.4.
    - The abort-engines step **ran**: 24 sweeps (6 versions × 2 fonts × plain/`ss02`), 185,723 budget-cut shapings,
      0 WRONG. Pending blocks only on 15.2.0 (plain: Regular 10,902, Strict 11,978; `ss02`: 1,462 per font). The
      pre-D50 control shows 6,198 WRONG.
- **Cost (Regular, v2.0 → v2.1):** glyphs 3,109 → 3,166; lookups 135 → 137; GSUB 169,202 → 170,848 B; TTF
  328,012 → 332,012 B; WOFF2 35,416 → 36,240 B (Strict 36,624 B, LCD 36,352 B; release build with
  `SOURCE_DATE_EPOCH=1798000000`). Speed within noise: `22/7=` 20.4 → 21.3 µs.
- **Status:** ADOPTED.

## D55a. A Type 4 ligature is not abort-atomic on HarfBuzz ≥ 12
- **Before:** the first `ss02` design joined the VISIBLE point and fraction after REVEAL, assuming one ligature
  substitution is atomic.
- **Finding:** the engine sweep showed 72 WRONG on 15.2.0. uharfbuzz showed
  `99999999999999999999÷7=14285714285714285714r11̅4̅2̅8̅5̅7̅`.
  - Cause in the HarfBuzz source: from 12.0, `ligate_input` charges `max_ops` through `merge_clusters` and the
    glyph-flag code. An abort there sets `successful = false`, and `sync()` resets the pass while keeping the input
    array.
  - The ligature glyph has already been written in place over the first component, so it stays. The removal of the
    other components is lost. A cut ligature therefore shows its ligature glyph followed by the leftover components.
  - HarfBuzz ≤ 11 charges `max_ops` only on nested calls, so a direct ligature is never cut there; 2.6.4 showed
    0 WRONG.
- **After:** `ss02` runs on hidden glyphs before SEAL (D55). A cut there leaves only invisible glyphs, and the abort
  also stops SEAL, so the expression shows nothing. After the change: 0 WRONG on all six versions.
- **Rule (added to `docs/invariants.md`):** no ligature, and no multi-glyph Type 4, may touch visible glyphs.
- **Status:** ADOPTED. It is a general engine result for the thesis (ch6).

## D59. Formal verification of + / − (proof relative to a validated HarfBuzz 15.0 model)
- **Before.** The + / − engine was *tested*: exhaustively for short operands (D33: 2.46 million cases at N = 3),
  randomly for long ones, plus abort sweeps. "For all inputs up to the width" was a research item (v3 §2.4),
  and research/05 Corollary 2c argued it decidable in principle through one transducer.
- **After.** It is *proven* relative to a model of HarfBuzz 15.0 GSUB, for shapings that complete, through the
  display map. For every bare `A op B =` (op `+`, `-`, U+2212; 1 ≤ |A|, |B| ≤ n, leading zeros allowed) the
  font displays the line followed by exactly `str(int(A) op int(B))`. Proven for the shipped v2.0 and v2.1 fonts
  with n = 8 (3.7 × 10¹⁶ lines each), for test builds with W = 3, 4, 5, 8 (n = W, plus one operand at W + 1
  displaying unchanged) and W = 16 (|A| = |B| = 16 only), and for short signed decimal chains (§6; which chain
  shapes compute is taken from the Oracle). The method is symbolic simulation over column-ordered MDDs; one
  transducer (form (b)) is rejected because it provably needs ≥ 10^W states. x, ÷, text around the expression,
  aborts, other HarfBuzz versions, CoreText and DirectWrite stay tested, not proven.
- **Evidence.**
  - Proofs: research/artifacts/v3/proof/results/prove_*.json, all PROVEN, one path per shape, 0 broken cell
    partitions (asserted since the review). W = 8: 7.0 × 10¹⁷ inputs in 77 to 102 CPU-seconds.
  - Model validation (MEASURED): 15.9 million final buffers and 161,000 per-lookup snapshots on the v2.0 fonts,
    3,757,866 lines and 57,500 snapshots on v2.1, 0 disagreements with uharfbuzz 15.0 and 0 with the Oracle, 0 aborts.
  - Mutants: 7 planted defects (3 font, 3 engine, 1 spec) all REFUTED with confirmed counterexamples; a checker
    mutant that drops an assignment from a cell is REFUTED only by the partition assertion (0 counterexamples);
    the review's 7 narrower mutants all REFUTED, with prover counterexample counts equal to brute force.
  - Independent review: research/v3-proof-review.md, verdict SOUND WITH CAVEATS, no soundness hole. Its issues 1
    (v2.1 loader) and 2 (partition invariant) are fixed in code, 7 (path split) has a unit test, and 3–6, 8, 9
    (wording) are applied in this document.
- **Status.** ADOPTED as a research result, merged to main (2574475). No font change. The proof is a regression check to re-run on
  any GSUB change to + / − (first: v3 tiered rods, §2.2).
- **Numbering note:** D56 (tiered rods), D57 (`=?`) and D58 (multi-digit division) follow below; D60 records the RT6 and RT7 rounds.

## D56. v3: tiered rods for + and − (the default engine of v3.0)
- **Source:** branch `v3-tiers` (research/v3-tiers-v2.md), merged onto `v3-rc`. Red team RT6-A (research/RT6-A-tiers.md).
- **Before (v2.1):** every + / − expression gets the whole frame of R = W + F + 1 = 169 rods, and FETCH_1..4 read at
  distance R + t + 2 = 171..174. `1+1=` grows to 193 glyphs (48.25×; Strict 38.8×). A line of 50 short sums costs 25.9% of
  HarfBuzz 14.2.1's op budget. On HarfBuzz 2.6.4 two packed lines of the test family are blank (output cap, D38).
- **After:**
  - PAD writes a short frame of R1 = W1 + F + 1 = 29 rods (W1 = 20 integer digits). The short FETCH_1..4 read at
    distance 31..34.
  - Only when a top short rod reads a digit (`ovf1`, an operand with more than 20 integer digits) does EXPAND (Type 2)
    insert the other 140 slots for that expression. UNHIDE (Type 1) restores its operands. FETCH_1L..4L (Type 8,
    IgnoreLigatures, the v2.1 geometry on the long rod family) read the long columns.
  - NORMALIZE handles both rod families, so carries cross the tier boundary unchanged. SEAL, REVEAL and the D51
    pending blocks are untouched. W = 160 is unchanged.
- **Invariant changes:**
  - The top-level lookup list gains EXPAND, UNHIDE and FETCH_1L..4L between FETCH_4 and NORMALIZE. EXPAND and UNHIDE
    are forward and make no nested call, so SEAL is still the last forward pass (D33, D51).
  - The GDEF ligature class gains the short tier's hidden operands `hd{t}{P|N}_{v}`, `hpt{t}`, `hpad{t}` (88 glyphs).
    They draw like the confirmed operand glyphs, so a cut between FETCH and UNHIDE shows the typed text.
- **Evidence (MEASURED):**
  - Tier-boundary suite 2,930 / 2,930; the exhaustive and random suites unchanged; CoreText streams identical to
    HarfBuzz; six HarfBuzz versions pass; packed lines 172 / 172 on every version, 2.6.4 included (v2.1: 170 / 172).
  - Forced-abort sweeps: 0 WRONG. RT6-A cut 315,863 budget cuts on Regular and Strict over six engines: 0 WRONG, no
    misread caused by the tiers, tiers = v2.1 on every engine.
  - The op budget can cut inside EXPAND or UNHIDE only on HarfBuzz 15.2 and newer (0 of 144,364 cuts on 14.2.1). On
    2.6.4 to 14.2.1 only max_len stops there: 4,374 such stops, all no result (RT6-A A7, now documented).
  - Speed (uharfbuzz 15.0, interleaved medians): `1+1=` 253 → 58 µs; a 4-operand chain 465 → 118 µs; 50 sums per
    line 16.0 → 3.6 ms; 160 + 160 digits 9.0 → 7.5 ms. Growth of + / − 48.25× → 13.25×; the worst growth is now ×
    (21.25×). Ops on 14.2.1 and 15.2.0 are about 4.7× lower for short sums and 4% higher for 160 + 160.
  - Proof (D59 re-run): the v3.0 Regular font is PROVEN at n = 3 and n = 8 (the long tier on small frames; the transfer to
    W = 160 is argued).
- **Cost (Regular, v2.1 → tiers):** glyphs 3,166 → 3,405; lookups 137 → 143; GSUB 170,848 → 189,228 B; WOFF2
  36,240 → 38,912 B. Worst sanitizer budget on 2.6.4: 7.90% for tiers alone (v2.1: 8.07%); the v3.0 font with the division grid reaches 10.84% (hb-versions) and 2,042 of the 2,048 subtables that keep 8 sanitizer walks.
- **Variant build:** `build_font.py --tier1-digits 0` builds v2.1's single frame; `run_all.sh --tiers-dir DIR` runs
  every step on a variant build.
- **Status:** ADOPTED in v3.0 (tag v3.0, 24 Dec 2026). The default of all three fonts; the user reviewed it and approved it.
  The final RC run with real Safari is ALL GREEN (D61).

## D57. v3: `=?` for an expression that got no result
- **Source:** branch `v3-qmark` (research/v3-qmark-v2.md), merged onto `v3-rc`. Design chosen from a contact sheet.
- **Before (v2.1):** a recognised expression with no result (an operand over its limit, an aborted shaping,
  CoreText's growth cap) shows a bare `=`, the same as text that is not an expression.
- **After:**
  - A recognised `=` (CONFIRM's eqC, eqX, eqD0..eqD9, and the sealed eqDone) draws `=?` inside the `=`'s own cell
    (`stacked:D`: a condensed `=` and a full-height `?` side by side; advance unchanged).
  - REVEAL_EQ (Type 8, IgnoreLigatures, right after REVEAL) turns a sealed `=` next to a visible result glyph into the
    plain `eqShown`. So a plain `=` stands only next to the full, correct result.
  - The display text stays `=` (post name `uni003D.*`), so copy, paste and PDF text read `=`.
- **Design choice:** the two-cell drawing (`=` plus an underlined `?`) broke Apple PDFKit copy (26 / 30 lines). The
  small `?` above the `=` was a dot at 20 px. `stacked:D` reads as `=?` from 12 px; PDF 30 / 30, PDFKit 30 / 30.
- **Evidence (MEASURED):**
  - 0 MISLEADING and 0 FALSE_MARK in 14 sweeps on the first build and in all 24 engine sweeps and both uharfbuzz
    sweeps of v3.0 (HarfBuzz 2.6.4 to 15.2.0, both fonts, plain and `ss02`). Every cut in the tiered passes and in
    NORMALIZE leaves `=?`.
  - Invariants 327 / 327 at the time; version matrix pass; the proof shows `=?` as `=` plus a mark, so a mark left next
    to a result breaks it (removing REVEAL_EQ: 27 / 27 shapes refuted).
  - RT7 found one new problem: F5, `=?` beside a written answer after a host run split (FALSE_MARK, host split only).
- **Cost:** +2 glyphs, +1 lookup, +44 B GSUB, no measurable time, no sanitizer change.
- **Limits:** a bare `=` stays for cuts in GLUE, TAG and CONFIRM (12 to 13% of no-result `=`) and for × / ÷ with A over
  20 digits; on HarfBuzz 15.2 and newer a `=?` can stand next to the correct result; the mark is visual only.
- **Variant builds:** `--qmark off` builds the v2.1 `=`; `wide`, `stacked`, `stacked:A|B|C` stay buildable.
- **Status:** ADOPTED in v3.0 (tag v3.0, 24 Dec 2026). The default of all three fonts.

## D58. v3: division by a two-digit divisor (grid, K = 2)
- **Source:** branch `v3-div` (research/v3-div-v2.md), merged onto `v3-rc`. Red team RT6-B (research/RT6-B-div.md).
- **Before (v2.1):** `/` and `÷` take one divisor digit; `1000/37=` shows nothing.
- **After:**
  - A of 1 to 20 digits divided by B of two typed digits (a leading zero is allowed) runs a non-restoring long
    division on a grid of Type 8 passes, with 8 fraction phases after the integer phases.
  - Display (user decision, option (c)): if the remainder repeats or reaches 0 within 8 fraction digits, the exact
    decimal with the repetend barred (`1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`, `84/12=7`). Otherwise the first
    8 digits, truncated, and the cut marker `…` (`1/97=0.01030927…`). `5/00=E`; a three-digit B shows nothing; a
    one-digit B keeps D55; `ss02` shows `q r rem` for every division (`1000/37=27r1`).
  - 19 new top-level lookups: KDIV_COPY, KDIV_EXPAND, KDIV_FILL_B, KDIV_CASCADE, KDIV_QREAD, KDIV_RREAD, KDIV_EQ0 to
    KDIV_EQ8, KDIV_DECIDE, KDIV_STATUS, KDIV_FREAD (between MUL_READ and LOCAL) and KDIV_FORM (`ss02` only). The
    comparisons run in a mark-filtered view, so each rule spells out its exact context.
  - New glyphs: barred 0 and 9, the cut marker (`hCut`, `hsCut`, `resCut`) and the empty `hNull` under `ss02`.
- **Abort rule:** FREAD writes the marker first, so it is the last result glyph and SEAL's end. No cut can show a
  digit of a cut decimal without the marker.
- **Rule added to the D51 family:** a sealed glyph draws a block only if its revealed form draws a character. A block
  drawn for an empty glyph produced 520 WRONG (`▮▮▮▮▮1` for `0r1`) in the first round. The marker's sealed form draws three
  small squares, which cannot be read as a digit or a point.
- **K = 2 by measurement:** worst growth (`1/10=`) 59.6× at K = 2, 68.8× at K = 3, 78.0× at K = 4 (target 64×, cap 128×).
  Option (a) (`q r rem`, K = 4) was built first and recommended at 21×; the user chose (c).
- **Evidence (MEASURED, K = 2):**
  - `test_div_v2`: 145,943 lines per style (exhaustive |A| ≤ 3 × |B| ≤ 2, with an independent property check of every
    division and a mutation test), 0 failures. `run_all --no-safari --parallel` ALL GREEN, 0 SKIPPED.
  - HarfBuzz 471,949 / 471,994 lines, 0 aborts; CoreText 3,580 / 3,580, streams identical, worst growth 59.6×.
  - RT6-B on the K = 2, 4, 8 prototype: 0 WRONG and 0 MISREAD caused by the grid in 155,000 lines, 770,969 per-op
    budget cuts and 36,732 max_len stops.
  - 24 engine sweeps, 378,122 cut shapings, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK; pending blocks only on 15.2.0.
  - Proof (D59 re-run): the model loads the 48 `rlig` lookups including the grid; shipped Regular PROVEN at n = 3.
- **Cost (Regular, tiers + `=?` → grid):** glyphs 3,409 → 4,004; lookups 144 → 163 (35 → 54 top-level); subtables
  744 → 2,042; GSUB 189,272 → 303,166 B; WOFF2 39,336 → 58,100 B. Sanitizer: 8 full walks fit (12.46% of the
  subtable cap). A grid division takes 0.6 to 1.7 ms. On HarfBuzz 2.x a line of about 23 to 28 or more short
  two-digit divisions is blank (D38, fail-closed).
- **Found in RT6-B and fixed:** B4 (the LCD build crashed with the flag), B5 (a K = 8 claim about 2.6.4 did not
  reproduce; corrected) and B8 (the abort argument now says that only max_len cuts inside EXPAND on 14.2.1 and older).
- **B3 (decided 24 Dec 2026):** dates such as `12/25=` compute (`0.48`), because v2.1's syntax now reaches two-digit
  divisors. The user decided to keep v2.1's rule (D61). K = 3 needs a restructured grid.
- **Status:** ADOPTED in v3.0 (tag v3.0, 24 Dec 2026). The default of all three fonts with K = 2. Real Safari was run on the
  RC (D61); DirectWrite is not run.
- **v3.1 (branch `v3.1`, research/v3.1.md, research/v3-compact.md):** K = 3 is the default. A three-digit B computes
  (`1000/137=` shows 7.29927007 with all eight fraction digits barred, `999/999=1`); a four-digit B shows
  nothing (`5/1000=`). MEASURED on the shipped Regular with uharfbuzz. The trims (`--div-trim`: A is not padded, row 1 takes the
  dividend digits directly) and GSUB compaction (`--compact-gsub all`) pay for it.
  - MEASURED, Regular (v3.0 tag → v3.1): glyphs 4,005 → 4,126; lookups 163 → 164; subtables 2,042 → 1,990; GSUB
    303,168 → 317,464 B; WOFF2 58,592 → 59,720 B. Sanitizer: 8 full walks (12.15% of the cap). Worst growth 63.2× (target
    64×, research/v3-compact.md §2).
  - `test_div_v2` at K = 3 on the shipped fonts: 150,110 lines per style (Regular and Strict), 0 failures, 0 aborts.
  - K = 2 is still buildable: `--div-digits 2 --no-div-trim --variant-name NAME --output-dir DIR`.
  - The B3 rule (dates compute) now reaches three-digit divisors too (`1/100=0.01`).

## D60. RT6 and RT7: red-team rounds on v3
- **Source:** RT6-A (tiered rods, research/RT6-A-tiers.md, branch `rt6-tiers`), RT6-B (division grid,
  research/RT6-B-div.md, branch `rt6-div`) and RT7 (the v3.0 release candidate `3eff286`, research/RT7-rc.md, branch
  `rt7-rc`).
- **What held:**
  - RT6-A: no WRONG and no misread caused by the tiers, 315,863 per-op cuts, tiers = v2.1 on every engine.
  - RT6-B: no WRONG and no misread caused by the grid, 770,969 cuts, 106,656 guard-context pairs.
  - RT7: about 820,000 abort cuts and 128,000 max_len stops with 0 MISLEADING, 209,000 FALSE_MARK fuzz lines with 0,
    50,000 tier-boundary lines at 100%.
- **Findings and dispositions:**

| id | finding | disposition |
|---|---|---|
| RT6-A A2, RT6-B B2 | an uncovered keycap U+20E3 inside an operand starts a new operand (WRONG, Regular) | FIXED: U+20E3 and VS16 are inert covered glyphs; `1⃣000/7=` and `1️⃣2+3=` show nothing |
| RT6-A A1, RT6-B B1 | host run splits (Firefox, WebKit) compute the piece after the split | documented; Strict |
| RT6-A A3, RT6-B B6 | HarfBuzz 2.6.4 skips CGJ | documented (cosmetic) |
| RT6-A A4 | Strict and U+061C show nothing | documented (fail-closed) |
| RT6-A A5 | CoreText applies no GSUB on a 25,000-character line | documented (host limit) |
| RT6-A A7, RT6-B B8 | only max_len cuts inside EXPAND on 14.2.1 and older | documented in the abort argument |
| RT6-B B3 | dates (`12/25=`) compute as a two-digit division | DECIDED 24 Dec 2026: they compute (`12/25=0.48`), v2.1's rule is kept (D61) |
| RT6-B B4 | the LCD build crashed with the grid flag | FIXED |
| RT6-B B5 | the K = 8 claim about 2.6.4 | corrected (K = 8 is not shipped) |
| RT7 F1 | hidden default ignorables (TAG U+E0020..E007F, FVS U+180B..180D, U+180F) split an expression inside one HarfBuzz run (WRONG, every HarfBuzz) | pre-existing since v2.1; FIXED in cf56b47: the 100 code points map to one inert zero-advance glyph `hiddenignorable` (0 new lookups or subtables); RT7's F1 sweep went from 636/2,550 (Regular) and 18/2,540 (Strict) WRONG to 0 on 2.6.4, 3.4.0, 14.2.1 and 15.2.0 (research/RT7-fix.md). Left documented: an invisible covered character beside the space before a written answer (`2+2=\u180b 5` shows `2+2=4 5`; VS16 too, since the keycap fix); closing it needs new subtables, user decision |
| RT7 F2 | the keycap fix does not reach Chrome and Firefox (emoji fallback) | README host rules corrected by the rt7-fix agent |
| RT7 F3, F4, F6, F8 | host run splits at invisible characters, answers after a split, RTL and wrapping | documented (host rules); Strict does not fully cover F4 |
| RT7 F5 | `=?` beside a written answer after a host split (FALSE_MARK) | the one new v3 issue; host split only; documented |
| RT7 F7 | CoreText over 10,240 UTF-16 units shows a bare `=` | documentation gap, now documented |
| RT7 F9, F10 | HarfBuzz 2.6.4 skips VS16; PDF copy drops emoji parts | cosmetic |

- **Also found:** the README host rules were wrong in places (rule 2's NBSP advice makes Strict compute in Firefox;
  "a word joiner fails closed" holds only inside decimals). The rt7-fix agent corrects them.
- **Status:** ADOPTED in v3.0 (tag v3.0, 24 Dec 2026). The RT7 F1 fix is in (cf56b47); README host rules corrected (372ce9e). The remaining items are host
  limits. B3 was decided (D61). The `2+2=X 5` case (an invisible covered character beside the space before a written
  answer shows `2+2=4 5`) stays a documented known limit (D61).

## D61. v3.0 release: user decisions and font metadata
- **Source:** the user's review of the v3.0 RC on macOS, 24 Dec 2026 (morning); release commits 5ed17f4 (metadata) and
  fe2725d (stats); the RC run `research/artifacts/v3/rc/run_all-parallel-safari-final.log`.
- **Before:** v3.0 was a release candidate on `v3-rc`, pending the user's review. Two questions were open: dates without a
  year (RT6-B B3) and the `2+2=X 5` guard case (D60). The fonts had no copyright, designer, manufacturer or license
  strings, and the repo had no license file.
- **After (user decisions):**
  1. The `=?` drawing D (stacked:D) is the shipped drawing (D57).
  2. Dates without a year, such as `12/25=`, compute (`0.48`). This keeps v2.1's rule and closes RT6-B B3.
  3. `2+2=X 5` (an invisible covered character beside the space before a written answer shows `2+2=4 5`) stays a
     documented known limit. Closing it would cost GSUB subtables.
  4. The license is the SIL Open Font License 1.1, under the name miri-san-so.
  5. v3.0 is tagged and merged into `main`.
- **Font metadata (5ed17f4):** copyright "Copyright 2026 miri-san-so", designer and manufacturer "miri-san-so", the
  OFL 1.1 license text and URL (name IDs 13 and 14, https://openfontlicense.org). `OFL.txt` is at the repo root and in
  `glyphcalc/`. The designer and vendor URLs are empty on purpose while the repo is private.
- **Evidence:**
  - Only the `head` and `name` tables differ from the fully tested RC fonts; every shaping table is byte-identical.
  - Release checks on the rebuilt fonts: invariants 393/393, canary OK, HarfBuzz 148,457/148,457, CoreText 3,580/3,580
    (glyph streams identical to HarfBuzz).
  - The full suite that counts is the RC run with real Safari (`run_all-parallel-safari-final.log`): ALL GREEN, 0 SKIPPED.
  - Release sizes (`glyphcalc/build/*.stats.json`): WOFF2 Regular 58,592 B, Strict 58,912 B, LCD 58,888 B; TTF 492,356 B,
    492,852 B, 492,924 B. The Regular WOFF2 grew from the RC's 58,228 B because of the name strings.
- **Status:** ADOPTED in v3.0 (tag v3.0, 24 Dec 2026). Next is v3.1: GSUB compaction, smaller fonts and 3-digit division
  (research branches `v3-compact` and `v3-size`).

## D62. v3.1: 3-digit division (trims and compaction) and unique short glyph names
- **Source:** branches `v3-compact` (research/v3-compact.md: GSUB compaction and K = 3) and `v3-size` (research/v3-size.md: glyph
  names; its "shared names" were rejected, see below), the build notes in research/v3.1.md, the user's approval of 24 Dec 2026,
  and red teams RT8 (research/RT8-k3.md, 3-digit division) and RT8-N (research/RT8-names.md, glyph names). Builds on D58 (K = 2)
  and D49 (post names).
- **Before (v3.0):**
  - Division takes a divisor of one or two digits; `1000/123=` shows nothing. Worst growth 59.6x (`1/10=`, K = 2); at K = 3 the
    same grid is 68.8x, over the 64x target, and its subtables (2,134) lose one of the 8 sanitizer walks.
  - Every non-cmap glyph is named `uniXXXX.<internal name>` (D49 C-1: Quartz PDFs read the text from the part before the dot).
    The names cost about 1.4 KB of WOFF2 per style.
- **After:**
  - **3-digit divisors (K = 3).** Display is unchanged (option (c), D58): the exact decimal with the repetend barred, or 8
    cut digits and `…`; `ss02` shows `8r16` for `1000/123=` (`27r1` for `1000/37=`). `1000/123=8.1̅3̅0̅0̅8̅` (the repetend is
    13008). A divisor of four digits shows nothing and a one-digit divisor keeps D55.
  - **Grid trims (`--div-trim`).** (1) A is not padded for a grid division: a new nested Type 1
    lookup KDIV_UNPAD_A rewrites A's first digit so PAD inserts no padding, and KDIV_COPY gets a last context-free rule that
    gives a slot without an A digit a null. (2) No dividend glyph in any phase: row 1's c_0 carries the digit itself (110 new
    glyphs replace the 10 dividend glyphs). Net: +100 glyphs, +1 lookup; the grid is sized to the dividend length, not to 20.
    If the nested call is refused (HarfBuzz 11 and older after an exhausted budget), A stays padded and the old pad rule applies.
  - **GSUB compaction (`--compact-gsub all`).** (1) Type 8 subtables with the same backtrack and lookahead coverages and
    disjoint inputs are merged. (2) Runs of Type 6 format 3 subtables become one class-based format 2 subtable. A rule moves
    earlier only past subtables whose input coverage does not meet its own, so for every glyph the first subtable that can match
    is unchanged. Regular: 2,042 → 1,894 subtables at K = 2; 1,990 at K = 3 with the trims (2,157 without compaction).
  - **Compaction does not shrink the file.** MEASURED on v3.0 Regular: WOFF2 +660 B (+1.1%), GSUB +332 B. It frees subtable
    room, which K = 3 needs; 1,990 of 2,048 subtables keep 8 sanitizer walks (12.15% of the cap), 58 below the limit.
  - **Unique short glyph names.** cmap glyphs and `.notdef` keep their names; every other glyph is `u` + the code point it
    stands for + a counter (`u0020.1` ... `u0020.2636`, `u0031.43`). Quartz reads the part before the dot, so PDF text
    extraction works, and every name is unique. The internal names live in a glyph-ID map
    (`glyphcalc/build/GlyphCalc-<style>.glyphids.json`, written by the build, never shipped) that every test reads by glyph ID.
    `uXXXX.` does not match `EXPORT_NAME_PATTERN`, so a tool that skips the map fails loudly instead of reading a counter as a
    glyph name.
  - **Rejected: shared post glyph names** (v3-size's B2: every non-cmap glyph `uniXXXX`, repeated; about -4 KB of WOFF2).
    Red team RT8-N: PostScript output draws the last glyph of a repeated name, so `129+871=1000` printed as `129+871=` plus a row
    of `1`s (91 of 142 runs wrong), and Apple FontValidator, which Font Book runs on install, rejected the font
    (`'post' table usability`, exit 255). Shared names are not shipped.
  - **Rejected: post format 3 (no names).** It saves 5.1 to 5.4 KB of WOFF2 but PDF text from Safari and Firefox on macOS
    breaks (178 mismatches; WebKit 10 / 31 lines survive, PDFKit 0 / 31). It brings back the D49 C-1 bug.
  - **Version 3.100.** Metadata as in v3.0 (miri-san-so, OFL 1.1, D61).
- **4 digits are impossible:** `1/10=` at K = 4 is 72.4x with the trims built (MEASURED) and 64.8x with every trim on paper
  (ESTIMATE; target 64x, cap 128x), and 2,082 subtables lose the eighth sanitizer walk.
- **Guards added:** `test_invariants` 4c (names unique; `fontTools.agl.toUnicode` of every hidden glyph's name is its intended
  PDF text) and 12 (Apple FontValidator CLI: 0 failures and 0 warnings on the three TTFs); `test_pdf_text` PostScript leg
  (`cupsfilter` plus `ps_type42_check.py`: no repeated `/CharStrings` key). Each was checked against the shared-name font, which
  fails it.
- **Costs (MEASURED on the candidate, uharfbuzz 15.0 and the hbshape builds):**
  - Every grid division is about 35% slower: `1000/37=` 0.82 → 1.10 ms, `1/10=` 0.63 → 0.86 ms, `84/12=` 0.72 → 0.96 ms. A
    2-digit division pays for the 3-digit grid.
  - The worst op share on HarfBuzz 14.2.1 goes from 22.0% to 28.9% (a random 11-digit by 3-digit line; 3.5x headroom left).
    On 2.6.4: 11.3% → 11.6%; on 15.2.0: 2.2% → 3.2%.
  - On HarfBuzz 2.x fewer long divisions fit on one line (max_len, fail-closed: blank, never a wrong digit). Copies before the
    first blank on 2.6.4: `1/97=` 28 → 26, `1000/37=` 23 → 21, `12345678901234567890/77=` none in 80 → 10. RT8 K4: on 2.6.4 long-dividend
    divisions packed on one line fail closed only at certain counts (windows such as 10, 15, 22 to 23), not from a fixed limit;
    every other engine computed all 80.
  - Worst growth 63.2x, reached by any one-digit A over a two-digit B (`9/99=`; RT8 K8: two-digit divisions went from 59.6x to
    63.2x). Strict 52.83x.
  - **Size (MEASURED, shipped fonts).** v3.1 is slightly larger than v3.0. Glyphs 4,005 → 4,126, subtables 2,042 → 1,990, GSUB
    303,168 → 317,464 B (Regular and LCD; Strict 320,470 B). WOFF2: Regular 58,592 → 59,720 B (+1,128), Strict +996 (59,908),
    LCD +820 (59,708). TTF 491,696 / 494,740 / 492,264 B. Lookups 164 (54 top-level), 3,582 rules (Strict 3,585).
    The same v3.1 GSUB with v3.0-style names is 61,320 B (written by fontTools, so +-500 B brotli noise): K = 3 with the trims and
    compaction costs about +2.7 KB, and the unique names save about 1.6 KB (RT8-N: 1.4 to 2.1 KB).
- **Evidence:**
  - Compaction is behaviour-identical (MEASURED): 911,565 shapings (uharfbuzz 15.0, default, ss01, ss02; glyph IDs, clusters,
    advances, offsets, success flag and glyph flags), 0 differences; Strict 911,652, 0. On six HarfBuzz builds (2.6.4 to
    15.2.0) 182,741 planned cuts, 0 differences in op costs or in what a cut shows (Strict 194,290, 0). The default build
    with the flags off is byte-identical to v3.0. RT8: 147,530 compaction comparisons against v3.0, 0 unexplained differences.
  - Final v3.1 run (`research/artifacts/v3.1/`): `run_all.sh --no-safari --parallel` ALL GREEN, 0 SKIPPED, 22 steps, 3,725 s
    wall; the real-Safari run: `run_all.sh --parallel` with real Safari ALL GREEN, 0 SKIPPED, 22 steps, 3,390 s wall (2026-12-24, MEASURED; the run rebuilds the fonts without SOURCE_DATE_EPOCH, so only the head timestamps differed from the committed fonts). Invariants 399 / 399; HarfBuzz 471,988 / 472,033, 0 failures; coverage
    115,184 lines, 0 wrong, reachable 20,696 / 20,696; forced aborts 17,283 / 17,301 shapings, 0 WRONG / MISLEADING / FALSE_MARK;
    24 engine sweeps, 0 WRONG; sanitizer 8 walks (12.15% of the cap), worst budget 10.99% on 2.6.4; hb-versions 12 / 12;
    CoreText 3,580 / 3,580, streams identical, worst growth 63.2x Regular and 52.83x Strict; outline decoder 61,252 / 61,289;
    browsers Chrome 114 / 114, Firefox 112 / 112, WebKit 103 / 103; PDF text 31 / 31 and 21 / 21 on 3 engines plus PDFKit,
    PostScript 0 repeated keys; live typing 0 genuine failures; OTS passes. `test_div_v2` at K = 3: 150,110 lines per style,
    0 failures.
  - Red team RT8 (research/RT8-k3.md): 0 WRONG, 0 FALSE_MARK, 0 MISLEADING drawn. About 530,000 division shapings checked
    against Fraction, including an exhaustive 1- to 2-digit A by 3-digit B set (440,000); 323,198 per-op cuts on 4 engines;
    115,575 max_len stops; 147,530 compaction comparisons against v3.0 with 0 unexplained differences. Doc findings applied:
    - K1: a fraction in prose with a 3-digit denominator now computes (`1/128= inch` → `0.0078125`, `640/480=`), the same
      policy the user chose for dates without a year (D61). Dates with a year still do not compute (24 forms tested).
    - K3: a divisor longer than 3 digits (`5/0007=`) shows a bare `=`, not `=?`. It joins the `=?` gaps list in the README.
    - K4 and K8: see Costs.
  - RT8-N (research/RT8-names.md): shared names rejected (above); unique names pass FontValidator and the PostScript check.
  - Proof (D59 re-run): PROVEN at n = 3 and n = 8 on the v3.1 GSUB (§16); re-run on the shipped font by the orchestrator: see §17.
- **Risks (recorded in research/v3-compact.md §4):**
  - Sanitizer margin: 58 subtables below the limit of 2,048. A feature that adds more loses a walk; re-run
    `measure_sanitizer_budget.py` on every build.
  - Compaction equality on HarfBuzz 15.2 is measured, not proven (the format 2 path charges skipped glyphs through its own
    iterator). Re-run `diff_shaping.py` and `diff_engines.py` after any grammar change or new HarfBuzz.
  - The nested KDIV_UNPAD_A call is a new cut point. A refused call falls back to the padded path (0 WRONG in the sweeps).
  - Tools that read glyph names from the font must use the glyph-ID map. The Windows font validator was not run
    (Apple FontValidator: 0 failures, 0 warnings on all three TTFs (invariant 12)).
  - Not run: DirectWrite. Real Safari: 103 / 103 width checks (with the documented engine limitations).
- **Deferred:** a divisor-sized grid, so 2-digit divisions keep v3.0 speed. Its constant read distances (QREAD, RREAD, FREAD)
  are why the null slots and quotient rods are still sized to 20; sizing them to the dividend would need per-length rules.
  Also: the tests hard-code an old scratch path (`/private/tmp/claude-501/s/953631655332/...`, pre-existing since v1); make them
  use `tempfile`.
- **Status:** ADOPTED in v3.1 (tag v3.1). User approval 24 Dec 2026.

## D63. v3.2: frequency subtable order (division speed); the divisor-sized grid not built
- **Source:** branch `grid-b` (research/grid-b.md, "B0"), branch `grid-a` (research/grid-a.md), branch `tests-tempdir`, red team RT9
  (research/RT9-order.md, branch `rt9-order`). Builds on D62 (K = 3) and D58 (the grid).
- **Before (v3.1):**
  - Every grid division is about 35% slower than in v3.0 (D62), because 2-digit divisions run on the 3-digit grid.
  - KDIV_CASCADE is about 2/3 of a grid division's time. It tried about 83 failing subtables per cell, because the commonest
    carry tags (A0, A1, Sm1) and the commonest digit (9) came late in the lookup.
  - The divisor-sized grid (2-digit divisions at v3.0 speed) was deferred (D62).
  - The test scripts hard-coded an old session's scratch folder.
- **After:**
  - **Frequency order (B0).** `build_font.py --grid-order frequency` orders the subtables by measured frequency inside groups of
    mutually exclusive rules: CASCADE's tags and digits, and FREAD's hidden rule first. The order inside a group cannot change what
    matches, because the rules in a group exclude each other. Output is identical to v3.1: glyphs 4,126, lookups 164, subtables
    1,990 (Strict 1,991), GSUB 317,464 B (Strict 320,470 B), the same op counts. Only the order changes.
  - **Faster division (MEASURED; uharfbuzz, median, interleaved; the orchestrator's run):**

    | line | v3.1 | v3.2 |
    |---|---|---|
    | `1000/37=` | 845 µs | 495 µs (about 41% faster; v3.0 was about 620 to 640 µs) |
    | `1/97=` | 668 µs | 484 µs |
    | `1000/123=` | 835 µs | 475 µs |
    | `129+871=` | 68 µs | 68 µs (unchanged) |

    grid-b's table, on a loaded machine: `17/50=` v3.0 642, v3.1 862, v3.2 425 µs; `1/128=` 764 → 507 µs; `999/999=` 997 → 670 µs.
    The v3.1 slowdown of about 35% is gone: 2-digit divisions are now faster than in v3.0.
  - **Size (MEASURED).** WOFF2 Regular 59,720 → 59,832 B (+112), Strict 59,908 → 60,100 B (+192), LCD 59,708 → 59,772 B (+64).
    TTF unchanged (491,696 / 494,740 / 492,264 B). The WOFF2 change is only Brotli compressing the reordered tables.
  - **Tests.** The harness no longer hard-codes an old scratch path. `testlib.scratch_dir(label, per_process=True)` makes a
    per-process folder under `$GLYPHCALC_SCRATCH` or the system temp folder and removes only its own folder at exit. The explainer's
    `WORK` default uses it too.
  - **Version 3.200**, tag v3.2, 2026-12-24. Metadata unchanged (miri-san-so, OFL 1.1, D61).
- **Not built: the divisor-sized grid.**
  - grid-a (research/grid-a.md): a separate K = 2 grid ("sized") needs 2,422 subtables, over the limit of 2,048 (6 sanitizer walks,
    not 8), so it does not fit. A K = 2 dummy column inside the K = 3 grid ("shared") fits (1,991 subtables) but gains only 3 to 4%
    over B0, for 44 new glyphs and +0.6 KB.
  - grid-b (research/grid-b.md): blocks sized to |B| are infeasible. CASCADE and FILL_B read at the row stride, no ignore flag can
    hide a column, and narrow copies need about 760 more subtables (ESTIMATE).
- **Evidence:**
  - grid-b: `test_div_v2` at K = 3, 150,110 / 150,110 in Regular and Strict; every A / B with A, B in 0..999, plain and `ss02`,
    2,000,000 / 2,000,000; 36,000 shapings glyph-identical to v3.1; forced-abort sample 93,110 cuts, 0 WRONG / MISLEADING /
    FALSE_MARK; HarfBuzz 2.6.4 packed-line windows unchanged; 14.2.1 worst op share 28.9%, unchanged.
  - grid-a: exhaustive 1- to 3-digit A by 1- to 3-digit B, 134,200 / 134,200.
  - Orchestrator: 9,018 shapings (all operators; plain, `ss01`, `ss02`) glyph-identical to v3.1. `+` and `-` PROVEN to n = 8 on the
    shipped v3.2 Regular (md5 2061052a1086f9bce186dd34211144c9; 192 shapes, 97 s).
  - Full suite with real Safari: `run_all.sh --parallel` with real Safari ALL GREEN, 0 SKIPPED, 22 steps, 4,099 s wall (2026-12-24, MEASURED; SOURCE_DATE_EPOCH set, fonts byte-identical to the committed ones; Safari 103 / 103)
  - Red team RT9 on the reordering (research/RT9-order.md): SHIP: 0 WRONG / MISLEADING / FALSE_MARK. A static proof shows all 12,061 reordered subtable pairs (KDIV_CASCADE 11,901, KDIV_FREAD 160) can never match the same glyphs (a planted overlap is caught); about 900,000 intermediate glyph streams are identical to v3.1; 693,660 per-op cuts per font on five HarfBuzz versions are identical to v3.1 field by field; CoreText 3,580 / 3,580; Chrome, Firefox and WebKit identical. Speed: 30 to 50% faster than v3.1 on short dividends; a 20-digit dividend gains about 28% (`12345678901234567890/999=` 2,797 to 2,025 us); no line is slower (all MEASURED)
- **Risks:** the sanitizer margin is unchanged (58 subtables below 2,048). The order is measured on the current inputs; a grammar
  change needs the frequencies measured again for speed only. Correctness does not depend on the order, as long as the rules
  of each reordered group stay mutually exclusive (RT9 checks that statically). Windows (DirectWrite) was not run.
- **Deferred / next:** the Windows DirectWrite check; the thesis write-up; optional: the COPY null-slot cost (+22 µs); optional:
  the "shared" K = 2 dummy column (3 to 4% more).
- **Status:** ADOPTED in v3.2 (tag v3.2).

## D64. v3.3: null-slot pre-pass and the K = 2 dummy column (division speed)
- **Source:** branch `speed-copy` (research/speed-copy.md), branch `speed-dummy` (research/speed-dummy.md, based on grid-a's
  `--div-grid shared`, research/grid-a.md), branch `v3.3-speed` (the combination). Builds on D63 (frequency order) and D62 (K = 3).
- **Before (v3.2):**
  - A grid division's A is not padded (the v3.1 trim), so each slot past |A| is null. KDIV_COPY tried all 11 of its rules on such a
    slot, each walking back across the slots, the operator and A, before the context-free fallback matched. KDIV_COPY cost
    35 to 37 us on a short division.
  - A 1- or 2-digit divisor ran in the K = 3 blocks, so KDIV_CASCADE computed all 5 columns although the top column is empty.
  - Both were left as optional work in D63.
- **After:**
  - **Null-slot pre-pass (speed-copy).** A new top-level lookup KDIV_NULLS runs just before KDIV_COPY. It turns the grid's null
    slots into `kdnull` in one walk each, through a nested lookup KDIV_NULL_SLOT. KDIV_COPY then meets only slots that read a digit.
    COPY's fallback stays as the fail-closed net. Output is identical to v3.2.
  - **K = 2 dummy column (speed-dummy).** A 1- or 2-digit divisor runs in the K = 3 blocks with a dummy top column, so KDIV_CASCADE
    computes 4 of 5 columns. CONFIRM picks the K = 2 operator by |B|. grid-a measured +44 glyphs and about +0.6 KB of WOFF2.
  - **Speed (MEASURED alone, uharfbuzz, median, interleaved):**

    | change | line | v3.2 | change alone |
    |---|---|---|---|
    | speed-copy | `1000/37=` | 518 us | 490 us (about 5% faster; KDIV_COPY 35 to 37 us becomes KDIV_NULLS about 6 us plus KDIV_COPY about 1 us) |
    | speed-copy | 20-digit dividend | unchanged | unchanged (it has no null slot) |
    | speed-dummy | `1000/37=` | 482 us | 459 us (2-digit divisions about 5% faster) |

    Combined (the `v3.3-speed` build): `1000/37=` 496 → 443 µs (−10.6%), `1/97=` 491 → 442 µs (−10.1%), `17/50=` 348 → 306 µs (−12.0%), `1000/123=` 469 → 447 µs (−4.8%), `999/999=` 559 → 534 µs (−4.4%); `12345678901234567890/999=`, `129+871=` and `512*512=` unchanged within ±0.5% (MEASURED, uharfbuzz, median of 301 interleaved runs against the v3.2 tag)
  - **Size.** speed-copy alone: +22 subtables (2,012; Strict 2,013), WOFF2 +508 B Regular. speed-dummy alone: +44 glyphs, about +0.6 KB.
    Combined: glyphs 4,170, lookups 166 (55 top-level), subtables 2,013 (Strict 2,014; the limit is 2,048),
    WOFF2 Regular 60,768 B, Strict 60,900 B, LCD 60,820 B; TTF Regular 501,480 B, Strict
    504,524 B, LCD 502,048 B. Worst growth: 63.2× (unchanged).
  - **Engine limits.** speed-copy alone raises the HarfBuzz 2.6.4 worst op share from 11.6% to 16.6%, and the 14.2.1 share from 28.9% to
    29.1%. Combined: 2.6.4 16.6% (11.6% at v3.2), 14.2.1 29.14% (28.91% at v3.2).
  - **Version 3.300**, tag v3.3, 2026-12-25. Metadata unchanged (miri-san-so, OFL 1.1, D61).
- **Evidence:**
  - speed-copy: `A/B=` for A, B in 0..999, plain and `ss02`, both styles, 4,000,000 lines equal to v3.2 (research/speed-copy.md).
  - speed-dummy: verdict SHIP; forced-abort sweeps (20 version by font sweeps) WRONG 0 (research/speed-dummy.md).
  - Combination: full suite ALL GREEN (MEASURED), all 22 steps, real Safari included: 17 steps and Regular coverage in one parallel run; Strict coverage in a separate run on the same commit (each 0 reachability failures, 0 wrong lines); the last 4 steps (sanitizer budget ×2, PDF text, live typing) run on their own after the parallel run was stopped to skip a repeated Strict coverage pass. Sanitizer: 8 full walks, 12.29% of the 16,384 cap (research/artifacts/v3.3/); red team SHIP (MEASURED): 0 visible differences from v3.2 over 220,000 leading-zero shapings per style (divisors 00..099), packed and mixed lines on six HarfBuzz versions; 67,987 forced cuts on `/00`-style lines, 0 WRONG / MISLEADING / FALSE_MARK; `kd2Op_*` post names unique and copy back as `/` and `÷` (research/RT10-v33.md); exhaustive division check every A/B with A, B in 0..999, plain and ss02: 2,000,000 / 2,000,000 final outputs equal to v3.2 in each of Regular and Strict (MEASURED); an independent visible-output check, 20,484 random, packed and leading-zero lines, 0 differences;
    forced-abort sweep 371,608 budget cuts over 20 sweeps (HarfBuzz 2.6.4, 3.4.0, 11.0.0, 14.2.1, 15.2.0 × Regular/Strict × plain/ss02), 0 WRONG / MISLEADING / FALSE_MARK (MEASURED).
  - `+` and `-` proof: the + and - lookups are untouched; the proof is re-run on the shipped v3.3 Regular: PROVEN, width 8 without the overflow shapes, 192 shapes, 0 broken cell partitions, 75 s (Regular md5 76b29464e9bf6e1f9387154fc56d89ab).
- **Risks:** the sanitizer margin shrinks to 2,013 against 2,048 subtables. The 2.6.4 worst op share rises with the new pass
  (11.6% to 16.6% for speed-copy alone). Correctness does not depend on the pre-pass: the COPY fallback still catches a slot it
  misses, so a missed slot fails closed. Windows (DirectWrite) was not run.
- **Deferred / next:** the Windows DirectWrite check; optional: deduplication of the thesis chapter 5 and 6 passages.
- **Status:** ADOPTED in v3.3 (tag v3.3).

## D65. v3.4: row-ripple multiplication with frequency rule order (long `×` faster)
- **Source:** branch `mul-ripple` (`research/mul-ripple.md`; commits cea82e0 and 7059523, then 1ca6d66 on `release-v3.4` for Version 3.400
  and `run_all.sh --skip-coverage`). Built on D43 (the soroban grid), D44 (reachable coverage), D51 (fail-closed) and D63 (frequency order).
  The planning notes of this round (a per-lookup profile of v3.3 `×`, the constraint sheet, the rule-key and frequency study, and a
  reading of how another arithmetic font multiplies) are session notes and are not in the repo; the figures this entry needs from them are given here.
- **Before (v3.3):**
  - `×` was five lookups: MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_CARRY, MUL_READ. MUL_CSA is a carry-save pass: cell (j, k') sums
    the low digit of cell (j-1, k'+1) at distance N+1, its own a·b, and the high digit of cell (j-1, k') at distance N+2, and stores
    the pair `xs{K}_{s%10}_{s/10}`. MUL_CARRY then ripples the carries along the top row into `xc_{d}_{c}_{h}`.
  - **Where the time went (MEASURED, v3.3 Regular, HarfBuzz 15.0 via uharfbuzz 0.57, median of 101 to 111 runs, loaded host, about ±5%):** a
    20 × 20 product took 3,813 µs, 503 glyphs, and MUL_CSA alone took 3,308 µs (87%). MUL_CSA is 101 subtables, all with the same
    300-glyph input coverage, so a cell tries them in order until one matches: 48.5 subtables per cell on average, each failing
    only after walking N = 20 wildcards, so about 970 glyph tests per cell and 407,864 for a 20 × 20 product (about 95% of them
    wildcard tests that always succeed). The cost grows as q·N² (about 8.8 µs per digit pair for random operands). Short products
    are dominated by a fixed floor of about 290 µs (`1×1=`): row 0 alone (21 cells that fall through to the fallback rule) cost
    about 190 µs.
  - HANDOFF and README carried "a cheaper MUL_CSA is described (D43 section 7), not built". Section 7 lists a row-0 cell kind and grouping the rules by low digit as possible fixes; neither was built.
- **After (v3.4):**
  - **Row ripple.** Each cell reads the carry from its right neighbour in the same row instead of the previous row's carry-save
    pair: s = digit(j-1, k'+1) + a·b + carry(j, k'-1). Type 8 runs right to left, so the right neighbour has already been rewritten by
    the same pass and holds its final digit and carry. A cell therefore leaves MUL_CSA final, the top row included, and
    **MUL_CARRY is removed**. The grid, FILL_A0, FILL_A and MUL_READ are unchanged (READ now reads the top row's `xsP` low digit
    where it read `xc`). `×` is four lookups. No new glyphs: the carry-save family `xs{R,Q,P}_{s%10}_{s/10}` is already (digit, carry); the
    200 `xc_*` glyphs are no longer made (3,970 glyphs, from 4,170).
  - **Rule keys (the unit of ordering).** Every MUL_CSA subtable is one Type 8 rule, input `@XF_ALL'`, 300 glyphs:
    - `full:c{C}:d{D}` (100 rules, C and D in 0..9): `rsub @XF_ALL' @MCARRY_C @WILD_CSA x (N-1) @LOW_SRC_D by s = D + a·b + C`. The carry C is
      the **first** lookahead glyph (distance 1), the previous row's digit D the last (distance N+1).
    - `row0:c{C}` (10 rules): `rsub @XF_ALL' @MCARRY_C by s = a·b + C`, for row 0 and a single row, which have no previous row: their read at N+1
      lands on `eqX`, `topX` or a `rodX`, which no digit class holds, so every `full` rule fails and `row0` applies.
    - `MCARRY_C` is every `xs*` glyph with high digit C; `MCARRY_0` also holds the row heads and `eqX`, so a tail (k' = 0) always gets
      carry-in 0 and a row's leftmost cell (k' = N) reads digit 0 from the previous row's head (`LOW_SRC_0` holds the heads).
  - **Frequency order (D63's trick, applied to the new rules).** `src/mul_order.json` lists all 110 keys, most frequent first,
    chosen for a 60/25/15 mix of random 1..20-digit lines, 1..6-digit lines and 20 × 20 lines (`--mul-order PATH` builds any other order).
    `full:c0:d0` is first (41.5% of the mix's cells, mostly from A's zero padding). Only one order constraint exists: `row0:c{C}`
    must come after all ten `full:c{C}:d*` (it overlaps them), which the builder checks. The 100 `full` keys are mutually exclusive
    (the classes `MCARRY_0..9` are disjoint, so are `LOW_SRC_0..9`), so their order cannot change an output.
  - **The old grid stays buildable.** `build_font.py --mul-grid csa --variant-name NAME --output-dir DIR` rebuilds v3.3's `×`
    **byte for byte** (MEASURED by the builder, Regular and Strict: GSUB, GDEF, cmap, glyf and hmtx tables and the glyph order are
    identical to the v3.3 fonts of 1614876; the FEA text differs only in the variant's name). `--mul-grid ripple` is the default.
    MUL_CARRY exists only in a csa build (`constants.MUL_GRID_LOOKUPS_CSA`; the pre-D50 control font of `test_abort_engines` uses it).
  - **Why s <= 99 and no carry leaves the leftmost cell (PROVED, `research/mul-ripple.md` section 2).** With b the row's multiplier digit, carry(k') <= b by
    induction (tail carry-in 0; s <= 9 + 9b + b = 10b + 9, so carry <= b). So s <= 99 and the pair is one of the existing `xs*` glyphs
    (the builder also raises if a sum reaches 100). At k' = N, a = 0 and d = 0, so s = carry-in <= 9 and no carry leaves. Summing the
    row's cells shows each row adds a·b_j·10^j exactly, so the tails and the top row spell A·B. A Python model of the grid checked s <= 99 and no
    carry out of the leftmost cell on 80,000 lines.
  - **Size (MEASURED, `build/*.stats.json` and the shipped files).**

    | font | glyphs | lookups (top-level) | subtables | GSUB | TTF | WOFF2 |
    |---|---|---|---|---|---|---|
    | Regular | 3,970 (4,170) | 165 (54) (166 (55)) | 2,001 (2,013) | 326,302 B (325,588 B) | 497,596 B (501,480 B) | 60,192 B (60,768 B) |
    | Strict | 3,970 | 165 (54) | 2,002 (2,014) | 329,308 B (328,594 B) | 500,636 B (504,524 B) | 60,104 B (60,900 B) |
    | LCD | 3,970 | 165 (54) | 2,001 (2,013) | 326,302 B | 498,164 B (502,048 B) | 60,228 B (60,820 B) |

    (v3.3 in brackets.) MUL_CSA 101 → 110 subtables, MUL_CARRY's 21 gone: 12 fewer in all, 47 (Strict 46) below the 2,048 budget that keeps
    8 sanitizer walks (35 at v3.3, Strict 34). WOFF2 −576 B Regular, −796 B Strict, −592 B LCD against v3.3. Worst division growth 63.2× (unchanged); the
    buffer of a 20 × 20 product is still 503 glyphs. The shipped fonts are Version 3.400 and differ from the verified `mul-ripple`
    fonts (7059523) only in the `head` and `name` tables; the figures above are the shipped files (`build/*.stats.json`).
  - **Speed:** MEASURED against the v3.3 tag, uharfbuzz, median of interleaved runs: `7×5=` 290 → 119 µs (−59%), `7391×5026=` 433 → 190 µs (−56%), `739184620×502648193=` 1,004 → 388 µs (−61%), `73918462057391846205×5=` 348 → 187 µs (−46%), `5×73918462057391846205=` 485 → 309 µs (−36%), `125125*12512521=` 616 → 259 µs (−58%); `129+871=` (67 → 66 µs) and `1000/37=` (443 → 447 µs) did not move (MEASURED, uharfbuzz, Regular, median of 301 interleaved runs against the v3.3 tag, research/artifacts/v3.4/speed-v34.json). The 20 × 20 line: 3,804 → 1,210 µs (−68%, 3.1 times faster);
    `512*512=`: 341 → 154 µs (−55%). Before measuring, the estimates were these (ESTIMATE, not results): the rule-key study counted the checks per
    cell for the shipped order on simulated workloads (40,000 + 40,000 + 6,000 random expressions, product checked against Python): 97.0 glyph checks per cell for the mix (v3.3: about 970; the naive carry-major order: 107.6),
    90.9 for random 1..20 × 1..20, 88.0 for 1..6 × 1..6, 136.4 for 20 × 20, and 294.3 for all-nines operands (about 3.3 times fewer than today, where order cannot
    help); the model assumes time proportional to checks, so it is an upper bound for MUL_CSA only, and the lookups that did not change (FILL_A 364 µs, READ 110 µs, the floor) stay.
  - **Engine limits:** the grid still makes no nested calls. Worst op share of `×`: 2.6.4 8.50% (8.50% at v3.3), 14.2.1 36.62% on `999×99999999999=` (36.97% at v3.3), `×` lines (MEASURED by the mul checker and by RT11's digit hill climb). Sanitizer: 8 full walks, 12.21% of the 16,384 cap in Regular and 12.22% in Strict (2,001 / 2,002 subtables per walk, research/artifacts/v3.4/).
  - **Version 3.400**, `SOURCE_DATE_EPOCH=1798000000`, release date 2026-12-25. Metadata unchanged (miri-san-so, OFL 1.1, D61).
- **Alternatives considered:**

  | Design | Estimate for 20 × 20 (ESTIMATE) | Cost | Verdict |
  |---|---|---|---|
  | Keep carry-save; only order the 100 MUL_CSA subtables by match frequency | about 2.2 ms (ESTIMATE from the planning notes, not in the repo: mean subtables tried 46.0 → 23.5, MUL_CSA 3.3 → 1.7 ms) | no glyph or rule change; all-nines operands gain nothing | rejected: ripple makes a wrong rule fail at the first glyph, which order alone cannot do |
  | Keep carry-save; give row 0 its own cell kind so its CSA rule matches first | saves about 190 µs (about 5% at 20 × 20, about half of `1×1=`'s CSA time) | new glyphs | rejected as the main step: ripple's `row0` rules do the same job |
  | Row-ripple grid, order by frequency | about 1.0 to 1.2 ms (design estimate); the rule-key study puts MUL_CSA at 7 to 11 times fewer checks | rule change in one lookup, net subtables −12, no new glyphs, no nested calls | **adopted** |
  | Digit-serial register ported to Type 8 (a time-multiplexed accumulator) | 0.4 to 0.6 ms | about 460 subtables against about 190 available; about 2,000 new states; the old-engine nested-call share would reach about 30% even with adaptive places | rejected: over the 2,048 subtable budget unless `÷` or `±` give up about 270 |
  | Digit-serial with forward Type 6 Format 2 passes and shared nested lookups | 0.4 to 0.7 ms | 50 to 70 subtables but 3,000 to 10,000 new states and 2 to 3 nested calls per cell per place: 60 to 90% of the HarfBuzz 2.6.4 budget; forward passes are where aborts land mid-pass | rejected: breaks the headroom policy; revisit only with a re-planned budget |

- **Why this one:**
  - It is a rule-level change to one lookup and removes another. The glyph family, the grid layout, the lookup order, the fail-closed
    structure and the "no nested calls" property stay as they were.
  - It leaves the 2,048 budget with more room, not less.
  - It attacks what the profile found: the failing walks. A rule with the wrong carry fails after **one** glyph test instead of after N + 2.
  - The two register designs are 2 to 3 times faster again on paper, but they cost the budget (subtables or nested calls) that
    the other operators already use. They stay as the long-term option, not a v3.4 choice.
  - D63 already showed that frequency order is safe when the rules are mutually exclusive; here exclusivity is argued from the classes and checked by the builder.
- **Fail-closed argument (rules of the constraint sheet; same structure as D51):**
  - **No visible digit before SEAL.** MUL_CSA writes the same zero-width, inkless `xs*` glyphs as v3.3. Nothing after it changed, so SEAL and REVEAL are untouched.
  - **An unfinished grid is not sealable.** A cell MUL_CSA did not reach stays `xf*`, which is in no `MCARRY_C` or `LOW_SRC_D` class, so its left neighbour
    and the row above cannot match a `full` rule either. A tail or top cell left as `xf*` is in no READ_SRC class, so its rod stays `rodX`, which ZEROS never finalises.
  - **When can MUL_CSA be cut?** Only by a HarfBuzz 15.2 or newer abort, which stops SEAL as well. On 12 to 15.1 Type 8 passes run to the end, and on 11 and older the grid makes no nested calls and so is never cut.
  - **The one new exposure, stated plainly.** As in v3.3, a `row0:c{C}` rule would also fire on a cell whose previous row was not rewritten; that needs a cut inside MUL_CSA, which is the 15.2 case above (no SEAL).
    Rows j >= 1 match exactly one `full` rule, because every glyph at distance 2..N+1 to the right is an `xs*` or a head.
  - **Overflow still ends in `dead`.** MUL_READ's top rod reads a grid cell only when B has more than N digits. MEASURED: every one of 4,000 shapings of a line with a 21 to 24-digit operand shows no result.
  - **Per expression.** No read crosses `=`: a row-0 cell's lookahead stops at `eqX`, which only `MCARRY_0` holds.
  - **No new Type 4 or multi-glyph Type 2 on visible glyphs, no new growth** (PAD is unchanged), 54 top-level lookups, no nested calls.
- **Evidence (MEASURED unless marked):**
  - Builder, `mul-ripple` fonts of 7059523: 4,027,600 lines, 8,055,200 shapings (Regular and Strict, plain and `ss02`): every A, B in 0..999 with `*` and `×` (2,000,000 lines per style), 12,800 random and length-pair lines per style, 1,000 overflow lines per style; 0 wrong decodes, 0 oracle results different from Python's product, 0 visible-signature differences from the v3.3 font of the same style (outline hash, advance and cluster of every glyph with ink or advance); all 4,000 overflow shapings show no result. 3,365 s.
  - Independent checker (not the builder), visible output against the v3.3 tag: 8,451,518 lines, 0 visible differences, 0 wrong products.
  - Forced-abort sweeps: 163,258 cut shapings over 20 sweeps (HarfBuzz 2.6.4, 3.4.0, 11.0.0, 14.2.1, 15.2.0 × Regular / Strict × plain / ss02), 0 WRONG / 0 MISLEADING / 0 FALSE_MARK (MEASURED, mul checker, research/artifacts/v3.4/check/); RT11 re-ran the same sweep with identical counts, 0 WRONG; test_abort_safety 17,365 (Regular) and 17,368 (Strict) aborted shapings, 0 WRONG.
  - Coverage (D44): the claims were rewritten for the ripple rules (`mul_ripple_family`, with the Lemma 1 proof; `csa_family` only for a csa build) and 198 witness pairs reach every reachable ripple mapping (some B have leading zeros, the only way a top-row cell with b = 0 gets a nonzero digit). Regular: PASS (MEASURED): 115,603 lines, 0 wrong, 0 aborted, 0 reachability failures; reachable coverage 19,392 of 19,392 mappings (6,897 proven unreachable, MUL_CSA 3,900 observed and 1,800 unreachable of 5,700), 8,492 s with 3 jobs on the 7059523 fonts (shaping tables identical to 3.400; research/artifacts/v3.4/coverage-Regular-separate.log). Strict: PASS (MEASURED): 115,632 lines, 0 wrong, 0 aborted, 0 reachability failures; reachable coverage 19,392 of 19,392 mappings (6,897 proven unreachable), 8,479 s (research/artifacts/v3.4/coverage-Strict-separate.log).
  - Full suite: ALL GREEN (MEASURED), all 22 steps, real Safari included: 12 steps passed in one parallel run with `--skip-coverage`; its scheduler then ran one step at a time (the memory guard measures free RAM once, at the start, while the two coverage processes were running), so it was stopped and the other 9 steps ran on their own on the same commit (research/artifacts/v3.4/step-*.log); coverage ran as two separate processes, one per style. Red team RT11: SHIP (MEASURED): 228,520 operand lines and 160,000 mixed lines with 0 differences from v3.3 and 0 wrong products; 163,258 forced cuts on HarfBuzz 2.6.4 to 15.2.0 with 0 WRONG; worst 14.2.1 op share 36.62%; CoreText passes in both styles (research/artifacts/rt11/report.md). `+` and `-` proof: PROVEN, width 8 without the overflow shapes, 192 shapes, 0 broken cell partitions, 128 s (Regular md5 a7b4997d72c16f10bf0e5fe6dbd78d61).
- **Risks:**
  - The speed gain is measured on a loaded host and rests on the frequency mix. Orders tuned to a single workload were within 0.7% of the shipped one on every workload, but all-nines operands (about 294 checks per cell) gain least.
  - The unchanged FILL_A (about 10% of a 20 × 20 product at v3.3) and MUL_READ (fixed 80 to 110 µs) now matter more, since they are the next costs.
  - Windows (DirectWrite) was not run; the grid still depends on `IgnoreLigatures` and `IgnoreMarks` on Type 8 and long backtracks, as in D43.
  - The 10 `row0` rules and the 100 `full` rules rely on class disjointness; the builder check (`check_ripple_exclusivity`) is the guard against a future change.
- **Deferred / next:** the Windows DirectWrite check; the next `×` costs are MUL_FILL_A and MUL_READ; a digit-serial register stays a long-term option if the subtable budget is re-planned; optional: deduplication of the thesis chapter 5 and 6 passages.
- **Status:** ADOPTED in v3.4 (tag v3.4, 2026-12-25).

## D24. Parallel execution (user request)
- The red team (3 agents) and the v1 build started at the same time as the last research agents,
  instead of waiting for the final plan. The red team attacks the evidence base (research/ + prototypes);
  the v1 builder builds on ADOPTED decisions and will absorb red-team fixes afterwards.

---

## Red-team round

Format: **objection** (severity) → **defense** → **verdict** (CONCEDED / PARTLY CONCEDED / REFUTED) →
**plan change**.

### RT1: platforms and deployment (research/RT1-platforms-attack.md; evidence in research/artifacts/redteam-platforms/)

**RT1-1. Run boundaries inside operand A give WRONG answers (FATAL).** A bold or italic digit, a Safari colour
span, a link, ZWSP/ZWJ/WJ/SHY, `<wbr>`, or a lang/tnum change splits the run. The font then sees `29+871=` and shows
900. Wrong in all 3 browsers; Safari splits even on colour-only spans (which contradicts D27, VERIFIED by RT1).
- **Defense:** none for the mechanism. GSUB cannot see across shaping runs, so "start of run" and "start of text"
  are indistinguishable. This is inherent to every GSUB design, not a bug in ours. Mitigation is possible:
  require a start marker in the same run, which converts every split into "no result" instead of a wrong one.
- **Verdict:** CONCEDED.
- **Plan change:** the build makes two fonts.
  - GlyphCalc-Regular (loose: `129+871=`).
  - GlyphCalc-Strict (requires a leading `=` or a space in the same run: `=129+871=`; never wrong under splits).
  - **The user chose the loose syntax as the default**, with Strict shipped alongside for safety-critical use.
  - D27 is corrected: colour-only spans are NOT safe in Safari.

**RT1-2. Number notation is misread (MAJOR).** `1 000+1=1`, `1e5+1=6`, `4:30+1=31`, `0x10+1=11`, full-width digits.
- **Defense:** most are run splits (letters and full-width digits are not in the font), so they are RT1-1 again;
  the rest are missing blocker rules.
- **Verdict:** CONCEDED.
- **Plan change:**
  - a space/NBSP/NNBSP preceded by a digit invalidates the operand
  - add printable-ASCII glyphs and full-width digits so they stay in the run and are rejected
  - map U+202F to space.

**RT1-3. The `=` guard is bypassed (MAJOR).** `1+1=<b>3</b>` shows `1+1=23` (run split on the right); `2+2= 5` shows
`2+2=4 5`; worksheets (`7+5= ____`) show their answers.
- **Defense:** the space case is a missing rule. The right-side split is RT1-1 mirrored (Strict does not fix it).
  Worksheets showing answers is the intended behaviour of a calculator font; document it.
- **Verdict:** PARTLY CONCEDED.
- **Plan change:** the guard also covers `=` + spaces + digit; right-side splits are documented.

**RT1-4. Chrome-only wrong results (MAJOR):** default textarea wrapping, SVG per-glyph `x` lists, Cmd+B inside
contenteditable, and print-to-PDF preserving wrong answers.
- **Defense:** these are RT1-1 and the line-wrap issue (D18/D22, already a host rule).
- **Verdict:** CONCEDED as consequences.
- **Plan change:** the demo uses `wrap=off` and nowrap; Strict covers the formatting cases.

**RT1-5. Accessibility (MAJOR):** the result is absent from the accessibility tree, find-in-page, copy, and the
PDF text layer (WCAG 1.3.1 Level A failure).
- **Defense:** none. This is inherent: the answer is drawn, not text.
- **Verdict:** CONCEDED.
- **Plan change:** state it plainly in the README and the ethics section. Not for any context where the number
  must be read by assistive technology or relied on as data.

**RT1-6. Forced-colours mode kills COLR fonts (MAJOR):** Chrome falls back to another font for the digits, so nothing computes.
- **Defense:** none. Verified by RT1 against a non-COLR control.
- **Verdict:** CONCEDED.
- **Plan change:** the default fonts drop COLR. Result digits get a built-in underline bar instead, with an
  optional COLR "LCD" variant. This reverses part of D22.

**RT1-7. Ethics (MAJOR):** the displayed numbers differ from the DOM, a deception primitive (font-based phishing precedent).
- **Defense:** this is a real dual-use concern, and other fonts can already do it (any font can draw any glyph
  for any codepoint). Ours makes it data-dependent.
- **Verdict:** CONCEDED.
- **Plan change:** PLAN.md gets an ethics and dual-use section; the results are always visibly marked as computed.

**RT1-8. Subsetting strips lookups and kills the GSUB (MAJOR for the transport design).**
- **Defense:** this affects the transport design's padding lookup; the fixed-frame fonts survive default
  pyftsubset and pass OTS (RT1's own finding).
- **Verdict:** REFUTED for v1, pending the builder's subsetting test; CONCEDED for feature-whitelist subsetting.
- **Plan change:** the builder tests default subsetting with the canary; the README warns against feature-whitelist subsetting.

**RT1-9. Reach (MAJOR):** Gmail strips @font-face, Google Docs has no custom fonts, Lockdown Mode/Tor block web
fonts, and Word/DirectWrite is untested (and probably ignores `rlig`).
- **Defense:** none needed: these define scope rather than refute it.
- **Verdict:** CONCEDED as scope.
- **Plan change:** the "Where it works" table lists them explicitly.

**RT1-10. Minor:** vertical text, Safari SVG (no GSUB at all), VS16, CJK IME full-width digits.
- **Verdict:** CONCEDED.
- **Plan change:** full-width digits are blockers; the rest is documented.

### RT3: research, novelty, method (research/RT3-research-attack.md)

**RT3-1. "Arbitrary-precision" contradicts our own impossibility argument (FATAL as worded).**
- **Verdict:** CONCEDED.
- **Plan change:** reworded to "width-N adder (N fixed per font; tested up to 32,000 for +)".

**RT3-2. The fixed frame is prior art (FATAL as worded):** glyph-machine pads and reads at constant offsets, and
Geist uses 8,160-glyph backtracks.
- **Defense:** the generic mechanism (constant-offset reads) is prior art. What remains new:
  - deriving alignment for VARIABLE-length typed operands, from position tags (research/06) or from fixed rods plus
    temporary mark-skipping (research/08), applied to carry arithmetic
  - the raster-scan lemma (one forward pass evaluates a 2-D recurrence, D30) and its use for 7-pass multiplication
  - the proven passes-versus-context trade-off (D28).
- **Verdict:** PARTLY CONCEDED.
- **Plan change:** cite glyph-machine and Geist; narrow contribution 2 to these points.

**RT3-3. The formalisation is not new** (Johnson 1972, Kaplan & Kay 1994, Chandlee et al., Skala 2010).
- **Defense:** the transducer view is known. New: an engine-accurate model (output-visible backtrack/lookahead,
  mark skipping, Type 2 growth, sanitizer limits), the passes-versus-context lower bound, and the raster lemma.
- **Verdict:** PARTLY CONCEDED.
- **Plan change:** contribution 1 becomes "new theorems in an engine-accurate model", citing that prior work.

**RT3-4. "Constant passes" buys little; both designs take Θ(N²) time (MAJOR).**
- **Defense:** time asymptotics are conceded. Constant passes are what keep the design inside the hard limits that
  silently kill the font (subtable cap, sanitizer budget, max_ops per nested call, lookup-count ceiling: D21, D23,
  D32) and allow abort-immunity (D32). The transport design hit the GSUB drop at N≈62 (D22); fixed-frame designs
  did not.
- **Verdict:** PARTLY CONCEDED.
- **Plan change:** the plan says "constant passes, Θ(N·W) time" and argues the value as robustness, not speed.

**RT3-5. Pass-count claims contradict each other.**
- **Defense:** resolved by the theory report's trade-off theorem (D28), which states exactly what the red team proposed.
- **Verdict:** REFUTED (already fixed in research/05); the older wording in 00 and 04 is superseded.

**RT3-6. Recursion breaks the theorem.**
- **Defense:** the theorem assumes bounded nesting. HarfBuzz caps it at 64, and exceeding it aborts (D23, D6 update).
- **Verdict:** CONCEDED as a missing hypothesis.
- **Plan change:** the nesting bound is stated explicitly in the model.

**RT3-7. The N×N multiplier compares against a strawman; Atrubin (1965) gives O(N).**
- **Defense:** the theory report already gives a 2N+O(N/C) construction matching Atrubin, and the grid gives 7 passes (D30).
- **Verdict:** REFUTED (superseded by research/05 and 08); cite Atrubin.

**RT3-8. The model describes HarfBuzz and CoreText, not OpenType.**
- **Verdict:** CONCEDED.
- **Plan change:** the thesis is framed as "the de-facto computational model of deployed engines, and where
  the spec is silent"; spec ambiguity is itself a finding.

**RT3-9/10. Test coverage gaps; no verification argument.** 38% of PAD rules never ran at N=50.
- **Defense:** exhaustive small-N checks pass (RT3's own run: 1,243,200 cases at N=3; abacus: 2.46 M at W=3).
- **Verdict:** PARTLY CONCEDED.
- **Plan change:**
  - the v1 tests add exhaustive small cases, a rule-coverage report, an independent outline-based oracle,
    and no-abort assertions
  - a formal argument (local rule correctness plus induction over columns) goes on the thesis roadmap.

**RT3-11. Cross-engine evidence is thin; the fixed-frame design was never in a browser.**
- **Defense:** the abacus fixed-frame font is now in a Chrome screenshot that I checked (D31); v1 adds Chrome,
  Firefox and Safari checks with digit reading. DirectWrite is untested.
- **Verdict:** PARTLY CONCEDED.

**RT3-13/14. Accessibility, deception, "why not JS".**
- **Verdict:** CONCEDED.
- **Plan change:** same as RT1-5 and RT1-7. The research question is reframed as "what deployed text engines can
  compute, and where they diverge"; the calculator is the vehicle.

**RT3-12, 15–18 (minor):** oracle independence (fixed by the independent oracle), lookup tables for N ≤ 3
(acknowledged as the trivial baseline), the "any N" cap (reworded), imprecise automaton claims (fix wording),
and mixed timing harnesses (re-measure with one harness).

### RT2: robustness and GSUB drop (research/RT2-robustness-attack.md; evidence in research/artifacts/redteam-robustness/)

**GSUB-drop margins (the user's explicit question).** RT2 patched six HarfBuzz versions (2.6.4 to 15.2.0) to
report sanitizer usage.
- **Formula (≥ 2.8):** budget = 64 × GSUB bytes, with shared subtables charged per reference.
  **≤ 2.7:** 8 × bytes, one op per check. Ubuntu 22.04, Debian 11 and RHEL 9 reportedly ship 2.7.4.
- **Usage:** fixed-frame add 5–7%; divider ~2%; N×N multiply 25% (N=20) and 33% (N=30). The transport design
  at N=100 uses 86–98%, and is DROPPED on 2.6.4. HarfBuzz 15.2 spends ~35% more than 14.2.1.
- **Biggest lever:** glyph order. The multiplier's margin depends on one wildcard class sitting in few ID
  ranges. Moving 60 glyphs drops the GSUB; a random glyph order is 10.8× over budget. WOFF2, the fontTools
  version, Type 7 wrapping and pyftsubset have no effect.
- **Defense:**
  - v1 uses 2.2% of the subtable cap and 45 complete re-walks of budget (D34; the builder deliberately ordered
    glyph IDs so wildcard classes are contiguous ranges)
  - transport and N×N multiply are not in v1.
- **Verdict:** PARTLY CONCEDED.
- **Plan change:**
  - the build asserts sanitizer usage under 25% on the worst HarfBuzz formula (including ≤ 2.7's 8× budget),
    using RT2's patched builds
  - glyph order is now a design parameter (contiguous wildcard ranges), checked in CI
  - transport is demoted to a historical baseline
  - RT2 is re-attacking the v1 fonts across all six versions (follow-up pending).

**RT2-1. Arabic-script context prints results twice: `129+871=10001000`, `12*34=408408` (FATAL).**
- **Defense:** found independently earlier (D25). The fix is registering under `rlig` only, which the v1 builder
  is applying, with a regression test.
- **Verdict:** CONCEDED for the first v1 build; fix in progress.

**RT2-2. Shaping budget in packed runs (MAJOR):** 2,000 `1/7=` in one run exhausts the 14.2.1 budget and shows
~160 "?" per expression; on 2.6.4 the N=30 multiplier shows `12*34=000…0408`.
- **Defense:** the "?" result is fail-closed and visible, as intended (D31/D33). The 2.6.4 zero-padded output is
  the correct value but badly displayed, from an old version without the leading-zero pass finishing. The
  N×N multiplier is not in v1.
- **Verdict:** PARTLY CONCEDED.
- **Plan change:** per-expression op cost becomes a CI metric; the packed-run limit is documented; the
  follow-up measures v1.

**RT2-3. Freezes:** 1,000 short multiplications block Chrome for 11.8 s (N=20) or 37.8 s (N=30).
- **Defense:** this is the N×N multiplier, which is not in v1. The cost per expression scales with N however
  short the input is, which is inherent to fixed frames (D31, "4× slower for 1-digit operands").
- **Verdict:** CONCEDED for N×N; to be measured for v1.
- **Plan change:** v2 multiplication uses the smallest N that meets the use case; the follow-up measures v1
  (1,000 expressions).

**RT2-4. hb-subset silently breaks long operands (MAJOR).**
- **Defense:** confirmed independently (D34): it is fail-closed (no result, never wrong), and pyftsubset is fine.
- **Verdict:** CONCEDED.
- **Plan change:** README: "subset only with pyftsubset, or not at all".

**RT2-5. Misread input (`1 000+2=`, `1:30+2=`, `1e3+2=`).**
- **Verdict:** CONCEDED (same as RT1-2). Fixed in v1 by the thousands-separator rule and the full ASCII glyph
  set (`:` and `e` now stay in the run and block the match). The fix is to be verified by the follow-up.

**RT2-6. The transport fallback runs near its limit, and HarfBuzz upgrades make it worse.**
- **Verdict:** CONCEDED. Transport is demoted to a historical baseline; it is no longer a fallback for large N
  (multi-board, D33, covers engines that cap reach instead).

**RT2-7. CI gaps:** OTS and CoreText do not stand in for HarfBuzz limits, and outputs differ across versions.
- **Verdict:** CONCEDED.
- **Plan change:** CI runs RT2's six patched HarfBuzz builds (budget % + correctness), not just the current one.

**RT2-8. Cost claims:** "172 ns per glyph per pass" underestimates `1*1=` by 13× (12 ms measured, N×N font).
- **Defense:** the per-pass figure is correct for the passes that run. Fixed-frame inputs are internally
  ~N× longer than they look, because the rods and padding are inserted.
- **Verdict:** CONCEDED as a misleading metric.
- **Plan change:** report cost per expression at each N, not per glyph.

**RT2 follow-up on the SHIPPING v1 fonts (six HarfBuzz versions, 2.6.4 → 15.2):**
- **Sanitizer budget:** 2.2–4.8% used; glyph-order perturbation reaches at most 7.1%, so the margin is ≥ 14×.
  RT2 O2/O3 (GSUB drop, glyph order) do NOT apply to v1. → the user's GSUB-drop question is answered
  for v1: REFUTED with measurements.
- **Correctness:** ~13,100 cases per font per version, 100% correct, 0 aborts.
- **Arabic double result:** gone in every version (rlig only).
- **Packed runs:** no abort up to 20,000 `1+1=` / `9/7=` per run (headroom ≥ 5.4×).
- **Chrome:** 1,000 short expressions take 95 ms (the N×N multiplier took 11.8 s).
- **Residuals (CONCEDED, documented):**
  1. On HarfBuzz ≤ 2.7 (system HarfBuzz on Ubuntu 22.04 / Debian 11 / RHEL 9, an inference), Arabic-script LTR
     runs are reversed. Strict shows `=12+3=` as `42=12+3=` (WRONG on 4,481/10,296 lines); Regular shows no
     result (safe). This is MAJOR for Strict on those native hosts and MINOR overall. Browsers ship their own
     newer HarfBuzz.
  2. `1` + 9 or more NBSPs + `000+2=` computes 2: the thousands-separator guard looks back only 8 spaces (contrived).
  3. `√9+2=11` in Regular: the documented loose policy.
  4. Chrome-only super-linear slowdown for WRAPPING paragraphs of many expressions (10,000 short take ~4 s);
     `white-space: nowrap` brings it to ~30 ms. This is already host rule 2.
  5. Firefox splits at NBSP when a line has no ordinary space, so Regular shows `1 000+1=1` (WRONG) there;
     Strict shows nothing. This is an RT1-1-class run split; documented.

**Canary limits.** RT2 shows the canary catches a whole-GSUB drop but not context-dependent failures (Arabic,
packed runs, subset truncation, misread input).
- **Verdict:** CONCEDED.
- **Plan change:** the canary is one layer. CI also runs:
  - the Arabic-context tests
  - the packed-run tests
  - the subsetting tests
  - the RT1 misread suite
  - all six HarfBuzz versions.

## D66. v4-merge80: two more subtable merges, 80 subtables freed (v4 work in progress)
- **Source:** branch `v4-merge80` from `ba4c645` (v3.4); `research/v4-merge80.md`; the budget survey ranks 1 and 2.
- **Decision:** merge the single-subtable nested Type 1 / 2 helpers with disjoint domains (56) and the Type 8 subtables that differ in one
  context position (24, KDIV_QREAD and TAG) in `gsub_compact.py`, on by default (`--compact-gsub all`; `--compact-gsub v3` rebuilds v3.4's layout).
- **Result (MEASURED):** Regular 2,001 -> 1,921, Strict 2,002 -> 1,922 subtables, 165 -> 109 lookups, room under 2,048 from 47 / 46 to 127 / 126.
  Same glyph and advance streams as v3.4 on 480,000 shapings (0 differences); invariants, HarfBuzz (both styles), Regular abort safety
  (WRONG 0), sanitizer budget (8 walks, 12.5%) and the six-version matrix all pass. `test_coverage` was not run; its model gives identical top-level mappings.
- **Status:** v4 work in progress, not merged, not released. The KDIV_QREAD part goes away when v4 removes the division grid.
## D67. v4 C1: a running-total register for `×` (v4 work in progress)
- **Source:** branch `v4-mul` from `v4-merge80` (19596c7); `research/v4-mul-register.md`; the C1 gate prototype (every gate GO; session
  notes, not in the repo). Built on D43 (the grid it replaces), D44 (reachable coverage), D51 (fail-closed) and D65 (the carry lemma).
  Division is replaced separately (D68, branch `v4-div`); D67 does not touch division code.
- **Before (v3.4 / v4-merge80):** `×` builds a grid of \|B\| rows of N+1 = 21 cells after `=` (MUL_FILL_A0, MUL_FILL_A, MUL_CSA,
  MUL_READ; 4 top-level lookups, 162 subtables with their helpers by difference). A 20 × 20 product took 1,460 µs and its buffer held 503 glyphs.
- **Decision:** keep one row of 2N+1 = 41 cells and add a·b_p·10^p into it place by place. MUL_LOAD_A loads A; per place,
  MUL_SHIFT_p moves A one cell up and retires the bottom cell, MUL_XB_p uses up b_{p-1} and hands b_p to the window, MUL_ACC_p adds
  s = r + a·x + carry in one Type 8 pass (one subtable per carry-in); MUL_REG_READ turns the finished row into the result rods and marks
  the `=` done only when every cell is final, so an unfinished register never seals (D33). ZEROS, SEAL and REVEAL are v3.4's with three
  hooks (`eqXV`, the dead rule for a B of more than N digits, no `ovfX`). Code: `glyphcalc/src/mul_register.py`.
  - The first build tagged B's digits with their place (MUL_TAG_B, 20 Type 8 subtables): 2,053 / 2,054 subtables, over the 2,048 that
    keeps 8 sanitizer walks. The shipped design opens B's digits in one Type 1 subtable (MUL_B_OPEN) and lets MUL_XB_p use up b_{p-1}
    itself (MULR_TAKE_B, merged into XB's subtable), so the open digit next to `eqX` is always b_p.
  - **Build checks:** `--mul-grid {register,ripple,csa}`, default `register`; every MUL_SHIFT_p / MUL_XB_p subtable must be Type 6 Format 2
    (a silent Format 3 fallback fails the build); the x lane must stay at most 310 subtables (`MULR_SUBTABLE_BUDGET`).
  - **Ripple stays buildable under the shipped name** (`constants.MUL_GRID_SHIPPED_NAME`): `--mul-grid ripple` with
    `SOURCE_DATE_EPOCH=1798000000` rebuilds the v4-merge80 Regular and Strict TTF and FEA byte for byte (MEASURED with `cmp`). `csa` still
    needs `--variant-name`.
- **Why s <= 99 (PROVED, D65's lemma):** carry-in c <= x by induction along the window, so s <= 10x + 9. At place 0 every r is 0, so
  c <= x - 1 and ACC_0 has 9 subtables. The window's top cell starts with a = 0 and r = 0, so no carry leaves the window.
- **Result (MEASURED):**
  - Same visible output as v3.4 on every line checked: check4 mul-equal 4,164,991 and regression 151,350 lines (Regular and Strict,
    plain, ss01, ss02), 0 differ, 0 wrong. test_harfbuzz Regular 471,988 / 471,988, Strict 472,033 / 472,033; test_invariants 384 / 384.
  - Fail-closed: test_abort_safety WRONG 0 (Regular 16,825 aborted shapings, Strict 16,785; MISLEADING 0, FALSE_MARK 0); cut4 on
    HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0 and 15.2.0: 400,849 cuts, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK, no pending block before 15.2.
  - Size: x lane 274 subtables; Regular 1,921 -> 2,033, Strict 1,922 -> 2,034 (8 sanitizer walks, 12.5%; room 15 / 14); 3,970 -> 6,542
    glyphs; WOFF2 59,984 -> 63,400 B (Regular); GSUB -4,280 B. hb-versions matrix 12 / 12, worst sanitizer budget 10.73% (2.6.4).
  - Speed (uharfbuzz 15.0, median of 301 interleaved runs, host load about 10): 4×4 231 -> 78 µs, 9×9 500 -> 132, 20×20 1,460 -> 325
    (4.5 times faster), 1×20 422 -> 131, 20×1 231 -> 99, `123456789×987654321=` 513 -> 139, `125125*12512521=` 331 -> 102.
  - Op share of `×` (worst line): 2.6.4 38.02% (v3.4 17.03%; the gate was 50%: nested calls count there), 14.2.1 6.90% (v3.4 36.62%).
  - **Cost on other lines, before the layout:** `+` and `−` 1 to 2 µs slower (about 1%); grid division 4% to 12% slower (`3/2`
    568 -> 637 µs). Cause (MEASURED): HarfBuzz skips a lookup only when its glyph digest misses the buffer's, and the register's
    glyphs shared shift-6 residues ((ID >> 6) & 63) with the front-end glyphs, so 19 register lookups walked every `+` line and 61
    walked `1000/37=`.
  - **With the shared glyph-ID layout** (`glyph_blocks.py`, branch `v4-layout`, research/v4-glyph-blocks.md; merged here):
    - The ×-only glyphs are M, MUL_ACC's 2,000 product cells the sub-category M/P, the division glyphs D, and (v4-layout
      7369ebd) the front end's states F/S, apart from the text glyphs in F. 7,432 IDs (890 fillers), WOFF2 64,772 B (+1,372 B
      over the natural order). Before F/S: 6,736 IDs and +692 B, but prose was 4 times slower (`a`×400 25 -> 103 µs).
    - MEASURED: no register lookup walks any of 20 non-`×` lines, and prose walks exactly v3.4's lookups. time_ops against
      the v3.4 release fonts: calculator lines −7% to +3% (`1000/37=` 438 -> 444 µs, `129+871=` 67 -> 68), `7*5=` −61%,
      fox ×10 +0%, `a`×400 +4% to +5% (+1 µs), `hello world` +7% to +10% (+0.15 µs). The prose overhead is the skip check
      of 58 more top-level lookups (v4-merge80 plus 58 skipped dummy lookups: +6.6% and +3.9%), so the gate is the exact
      walk set plus at most about 3 µs per line (research/v4-glyph-blocks.md §2).
    - Same output: check4 mul-equal and regression 0 differ, and 48,009 shapings per style identical to `--glyph-layout natural`.
    - Without M/P, MUL_ACC's per-glyph digest checks made `7*5=` 88 µs against 46 (MEASURED).
    - Re-run on the layout build (MEASURED): test_invariants 384 / 384 (8 sanitizer walks), test_harfbuzz 471,988 / 472,033
      all pass, abort safety WRONG 0, cut4 399,693 cuts with 0 WRONG / MISLEADING / FALSE_MARK, hb-versions 12 / 12 (worst
      10.71%), CoreText 3,580 / 3,580 in both styles; `--mul-grid ripple` is still v4-merge80 byte for byte.
  - GDEF: no existing glyph changes class and no mark filtering set changes; new ligatures `mBd0..9`, new mark `mZ`
    (`research/v4-mul-register.md` §4.1). test_coretext: Regular and Strict 3,580 / 3,580, streams identical to HarfBuzz.
  - test_coverage PASS in both styles: 374,306 / 374,306 reachable mappings observed, 293,005 proven unreachable of 667,311
    defined, 0 reachability failures (Regular 133,992 lines, Strict 134,021, 0 wrong). The register's own model
    (`tests/coverage_mul_register.py`) accounts for 647,374 of those mappings: 359,466 reachable, 287,908 claimed.
- **Status:** v4 work in progress, not merged, not released.

## D68. v4 serial long division: divisors of 2..20 digits on one register (v4 work in progress)
- **Source:** branch `v4-div` from `v4-merge80` `19596c7`; `research/v4-div-serial.md`; the user's choices J1..J7 (listed in `research/v4-div-serial.md`);
  the step A gate on the prototype (GO). Multiplication's rebuild is D67.
- **Decision:** replace the K grid for typed divisors of 2..20 digits with one long-division register of |B| + 1 cells, 28 places
  (20 integer, 8 fraction), trials 5B, 2B, 2B, B per place (`glyphcalc/src/div_serial.py`); keep D55's one-digit path. 2..3-digit divisors
  keep v3.4's display (EQ / DECIDE / STATUS on snapshots of the last nine remainders); 4..20 digits show the exact decimal when it ends
  within 8 digits, else 8 truncated digits and the cut marker, without bars; a remainder of 0 shows the integer; B = 0 shows E; a 21st
  divisor digit shows nothing. A completion token right after `=`, advanced by each of the 280 passes and removed only by the last,
  blocks SEAL until the walk is complete (fail-closed). The "|A| + 8 places only" idea was measured and dropped (slower: 435 against
  421 us). `build_font.py --div-path {serial,grid}`, default serial; grid rebuilds v4-merge80 byte for byte.
- **Layout rule:** the machine glyphs sit only in HarfBuzz digest residues (64-ID block mod 64) that no other glyph uses, so lines
  without a long division skip every serial pass (before: `12+34=` 56 -> 182 us; after 56.7 us; MEASURED). First done in the lane
  (`ksgap` fillers), now through the shared v4 layout (`glyph_blocks.py`): register cells `D/C`, other machine glyphs `D/S`. 0 serial
  passes walk non-division lines or `17/5=`; `D/C` makes `1000/37=` 334 -> 309 us; WOFF2 62,644 B (v3.4 60,192) (MEASURED).
- **Sanitizer rule:** a large subtable that many passes share is still checked once per pass by HarfBuzz's sanitizer. The 28 Type 8
  slides fitted only 5 full walks (8 required; MEASURED), so the slide is a forward chain lookup calling nested lookups, which the
  sanitizer checks once per walk: 9 walks fit (MEASURED).
- **Result (MEASURED, branch head on v4-layout 53fb99c):** Regular 1,273, Strict 1,274 subtables (cap 1,880 / 1,881); 6,968 glyphs;
  WOFF2 62,588 B (v3.4 60,192); `1000/37=` 295..309 us (v3.4 442..451 in the same runs); equal output to v3.4 on 2,123,200
  short-divisor lines per style, 52,066 / 52,066 long-divisor lines equal to the oracle; sanitizer 9 walks; test_invariants 444 / 444;
  test_glyph_blocks 20 / 20. Coverage: the 16 CONFIRM gaps of the first Regular run have witness lines (all 16 observed, both styles).
  Verification, GDEF changes and sizes in `research/v4-div-serial.md`.
- **On the combined release candidate (TODO):** test_coverage both styles, cut4, abort safety, hb-versions, CoreText growth,
  test_harfbuzz exhaustive, and the speed of non-division lines (the F/S tuning: `7*5=` +8.9 us, a 20-digit `-` +5.7 us over v3.4 on
  this branch, mostly v3.4's x-grid glyph `rodX`, which the register build does not make).
- **Status:** v4 work in progress, not merged, not released.
