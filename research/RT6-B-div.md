# RT6-B: attack on the v3 multi-digit division prototype (red team round 6, attacker B)

- **Target:** branch `v3-div` at `c3dc45b` (research/v3-div-v2.md, display option (a), draft D58).
  - Built with `SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --boundary loose|strict --div-digits K
    --output-dir DIR`, for K = 2, 4 and 8. Family "GlyphCalc Div".
  - The K = 4 Regular TTF is 424,028 B and the Strict TTF 424,524 B, the sizes in v3-div-v2.md §6.1.
- **Reference:** main's shipped v2.1 fonts (`glyphcalc/fonts/GlyphCalc-{Regular,Strict}.ttf`).
  - md5 `a068b1c4…` and `7aed02e2…`, identical to the main checkout.
  - Every differential check shapes each line with both fonts. A behaviour marked "pre-existing" is one main's font shows
    too, or one that main shows for the same line with a one-digit divisor.
- **Branch:** `rt6-div`.
  - Scripts are in `research/artifacts/rt6b/`:
    - `attack_div.py`, with the checks `arith`, `context`, `marks`, `misread`, `engines`, `sweep`, `forms`, `lencap`,
      `expandcaps`, `coretext`, `glyphs` and `lcd`;
    - `browser_div.py` (Firefox and WebKit);
    - `pdf_div.py` (the PDF text layer).
  - Raw results and logs are in `research/artifacts/rt6b/results/`.
- **Engines:**
  - uharfbuzz 15.0.0, in process;
  - the real-engine probes `rt4probe-{2.6.4,3.4.0,8.0.0,11.0.0,14.2.1,15.2.0}` from the main checkout;
  - the `hbshape-*` drivers of `test_hb_versions` (one cross-check);
  - macOS 14.6 CoreText (`ctbatch`);
  - Playwright 1.57 Firefox and WebKit (the RT4 venv);
  - Chrome, WebKit and Firefox print-to-PDF, read with pdfminer and PDFKit.
- **Constraints kept:**
  - no change to `glyphcalc/src` or `glyphcalc/tests`;
  - `run_all.sh` not run;
  - at most 3 worker processes;
  - peak RSS about 2.0 GB, in the dense sweep.

**Promise under attack:**
- Never a wrong-looking number.
- Text that is not meant as a division never computes.
- On HarfBuzz ≥ 15.2 only, pending blocks followed by the true last characters are allowed.

## Summary

**The prototype's own mechanism held: 0 WRONG and 0 MISREAD caused by the grid.**
- Correctness: every shown result equals Python's `divmod`, and the decimal for a one-digit B, in 155,000 uharfbuzz
  lines (K = 2, 4, 8; Regular and Strict; plain, `ss02` and `ss01`).
- Aborts:
  - 0 WRONG in 770,969 per-op budget cuts on the six real engines, which include every op of the six grid lookups,
    SEAL and REVEAL on 2.6.4, 14.2.1 and 15.2.0;
  - 0 WRONG in 36,732 output-cap (max_len) stops;
  - every pending form on 15.2.0 is blocks followed by the true tail.
- Guards: the grid computes exactly where a one-digit division computes, in 106,656 guard-context pairs.

**What the attack found:**
- Two pre-existing classes now reach multi-digit divisors. Both give a WRONG-looking number in Regular:
  - run splits inside A;
  - the uncovered keycap U+20E3 inside A.
- One misread policy has a much larger reach than in v2.1: dates and fractions directly followed by `=`.
- Three new problems, none of them wrong:
  - the LCD style cannot be built with the flag;
  - a K = 8 claim about HarfBuzz 2.6.4 does not reproduce;
  - two doc gaps.

