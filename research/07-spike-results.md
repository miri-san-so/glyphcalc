# 07 — Feasibility spike: baseline adder/subtractor, built and measured

Status: **working end-to-end** in HarfBuzz 14.2.1 (hb-shape), HarfBuzz 15.0.0 (uharfbuzz),
headless Chrome and headless Firefox, for addition and subtraction with design B
(`<A><op><B>=` renders the result after `=`, and the expression stays visible). All test
suites pass for N = 2, 10, 20, 50, 100, 200 and 400.

## 1. What was built

All code is in `prototype/`:

| File | Purpose |
|---|---|
| `constants.py` | All shared strings: glyph names, prefixes, lookup names, paths, limits |
| `glyph_outlines.py` | Self-drawn 7-segment outlines (UPM 1000, advance 600): 0-9 + - = . , space .notdef, ghost-8 |
| `glyph_names.py` | Naming scheme and inventory for every state glyph (display text + component) |
| `fea_generator.py` | Generates the whole GSUB program as `.fea` text (documented pipeline in its module docstring) |
| `build_font.py` | CLI: `--max-digits N` (default 20), `--no-colr`, `--woff2`, `--padding-glyphs`, `--output-dir` |
| `test_font.py` | Shapes with uharfbuzz plus an hb-shape CLI cross-check, maps glyphs to displayed text, compares with a Python oracle |
| `demo/test.html`, `demo/large.html`, `demo/wrap.html` | Browser pages (N=20 visual check; N=400 with a JS width check; line-wrapping behaviour) |

Build outputs: `prototype/build/GlyphCalc-N{N}.ttf/.woff2`, `.display.json` (glyph name -> displayed
text), `.stats.json`, `test-report-N{N}.json`, and `glyphcalc.fea` (the last build is N=20, 20,124 lines).

Glyphs: every internal state glyph is a TrueType composite of the raw glyph it displays. The
zero-width `blank` is empty. Final result digits `res.0`-`res.9` are COLRv0: a ghost "8" at 18%
grey, then the lit digit in currentColor (palette index 0xFFFF). Glyph names are kept (post format 2).
Lookups are registered under both `calt` and `rlig` for DFLT/dflt and latn/dflt. HarfBuzz
deduplicates the same lookup index across features within a stage, so each lookup runs once.

### Pipeline as implemented (feature order)

1. **TAG** (GSUB 8, right to left). In order of precedence:
   - `=` followed by any digit-like glyph is a guard and is kept (identity rsub).
   - `=` preceded by a digit becomes `tag.eqc`.
   - Digits left of it become `tag.b.d`, and the operator left of B becomes `tag.op.*`.
   - Digits left of the operator become `tag.a.d` if their original predecessor is a digit.
   - If the predecessor is in BAD = `+ - = . ,`, the digit stays raw. Otherwise it becomes `tag.as.d`, the start of a valid A.
2. **CONFIRM** (GSUB 6, left to right). A tag is confirmed only if the previous glyph, already rewritten in this pass, is confirmed. Otherwise it reverts to the raw glyph. B digits record the operator (`bu.d.p` / `bu.d.m`), and so does `=` (`eq.plus` / `eq.minus`).
3. **PASS_j + CLEAN_j**, j = 1..N (GSUB 6 with nested 1 and 2, then GSUB 1). Each pass handles one column:
   - The rightmost unconsumed A digit x becomes carrier `adc.x.x`. The carrier value t is then copied through consumed A digits (`adc.y.t`), the operator (`opc.op.t`) and unconsumed B digits (`buc.y.f.t`).
   - The rightmost unconsumed B digit turns it into a column sum s = t + v, carried as `bdc.y.f.s`, s ∈ 0..18. Here v = y for addition and 9−y for subtraction.
   - s is copied through consumed B digits.
   - `=` reads the carry from the digit right after it (lookahead) and **inserts** the new result digit `r.d.c` right after itself (nested GSUB 2).
   - An exhausted operand contributes 0, or 9 for B in a subtraction. A missing carrier means 0.
   - CLEAN_j strips the carriers. Every pass and every clean is a distinct lookup.
