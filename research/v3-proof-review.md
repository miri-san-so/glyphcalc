# Independent review of the v3 + / − proof (research/v3-proof.md)

Branch `proof-review`, from `origin/v3-proof` (7774f95). Reviewed: research/v3-proof.md, every file in
research/artifacts/v3/proof/, docs/versions/v3.md §2.4 and research/05 §1.2, against research/01
(HarfBuzz semantics). The review's own code is in research/artifacts/v3/proof-review/. It imports the
author's code and does not change it. Toolchain: python3, fontTools 4.53.1, uharfbuzz 0.57.0
(HarfBuzz 15.0.0). The runs used at most 2 processes and peaked at 2.0 GB.

Labels: **CONFIRMED** means checked and sound. **ISSUE (severity)** means a defect, a gap or an overclaim.
**UNVERIFIED** means not checked here.

---

## 0. Verdict: SOUND WITH CAVEATS

The method is sound, and the code implements it faithfully. Nothing in it is concretised, sampled or
swallowed. Value-dependent rule matches become exact MDD guards, and the final check is a true
all-assignment identity. Five independent kinds of evidence back this:

1. Reading the code (§1).
2. A model re-validation against uharfbuzz with new seeds (§3).
3. An independent spot-checker that shares no code with the author (§3).
4. Seven new planted defects (§5). Each was refuted with a confirmed counterexample. For every shape
   small enough to enumerate, the prover's counterexample **count** equals a brute-force count exactly.
   For three of the defects it also matches a closed-form count over all 45 shapes. So the mismatch
   guard is neither over- nor under-approximated.
5. A re-run on the current release font. Its result is in the next paragraph.

**On v2.1**, the current release (tag v2.1, md5 a068b1c4…), the claim also holds. The author's tool
cannot load that font as shipped: it refuses an unrelated Type 4 lookup under ss02 (ISSUE 1). With
lookups loaded only when rlig can reach them, the shipped v2.1 font is **PROVEN** for every + / − line
with operands of up to 8 digits: 192 shapes, 3.70 × 10¹⁶ inputs, one path per shape. The model agrees
with uharfbuzz on every v2.1 line checked.

The caveats are about what the result means and how it is worded:
- "proven" holds only relative to the HarfBuzz 15.0 model, the display map, and shapings that
  complete;
- the overflow statement is narrower than it reads;
- a few sentences overclaim (§6).

None of them is a soundness hole in the proof.

---

## 1. Soundness of the symbolic method

