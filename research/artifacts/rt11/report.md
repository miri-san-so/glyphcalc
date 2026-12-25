# RT11: red team of the v3.4 row-ripple multiplication grid

Verdict: **SHIP**. No wrong visible product, no difference from v3.3, no fail-closed breach found.
Target: `release-v3.4` (1ca6d66), fonts Version 3.400. Baseline: tag `v3.3`. All figures MEASURED on this machine unless marked ESTIMATE.
Harness: `glyphcalc/tests/rt11_cases.py` (long, zero, random), `rt11_mixed.py`, `rt11_abort.py` (abort, share), `rt11_coretext.py`.
They reuse the helpers of the mulplan checker (`check_lib.py`, `check_abort.py`; path in `RT11_CHECK_DIR`). Every line is compared
on visible signature with v3.3, classified by the Oracle, and any digit-only result is compared with Python's exact product.

| # | Attack | Count | Result |
|---|---|---|---|
| 1a | Long operands: all length pairs 1..23 x 1..23, 15 adversarial pattern pairs (all 9s, 90 alternating, 1 then zeros, 10..01, 5s x 8s, 1s x 9s, 9..91, random), `*` and `×`, plain and ss02, Regular and Strict | 63,480 lines | 0 differences from v3.3, 0 wrong products, Oracle correct 63,480; 48,000 numeric results, 15,480 over-limit/dead |
| 1b | Leading zeros (1..21 zeros), zero operands, asymmetric | 5,040 lines | 0 differences, 0 wrong, Oracle 5,040/5,040 |
| 1c | Random lengths 1..23 with zero- and nine-heavy digit mixes | 160,000 lines | 0 differences, 0 wrong, Oracle 160,000/160,000 |
| 2 | Limits: over-limit operands (21+ digits, 1x21, 23x23) inside 1a/1c | 54,692 over-limit lines | all show dead/unchanged text per the Oracle, never a number |
| 3 | Mixed and chained lines: `2*3+4=`, `2*3*4=`, × beside ÷ + − / x, `=?`, several expressions per line, filler text, NBSP, newlines, decimals, 21-digit operands | 160,000 lines | 0 differences from v3.3, Oracle correct 160,000/160,000 on both fonts |
| 4 | Forced abort at every lookup (24 samples per lookup, all dense lookups), HarfBuzz 2.6.4, 3.4.0, 11.0.0, 14.2.1, 15.2.0, Regular and Strict, plain and ss02, 22-line adversarial corpus | 163,258 shapings | WRONG 0; correct 28,740, no_result 108,564, partial 6,392, pending 19,562; 0 problems (no pending before 15.2, decoders agree) |
| 5a | Op share, hill climb on digits (16 shapes incl. 3x11, 2x12, 1x20, 20x20) | 14.2.1: worst 36.62% Regular / 36.61% Strict on `999×99999999999=` (v3.3: 36.97%). 2.6.4: 8.50% / 8.30% | the climb found nothing above the all-9s line; packed copies and prefixes are lower (35.5% for two, 32.6% with a leading `x `) |
| 5b | Sanitizer subtables per walk (budget 2,048) | Regular 2,001, Strict 2,002, LCD 2,001 (stats.json, same GSUB as Regular) | 8 full walks fit, 12.2% of the 16,384 cap (measure_sanitizer_budget.py, Regular and Strict) |
| 5c | Glyph growth, HarfBuzz output / input | worst 21.87x (`1×11111111111111111111=`) | same as v3.3 grid (glyph counts are unchanged) |
| 6 | CoreText, file-URL loading: test_coretext.py Regular and Strict (3,580 lines each) plus 3,872 adversarial long lines per style | 11,032 lines | Oracle 3,580/3,580 twice; glyph streams identical to HarfBuzz 3,571/3,571; adversarial 0 oracle mismatches, 0 engine mismatches, 0 wrong products (3,200 numeric each). Worst growth 63.2x Regular (`1/10=`, division, limit 64x; `*` and `×` 21.25x), 52.8x Strict |
| 7 | Strict vs Regular around × and * | all of the above run in both styles, Strict behind `=` | 0 differences |
| 8 | LCD GSUB vs Regular | GSUB md5 0f655a5c173143066f3293eaf0ce619f on both (326,302 B); GDEF, cmap, hmtx, glyf also identical to Regular | PASS |

Notes
- Partial results in the abort sweep are the existing fail-closed class (some expressions of a multi-expression line finished, the rest not); none showed a wrong number.
- Not covered (ESTIMATE of risk: low): Windows DirectWrite, HarfBuzz 8.0.0 and 12.x probes (8.0.0 probe exists but is not in check_abort's list), the full `--full` budget sweep of the abort corpus, `test_coverage`.
- The sanitizer measurement for LCD was not run separately; its GSUB is byte-identical to Regular's.

Findings: none.