4. **PASS_{N+1}**: final column, where only `=` inserts (carry out of the top column).
5. **OVERFLOW_RTL / OVERFLOW_LTR** (GSUB 8, then GSUB 6). If any unconsumed A or B digit is left after N columns, the operand was longer than N. The whole expression reverts to raw glyphs and the inserted digits become `blank`.
6. **SIGN** (GSUB 6) and **COMPLEMENT** (GSUB 8). For `-`, a top carry of 0 means a negative result. The digits are marked `rn.d` and then ten's-complemented right to left: trailing zeros stay `rz`, the first non-zero digit becomes 10−d, and every digit after it becomes 9−d.
7. **LEADING** (GSUB 6). A zero directly after `=` or a blank, and followed by another result digit, becomes `blank`. The last leading zero before a non-zero complemented digit becomes the minus sign instead. The top column is always 0 for a negative result, so the minus sign always has a slot.
8. **FINAL** (GSUB 1): maps internal glyphs to raw glyphs or `res.*` glyphs.

## 2. Deviations from the baseline (00-baseline-design.md)

| Baseline | Implemented | Why |
|---|---|---|
| TAG gives every operand digit a position tag p = 1..N for the length limit (≈20N glyphs) | No position tags. Overflow is detected *after* the transport: an unconsumed digit left after N passes reverts the expression (2 extra lookups) | **Glyph count does not depend on N** (869 glyphs for every N, versus ≈1,700 estimated for N=20 and ≈2,500 for N=100) |
| SLOTS: insert K = N+1 hidden slots after `=` up front and fill the rightmost unfilled slot | No pre-inserted slots. Each pass inserts its digit right after `=`, so the most significant digit lands on the left. The carry is read from the previous digit through a one-glyph lookahead from `=` | The carrier never has to cross unfilled slots, so there are fewer carrier states and simpler rules |
| Subtraction with s ∈ −9..18 and carry c ∈ {−1,0,1} | Nine's complement at CONFIRM time; carry-in 1 for `-`; an exhausted B contributes 9; the sign comes from the top carry; then a ten's-complement pass | Only one adder path (s ∈ 0..18, c ∈ {0,1}), 20 result states instead of 30 |
| CONFIRM: "A valid if predecessor is AU/space/nothing" | A is valid unless its original predecessor is a digit or one of `+ - = . ,`. So letters, `(`, .notdef, space and start of text are all valid | Gives the expected "surrounded by text" behaviour, e.g. `total 64+36=` |
| Per-rule chain subtables | Each pass is packed into **one GSUB 6 format 2 subtable**. This needs disjoint classes at each context position: OPC_t and BUC_t became separate rules, and `=` rules are split per operator | Required for N > 61 (see §5) and gives 1.5-3.5x faster shaping |
| — | Unreferenced "sanitizer padding" GSUB 2 lookup, added automatically for N > 100 | Required for N ≳ 160 (see §5) |

Assumptions from the baseline that the tests confirmed:
- A GSUB 8 lookahead sees glyphs already substituted in the same pass. TAG and COMPLEMENT rely on this.
- A GSUB 6 backtrack sees glyphs already output in the same pass. CONFIRM, every PASS, SIGN, LEADING and OVERFLOW_LTR rely on this.
- Every carrier hop works in a single pass over any distance.
- Distinct lookup indices whose bytes are identical (fontTools stores PASS_001..PASS_N once) are applied N times. They are not deduplicated by HarfBuzz.

## 3. Test results

Oracle: regex `(?<![0-9+\-−=.,])([0-9]+)([+\-−])([0-9]+)=(?![0-9])`, with operands of at most N digits, evaluated with Python integers.
Rendering: glyph names → display map, and .notdef → the source character of its cluster. U+2212 shares the hyphen glyph.

| Suite (per N) | N=2 | N=10 | N=20 | N=50 | N=100 | N=200 | N=400 |
|---|---|---|---|---|---|---|---|
| random A+B: lengths 1..N, leading zeros, all-0/all-9 operands | 500/500 | 3000/3000 | 3000/3000 | 3000/3000 | 3000/3000 | 300/300 | 300/300 |
| random A−B, including negative results | 500/500 | 3000/3000 | 3000/3000 | 3000/3000 | 3000/3000 | 300/300 | 300/300 |
| invalid/edge (21 cases)¹ | 21/21 | 21/21 | 21/21 | 21/21 | 21/21 | 21/21 | 21/21 |
| lines with 2-4 expressions plus filler words | 200/200 | 500/500 | 500/500 | 500/500 | 500/500 | 60/60 | 60/60 |
| expression surrounded by text | 200/200 | 200/200 | 200/200 | 200/200 | 200/200 | 200/200 | 200/200 |
| **exhaustive**: every operand string of length 1..2 (both ops) | 24200/24200 | | | | | | |
| hb-shape 14.2.1 CLI cross-check (sample) | 186/186 | 181/181 | 181/181 | 181/181 | 181/181 | 30/30 | 30/30 |
| **Total** | **25807/25807** | **6902/6902** | **6902/6902** | **6902/6902** | **6902/6902** | **911/911** | **911/911** |

