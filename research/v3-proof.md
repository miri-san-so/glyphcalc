# v3 item 2.4: formal verification of the + / − engine

Track: `docs/versions/v3.md` §2.4. Branch `v3-proof`, started from main at v2.0 (c237314) and merged with main
at v2.1 (06c42cb). Independent review: research/v3-proof-review.md (branch `proof-review`, merged). Code in
`research/artifacts/v3/proof/`; it imports `glyphcalc/src` and `glyphcalc/tests/testlib.py` and changes
nothing there. Toolchain: python3, fontTools 4.53.1, uharfbuzz 0.57.0 (HarfBuzz 15.0.0). No other package.

Claim labels used here:
- **PROVEN**: established for every input of the stated set by a decision procedure (MDD identities), or
  by a short mathematical argument given here. A PROVEN statement about the font is a statement about
  the font **under the model** of §3; it is never stronger than the model.
- **MEASURED**: observed on the stated runs (shapings, timings). Says nothing about inputs not run.
- **ARGUED**: reasoned on paper, not machine-checked.

---

## 0. Verdict

**Proven, relative to a model of HarfBuzz 15.0 GSUB.** The model is an interpreter for the compiled
tables. It was validated glyph for glyph against uharfbuzz 15.0, on about 16 million final buffers and
on 161,000 per-lookup buffers (§3). An independent review (research/v3-proof-review.md, verdict SOUND
WITH CAVEATS) adds new seeds, an independent checker and the v2.1 font. The statement covers every bare
line `A op B =`, with op one of `+`, `-` and U+2212, and A and B each of 1 to n ASCII digits, leading zeros
allowed. On every such line, the font's rlig lookups produce glyphs whose outlines read `A op B =` followed
by exactly `str(int(A) op int(B))`. The shaping is assumed to complete (HarfBuzz's operation budgets are not
modelled). This is proven for the shipped v2.0 font (md5 0348a9b7…) and for the shipped **v2.1** font
(md5 a068b1c4…), each with n = 8: 3.7 × 10¹⁶ lines. It is also proven for test builds of the same generator
with an integer frame of W = 3, 4, 5 and 8 (n = W), and with W = 16 for |A| = |B| = 16. For those test
builds, a line where exactly one operand has W + 1 digits and the other has at most W is proven to display
unchanged. Two- to four-operand chains with decimals and a leading sign are proven only for 1-digit integer
parts with up to 1 fraction digit, and two-operand lines for up to 3 integer and 2 fraction digits. For the
chains, which shapes compute is taken from the test oracle. Multiplication, division, text around the
expression, other HarfBuzz versions, CoreText and DirectWrite remain tested, not proven.

The conditions travel with the word: wherever this document says **PROVEN** about a font, it means under
the HarfBuzz 15.0 model of §3, for shapings that complete, and as read through the build's display map
(§4; the review checked the display map against the glyph outlines for every glyph the slice ends on).

At W = 8 the test-build result covers 7.0 × 10¹⁷ lines, and the proof takes 77 CPU-seconds on a laptop (96 to 102 with the cell-partition assertion, §8).

The model is not taken on trust. It was validated glyph for glyph against uharfbuzz:
- the final buffer, on 15.9 million shapings. They include every input of the W = 3 slice with operands of up
  to 3 digits (39 of the 45 W = 3 shapes exhaustively; the 6 overflow shapes with 10⁷ inputs each were sampled,
  20,002 lines each) and every input of the shipped v2.0 font with operands of up to 3 digits (3.7 million),
  plus samples at W = 8, on the shipped font up to 8 digits, and on the extended slice;
- the buffer after each of the 23 rlig lookups, on 7,000 lines: 161,000 snapshots, 3,500 of the lines outside
  the proven slice;
- on the shipped v2.1 font (after the loader fix): every input with operands of up to 3 digits (3,696,300 lines,
  27/27 shapes exhaustive) plus 61,566 sampled lines up to 8 digits, and 57,500 per-lookup snapshots. With the
  v2.0 runs that makes 19.7 million final buffers and 218,500 per-lookup snapshots, all agreeing.

All of these agree. Planted defects are refuted with confirmed counterexamples (§5): 3 in the font, 3 in the
engine model and 1 in the specification here, 7 more in the review, and a planted hole in the checker itself
(a cell that loses an assignment) is refuted by the cell-partition assertion.

So the answer to §2.4's question is **yes, at W = 3 and well past it**. That is not "bounded exhaustive
testing": the W = 8 result covers 7 × 10¹⁷ inputs, far more than a test can run (at HarfBuzz's ~60 µs per
shaping, exhaustive testing at W = 8 would take ~1.3 million CPU-years). One caveat sets the limit of the
claim: the proof is only as good as the model, and the model is itself validated by testing (§4).

---

## 1. What is proven, exactly

**Theorem (PROVEN, under the model M of §3).** Let F be one of the fonts below, W its integer frame and n ≤ W.
For every line L = `A op B =`:
- with 1 ≤ |A|, |B| ≤ n,
- with every digit any of 0..9,
- and with op ∈ {`+`, `-`, U+2212},

the text displayed after running F's rlig lookups on L under M is `L + str(int(A) op int(B))`.

For the small-frame fonts, the theorem also covers every shape with max(|A|, |B|) = W + 1 and min(|A|, |B|) ≤ n:
there the displayed text is L. It does **not** cover both operands at W + 1 digits, any operand of W + 2 or more
digits, or any overflow shape on the shipped fonts (W = 160 there; no overflow shape was run).

| Font | Frame W | n | Shapes | Inputs covered | Verdict |
|---|---|---|---|---|---|
| `build/v2.0/W3` | 3 | 3 (+ one operand at 4) | 45 | 7.03 × 10⁷ | **PROVEN** |
| `build/v2.0/W4` | 4 | 4 (+ one operand at 5) | 72 | 7.04 × 10⁹ | **PROVEN** |
| `build/v2.0/W5` | 5 | 5 (+ one operand at 6) | 105 | 7.04 × 10¹¹ | **PROVEN** |
| `build/v2.0/W8` | 8 | 8 (+ one operand at 9) | 240 | 7.04 × 10¹⁷ | **PROVEN** |
| `build/v2.0/W16` | 16 | 16, largest shapes only (\|A\| = \|B\| = 16) | 3 | 3.0 × 10³² | **PROVEN** |
| shipped **v2.0** `GlyphCalc-Regular.ttf` (md5 0348a9b7…) | 160 | 3 (all shapes) | 27 | 3.70 × 10⁶ | **PROVEN** |
| shipped v2.0, same file | 160 | 8 (all shapes) | 192 | 3.70 × 10¹⁶ | **PROVEN** |
| `build/v2.1/W3` | 3 | 3 (+ one operand at 4) | 45 | 7.03 × 10⁷ | **PROVEN** |
| `build/v2.1/W8` | 8 | 8 (+ one operand at 9) | 240 | 7.04 × 10¹⁷ | **PROVEN** |
| shipped **v2.1** `GlyphCalc-Regular.ttf` (md5 a068b1c4…, main) | 160 | 3 (all shapes) | 27 | 3.70 × 10⁶ | **PROVEN** |
| shipped v2.1, same file | 160 | 8 (all shapes) | 192 | 3.70 × 10¹⁶ | **PROVEN** |

Every row has one path per shape. The rows W3, W8 (both generators) and the four shipped rows were re-run with the
cell-partition assertion of §4.5 (`results/prove_W3-v2.0_n3.json`, `prove_W8-v2.0_n8.json`, `prove_W3-v2.1_n3.json`,
`prove_W8-v2.1_n8.json`, `prove_shipped-v2.0_n3.json`, `prove_shipped-v2.0_n8.json`, `prove_shipped-v2.1_n3.json`,
`prove_shipped-v2.1_n8.json`): **0 broken cells** in every one. The W4, W5 and W16 rows and the older files without a
version in the name (`prove_W3_n3.json` …, `prove_shipped_n*.json`) are the v2.0 runs from before the assertion;
W16 was not re-run (memory budget). The review independently re-ran W8 and W16 on the v2.0 builds and v2.1 at
n = 3 and n = 8 with its own partition check: 0 broken cells, all PROVEN.

