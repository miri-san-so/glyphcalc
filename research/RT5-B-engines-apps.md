# RT5-B: engines and apps, final red team round 2

- **Target:** main 97d7099 (v2 syntax merged: decimals, a signed first operand, + − chains of up to 4 operands;
  new passes PAD_OPERANDS, FETCH_1..4, NORMALIZE; D49 export names and caps features; D51 pending blocks).
- **Branch:** `rt5-engines`. Reproduction: `research/artifacts/rt5/attack_b.py` (checks `sweep`, `lencap`, `caps`,
  `dos`, `browsers`, `nbsp`, `pdf`), browser helper `browser_b.py`, raw results in `research/artifacts/rt5/results/`.
- **Time box:** about 60 minutes. No change to glyphcalc/src or tests.

## Summary (ranked)

| # | Finding | Engine / app | Font | Class | New in v2? |
|---|---|---|---|---|---|
| B1 | Firefox NBSP split + signed first operand: `5␣-1.5+2=` shows `0.5`, `10␣-3+5=` shows `2`, `Total:␣5␣-1+3=` shows `2` (␣ = U+00A0) | Firefox | Regular | **WRONG-looking** (documented run-split class, new instances) | yes: the tail `-a+b=` did not compute in v1 |
| B2 | Firefox 32,760-character piece cut lands in a decimal: `12.5+1=` shows `3.5` or `6` | Firefox | Regular | WRONG-looking, documented class (F2) | new forms only |
| B3 | WebKit measures each piece after an ASCII `-` separately: chain lines get a box up to several cells too narrow or too wide (`1000-1+1=` is 3 cells short), so following content can overlap the result | WebKit, default `word-break` | both | COSMETIC / layout (documented class; bigger with chains) | magnitude |
| B4 | On 15.2 a cut REVEAL leaves blocks followed by a visible point: `▮.5`, `▮▮.25`, `▮.00000002` | HarfBuzz ≥ 15.2 | both | COSMETIC, within the D51 policy | yes (hsPoint) |
| B5 | Firefox: `1.5⁠+1=` (WORD JOINER) shows no result; the oracle (and Chrome) compute it | Firefox | both | INCONSISTENT, fail-closed | — |
| B6 | D51 text says 13 sealed glyphs; there are 14 (`hsPoint` added by v2) | docs | — | doc drift | yes |

**No WRONG and no pending block was found where the engine finished shaping, and no block appeared before
HarfBuzz 15.2.** That covers about 478,000 per-op abort cuts of v2 lines on 14.2.1 and 15.2.0, max_len cuts on
every version, display features under aborts, and PDF text on three engines.

## What held (attacks that found nothing)

### Abort safety of the new passes, at every op (focus 1)
- **Method:** `attack_b.py sweep --full --versions 14.2.1,15.2.0`, with Regular and Strict. It reuses the
  test_abort_engines machinery (truncated fonts for lookup attribution, both decoders) with an RT5 corpus of 12
  lines, all budgets 0..C−1 (`--full`):
  - Decimals: `-0.5+0.25=`, `9.99+0.01=`, `1.05-1.5=`, `0.00000001+0.00000001=`, `99999999.5+0.5=`, and
    `-12345678.87654321+12345678.87654321=` (a `0.00000000` result).
  - Signed and chains: `-1+1=`, `1.5-2.25+3-4.125=`, `-9.9−0.1−0.1−0.1=`.
  - Three multi-expression lines that mix chains with × grids and ÷:
    - `1.5+2= 12×9= -3+5= 17/5= 1-2+3-4=`
    - `99×99= 0.1+0.2+0.3= 7÷0= -1.5−2.5=`
    - `-7.25+3= x -0.75-0.25= y 1000-0.001=`