¹ The 21 cases:
- `1+2=3`, `-5+3=`, `1.5+2=`, `1+2+3=`, `1,5+2=`, `+5=`, `5+=`, `=`, `12=`, `1+2==` (computes to `1+2=3=`)
- `1-2=34`, `3=4+5=`, `1+2=0`, `−5+3=`
- operands of N+1 and N+5 digits on either side
- `9…9+9…9=`, `0…0-9…9=` and `10…0-1=` at the full length N

Stress test (one line, many max-length `9…9+9…9=` expressions, all correct):
- N=20 with 1,000 expressions (43k characters): 383 ms
- N=100 with 50 expressions: 502 ms
- N=400 with 4 expressions: 539 ms

HarfBuzz's shaping limits (max_ops/max_len) were never hit.

## 4. Metrics

Machine: this Mac. Times use uharfbuzz/HarfBuzz 15.0.0, best of 3 runs. "max-len" means both operands have N digits.

| N | glyphs | lookups total / in feature | subtables | rules in feature lookups | GSUB bytes | TTF bytes | WOFF2 bytes | padding (glyph ids) | build s (feaLib s) | µs per expr (max-len) | µs per expr (random lengths) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 869 | 115 / 13 | 144 | 1,925 | 12,210 | 43,320 | — | 0 | 0.14 (0.10) | 6 | 6 |
| 10 | 869 | 131 / 29 | 160 | 9,213 | 12,274 | 43,392 | 6,204 | 0 | 0.55 (0.39) | 53 | 40 |
| 20 | 869 | 151 / 49 | 180 | 18,323 | 12,354 | 43,472 | 6,104 | 0 | 1.03 (0.82) | 164 | 115 |
| 50 | 869 | 211 / 109 | 240 | 45,653 | 12,594 | 43,712 | 6,368 | 0 | 2.77 (2.28) | 945 | 619 |
| 100 | 869 | 311 / 209 | 340 | 91,203 | 12,994 | 44,116 | 6,216 | 0 | 5.21 (4.42) | 3,415 | 2,088 |
| 200 | 869 | 512 / 409 | 541 | 182,303 | 33,900 | 65,020 | 6,544 | 10,000 | 19.0 (15.0) | 14,742 | 8,927 |
| 400 | 869 | 912 / 809 | 941 | 364,503 | 75,668 | 106,788 | 6,692 | 30,000 | 39.7 (32.9) | 53,949 | 34,046 |

How these numbers scale:
- **Rules per pass:** 211 chain rules in each transport pass plus 700 single substitutions in its CLEAN lookup. 2N + 9 feature lookups.
- **File size:** almost constant in N. fontTools stores byte-identical lookups and subtables once, so each extra pass costs about 4 bytes (one LookupList offset plus one FeatureList index).
- **Shaping time:** grows as Θ(N²) per expression, because there are N passes and each one touches about 2N glyphs.
- **Earlier format-3 layout (one subtable per rule, 3,220 subtables at N=20):** shaping was 323 µs at N=20 and 3,282 µs at N=50. Packing into format 2 sped this up 2x to 3.5x.

## 5. Bugs and limits found

1. **HarfBuzz drops the whole GSUB once N is large, with no error.** This is a sanitizer op budget, which grows with the table's byte size.
   - HarfBuzz caps sanitizer work at a budget proportional to the GSUB blob size, and it walks every offset reference, shared or not.
   - fontTools makes the N passes share bytes, so the table stays about 12-13 KB while the work grows linearly with N.
   - Thresholds measured, using hb-shape on `1+2=`:
     - one format-3 subtable per rule: works at N=61, **fails at N=62** (9,688 subtable references, 12 KB GSUB);
     - one format-2 subtable per pass: works at N=160, **fails at N=165**.
   - When it fails, the font renders as plain text, which is hard to notice.
   - Proof: padding GSUB with unreferenced unique lookups made the format-3 N=100 font work again.
   - Fix shipped: `emit_sanitizer_padding` adds an unreferenced GSUB 2 lookup. Each long sequence is one sanitizer op but many bytes. It is applied automatically for N > 100 at 100 glyph ids per pass. WOFF2 hardly grows (6.5-6.7 KB).