- **Small-frame fonts.** A font `build/<generator>/W<W>` is the unchanged generator with W integer digits:
  `build_font.build_font(max_digits=20, addsub_digits=W)`. Everything else is as shipped:
  - F = 8 fraction digits;
  - M = 4 chain operands;
  - x and ÷ with N = 20;
  - 3,109 glyphs, 135 lookups (v2.0).

  `addsub_digits` is an existing parameter, so `glyphcalc/src` is untouched. Builds are kept per generator
  version (`build/v2.0/`, `build/v2.1/`), so a font from an older `glyphcalc/src` is never mistaken for a current one.
  The v2.0 builds are W3 md5 393d744f612400065651ea0880a27f2f and W8 8ee1224e7445488cfa1dbb8e1eac5be5; the v2.1
  builds are W3 852c9b8342c79c4b71f9356579fcbe52 and W8 efefb7c57ca47ec61c5673660b91604c. All are reproducible with
  `SOURCE_DATE_EPOCH=1798000000`.
- **Shipped fonts.** These are the shipped binaries of v2.0 (extracted from c237314 with its display map) and v2.1
  (main), restricted to short operands. With `SOURCE_DATE_EPOCH=1798000000`, a default build from each version's
  `glyphcalc/src` is byte-identical to that version's shipped font (v2.0 md5 0348a9b73c7cc7d500a75b542b0852b2,
  v2.1 md5 a068b1c4d4d4ee239f6e3006747b3297), so the proof is also about the generator's output. All 169 rods are
  present. Operands of up to n digits leave the high rods unread, and the proof covers what the font does with
  them too: they must stay blank.

**Per-pass contracts (PROVEN, under M; form (a) of §2.4).** For every integer shape of the W = 3 slice (27 shapes,
3.7 × 10⁶ inputs), the layout and the docstring contracts of three passes hold, column by column. `contracts.py`
checks them:

| Pass | Contract |
|---|---|
| LAYOUT (after PAD) | One path; the buffer length depends only on the shape. |
| FETCH (after FETCH_4) | The rod of column k holds `rv{a_k ± b_k}`; rods that no operand reached are still unreal. |
| NORMALIZE | The rod of column k holds `ne{d}_{c}` with (d, c) = truncated_division(x_k + c_{k−1}). |
| RIPPLE | The rod of column k holds the k-th digit of \|A op B\| with the result's sign (`rs`/`rn`/`rnz`). |

With a defect planted, the first violated contract is the defective pass (§5).

---

## 2. Method, and why not the two obvious ones

**Plain enumeration** of the inputs is the existing exhaustive test (v1: 2.46 million cases at N = 3, D33). It
costs ~60 µs per shaping, so 10^(2W) inputs per shape × 3W² shapes: about 4 minutes at W = 3 and about
1.3 million CPU-years at W = 8. Here it serves only as the baseline and as the model validation (§4).

**One transducer for the whole cascade** (form (b) of §2.4) cannot scale, whatever the tool. **PROVEN**, by a
Myhill–Nerode argument:
- Any finite automaton that reads the displayed line left to right and accepts exactly the correct lines
  `A+B=C`, with |A|, |B| ≤ W, needs at least 10^W states.
- Take two different W-digit strings A and A' (leading zeros allowed). The suffix `0=` + str(int(A)) is accepted
  after `A+` and rejected after `A'+`, because distinct W-digit strings have distinct values. So no two of the
  10^W prefixes may share a state. (The pairs (`A+`, `0=` + str(int(A))) form a fooling set, so the bound holds
  for nondeterministic automata too.)
- The same bound holds for any one-way transducer that computes the result in a single left-to-right sweep.

So a monolithic automaton has about 10³ states at W = 3 (feasible), 10⁸ at W = 8 (beyond a Python tool) and
10¹⁶⁰ for the shipped W = 160. This is not a defect of the font: it is the price of reading the operands in text
order. The GSUB cascade itself never pays it, because each pass reads at constant distance across the
layout. Only *composing* the passes into one sequential machine does.

**Symbolic simulation** (what was built). It is the BDD idea from hardware verification (Bryant 1986;
symbolic trajectory evaluation), applied to the shaping buffer:

1. **Shapes.** A shape fixes (|A|, |B|, op). The digits become free variables a_0, b_0, a_1, b_1, …,
   **ordered by column from the units digit**, the way a carry propagates.
2. **Run the passes on sets of buffers.** Every rlig lookup runs once on a buffer whose cells are *sets of
   glyphs with guards*: `{glyph: MDD over the digits}`, with disjoint guards. An MDD is a reduced, ordered,
   hash-consed decision diagram with 10-way branches.
   - Context matching becomes an MDD formula. It is exact even where a glyph's skip status (GDEF class under
     IgnoreLigatures) depends on the digits: the matcher is a small dynamic programme over (position, elements
     matched) that carries guards.
   - A decision that changes the **layout** (a Type 2 insertion whose length depends on the digits) would split
     the buffer into paths. None does: every shape stays **one path** through all 23 lookups. This is itself a
     proven fact: the layout of a bare + / − line depends on its shape only.
3. **Compare with the specification**, all inputs at once.
   - The specification is exact integer arithmetic. It is built as MDDs by a ripple-carry / ripple-borrow over
     the same variables, with the sign from the final borrow of A − B.
   - The final buffer is partitioned by the displayed length of every cell ("length classes": at most W + 1 per
     shape).
   - In each class, two things must be unsatisfiable: a displayed length ≠ |L| + |expected result|, and a
     displayed character ≠ the expected one.
   - Reduced ordered decision diagrams are canonical, so "unsatisfiable" is the test `node == FALSE`.
   - A satisfiable mismatch yields a concrete counterexample, which is then re-run.

The column order keeps every diagram small. For each cell, the result digit is a function of the digits of its
column and a carry/borrow/sign state of constant width. MEASURED: the largest single-cell MDD has 441 nodes at
W = 3, 952 at W = 5, 1,711 at W = 8 and 3,735 at W = 16. That is roughly linear in W, against 10^W for (b).

This is form (a) and form (b) of §2.4 combined:
- the *end-to-end* statement is an equivalence check against the oracle's transducer (b), done per layout,
  which avoids the 10^W blow-up;
- the *per-pass contracts* are (a), checked by the same machinery.

---

## 3. The model M of HarfBuzz GSUB

`gsub_model.py` interprets the **compiled** GSUB and GDEF tables, as fontTools reads them from the TTF. It never
reads the feature file, so it sees what HarfBuzz sees:
- the subtable formats feaLib chose: ChainContext format 2 and 3, ReverseChainSingle format 1;
- the coverage and class tables;
- the lookup flags;
- the Type 7 extension wrappers;
- the order of the rlig lookups.

The semantics follow HarfBuzz 15.0's `apply_forward` / `apply_backward` and `hb-ot-layout-gsubgpos.hh`
(research/01, research/05 §1.2):

- **Lookup order.** The rlig lookups of DFLT/dflt run in lookup-index order, one pass each. The font registers
  23; the display features are off by default.
- **Forward passes** (types 1, 2, 3, 6) build an output buffer left to right.
  - At each glyph the flags do not skip, the subtables are tried in order, and within a format 2/3 subtable
    the rules are tried in order. The first match wins.
  - Type 6 **backtrack reads the output buffer** (glyphs this pass has rewritten). **Lookahead reads the
    unprocessed input.**
  - Nested lookups apply their subtables directly to the glyph at the record's position, with no glyph-property
    check (`apply_recurse_func`).
  - The cursor then moves past the input.
  - `ignore` rules match with no records: they stop the lookup at that glyph.
- **Type 8** runs in place, right to left. **Backtrack reads unprocessed glyphs; lookahead reads glyphs this
  pass has already rewritten.** It is never nested.
- **Skipping.** `check_glyph_property` is implemented as: GDEF class → props, then
  `props & flags & IgnoreFlags`; for marks, MarkAttachmentType and UseMarkFilteringSet. It applies to the
  current glyph and to every backtrack, input and lookahead step.
  - The font uses flag 4 (IgnoreLigatures: FETCH_t, SEAL) and flag 12 (also IgnoreMarks: the x view passes).
  - It has no mark filtering set. The model supports one, but no run exercised it.
- **Format 2 class 0** is every glyph absent from the ClassDef, as in `get_class`.
- **Type 3** under feature value 1 selects alternate 0 (CLOSURE, a no-op).
- **Only what rlig can reach is read.** The model loads the lookups reachable from the rlig feature, directly
  or through SubstLookupRecords (in any script). Every other lookup is loaded as an *unreachable* stub, and
  applying or nesting a stub raises. v2.1 added Type 4 ligature lookups under the off-by-default ss02 (D55),
  which the first version of the loader refused to read, so it could not load v2.1 at all (review ISSUE 1,
  fixed). With the stub, an unmodelled lookup can never be skipped silently. `test_path_split.py` checks that
  applying a stub raises.
- **Not modelled:** max_ops / max_len budgets and aborts, unsafe-to-break flags (no glyph effect), Unicode
  normalisation, and default-ignorables. Type 4 and Type 5 lookups raise an error if reachable from rlig;
  neither font has one there. Input sequences longer than one glyph also raise; the fonts have none.