| # | Finding | Engine | Font | Severity | New with the prototype? |
|---|---|---|---|---|---|
| B1 | **Run split inside A computes the piece after the split.** `1`+ZWSP+`000/37=` draws `…=0` (Firefox, WebKit), `1`+NBSP+`000/37=` draws `1 000/37=0` (Firefox), `1`+SHY+`000/37=` draws `…=0` (WebKit). A split inside B, after `/` or before `=` never computes | Firefox, WebKit (Playwright) | Regular (Strict: nothing) | WRONG-looking (documented host limit, README host rules 3, 9) | class pre-existing: main does the same with a one-digit B (`1`+ZWSP+`000/7=` → `…=0`, 16 rows per browser). The grid adds 95 new rows (Firefox) and 94 (WebKit) of the same class |
| B2 | **Uncovered keycap U+20E3 inside A** starts a new A: `1⃣000/37=` draws `1⃣000/37=0` (HarfBuzz draws `.notdef`; CoreText draws the emoji keycap 1, so it can read as `1000/37=0`) | all HarfBuzz versions, CoreText | Regular (Strict: nothing) | WRONG-looking, low likelihood | class pre-existing (RT5-A2, RT6-A A2): main shows `1⃣000/7=0`; new instances for \|B\| ≥ 2 |
| B3 | **Dates and fractions with a 2- to 4-digit second part, directly followed by `=`, now compute.** `12/25=` → `0r12`, `due 03/15=` → `0r3`, `31/12=` → `2r7`, `3/16= inch` → `0r3 inch`, `99/100=` → `0r99`, `km/h 12/34=` → `0r12`, `12/34=won` → `0r12won` | all | Regular; Strict after a space or `=` | MISREAD (policy, low likelihood: needs `=` right after the date) | the rule is pre-existing (main: `12/5=` → `2.4`, `3/8= inch` → `0.375 inch`); the reach is new: almost every `MM/DD`, `DD/MM` and `x/16`, `x/100` |
| B4 | **The LCD style cannot be built with `--div-digits`.** `build_font.py --boundary loose --colr --div-digits 4` (and the no-`--boundary` default build) fails in COLR compile: `KeyError: ('', 'str', 69, 'LayerRecord[]', …)` | build | LCD | COSMETIC (build blocker) | new |
| B5 | **K = 8 on HarfBuzz 2.6.4:** a line with 8 or more of the widest divisions (`12345678901234567890/44=`, 48.3×) shows nothing (2.x output cap). v3-div-v2.md §6.4 says "100 copies of the widest K = 8 division on 2.6.4: correct"; that does not reproduce with the rt4probe or with the `hbshape-2.6.4` driver of `test_hb_versions` | 2.6.4 | K = 8 (K = 4: holds) | COSMETIC (fail-closed) + DOC | new (K = 8 only) |
| B6 | **HarfBuzz 2.6.4 skips CGJ (U+034F):** `1000`+CGJ+`/37=`, `100/`+CGJ+`007=`, `100/007`+CGJ+`=` compute the right result (`27r1`, `14r2`); 3.4.0+ show nothing, as the oracle says | 2.6.4 | both | COSMETIC (correct-looking) | class pre-existing (RT6-A A3) |
| B7 | **PDFKit text of `1/10= 17/5= 22/7=`** reads `1/10=    17/5=` (four spaces where `0r1` is drawn), then `22/7=` as a separate line. Main's fonts split the same line, without the spaces. The primary text layer (ToUnicode / ActualText) is exact | WebKit print-to-PDF, PDFKit | Regular | COSMETIC (copy-paste in Preview) | the spaces are new; the line split is pre-existing (RT6-A A6) |
| B8 | **Abort argument §4 overstates where ops can cut:** see the doc gap section below | 2.6.4 to 14.2.1 | both | DOC (the claim holds) | new (doc only) |

No finding is a wrong number that the prototype's grid computes. B1 and B2 are run-boundary inputs that the v2.1 rules
treat as a new expression, exactly as for a one-digit divisor. B3 is the v2.1 syntax applied to longer divisors, and
whether it is acceptable is a product decision. B4 to B8 are fail-closed, build or doc problems.

### Doc gap (B8)

v3-div-v2.md §4 lists KDIV_EXPAND and PAD as "if charged: cut or reset" for 12.0–15.1.

- **What was measured:** across the 770,969 cuts:
  - On 2.6.4 to 11.0.0, no grid lookup is ever hit (0 hits). The only charging lookups there are CONFIRM, ZEROS and
    SEAL.
  - On 14.2.1, KDIV_EXPAND is never charged (0 hits). COPY, FILL_B, CASCADE, QREAD and RREAD are charged and were cut
    77,928 to 236,978 times each.
  - On 15.2.0, EXPAND is cut 120 to 230 times per font and feature.
- **So:** on ≤ 14.2.1 a stop inside EXPAND is reachable only through max_len.
- **The max_len sweep reaches it:** 1,020 of the swept caps per style lie inside EXPAND's growth on every version, by
  truncated-font attribution in `expandcaps.json`. The result was 0 WRONG.
- **Doc fix:** say so in §4 and cite a max_len sweep. This is the same gap as RT6-A A7 for the tiers.

## Findings in detail

### B1. Run splits inside A (pre-existing class, new instances)

- **Reproduce:** `<RT4 venv>/bin/python research/artifacts/rt6b/browser_div.py --browsers firefox` (and `webkit`).
  - Each line is drawn in both fonts and its width measured in cells of 0.6 em.
  - uharfbuzz predicts the cell count without a split and with a split at the inserted character (each piece shaped
    alone).
  - The measured count says which happened.
