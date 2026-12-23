# v3 item 2.4: formal verification of the + / − engine

Track: `docs/versions/v3.md` §2.4. Branch `v3-proof`, based on main at v2.0 (c237314). Code in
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

**PROVEN at W = 3, and beyond it: W = 4, 5, 8 (full slice), W = 16 (largest shapes only), and the shipped
v2.0 font itself for every operand length up to 8 digits.**

For every line that is exactly `A op B =`, with `op` one of `+`, `-`, `−` (U+2212) and A, B of 1..W digits
(leading zeros allowed), the compiled GSUB program displays `A op B =` followed by the exact result
(`str(A op B)`): no leading zeros, `-` when negative. When one operand has W + 1 digits, it displays the line
unchanged. Under the model of §3, this holds for all 7.0 × 10¹⁷ such lines at W = 8, and the proof takes 77
CPU-seconds on a laptop.

The model is not taken on trust. It was validated glyph for glyph against uharfbuzz:
- the final buffer, on 15.9 million shapings. This includes every input of the W = 3 slice up to 3 digits
  (10.4 million with the overflow shapes) and every input of the shipped font with operands of up to 3 digits
  (3.7 million), plus samples at W = 8, on the shipped font up to 8 digits, and on the extended slice;
- the buffer after each of the 23 rlig lookups, on 7,000 lines: 161,000 snapshots, 3,500 of the lines outside
  the proven slice.

All of these agree. Planted defects are refuted with confirmed counterexamples (§5): 3 in the font, 3 in the
engine model, 1 in the specification.

The proof is about the + / − engine on a bare line. It does **not** cover x, ÷, aborts, CoreText, DirectWrite
or text around the expression (§7). The extended slice (§6) adds decimals, a leading sign and chains of up to
4 operands at small widths.

So the answer to §2.4's question is **yes, at W = 3 and well past it**. That is not "bounded exhaustive
testing": the W = 8 result covers 7 × 10¹⁷ inputs, far more than a test can run (at HarfBuzz's ~60 µs per
shaping, exhaustive testing at W = 8 would take ~1.3 million CPU-years). One caveat sets the
limit of the claim: the proof is only as good as the model, and the model is itself validated by testing (§4).

---

## 1. What is proven, exactly

**Theorem (PROVEN, under the model M of §3).** Let F be one of the fonts below, W its integer frame and n ≤ W.
For every line L = `A op B =`:
- with 1 ≤ |A|, |B| ≤ n,
- with every digit any of 0..9,
- and with op ∈ {`+`, `-`, U+2212},

the text displayed after running F's rlig lookups on L under M is `L + str(int(A) op int(B))`.

For the small-frame fonts, the theorem also covers every shape with max(|A|, |B|) = W + 1 and min(|A|, |B|) ≤ n:
there the displayed text is L.

| Font | Frame W | n | Shapes | Inputs covered | Verdict |
|---|---|---|---|---|---|
| `build/W3` | 3 | 3 (+ overflow 4) | 45 | 7.03 × 10⁷ | **PROVEN** |
| `build/W4` | 4 | 4 (+ overflow 5) | 72 | 7.04 × 10⁹ | **PROVEN** |
| `build/W5` | 5 | 5 (+ overflow 6) | 105 | 7.04 × 10¹¹ | **PROVEN** |
| `build/W8` | 8 | 8 (+ overflow 9) | 240 | 7.04 × 10¹⁷ | **PROVEN** |
| `build/W16` | 16 | 16, largest shapes only (\|A\| = \|B\| = 16) | 3 | 3.0 × 10³² | **PROVEN** |
| shipped `glyphcalc/fonts/GlyphCalc-Regular.ttf` (v2.0, md5 0348a9b7…) | 160 | 3 (all shapes) | 27 | 3.70 × 10⁶ | **PROVEN** |
| shipped, same file | 160 | 8, largest shapes only | 3 | 3.0 × 10¹⁶ | **PROVEN** |
| shipped, same file | 160 | 8 (all shapes) | 192 | 3.70 × 10¹⁶ | **PROVEN** |

- **Small-frame fonts.** A font `build/W<W>` is the unchanged generator with W integer digits:
  `build_font.build_font(max_digits=20, addsub_digits=W)`. Everything else is as shipped:
  - F = 8 fraction digits;
  - M = 4 chain operands;
  - x and ÷ with N = 20;
  - 3,109 glyphs, 135 lookups.

  `addsub_digits` is an existing parameter, so `glyphcalc/src` is untouched and the shipped build is unchanged
  (nothing to md5-check).
- **Shipped font.** This is the shipped binary, restricted to short operands. A `SOURCE_DATE_EPOCH=1798000000`
  rebuild from this branch's `glyphcalc/src` is byte-identical to it (md5 0348a9b73c7cc7d500a75b542b0852b2),
  so the proof is also about the generator's output. The small-frame builds are reproducible the same way
  (W3 md5 393d744f612400065651ea0880a27f2f, W8 8ee1224e7445488cfa1dbb8e1eac5be5). Its 169 rods are all present.
  Operands of up to n digits leave the high rods unread, and the proof covers what the font does with them
  too: they must stay blank.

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
- Take two different prefixes `A+` and `A'+`. The suffix `0=A` is accepted after the first and rejected after the
  second, so no two of the 10^W prefixes may share a state.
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
- **Not modelled:** max_ops / max_len budgets and aborts, unsafe-to-break flags (no glyph effect), Unicode
  normalisation, and default-ignorables. Type 4 and Type 5 lookups raise an error; the font has none.
  Input sequences longer than one glyph also raise; the font has none.