- **Path splits.** A decision whose output length differs between assignments splits the path
  (`forward_pass`, `restrict_cells`). No proven shape ever splits (one path per shape in every run), so the
  proofs never execute that branch (review ISSUE 7). `test_path_split.py` exercises it on a purpose-built font:
  a value-dependent Type 2 insertion followed by a Type 6 rule whose backtrack reads the inserted glyphs. All
  1,100 two- and three-digit lines split into 4 and 8 paths and agree with uharfbuzz glyph for glyph; the
  paths partition the inputs and every cell partitions its path guard (MEASURED,
  `results/test_path_split.json`). A `restrict_cells` that does not conjoin the path guard makes the test fail.

**Validation against uharfbuzz (MEASURED).** `validate_model.py`, HarfBuzz 15.0.0, the same TTF file, glyph ids
compared.

| Check | Font | Lines | Disagreements |
|---|---|---|---|
| Final buffer, model vs uharfbuzz (every input of the slice; 39/45 shapes exhaustive, 20,000 random inputs + 2 corners for each of the 6 overflow shapes with 10⁷ inputs) | W3 (v2.0 build) | 10,416,312 | **0** |
| Same lines, uharfbuzz decoded vs testlib `Oracle.render` | W3 (v2.0 build) | 10,416,312 | **0** |
| Per pass: buffer after **each of the 23 rlig lookups** (HarfBuzz `end lookup N` messages) | W3 (v2.0 build) | 4,000 lines × 23 = 92,000 snapshots | **0** |
| of which beyond the proven slice (testlib generators: 790 with decimals, 797 x or ÷, 1,834 with text before/after) | W3 (v2.0 build) | 2,000 lines | **0** |
| Final buffer, model vs uharfbuzz and vs Oracle (30/240 shapes exhaustive, i.e. \|A\| + \|B\| ≤ 5; 2,000 random inputs + 2 corners for every other shape) | W8 (v2.0 build) | 1,716,720 | **0** |
| Per pass, after each of the 23 rlig lookups (500 of the lines beyond the slice) | W8 (v2.0 build) | 1,000 lines × 23 = 23,000 snapshots | **0** |
| Final buffer, model vs uharfbuzz and vs Oracle, every input with ≤ 3-digit operands (27/27 shapes exhaustive) | shipped v2.0 | 3,696,300 | **0** |
| Final buffer, operands of up to 8 digits (shapes with ≤ 10³ inputs exhaustive, 300 random + 2 corners for the rest) | shipped v2.0 | 61,566 | **0** |
| Final buffer, extended slice (§6), 20 random lines per shape, model vs uharfbuzz and vs Oracle | W3 (v2.0 build) | 45,540 | **0** |
| Per pass, after each of the 23 rlig lookups (1,000 of the lines beyond the slice) | shipped v2.0 | 2,000 lines × 23 = 46,000 snapshots | **0** |
| **Total, v2.0 fonts** | | **15,936,438 final buffers; 7,000 lines × 23 = 161,000 per-pass snapshots** | **0** |
| Final buffer, model vs uharfbuzz and vs Oracle, every input with ≤ 3-digit operands (27/27 shapes exhaustive) | **shipped v2.1** | 3,696,300 | **0** |
| Per pass, after each of the 23 rlig lookups (1,000 of the lines beyond the slice) | **shipped v2.1** | 2,000 lines × 23 = 46,000 snapshots | **0** |
| Final buffer, operands of up to 8 digits (shapes with ≤ 10³ inputs exhaustive, 300 random + 2 corners for the rest) | **shipped v2.1** | 61,566 | **0** |
| Per pass (250 of the lines beyond the slice) | **shipped v2.1** | 500 lines × 23 = 11,500 snapshots | **0** |

uharfbuzz reported no abort on any shaping of the `validate_model.py` runs (they count aborts), so the unmodelled
budgets never bound there.

**Independent re-validation (review §3, MEASURED).** The review re-ran `validate_model.py` on the v2.0 W3 build
with a new seed (10,416,312 lines and 23,000 per-pass snapshots, 0 disagreements); validated the v2.1 font with
its own uharfbuzz loop and a Python-integer oracle (114,318 lines at n = 3 and 24,966 at n = 8, 0 mismatches;
9,200 per-pass snapshots, 0 disagreements); and ran a checker written from scratch with no repository imports
(16,312 adversarial and random lines on each of v2.0 and v2.1, and 5,816 on W3, 0 mismatches; with a
deliberately wrong oracle it fails every line, so it can fail).

Three things follow from the table:
- The per-pass trace checks each **lookup** separately. A model error in one pass cannot hide behind a later pass
  that happens to repair it.
- The trace lines outside the slice exercise rules the proof never reaches (x, ÷, decimals, chains), so the model
  is validated on more of the program than the theorem uses.
- With the proof's identity "model = specification" on every one of these inputs, the final-buffer check also
  shows that the MDD specification and testlib's Oracle agree on all 15.9 million (MEASURED).

---

## 4. What the proof rests on (trust base)

1. **The model M is HarfBuzz.** MEASURED, not proven: §3's validation.
   - On the v2.0 W3 build it covers 39 of the 45 shapes exhaustively (the 6 overflow shapes with 10⁷ inputs were
     sampled), and on the shipped v2.0 and v2.1 fonts every input with operands of up to 3 digits, glyph for glyph.
   - At W = 8 it is exhaustive for |A| + |B| ≤ 5 and sampled above that. On the shipped fonts up to 8 digits it is
     sampled. The per-pass trace adds 161,000 snapshots.
   - The semantic rules in §3 are uniform: no special case depends on W or on the digits.

   So a divergence at W = 8 would need a HarfBuzz behaviour that appears only in longer buffers. The candidates
   are budgets (not modelled; no abort was observed) and the 64-glyph *input* cap (the font has no input longer
   than one glyph). ARGUED.
2. **The MDD package** (`mdd.py`, ~300 lines) is correct. ARGUED: it is the textbook algorithm. It is also tested
   indirectly: every one of the 15.9 million validation inputs evaluates the symbolic result through these MDDs and
   agrees with HarfBuzz.
3. **The display map** of the build (`*.display.json`, written by `build_font`) says what each glyph shows. The
   space glyph shows U+0020, the only space-like character a proven line contains. The review checked it against
   the TTF's own outlines for every glyph that can appear in a final buffer of the slice (W3 n = 3, v2.1 n = 8):
   0 problems. So for the slice this item is checked, not trusted (glyf outlines only; not COLR or a browser).
5. **Every assignment is compared.** The final comparison reads each assignment of a path through every cell's
   guards; an assignment missing from a cell would be compared nowhere, and the proof would be vacuous for it.
   `prove_shape` now asserts that the guards of every final cell are pairwise disjoint and cover the path guard,
   and a violation makes the shape REFUTED (review ISSUE 2). PROVEN: 0 broken cells in every run of §1.
4. **The specification** is ordinary arithmetic, cross-checked against the oracle on every validated input.

---

## 5. The checker can fail (mutation check)

`mutation_check.py` (v2.0 W3 build, operands of up to 2 digits plus the overflow shapes, 24 shapes) plants one
defect at a time. Each must be REFUTED. A font or engine mutant's counterexample is confirmed by running the
mutated model on that line; a spec mutant's is confirmed by the oracle siding with the real model. All 8 behave
as required (MEASURED, `results/mutation_check_W3_n2.json`):

| Mutant | Verdict | Shapes refuted | Counterexample: shown / expected |
|---|---|---|---|
| control (no defect) | PROVEN | 0/24 | (none) |
| font: NORMALIZE writes digit 6 for column sum 7 | REFUTED | 12/24 | `0+7=6` / `0+7=7` |
| font: RIPPLE writes 4 for positive digit 5 | REFUTED | 12/24 | `0+5=4` / `0+5=5` |
| font: every FETCH_2 read one glyph too close | REFUTED | 18/24 | `1+0=0` / `1+0=1` |
| engine: Type 8 lookahead sees pre-pass glyphs | REFUTED | 12/24 | `0+0=` / `0+0=0` |
| engine: lookup flags ignored (no IgnoreLigatures) | REFUTED | 18/24 | `0+0=⁇` / `0+0=0` |
| engine: Type 6 backtrack reads the input, not the output | REFUTED | 12/24 | `0+0=` / `0+0=0` |
| spec: + specified as A + B + 1 | REFUTED | 4/24 | model `0+0=0`, oracle `0+0=0`, spec `0+0=1` |