- **Result** (`results/sweep-full.log`, `sweep-full.json`):

  | Engine | Font | Cuts | Correct | No result | Partial | Pending | WRONG |
  |---|---|---|---|---|---|---|---|
  | 14.2.1 | Regular | 118,620 | 156 | 117,321 | 1,143 | **0** | **0** |
  | 14.2.1 | Strict | 118,754 | 156 | 117,455 | 1,143 | **0** | **0** |
  | 15.2.0 | Regular | 121,872 | 248 | 119,882 | 0 | 1,742 | **0** |
  | 15.2.0 | Strict | 122,037 | 249 | 120,045 | 0 | 1,743 | **0** |

  - Every lookup that charges ops was hit, including PAD_OPERANDS, FETCH_1..4 and NORMALIZE.
  - The display and outline decoders agree everywhere.
  - So on 14.2.1 the re-hide rule clears every block, NORMALIZE and the FETCH passes included.
- **Sign and point:** `hsPoint` and `hsMinus` are sealed and drawn as blocks like the digits. No cut showed a
  visible `-` or `.` that was not part of the true tail of the result (the classifier would have called that
  WRONG). See B4 for how the tail reads.

### Output growth cap (2.x 32×) with chains (focus 5)
- **Method:** `attack_b.py lencap` sweeps max_len from the input length to the needed length (about 300 steps
  per line, fresh buffer per case) on all six engines. Lines: `1.5-2.25+3-4.125=`, `1+2+3+4=`, `-1.5−2.5=`,
  the mixed chain/grid line, and the 169-digit four-operand signed decimal chain.
- **Result:** 738 no result and 400 correct on every version, with 0 pending and 0 WRONG. The cap is always hit
  during expansion, before SEAL, so it is fail-closed.

### Successful shapings never contain a block (focus 2)
- Every unlimited shaping in the sweeps, the caps check and the lencap check was correct, with no `hs*` glyph.
  That is 12 lines × 2 versions × 2 fonts, plus 10 caps lines × 11 feature sets × 6 versions.
- Chrome, Firefox and WebKit draw the whole-line results with no block in any screenshot.
- CoreText was not re-run in this round: there was no time, and test_coretext covers the v2 lines.

### Caps and display features with the v2 syntax (focus 4)
- **Method:** `attack_b.py caps` runs smcp, pcap, `c2sc,smcp`, `c2pc,pcap`, ss01, `smcp,ss01`, vert, vrt2, `-liga`
  and `-calt,-clig`. Lines: `1.5e3+1=`, `0x1.5+1=`, `a1.5+1=`, `E-1+2=`, `e1.5-2=`, `1.5E+3+1=`, `x-1.5+2=`,
  `total -1.5+2.25= ok`, `1.5+2-3+4= ok`, `Ab-1+1=`. It covers all 6 engines, and about 400 abort budgets per
  line on 14.2.1 and 15.2.0 for smcp, ss01 and vert.
- **Result:** 0 rows that are not correct (letters compared case-folded under smcp/pcap).
- In browsers, `font-variant: small-caps` on `x1.5+2=`, `1.5e3+1=` and `total -1.5+2.25= ok` matches the oracle
  in Chrome and Firefox. The WebKit differences are the B3 width effect, not a caps split.

### Vertical text with chains (focus 4)
- The vertical rows measure 1 em per visible cell in Chrome and Firefox. `results/browsers.json` lists them as
  height/0.6; multiply by 0.6 to get the cell count, which gives exactly 10, 14 and 18 cells (11, 15, 19 in
  Strict).
- WebKit draws the font sideways, as documented in D49.

### PDF text (focus 3)
- **Method:** `attack_b.py pdf` runs tests/test_pdf_text.py with 10 extra lines per style: `0.5-0.5=`,
  `9.99+0.01=`, `-1.5−2.5=`, the mixed line, `-12345678.87654321+12345678.87654321=`, `1.5-2.25+3-4.125=`,
  `x1.5+2=`, `5␣-1.5+2=`, `10-2-3=` and `-0.5+0.25= ok`.
- **Result:**
  - Chrome (ActualText): 36/36 Regular, 27/27 Strict.
  - WebKit (Quartz): 36/36 and 27/27, PDFKit too.
  - Firefox: 36/36 and 27/27, PDFKit too.
  - So the text layer is the typed text, including the B1 line whose drawing is wrong.