- **Bodies:** `1000/37=`, `10001/1000=`, `12345678901234567890/77=`, `99999999999999999999/9999=`, `1200/25=` and the
  one-digit controls `1000/7=` and `12345678901234567890/7=`. NBSP, ZWSP and SHY were inserted at every position, plus
  the sweep lines, packed lines and the Firefox 32,760-character cut.
  - 330 lines × 2 fonts × 2 styles = 1,320 rows per browser.
- **Example (Firefox, Regular):**
  - `1`+ZWSP+`000/37=`: 9 cells, which is `000/37=0`. Not split, it would be 12 cells (`…=27r1`).
  - `1`+NBSP+`2345678901234567890/77=`: 45 cells. The 19-digit piece computes `2345678901234567890/77=30463219…r…`.
- **Counts of rows where a piece computed on its own after a split inside A:**

  | Rows | Firefox | WebKit |
  |---|---|---|
  | grid divisions (prototype only) | 48 at NBSP, 47 at ZWSP | 47 at SHY, 47 at ZWSP |
  | one-digit controls | 8 + 8 in the prototype, 8 + 8 in main | same |

  - Strict: 0 rows in either browser.
  - **A split inside B, right after `/` or right before `=` never computed** (every row of those positions is "typed
    text only"). Without an operator, the piece after the split is not an expression.
- **Firefox 32,760-character cut:** a 24-digit-A grid division placed across the cut computes the A suffix in Regular
  (+19, +16, +10, +1 cells for offsets 2, 5, 10, 19). Strict shows nothing. This is the RT4-B F2 class, covered by host
  rule 5 (lines under 10,000 characters).
- **Severity:** WRONG-looking in Regular. This is the documented host limit: README host rules 3 and 9 say to use
  Strict where a host splits runs. Not new as a class.

### B2. Combining keycap inside A (pre-existing class)

- **Reproduce:** `attack_div.py marks`. It inserts 22 marks, joiners and ignorables at every position of 8 grid lines,
  in both styles: 3,740 lines.
- **Result:**
  - 1,833 lines computed. All but 48 show the exact result of the line without the inserted character.
  - The 48 are U+20E3 inside A in Regular: `1⃣000/37=0`, `10⃣00/37=0`, `100⃣0/37=0`.
  - The grid line computes exactly when main's one-digit line with the same insertion computes (0 differences).
- **Why:** U+20E3 is not in the cmap, and an uncovered character is a valid left boundary in Regular (RT5-A2). The same
  happens for `1⃣000/7=` in main. RT6-A A2 already proposes covering U+20E3 (or Me/Mn).

### B3. Dates and fractions followed by `=` (misread policy, larger reach)

- **Reproduce:** `attack_div.py misread`. It runs 191 hand-written slash lines in Regular and Strict on main and on K = 2,
  4, 8: dates, fractions in prose, ratios, URLs, paths, versions, IPs and CIDR, scores, written answers, slashes next to
  letters, full-width and look-alike operators and equals signs, signs, chains, code (`x/=10`, `n/10==1`, `$((100/25))=`)
  and arrows (`=>`).
- **What computes with the prototype and not with main** (K = 4, Regular; Strict computes the same lines once a space or
  `=` precedes them):

  | Kind | Lines |
  |---|---|
  | dates | `12/25=` → `0r12`, `12/25= Christmas`, `12/25=Christmas` → `0r12Christmas`, `On 12/25= we eat`, `10/31=`, `31/12=` → `2r7`, `due 03/15=` → `0r3` |
  | fractions | `3/16=`, `3/16= inch`, `1/100=`, `15/16=`, `1/64=`, `99/100=`, `a 1/12= share`, `16/10=` → `1r6` |
  | scores | `12/34=won` → `0r12won`, `8/10= good`, `7/10=pass` |
  | other | `km/h 12/34=`, `and/or 12/34=`, `№12/34=`, `1000/37=>` → `27r1>`, `12/34=#` |

- **What does not compute** (prototype = main): `2024/12/24=`, `24/12/2024 =`, `12/24/2024=`, `1/1/2025=`, `a/b/12/34=`,
  every URL, path, version, IP and CIDR line, `x/24=`, `1.2/10=`, `1,000/25=`, `12:00/30=`, `0x10/16=`, `1e3/25=`, `1000／37=`,
  `1000⁄37=`, `1000∕37=`, the written answers `100/25=4`, `=(4)`, `= 4`, `=[4]`, `=$4`, `= -4`, `=4.0`, `=r4`, full-width
  and Arabic-Indic answer digits, and the code lines.
- **The rule is v2.1's.** The context matrix below shows that a grid division computes in exactly the contexts where a
  one-digit division does (0 differences in 106,656 pairs). So `12/25=` is new only because v2.1 had no 2-digit divisor:
  - main already computes `12/5=` (`2.4`), `3/8= inch` (`0.375 inch`) and `1/5=?` (`0.2?`);
  - the prototype also computes `100/25=E` (`4E`) and `100/25=?` (`4?`), like main's `100/5=?` (`20?`).
- **Severity:** MISREAD by the brief's definition (a date is not meant as a division). The likelihood is low: the `=`
  must touch the date. The visible effect is a correct-looking `q r rem` after the `=`.
- **Product question:** is `12/25=` acceptable? If not, a narrow guard ("2-digit A, 2-digit B, nothing else on the
  left") would conflict with legitimate divisions such as `84/12=`. No font-side rule separates them.

### B4. LCD build fails with the flag (new)

- **Reproduce:** `SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --boundary loose --colr --div-digits 4
  --output-dir DIR`. Without `--boundary`, it builds Regular and Strict, then fails on LCD.
- **Cause** (`attack_div.py lcd`, `results/lcd.json`):
  - `resNull` is a result glyph (`is_result=True`) whose component is the empty string `""`.
  - `glyph_inventory.has_color_layers` tests `component is not None`, so `add_color_layers` gives `resNull` a COLR
    layer named `""`, and fontTools cannot resolve it.
- **Patched harness build:** a test-side patch (no layers when the component is empty; nothing in `glyphcalc/src`
  changed) builds, and LCD then shows `1000/37=27r1`, `10001/1000=10r1`, `1000/999=1r1`, `84/12=7`, `5/00=E` and
  `17/5=3.4 1000/37=27r1 22/7=3.1̅4̅2̅8̅5̅7̅` correctly. `resNull` gets no ghost layer.
- **Severity:** a build blocker for the LCD style. Not a display problem.
- **Doc gap:** v3-div-v2.md says only that the flag-off build of LCD is md5-identical. LCD with the flag was never built.

### B5. K = 8 and the HarfBuzz 2.x output cap (new, K = 8 only)

- **Reproduce:** `RT6B_K=8 attack_div.py lencap`. It runs the packed lines at default budgets on six engines.

  | Line (2.6.4, Regular, `12345678901234567890/44=` repeated) | Length | Result |
  |---|---|---|
  | × 7 | 174 | correct |
  | × 8 | 199 | no result (rt4probe) |
  | × 100 | 2,499 | no result (rt4probe, also with a fresh buffer; also with `hbshape-2.6.4` of `test_hb_versions`) |

  - **Why:** the widest K = 8 division grows 48.3×. HarfBuzz 2.x caps the output at max(32 × length, 8,192) glyphs:
    8 × 1,159 = 9,272 is over 8,192, and 100 × 1,159 is over 32 × 2,499.
  - **Totals:** 13 of 42 packed lines in Regular and 12 of 42 in Strict are blank on 2.6.4. Every other version
    computes all 42. 0 WRONG, 0 partial.
- **K = 4 holds:** the widest line grows 31.3×, under 32×. All 42 packed lines per style were correct on all six
  versions, including 800 copies of `12345678901234567890/44=` (20,000 characters).
- **The claim that does not reproduce:** v3-div-v2.md §6.4 says "every copy correct for K = 2, 4, 8, including 100
  copies of the widest K = 8 division on 2.6.4". `measure_div_v2.json` records `correct` for `100 x
  12345678901234567890/77=` on K8 at 2.6.4. Re-running the same unit through the same `hbshape-2.6.4` driver gives
  `ok=True`, 8,001 glyphs and no result.
- **Fix the doc:** "K = 8 blanks on 2.x from 8 widest divisions per line (fail-closed, D38)". K = 4 is unaffected.

### B6, B7

- **B6 (CGJ on 2.6.4):** `attack_div.py engines`, group `marks`. 7 lines per style compute on 2.6.4 with a CGJ next to
  `/` or `=` or inside B, each with the right result for the visible digits. 3.4.0 and later show nothing. Same as
  RT6-A A3.
- **B7 (PDFKit):** see "PDF and copy-paste" below.

## What held (with counts)

The figures below are search sizes. None is exhaustive except where it says "every".

### 1. Arithmetic, independent of the oracle (uharfbuzz 15.0.0)

- **Method:** `attack_div.py arith --count 10000`.
  - Every shown result is compared with a result computed in the script:
    - `divmod` for |B| ≥ 2 and under `ss02`;
    - an own long division with cycle detection for the one-digit decimal and its bar;
    - `E` for B = 0.
  - Whether a piece computes at all is compared with `testlib.Oracle`, because the D36 / F8 rule (a non-expression
    after `= ` hides the result before it) is the Oracle's.
- **Corpus per K and style:**
  - 568 edge pieces at K = 4 (the count depends on K):
    - B = 0 of 2, K and K+1 digits; B = `01`, `0…01`, `10`, `10^(K−1)`, `99…9`, `11`, `007`, `07`;
    - A = `0`, `00`, 20 zeros, `0…01`, 20 nines, `10^19`, 21 digits, `12345678901234567890`, `10101…`;
    - A = q·B + r for r with inner and leading zeros (1, 10, 100, 101, 1001, 10^(K−1), B−1), for 7 quotients up to
      10^17.
  - 10,000 random pieces, with |A| from 1 to 21 and |B| from 1 to K+1, both `/` and `÷`, biased to nines, zeros, powers
    of ten and leading zeros.
  - 1,000 lines of 2 to 6 mixed one-digit and multi-digit divisions.
- **Result** (`results/arith.json`):

  | | Lines (plain + ss02 + ss01) | Results shown | WRONG | Differs from Oracle | Aborts |
  |---|---|---|---|---|---|
  | K = 2, Regular + Strict | 50,586 | 45,938 | 0 | 0 | 0 |
  | K = 4, Regular + Strict | 52,056 | 47,610 | 0 | 0 | 0 |
  | K = 8, Regular + Strict | 52,358 | 47,206 | 0 | 0 | 0 |
  | **total** | **155,000** | **140,754** | **0** | **0** | **0** |

- **Edges the brief names, all correct (K = 4):**

  | Case | Lines |
  |---|---|
  | K and K+1 digits | `1/1234=0r1`; `1/12345=` and `5/00000=` show nothing |
  | leading zeros in B | `100/007=14r2`, `100/07=14r2`, `0000/0001=0` |
  | B = 0 of every length | `5/00=E`, `5/0000=E`, `0/00=E`, `00/00=E` |
  | A shorter than B | `9/1234=0r9` |
  | A = 0 | `0/37=0`, `00/37=0` |
  | 20-digit A | `12345678901234567890/77=160333492223825557r1`, `99999999999999999999/9999=10001000100010001`; a 21-digit A shows nothing |
  | remainder 0 | `84/12=7`, `10000/1000=10`, `100100/1001=100` |
  | quotient 0 | `1/10=0r1`, `1/99=0r1` |

- **`hNull` (leading zeros of the remainder):** `1000/999=1r1`, `10001/1000=10r1`, `10000/1001=9r991`.
- **A remainder with inner zeros:** `100000/9999=10r10`, `1000000/9999=100r100`, `100100/1000=100r100`.
- **Interaction with v2.1:**
  - A one-digit B keeps the D55 decimal on the same line as a grid division: `17/5=3.4 1000/37=27r1 22/7=3.1̅4̅2̅8̅5̅7̅`.
  - Under `ss02` every division shows the remainder form.
  - `ss01` (beads) shows the same values.

### 2. Guard contexts: the grid against a one-digit division (uharfbuzz)

- **Method:** `attack_div.py context`.
  - 101 left contexts × 88 right contexts × 6 divisions per style (`1000/37`, `84/12`, `1/10`, `5/00`, `12/25`, `3/16`).
    Each is paired with a one-digit division of the same A in the same context (`1000/7`, `84/4`, …).
  - Left contexts: letters, words, `Total:`, `=`, `= `, digits, a digit with a space, point, comma, every ASCII
    punctuation mark, `2+2= `, `22/7= `, URL and path prefixes, `/`, `÷`, `×`, `0x`, `1e`, tab, NBSP, thin space,
    ideographic space, full-width, Greek, Cyrillic, CJK, `½`, `²`, Arabic-Indic and full-width digits, dashes, curly
    quotes, `5 = `, ZWSP, ZWJ, WJ, BOM.
  - Right contexts: the D54 written answers (`4`, ` 4`, `(4)`, `[4]`, `-4`, `.5`, `$4`, `€4`, `１`, `٣`, `²`, `½`, `−4`,
    `–4`), `r1`, `E`, `=`, `==`, `/2`, words, punctuation, NBSP, thin space, ZWSP and WJ before a digit, and following
    expressions.
- **Result** (`results/context.json`), 53,328 pairs per style:

  | | Both compute | Neither | Grid only | One-digit only | Other |
  |---|---|---|---|---|---|
  | Regular | 6,300 | 46,247 | 127 | **0** | 654 |
  | Strict | 5,082 | 48,090 | 102 | **0** | 54 |

  - **"Grid only"** is every time the right context ` 1000/37=`: main cannot compute that neighbour, so its `= ` guard
    (F8) hides the one-digit result.
  - **"Other"** are rows where text before the result changed:
    - 54 per style are Arabic-Indic right contexts (bidi reordering of the decoded string, no result in either);
    - the rest of Regular's 654 hold a computing neighbour on the left. Checked by result: in 588 both compute, in
      12 only the grid does, every one of them again the ` 1000/37=` neighbour (no row has only the one-digit
      division computing).
  - **The one-digit lines in the prototype font equal main's in every pair (0 differences).**

### 3. Marks and ignorables inside operands

- 3,740 lines (22 characters × every position × 8 grid lines × 2 styles).
- The grid computes exactly where main's one-digit line computes: 0 differences.
- Every computed result equals the arithmetic of the visible digits, except the 48 keycap lines (B2).

### 4. Six real engines at default budgets

- **Method:** `attack_div.py engines --count 2000`, K = 4. Per style and version, 3,532 lines: 568 edges, 2,000 random,
  400 multi-division lines, 168 misread lines (the corpus before the code and arrow lines were added) and 396 mark lines. Judged by `test_abort_engines.Judge` (both decoders),
  and also compared with uharfbuzz and with the own arithmetic.
- **Result** (`results/engines.json`): 42,384 shapings.
  - 42,262 correct, 108 no result (Strict U+061C lines, RT6-A A4), 0 partial, 0 pending.
  - 14 lines classified WRONG: the CGJ lines on 2.6.4 (B6, correct-looking).
  - 0 engine failures, 0 decoder disagreements.
  - Every version equals uharfbuzz apart from the 14 CGJ lines.
- The "own-arith 226" count per multi group is the F8 policy (a non-expression after `= ` hides the result before it),
  which `expected_line` does not model. The Judge counts these lines correct.

### 5. Per-op abort sweeps on the real engines

- **Method:** `attack_div.py sweep`. It reuses `test_abort_engines.sweep_font` (truncated fonts for lookup attribution,
  both decoders, D51 classes).
  - Budgets: **every** budget inside KDIV_COPY, KDIV_EXPAND, KDIV_FILL_B, KDIV_CASCADE, KDIV_QREAD, KDIV_RREAD, SEAL
    and REVEAL, and 24 evenly spaced budgets in every other charging lookup.
  - K = 4, Regular **and** Strict, plain **and** `ss02`.
- **Corpus (20 lines):** `1/10=`, `10001/1000=`, `100000/9999=`, `1000/999=`, `1000/37=`, `84/12=`, `5/00=`, `5/0000=`,
  `0/37=`, `9/1234=`, `100/007=`, `10000/1001=`, `99999999999999999999/9999=`, `12345678901234567890/77=`,
  `10000000000000000000/1000=`, `17/5= 1000/37= 22/7=`, `1+1= 10001/1000= 12×9=`, `1/10= 1/10= 1/10=`,
  `1000/37=27r1 1/10=`, `84/12= -3+5= 100100/1000=`. In Strict each line has a leading space.
- **Result** (`results/sweep-*.json`, `.log`):

  | Engine | Cuts (Regular + Strict, plain + ss02) | Correct | No result | Partial | Pending | WRONG |
  |---|---|---|---|---|---|---|
  | 2.6.4 | 4,662 | 92 | 4,364 | 206 | 0 | **0** |
  | 3.4.0, 8.0.0, 11.0.0 | 4,662 each | 92 | 4,364 | 206 | 0 | **0** |
  | 14.2.1 | 358,892 | 1,344 | 355,584 | 1,964 | 0 | **0** |
  | 15.2.0 | 393,429 | 1,588 | 385,857 | 872 | 5,112 | **0** |
  | **total** | **770,969** | | | | **5,112 (15.2.0 only)** | **0** |

  - Grid-lookup hits on 14.2.1 + 15.2.0:

    | Lookup | Hits |
    |---|---|
    | KDIV_COPY | 77,928 |
    | KDIV_EXPAND | 700 (15.2.0 only) |
    | KDIV_FILL_B | 165,542 |
    | KDIV_CASCADE | 236,978 |
    | KDIV_QREAD | 140,454 |
    | KDIV_RREAD | 94,254 |
    | SEAL | 13,630 |
    | REVEAL | 3,708 |

  - On ≤ 11.0.0 no grid lookup charges ops.
  - The sweep reported no problem: every charging lookup was hit, the decoders agree everywhere, and each unlimited
    shaping is correct.
- **Every pending form** (`attack_div.py forms`, `results/forms-K*.json`): every budget inside ZEROS, SEAL and REVEAL, on
  14.2.1 and 15.2.0, both styles, plain and `ss02`. The table counts cuts; every distinct display is listed in the log.

  | K | Cuts | Pending | WRONG |
  |---|---|---|---|
  | 4 | 34,818 | 5,172 | 0 |
  | 8 | 41,452 | 7,196 | 0 |
  | 2 | 14,834 | 1,847 | 0 |

  - No pending on 14.2.1, 0 decoder disagreements.
  - Every pending display is either m blocks alone (fewer than the result's characters) or m blocks followed by the true
    last characters. Examples:
    - `1/10=▮▮1`, `▮r1`
    - `10001/1000=▮▮▮1`, `▮▮r1`, `▮0r1`
    - `10000/1001=▮▮991`, `▮▮▮91`, `▮▮▮▮1`
    - `100000/9999=▮▮▮▮0`, `▮▮▮10`
    - `12345678901234567890/77=▮60333492223825557r1`
  - **The hsNull block count holds.** The block count always equals the number of characters still hidden; an `hNull`
    never adds a block. No pending form shows a digit that is not the result's own tail.
- **Reading note (not a finding):** with the remainder form, the true tail is the remainder. `▮▮▮10` for `10r10` shows
  the remainder `10`, not the end of the quotient. This is inside the D51 policy as written.

### 6. Output cap (max_len) and packed lines

- **Method:** `attack_div.py lencap` and `expandcaps`, K = 4 and K = 8, six engines, both styles.
  - max_len sweep: about 400 caps from the input length up, with a fresh buffer per case, on `1/10=`, `1000/37=`, the
    widest line and `10001/1000= 22/7= 1+1=`.
  - Packed lines at default budgets: 10 to 800 copies of 7 units, up to 20,000 characters.
- **Result:**

  | | max_len stops | WRONG | Pending | Packed lines | Packed correct |
  |---|---|---|---|---|---|
  | K = 4 | 17,976 | 0 | 0 | 504 | 504 |
  | K = 8 | 18,756 | 0 | 0 | 504 | 479 (25 blank on 2.6.4: B5) |

  - 1,020 caps per style lie inside KDIV_EXPAND's growth (71 → 751 glyphs for the widest line) and 445 inside PAD.

### 7. CoreText (macOS 14.6)

- **Method:** `attack_div.py coretext`, K = 4. 218 lines per style: every third edge piece, and 1 to 400 copies of
  `1000/37=`, the widest line, `1/10=` and `99999999999999999999/9999=`.
- **Result:**
  - Regular: 217 correct. Strict: 216 correct.
  - The others (one in Regular, two in Strict) are lines over 10,240 UTF-16 units, where CoreText runs no GSUB (D51 F6,
    pre-existing, fail-closed).
  - The worst growth is 31.29× (Regular) and 30.08× (Strict), on 400 × the widest division (10,000 characters, about
    313,000 glyphs), under the 64× target.
  - 0 WRONG.

### 8. Firefox and WebKit

- **Method:** `browser_div.py`. The lines are those of B1.
- **Result:**
  - Apart from B1, every grid row draws what uharfbuzz predicts, with or without a split.
  - Strict never computes a piece after a split.
  - **Measurement limit (not a finding):** WebKit Strict rows that start with the leading-space marker measure as typed
    text in **both** fonts. Main's ` 1+1= …` is measured the same way. This is the D54 B3 measurement issue (WebKit
    measures the leading space as its own word). The cell method cannot tell "no result" from "result drawn, not
    measured" there.
  - WebKit shapes words separately, so the F8 `= ` guard does not cross words. Main's `1+1= 10001/1000= 12×9=` shows
    `1+1=2` in WebKit and not in HarfBuzz. That is a pre-existing host difference, not a wrong number.

### 9. PDF and copy-paste

- **Method:** `pdf_div.py`. It runs `test_pdf_text.py` on the K = 4 WOFF2 files with 11 Regular and 5 Strict grid
  lines added: `1000/37=`, `10001/1000=`, `1000/999= ok`, `100/007=`, `5/0000=`, `84/12=`, `1/10= 17/5= 22/7=`, the
  widest line, `100000/9999=`, `1000÷37=`, `x 1000/37=27r1`.
- **Result:** the primary text layer equals the typed text on every line.
  - Chrome: Regular 38/38, Strict 23/23 (100 and 53 ActualText spans).
  - WebKit and Firefox: 38/38 and 23/23.
  - **The PDFKit cross-check gives Regular 37/38 on WebKit (B7).** Main's fonts give 37/38 there too, on the same line.
- **Glyph names** (`attack_div.py glyphs`):
  - `hNull`, `hsNull` and `resNull` export as `uni0020.*` with 0 advance and no outline, at K = 2, 4, 8, in both styles.
  - `hsNull` draws nothing (the D58 rule). `resRem` and `resErr` are `r` and `E` with the underbar.
  - A copy of a mid-pipeline state therefore never adds a digit.

### 10. Questions from the brief

| Question | Answer (evidence) |
|---|---|
| dates `12/25=`, `2024/12/24=`, `24/12/2024 =` | the first computes (`0r12`, B3); the other two do not (an A after `/` is rejected; `24/12/2024 =` has a space before `=`) |
| fractions in prose `3/16=`, `1/100=` | compute (`0r3`, `0r1`; at K = 2, `1/100=` does not), B3 |
| ratios and URLs `a/b/12/34=` | no result (prototype = main) |
| file paths, version strings, scores `21/7=3 wins` | no result (written answer); paths and versions no result |
| `/` next to letters or digits in words | `km/h 12/34=` computes (a space is a valid boundary), `12km/34=`, `x12/34=`, `12/x34=`, `ab12/34=` do not |
| full-width `／`, `÷` | `1000／37=`, `⁄` and `∕` do not compute; `1000÷37=` computes `27r1` (the real division sign) |
| `100/25=4`, `100/25=(4)`, `100/25= 4` | no result (D54 guard intact; context matrix: 0 differences from the one-digit guard) |
| K and K+1; leading zeros; B = 0 of every length; A < B; A = 0; 20-digit A; remainder 0; quotient 0 | correct (§1) |
| `hNull`: `1000/999=1r1`, `r` with inner zeros | correct (§1); pending forms keep the block count (§5) |
| one-digit B keeps the D55 decimal; `ss02` | yes (§1, §2: one-digit lines in the prototype = main in every pair) |
| one-digit and multi-digit on one line | correct (§1 multi lines, sweep lines `17/5= 1000/37= 22/7=`) |
| `1000/37+1=`, × or + neighbours, signs `-1000/37=` | no result in each case (`1000/37+1=`, `1+1000/37=`, `2*1000/37=`, `1000/37×2=`, `-1000/37=`, ` -1000/37=`, `5-1000/37=`), like main's one-digit lines |
| Strict | every check run on Strict too; Strict shows nothing in B1, B2 and the Firefox cut |
| LCD | cannot be built (B4); a patched harness build is correct |
| per-op cuts in every grid lookup, SEAL and REVEAL, on 2.6.4, 14.2.1 and 15.2.0, Regular and Strict, plain and `ss02` | 0 WRONG in 770,969 cuts (§5) |
| max_len on packed lines | K = 4: 0 blank, 0 WRONG; K = 8: blank from 8 widest divisions on 2.6.4 (B5) |
| CoreText growth with many divisions | ≤ 31.29×; blank only over 10,240 UTF-16 units (pre-existing) |
| a pending form that reads as a different number | none found (§5) |
| run splits in Firefox and WebKit (NBSP, ZWSP, SHY) | B1 (inside A only) |
| PDF text, copy-paste | exact (§9); PDFKit cosmetic (B7) |
| DirectWrite | **not tested** (no Windows machine in this round) |

## Reproduction

```
for K in 2 4 8; do for B in loose strict; do
  SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --boundary $B --div-digits $K --output-dir $DIR/K$K
done; done
export RT6B_FONTS=$DIR RT6B_SCRATCH=<scratch> \
       GLYPHCALC_ABORT_PROBES_DIR=<main checkout>/glyphcalc/tests/hb_versions/build/abort/bin
python3 research/artifacts/rt6b/attack_div.py glyphs misread context marks     # seconds
python3 research/artifacts/rt6b/attack_div.py arith --count 10000 --jobs 3      # ~1 min
python3 research/artifacts/rt6b/attack_div.py engines --count 2000 --jobs 3     # ~5 min
python3 research/artifacts/rt6b/attack_div.py sweep --jobs 3                    # 2.6.4, 14.2.1, 15.2.0, ~8 min
python3 research/artifacts/rt6b/attack_div.py sweep --versions 3.4.0,8.0.0,11.0.0
python3 research/artifacts/rt6b/attack_div.py forms expandcaps                  # needs the sweep's truncated fonts
RT6B_K=8 python3 research/artifacts/rt6b/attack_div.py forms lencap
RT6B_K=2 python3 research/artifacts/rt6b/attack_div.py forms
python3 research/artifacts/rt6b/attack_div.py lencap coretext lcd
<RT4 venv>/bin/python research/artifacts/rt6b/browser_div.py --browsers firefox   # then webkit
<RT4 venv>/bin/python research/artifacts/rt6b/pdf_div.py                          # and --main for the reference
```

The browser and PDF scripts copy the WOFF2 files to `research/artifacts/rt6b/work/` and a scratch folder. Neither is
committed.