**Re-run on the v2.1 W3 build, with a ninth mutant** (`results/mutation_check_W3-v2.1_n2.json`, MEASURED): the
control is PROVEN and all 8 defects are REFUTED with the same confirmed counterexamples and the same counts
(2,940; 3,560; 3,335,640; 36,300; 3,336,300; 36,300; 12,100 counterexamples). The ninth mutant attacks the
checker, not the font:

| Mutant | Verdict | Shapes refuted | Counterexamples | Broken cells |
|---|---|---|---|---|
| checker: one final cell of every path loses one glyph's guard | REFUTED | 24/24 | **0** | 24 |

With 0 counterexamples, this mutant would have been PROVEN without the cell-partition assertion of §4.5: the
dropped assignments are compared nowhere. The assertion turns that vacuous pass into a refutation.

**The review's seven further mutants** (research/v3-proof-review.md §5, MEASURED; W3, n = 3 with overflow,
45 shapes) are narrower: one table entry of RIPPLE or FETCH_2, a NORMALIZE carry dropped only into the tens
column, a ZEROS lookahead one element short, and SEAL rules that fire only when the result is exactly 0 or
exactly −7 (fewer than 0.004% of the inputs). All seven are refuted with counterexamples confirmed by a
concrete run. On the 18 shapes small enough to enumerate, the prover's counterexample **count** equals the
brute-force count exactly, and for three of them it equals a closed form over all 45 shapes. So the mismatch
guard is neither over- nor under-approximated.

The three engine mutants matter most. They show that the proof depends on exactly the HarfBuzz details §2.4
named as risks: Type 8 lookahead on rewritten glyphs, IgnoreLigatures, and output-sensitive backtrack. They
also show that the model gets these details right, since the unmutated model agrees with uharfbuzz everywhere
in §3.

**Localisation.** `contracts.py --plant K` runs the per-pass contracts on a mutated font (W = 3, n = 2):

| Planted defect | FETCH | NORMALIZE | RIPPLE |
|---|---|---|---|
| NORMALIZE | 0 | 2,940 inputs | 2,940 inputs |
| RIPPLE | 0 | 0 | 3,560 inputs |
| FETCH_2 | 35,670 inputs | 35,670 inputs | 35,670 inputs |

In each case the first contract that breaks is the pass that holds the defect.

---

## 6. Extended slice: decimals, a leading sign, chains (PROVEN, small widths)

`prove_chains.py` and `spec_chain.py` extend the slice to the whole v2 + / − grammar (D52) on a bare line:

    [' ' s] n op n [op n [op n]] =     n = digit{1..i} ['.' digit{1..f}],  op ∈ {+, -, U+2212},  s ∈ {-, U+2212}

- A leading sign needs a space before it (RT5-B1), so a signed line starts with one space.
- Some shapes must show nothing: the hyphen guard (two consecutive ASCII `-` operators) and the other syntax
  rules. Whether a shape computes is **not** independently specified: it is read from testlib's Oracle on one
  probe line per shape (all digits 1), on the ASSUMPTION that the decision depends on the layout only. A shape
  the Oracle rejects is then proven to display unchanged. That part of §6 is therefore circular with respect to
  the Oracle (review ISSUE 8): what is proven is "the font computes exactly the shapes the Oracle computes, and
  computes them correctly", not that the Oracle's choice of shapes is the right one.
- The result is specified by exact arithmetic: scale = the longest fraction; P − N, where P and N are the sums
  of the positive and negative terms (multi-operand ripple, carries up to M − 1); then sign, integer part
  without leading zeros, and `.` + scale digits. The result is never `-0`.

| Font | Operands | Integer digits | Fraction digits | Shapes (computing, per the Oracle) | Inputs | Verdict | Sampled vs uharfbuzz / Oracle |
|---|---|---|---|---|---|---|---|
| W3 (v2.0 build) | 2..4 | 1 | 0..1 | 1,548 (1,284) | 1.19 × 10¹⁰ | **PROVEN**, computing set from the Oracle | 30,960 lines (20 per shape): 0 / 0 |
| W3 (v2.0 build) | 2 | 1..3 | 0..2 | 729 (729) | 1.37 × 10¹¹ | **PROVEN**, computing set from the Oracle | 14,580 lines (20 per shape): 0 / 0 |

---

## 7. What is NOT covered

- **x and ÷.** Not proven. The x grid (MUL_FILL / CSA / CARRY / READ) and the ÷ transducer run in the same model,
  and the per-pass trace (§3) agrees with HarfBuzz on 797 x and ÷ lines, but there is no specification or
  check for them.
  - Multiplication is the hard case for this method. A product digit depends on Θ(W) digit pairs, and the
    carry-save state grows with the row count.
  - A product's middle digit has no small MDD under any variable order: Bryant 1991 proves the exponential lower
    bound for binary multiplication.
  - The approach would still work at small N (N ≤ 4 or so), but it does not scale the way + / − does.
- **Overflow beyond one operand at W + 1.** Only shapes with exactly one operand of W + 1 digits and the other of
  at most n digits are proven to display unchanged, and only on the test builds. Both operands at W + 1, any
  operand of W + 2 or more digits, and the shipped fonts' 161-digit overflow are tested, not proven.
- **Which chain shapes compute.** Taken from testlib's Oracle (§6), not independently specified.
- **Decimals, signs, chains beyond §6's widths.** Proven only at the small widths of §6. Longer chains and
  fractions are expected to behave like §2 (column order, linear MDDs) but were not run. ARGUED.
- **Context around the expression.** Not proven: text before or after, several expressions on a line, the RT1–RT5
  guards (`2+2= 5`, `1 000+1=`, look-alikes, words, strict mode). Each would add shapes, but the guards are
  open-ended. The per-pass trace does include such lines (the generator puts text before and after), and they
  agree.
- **Aborts and budgets.** Not modelled. The theorem is about a shaping that completes. HarfBuzz 15.0 completed every
  validation shaping, but nothing here proves it completes for every input of the slice at large W. Fail-closed
  behaviour under aborts (D33, D51) remains a *tested* property (abort sweeps), not a proven one.
- **Other engines.** Not covered: CoreText (D29 growth cap, its own semantics), DirectWrite, and HarfBuzz versions
  other than 15.0. The model follows HarfBuzz 15.0; older versions differ in budgets, not in the semantics used
  here (research/01), but that is ARGUED, not checked. The proof says nothing about CoreText.
- **The Strict and LCD builds.** Not run. The tool takes any TTF; they differ in the boundary rules (not exercised by
  a bare line) and COLR layers (no GSUB effect).
- **Rendering.** The proof ends at the glyph sequence and the display map. The review checked the display map
  against the glyf outlines for the slice's final glyphs; COLR layers, advances in context and what a browser
  paints are tested elsewhere (D25–D27, the outline decoder).
- **Layouts that depend on digit values.** None occurs in the slice. The path-split code that would handle one is
  checked only by the unit test of §3, not by any proof run.

---

## 8. Scaling (MEASURED)

MacBook (10 cores, 16 GB), one process per run, measured at 23:20 IST after the v2.1 test run had eased
(load average 2.5 to 8.6). Each row is one `prove_addsub.py` run (`results/prove_*.json`). The same runs made
earlier, under a load average of 14 to 18 with swapping, took 2.5 to 6× longer: 472 s wall for W = 8. CPU
seconds are the better measure.

| Run | Shapes | Inputs covered | Wall s | CPU s | Peak RSS | Max s / shape | Largest cell MDD | Paths / shape |
|---|---|---|---|---|---|---|---|---|
| W3 font, n = 3 + overflow | 45 | 7.0 × 10⁷ | 1.9 | 1.9 | 79 MB | 0.12 | 441 | 1 |
| W4 font, n = 4 + overflow | 72 | 7.0 × 10⁹ | 5.3 | 5.2 | 106 MB | 0.34 | 699 | 1 |
| W5 font, n = 5 + overflow | 105 | 7.0 × 10¹¹ | 13.4 | 12.5 | 152 MB | 0.49 | 952 | 1 |
| W8 font, n = 8 + overflow | 240 | 7.0 × 10¹⁷ | 77.0 | 76.7 | 337 MB | 1.7 | 1,711 | 1 |
| W16 font, \|A\| = \|B\| = 16 only | 3 | 3.0 × 10³² | 25.4 | 25.3 | 1,131 MB | 10.4 | 3,735 | 1 |
| shipped (W = 160), n = 3 | 27 | 3.7 × 10⁶ | 1.8 | 1.8 | 104 MB | 0.14 | 441 | 1 |
| shipped, \|A\| = \|B\| = 8 only | 3 | 3.0 × 10¹⁶ | 4.4 | 4.4 | 276 MB | 1.7 | 1,711 | 1 |
| shipped, n = 8 (all shapes) | 192 | 3.7 × 10¹⁶ | 66.9 | 66.5 | 338 MB | 1.7 | 1,711 | 1 |
| W3 font, pairs: i ≤ 3, f ≤ 2, signs (§6) | 729 | 1.4 × 10¹¹ | 56.9 | 56.4 | 209 MB | | 936 | 1 |
| W3 font, chains: M ≤ 4, i = 1, f ≤ 1 (§6), under load | 1,548 | 1.2 × 10¹⁰ | 845 | 409 | 176 MB | | 1,129 | 1 |
| baseline: exhaustive uharfbuzz + model + Oracle, W3, under load | 45 | 1.04 × 10⁷ checked | 612 | (2 workers) | | | | |