### Performance (focus 5)
- **Method:** `attack_b.py dos` times uharfbuzz on packed 10k and 100k lines.

  | Expression kind | Time per character | Output growth |
  |---|---|---|
  | `1-2+3-4= ` | 32 µs/char | 24× |
  | `-1.5+2.25-3.125+4= ` | 19 µs/char | 11× |
  | `1.5+2.25= ` | 29 µs/char | 19× |
  | `1+1= ` (v1 pairs) | 46 µs/char | 39× |
  | `12×9= ` | 49 µs/char | 14× |

- Chains are cheaper per character than the pair lines F4 already documents. A full 169-rod chain line is
  8 µs/char.
- Nothing new: the 10,000-character host rule covers it.
- A truncated trailing chain (`…1-2+3-`) blanks the whole line. That is F8, documented.

## Findings

### B1. Firefox NBSP split now computes a signed tail (Regular, WRONG-looking)
- **Input** (Regular, Firefox = Playwright build firefox-1497, `white-space: pre` / `normal` / `keep-all` all the same; ␣ = U+00A0, the line has no ordinary space):

  | Typed | Oracle (whole line) | Firefox draws |
  |---|---|---|
  | `5␣-1.5+2=` | no result (A1: digit, spaces, sign) | `5 -1.5+2=0.5` |
  | `10␣-3+5=` | no result | `10 -3+5=2` |
  | `Total:␣5␣-1+3=` | no result | `Total: 5 -1+3=2` |
  | `1␣000.5+1=` | no result | `1 000.5+1=1.5` |

  - Screenshot: `research/artifacts/rt5/results/nbsp-split-firefox.png`.
  - WebKit (`nbsp-split-webkit.png`) and Chrome show no result.
  - Strict shows no result, because the run start is not a boundary.
- **Why:** Firefox shapes a run with no ordinary space in pieces split at NBSP (README "Run splits"). The tail
  `-1.5+2=` starts a run, and v2 made a signed chain valid there.
  - In v1 the tail `-3+5=` had a covered `-` before `3`, so it never computed.
  - The documented `1 000+1=1` gains a whole family: digit NBSP signed chain. A reader takes these lines as
    `5 − 1.5 + 2` or `10 − 3 + 5`.
- **Severity:** WRONG-looking in Regular, in a default Firefox setup. It needs NBSP and no ordinary space on the
  line, which is common in French typography and in `&nbsp;`-joined HTML. Medium.
