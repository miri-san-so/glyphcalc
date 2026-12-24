# RT9: red team of B0 (`--grid-order frequency`, the v3.2 subtable reorder)

- **Target:** grid-b's final code, `origin/grid-b` at `0c43ad1`, merged into this branch (`rt9-order`). It reorders
  two lookups:
  - KDIV_CASCADE (lookup 127): its 19 (op, carry) tag groups and its digit order, by measured frequency;
  - KDIV_FREAD (lookup 141, commit `17bf689`): each fraction rod tries its hidden rule first.
- **Fonts:** built with `SOURCE_DATE_EPOCH=1798000000 python3 src/build_font.py --grid-order frequency
  --variant-name B0 --output-dir …` (the build refuses a non-default order without a variant name).
  - **B0 final:** scratchpad `rt9/b0f/GlyphCalcB0-{Regular,Strict,LCD}.ttf`.
  - **B0 CASCADE-only:** scratchpad `rt9/b0/…`, built from `361a0e7` before the FREAD commit. Results on it are labelled
    *CASCADE-only* below and in `results/*-cascadeonly*`.
  - **Shipped-name build of the final code:** `constants.DEFAULT_GRID_ORDER` set to frequency in process (no code
    change), to check the size claims. Its GSUB is byte-identical to the variant's.
- **Reference:** v3.1 from tag `v3.1` (`5ef173b`, `glyphcalc/fonts`, display maps in `glyphcalc/build`).
  - A control build of `361a0e7` with `--grid-order v31 --variant-name B0` has a GSUB byte-identical to v3.1's. So the
    variant name changes only `name`, `head` and the WOFF2.
- **Engines:**
  - uharfbuzz 0.57 (HarfBuzz 15.0), in process;
  - rt4probe and hbshape HarfBuzz 2.6.4, 3.4.0, 11.0.0, 14.2.1 and 15.2.0, symlinked from the main checkout;
  - CoreText (ctbatch, macOS 14.6);
  - Chrome 159, Firefox 144 and WebKit 26 (Playwright 1.57).
- **Limits kept:**
  - report only, with nothing under `glyphcalc/` changed;
  - at most 4 busy processes;
  - `run_all.sh` not run, and no pkill.
- **Helpers:** the abort sweeps were delegated to two helper agents, which ran RT8's scripts and the tests on both
  fonts.
- **Scripts:** in `research/artifacts/rt9/`, with results in `research/artifacts/rt9/results/`. The `*_rt8.py` and
  `rt8lib.py` files are RT8's scripts. They are pointed at B0 (release `k3`) and v3.1 (release `v30`) through
  `RT8_K3_DIR` / `RT8_V30_DIR`.

## Verdict: SHIP (with the two DOC notes O1 and O2)

B0 is a pure reorder of KDIV_CASCADE and KDIV_FREAD, and every inverted pair of subtables is disjoint (a static
proof, with a negative control). The glyph streams are identical after every rlig prefix, the op costs are identical,
and the cut sweeps agree field by field with v3.1. No line was found to be slower, and the speed claim holds for the
short divisions it names.

## 1. Findings

No WRONG, MISLEADING or FALSE_MARK was found. No MISREAD is new: every reader-visible output and every intermediate
glyph stream equals v3.1's. The findings are about the claims.

| # | Severity | Engine | Repro | Observed | Claim |
|---|---|---|---|---|---|
| O1 | DOC | all | `12345678901234567890/999=`, `speed_rt9.py` | A 20-digit dividend over a 3-digit divisor gains only 27.6% on uharfbuzz (2,797 → 2,025 µs). On the probes it gains 26.8% (2.6.4) and 13.5% (14.2.1). | grid-b.md §1 / §6: "three-digit divisions are 33 to 43% faster than on v3.1". That holds for the short lines it measured (`1000/123=`, `1/128=`, `999/999=`; here −34% to −46%), not for long dividends. Say "short dividends" or give the 20-digit figure. |
| O2 | DOC (methodological) | 14.2.1 / 2.6.4 probes | `speed_rt9.py --probes` | Process-level probe timing on the shared machine is noisy: the control lines that touch neither reordered lookup moved by up to +22% (`1/7=` on 14.2.1) and −8% (2.6.4). | None. The probe speed-ups below are direction only; the uharfbuzz in-process figures are the measurement. |
| O3 | DOC (resolved) | — | `361a0e7` | At the first B0 commit, `constants.py`, the `--grid-order` help and the docstrings cited `research/grid-b.md`, which did not exist on any branch. | `d924306` added it; at `0c43ad1` the reference resolves. Nothing to do if `361a0e7` is never shipped alone. |