**With the cell-partition assertion** (§4.5; these runs were made at 00:00–00:05 IST, load average about 8–11):

| Run | Shapes | Inputs | Wall s | CPU s | Peak RSS | Largest cell MDD | Paths / shape | Broken cells |
|---|---|---|---|---|---|---|---|---|
| W3, v2.0 build | 45 | 7.0 × 10⁷ | 2.0 | 2.0 | 85 MB | 441 | 1 | 0 |
| W3, v2.1 build | 45 | 7.0 × 10⁷ | 2.2 | 2.2 | 82 MB | 441 | 1 | 0 |
| W8, v2.0 build | 240 | 7.0 × 10¹⁷ | 106.8 | 101.7 | 333 MB | 1,711 | 1 | 0 |
| W8, v2.1 build | 240 | 7.0 × 10¹⁷ | 100.0 | 96.3 | 346 MB | 1,711 | 1 | 0 |
| shipped v2.0, n = 3 | 27 | 3.7 × 10⁶ | 2.6 | 2.6 | 112 MB | 441 | 1 | 0 |
| shipped v2.0, n = 8 | 192 | 3.7 × 10¹⁶ | 97.8 | 92.2 | 377 MB | 1,711 | 1 | 0 |
| shipped v2.1, n = 3 | 27 | 3.7 × 10⁶ | 1.9 | 1.9 | 108 MB | 441 | 1 | 0 |
| shipped v2.1, n = 8 | 192 | 3.7 × 10¹⁶ | 95.8 | 91.9 | 379 MB | 1,711 | 1 | 0 |

The assertion costs about 25 to 40% at n = 8 (77 → 96–102 CPU-seconds at W = 8), part of it from the higher
load. v2.1 changes nothing the + / − slice reaches: the same shapes give the same diagram sizes.

Fitted on W = 4..8, total CPU grows like W^3.9: about W² shapes, each costing about W². The largest single shape
grows like W^2.6 (W = 8 → 16). Extrapolated, n = W = 16 on the full slice would take about 20 CPU-minutes.
This was not run.

**Where the cost comes from.**
- **No exponential term in our runs.** Every shape stayed one path (W = 3 to 16), so the layout never forked. The per-cell MDDs grow roughly
  linearly (441 → 3,735 nodes from W = 3 to 16).
- **Count of runs.**
  - The number of shapes is 3·W² (plus the overflow shapes).
  - The buffer has |A| + |B| + 2F + R + 6 cells, where R = W + F + 1. That is 40 cells at W = 3, 55 at W = 8,
    and 207 on the shipped frame for 8-digit operands.
  - Every pass touches every cell.
  - So one shape costs about (cells) × (passes) × (MDD operation cost).
- **The dominant passes** are the three that combine information from the whole line. Profiled at W = 8 for
  8 − 8 (under load; the shares matter, not the seconds):

  | Pass | Share of simulation time | What it combines |
  |---|---|---|
  | RIPPLE | 0.45 s of ~0.95 s | the sign decided by the leftmost non-zero column with the borrow from the right |
  | ZEROS | 0.29 s | "all higher columns are zero" for leading-zero blanking |
  | SEAL / REVEAL | 0.07 s each | the result-length classes |

  FETCH is cheap (0.03 s): its windows are long, but every cell in them has a single glyph.
- **The comparison step** (length classes × characters) adds 25 to 40% on top of the simulation.
- **Total time** grew like W³ to W⁴ for the full slice in our runs (shapes × per-shape cost), not like 10^W. This is
  a measured trend for W = 3 to 16, not a proven bound.
- **Memory** is the first limit. The package never garbage-collects nodes or clears its operation caches within a
  shape, so the largest W = 16 shape peaks at 1.1 GB. A W = 32 shape would exceed the 3 GB this run was
  allowed (~4× the nodes), so it was not attempted. Clearing caches between passes is the obvious next step.
- **The shipped 169-rod frame** costs time, not diagram size: for the same operand lengths its MDDs are
  identical to the small frame's (441 nodes at n = 3, 1,711 at n = 8). Its long FETCH windows only add constant
  cells to walk.

---

## 9. Verdict

**PROVEN at W = 3, and up to W = 8 for the full slice, relative to the HarfBuzz 15.0 model of §3, for shapings
that complete, and as read through the display map.** The model agrees with uharfbuzz on 15.9 million final
buffers on the v2.0 fonts (39 of the 45 W = 3 shapes exhaustively; the 6 overflow shapes sampled), on
3,757,866 on v2.1, and on every one of 218,500 per-lookup snapshots (161,000 on v2.0, 57,500 on v2.1). The method is symbolic
simulation over column-ordered MDDs, not enumeration. Its cost grew polynomially in W in our runs (W = 3 to 16):
the W = 8 proof takes 77 to 102 CPU-seconds for 7 × 10¹⁷ inputs. A monolithic transducer (form (b)) provably needs
≥ 10^W states. On the shipped **v2.0** (md5 0348a9b7…) and **v2.1** (md5 a068b1c4…) fonts it proves every + / −
line with operands of up to 8 digits (3.7 × 10¹⁶ inputs each). An independent review found the proof SOUND WITH
CAVEATS; its two code findings (the v2.1 loader, the unchecked cell partition) are fixed and its wording
findings are applied here.

Recommendations for v3:
- Keep `prove_addsub.py --frame 3/8`, `mutation_check.py` and `test_path_split.py` as a fast regression proof
  next to the exhaustive test. The W = 3 and W = 8 runs take about 2 s and 100 s. They read only the compiled TTF.
- Re-run the tool on the v3 tiered-rod build (item 2.2), which changes FETCH, before adoption. The loader reads
  only what rlig can reach, so new display features do not block it (they did for v2.1 before the fix). A new
  lookup type reachable from rlig, or a layout that depends on digit values, would need model work: the first
  raises, the second runs code that only the unit test of §3 has exercised.
- x and ÷ remain tested, not proven (§7).

---

## 10. Thesis paragraph (proposed wording)

> We also asked whether "tested" can be strengthened to "proven" for the adder. GSUB application under
> HarfBuzz was modelled as an interpreter for the compiled tables. Its semantics are the ones the
> construction relies on: Type 8 lookahead reads glyphs already rewritten in the same pass, Type 6 backtrack
> reads the output buffer, glyphs are skipped by GDEF class under the lookup flags, and lookups nest. The
> interpreter agreed glyph for glyph with uharfbuzz (HarfBuzz 15.0) on about 16 million shapings and on all
> 161,000 per-lookup intermediate buffers we compared. We then ran the font's 23 lookups *symbolically*: every
> digit is a variable, and every buffer cell is a set of glyphs guarded by multi-valued decision diagrams
> ordered by digit column. Comparing the result with exact integer arithmetic is then a canonical-form
> identity. In this model the + / − engine is **proven** correct for every two-operand expression on a bare
> line with operands of up to 8 digits (7 × 10¹⁷ inputs, about 80 to 100 CPU-seconds), and so are the shipped v2.0
> and v2.1 fonts for operands of up to 8 digits. Planted defects in the font, in the engine model and in the
> specification were all refuted with concrete counterexamples. A single automaton for the whole cascade
> would need at least 10^W states, by a Myhill–Nerode argument. Column-ordered symbolic simulation avoids
> this, and its cost grew polynomially in W in our runs (W = 3 to 16). The proof is relative to the model,
> which is validated by testing, not proven, and to shapings that complete, since operation budgets are not
> modelled. It covers neither multiplication and division, nor text around an expression, nor budget aborts,
> nor CoreText. Those remain tested properties.

Claims in that paragraph and where they come from:
- "agreed … about 16 million … 161,000": MEASURED, §3 (v2.0 fonts; v2.1 adds 3,757,866 lines and 57,500 snapshots).
- "proven … up to 8 digits", "the shipped v2.0 and v2.1 fonts": PROVEN under the model, for completed
  shapings, through the display map, §1.
