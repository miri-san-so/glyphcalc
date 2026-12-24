# speed-copy: cheap null slots for KDIV_COPY (KDIV_NULLS)

Branch `speed-copy` from the v3.2 tag (`9158fcb`). Not merged and not tagged. Labels: **MEASURED** means built and run
on this machine; **ESTIMATE** means argued on paper. Fonts were built with `SOURCE_DATE_EPOCH=1798000000`. The machine
was shared with other agents (load average 5 to 10 on 10 cores), so every timing interleaves the fonts run by run.

## 0. Answer in short

- **Where the time went.** Since the v3.1 trim (research/v3-compact.md §2.1, trim 1) a grid division's A is not
  padded, so slots t > |A| find nothing to read. KDIV_COPY is a Type 8 pass, right to left. Each such null slot tried
  all 11 of its rules (A's padding, digits 0..9), and every one walked back across the slots, the operator and all
  of A before it failed. Only then did the context-free fallback `kdslot1..kdslot20 → kdnull` (the last subtable)
  match. For `1000/37=` that is 16 null slots × 11 walks, about 2,900 glyph tests (ESTIMATE from the rule shapes).
- **Nothing inside KDIV_COPY can fix it (§2).** A reorder cannot help, because a null slot fails all 11 of its own
  rules whatever their order, and the fallback overlaps all of them. A slot cannot tell locally that it is null:
  its left context (slots, operator, A) looks the same up to distance t + |A| + 1. Its right context, the slots
  KDIV_COPY has already done, carries no information about |A|. So the fact "t > |A|" has to be found by a walk.
  The fix is to walk once instead of 11 times.
- **The design: KDIV_NULLS (`--copy-null prepass`).** A new top-level Type 6 lookup runs forward, right before
  KDIV_COPY, with one nested Type 1 lookup KDIV_NULL_SLOT (`kdslot1..20 → kdnull`). For each slot t it has one ignore
  rule with KDIV_COPY's own context: A's padding or a digit at distance 2t, KDIV_COPY's wildcard in between. Any other
  slot goes to the last rule, which calls KDIV_NULL_SLOT. KDIV_COPY then meets only the slots that read a digit. Its
  wildcard gains `kdnull`, and each slot's padding rule moves after its ten digit rules (an exclusive group). Its
  fallback stays as the fail-closed net.
- **Speed (MEASURED, §4).** Every short-A grid division gets about 28 µs faster: 5 to 7% in run 1 (501 interleaved
  runs) and 3 to 5% in run 2 (1,001 runs, machine load 11 to 12). `1000/37=` 517.5 → 489.9 µs, `1/97=` 554.0 →
  524.9 µs, `17/50=` 381.7 → 353.8 µs. The per-lookup profile matches: KDIV_COPY's 35 to 37 µs become 5.5 to 6.3 µs
  (KDIV_NULLS) plus 0 to 1 µs (KDIV_COPY). A 20-digit dividend has no null slot and is unchanged within noise. The
  controls are unchanged (`129+871=`, `512*512=`, the one-digit-divisor `7/3=`).
- **Correctness (MEASURED, §5).** Equal to v3.2 everywhere it was compared: every `A/B=` with A, B in 0..999, plain
  and ss02, both styles (4,000,000 lines); 1,691,100 aligned prefix streams over RT9's corpus; 24,000 left-context fuzz
  lines. test_div_v2 at K = 3: 150,110 / 150,110 per style. Forced-abort sweeps on 2.6.4 / 3.4.0 / 11.0.0 / 14.2.1 /
  15.2.0, Regular and Strict, plain and ss02: 367,359 budget-cut shapings, 0 WRONG / MISLEADING / FALSE_MARK. Subtables 2,012 / 2,013 (≤ 2,048), worst growth 63.2× (unchanged). 14.2.1 worst op share
  28.908% → 29.14%. HarfBuzz 2.6.4 packed lines identical to v3.2 for n = 1..80, so the windows are unchanged.
- **Verdict: SHIP** (`--copy-null prepass` is the default on this branch).

## 1. The cost, rule by rule

KDIV_COPY (Type 8, lookup flag 0) has, for every slot t = 1..N (N = 20), 11 subtables with input `kdslot{t}` and
backtrack `[X] WILD_KCOPY × (2t − 1)`, where X is `pad` or `aV{v}`. The 221st subtable is the trim's fallback. A
Type 8 subtable checks its backtrack from the nearest glyph outward. Seen from slot t the stream is: slots t−1..1,
the operator (distance t), A's digits at distances t+1..t+|A|, and then whatever precedes A (or the buffer start).

- **Slot t ≤ |A|** (a digit slot): the walk reaches distance 2t, and the rule whose X is the digit there matches.
  Before it, the padding rule and the digit rules 0..v−1 each walk 2t glyphs and fail on the last one.
- **Slot t > |A|** (a null slot): all 11 rules walk t + |A| glyphs and fail on the glyph before A, or at the buffer
  start. Then the fallback matches. Cost: 11 (t + |A|) tests per slot. Summed over the null slots that is 2,904 for
  `1000/37=`, 2,508 for `1/97=` and 2,673 for `17/50=` (ESTIMATE; grid-b MEASURED COPY at +22 µs over v3.0).

## 2. Ideas evaluated

| idea | verdict | why |
|---|---|---|
| a cheaper test first / reorder COPY by frequency | **no gain for null slots** | the 11 rules a null slot fails are all of its own rules; any order fails all 11. The fallback overlaps every digit rule, so it must stay last. A pure reorder helps only digit slots: the padding rule (never used by a grid division since the trim) moves after the ten digit rules, saving one 2t walk per digit slot. That is included, because it is exclusive with them (the same glyph at distance 2t) |
| a rule keyed on the operator, or a slot marker that knows \|A\| | **outside this lookup** | the operator (CONFIRM) and the slots (PAD) are made without \|A\|. A first-digit tag `aF{v}_{p}` that knows \|A\| exists, but only until PAD_OPERANDS. Keeping it would need |A|-aware operators or slots: grid-b §5's ESTIMATE of about 40 glyphs and 20 nested lookups, in CONFIRM / PAD, which speed-dummy is changing |
| split COPY's coverage so null slots never enter the digit rules | **done, by a pass before COPY** | a slot can only be told null after the walk. Done once in a forward pass, the null slots leave COPY's coverage altogether (`kdnull` is not in it) |
| the same pass, plus "a slot right after a null slot is null" (`--copy-null chain`) | **built, measured, not shipped** | no walk at all for null slots after the first one. It measured the same as prepass within noise (§4), and its rule is not a pure restatement of KDIV_COPY's context: it relies on the slots being consecutive, which needs a structural argument rather than the line-by-line equivalence below |

## 3. The design (`--copy-null prepass`, the default on this branch)

```
lookup KDIV_NULL_SLOT { sub [kdslot1 .. kdslot20] by kdnull; }                 # nested Type 1
lookup KDIV_NULLS {                                                            # Type 6, flag 0, before KDIV_COPY
    ignore sub @KCOPY_SOURCE @WILD_KNULL × (2t − 1) kdslot{t}';                # t = 1 .. 20, one walk each
    sub [kdslot1 .. kdslot20]' lookup KDIV_NULL_SLOT;                          # every other slot
}
@KCOPY_SOURCE = [pad aV0 .. aV9];   @WILD_KNULL = [@WILD_KCOPY kdnull];
```

KDIV_COPY keeps its rules, its fallback and its type. Its wildcard becomes `@WILD_KNULL`, and each slot's padding rule
comes after its digit rules.

**Why the output cannot change.** This is a line-by-line equivalence, with no assumption on the input.

1. *Before KDIV_NULLS there is no `kdnull` in the buffer.* Only KDIV_COPY wrote it in v3.2. With
   `@WILD_KNULL = @WILD_KCOPY + kdnull`, KDIV_NULLS's view of slot t's left context therefore equals KDIV_COPY's
   view in v3.2, except that some slots may already be `kdnull`. Those were slots, which are wildcards, in v3.2's
   view, and `kdnull` is a wildcard here.
2. So KDIV_NULLS keeps slot t exactly when v3.2's KDIV_COPY would have matched one of slot t's 11 rules. It nulls
   slot t exactly when v3.2's KDIV_COPY would have reached the fallback, which writes `kdnull`: the same glyph.
3. KDIV_COPY then runs on a stream in which some slots are already `kdnull` (their final value). For every other
   slot its view equals v3.2's view, because its wildcard also lists `kdnull`. So it writes what v3.2 wrote.
4. The padding rule after the digit rules is a pure reorder. All 11 rules read the glyph at distance 2t through the
   same wildcards, and `pad`, `aV0` .. `aV9` are distinct glyphs, so at most one of them matches.

**Fail-closed.**

- A slot KDIV_NULLS leaves is still a slot, and KDIV_COPY handles it exactly as in v3.2. That covers a budget cut
  inside the pass, a nested call refused on HarfBuzz ≤ 11 after an exhausted budget, and an engine that skips the pass.
- The stream after a partial KDIV_NULLS (rightmost slots null, the rest raw) is the stream v3.2 already had after a
  cut inside KDIV_COPY, which works right to left and nulls the rightmost slots first.
- What changes is the op count: one more pass over the buffer and one nested call per null slot. So every budget cut
  lands somewhere else, and the forced-abort sweeps were re-run (§5).

## 4. Measurements

### 4.1 Time per shaping (MEASURED)

`research/artifacts/grid-b/measure_time.py` (uharfbuzz 0.57, HarfBuzz 15.0) gives the median of N runs. In every
run each line is shaped once on each font, in a rotating order, with a fresh buffer and default features. v3.2 is
the tag's `glyphcalc/fonts/GlyphCalc-Regular.ttf`. *prepass* is this branch's shipped-name build. Run 1 also had
the `chain` variant (`--copy-null chain --variant-name CopyChain`). Reports:
`results/time-v32-prepass-chain.json` (run 1, 501 runs, load about 9) and `results/time-v32-prepass-run2.json`
(run 2, 1,001 runs, load 11 to 12).

| line | v3.2 µs (run 1) | **prepass µs (run 1)** | chain µs (run 1) | prepass / v3.2 run 1 | run 2: v3.2 → prepass |
|---|---|---|---|---|---|
| `1000/37=` | 517.5 | **489.9** | 487.0 | **0.947** | 640.7 → 605.7 (0.945) |
| `1/97=` | 554.0 | **524.9** | 522.2 | **0.947** | 626.4 → 596.0 (0.951) |
| `17/50=` | 381.7 | **353.8** | 351.1 | **0.927** | 533.1 → 513.0 (0.962) |
| `1000/123=` | 541.0 | **510.9** | 507.9 | **0.944** | 1,155.5 → 1,098.6 (0.951) |
| `1/128=` | 483.9 | **456.3** | 453.5 | **0.943** | 792.3 → 760.6 (0.960) |
| `999/999=` | 613.9 | **585.0** | 582.5 | **0.953** | 748.7 → 724.8 (0.968) |
| `12345678901234567890/999=` | 1,619.2 | **1,618.4** | 1,623.7 | 1.000 | 2,306.5 → 2,337.7 (1.014); run 3 (2,001 runs): 1,777.8 → 1,779.9 (1.001) |
| `7/3=` (one-digit B, no grid) | 19.0 | 19.0 | 19.0 | 1.00 | 22.0 → 22.0 |
| `129+871=` (control) | 77.3 | 77.3 | 77.3 | 1.00 | 87.2 → 87.2 |
| `512*512=` (control) | 387.7 | 387.6 | 387.9 | 1.00 | 436.4 → 435.2 |
| `1000/37= 1/97= 17/50= 1/128= 7/3=` (one line) | | | | | 2,964.4 → 2,750.2 (0.928) |

Run 3 (`results/time-v32-prepass-run3-longA.json`, 2,001 runs, load about 8) checked the long dividends:
`12345678901234567890/999=` 1,777.8 → 1,779.9 µs, `12345678901234567890/77=` 1,317.3 → 1,319.1 µs (+0.1%, noise),
`1000/37=` 517.0 → 490.8 µs (0.949), `129+871=` 70.8 → 70.8 µs. A 20-digit A has no null slot. The pass costs it 20
ignore walks (2t glyphs each), and moving the padding rule saves KDIV_COPY one 2t walk per slot, so the two about
cancel (ESTIMATE). Run 2's +1.4% on that line was load.

The absolute gain is about the same for every short A: 28 to 30 µs in run 1, 20 to 57 µs in the noisier run 2.
The relative gain is largest where the grid is cheapest (`17/50=`). In run 1 every 2-digit and 3-digit division with
a short A gains between 4.7% and 7.3%, above the 3% bar. chain gains another 0.5% on top of prepass, within noise.

### 4.2 Per-lookup profile (MEASURED)

`research/artifacts/grid-b/profile_lookups.py`, 31 interleaved runs, report `results/profile-v32-prepass.json`. The
`1000/37=` totals were hit by load spikes (many lookups show ±200 µs), so only its two COPY rows are quoted.

| line | v3.2 KDIV_COPY | prepass KDIV_NULLS | prepass KDIV_COPY |
|---|---|---|---|
| `1000/37=` | 36.3 µs | 6.1 µs | 1.0 µs |
| `1/97=` | 34.8 µs | 5.5 µs | 0.0 µs |
| `17/50=` | 37.0 µs | 6.3 µs | 0.0 µs |

Nearly all of v3.2's KDIV_COPY time was the null slots' failing walks. What remains is one walk per null slot and
one nested call.

### 4.3 Sizes and budgets (MEASURED, shipped-name builds)

| | v3.2 | **prepass** |
|---|---|---|
| glyphs | 4,126 | **4,126** (no new glyph) |
| lookups (total, incl. nested) | 164 | **166** (KDIV_NULLS top-level, KDIV_NULL_SLOT nested) |
| subtables Regular / Strict | 1,990 / 1,991 | **2,012 / 2,013** (≤ 2,048: 8 sanitizer walks; 36 / 35 to spare) |
| GSUB bytes Regular / Strict | 317,464 / 320,470 | **318,860 / 321,866** (+1,396) |
| TTF Regular / Strict | 491,696 / 494,740 | **493,092 / 496,136** |
| WOFF2 Regular / Strict / LCD | 59,832 / 60,100 / 59,772 | **60,340 / 60,128 / 60,332** |
| worst growth (`1/10=`, `9/99=`, `1/97=`) | 63.2× | **63.2×** (every substitution is one for one) |
| longest context | 175 | **175** |

### 4.4 HarfBuzz op counts (MEASURED, `measure_div_v2.py --sections ops --random 200`)

The pass costs one op per nested call on HarfBuzz ≤ 11 (one per null slot), and a few dozen ops per division on
14.2.1 and 15.2.0. Report: `results/ops-share-v32-prepass.json`.

| version | `1000/37=` ops | `1/97=` ops | worst share of the default budget (line) |
|---|---|---|---|
| 2.6.4 | 43 → 59 | 42 → 61 | 11.6% → 16.631% (10 × `1/97=` in one line, 438 → 628 ops) |
| 3.4.0, 8.0.0, 11.0.0 | 43 → 59 | 42 → 61 | 0.725% → 1.039% (the same line) |
| **14.2.1** | 9,714 → 9,754 | 6,077 → 6,099 | **28.908% → 29.14%** (`00000000000/473=`, 18,945 → 19,097 ops) |
| 15.2.0 | 10,307 → 10,354 | 6,488 → 6,514 | 3.244% → 3.25% (`84/12=`) |
| 20-digit A (any B) | unchanged | | no null slot, no nested call |

## 5. Correctness

All on this branch's shipped-name fonts (prepass as the default), against the v3.2 tag's fonts.

| check | result |
|---|---|
| every `A/B=` with A, B in 0..999, plain and ss02 (`compare_streams.py --mode exhaustive --at-copy`): the stream right after KDIV_COPY, where everything that changed has run. Every later lookup is the same, so equal streams there mean equal outputs | **Regular 2,000,000 / 2,000,000 equal, Strict 2,000,000 / 2,000,000 equal** (negative control: the same comparison one lookup early differs on 1,980 of 2,000 lines) |
| the final streams (glyph, cluster, x advance) of the full fonts, every A ≡ 3 (mod 10) with every B in 0..999, plain and ss02 (`--mode exhaustive --shard 3 --shards 10`), plus a first smoke shard (A = 0, 200, 400, 600, 800) | **Regular 200,000 / 200,000 and Strict 200,000 / 200,000 equal**; smoke shard 10,000 / 10,000 |
| RT9's corpus on every rlig prefix, aligned around the new lookup (`--mode dynamic`: random A of 1..20 digits over B of 1..3 digits, leading zeros, limits, prose, packed lines, RT8's div3 / div3pack / packed / edge / near-limit lines; plain, ss01, ss02) | **Regular 845,550 and Strict 845,550 prefix streams, 0 different** (5,637 lines × 3 feature sets × 50 prefixes). At the KDIV_NULLS prefix the only changes are `kdnull` where v3.2's KDIV_COPY writes `kdnull` |
| RT8's left-context fuzz (`--mode context`, context_rt8's corpus, seed 88: short-A grid divisions after sums, products, divisions, over-limit operands, written answers, prose, every separator) | **Regular 12,000 and Strict 12,000 final streams equal** (6,000 lines × plain and ss02) |
| `test_div_v2` at K = 3 (random 3,000, lengths 180, edges 57, overflow 60, multi 300, every-b 1,980, exhaustive 134,200, context 1,980, ss02 8,353, with the Fraction property check) | **Regular 150,110 / 150,110, Strict 150,110 / 150,110; 0 aborts** (126,587 / 126,582 property checks) |
| HarfBuzz 2.6.4 packed lines (`packed_264_rt9.py`: n = 1..80 copies of 5 division bodies) | **400 lines, 0 outputs differ from v3.2**, so the fail-closed windows are v3.2's: `1/97=` 26, `1000/37=` 21, `12345678901234567890/77=` 10 copies before the first blank |
| forced-abort sweeps (`test_abort_engines.py --versions 2.6.4,3.4.0,11.0.0,14.2.1,15.2.0 --jobs 1`, plain and ss02) **PASS, both styles: 0 WRONG, 0 MISLEADING, 0 FALSE_MARK**; pending only on 15.2.0, as in v3.2. Budget-cut shapings, plain + ss02: Regular 2.6.4 / 3.4.0 / 11.0.0 8,001 + 3,452 each, 14.2.1 44,143 + 18,902, 15.2.0 55,975 + 24,684 (pending 13,862 + 3,938); Strict 8,421 + 3,582 each, 47,128 + 20,261, 59,538 + 26,360 (pending 15,334 + 4,286). Total 367,359. The counts are a little above RT9's v3.2 counts (Regular 7,682 on 2.6.4), because the new ops give the sweep more budgets to cut at |
| `test_invariants.py` (Regular, Strict, LCD; TTF and WOFF2; sanitizer) | **402 / 402 PASS**: KDIV_NULLS is Type 6 with no flag; `@WILD_KNULL` is 3 ranges; subtables 2,012 / 2,013 / 2,012 in 166 lookups; sanitizer check 9: GSUB dropped after 8 extra full aliased walks, 12.50% of the binding limit, all three styles |