**Validation against uharfbuzz (MEASURED).** `validate_model.py`, HarfBuzz 15.0.0, the same TTF file, glyph ids
compared.

| Check | Font | Lines | Disagreements |
|---|---|---|---|
| Final buffer, model vs uharfbuzz (every input of the slice; 39/45 shapes exhaustive, 20,000 random inputs + 2 corners for each of the 6 overflow shapes with 10⁷ inputs) | W3 | 10,416,312 | **0** |
| Same lines, uharfbuzz decoded vs testlib `Oracle.render` | W3 | 10,416,312 | **0** |
| Per pass: buffer after **each of the 23 rlig lookups** (HarfBuzz `end lookup N` messages) | W3 | 4,000 lines × 23 = 92,000 snapshots | **0** |
| of which beyond the proven slice (testlib generators: 790 with decimals, 797 x or ÷, 1,834 with text before/after) | W3 | 2,000 lines | **0** |
| Final buffer, model vs uharfbuzz and vs Oracle (30/240 shapes exhaustive, i.e. \|A\| + \|B\| ≤ 5; 2,000 random inputs + 2 corners for every other shape) | W8 | 1,716,720 | **0** |
| Per pass, after each of the 23 rlig lookups (500 of the lines beyond the slice) | W8 | 1,000 lines × 23 = 23,000 snapshots | **0** |
| Final buffer, model vs uharfbuzz and vs Oracle, every input with ≤ 3-digit operands (27/27 shapes exhaustive) | shipped | 3,696,300 | **0** |
| Final buffer, operands of up to 8 digits (shapes with ≤ 10³ inputs exhaustive, 300 random + 2 corners for the rest) | shipped | 61,566 | **0** |
| Final buffer, extended slice (§6), 20 random lines per shape, model vs uharfbuzz and vs Oracle | W3 | 45,540 | **0** |
| Per pass, after each of the 23 rlig lookups (1,000 of the lines beyond the slice) | shipped | 2,000 lines × 23 = 46,000 snapshots | **0** |
| **Total** | | **15,936,438 final buffers; 7,000 lines × 23 = 161,000 per-pass snapshots** | **0** |

uharfbuzz reported no abort on any shaping of the `validate_model.py` runs (they count aborts), so the unmodelled
budgets never bound there.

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
   - At W = 3, and on the shipped font up to 3 digits, it covers every input exhaustively, glyph for glyph.
   - At W = 8 it is exhaustive for |A| + |B| ≤ 5 and sampled above that. On the shipped font up to 8 digits it is
     sampled. The per-pass trace adds 161,000 snapshots.
   - The semantic rules in §3 are uniform: no special case depends on W or on the digits.

   So a divergence at W = 8 would need a HarfBuzz behaviour that appears only in longer buffers. The candidates
   are budgets (not modelled; no abort was observed) and the 64-glyph *input* cap (the font has no input longer
   than one glyph). ARGUED.
2. **The MDD package** (`mdd.py`, ~300 lines) is correct. ARGUED: it is the textbook algorithm. It is also tested
   indirectly: every one of the 15.9 million validation inputs evaluates the symbolic result through these MDDs and
   agrees with HarfBuzz.
3. **The display map** of the build (`*.display.json`, written by `build_font`) says what each glyph shows. The
   space glyph shows U+0020, the only space-like character a proven line contains.
4. **The specification** is ordinary arithmetic, cross-checked against the oracle on every validated input.

---

## 5. The checker can fail (mutation check)

`mutation_check.py` (W = 3 font, operands of up to 2 digits plus the overflow shapes, 24 shapes) plants one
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
  rules. Whether a shape computes depends on its layout only. It is read from the Oracle on one probe line
  per shape, and such a shape is then proven to display unchanged.
- The result is specified by exact arithmetic: scale = the longest fraction; P − N, where P and N are the sums
  of the positive and negative terms (multi-operand ripple, carries up to M − 1); then sign, integer part
  without leading zeros, and `.` + scale digits. The result is never `-0`.

| Font | Operands | Integer digits | Fraction digits | Shapes (computing) | Inputs | Verdict | Sampled vs uharfbuzz / Oracle |
|---|---|---|---|---|---|---|---|
| W3 | 2..4 | 1 | 0..1 | 1,548 (1,284) | 1.19 × 10¹⁰ | **PROVEN** | 30,960 lines (20 per shape): 0 / 0 |
| W3 | 2 | 1..3 | 0..2 | 729 (729) | 1.37 × 10¹¹ | **PROVEN** | 14,580 lines (20 per shape): 0 / 0 |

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
- **Rendering.** The proof ends at the glyph sequence and the display map. Outlines, advances and what a browser
  paints are tested elsewhere (D25–D27, the outline decoder).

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