2. **OTS (Chrome/Firefox web-font sanitizer) rejects a GSUB 2 sequence longer than the glyph count** (`bad glyph count 10000 > 869`), and the font then does not load at all. The padding is therefore split into sequences of at most 500 glyph ids, and they must all differ or fontTools stores them only once. All shipped fonts pass `python -m ots` (N=20, 100, 200, 400).
3. **Chrome re-shapes line fragments when it breaks a line *inside* an expression** (`demo/wrap.html`, `demo/chrome-wrap.png`). This only happens with `word-break: break-all` or forced overflow wrapping.
   - The result disappears (case B).
   - Worse, a **wrong result** can appear: `111111111111111111111+1=` (untouched at N=20) is broken after 15 ones. Chrome then shapes the second line `111111+1=` alone and shows `=111112`.
   - Firefox keeps the whole-run shaping in both cases: case B shows the correct result on the last line, and case D stays untouched.
   - Recommendation: give expressions `white-space: nowrap`, or avoid break-all / overflow-wrap:anywhere.
   - With normal wrapping an expression is one word, so it is fine.
4. **The inserted result cannot wrap.** It is part of the `=` cluster, so a long result overflows its container in both browsers (`demo/*-large.png`, row 1).
5. **A reverted expression (operand longer than N) still contains K zero-width `blank` glyphs** in the `=` cluster. They are invisible, but they feed bug 3: the staircase layout in `demo/chrome-large.png`, row 10, comes from break-all on such a run. Deleting them (an empty GSUB 2 sequence) is outside the spec. Detecting overflow before insertion, as the baseline's position tags do, would avoid this at a cost of about 20N glyphs.
6. Minor: in Firefox, synthetic bold (`<b>`) is not applied to the COLR result glyphs, so the result looks lighter than the expression (`demo/firefox.png`, row 22). Chrome bolds them.

## 6. Browser check (what I saw in the screenshots)

- `prototype/demo/chrome.png`, `prototype/demo/firefox.png` (`test.html`, N=20, 22 rows): **all 22 rows match the expected column in both browsers**. Rows checked:
  - 129+871=1000, 3-5=-2, 100-1=99, 5-5=0, 007+005=12, 10-20=-10;
  - 20-digit carry (row 9) and 20-digit negative `=-99999999999999999998` (row 10);
  - 21-digit, `1+2=3`, `-5+3=`, `1.5+2=` and `1+2+3=` stay untouched;
  - three expressions on one line, and an expression between fallback-font words;
  - **letter-spacing: 2px still computes**, and **`font-feature-settings: "calt" 0` still computes through `rlig`**;
  - `currentColor` (red) works with the ghost-8 COLR layer, and expressions split across `<span>`s compute in both browsers.
- `prototype/demo/chrome-large.png`, `prototype/demo/firefox-large.png` (`large.html`, N=400 font, which includes the padding): the JS width check (canvas measureText against the expected visible glyph count) passes 10/10 in both browsers. The structure is visibly right: 400 nines + 1, 10^399−1, negative 400-digit results, and random 60/150/400-digit sums and differences.
- `prototype/demo/chrome-wrap.png`, `prototype/demo/firefox-wrap.png`: see bug 3.

## 7. Lessons

1. The baseline's transducer reading of GSUB is correct in HarfBuzz: GSUB 6 backtrack sees output, and GSUB 8 lookahead sees output. Carriers work over any distance in a single pass. The real cost is one pass per column, so Θ(N) lookups and Θ(N²) shaping work.
2. Detect overflow *after* computing (leftover digits) instead of counting positions up front. Glyph count is then independent of N.
3. Packing a pass into one format-2 subtable is what makes large N viable. It needs disjoint classes at every context position, so design the class layout for it.
4. **Byte-sharing between repeated passes is a trap.** File size stays constant, but HarfBuzz's sanitizer budget is proportional to bytes, so the font silently loses GSUB at large N. Always test the largest build in HarfBuzz. A font that "compiles" is not a font that runs.
5. The browser web-font path adds OTS constraints, for example sequence length ≤ glyph count. Every font-size trick must also be checked with `python -m ots`.
6. Chrome line breaking can re-shape a partial expression and produce wrong arithmetic. Firefox does not. Document `white-space: nowrap` for calculator text.