## 6. Verdict

**SHIP.** `--copy-null prepass` is the default on this branch, and the shipped fonts in `glyphcalc/fonts` are rebuilt
with it.

- **It wins clearly.** Every short-A grid division gets 28 to 30 µs faster (run 1: `1000/37=` 0.947, `1/97=` 0.947,
  `17/50=` 0.927, `1000/123=` 0.944, `1/128=` 0.943, `999/999=` 0.953 of v3.2's time). That beats the 3% bar on every
  2-digit and 3-digit division in the list. Five short divisions on one line gain 7%. Long dividends, the one-digit
  divisor and the controls are unchanged. The profile shows where it comes from: KDIV_COPY 35 to 37 µs became 6 to 7 µs.
- **The output is v3.2's.** By construction (§3: KDIV_NULLS asks exactly KDIV_COPY's question, and KDIV_COPY's view
  is unchanged), and by measurement: 4,000,000 exhaustive lines, 400,000 final-stream lines, 1,691,100 aligned prefix
  streams and 24,000 left-context lines are all equal to v3.2. test_div_v2 passes 150,110 / 150,110 per style.
- **It stays fail-closed.** Any slot the pass leaves still meets KDIV_COPY with its v3.2 rules and fallback. The
  partial state equals a v3.2 cut inside KDIV_COPY. The forced-abort sweeps on five HarfBuzz versions find 0 WRONG /
  MISLEADING / FALSE_MARK.