| # | Question | Finding | Label |
|---|---|---|---|
| 1.1 | Can a rule match depend on digit VALUES, and is that handled exactly? | Yes, and it is. `position_outcomes` and `reverse_pass` (gsub_model.py:581-672) compute each rule's context as an MDD guard with `match_sequence`, a DP over (position, elements matched) that carries guards. That includes value-dependent skip status. A rule fires under `rest ∧ context`. Later rules and subtables see only `rest ∧ ¬context`, which is HarfBuzz's first-match-wins semantics, per assignment. No branch is picked and nothing is over-approximated. The guards of cells at different positions are functions of the same global variables, so conjoining them across positions is exact, and no independence is assumed. | CONFIRMED |
| 1.2 | "Every shape stays a single path": could merging hide a value-dependent layout? | The model splits a path whenever the outcomes of one position write different **lengths** (`forward_pass`, groups by `len(written)`). Otherwise the outcomes merge into one cell, which is exact because every assignment has the same layout. So "one path" is a measured fact, not an assumption: `max_paths = 1` in every run here, including v2.1 n = 8 and W = 16. | CONFIRMED |
| 1.3 | Is the final identity over ALL assignments? | `check_class` (prove_addsub.py:151-196) partitions each path by the display length of every cell. In each class, it requires the length guard and, for every character, `actual ∧ ¬expected = FALSE`. Proven also needs `coverage == TRUE` (the path guards cover everything). The only concretisations are `one_assignment` (witness) and `evaluate` (report fields), both after the verdict is fixed. Nothing is sampled. | CONFIRMED |
| 1.4 | Is there a silent hole? | The check relies on an invariant it never checks: in each final path, the guards of every cell are disjoint and cover the path guard. An assignment missing from some cell would drop out of every length class and never be compared. That would make the proof vacuous for it. The invariant holds by construction, and `review_common.check_cell_partitions` checked it on every review run (W3 n = 3, W8 n = 8, W16 diagonal, v2.1 n = 3 and n = 8): **0 broken cells**. | ISSUE 2 (low) |
| 1.5 | try/except that could pass a failure? | Every handler re-raises, with two exceptions. (a) `mutation_check.run_mutant` maps a RuntimeError to REFUTED. This fails toward "caught" for mutants, but would turn the control into a failure, so it cannot fake a proof. (b) `validate_model.Shaper.shape` maps a uharfbuzz RuntimeError to an abort count. The glyphs are still compared, so a broken shaping still counts as a mismatch. Neither can make a proof pass. | CONFIRMED |
| 1.6 | Is the property the stated one? Vacuity? | Shapes, items and spec (spec.py) are correct. Digits are most significant first in the line and ordered from the units digit. Subtraction is the ripple-borrow of A − B, negative on the final borrow, with the magnitude taken from B − A when negative. The result length comes from the top nonzero column, plus 1 for `-`. A − B with A = B gives `0`, never `-0`. `-` and U+2212 are both subtraction, and the displayed sign is ASCII `-` (as in the Oracle). Leading zeros are free digits. The prover's exact counterexample counts in §5 (for example 2,709 = Σ 10^min(\|A\|,\|B\|) over the − shapes, + 9 for `0…+0…`) show the input space is the full one. | CONFIRMED |
| 1.7 | Are all shapes enumerated? | `slice_shapes(n, W)` gives every (\|A\|, \|B\|) in 1..n² × 3 operators: 27 at n = 3, 192 at n = 8. It also gives the overflow shapes, but only those with max = W + 1 **and min ≤ n**. (W + 1, W + 1) is not included, nothing with W + 2 or more digits is, and the shipped font has no overflow shapes at all. The documents say "plus the W + 1 overflow shapes" (v3.md) and "With W+1 digits, the line is unchanged". | ISSUE 3 (low, wording) |
| 1.8 | The MDD package (mdd.py) | This is the textbook reduced, hash-consed, ordered MDD with memoised AND/OR/NOT. Equality is node identity. `satisfying_count` scales correctly across skipped levels. It is also checked indirectly by §5: the counts match brute force on 18 shapes × 7 mutants. | CONFIRMED |
| 1.9 | Path-split branch | The split code (`forward_pass` lines 725-736, `restrict_cells`) is never run on the slice, because there is always one path. It is therefore unvalidated. It looks right, but a future build whose layout depends on digit values would first exercise it there. | ISSUE 7 (low) |

## 2. Soundness of the engine model against HarfBuzz 15.0

The rlig lookups use these types: 1, 2 (PAD), 3 (CLOSURE), 6 in formats 2 and 3, 8, and 7 as a
wrapper. Their flags are 0, 4 (IgnoreLigatures) and 12 (IgnoreLigatures + IgnoreMarks). There is no
mark filtering set and no MarkAttachmentType. Nested lookups are of type 1 or 2.

| Semantic | Model | HarfBuzz 15.0 | Label |
|---|---|---|---|
| Type 8 order and context | in place, right to left; backtrack reads cells not yet rewritten (left); lookahead reads cells already rewritten (right); the context is per position, the first covering subtable that matches wins | `apply_backward`; ReverseChainSingleSubst matches on `info` and replaces in place; it is not applied when nested | CONFIRMED |
| Type 6 backtrack / lookahead | backtrack = this pass's output cells; lookahead = input cells after the position | `match_backtrack` on `out_info` (equal to `info` while the pass has only rewritten in place); `match_lookahead` on `info` | CONFIRMED |
| Nested lookups, Type 2 growth | records only at sequence index 0 with input length 1; a nested Type 2 writes a tuple; the cursor moves past the input; anything else raises | `apply_lookup` → `recurse` with no glyph-property check; the input is one glyph, so no index shifts arise. A matched rule whose nested lookup does nothing still consumes the glyph and stops later subtables, and the model does the same | CONFIRMED |
| Flags and GDEF | static props from GlyphClassDef (component → 0); `props & flag & 0x0E`; mark rules supported but unused | `check_glyph_property`; with GDEF glyph classes present, `_set_glyph_class` resets the props of every substituted glyph from GDEF, so a static per-glyph table is exact | CONFIRMED |
| Format 2 class 0, coverage first | yes | `get_class`, coverage before class | CONFIRMED |
| Feature and lookup order | rlig under DFLT, sorted by index | of the font's features (c2pc, c2sc, pcap, rlig, smcp, ss01, ss02), only rlig is on by default; DFLT and latn list the same features; the font has no GPOS | CONFIRMED |
| Type 3 | alternate 0 | value 1 → index 0 | CONFIRMED |
| Budgets (max_ops / max_len) | not modelled | max_ops = max(4096·len, 65,536) in 12.0–15.1 (research/01 G); no abort in any validation run; ops depend mostly on layout | UNVERIFIED for unsampled inputs (disclosed in §7 of the write-up) |
| Default-ignorables (ZWJ, ZWNJ, VS, U+00AD), normalisation | not modelled | skippy-iter SKIP_MAYBE for hidden glyphs | not used by the slice; matters for any extension to text around the line |
| Other HarfBuzz versions, CoreText, DirectWrite | not modelled | n/a | out of scope, disclosed |

