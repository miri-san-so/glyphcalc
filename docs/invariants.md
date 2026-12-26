# Invariants and platform limits

These are the rules every GlyphCalc build must keep, and the residual limits that are documented rather than fixed. They come from the project's hand-off notes, where they were kept during development; each row names the decision-log entries (`research/DECISION-LOG.md`, `D` numbers) and red-team rounds (`RT` numbers) that set it.

Figures in a row are as of the decision that set it. For the current figures (v4.0) see `docs/releases/v4.0.md`; for example, CoreText growth for `1+1=` is now 18.4× (Regular) and 15.5× (Strict), and the sanitizer margin is 7 extra full walks. `tests/test_invariants.py` checks the structural rules on every built font.

## Invariants: do not break these (each one cost a red-team round)

| Rule | Why | Log |
|---|---|---|
| Register every COMPUTING lookup under `rlig` ONLY. The display features (`ss01`: BEADS; `ss02`: REMFORM_JOIN and REMFORM_SPLIT, which run before SEAL and only on hidden glyphs (D55, D55a); `smcp`/`pcap`: CAPS_LOWER; `c2sc`/`c2pc`: CAPS_UPPER) hold only their own display lookups, from the `constants.DISPLAY_FEATURES` allow-list, disjoint from `rlig`. Never add another display feature without extending the allow-list and the tests | calt/rclt + Arabic shaper = result printed twice (`10001000`). A display feature must not change a result, and small caps must not split a run (`0x10+1=` showed 11) | D25 (refined by D39, D49), RT2-1, RT4 C-2 |
| GLUE is the first lookup | Chrome only re-shapes the tail of edited text; without GLUE, live typing breaks | D26 |
| No `morx` table, ever | It disables GSUB in CoreText and HarfBuzz | D16 |
| No COLR in Regular/Strict | Forced-colours mode in Chrome drops COLR fonts; results are underlined instead | D27 |
| Every font is abort-exact or fail-closed, never unsafe | HarfBuzz aborts silently mid-pipeline; SEAL (last forward pass) + REVEAL (Type 8) guarantee a blank, not a wrong number | D32, D33 |
| Internal glyphs have zero advance, horizontally and vertically, **except the explicit allow-list of 30 pending-block glyphs** (`hs0`..`hs9`, `hsMinus`, `hsRem`, `hsErr`, `hsPoint`, `hsBar1`..`hsBar8`, `hsDivPt1`..`hsDivPt8`; asserted in `test_invariants`). Vertical advance is 1 em if and only if the horizontal advance is above 0 (vhea/vmtx). Pending glyphs export with U+0020 names | Zero advance is what makes an abort show nothing. The pending blocks are the only visible internal glyphs, and only when HarfBuzz 15.2 or newer stops part-way | D33, D49, D51, D53 |
| **The abort test must run per engine version, including HarfBuzz 15.2 or newer** (`tests/test_abort_engines.py`: aborts at every op in SEAL and REVEAL, sampled elsewhere; the pre-D50 control must show WRONG on 15.2). `test_abort_safety` alone (uharfbuzz 15.0) cannot see 15.2 semantics | HarfBuzz 15.2 stops every lookup after an abort, Type 8 included, so a cut REVEAL showed `129+871=000`. Correctness in one engine version says nothing about abort semantics in another | D48, D51 |
| Every intermediate state of a result must look non-numeric: sealed-but-unrevealed digits draw as a block (▮), a finished shaping never contains one | An atomic reveal is impossible on 15.2 (every visibility change is its own substitution) | D51 |
| Letters and digits must differ by at least one full stroke, 126 px (`tests/glyph_distinctness.py`, in the outline-decoder step). Characters the font does not compute with but that look like a digit or operator keep their own glyph (a blocker), placed in the raw-text block so wildcard ID ranges stay contiguous | `O`, `l`, `S` read as `0`, `1`, `5`; `2·3+4=` and `𝟏29+871=` computed a believable wrong sum | D50 (RT4 A4, A5, A9) |
| GDEF ligature class holds the chain operands already read (`dH*`, `ptH`, `padH`), the blank `bq` and the `×` row heads (`bx*`), and nothing else; the GDEF mark class holds only the `×` grid's blank upper cells and carry-save body cells | each FETCH pass's fixed distance (R + t + 2) needs the first; SEAL's walk over only the result digits needs `bq`; the grid's fixed read distances need the heads and marks | D36, D38, D43, D53 |
| **No ligature, and no multi-glyph Type 4, may touch visible glyphs.** A display feature that rewrites the result must run on hidden glyphs, before SEAL | From HarfBuzz 12, a Type 4 ligature cut by the op budget leaves its ligature glyph plus the leftover components (the ligature is written in place, the removal of the other components is lost): the first `ss02` design showed `…14285714285714285714r11̅4̅2̅8̅5̅7̅` (72 WRONG on 15.2.0). `test_abort_engines` sweeps plain and `ss02` | D55a |
| Nested lookup calls per expression grow with its digits, not with W | HarfBuzz 2.6.4 allows `64 × length` calls and then refuses further ones silently | D38 |
| Strict registers every RTL script tag with an empty language system | HarfBuzz 2.7 and older reverse RTL-script runs, so a backwards-typed expression would compute a false line | D41 |
| Few passes; sanitizer use < 25% on the worst formula (including HarfBuzz ≤ 2.7's 8× budget; v2 uses 8.12% on 2.6.4, `hb-versions.json`) | Otherwise the WHOLE GSUB is silently dropped | D21, D23, RT2 |
| Glyph order keeps wildcard classes in contiguous ID ranges (per-class bounds asserted by `tests/test_invariants.py`; WILD_READ ≤ 3, each chain wildcard WILD_t 2) | Glyph order alone can push a font over the sanitizer budget | RT2, D45, D53 |
| CoreText growth stays under 128× the input length (target ≤ 64×; now 48.25× for `1+1=` in Regular, 38.8× in Strict) | Past that, CoreText skips all later lookups | D29, D53 |
| The rod frame stays R = W + F + 1 = 169 (W = 160 integer digits, F = 8 fraction digits, M = 4 operands); a wider frame costs every short sum and the HarfBuzz 2.x packed-line cap (43 units) | The cost of a frame is paid on every sum | D52, D53 |
| Keep the CLOSURE lookup | Without it, hb-subset drops deep glyphs | D34 |
| Tests assert no aborts; the abort test classifies per expression (PARTIAL is allowed, WRONG is not) | An earlier "50×50 multiply works" claim was a masked abort | D32, D37 |

**Host rules for any page using the font (README "Host rules"):**
- one font file, never sliced by `unicode-range`; `font-synthesis: none` (D49 C-4)
- no spaces inside an expression
- `white-space: nowrap` (or `pre`) and `word-break: keep-all`, or an NBSP after `=` (D49 C-6)
- one text node per expression, no size, weight or font change inside it
- `unicode-bidi: isolate`
- `font-display: block`, regular weight
- no feature-whitelist subsetting
- Chrome canvas: `ctx.textRendering = "optimizeLegibility"` or `"geometricPrecision"` (D49 C-5)
- keep lines that hold expressions under 10,000 characters (D51: Firefox 32,760-character pieces, dense lines about 0.1 ms per character, CoreText 10,240 units)
- tagged PDFs and ActualText-aware readers (D49 C-1); the result is never in the text layer
- Strict for untrusted text and for hosts that split runs (Firefox NBSP and ZWSP, WebKit elements, SHY and ZWSP)
- `ss01` is display only; the abort test's burner groups use `cv01`–`cv23`

## Residuals and platform limits (documented, not fixed)

| residual | status | log |
|---|---|---|
| NBSP guard looked back 8 spaces | **closed**: any run length | D40 |
| Strict on HarfBuzz ≤ 2.7 with Arabic LTR: wrong order | **closed for Strict** (never computes in RTL scripts). Regular on ≤ 2.7: a backwards-typed expression in an RTL-script run computes a false line (10 of 10 test lines on 2.6.4); documented platform limit, browsers unaffected | D41 |
| `3-5=-2` shows `3-5=-2-2` (a written answer with a sign or a point after `=`) | **fixed** | D42, generalised in D50 A3 |
| HarfBuzz 2.x output cap (32 × input length, floor 8,192) | a packed `1+1= ` grows 48.25×, so on 2.x a line of **43 or more** packed one-digit sums shows no result at all (2 of 172 packed lines per font on 2.6.4). Never wrong. Accepted; v3 tiered rods are the fix. Whether a long line computes on 2.x also depends on the buffer's earlier use | D38, D52, RT4 F5 |
| Run splits (Firefox NBSP, ZWSP and 32,760-character pieces; WebKit elements, SHY, ZWSP) | Regular can compute the part after a split (`1`, SHY, `29+871=` shows 900 in WebKit). Strict shows no result. Host rule: Strict for untrusted text; keep lines under 10,000 characters | RT1-1, D50, D51 |
| Pending blocks (▮) on HarfBuzz 15.2 and newer | by design, when an abort lands inside SEAL or REVEAL; never a wrong digit | D51 |
| Slow layout on long lines (about 0.1 ms per character; 10 s for 100,000 characters in Chrome; 2.3 s per keystroke in Firefox) and CoreText running no GSUB over 10,240 UTF-16 units | host rule (under 10,000 characters); no cheap font-side cap exists, because GSUB has no counter. Real remedies: tiered rods, a cheaper MUL_CSA | D51 (RT4 F4, F6) |
| WebKit draws this font sideways in upright vertical text | cosmetic; Chrome and Firefox fixed | D49 |
| Chrome canvas shapes word by word unless `textRendering` is set | host rule; unsupported otherwise | D49 C-5 |
| Pdfminer and pypdf ignore ActualText and show NULs for Chrome PDFs | no font can fix this; the result is never in the text layer | D49 C-1 |
| Cosmetic and low-severity RT4 items: `ss01` after an abort draws digits (F7); a trailing unfinished expression blanks the line's earlier results (F8); op-counter overflow at 524,288 and 2,097,152 characters (F9); caret placement in WebKit (C-8); `2+2=/=5` reads as 4 ≠ 5; Arabic-Indic digits in separate bidi runs | documented, never wrong | D48, D50, D51 |
| DirectWrite, Android | untested | — |
| Short sums about 7 times slower than v1 (`12+30=` 35 µs, now 238 µs); a 160 + 160 digit sum 9 ms | accepted price of the 169-rod frame and the four FETCH passes | D36, D53 |
| Coverage: 13,611 of 16,696 mappings observed, 3,085 proven unreachable, reachable coverage 100% | **closed** by the reachability analysis; the result depends on the default corpus size | D44, D53 |
| Product cost O(q·N²) on modern HarfBuzz (20 × 20 digits 4.4 ms median, 3.8 ms in Chrome layout) | v3.4 builds the cheaper MUL_CSA (row ripple, four lookups): 20 × 20 3,804 → 1,210 µs (−68%, 3.1 times faster); the figure at left is v3.2's; v4.0 (draft): the register takes 20 × 20 to about 325 µs (MEASURED, D67) | D43, D65 |
| Multiplication grid and chain passes on DirectWrite | untested (they need `IgnoreLigatures`, and `IgnoreMarks` for the grid, on Type 8, with backtracks of 42 and up to 175 glyphs) | D43, D53 |
| D53 gives 24 top-level lookups; `build/*.stats.json` gives 26 | the stats file counts the three display lookups; fix the D53 text when the re-run is recorded | D53 |
| The abort sweep at every single op over all lookups on 14.2.1 and 15.2.0 was started and not finished | `run_all` covers every op only in SEAL and REVEAL, and 24 samples elsewhere | D51 |
