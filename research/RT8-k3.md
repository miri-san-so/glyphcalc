# RT8: red team of the v3.1 K = 3 candidate (three-digit divisors, grid trims, GSUB compaction)

- **Target:** `/private/tmp/claude-501/s/017868631822/scratchpad/v30t3c/GlyphCalcK3-{Regular,Strict,LCD}.ttf`
  (and `.woff2`, `.display.json`). They were built on the `v3.0` tag with `--div-digits 3 --div-trim --compact-gsub all`.
  - 4,126 glyphs and 164 lookups.
  - 1,990 subtables (Strict: 1,991).
  - The LCD GSUB is byte-identical to Regular's (md5 `cd89af0225…`).
  - The shipped v3.1 differs only in the post names, so every shaping result below carries over. The PDF text layer was
    checked on these names, not on the shared `uniXXXX` names.
- **Reference:** the released v3.0 fonts (main checkout, `glyphcalc/fonts`, display maps in `glyphcalc/build`).
- **Branch:** `rt8-k3`, from `origin/v3-compact` (44317e3).
  - Report only; nothing under `glyphcalc/` changed.
  - Scripts and results are in `research/artifacts/rt8/`.
  - `rt6b_*.py` and `rt7_*.py` are copies of RT6-B's and RT7's attack scripts. `rt8lib.py` is RT7's `rt7lib` pointed at
    K3 and v3.0.
- **Engines:**
  - uharfbuzz 15.0, in process;
  - rt4probe HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0, fresh buffer per case;
  - CoreText through `ctbatch` (macOS 14.6);
  - Chrome 159, Firefox 144 and WebKit 26 (Playwright 1.57, RT4 venv);
  - Chrome, WebKit and Firefox print-to-PDF.
- **Judging:**
  - `test_abort_engines.Judge` decodes the result two ways, by display map and by glyph outlines. It classifies against
    the K-aware testlib Oracle: WRONG, pending, and the `=?` states MISLEADING and FALSE_MARK.
  - The arithmetic has an independent check. `arith_rt8.py` and `exhaust_rt8.py` compute the expected display with
    `fractions.Fraction` and their own long division (remainder-cycle detection), not with the Oracle.
- **Limits kept:**
  - at most 3 busy processes;
  - peak RSS under 1 GB;
  - `run_all.sh` not run;
  - no pkill or killall.
  - A browser and PDF sub-run was delegated to a helper agent; its scripts are `browser_rt8.py`, `pdf_rt8.py` and
    `pdf_check_rt8.py`.

Notation: `⟦…⟧` is a drawn result, `⍰` the `?` of a `=?`, and `▮` a pending block.

## 1. Findings (most severe first)

No WRONG and no FALSE_MARK were found. Every result shown was the exact value, with the bar only over the true repetend
and `…` on every cut decimal. One MISLEADING (a doc gap, the same as v3.0) and one MISREAD class (the D61 rule reaching
three-digit denominators) are the most severe findings. The rest are cosmetic or doc issues.