**Omitted semantics that the slice's lookups actually use: none found.** Every semantic the slice
exercises is modelled, and the per-lookup trace confirms it (§3). The trace snapshot is keyed by lookup
index. Because the font has no GPOS, GPOS "end lookup" messages cannot overwrite it. The review's
tracer also stops at "start table GPOS" and fails on a duplicate index.

## 3. Independent re-validation

| Run | Font | What | Result |
|---|---|---|---|
| Author's `validate_model.py`, **new seed 91919**, `--workers 1` | W3 (md5 393d744f…, reproduced) | final buffer for every shape (39/45 exhaustive, 6 sampled overflow shapes), plus 1,000 trace lines × 23 lookups | 10,416,312 lines: **0** model-vs-HarfBuzz, **0** HarfBuzz-vs-Oracle, **0** aborts; **0/23,000** trace disagreements (500 lines beyond the slice) |
| Review `rerun.py` (own uharfbuzz loop, Python-int oracle, own trace handler), seed 4242 | **v2.1 shipped**, n = 3 | 27 shapes; exhaustive where ≤ 10⁴ inputs, else 2 corners + 2,000 random; 300 trace lines × 23 lookups | 114,318 lines: **0** model-vs-HarfBuzz glyph mismatches, **0** HarfBuzz-vs-Python text mismatches; **0/6,900** trace disagreements |
| same | **v2.1 shipped**, n = 8 | 192 shapes; exhaustive where ≤ 10³, else 2 corners + 100 random; 100 trace lines × 23 lookups | 24,966 lines: **0 / 0**; **0/2,300** trace disagreements |
| `spot_check.py`, independent (written by a separate agent from scratch: stdlib, uharfbuzz, fontTools only; own name mapping and oracle; no repo imports) | v2.0 shipped, v2.1 shipped | lengths 1..8 × 3 operators: 30 random per shape plus adversarial families (zeros, A = B, A = B ± 1, all nines, 10^k and 10^k − 1, results ±1, ±10^k, one-sided leading zeros) | 16,312 + 16,312 lines, **0** mismatches. With an oracle deliberately wrong by one: 16,312/16,312 mismatches, exit 1 (the checker can fail) |
| same | W3 | the same families, plus lines with one operand of W + 1 digits | 5,816 lines, **0** mismatches |
| `check_display_outlines.py` | W3 n = 3; v2.1 n = 8 | every glyph that can appear in a final buffer is checked against the TTF itself: a single-character display must draw the cmap glyph's outline (or exactly [that glyph + the result underbar], the RT1-6 marking) with the same advance; "" must draw nothing | 28 and 27 final glyphs, **0** problems |

### 3.1 Author's validator, new seed

`results/author_validator_W3_n3_seed91919.json`: 747 s on one worker. The 39 exhaustive shapes are the
same lines as the author's run; the seed changes the 20,002 samples on each of the 6 large overflow shapes
and all 1,000 trace lines, half of which come from testlib's broader generators (decimals, chains, x, ÷,
text around the line). Everything agrees. The author's figures reproduce (CONFIRMED).

**Display-map trust base (write-up §4.3).** The outline check turns this item, for the glyphs the proof
ends on, from trusted into checked: every result digit is the real digit glyph plus the underbar, and
the hidden glyphs draw nothing. It does not cover rendering beyond glyf: COLR layers or how a browser
paints the glyphs. CONFIRMED for the proven slice.

## 4. Re-run on the current release font (v2.1)

