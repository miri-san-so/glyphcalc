# speed-dummy: grid-a's `--div-grid shared` on top of v3.2's frequency order (B0)

Branch `speed-dummy` from the v3.2 tag (9158fcb). Not merged to main, not tagged. Labels: **MEASURED** = built and
run on this machine (uharfbuzz 0.57.0 / HarfBuzz 15.x, `SOURCE_DATE_EPOCH=1798000000`); **ESTIMATE** = argued on
paper. The machine was shared with other agents (speed-copy ran its own suites at the same time), so every timing
interleaves the fonts run by run.

## 0. Answer in short

- **Ported and made the default.** grid-a's `--div-grid shared` (a 2-digit divisor runs in the K = 3 blocks with
  a dummy top column, so CASCADE computes 4 of 5 columns) is merged onto v3.2 and combined with v3.2's frequency
  order (B0). The B0 order stays valid: RT9's static checker finds 0 conflicting inverted pairs with the new rules.
- **Speed (MEASURED, §2).** 2-digit divisions **-4.6% to -7.2%** against v3.2 (`1000/37=` 482 → 459 µs,
  `1/97=` 482 → 458, `17/50=` 346 → 330, `1/12=` 408 → 378, `12345678901234567890/77=` 1,188 → 1,121). 3-digit
  divisions are level (-0.3% to 0.0%) once the two dummy glyphs sit next to the kdvzf block (§2.1); with grid-a's
  glyph order they were about 1% slower in every run. Controls unchanged within ±1%.
- **Size (MEASURED, §3).** +44 glyphs, +1 subtable (1,991 / 1,992), 8 sanitizer walks, WOFF2 +440 / +788 / +732 B
  (Regular / Strict / LCD), worst growth 63.2x unchanged, 14.2.1 worst op share unchanged.
- **Correctness (MEASURED, §4).** Every A/B with A, B in 0..999, plain and ss02, both styles: 4,000,000 / 4,000,000,
  0 failures. test_div_v2 at K = 3: 150,110 / 150,110 per style. Forced-abort sweeps on five HarfBuzz versions,
  plain and ss02, Regular and Strict: 0 WRONG / MISLEADING / FALSE_MARK. 2.6.4 packed windows unchanged.
- **Verdict: SHIP.** Every bar is met: 2-digit gain >= 3%, no 3-digit regression, WOFF2 <= 1 KB, <= 2,048 subtables.

## 1. What was ported

grid-a (research/grid-a.md §2.2) built `--div-grid shared` on v3.1 (c99896a): when B has 2 typed digits, CONFIRM
gives the division its own operator (`kd2Op_slash`, `kd2Op_divide`), PAD writes `kd2slot1..20` after it, KDIV_COPY
copies into `kd2cp*`, and KDIV_EXPAND turns those into v3.1's 29-glyph K = 3 blocks whose top cell c_{K+1} in every
row is a dummy (`kd2x`, `kd2xF` in a final row). FILL_B never fills a dummy. Three CASCADE rules set it from c_K's
sign (`kd2x` after a negative c_K becomes `kdvo9_I0`, otherwise `kdvo0_I0`; `kd2xF` becomes `kdvF0_I0`), so only 4
of the 5 columns run through CASCADE's 400 subtables. Every later pass is v3.2's.

The port is a merge of `origin/grid-a` (42ce30f, which also carries grid-a's own cherry-pick of B0's CASCADE order)
into v3.2. The conflicts were all of one kind: v3.2 and grid-a both added a keyword argument to the same signature
or a branch to the same function. Both sides were kept. `DEFAULT_GRID_ORDER` stays v3.2's (`frequency`), and v3.2's
FREAD order (17bf689, not on grid-a) is kept. `--div-grid sized` comes along as a variant (it still needs
`--variant-name`; it does not fit 2,048 subtables, research/grid-a.md §6).

- **Default build.** `DEFAULT_DIV_GRID = shared`. A build that is not K = 3 with the trims falls back to `uniform`
  (shared needs both). `--div-grid uniform --variant-name X` rebuilds v3.2's grid. The Version is unchanged (3.200);
  the orchestrator sets 3.300.