- **Costs.**
  - 22 subtables (2,012 / 2,013 of 2,048; the margin goes from 58 to 36 / 35).
  - +1.4 KB GSUB, and +0.5 KB WOFF2 in Regular and LCD (+28 B in Strict).
  - About 0.2 points of 14.2.1's worst op share (28.908% → 29.14%).
  - One op per null slot on HarfBuzz ≤ 11: the worst share on 2.6.4 goes from 11.6% to 16.6%, still a sixth of the
    budget, and the 2.6.4 packed-line outputs are unchanged for n = 1..80.
  - Growth, glyph count and longest context are unchanged.
- **Not shipped: `--copy-null chain`.** It adds 1 subtable and measured within 0.5% of prepass. Its first rule ("right
  after a null slot") is not a restatement of KDIV_COPY's context, so it would need its own proof for no visible gain.
- **Not run here:** `run_all.sh` (CoreText, the browsers, all 24 engine sweeps); the orchestrator runs it after the
  merge. DirectWrite was not timed.

Proposed decision-log text (for the orchestrator to number after merging with speed-dummy):

> **KDIV_NULLS (speed-copy).** A forward Type 6 pass right before KDIV_COPY nulls the slots that read no digit, with one
> walk per slot instead of KDIV_COPY's eleven (`--copy-null prepass`, default). Output identical to v3.2 (4,000,000
> exhaustive lines, 1.69 M prefix streams, 24,000 left-context lines; test_div_v2 150,110 / 150,110 per style); abort
> sweeps on 2.6.4 / 3.4.0 / 11.0.0 / 14.2.1 / 15.2.0: 0 WRONG / MISLEADING / FALSE_MARK. Short-A grid divisions about
> 5% faster (28 µs); subtables 2,012 / 2,013; 14.2.1 worst op share 29.14%.