Fitted on W = 4..8, total CPU grows like W^3.9: about W² shapes, each costing about W². The largest single shape
grows like W^2.6 (W = 8 → 16). Extrapolated, n = W = 16 on the full slice would take about 20 CPU-minutes.
This was not run.

**Where the cost comes from.**
- **No exponential term.** Every shape stays one path, so the layout never forks. The per-cell MDDs grow roughly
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
- **Total time** grows like W³ to W⁴ for the full slice (shapes × per-shape cost), not like 10^W.
- **Memory** is the first limit. The package never garbage-collects nodes or clears its operation caches within a
  shape, so the largest W = 16 shape peaks at 1.1 GB. A W = 32 shape would exceed the 3 GB this run was
  allowed (~4× the nodes), so it was not attempted. Clearing caches between passes is the obvious next step.
- **The shipped 169-rod frame** costs time, not diagram size: for the same operand lengths its MDDs are
  identical to the small frame's (441 nodes at n = 3, 1,711 at n = 8). Its long FETCH windows only add constant
  cells to walk.

---

## 9. Verdict

**PROVEN at W = 3, and up to W = 8 for the full slice, under a HarfBuzz model that agrees with uharfbuzz on every
input of the W = 3 slice (15.9 million shapings in all) and on every one of 161,000 per-lookup snapshots.** The method is symbolic simulation over
column-ordered MDDs, not enumeration. It scales polynomially: the W = 8 proof takes 77 CPU-seconds for 7 × 10¹⁷
inputs, and a monolithic transducer (form (b)) is shown to need ≥ 10^W states. On the shipped v2.0 font it proves
every + / − line with operands of up to 8 digits (3.7 × 10¹⁶ inputs).

Recommendations for v3:
- Keep `prove_addsub.py --frame 3/8` and `mutation_check.py` as a fast regression proof next to the exhaustive
  test. The W = 3 and W = 8 runs take about 2 s and 80 s. They read only the compiled TTF.
- Re-run the tool on the v3 tiered-rod build (item 2.2), which changes FETCH, before adoption. The tool needs
  no change for that: it reads whatever GSUB the font has.
- x and ÷ remain tested, not proven (§7).

---

## 10. Thesis paragraph (proposed wording)

> We also asked whether "tested" can be strengthened to "proven" for the adder. GSUB application under
> HarfBuzz was modelled as an interpreter for the compiled tables. Its semantics are the ones the
> construction relies on: Type 8 lookahead reads glyphs already rewritten in the same pass, Type 6 backtrack
> reads the output buffer, glyphs are skipped by GDEF class under the lookup flags, and lookups nest. The
> interpreter agreed glyph for glyph with uharfbuzz (HarfBuzz 15.0) on 15.9 million shapings and on all
> 161,000 per-lookup intermediate buffers we compared. We then ran the font's 23 lookups *symbolically*: every
> digit is a variable, and every buffer cell is a set of glyphs guarded by multi-valued decision diagrams
> ordered by digit column. Comparing the result with exact integer arithmetic is then a canonical-form
> identity. In this model the + / − engine is **proven** correct for every two-operand expression on a bare
> line with operands of up to 8 digits (7 × 10¹⁷ inputs, about 80 CPU-seconds), and so is the shipped font for
> operands of up to 8 digits. Planted defects in the font, in the engine model and in the specification were
> all refuted with concrete counterexamples. A single automaton for the whole cascade would need at least
> 10^W states, by a Myhill–Nerode argument. Column-ordered symbolic simulation avoids this, and its cost grows
> polynomially in W. The proof is relative to the model, which is validated by testing, not proven. It covers
> neither multiplication and division, nor text around an expression, nor budget aborts, nor CoreText. Those
> remain tested properties.

Claims in that paragraph and where they come from:
- "proven … up to 8 digits": PROVEN under the model, §1.
- "agreed … 15.9 million … 161,000": MEASURED, §3.
- "≥ 10^W states": PROVEN, §2.
- "polynomially": MEASURED trend over W = 3..16, §8, plus ARGUED from one path per shape.

---

## 11. Reproduction

    cd research/artifacts/v3/proof
    python3 build_fonts.py --frames 3,4,5,8,16          # small-frame fonts into build/ (git-ignored)
    python3 prove_addsub.py --frame 3 --width 3         # results/prove_W3_n3.json        (~2 s)
    python3 prove_addsub.py --frame 8 --width 8         # results/prove_W8_n8.json        (~80 s)
    python3 prove_addsub.py --frame 16 --width 16 --diagonal
    python3 prove_addsub.py --shipped --width 3         # the shipped TTF
    python3 prove_addsub.py --shipped --width 8 --diagonal
    python3 prove_addsub.py --shipped --width 8         # 192 shapes, ~70 s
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
| `build_fonts.py` | small-frame fonts |
| `proof_constants.py` | shared strings |
| `results/*.json` | every run quoted here |