- "planted defects … all refuted": MEASURED, §5 (8 here, 7 in the review, 1 against the checker).
- "≥ 10^W states": PROVEN, §2.
- "grew polynomially … in our runs": MEASURED, §8; one path per shape was observed, not proven.

---

## 10a. Draft decision-log entry (not yet in DECISION-LOG.md)

**D59. Formal verification of + / − (proof relative to a validated HarfBuzz 15.0 model).**

- **Before.** The + / − engine was *tested*: exhaustively for short operands (D33: 2.46 million cases at N = 3),
  randomly for long ones, plus abort sweeps. "For all inputs up to the width" was a research item (v3 §2.4),
  and research/05 Corollary 2c argued it decidable in principle through one transducer.
- **After.** It is *proven* relative to a model of HarfBuzz 15.0 GSUB, for shapings that complete, through the
  display map. For every bare `A op B =` (op `+`, `-`, U+2212; 1 ≤ |A|, |B| ≤ n, leading zeros allowed) the
  font displays the line followed by exactly `str(int(A) op int(B))`. Proven for the shipped v2.0 and v2.1 fonts
  with n = 8 (3.7 × 10¹⁶ lines each), for test builds with W = 3, 4, 5, 8 (n = W, plus one operand at W + 1
  displaying unchanged) and W = 16 (|A| = |B| = 16 only), and for short signed decimal chains (§6; which chain
  shapes compute is taken from the Oracle). The method is symbolic simulation over column-ordered MDDs; one
  transducer (form (b)) is rejected because it provably needs ≥ 10^W states. x, ÷, text around the expression,
  aborts, other HarfBuzz versions, CoreText and DirectWrite stay tested, not proven.
- **Evidence.**
  - Proofs: research/artifacts/v3/proof/results/prove_*.json, all PROVEN, one path per shape, 0 broken cell
    partitions (asserted since the review). W = 8: 7.0 × 10¹⁷ inputs in 77 to 102 CPU-seconds.
  - Model validation (MEASURED): 15.9 million final buffers and 161,000 per-lookup snapshots on the v2.0 fonts,
    3,757,866 lines and 57,500 snapshots on v2.1, 0 disagreements with uharfbuzz 15.0 and 0 with the Oracle, 0 aborts.
  - Mutants: 7 planted defects (3 font, 3 engine, 1 spec) all REFUTED with confirmed counterexamples; a checker
    mutant that drops an assignment from a cell is REFUTED only by the partition assertion (0 counterexamples);
    the review's 7 narrower mutants all REFUTED, with prover counterexample counts equal to brute force.
  - Independent review: research/v3-proof-review.md, verdict SOUND WITH CAVEATS, no soundness hole. Its issues 1
    (v2.1 loader) and 2 (partition invariant) are fixed in code, 7 (path split) has a unit test, and 3–6, 8, 9
    (wording) are applied in this document.
- **Status.** Research result on branch `v3-proof`. No font change. The proof is a regression check to re-run on
  any GSUB change to + / − (first: v3 tiered rods, §2.2).

---

## 11. Reproduction

    cd research/artifacts/v3/proof
    python3 build_fonts.py --frames 3,4,5,8,16          # small-frame fonts into build/<generator>/ (git-ignored)
    python3 test_path_split.py                          # path splits and unreachable lookups vs uharfbuzz (~5 s)
    python3 prove_addsub.py --frame 3 --width 3         # results/prove_W3-v2.1_n3.json   (~2 s)
    python3 prove_addsub.py --frame 8 --width 8         # results/prove_W8-v2.1_n8.json   (~100 s)
    python3 prove_addsub.py --frame 16 --width 16 --diagonal
    python3 prove_addsub.py --shipped --width 3         # the shipped TTF
    python3 prove_addsub.py --shipped --width 8 --diagonal
    python3 prove_addsub.py --shipped --width 8         # v2.1, 192 shapes, ~70 s
    # v2.0: git show c237314:glyphcalc/fonts/GlyphCalc-Regular.ttf > build/shipped-v2.0/GlyphCalc-Regular.ttf
    #       git show c237314:glyphcalc/build/GlyphCalc-Regular.display.json > build/shipped-v2.0/GlyphCalc-Regular.display.json
    python3 prove_addsub.py --ttf build/shipped-v2.0/GlyphCalc-Regular.ttf \
        --display build/shipped-v2.0/GlyphCalc-Regular.display.json --label shipped-v2.0 --frame 160 --no-overflow --width 8
    python3 validate_model.py --frame 3 --width 3 --trace 4000          # ~11 min, 2 workers
    python3 validate_model.py --frame 8 --width 8 --max-inputs 100000 --samples 2000 --trace 1000   # ~5 min
    python3 validate_model.py --shipped --width 3 --trace 2000          # ~14 min, exhaustive
    python3 validate_model.py --shipped --width 8 --max-inputs 1000 --samples 300
    python3 mutation_check.py --frame 3 --width 2
    python3 contracts.py --frame 3 --width 3; python3 contracts.py --frame 3 --width 2 --plant 1   # 2, 3
    python3 prove_chains.py --frame 3 --operands 4 --integer 1 --fraction 1 --validate 20
    python3 prove_chains.py --frame 3 --operands 2 --integer 3 --fraction 2 --validate 20

Files:

| File | Purpose |
|---|---|
| `mdd.py` | the decision-diagram package |
| `gsub_model.py` | the HarfBuzz model |
| `spec.py`, `spec_chain.py` | slices and specifications |
| `prove_addsub.py`, `prove_chains.py` | provers |
| `validate_model.py` | model vs uharfbuzz |
| `mutation_check.py` | planted defects |
| `contracts.py` | per-pass contracts |
| `test_path_split.py` | unit test of path splits and unreachable-lookup stubs |
| `../proof-review/` | the independent review's code and results (research/v3-proof-review.md §8) |
| `build_fonts.py` | small-frame fonts |
| `proof_constants.py` | shared strings |
| `results/*.json` | every run quoted here |

---

## 12. Re-run on the v3.0 tiered default engine (2026-12-24, D56)

v3.0 makes the tiered + / − rods the default engine (PAD gives each chain a short tier of W1 + F + 1 = 29 rods,
W1 = 20; short FETCH_1..4 hide each operand; EXPAND (Type 2, `ovf1` -> 141 glyphs) and UNHIDE (Type 1) run only when
an integer part exceeds W1; FETCH_1L..4L (Type 8, IgnoreLigatures) re-hide into the long family). Generator tag is now
`v3.0` (`proof_constants.GENERATOR_TAG`); the v2.0 / v2.1 result files are untouched.

**What changed in the tooling (MEASURED where a number is given).**

- `gsub_model.py`: `FontModel(ttf_path, display_path=None)` now takes the rlig lookup names from the display map's
  `top_level_lookups` (tiered or single-frame list of that very font); without the key it falls back to the
  v2 single-frame list. The model needed no new lookup semantics: Type 2 (length-changing, path split by length),
  Type 1, and Type 8 with IgnoreLigatures plus the GDEF ligature glyph class were already modelled (`forward_pass`,
  `is_skipped`). On a tiered W = 3, W1 = 1 build the model shapes `12+34=` as 36 glyphs after the short FETCH
  (one `ovf1`), 38 after EXPAND, as HarfBuzz does, and the 29 lookup indices map one-to-one to the 29 names.
- `build_fonts.py`: the engine is explicit. `ensure_font(frame, tier1=None)` builds the v2 single frame with
  `tier1_digits=None, variant_name="W<W>"` (dir `build/v3.0/W<W>`, label `W<W>-v3.0`); `--tier1 W1` (0 < W1 < W)
  builds the tiered engine (`variant_name="W<W>T<W1>"`, dir `build/v3.0/W<W>t<W1>`, label `W<W>t<W1>-v3.0`).
  `prove_addsub.py`, `validate_model.py`, `mutation_check.py` gained `--tier1`; all loaders pass the display map.
- `check_expand.py` (new): per shape, whether any cell can hold `ovf1` after the short FETCH under a non-FALSE guard,
  and the buffer lengths before and after EXPAND.

**Is EXPAND exercised by the shipped font? (MEASURED, `results/expand_*.json`).** On the shipped Regular
(W1 = 20) no shape of the n <= 8 slice reaches `ovf1`: 0 of 192 shapes, no length change. So the shipped-font proofs
below say nothing about EXPAND; they cover the short-tier path as the shipped binary compiles it (FETCH_1..4, UNHIDE, FETCH_1L..4L as loaded
from the font), with EXPAND present in the lookup list but never changing a buffer. The claim "W1 overflow is correct" rests on the small tiered frames
below, where `ovf1` is reached by 42 of 45 shapes (W3, W1 = 1), 33 of 45 (W3, W1 = 2), 213 of 240 (W8, W1 = 3),
192 of 240 (W8, W1 = 4), each with one path (the buffer length depends on the shape, not on the digits) and the
length change modelled faithfully (never treated as identity).