- **KDIV_COPY** keeps grid-a's rules (`emit_copy`, under `sized_grid()`); it adds no rule and no subtable:
  - slot t's padding rule: input `[kdslot_t kd2slot_t]'` (was `kdslot_t'`), output `[kdnull kdnull]`;
  - slot t's 10 digit rules: input `[kdslot_t kd2slot_t]'`, output `[kdcp{v} kd2cp{v}]` (`kdcpL` / `kd2cpL` for
    slot 1);
  - the trim fallback (the last subtable): its input class gains the 20 `kd2slot` glyphs, all mapped to `kdnull`;
  - the backtrack wildcard `@WILD_KCOPY` gains the two `kd2Op_*` (through `@KDOP`) and the 20 `kd2slot` glyphs.
  COPY has to write a different glyph for a small block, because KDIV_EXPAND (Type 2, context-free) builds the
  block from the copied glyph alone. Leaving COPY untouched would need another lookup (more subtables and a pass).
  **Merge note for speed-copy:** its prepass KDIV_NULLS / KDIV_NULL_SLOT turns unused slots into `kdnull`; it must
  take `kd2slot_t` too, the same way (widen the input class), or a `kd2slot` past |A| is never nulled.
- **Glyph order.** The 44 `kd2` glyphs follow every v3.2 glyph, so no v3.2 glyph ID moves; the two dummies come
  first (§2.1).
- **CASCADE order.** The dummy rules are their own group after the c_j cells and before the heads; nothing else
  reads a `kd2x` glyph, so they are exclusive with every other rule. GSUB compaction (`reverse`) merges the two
  sign rules into the head-1 subtables (same context: `@KDIV_NEG` / `@KDIV_NONNEG`) and `kd2xF` into the first
  context-free subtable, so **KDIV_CASCADE stays at 400 subtables**. The one new subtable is CONFIRM's
  `kd2Op` rule (CONFIRM 24 → 25, Strict 25 → 26).
- **B0 stays valid (MEASURED).** `research/artifacts/rt9/static_exclusive.py --reference shared+v31-order
  --candidate shared+frequency` (Regular): the 2 reordered lookups are KDIV_CASCADE (400 subtables, 369 moved,
  11,901 inverted pairs, all disjoint) and KDIV_FREAD (171 subtables, 160 inverted pairs, all disjoint); **0 benign,
  0 CONFLICT**. So the frequency order is still output-identical to the plain order with the new rules in place.

## 2. Speed (MEASURED, Regular, uharfbuzz)

Method: `research/artifacts/grid-a/time_grid.py` (now with `--lines`): one uharfbuzz Font per TTF, each line shaped
once per font to warm up, then R rounds that shape the line once per font in turn; a fresh buffer per shaping, only
`hb.shape` timed; median µs, glyph count in brackets. v3.2 = the tag's `glyphcalc/fonts/GlyphCalc-Regular.ttf`;
shared = this branch's default build. Run 1: 201 rounds, v3.2 first. Run 2: 401 rounds, shared first.

**Final build** (the dummies first among the `kd2` glyphs, §2.1; byte-identical to this branch's default fonts),
401 rounds, interleaved with v3.2 and a byte copy of v3.2 (A/A control). `research/artifacts/speed-dummy/
time_regular_final1.json`:

| line | glyphs | v3.2 µs | speed-dummy µs | change | A/A (v3.2 copy) |
|---|---|---|---|---|---|
| `1000/37=` | 403 | 482.4 | 458.6 | **-4.9%** | -0.4% |
| `1/97=` | 316 | 482.4 | 458.3 | **-5.0%** | -0.6% |
| `17/50=` | 345 | 345.9 | 330.1 | **-4.6%** | -0.9% |
| `7/3=` (1-digit B, no grid) | 45 | 18.1 | 18.3 | +1.1% | -0.6% |
| `1/12=` | 316 | 407.5 | 378.0 | **-7.2%** | +0.3% |
| `1000/123=` | 403 | 484.1 | 482.7 | -0.3% | -0.3% |
| `1/128=` | 316 | 430.0 | 429.8 | -0.0% | -0.0% |
| `999/999=` | 374 | 549.9 | 548.5 | -0.3% | +0.0% |
| `12345678901234567890/77=` | 867 | 1187.9 | 1120.8 | **-5.6%** | +0.0% |
| `129+871=` (control) | 57 | 66.1 | 66.3 | +0.3% | +0.0% |
| `512*512=` (control) | 129 | 334.4 | 336.9 | +0.7% | -0.2% |

Glyph counts are v3.2's on every line (the layout is unchanged), so the worst growth stays 63.2x.

### 2.1 The first port cost 3-digit divisions about 1%, and the glyph order fixed it

With grid-a's glyph order (the dummies last, after the 42 operator, slot and copy glyphs), four interleaved runs
(201 / 401 / 401 / 401 rounds; `research/artifacts/speed-dummy/time_regular.json`, `time_regular_401.json`,
`time_regular_aa.json`, `time_regular_run3.json`) gave the same 2-digit gain (-3.5% to -7.0%), but 3-digit divisions
were **+0.2% to +1.8% slower in every run** (mean about +0.9%), while the A/A copy stayed within ±1.0%:

| line | run 1 | run 2 | run A/A | run 3 |
|---|---|---|---|---|
| `1000/123=` | +0.7% | +0.5% | +1.7% | +0.8% |
| `1/128=` | +0.2% | +0.2% | +1.8% | +0.4% |
| `999/999=` | +0.7% | +1.0% | +1.6% | +1.1% |

The per-lookup profile of `999/999=` (`research/artifacts/grid-a/profile_lookups.py`, 201 rounds,
`results/pre-reorder/profile-999-*.log`) put the difference in KDIV_FILL_B (115.7 → 121.8 µs); every other lookup
was within its ±2 µs noise. FILL_B's wildcard `@WILD_KFILLB` (166 glyphs) had grown from 2 to 3 glyph-ID ranges,
because the two dummies were the last glyphs of the font, 42 IDs past the kdvzf block that ends the wildcard's
second range. Every FILL_B context test on that wildcard then searches one more range. Putting the dummies first
among the `kd2` glyphs (right after kdvzf) keeps the wildcard at 2 ranges and no v3.2 glyph ID moves. That build
(`dfirst`, `time_regular_dfirst.json`, then the final table above) is level with v3.2 on 3-digit divisions.

## 3. Size and budgets (MEASURED)

| | v3.2 | speed-dummy | change |
|---|---|---|---|
| glyphs | 4,126 | 4,170 | +44 (2 dummies, 2 operators, 20 slots, 20 copied digits) |
| lookups | 164 | 164 | 0 |
| subtables Regular / Strict / LCD | 1,990 / 1,991 / 1,990 | **1,991 / 1,992 / 1,991** | +1 (CONFIRM 24 → 25; Strict 25 → 26) |
| sanitizer (test_invariants check 9) | 8 full walks, 12.5% | 8 full walks, 12.5% (all three styles) | |
| GSUB bytes Regular | 317,464 | 324,152 | +6,688 |
| WOFF2 Regular / Strict / LCD | 59,832 / 60,100 / 59,772 | 60,272 / 60,888 / 60,504 | **+440 / +788 / +732 B** (brotli moves ±500 B between builds) |
| worst growth (CoreText formula; `1/97=` 316 / 5) | 63.2x | 63.2x | 0 (same layout, same glyph counts per line) |
| 14.2.1 worst op share (`measure_div_v2.py --sections ops --random 200`) | 28.908% (`00000000000/473=`) | 28.908% (same line) | |
| 15.2.0 / 2.6.4 worst op share | 3.244% / 11.6% | 3.186% / 11.6% (2.6.4 worst: 10 x `1/97=` on one line, as v3.2) | |

Subtables with speed-copy (ESTIMATE): speed-copy is 2,012 / 2,013. This branch adds 1 subtable (CONFIRM) and no
COPY subtable, so the merge is about 2,013 / 2,014, 35 / 34 below 2,048, provided speed-copy's new lookups take the
`kd2` slots by widening their input classes (§1) rather than adding rules.

## 4. Correctness (MEASURED)

Fonts: this branch's default build (`glyphcalc/fonts`, the dummy-first glyph order). Results in
`research/artifacts/speed-dummy/results/`; the same suites on the first port (grid-a's glyph order, the same rules
and outputs) are in `results/pre-reorder/` and passed identically.

| check | result |
|---|---|
| every `A/B=` with A, B in 0..999 (`exhaustive_div.py`: the Oracle, plus `fractions.Fraction` and a long-division simulation for every grid division), plain | **Regular 1,000,000 / 1,000,000, Strict 1,000,000 / 1,000,000; 0 failures, 0 aborts** (990,000 Fraction checks each) |
| the same, ss02 (remainder form against the remainder Oracle) | **Regular 1,000,000 / 1,000,000, Strict 1,000,000 / 1,000,000; 0 failures, 0 aborts** |
| `test_div_v2` at K = 3 (random 3,000, lengths 180, edges 57, overflow 60, multi 300, every-b 1,980, exhaustive 134,200, context 1,980, ss02 8,353) | **Regular 150,110 / 150,110, Strict 150,110 / 150,110; 0 failures, 0 aborts** (126,587 / 126,582 Fraction property checks) |
| `test_invariants` | **402 / 402** (`results/invariants.log`; sanitizer: GSUB dropped after 8 extra full walks, 12.5%, all styles; `@WILD_KFILLB` 2 ranges, `@WILD_KCOPY` 3) |
| `test_coverage` (reachability) | run on the combined v3.3-speed build (see that branch); the first port's run was stopped when the glyph order changed |
| forced-abort sweeps (`test_abort_engines`, 2.6.4 / 3.4.0 / 11.0.0 / 14.2.1 / 15.2.0, Regular and Strict, plain and ss02: 20 sweeps) | **363,545 budget-cut shapings, 0 WRONG / 0 MISLEADING / 0 FALSE_MARK**; pending only on 15.2.0 (as v3.2); counts per sweep equal the first port's |
| HarfBuzz 2.6.4 packed long divisions (`packed_windows.py`, n = 1..80) | **identical to v3.2**: `.../77=` no result at n = 10, 15, 22-23, 33-34, 49-52, 73-78; `1/97=` 26-80; `1000/37=` 21-28, 31-42, 47-64, 70-80; `1000/373=` 21-25, 31-38, 47-58, 70-80; `.../373=` 22, 33, 49-50, 73-75; never WRONG. 3-digit lines give byte-identical hbshape streams |
| B0 order still exclusive (`rt9/static_exclusive.py`, reference = the same build with `--grid-order v31`) | **0 CONFLICT, 0 benign** (CASCADE 11,901 and FREAD 160 inverted pairs, all disjoint; `results/static-Regular.json`) |

**test_invariants update.** The `kd2*` glyphs needed three expectation changes, each commented in the test: the two
dummies `kd2x` / `kd2xF` are GDEF ligatures (the name-pattern derivation gains `KDIV_SHARED_LIGATURE_NAME_PATTERN`);
`@WILD_KCOPY` may have 3 glyph-ID ranges in a shared build (the `kd2` operators and slots are one more range; the
sanitizer cost is measured directly: 8 walks); `font_div_shared` detects a shared build. Before the update the run
had exactly those 18 failures (3 checks x 6 font files; `results/pre-reorder/invariants-before-update.log`).

## 5. The explainer's grid parser

`docs/explainer/build/grid_extra.py` does **not** read a 2-digit division as it is: `division_phases` finds the
operator with `name.startswith("kdOp_")`, and a 2-digit divisor's operator is now `kd2Op_slash` / `kd2Op_divide`,
so `1000/37=`, `1/97=` and `1/12=` fail with StopIteration. The block layout is unchanged (29 glyphs; the dummy
top cell reads as a 0 or 9 cell after CASCADE, like K = 3's top cell), so the one-line fix is enough:
`name.startswith(("kdOp_", "kd2Op_"))`. With it (`research/artifacts/speed-dummy/check_explainer.py`,
`results/explainer-check.log`) the three tables read back correctly: `1000/37=` quotient digits 0 0 2 7 | 0 2 7 0 2 7
0 2, remainders 1 10 26 1 ...; `1/97=` 0 | 0 1 0 3 0 9 2 7; `1/12=` 0 | 0 8 3 3 3 3 3 3.

## 6. Files and commands

- `glyphcalc/src/div_grid.py`, `constants.py`, `build_font.py`: grid-a's `shared` (and `sized`) modes, merged on
  v3.2; `shared` is the default.
- `glyphcalc/tests/test_invariants.py`: the `kd2*` glyphs (§4).
- `research/artifacts/grid-a/time_grid.py`: `--lines`.
- `research/artifacts/speed-dummy/`: timings (`time_regular*.json`) and results (`results/`).
- Build: `SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py` (the default is now shared + frequency).
- Static check: `python3 research/artifacts/rt9/static_exclusive.py --reference V31ORDER.ttf --candidate SHARED.ttf`,
  the reference built with `--div-grid shared --grid-order v31 --variant-name GCSharedV31`.
- Exhaustive: `python3 research/artifacts/grid-b/exhaustive_div.py --font F.ttf --display F.display.json
  [--style Strict] [--ss02]`.

## 7. v3.3-speed: this branch plus speed-copy

Branch `v3.3-speed` from speed-dummy (f217c4b), with `origin/speed-copy` (1729b23, research/speed-copy.md) merged.
Defaults: `--div-grid shared`, `--grid-order frequency`, `--copy-null prepass`. Version unchanged (3.200).

### 7.1 The merge of KDIV_COPY and KDIV_NULLS

Both branches changed KDIV_COPY. The merged COPY has, for each slot t, speed-copy's order (ten digit rules, then
the padding rule) and wildcard `@WILD_KNULL` (= `@WILD_KCOPY` + `kdnull`), with this branch's two-glyph input
`[kdslot_t kd2slot_t]'` and two-glyph outputs; the trim fallback lists all 40 slots. KDIV_NULLS and its nested
KDIV_NULL_SLOT take the `kd2slot` glyphs the same way (class-widened inputs, no new rule):