| # | Severity | Engine | Repro | Shown | Should show | v3.0 |
|---|---|---|---|---|---|---|
| K1 | **MISREAD** (policy reach) | all | Regular `1/128= inch`, `87/100=good`, `12/365=`, `p. 12/365=`, `score 101/120=`, `640/480=`, `1/250=`, `3/125=`; Strict after a space or `=` | `1/128=⟦0.0078125⟧ inch`, `87/100=⟦0.87⟧good`, `12/365=⟦0.03287671…⟧` | product decision (D61 covers `12/25=`; nothing documents 3-digit denominators) | none of these compute (B too long) |
| K2 | **MISREAD, borderline** | all | `2024/365=`, `12/024=` | `⟦5.54520547…⟧`, `⟦0.5⟧` | a year-first or zero-padded-year form; neither is a date format, and no real date-with-year form computes (24 tested) | do not compute |
| K3 | **MISLEADING (doc gap)** | all | `5/0007=`, `1/7777=` (B over K) | bare `=` | README l. 292 says an operand over its limit shows `=?`; the Oracle and v3-qmark-v2 §119 say bare `=`. The README's `=?` gap list names only A over 20 digits | the same for `5/007=`, `1/777=` |
| K4 | COSMETIC / DOC (fail-closed) | HarfBuzz 2.6.4 | `12345678901234567890/77=` × n on one line, space-separated | at n = 10, 15, 22–23, 33–34, 49–52, 73–78: no result, every `=` drawn `=?`. Every other n up to 80 is correct | v3.0 computes all 80 | v3.0: 80/80 correct (regression on 2.6.4 only) |
| K5 | COSMETIC (pre-existing class, wider) | WebKit 26 | `12/345= 6`, `1/77= 1/7777=`, `2+2= 1/7777=` | drawn as in HarfBuzz (no result), but laid out at the per-word width: 20 cells for 9 drawn, a trailing blank of 11 cells | 9 cells | the same class: `1/77= 1/777=` 20 for 12, `2+2= 5` 7 for 6 |
| K6 | COSMETIC (documented) | 2.6.4 | `1/10=` × n, `1/97=` × n | blank (`=?`) from 26 copies | — | from 28 copies |
| K7 | COSMETIC (pre-existing, RT6-B B6) | 2.6.4 | `1000`+CGJ+`/373=`, `1000/`+VS16+`373=` | the correct `⟦2.68096514…⟧` (2.6.4 skips CGJ and VS16) | no result (Oracle) | the same with `1000/37=` |
| K8 | DOC | — | growth | 63.2× is reached by every one-digit A over a two-digit B (`9/99=`, 316 glyphs, 5 characters), not only `1/10=`. Two-digit divisions grew from 59.6× to 63.2× because B is now padded to K = 3 | — | 59.6× |

### K1. Three-digit denominators compute where text has `=` right after a fraction (MISREAD, policy reach)

- **Reproduce:** `python3 research/artifacts/rt8/misread_rt8.py` (`results/misread.{json,log}`).
  - 163 hand-written slash lines in Regular, each as typed and after `x `.
  - Strict as typed, after a space, after `= ` and after `=`.
  - Kinds: dates without a year (8), dates with a year (24), and 131 others: times, ratios, scores, page ranges, paths,
    URLs, fractions in prose, shutter speeds, resolutions, look-alike slashes, signs, written answers, `…`, NBSP and ZWSP.
- **What computes:**
  - Regular: 136 of 326 lines, 110 of them new against v3.0.
  - Strict: 232 of 652, 190 new.
  - Every computing line matches the Oracle; there are 0 Oracle mismatches.
- **New in Regular (and in Strict after a space or `=`):**
  - fractions in prose: `1/128= inch` → `0.0078125`, `3/128=in`, `1/128=`+NBSP+`in`, `3/125=` → `0.024`, `100/200=`;
  - scores and percentages: `87/100=good` → `0.87good`, `score: 87/100=`, `score 101/120=` → `0.8416̅`, `33/100=`,
    `16/100=`, `12/100=`, `3/100=Q`;
  - day-of-year and page-style lines: `12/365=`, `p. 12/365=`, `pp. 12/365=`, `page 12/365=`, `day 12/365=`, `24/365=`,
    `52/365=`, `100/365=` → `0.2̅7̅3̅9̅7̅2̅6̅0̅`;
  - camera and screen: `1/125=s`, `1/250=`, `1/500=`, `ISO 100/125=`, `640/480=` → `1.3̅`, `1080/720=`;
  - rooms and labels: `Room 12/345=`, `Apt 4/123=` → `0.0̅3̅2̅5̅2̅`, `ext 12/345=`, `km 123/456=`, `№12/345=`, `bit 128/256=`,
    `BP 120/180=`, `rate 120/180=`;
  - text right after `=`: `12/345=a`, `=]`, `=>`, `=<`, `=-`, `=.`, `=,`, `=—`, `=?`, and `=…`
    (`12/345=⟦0.03478260…⟧…`: the typed `…` follows the underlined cut marker);
  - zeros: `0/123=` → `0`, `00/000=` → `E`.