## 7. Files and merge notes

- `glyphcalc/src/div_grid.py`: `uses_null_pass`, `emit_null_slot_nested`, `emit_nulls`, the `copy_null` argument of
  `emit_classes`, `emit_copy` and `emit_grid_lookups`.
- `glyphcalc/src/constants.py`: `COPY_NULL_*`, `DEFAULT_COPY_NULL`, `LOOKUP_KDIV_NULLS`, `LOOKUP_KDIV_NULL_SLOT`,
  `KDIV_CLASS_WILD_NULL`, `KDIV_CLASS_COPY_SOURCE`, and `top_level_lookups(..., copy_null)`.
- `glyphcalc/src/gsub_program.py`, `glyphcalc/src/build_font.py`: the `--copy-null {v32,prepass,chain}` flag (anything but
  the default needs `--variant-name`). `--copy-null v32 --variant-name X` rebuilds v3.2's GSUB and GDEF byte for byte
  (MEASURED).
- `glyphcalc/tests/test_invariants.py`: KDIV_NULLS is Type 6 with no flag; `@WILD_KNULL` may use 3 glyph-ID ranges
  (`kdnull` sits after the grid block). The range check reads the wildcard KDIV_COPY actually uses.
- `research/artifacts/speed-copy/compare_streams.py`: the exhaustive and dynamic stream comparisons against v3.2;
  results in `research/artifacts/speed-copy/results/`.
- **Merge notes.**
  - KDIV_NULLS adds 22 subtables (Regular 1,990 → 2,012, Strict 1,991 → 2,013). If speed-dummy's CONFIRM / CASCADE /
    PAD change adds more than 35, the sum passes 2,048 (8 sanitizer walks): check `subtable_count` after the merge.
  - The fonts in `glyphcalc/fonts` and `glyphcalc/build` are rebuilt here. Rebuild them after the merge rather than
    merging the binaries.
  - The new lookups shift lookup indices: KDIV_NULL_SLOT comes after KDIV_UNPAD_A, and KDIV_NULLS before KDIV_COPY.
    Tools that name lookups (test_abort_engines, profile_lookups, the display map's `top_level_lookups`) follow
    automatically. RT9's `dynamic_streams.py` compares prefix k with prefix k, so between a KDIV_NULLS build and
    v3.2 use `compare_streams.py --mode dynamic`, which aligns the prefixes.