```
lookup KDIV_NULL_SLOT { sub [kdslot1 .. kdslot20 kd2slot1 .. kd2slot20] by kdnull; }
lookup KDIV_NULLS {
    ignore sub @KCOPY_SOURCE @WILD_KNULL x (2t - 1) [kdslot{t} kd2slot{t}]';      # t = 1 .. 20
    sub [kdslot1 .. kdslot20 kd2slot1 .. kd2slot20]' lookup KDIV_NULL_SLOT;
}
```

**Why the output is unchanged (the speed-copy proof carries over).**

1. In the shared build, `kd2slot_t` is in exactly the KDIV_COPY rules that `kdslot_t` is in: the same subtables,
   whose input is the class `[kdslot_t kd2slot_t]`, with the same backtrack, and the same fallback. So at any
   position KDIV_COPY picks the same rule for a `kd2slot_t` as it would for a `kdslot_t` with the same left context,
   and writes the corresponding glyph (`kd2cp*` for `kdcp*`, `kdnull` for `kdnull`).
2. `@WILD_KCOPY` already lists the `kd2` operators and slots (they are wildcards in COPY's view), so
   `@WILD_KNULL` = `@WILD_KCOPY` + `kdnull` is speed-copy's class with the same meaning.
3. KDIV_NULLS's rules take `kd2slot_t` wherever they take `kdslot_t`, with the same context. Speed-copy's steps
   1-4 (research/speed-copy.md §3) then hold with "slot t" read as either glyph: KDIV_NULLS keeps a `kd2slot_t`
   exactly when KDIV_COPY would match one of slot t's 11 rules, and nulls it exactly when KDIV_COPY would reach the
   fallback, which writes the same `kdnull`. The padding rule's move is still a pure reorder (the 11 rules read
   distinct glyphs at distance 2t).