`glyphcalc/fonts/GlyphCalc-Regular.ttf` at tag v2.1 (b2920fe), md5 **a068b1c4d4d4ee239f6e3006747b3297**,
with the display map committed at that tag. The proof code was copied unchanged into a v2.1 checkout, so
it imports v2.1's `constants`.

- **The author's tool, unchanged:** it fails to load, `read_lookup(127) … lookup type 4 is not modelled`.
  Lookup 127 is a Type 4 ligature lookup that D55 added under **ss02**, a display feature that is off by
  default, together with 128. The rlig set is still 23 lookups, and none of them nests 127. This fails
  closed (no false PROVEN), but it contradicts the write-up's §9: "Re-run the tool on the v3 tiered-rod
  build … The tool needs no change for that". **ISSUE 1 (medium).**
- **With `ReachableFontModel`** (review_common.py): only lookups reachable from rlig, directly or through
  SubstLookupRecords, are read. Any other lookup becomes a sentinel that raises if anything applies it.

| Run | Shapes | Inputs | Verdict | Paths | Largest cell MDD | Broken cells | Wall s | Peak RSS |
|---|---|---|---|---|---|---|---|---|
| v2.1 shipped, n = 3 | 27 | 3.70 × 10⁶ | **PROVEN** | 1 | 441 | 0 | 54 (incl. validation) | n/a |
| v2.1 shipped, n = 8 | 192 | 3.70 × 10¹⁶ | **PROVEN** | 1 | 1,711 | 0 | 113 (incl. validation) | 538 MB |
| reproduction: W8 small frame (md5 8ee1224e…, as the author reports) | 240 | 7.04 × 10¹⁷ | **PROVEN** | 1 | 1,711 | 0 | 88 | 559 MB |
| reproduction: W16, \|A\| = \|B\| = 16 | 3 | 3.0 × 10³² | **PROVEN** | 1 | 3,735 | 0 | 40 | 2.0 GB* |

\* Higher than the author's 1.1 GB, because the partition check adds nodes to the same unique table.

Validation of the v2.1 runs: §3. The W4 and W5 runs and the §6 chain runs were not re-run here
(UNVERIFIED by this review; the method is the same).

## 5. New planted defects (none of them is one of the author's seven)

`review_mutants.py` on the W3 font, n = 3 with overflow, 45 shapes. Each mutant edits the loaded model
only. For each one the review checks four things:
- the verdict;
- a confirmed witness: the mutated model run **concretely** on the line (a different code path from the
  symbolic run) shows what the prover says, and that differs from Python arithmetic;
- exactness: on the 18 shapes with ≤ 10⁴ inputs, every assignment is enumerated, and the number of wrong
  lines must **equal** the prover's counterexample count for the shape;
- narrowness: every wrong line satisfies the mutant's intended trigger.

| Mutant | Refuted shapes | Prover counterexamples (all 45 shapes) | Enumerated wrong = prover count (18 shapes) | Witness: shown / expected | Narrowness |
|---|---|---|---|---|---|
| control | 0 | 0 | 0 = 0 | none | |
| **M1** RIPPLE: one entry of one subtable swapped (positive column value 5 with a borrow in → 3 instead of 4): one (value, borrow) pair | 12 | 90,630 | 1,530 = 1,530 | `50-1=39` / `50-1=49` | |
| **M1b** FETCH_2: one entry swapped, a_k = 7 and b_k = 8 under + gives rod 14: one digit pair | 9 | 34,101 | 420 = 420 | `7+8=14` / `7+8=15` | all wrong lines have some column a_k = 7, b_k = 8 |
| **M2** NORMALIZE: the units carry is dropped only into the tens column (new first subtable with lookahead [carry +1, units pointer]) | 8 | 554,400 = 0.45 × 1,232,000 (closed form, exact) | 14,400 = 14,400 | `1+09=0` / `1+09=10` | all wrong lines are + with a_0 + b_0 ≥ 10 and an operand of ≥ 2 digits |
| **M3** ZEROS: the lookahead of the negative leading-zero rule is one element too short (2 → 1) | 10 | 21,690 | 270 = 270 | `0-001=-01` / `0-001=-1` | all wrong lines are negative |
| **M4** SEAL: a result of exactly 0 shows 1 (fires only for A = B) | 27 | 2,709 = 2 × Σ 10^min(\|A\|,\|B\|) + 9 (closed form, exact) | 306 = 306 | `0+0=1` / `0+0=0` | all wrong lines have int(A) = int(B) |
| **M5** SEAL: a result of exactly −7 shows −8 | 18 | 2,616 = 2 × 1,308 lines with B − A = 7 (closed form, exact) | 244 = 244 | `0-7=-8` / `0-7=-7` | all wrong lines have A − B = −7 |