- **Not computing (both releases):**
  - every date with a year: `12/25/2024=`, `2024/12/25=`, `12/25/24=`, `1/1/25=`, `12/2024=`, `9/11/2001=`, `24/7/365=`,
    `FY2024 12/365=`, `2024 12/25=`, `12/25 2024=`;
  - every URL and path (`http://x.com/12/345=`, `/usr/lib/128=`, `C:\dir\12/345=`, `./12/345=`, `?id=12/345=`);
  - `12:30/100=`, `1.0/125=`, `1,000/125=`, `1 000/125=`, `1'000/125=`, `-12/345=`, `$12/345=`, `#12/345=`, `12%/345=`,
    `12/345%=`, `(12/365=)`, `"12/365="`, `x=12/365=` (Regular), `1/1000=`, `1/0100=`, `1920/1080=`;
  - look-alike slashes (`⁄`, `∕`, `／`), `12 ÷ 345 =`, `12/365 =`, `12 /365=`, `12/ 365=`;
  - written answers (`12/345=6`, `12/345=6/7`, `555/123=4567`, `12/345=`+ZWSP+`5`, `12/345=`+NBSP+`5`, `12/345= –5`,
    `12/345=…5`, `12/365=0.03`, `12/365= 0.03`).
- **Verdict:**
  - Nothing computes that the v3.0 rule would not compute with a short enough divisor; this is the RT6-B B3 rule
    (decided in D61) applied to B up to 999. The documented examples are dates. The new reach is fractions, scores and
    ratios with a 3-digit second part, and the README's sentence "Divisors of three or more digits are not built" turns
    false.
  - Product decision: accept the reach as D61 did, and update the README misread list. The two borderline year forms
    (K2) need the same decision.

### K3. B over K digits shows a bare `=` (MISLEADING, doc gap, same as v3.0)

- `5/0007=`, `5/0000=` and `1/7777=` draw nothing after a plain `=`, as `5/007=` does in v3.0.
  - The Oracle and v3-qmark-v2 §5 (table line 119: "÷ by two or more digits: not a v2.1 expression ... bare `=`") treat
    it as a non-expression, so the sweeps count no MISLEADING.
  - The README says (l. 292) "an expression that gets no result (an operand over its limit, ...) shows `=?`". Its gap
    list (l. 252) names only "× / ÷ with A over 20 digits".
- **Fix:** add "÷ with B over three digits" to the gap list, or draw `=?`. CONFIRM already sees `kdT` tags on B, so
  this is a design question for v3.1, not a regression.

### K4. HarfBuzz 2.6.4 packed lines of long-dividend divisions: blank in windows, not beyond a threshold

- **Reproduce:** `python3 research/artifacts/rt8/limits_rt8.py packed` (`results/limits-packed-k3.json`), and the v3.0
  control `--release v30 --versions 2.6.4`.
- **Method:** n = 1..80 copies per line, six engines, Regular and Strict, plain and ss02, judged per line.
- **Not correct on 2.6.4, Regular, plain:**

  | Line | K3 | v3.0 |
  |---|---|---|
  | `12345678901234567890/77=` × n | n ∈ {10, 15, 22–23, 33–34, 49–52, 73–78} (16 of 80) | 0 of 80 |
  | `12345678901234567890/373=` × n | n ∈ {22, 33, 49–50, 73–75} (7 of 80) | 0 of 80 (it does not compute: B too long) |
  | `99999999999999999999/999=` × n | 7 of 80 | 0 of 80 |
  | `1/10=`, `1/97=` × n | n ≥ 26 | n ≥ 28 |
  | `1000/373=` × n | from 21 (36 of 80) | — |

  - The bad n are no-result lines with every `=` drawn `=?`. There were 0 WRONG and 0 `=?` failures in every packed
    row on every engine.
  - 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0: all 80 copies correct for every line.
  - Strict: `12345678901234567890/373=` is correct for all 80; `/77` first fails at 22.