**Commands and results (MEASURED; HarfBuzz 15.0.0, uharfbuzz 0.57.0; shared machine under load).**

| Run (cd research/artifacts/v3/proof) | Verdict | Shapes | Inputs | Broken cells | Paths | Wall s |
|---|---|---|---|---|---|---|
| `prove_addsub.py --shipped --width 3` (W = 160, W1 = 20) | PROVEN | 27 | 3,696,300 | 0 | 1 | 1.5 |
| `prove_addsub.py --shipped --width 8` | PROVEN | 192 | 3.70 x 10^16 | 0 | 1 | 70.5 |
| `validate_model.py --shipped --width 3 --trace 2000 --workers 3` | AGREE | 27 (all exhaustive, 3,696,300 shapings) | | | | 279 |
| `prove_addsub.py --frame 3 --width 3` (single frame, v2 engine) | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 1.9 |
| `prove_addsub.py --frame 3 --tier1 1 --width 3` | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 2.0 |
| `prove_addsub.py --frame 3 --tier1 2 --width 3` | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 2.0 |
| `prove_addsub.py --frame 8 --width 8` (single frame) | PROVEN | 240 | 7.04 x 10^17 | 0 | 1 | 83.5 |
| `prove_addsub.py --frame 8 --tier1 3 --width 8` | PROVEN | 240 | 7.04 x 10^17 | 0 | 1 | 78.4 |
| `prove_addsub.py --frame 8 --tier1 4 --width 8` | PROVEN | 240 | 7.04 x 10^17 | 0 | 1 | 77.5 |
| `validate_model.py --frame 3 --tier1 1 --width 3 --trace 4000 --workers 3` | AGREE | 45 (39 exhaustive, 10,416,312 shapings) | | | | 493 |
| `mutation_check.py --frame 3 --width 2` (single frame) | all 9 as expected | 24 | | | | 11 |
| `mutation_check.py --frame 3 --tier1 1 --width 2` | all 9 as expected | 24 | | | | not timed |

Validation details: the shipped run compared 58,000 per-lookup snapshots (2,000 lines x 29 lookups) and found 0
model-vs-HarfBuzz glyph mismatches, 0 oracle mismatches, 0 HarfBuzz aborts; the W3, W1 = 1 run compared 116,000
snapshots (4,000 lines), also 0 and 0 and 0. The 6 non-exhaustive shapes of that run (those too large to enumerate) were sampled at 20,000 inputs each.
Extra mutant, ad hoc (not saved as a result file): replacing EXPAND by identity in the W3, W1 = 1 model is REFUTED
(9 of 24 shapes, first counterexample `0+00=`, confirmed against the oracle), so the checker does see the
tiered lookup. `test_path_split.py` re-run: unchanged result.

**Caveats, stated plainly.**

1. The shipped-font proof does not exercise EXPAND / the long tier (n <= 8 < W1 = 20). A shipped-font proof at
   n = 21 and above (to reach `ovf1`) was not run; the tiered behaviour on overflow is shown by the small tiered
   frames (same generator, W1 < W), not on the W = 160 binary itself.
2. The tiered small frames are different binaries from the shipped font. The proof transfers by the generator being
   the same code with only (W, W1) changed; this is ARGUED, not proven.
3. `contracts.py` (per-pass contracts) was not re-run on tiered builds; its pass names assume the single-frame
   pipeline.
4. The W = 16 diagonal row was not re-run. The mutant checks above ran at the smallest size (W = 3, n = 2).

## 13. Re-run on the v3.0 font with `=?` (2026-12-24, D57 draft)

v3.0 on `v3-rc` now draws a recognised `=` without a result as `=?` (research/v3-qmark-v2.md §14): CONFIRM's `=`
states and the sealed `eqDone` draw the mark, and REVEAL_EQ (Type 8, IgnoreLigatures, right after REVEAL) turns a
sealed `=` next to a visible result glyph into the plain `eqShown`. The display text of every `=` state is `=`, so
the spec as it stood could not tell a `=?` left next to its result from a plain `=`. Generator tag `v3.0-qmark`
(`proof_constants.GENERATOR_TAG`); the §12 result files are untouched.

**Tooling changes.**
- `prove_addsub.load_display`: the display map's `qmark_glyphs` show `=` followed by `constants.QMARK_SENTINEL`.
  Every proven line of the slice has a result, so its `=` must be the plain `eqShown`; a mark left there is a
  character the spec does not expect, a broken cell. `display_has_qmark(display_path)` tells the tools a build has
  the mark.
- `spec.Shape(..., qmark)` / `slice_shapes(..., qmark)`: in a `=?` build an overflow shape (an operand of W + 1
  digits) expects exactly the sentinel after the `=` (recognised, no result), not nothing.
- `validate_model.py` and `mutation_check.py`: the oracle renders with `mark_qmark` for a `=?` build.
- The model needed no change: it takes the lookup list (30 rlig lookups now) from the display map, and REVEAL_EQ is
  an ordinary Type 8 lookup with IgnoreLigatures.

**Results (MEASURED; HarfBuzz 15.0.0, uharfbuzz; shared machine).**

| Run (cd research/artifacts/v3/proof) | Verdict | Shapes | Inputs | Broken cells | Paths | Wall s |
|---|---|---|---|---|---|---|
| `prove_addsub.py --shipped --width 3` (W = 160, W1 = 20, `=?`) | PROVEN | 27 | 3,696,300 | 0 | 1 | 1.6 |
| `validate_model.py --shipped --width 3 --trace 2000 --workers 2` | AGREE | 27 (all exhaustive, 3,696,300 shapings) | | | | 282 |
| `prove_addsub.py --frame 3 --width 3` (single frame) | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 1.9 |
| `prove_addsub.py --frame 3 --tier1 1 --width 3` | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 2.1 |
| `prove_addsub.py --frame 3 --tier1 2 --width 3` | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 2.1 |
| `validate_model.py --frame 3 --tier1 1 --width 3 --trace 4000 --workers 2` | AGREE | 45 (39 exhaustive, 10,416,312 shapings) | | | | 418 |
| `mutation_check.py --frame 3 --width 2` | all 9 as expected | 24 | | | | not timed |
| `mutation_check.py --frame 3 --tier1 1 --width 2` | all 9 as expected | 24 | | | | not timed |

The shipped validation compared 60,000 per-lookup snapshots (2,000 lines x 30 lookups, REVEAL_EQ included), the
W3 / W1 = 1 one 120,000; 0 model-vs-HarfBuzz glyph mismatches, 0 oracle mismatches (oracle with the mark), 0 aborts.
Before the spec knew about the mark, the small frames were REFUTED on their overflow shapes only (`0000−00=` drew
`=?`, the old spec expected nothing): that is the intended behaviour, now specified.

**Does the proof see the mark? (MEASURED, ad hoc, not saved as a result file.)** With REVEAL_EQ removed from the
shipped model, `12+34=` shows `=` + mark + `46`, and `prove_shape` REFUTES all 27 shapes of n = 3. So the PROVEN
verdict above includes "no `=?` next to a result" for the slice.

**Not re-run:** the n = 8 proofs, `prove_chains.py`, `contracts.py` and `check_expand.py` on the `=?` build.


## 14. Re-run on the v3.0 font with the division grid (2026-12-24, D58 draft)

v3.0 on `v3-rc` now also divides by a two-digit divisor (research/v3-div-v2.md §11): 19 more top-level lookups
(KDIV_COPY … KDIV_FREAD between MUL_READ and LOCAL, 18 of them under `rlig`; KDIV_FORM under `ss02` after CONFIRM),
mark filtering sets in the grid's read and comparison passes, and new glyphs after `eqShown` / `qmarkTail`.
Generator tag `v3.0-qmark-div2` (`proof_constants.GENERATOR_TAG` now names K); the §12 and §13 result files are
untouched.

**Tooling change.** `gsub_model.pipeline_names` skips KDIV_FORM with the other display lookups (`ss02`, not
`rlig`), so the k-th `rlig` lookup is again the k-th non-display pipeline name. Nothing else was needed: the model
loads every `rlig` lookup of the font (48 now). The grid's lookups never match a `+` / `−` shape, because no grid
glyph is reachable from one, but they are loaded and run on every input like the others.

**Results (MEASURED; HarfBuzz 15.0.0, uharfbuzz; shipped Regular md5 57ac5ee1…, the committed font).**