- **Suggested fix:**
  - **Font, Regular only:** a chain's leading sign is a valid start only after a space-like glyph or `=`, not
    at the run start (Strict's rule, for signed chains only). `-3+5=` at the very start of an element would
    then need a leading space in Regular. That is a usability cost, but it closes every "split before the
    sign" path (Firefox NBSP, Firefox 32,760 cuts, WebKit SHY/ZWSP, `<span>` size changes).
  - **Otherwise, document it:** add `5␣-1.5+2=` to the README run-split list and the RT1-style regression
    rows as "known Firefox".

### B2. Firefox 32,760-character cut inside a decimal (Regular, documented class)
- **Input:** k spaces + `12.5+1=`, with k = 32,759 / 32,758 / 32,757 / 32,756, in Regular, Firefox, `white-space: pre`.
- **Observed:** results of 3, 0, 1 and 0 cells. The pieces are `…1 | 2.5+1=` (draws `12.5+1=3.5`), `…12 | .5+1=`
  (nothing), `…12. | 5+1=` (draws `12.5+1=6`) and `…12.5 | +1=` (nothing).
- Strict shows no result in all four.
- **Class:** RT4-B F2, now with decimal forms. The host rule (lines under 32,760 characters, or Strict) still
  covers it. B1's font fix would not, because the cut is inside the integer part. Documented, low.

### B3. WebKit measures chain lines per piece after `-` (both fonts, layout)
- **Input:** `10-1+1=`, `100-99+1=`, `100-99.5+1=`, `1000-1+1=`, `-10+1-1+1=`, `1-2+3-4=`, `=1.5-0.5+0.25=`,
  without `word-break: keep-all`.
- **Observed:** WebKit draws every one correctly. The screenshot shows `10-1+1=10`, `1000-1+1=1000` and
  `-10+1-1+1=-9`, with no wrong digits.
- The inline box width is computed from separately shaped pieces after each ASCII `-`:

  | Line | Box width | Drawn width |
  |---|---|---|
  | `1000-1+1=` | 10 cells | 13 cells |
  | `100-99+1=` | 12 cells | 10 cells |
  | Strict `=1.5-0.5+0.25=` | 14 cells | 18 cells |

- A sibling inline element after the expression is placed by the box, so it can overlap the result or leave a
  gap.
- **Class:** documented ("box width can be one cell off"). With chains the error equals the length difference
  between the true result and the tail's result, so it is unbounded: `1000000-1+1=` is 6 cells short.
  - Keep-all removes it.
  - The project's test page always sets keep-all, so the suite cannot see it.
- **Severity:** COSMETIC, or PARTIAL-MISLEADING when overlap hides digits.
- **Suggested fix:**
  - Make `word-break: keep-all` (or U+2212 for minus, which does not split) a stated host rule for WebKit.
  - Add a no-keep-all WebKit row with a sibling element to the browser page.

### B4. Pending blocks next to a visible point (HarfBuzz ≥ 15.2, both fonts)
- **Observed** in the 15.2.0 sweep (`number_like_forms` in sweep-full.json): when REVEAL stops in the fraction,
  the line shows m blocks and then the true tail, and that tail can start with the point:

  | Line | Shows |
  |---|---|
  | `1.5+2=` | `▮.5` |
  | `-0.5+0.25=` | `▮▮.25` |
  | `1.05-1.5=` | `▮▮.45` |
  | `-9.9−0.1−0.1−0.1=` | `▮▮▮.2` |
  | `0.00000001+0.00000001=` | `▮.00000002` |
  | `99999999.5+0.5=` | `▮▮▮▮▮▮▮▮▮.0` |

  - Each form occurs on 1–2 budgets per line.
  - None occurs on 14.2.1 or earlier.
- **Argument:** this is the D51 policy (blocks, possibly followed by the true last digits). The digits shown are
  true, so it is not WRONG.
  - The risk is a reader who takes the block for an unreadable digit and reads `▮.5` as "x.5", or who misses a
  digit-width block at small sizes and reads `.5`.
  - The minus is always under a block, because it is revealed last. So no sign-flip reading is possible.
- **Severity:** COSMETIC, 15.2+ only, and only on lines past the abort budget (more than about 16k characters
  naturally).
- **Suggested fix (optional):** draw the pending block with an internal mark (for example a hatched or "?"
  block) so it cannot pass for a digit. Or let REVEAL re-hide the fraction tail until the integer part is
  revealed. The second option is not possible in a single right-to-left Type 8 pass, so the glyph change is the
  cheap option.

### B5. Firefox and WORD JOINER inside a decimal (fail-closed inconsistency)
- **Input:** `1.5⁠+1=` (U+2060 between `5` and `+`). The oracle and Chrome compute `2.5`. Firefox shows nothing in
  both fonts, because it splits at WJ. WebKit does the same.
- **Class:** INCONSISTENT, fail-closed. Not a bug.
- SHY inside a decimal (`12.\u00ad5+1=`) behaves like D50's documented SHY split: WebKit's measured box implies
  the tail `5+1=` is shaped alone. Strict shows nothing.

### B6. Documentation drift
- D51 says "the 13 sealed glyphs (hs0–hs9, hsMinus, hsRem, hsErr)". There are 14 since v2 (`hsPoint`).
  test_invariants reads `inventory.HIDDEN_TO_SEALED`, so the test is right and only the text is stale.

## Not covered in the time box
- CoreText harness with the RT5 corpus (test_coretext already runs the v2 lines unlimited).
- An abort sweep of the LCD style. Its GSUB is byte-identical to Regular (invariants), and its COLR layers cover
  only `res*` glyphs, not `hs*`, so a pending block stays a block there.
- A full per-op sweep on 2.6.4–11.0.0. test_abort_engines covers its corpus there, and the semantics match 14.2.1
  for this question (REVEAL always finishes).