## 2. What held (with counts)

Results marked *CASCADE-only* were measured on `361a0e7`; everything else on the final `0c43ad1` build.

| # | Attack | Result |
|---|---|---|
| H1 | **Static exclusivity** (`static_exclusive.py`) | Two lookups differ from v3.1, KDIV_CASCADE (127) and KDIV_FREAD (141); the other 162 lookups are byte-identical. Each holds the same multiset of subtables as v3.1, so only the order changed. **CASCADE:** 400 subtables, 369 moved, 79,800 pairs, of which 11,901 are inverted by the reorder; all 11,901 are disjoint at some backtrack, input or lookahead position. No ignored glyphs (flag 0). The 90 pairs that do overlap (a row-1 digit rule and its no-lookahead fallback) keep their order. **FREAD:** 171 subtables, 168 moved, 14,535 pairs, 160 inverted, all 160 disjoint, after removing the 765 glyphs the lookup ignores (IgnoreLigatures plus its mark filtering set). The 170 overlapping pairs keep their order. The result is the same for Regular, Strict and LCD: **0 CONFLICT, 0 benign overlaps.** Under first-match semantics this proves that both fonts substitute identically at every position for every input. **Negative control** (`negative_control.py`): swapping one overlapping CASCADE pair gives 9 CONFLICT pairs; swapping one disjoint pair gives 0. |
| H2 | **Dynamic streams** (`dynamic_streams.py`) | The (glyph ID, cluster) stream after every rlig prefix, on uharfbuzz. **Final, prefixes 25..48** (the stream entering CASCADE and every later prefix; the earlier prefixes run byte-identical lookups): Regular 6,234 and Strict 6,234 line × feature configurations, 299,232 shapes each, **0 differing**. **Final, all 49 prefixes:** Regular 1,494 and Strict 1,494 configurations, 146,412 shapes each, **0 differing**. *CASCADE-only:* the same four runs, 0 differing. The corpus covers plain, ss01 and ss02: 400 random A (1–20 digits) / B (1–3 digits); 77 leading-zero B and A; 35 over-limit B, 21-digit A and /0; 12 prose; 5 packed; RT8's div3 / div3pack / packed lines; and 1,500 sampled from `arith_rt8`'s edge and near-limit pairs. **Positive control:** the swapped font of H1 differs on 111 of 774 configurations, from prefix 26 (the first after CASCADE) on. |
| H3 | **Per-op cut sweep** (RT8's `sweep_rt8.py`, groups div3 and div3pack, dense KDIV_*, Regular and Strict, plain and ss02) | On 2.6.4, 3.4.0, 11.0.0, 14.2.1 and 15.2.0: **693,660 cut shapings per font**, WRONG 0, MISLEADING 0, FALSE_MARK 0, decoder_disagree 0. Pending appears only on 15.2.0 (12,989). The sweep JSONs of B0 final, *CASCADE-only* B0 and v3.1 are **identical field by field**, including the per-lookup shape and state counts. Wall time: 1,164 s for v3.1, 1,550 s for B0 (under load). |
| H4 | **Forced-abort engines** (`test_abort_engines.py`, whole corpus: 78 lines, 32 of them divisions) | **Regular**, v3.1 / *CASCADE-only* / final, identical counts: on 2.6.4, 3.4.0 and 11.0.0, 7,682 cut shapings each; on 14.2.1, 43,812; on 15.2.0, 55,624 (13,862 pending); WRONG 0 everywhere. **Strict**, *CASCADE-only* only: 8,102 / 46,773 / 59,163 cut shapings, WRONG 0, pending only on 15.2.0 (15,334). |
| H5 | **Op counts** (grid-b's claim) | `cost` and `prefix_costs` of every line on 2.6.4, 3.4.0, 11.0.0, 14.2.1 and 15.2.0 (Regular; 78 lines, and 37 with ss02) are identical for v3.1, *CASCADE-only* and final. The claim holds, because HarfBuzz charges per glyph and lookup. |
| H6 | **HarfBuzz 14.2.1 worst op share** (`measure_div_v2.py --sections ops --random 200`) | v3.1 28.908% and B0 final 28.908%, on the same line (`00000000000/473=`). The other versions are identical too: 8.0.0 / 11.0.0 0.725%, 15.2.0 3.244%. |
| H7 | **Sanitizer budget** (`measure_sanitizer_budget.py`, Regular, final) | 8 full walks, 1,990 subtables per walk (12.15% of the cap), GSUB 317,464 B, the same as v3.1's 8. |
| H8 | **2.6.4 packed long divisions** (`packed_264_rt9.py`) | n = 1..80 copies of `12345678901234567890/77=`, `1/97=`, `1000/37=`, `1000/373=` and `12345678901234567890/373=` on one line, through hbshape-2.6.4: all 400 lines give the **same status and glyph stream** on v3.1 and B0 final. So the fail-closed windows (n = 10, 15, 22–23, 33–34, …) do not move. |
| H9 | **CoreText** (`test_coretext.py`, B0 final and v3.1, Regular and Strict) | Oracle 3,580 / 3,580 per style. Glyph streams equal HarfBuzz's on 3,571 / 3,571. `=?` marks 646 / 646 (Regular) and 246 / 246 (Strict). Worst growth 63.2× (Regular) and 52.83× (Strict), the same as v3.1. |
| H10 | **Browsers** (RT8's `browser_rt8.py`, 560 rows: main, ss02, packed ×10, and split at NBSP / ZWSP / SHY / ZWJ / WJ / VS16) | Chrome 159, Firefox 144 and WebKit 26 give the same tallies for B0 final and v3.1. Every recorded row pairs with equal width and verdict (`browser_pair_rt9.py`: 44 / 98 / 128 pairs, 0 differing). The "unexplained" split rows in Chrome (15 Regular / 13 Strict) and Firefox (13 / 13) are the same on both fonts, so they predate B0. *CASCADE-only:* the same. |
| H11 | **Claims about size** | Glyph order and every table except `name` / `head` / `GSUB` are identical. Subtables are 1,990 (Strict 1,991) and the GSUB is 317,464 / 320,470 B, both as in v3.1. The shipped-name build of the final code has WOFF2 sizes of 59,756 / 60,152 / 60,244 B, which is **+36 / +244 / +536 B**, as claimed. Its TTF sizes equal v3.1's. |
| H12 | **Speed** (`speed_rt9.py`, uharfbuzz 0.57, 301 interleaved rounds, median µs, v3.1 → B0 final) | `1000/37=` 1,075 → 628 (−41.6%); `1/97=` 904 → 631 (−30.2%); `17/50=` 894 → 444 (−50.3%); `1000/123=` 1,129 → 610 (−45.9%); `1/128=` 865 → 568 (−34.4%); `999/999=` 1,049 → 697 (−33.6%); `12345678901234567890/999=` 2,797 → 2,025 (−27.6%). The controls `1/7=`, `129+871=` and `512*512=` change by 0.0 / 0.0 / +0.1%. *CASCADE-only:* −22.5% to −41.8% on the six lines. **Probes** (batch difference, noisy; see O2): 2.6.4 −24% to −48%, 14.2.1 −23% to −51% on the six. **No line is slower:** the CASCADE subtable-try simulation (`tries_rt9.py`, *CASCADE-only*, 3,012 lines) reproduces HarfBuzz's output on every line (0 mismatches). B0 needs fewer or equal tries on every line, 0.78–0.92 of v3.1's on the 2,019 grid lines. |


## 3. What was not covered

- **v3.1 Strict forced-abort engines** and **B0-final Strict forced-abort engines** did not finish in time (the helper
  stopped the first so the final build could run, and the second was still running at the deadline). Strict is
  covered by the per-op sweep (H3), the dynamic streams (H2) and the static proof (H1). The *CASCADE-only* Strict
  engines run is complete (H4).
- **`test_abort_safety.py`** (the uharfbuzz burner-pass sweep) was not run on either font. The static proof (H1) and
  the identical op costs (H5) cover it: the burner passes cut on the same glyph and lookup with the same streams.
- **HarfBuzz 8.0.0:** only the op-share check (H6) ran on it. Op costs (H5) and forced aborts (H4) were checked on the
  other five versions.
- **LCD:** checked statically (H1) and by its byte-identical GSUB; it was not shaped separately.
- **Exhaustive A, B in 0..999** (grid-b's 2,000,000 / 2,000,000) was not re-run. It follows from H1 together with
  v3.1's own exhaustive results, since B0 substitutes identically to v3.1 for every input.
- **The tries simulation** covers CASCADE on the *CASCADE-only* build. FREAD's order is checked only by timing (H12).
- **PDF / print paths and DirectWrite** were not run.
- **Speed** was measured on a shared machine (2 to 4 busy processes); only the interleaved ratios mean anything.


## 4. Reproduce

All commands run from the repo root unless noted. `W=/private/tmp/claude-501/s/017868631822/scratchpad/rt9`.

```
cd glyphcalc && SOURCE_DATE_EPOCH=1798000000 python3 src/build_font.py --grid-order frequency --variant-name B0 --output-dir $W/b0f
python3 research/artifacts/rt9/static_exclusive.py --reference V31.ttf --candidate $W/b0f/GlyphCalcB0-Regular.ttf
python3 research/artifacts/rt9/dynamic_streams.py --style Strict --reference V31-Strict.ttf --candidate B0-Strict.ttf \
    --random 400 --rt8-sample 1500 --min-prefix 25          # and --random 120 --rt8-sample 200 --min-prefix 0
python3 research/artifacts/rt9/speed_rt9.py --font v31=V31.ttf --font b0=B0.ttf --repeat 301 --probes 2.6.4,14.2.1
python3 research/artifacts/rt9/tries_rt9.py --reference V31.ttf --candidate B0.ttf --random 3000
python3 research/artifacts/rt9/packed_264_rt9.py V31.ttf B0.ttf --max 80
cd research/artifacts/rt9 && RT8_K3_DIR=$W/k3f RT8_V30_DIR=$W/v31root RT8_SCRATCH=$W/rt8scratch \
    python3 sweep_rt8.py --release k3 --versions 2.6.4,3.4.0,11.0.0,14.2.1,15.2.0 --jobs 2 --out sweep-b0final
python3 glyphcalc/tests/test_abort_engines.py --font B0.ttf --display B0.display.json \
    --versions 2.6.4,3.4.0,11.0.0,14.2.1,15.2.0 --jobs 1
python3 research/artifacts/v3/div-v2/measure_div_v2.py --font v31=V31.ttf --font b0final=B0.ttf --sections ops --random 200
```

`$W/k3f` holds `GlyphCalcK3-<style>.*` symlinks to the final B0, and `$W/v31root/{fonts,build}` holds tag `v3.1`'s
fonts and display maps. The RT8 copies needed three small fixes for the v3.1 glyph names (helper agent):
- `rt8lib.probe_cases` keeps the raw probe names;
- `sweep_rt8` probes a nameless copy, through `testlib.nameless_font_copy`;
- `sweep_rt8` gains a `testlib` import.