| Run (cd research/artifacts/v3/proof) | Verdict | Shapes | Inputs | Broken cells | Paths | Wall s |
|---|---|---|---|---|---|---|
| `prove_addsub.py --shipped --width 3` (W = 160, W1 = 20, `=?`, K = 2) | PROVEN | 27 | 3,696,300 | 0 | 1 | 1.9 |
| `validate_model.py --shipped --width 3 --trace 2000 --workers 2` | AGREE | 27 (all exhaustive, 3,696,300 shapings) | | | | 279 |
| `prove_addsub.py --frame 3 --width 3` (single frame, with the grid) | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 2.3 |
| `prove_addsub.py --frame 3 --tier1 1 --width 3` | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 2.4 |
| `prove_addsub.py --frame 3 --tier1 2 --width 3` | PROVEN | 45 | 7.03 x 10^7 | 0 | 1 | 2.4 |
| `mutation_check.py --frame 3 --width 2` | all 9 as expected | 24 | | | | not timed |

The shipped validation compared 96,000 per-lookup snapshots (2,000 lines x 48 lookups, the grid's included), with
0 model-vs-HarfBuzz glyph mismatches, 0 oracle mismatches and 0 aborts.

**Not re-run:** the n = 8 proofs, `prove_chains.py`, `contracts.py`, `check_expand.py` and the small-frame
validation on the grid build. Division itself is not in the proof's scope; it is tested (`test_div_v2`, the
HarfBuzz suites, coverage and the abort sweeps), not proven.


## 15. Regression on the final v3.0 RC font (n = 8)

Run by the orchestrator on the final release-candidate Regular font (md5 7c1e3656724d2c67e3afc4678e1700ae: tiers, `=?`
stacked:D, the K = 2 division grid and the RT7 F1 inert glyph), with `prove_addsub.py --shipped --width 8` and
`validate_model.py --shipped --width 8 --max-inputs 1000 --samples 300`.

- **Proof (PROVEN):** 192 shapes, 3.70 × 10¹⁶ inputs, one path per shape, 0 broken cell partitions, 72 s (71.5 CPU-s),
  peak 378 MB. Results: `results/prove_shipped-v3.0-qmark-div2_n8.json`.
- **Model validation (AGREE, MEASURED):** 61,566 lines over all 192 shapes (9 exhaustive), 0 glyph mismatches against
  uharfbuzz 15.0.0, 0 text mismatches against the Oracle, 0 aborts. Results: `results/validate_shipped-v3.0-qmark-div2_n8.json`.
- **Scope unchanged:** + / − with operands of up to 8 digits never reach the long tier (EXPAND), so the long tier still
  rests on the small-frame argument of §12. ×, ÷, the grid, text around the expression, aborts and other engines stay tested.

---

## 16. Regression on the v3.1 candidate (K = 3, compacted)

Font: `GlyphCalcK3-Regular.ttf`, built with `--div-digits 3 --div-trim --compact-gsub all` on the v3.0 tag, md5
`e9b08e719b0e89a2f3dd5e217812dabd` (copied to `build/shipped-v3.1-candidate/`, git-ignored). The shipped v3.1 has the same GSUB;
only the post glyph names differ. The font has 164 lookups and 1,990 subtables, all behind Extension wrappers (lookup type 7):
1,822 format 1, 29 class-based format 2 (ChainContext) and 18 format 3 (MEASURED, fontTools count). Commands (from
`research/artifacts/v3/proof`, `--ttf build/shipped-v3.1-candidate/GlyphCalcK3-Regular.ttf --display .../GlyphCalcK3-Regular.display.json
--label shipped-v3.1-candidate --frame 160`):

| Check | Shapes | Inputs | Seconds (MEASURED) | Verdict |
|---|---|---|---|---|
| `prove_addsub --width 3 --no-overflow` | 27 | 3,696,300 | 1.9 | PROVEN, 0 broken cell partitions, one path per shape |
| `prove_addsub --width 8 --no-overflow` | 192 | 3.70 × 10^16 | 66.6 (66.3 CPU-s, peak 345 MB) | PROVEN, 0 broken cell partitions, one path per shape |
| `validate_model --width 3 --trace 2000` | 27 (all exhaustive) | 3,696,300 shaped lines + 2,000 trace lines (96,000 lookup steps) | 297.8 | AGREE: 0 glyph mismatches vs uharfbuzz 15.0.0, 0 oracle mismatches, 0 aborts, 0 trace disagreements |
| `validate_model --width 8 --max-inputs 1000 --samples 300` | 192 (9 exhaustive) | 61,566 lines | 50.3 | AGREE: 0 / 0 / 0 |
| `mutation_check --frame 3 --width 2` | 24 | n/a | 15.6 | control PROVEN, all 8 mutants REFUTED (as expected) |
| `test_path_split.py` | n/a | 1,100 lines | about 5 | passed, 0 mismatches |

- **Model change (none to gsub_model.py).** The existing model already reads Extension wrappers and class-based ChainContext format 2
  (ClassDef class 0 = every glyph not in the ClassDef, as HarfBuzz `ClassDef::get_class`), so no lookup was skipped. The only code
  change is `validate_model.py`, which gained `--ttf/--display/--label` (as `prove_addsub.py` already had) to take an external font;
  the Oracle widths are those of the shipped W = 160 frame.
- **Reading.** The compacted font passes the same proof and the same model-versus-HarfBuzz agreement as the v3.0 RC (§15), with
  identical shape counts. The same scope limits as §15 apply (+ / − up to 8 digits only; the long tier, ×, ÷ and other engines
  rest on other tests). The mutation check runs on the generated W3 frame, not on the candidate font (ESTIMATE of coverage:
  it tests the checker, which is font-independent).
- Results: `results/prove_shipped-v3.1-candidate_n3.json`, `_n8.json`, `results/validate_shipped-v3.1-candidate_n3.json`, `_n8.json`
  (and `.log`), `results/mutation_check_W3-v3.0-qmark-div2_n2.json` (overwritten, same file name as before) and `results/test_path_split_v3.1-candidate.json`.

## 17. Regression on the shipped v3.1 font (orchestrator, 2026-12-24)

Font: the shipped `glyphcalc/fonts/GlyphCalc-Regular.ttf` of v3.1 (md5 `0799ac13d4b31be419d28705d4840e28`, Version 3.100, unique
`uXXXX.<n>` post names, glyph-ID map `glyphcalc/build/GlyphCalc-Regular.glyphids.json`).

- **Model fix first.** With the `uXXXX.<n>` names the model could not match any glyph to the display map, and `prove_addsub` did not
  finish (stopped after 10 minutes). `gsub_model.FontModel` now reads the internal names from the glyph-ID map
  (`constants.load_glyph_id_names`) before any table is decompiled. GSUB refers to glyphs by ID, so this changes nothing the model runs.
- **n = 8 with the overflow shapes.** `prove_addsub --width 8` (W + 1 overflow shapes included) on a copy of the shipped font with the
  internal names written back (GSUB bytes identical to the shipped font, checked): **PROVEN**, 240 shapes, 0 broken cell partitions,
  one path per shape, 1,222 s (1,183 CPU-s, peak 1,354 MB; MEASURED on a loaded machine). The overflow shapes cost 30 to 40 s each.
- **Directly on the shipped file** (with the model fix): `prove_addsub --width 3 --no-overflow` PROVEN; `validate_model --width 2`
  AGREE, 36,300 inputs, 0 glyph mismatches against uharfbuzz 15.0.0, 0 Oracle mismatches, 0 aborts (MEASURED).
- **Reading.** v3.1's compaction and new names leave + and − proven for every operand up to 8 digits, as in v3.0 (§15).

## 18. Regression on the shipped v3.2 font (orchestrator, 2026-12-24)

Font: the shipped `glyphcalc/fonts/GlyphCalc-Regular.ttf` of v3.2 (md5 `2061052a1086f9bce186dd34211144c9`, Version 3.200; the
frequency subtable order of D63, which reorders KDIV_CASCADE and KDIV_FREAD only). Run directly on the shipped file, reading the
internal names from the glyph-ID map (§17):

- `prove_addsub --width 8 --no-overflow --frame 160 --label shipped-v3.2`: **PROVEN**, 192 shapes, 0 broken cell partitions, one path
  per shape, 97.5 s (MEASURED, on a machine shared with other agents).
- **Reading.** D63 touches only division lookups, and the + / − paths never enter them, so this regression is expected to hold. It does:
  + and − stay proven for every operand up to 8 digits on the v3.2 GSUB. The W + 1 overflow shapes were not re-run for v3.2; they were
  PROVEN on v3.1 (§17) and the lookups they use are byte-identical in v3.2 (RT9: only lookups 127 and 141 differ from v3.1).