- **Why "windows":**
  - The cap 2.6.4 applies is not a fixed multiple of the input.
  - `…/77=` × 11 (274 characters) succeeds with 9,547 glyphs, while × 10 (249 characters, about 8,680 glyphs) fails.
  - It depends on where the buffer's growth crosses its allocation, so more copies can be fine again.
- **Doc fix:** v3-compact §2.2 says "copies before the first blank: 10", which is right. Its risk 4 ("a line of 10 or
  more twenty-digit divisions ... is blank on 2.6.4") is not: most longer lines compute. Say "some line lengths from
  10 copies on" and keep the fail-closed verdict.
- The 2.6.4 regression against v3.0 for 20-digit dividends by two digits is real, but fail-closed and 2.x-only.

### K5. WebKit lays out a line at its per-word width (cosmetic, pre-existing class)

- The helper agent found v3.0's `1/7= 1/77= 1/777=` 33 cells wide in WebKit against 17 drawn (`webkit-Regular-v30.png`).
- **Cause:**
  - uharfbuzz and CoreText agree on the whole line (`1/7=` and `1/77=` show nothing, because the right guard sees
    `1/777=` as a written answer when B is too long).
  - WebKit draws that run, but sizes the line from words shaped one at a time.
  - Each word that computes alone (`1/7=`) adds its result's width as blank space at the end.
- **K3 instances:**
  - `12/345= 6`: 20 cells laid out for 9 drawn;
  - `1/77= 1/7777=`: 21 for 13;
  - `1/7= 1/7777= end`: 24 for 16;
  - `2+2= 1/7777=`: 13 for 12;
  - `2+2= 5`: 7 for 6, in v3.0 too.
- **Reproduce:** `<RT4 venv>/bin/python research/artifacts/rt8/webkit_gap_rt8.py` (screenshot `results/browser/wordgap-webkit.png`).
  - No digit is drawn in the gap.
  - Chrome and Firefox measure the drawn width.
- Three-digit divisions only widen the blank, to the width of a cut result (11 cells). Selection and caret positions will
  be off by the same amount.

### K6–K8

- **K6:** two-digit divisions are heavier at K = 3 (B is padded to 3).
  - The 2.6.4 packed limit for `1/10=` and `1/97=` drops from 28 to 26.
  - The worst growth of a two-digit division rises from 59.6× to 63.2×.
  - v3-compact reports both (+35% time). This red team confirmed the numbers.
- **K7:** 2.6.4 skips CGJ and VS16 between digits and operators.
  - It shows the correct result where newer engines show nothing.
  - 20 + 19 Regular and 25 + 25 Strict rows in `marks.json`.
  - The same class as RT6-B B6.
- **K8 (growth):**
  - `limits_rt8.py growth` shapes every A of 0–9, 00, 10, 99 and three 20-digit forms over every B of 1..999 (and
    zero-padded 01..099), plain and ss02.
  - The worst growth is **63.2× in Regular and LCD and 52.83× in Strict**, exactly the claim.
  - It is reached by every one-digit A over any two-digit B (316 glyphs), not only by `1/10=`.

## 2. What held (counts, method; samples, never exhaustive unless stated)

| Check | Method | Count | Result |
|---|---|---|---|
| Arithmetic edges (focus 1) | `arith_rt8.py`: every B 100..999 × 3 A; 26 B edges (`100`, `999`, `007`, `070`, `000`, `00`, `0`, `01`, …) × 21 A (0, 1, 20 digits, 21 digits, leading zeros); 4-digit B; random A of each length 1..21 over random 3-digit and zero-padded B; pre-period + period = 7, 8, 9, 10 (both sides of the bar/cut boundary); B longer than A; 3,000 random. `/` and `÷`, plain and ss02, Regular, Strict, LCD | 90,036 shapings | **0 mismatches** against Fraction; the Oracle agreed with the Fraction script on every line |
| All 1–2 digit A × all 3-digit B | `exhaust_rt8.py`: A ∈ 0..9, 00..99 (110), B ∈ 000..999 (1,000), plain and ss02 | 440,000 (Regular + Strict) | **0 mismatches**; this sub-space is exhaustive, the font is not |
| ss01 (beads) | 1,500 random grid divisions × 2 styles × (ss01, ss01+ss02) | 6,000 | 0 mismatches |
| Edge facts | `5/007=0.7̅1̅4̅2̅8̅5̅`, `5/0007=` nothing, `5/000=E`, `00/000=E`, `0/123=0`, `1/256=0.00390625`, `100/999=0.1̅0̅0̅`, `1/998=0.00100200…`, `99999999999999999999/999=100100100100100100.0̅9̅9̅`, 21-digit A nothing | — | as specified |
| Per-op cuts (focus 2) | `sweep_rt8.py`: 45 lines (39 single + 6 packed: A of 1–4, 8–10, 18–21 digits over `373`; B = 007, 000, 0007, 998, 256, 999, 100, 17, 119, 101, 128, 365, 125, 1234; ÷; written answers). Every op of PAD_OPERANDS (the nested KDIV_UNPAD_A call), PAD, all 18 KDIV_* lookups, SEAL, REVEAL, REVEAL_EQ, capped at 60 evenly spaced budgets per lookup and line; 6 budgets in every other lookup. 2.6.4, 3.4.0, 14.2.1, 15.2.0 × Regular, Strict × plain, ss02 | 323,198 cuts | **0 WRONG, 0 MISLEADING, 0 FALSE_MARK**, 0 decoder disagreements. Pending only on 15.2.0 (8,439, each blocks followed by the true tail). Bare-`=` gaps only in GLUE, TAG, CONFIRM (documented). On 2.6.4 and 3.4.0 only PAD_OPERANDS (182 cuts) and SEAL charge ops (RT6-B B8). 14.2.1: KDIV cuts 2,820–8,520 per lookup, PAD_OPERANDS 1,340; 15.2.0 also KDIV_EXPAND 1,073 and PAD 196 |
| max_len stops | `sweep_rt8.py --maxlen --stride 2`, the same lines, 2.6.4, 14.2.1, 15.2.0 × styles × features | 115,575 | 0 WRONG, 0 pending, 0 `=?` failures |
| Left context of a trimmed grid (the KDIV_COPY null fill) | `context_rt8.py`: 4,000 random lines per style, each 1–3 left contexts (sums, products incl. 19–21-digit A, divisions by 1/2/3/4 digits, over-limit, decimals, chains, written answers, bare digit runs, prose) + separator (none, space, NBSP, tab, `= `, `x`, …) + a grid division with \|A\| = 1..6 and B of 2 or 3 digits, sometimes a right context. uharfbuzz, 2.6.4, 14.2.1, 15.2.0, plain and ss02 | 64,000 | **all correct**, 0 `=?` failures |
| Every cmap character left of A | `leftchar_rt8.py`: 804 characters (cmap + 7 uncovered) × 5 templates (`c5/373=`, `c 5/373=`, `cc12/373=`, `1+1=c5/373=`, `c=5/373=`), uharfbuzz, 2.6.4, 14.2.1, 15.2.0 | 32,160 | computes exactly when v3.0 computes the same line with a 2-digit B (0 differences). The 445 Regular and 6 Strict "WRONG" judgements are decoder artifacts on a line-initial combining mark and U+0344 (no result is drawn); v3.0's control gives the identical 445 and 6 |
| Marks and ignorables inside 3-digit divisions | `marks_rt8.py`: 37 inserts (RT6-B's 22, VS16+keycap, TAG SPACE/ONE/a, CANCEL TAG, LANGUAGE TAG, FVS1–4, MVS, HANGUL FILLER, `…`, U+2061/2062) at every position of 6 bases, uharfbuzz, 2.6.4, 14.2.1, 15.2.0 | 22,200 | computing is identical to the 2-digit control on K3 and on v3.0 on every engine (0 new-class rows). WRONG only the decoder artifact above and K7 |
| Compaction: + − × and everything else against v3.0 (focus 3) | `diff_rt8.py`: RT7 fuzz groups (tier, prose, template, emoji, guard, carry; 600 each), RT7 keycap and hidden-ignorable (F1) insertions, `test_abort_engines` corpus (guards, `=?` lines), 44 mixed lines (division next to + − × and in chains). uharfbuzz, 2.6.4, 3.4.0, 14.2.1, 15.2.0 × plain, ss02 | 147,530 comparisons (7,386 + 7,367 lines × 10) | **0 unexplained differences**. 60 expected: 6 lines whose 3-digit division now computes (e.g. v3.0's `1+1= 1/777=` guards `1+1=`, K3 computes both) |
| Packed lines on 3.4.0–15.2.0 | `limits_rt8.py packed`, 8 bodies × 1..80 copies + 4 mixed lines | 5 engines × 4 | all correct |
| CoreText | `limits_rt8.py coretext`: 5 bodies × 1–160 copies (up to 63.2×, 60,000+ glyphs per line) + 3 near-10,240-unit lines | 86 | 84 equal the Oracle. The 2 misses are lines over 10,240 UTF-16 units (no GSUB, documented, host rule 5). CoreText equals uharfbuzz on the right-guard lines of K5 |
| Sanitizer | static count: 1,990 / 1,991 subtables (8 walks by ⌊16,384 / n⌋). GSUB was live on every rt4probe version in every run above | — | holds. `measure_sanitizer_budget.py` was not re-run (stopped to keep to 3 processes); v3-compact measured 12.15% |
| Browsers (helper) | `browser_rt8.py`: 560 rows per browser (main lines, a packed 10 × `1000/373=` line, ss02, and NBSP / ZWSP / SHY / ZWJ / WJ / VS16 at every position of `1000/373=` and the 2-digit control), K3 and v3.0, Chrome 159, Firefox 144, WebKit 26 | 1,680 | whole lines: 128/128 per browser for K3. Run splits inside A compute the piece after the split (`1`+ZWSP+`000/373=` → `000/373=⟦0⟧`, the RT6-B B1 / RT7 F3 class) at exactly the positions where the 2-digit control does; nothing computes after a split in B or after `=`; Strict computes nothing after any split |
| PDF text (helper) | Chrome, WebKit, Firefox print-to-PDF of 39 lines per style, order-free check | 234 | Chrome: 39/39 exact per style. WebKit and Firefox drop only invisible splitters (the same counts as v3.0). No result, bar, `…` or `?` leaked into the text layer |

## 3. Notes on method

- **Expected display (option (c)):**
  - B = 0 gives `E`.
  - An exact quotient shows the integer.
  - A one-digit B shows the exact barred decimal.
  - A 2–3-digit B (leading zeros count) shows the barred decimal when pre-period + period ≤ 8, otherwise 8 truncated
    digits and `…`.
  - ss02 shows `qrR`.
  - A longer than 20 digits or B longer than 3 digits shows nothing.
- **Decoder artifacts:**
  - A combining mark at the start of a line, and U+0344 (which decomposes into two marks), make the display decoder
    repeat the next character (`́5/373=` reads `55/373=`). The Judge then calls the line WRONG, although no result
    glyph is drawn.
  - The same lines give the same counts on v3.0, so they are not counted as findings. A test author may want to fix the
    decoder.
- **Cut coverage:**
  - Per-op cuts were capped at 60 evenly spaced budgets per lookup and line. The longer KDIV lookups on 14.2.1 and
    15.2.0 were therefore sampled, not swept op by op.
  - RT6-B and v3-compact ran the dense sweeps on the shipped corpora (185,601 cuts per style there).
- **Not covered:**
  - DirectWrite;
  - real Safari (WebKit here is Playwright's);
  - the D59 proof model;
  - the shared-name v3.1 build itself, for the PDF text layer of Quartz-made PDFs (WebKit and Firefox), which reads the
    post names.