**All 7 are refuted with confirmed counterexamples. The prover missed none** (`results/review_mutants_W3_n3.json`).
Exact count agreement matters beyond "caught". A checker that over-approximated would report too many
counterexamples. One that dropped assignments (a sampled or vacuous check) would report too few, or miss
M4 and M5, which touch fewer than 0.004% of the inputs.

## 6. Wording

"Proven" appears with its qualifier in most places: v3-proof.md §0 ("Under the model of §3"), §1 (the
theorem is stated "under the model M"), §9, the §10 paragraph ("In this model … The proof is relative to
the model, which is validated by testing"), and v3.md §2.4 ("under a validated HarfBuzz model"). Problems:

| # | Where | Text | Problem | Severity |
|---|---|---|---|---|
| 4 | v3-proof.md §0, §9 | "agrees with uharfbuzz on every input of the W = 3 slice" | 6 of the 45 shapes (the overflow shapes with 10⁷ inputs) were sampled with 20,002 lines each. The §3 table says "39/45 shapes exhaustive", which is right; §0 and §9 overstate it. | low |
| 3 | v3.md §2.4, v3-proof.md §0 | "plus the W + 1 overflow shapes", "When one operand has W + 1 digits, it displays the line unchanged" | Only one operand of W + 1 digits with the other of ≤ n digits. Not both at W + 1, not W + 2 or more, and nothing on the shipped font. | low |
| 5 | §10, v3.md | "its cost grows polynomially in W" | Measured for W = 3..16, together with a single path observed per shape; not proven. Say "grew polynomially in our runs (W = 3 to 16)". | low |
| 6 | §2 | suffix "`0=A`" in the Myhill–Nerode argument | With leading zeros, `A+0=A` is not a correct line. Use the suffix `0=` + str(int(A)). The bound of 10^W states still holds: distinct W-digit strings have distinct values, and the pairs form a fooling set, so the bound also covers NFAs. | low |
| 8 | §6 | "read from the Oracle on one probe line per shape" | For the chain slice, whether a shape computes is taken from testlib's Oracle at digit 1, not from an independent specification. That part of §6 is circular, and it assumes the decision depends only on the layout. It is disclosed, but the §6 table should say so next to PROVEN. | low |
| 1 | §9, v3.md, §10 | "the shipped font", "re-run … needs no change" | The proof is about **v2.0** (md5 0348a9b7). Main now ships v2.1, and the unchanged tool cannot load it. Name the version, and cite this review's v2.1 result. | medium |
| 9 | everywhere "proven" is used for the font | | Name the full trust base each time: the HarfBuzz **15.0** model (not other versions, not CoreText or DirectWrite), the display map (now outline-checked for the slice, §3), and **shapings that complete** (budgets unmodelled). | low |

### Recommended exact wording of the claim

> **Proven, relative to a model of HarfBuzz 15.0 GSUB.** The model is an interpreter for the compiled
> tables. It was validated glyph for glyph against uharfbuzz 15.0, on about 16 million final buffers and
> on 161,000 per-lookup buffers. An independent review adds new seeds, an independent checker and the
> v2.1 font. The statement covers every bare line `A op B =`, with op one of `+`, `-` and U+2212, and A
> and B each of 1 to n ASCII digits, leading zeros allowed. On every such line, the font's rlig lookups
> produce glyphs whose outlines read `A op B =` followed by exactly `str(int(A) op int(B))`. The shaping
> is assumed to complete (HarfBuzz's operation budgets are not modelled). This is proven for the shipped
> v2.0 font (md5 0348a9b7…) and for the shipped **v2.1** font (md5 a068b1c4…), each with n = 8:
> 3.7 × 10¹⁶ lines. It is also proven for test builds of the same generator with an integer frame of
> W = 3, 4, 5 and 8 (n = W), and with W = 16 for \|A\| = \|B\| = 16. For those test builds, a line where
> exactly one operand has W + 1 digits and the other has at most W is proven to display unchanged. Two-
> to four-operand chains with decimals and a leading sign are proven only for 1-digit integer parts with
> up to 1 fraction digit, and two-operand lines for up to 3 integer and 2 fraction digits. For the
> chains, which shapes compute is taken from the test oracle. Multiplication, division, text around the
> expression, other HarfBuzz versions, CoreText and DirectWrite remain tested, not proven.

For the thesis paragraph (§10), keep the author's text, with three changes:
- "and so is the shipped font" becomes "and so are the shipped v2.0 and v2.1 fonts";
- "its cost grows polynomially in W" becomes "its cost grew polynomially in W in our runs
  (W = 3 to 16)";
- add after "relative to the model": "and to shapings that complete, since operation budgets are not
  modelled".

## 7. Issues list

| # | Severity | Issue | Fix |
|---|---|---|---|
| 1 | medium | The tool cannot load v2.1, because an unreachable Type 4 lookup under ss02 is refused at load. The write-up says that future builds need no change. The shipped-font claim names no version. | Load only rlig-reachable lookups (as `review_common.ReachableFontModel` does: the others raise if applied). Name v2.0 or v2.1 with its md5. |
| 2 | low | The partition invariant of cell guards is never checked; a violation would make assignments silently vacuous. | Assert it in `prove_shape` (`review_common.check_cell_partitions`; 0 violations in every run). |
| 3 | low | The overflow claim is broader than the shapes proven. | Wording (§6). |
| 4 | low | "every input of the W = 3 slice": 6 overflow shapes were sampled. | Wording. |
| 5 | low | "polynomially" is stated as a fact. | Wording. |
| 6 | low | Myhill–Nerode suffix. | `0=` + str(int(A)). |
| 7 | low | The path-split branch is never exercised. | A unit test with a value-dependent Type 2. |
| 8 | low | §6: whether a chain shape computes comes from the Oracle. | Say so in the §6 table. |
| 9 | low | The trust base is not repeated where "proven" appears (HarfBuzz 15.0 only, completed shaping, display map). | Wording. |

Not issues: the try/except handling (§1.5), the value-dependent matching (§1.1), the canonical
identity (§1.3), and the engine semantics for the lookups used (§2).

## 8. Reproduction

    cd research/artifacts/v3/proof && python3 build_fonts.py --frames 3,8,16
    cd ../proof-review
    P=../proof
    python3 review_mutants.py --proof-dir $P --ttf $P/build/W3/GlyphCalc-Regular.ttf \
        --display $P/build/W3/GlyphCalc-Regular.display.json --frame 3 --width 3 --out results/review_mutants_W3_n3.json
    python3 rerun.py --proof-dir $P --ttf $P/build/W8/GlyphCalc-Regular.ttf \
        --display $P/build/W8/GlyphCalc-Regular.display.json --width 8 --frame 8 --out results/review_W8_n8_proof.json
    # v2.1: a v2.1 checkout V (git worktree add V v2.1) with research/artifacts/v3/proof copied in, unchanged
    python3 rerun.py --proof-dir V/research/artifacts/v3/proof --ttf V/glyphcalc/fonts/GlyphCalc-Regular.ttf \
        --display V/glyphcalc/build/GlyphCalc-Regular.display.json --width 8 --max-inputs 1000 \
        --validate-samples 100 --trace 100 --seed 4242 --out results/review_v21_shipped_n8.json
    python3 check_display_outlines.py --proof-dir V/research/artifacts/v3/proof \
        --ttf V/glyphcalc/fonts/GlyphCalc-Regular.ttf --display V/glyphcalc/build/GlyphCalc-Regular.display.json \
        --width 8 --out results/outlines_v21_shipped_n8.json
    python3 spot_check.py --ttf FONT.ttf --display FONT.display.json --frame 160 --width 8 --samples 30 --seed 1
    (cd $P && python3 validate_model.py --frame 3 --width 3 --trace 1000 --seed 91919 --workers 1 \
        --output ../proof-review/results/author_validator_W3_n3_seed91919.json)

| File | Purpose |
|---|---|
| `review_common.py` | loads the author's package from any checkout; `ReachableFontModel`; the cell-partition check |
| `rerun.py` | proof plus partition check, uharfbuzz validation against a Python-int oracle, per-lookup trace |
| `review_mutants.py` | the 7 new mutants, with confirmation, exactness and narrowness checks |
| `spot_check.py` | the fully independent checker (no repo imports) |
| `check_display_outlines.py` | the display map against outlines, for the final glyphs of the slice |
| `results/` | every run quoted here |
