# v4.1: sanitizer headroom, from 7 walks back to 8 or more

Status: v4.0 ships with 7 full aliased walks (14.29%), accepted by the user on 2026-12-26. This note is for the v4.1
plan. Every figure is labelled MEASURED, ESTIMATE or INFERRED.

## Where the per-walk cost goes (combined v4-rc Regular, e648648 plus the 16:22 rebuild)

`walk_cost.py` compiles each lookup into a GSUB of its own, then groups the costs by name family. Its figures are
ESTIMATE; the GSUB size and the walk counts are MEASURED.

| | v4-div alone | combined v4-rc |
|---|---|---|
| GSUB bytes (MEASURED) | 381,382 | 376,956 |
| byte work per walk (ESTIMATE) | 2.35 MB (6.15 × GSUB) | 3.14 MB (8.34 × GSUB) |
| full walks that fit (MEASURED) | 9 | 7 |

Families in the combined font (ESTIMATE):

| Family | Bytes per walk | Structure (MEASURED) |
|---|---|---|
| MUL_ACC_0..19 | 804 KB | 20 Type 7 extension lookups, each with 9 to 10 Type 8 subtables over 2,000 glyphs |
| KS_RIPPLE{p}_{i} | 4 × 384 KB = 1.54 MB | 112 lookups, each with 2 Type 8 subtables over 3,000 and 3,280 glyphs |
| KS_COMMIT{p}_{i} | 385 KB | 112 format-2 chain lookups, about 3.4 KB each |
| nested lookups | 142 KB | |
| every other family | under 61 KB each | |

- **Cause of 9 → 7: the MUL row-ripple lookups.** MUL_ACC (804 KB) replaced v4-div's MUL_CSA (74 KB), adding about
  730 KB per walk (ESTIMATE), while the GSUB shrank by 4.4 KB (MEASURED). Like the old Type 8 KS_SLIDE, the Type 8
  arrays of these lookups are stored once but checked once per lookup.
- **Not the layout.** The division lookups are the same size in both fonts, within 0.05%: 13,724 B against 13,730 B
  per ripple lookup (MEASURED).
- **Binding limit: the byte budget (64 × GSUB size).** The subtable cap is far off: 1,385 subtables per walk, so even
  9 walks would visit only 12,465 of 16,384 (MEASURED).

## Fix: trim KS_RIPPLE (division lane, `glyphcalc/src/div_serial.py`, `emit_walk`)

- **(a) Trial 0 of each place (weight 5).** Drop the trial glyphs from the inputs of both ripple subtables, keeping
  only the cells (plus the tokens in the second subtable).
  - Why it is safe: KS_SLIDE's nested lookups (KS_SHIFT{b}, KS_TOPS, KS_TOPU) turn every register glyph into a cell
    or a slot. No trial glyph can therefore reach the first ripple of a place (INFERRED from the code).
  - Effect: 2,000 fewer entries in each subtable of 28 lookups.
- **(b) All 112 ripples.** In the last subtable (`rsub [CELLIN TK]' by ripple_out[0]`), drop the 1,000 identity
  entries, trial(0, b, n, r) mapped to itself.
  - Why it is safe: an identity substitution in the last subtable changes nothing.
  - Keep the identity entries in the first subtable, trial(1, …) mapped to itself. They stop the second subtable from
    applying, so removing them would change output.
- **Source change: about 20 lines.** Add a cells-only input class and its output list for trial 0, and a last-subtable
  input class without trial(0, *), with matching outputs.

## Proof (fontTools patch of a copy of the combined Regular font)

| | unpatched copy | patched |
|---|---|---|
| GSUB bytes (MEASURED) | 376,956 | 373,594 |
| byte work per walk (ESTIMATE) | 3.14 MB | 2.75 MB |
| measure_sanitizer_budget extra aliases (MEASURED) | 7 | **8** |
| binding limit (MEASURED) | byte budget | byte budget |
| hb-shape CLI agrees (MEASURED) | yes | yes |

- **Output unchanged.** `tools/shape_diff.py` shaped 50,000 division lines in default and ss02 with both fonts:
  0 of 100,000 shapes differ (MEASURED). The lines have 1 to 20 digit dividends and 1 to 20 digit divisors, plus a
  quarter more with 2 to 4 digit divisors, and include zero runs.
- **Styles.** Only Regular was measured. Strict and the third style share the division lookups, so the same gain is
  expected there (ESTIMATE).
- **Margin.** 8 is exactly the requirement, with no spare margin.

## More headroom (not tried)

- **MUL_ACC (804 KB, the largest family).** This belongs to the multiplication lane. Any cut in its Type 8 entries,
  for example identity or unreachable inputs, adds walks directly. Around 8 walks, each extra walk needs the per-walk work
  cut by roughly an eighth, about 300 to 350 KB (ESTIMATE, since walks ≈ 64 × GSUB / work).
- **KS_COMMIT ClassDefs (385 KB).** Ordering the D/C glyphs so that each weight's TOK{w} and BORROW{w} classes form
  ranges could shrink the ClassDefs by maybe 100 to 200 KB per walk (ESTIMATE). Because borrow_out depends on the
  weight, no single order makes ranges for all three weights.
- **GSUB padding.** Padding raises the 64 × budget, at about 40 KB of padding per extra walk (ESTIMATE). It is a hack
  with an unknown effect on OTS, so it is not recommended.

## Re-verification plan for v4.1 (ESTIMATE about 3 to 4 h of wall time)

1. Implement (about 30 min), then rebuild the 3 styles (about 15 min).
2. Run the heavy steps one at a time:
   - test_invariants;
   - measure_sanitizer_budget in 3 styles (about 2 min each);
   - check4 div-equal (2.1M lines per style; most of the time);
   - div-long and regression.

## Files

Under `/private/tmp/claude-501/s/017868631822/scratchpad/v4/div-b/`:

- `rcsan/p2/fonts/GlyphCalc-Regular.ttf`: the patched font
- `rcsan/san-patched2.json`: sanitizer report, patched font (8)
- `rcsan/san-base.json`: sanitizer report, unpatched copy (7)
- `tools/walk_cost.py`: per-family cost estimate
- `tools/shape_diff.py`: output comparison