4. Fail-closed is unchanged: a `kd2slot` that KDIV_NULLS leaves (a cut budget, a refused nested call) meets KDIV_COPY
   as before. Nothing relies on `kd2slot` and `kdslot` never sharing a line (PAD writes `kd2slot` only after
   `kd2Op_*`), though they never do.

Excluding `kd2slot` from KDIV_NULLS would also be correct (COPY's fallback still nulls it), but it would give up
speed-copy's gain on exactly the 2-digit divisions this branch speeds up.

### 7.2 Speed (MEASURED, Regular, uharfbuzz, 501 interleaved rounds, load about 7)

`research/artifacts/v3.3-speed/results/time-regular-501.json`. v3.3 = this branch's default build; speed-dummy and
speed-copy are each branch's own default build.

| line | glyphs | v3.2 µs | **v3.3-speed µs** | change | speed-dummy alone | speed-copy alone |
|---|---|---|---|---|---|---|
| `1000/37=` | 403 | 520.5 | **470.0** | **-9.7%** | 495.2 (-4.9%) | 498.6 (-4.2%) |
| `1/97=` | 316 | 540.9 | **487.9** | **-9.8%** | 511.1 (-5.5%) | 516.4 (-4.5%) |
| `17/50=` | 345 | 386.3 | **342.5** | **-11.3%** | 367.3 (-4.9%) | 360.8 (-6.6%) |
| `7/3=` (1-digit B) | 45 | 18.3 | 18.5 | +1.1% | 18.4 | 18.4 |
| `1000/123=` | 403 | 500.8 | **476.0** | **-5.0%** | 498.4 (-0.5%) | 475.0 (-5.2%) |
| `1/128=` | 316 | 462.8 | **438.7** | **-5.2%** | 459.4 (-0.7%) | 438.1 (-5.3%) |
| `999/999=` | 374 | 590.5 | **565.3** | **-4.3%** | 588.0 (-0.4%) | 563.8 (-4.5%) |
| `12345678901234567890/999=` | 867 | 1,571.0 | 1,572.5 | +0.1% | 1,566.5 | 1,571.2 |
| `129+871=` (control) | 57 | 71.0 | 71.1 | +0.1% | 71.0 | 71.0 |
| `512*512=` (control) | 129 | 371.5 | 373.4 | +0.5% | 373.3 | 371.9 |

The two gains add up: on 2-digit divisions the shared grid saves CASCADE work and KDIV_NULLS saves COPY's null-slot
walks (-10 to -11%); 3-digit divisions get speed-copy's gain only (-4 to -5%); a 20-digit dividend has no null slot
and a 3-digit divisor, so it is unchanged.

### 7.3 Size and budgets (MEASURED)

| | v3.2 | v3.3-speed |
|---|---|---|
| glyphs / lookups | 4,126 / 164 | 4,170 / 166 |
| subtables Regular / Strict / LCD | 1,990 / 1,991 / 1,990 | **2,013 / 2,014 / 2,013** (<= 2,048; 35 / 34 to spare) |
| sanitizer (test_invariants check 9) | 8 walks, 12.5% | **8 walks, 12.5%** (all three styles) |
| WOFF2 Regular / Strict / LCD | 59,832 / 60,100 / 59,772 | 60,620 / 60,768 / 60,756 (+788 / +668 / +984 B) |
| worst growth | 63.2x | **63.2x** (glyph counts per line unchanged) |
| worst op share 14.2.1 / 15.2.0 / 2.6.4 | 28.908% / 3.244% / 11.6% | **29.14%** / 3.192% / 16.631% (speed-copy's nested calls; 2.6.4's worst is 10 x `1/97=` on one line) |
| 2.6.4 packed windows (`packed_windows.py`, n = 1..80, 5 bodies) | | **identical to v3.2**, never WRONG |

### 7.4 Correctness (MEASURED, `research/artifacts/v3.3-speed/results/`)

The final-output comparison (`research/artifacts/v3.3-speed/compare_final.py`) shapes each line on v3.2 and on
v3.3-speed and compares the (glyph, cluster, x advance) streams. The candidate's glyphs are mapped to v3.2's by name,
with two documented normalisations: `kd2Op_*` reads as `kdOp_*` (checked: the same outline and advance), and a
CASCADE output cell `kdvo{d}_{tag}` / `kdvF{d}_{tag}` compares by family and digit (a dummy cell carries the idle
tag where v3.2's computed cell carried a subtraction or addition tag). Any other `kd2*` glyph in the output counts
as a difference.

| check | result |
|---|---|
| every `A/B=` with A, B in 0..999, plain and ss02, final output vs v3.2 | **Regular 2,000,000 / 2,000,000 equal**; **Strict 2,000,000 / 2,000,000 equal** |
| RT9's corpus (random A of 1..20 digits over B of 1..3 digits, leading zeros, limits, prose, packed lines, RT8's lines) + 1..12 copies of five divisions per line; plain, ss01, ss02 | Regular 6,414 and Strict 6,414 lines: **equal except 27 per style, all with a divisor typed `00`, and those differ only in zero-advance, inkless glyphs** |
| RT8's left-context fuzz (`context_rt8`, 3,000 lines, plain and ss02) | Regular 6,000 / Strict 6,000: **equal except 18 / 22, all `.../00=` or `...÷00=`, differing only in zero-advance, inkless glyphs** |
| `test_div_v2` at K = 3 | **Regular 150,110 / 150,110, Strict 150,110 / 150,110; 0 failures, 0 aborts** |
| `test_invariants` | **399 / 399** without the sanitizer step after the `@WILD_KNULL` limit update; the full run's sanitizer checks passed (8 walks), and its only 6 failures were `@WILD_KNULL` at 4 ranges against the old limit of 3 (`invariants-full-before-knull-limit.log`) |
| `test_coverage` | **Regular only** (55 min; Strict stopped for time): 115,184 lines, **0 wrong, 0 aborted**, every (|A|, |B|) length pair covered, every lookup fired; reachable coverage 20,739 / 20,760, and **224 reachability bookkeeping failures** (below). `results/coverage-Regular.json` |
| forced-abort sweeps (2.6.4 / 3.4.0 / 11.0.0 / 14.2.1 / 15.2.0; Regular and Strict; plain and ss02; 20 sweeps) | **371,608 budget-cut shapings: 0 WRONG / 0 MISLEADING / 0 FALSE_MARK**; pending only on 15.2.0 (as v3.2) |
| explainer parser (`grid_extra.py`, fixed: it now finds `kd2Op_*` too) | `1000/37=`, `1/97=`, `1/12=` (and `1000/123=`, `17/50=`) read back with the right quotient digits and remainders |

**Proof caveat: a divisor typed `00`.** For `A/00=` (B = 0 typed with two digits), the line's visible output is
v3.2's (the division-by-zero result), but the hidden grid differs: v3.2 runs the K = 3 grid on B = 000 and the
shared grid sets the dummy column from c_K's sign, which for B = 0 is not the value v3.2 computed, so later hidden
cells and heads differ too. Every one of those glyphs has advance 0 and no outline, and the `=` is `kdEq0`, which
hides the grid. The A, B in 0..999 sweep never types `00`, so it is the corpus and fuzz runs that show this. The
forced-abort corpus (156 lines) has `5/000=` and `007/03=` but no divisor typed `00`, so a budget cut inside such
a line is not covered by the sweeps (ESTIMATE: it is fail-closed like any grid line, because the `kdEq0` path does
not read the grid, but this was not run).
The same difference exists on speed-dummy alone (it comes from the shared grid, not from KDIV_NULLS).

**Open item: `coverage_unreachable.py` does not know the new rules yet.** All 224 failures of the Regular coverage
run are in its claimed-unreachable lists, none is a wrong or missing result:

- KDIV_COPY, 200 observed but claimed unreachable: `kd2slot{t} -> kd2cp{v}` / `kd2cpL{v}`. The analysis does not
  model the `kd2` slots (the shared grid), so it lists their digit rules as unreachable; they fire on every
  2-digit division.
- KDIV_COPY, 19 reachable but unobserved: `kdslot{t} -> kdnull` for t = 2..20, the fallback. With KDIV_NULLS first,
  a full shaping never leaves a null slot to KDIV_COPY; only a budget cut between the two passes does. These are
  unreachable in an uncut shaping (speed-copy's design), so they belong in the unreachable list with that proof.
- KDIV_NULLS, 2 reachable but unobserved: `kdslot1 -> kdnull`, `kd2slot1 -> kdnull`. Slot 1 always reads A's last
  digit (|A| >= 1), so it is never null: unreachable, by the same argument as KDIV_COPY's slot-1 padding rule.
- KDIV_CASCADE, 3 observed but claimed unreachable: `kd2x -> kdvo0_I0`, `kd2x -> kdvo9_I0`, `kd2xF -> kdvF0_I0`, the
  dummy rules (the analysis says idle-tagged cells cannot appear outside a final row's c_0 path).

The fix is to teach coverage_unreachable.py the `kd2` glyphs and the KDIV_NULLS rules, then re-run test_coverage
(about 55 minutes per style). Not done here.
