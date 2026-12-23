# 05 — Computational theory and bounds for GSUB arithmetic

Track: formal model, expressive power, lower and upper bounds, constructions, and limits.
Engine of reference: HarfBuzz (hb-shape 14.2.1). Fonts were built with fontTools 4.53.1 (feaLib).

Status labels used throughout:

- **PROVEN**: a proof or a complete proof sketch is given here, under the stated model assumptions.
- **VERIFIED-EMPIRICALLY**: a font was built and shaped with hb-shape 14.2.1, and the outputs were checked
  against Python big-integer arithmetic. The script and case counts are given.
- **CONSTRUCTED**: an explicit construction is given on paper but was not built.
- **CONJECTURED**: a believed claim with supporting argument but no proof.

---

## 0. Headline results

1. **Addition needs O(1) passes, not N+1.** A font with **4 top-level lookups, 106 glyphs and 62 subtables**
   adds two numbers of any length up to W digits. The glyph and rule counts do not depend on W. Only the
   context length (W+3) and the byte size (about 90·W bytes) grow. VERIFIED-EMPIRICALLY up to W = 32,000
   digits, and a **3-lookup variant** is verified up to W = 1,000. The trick is *constant-offset fetch*.
   Every result slot sits at the same distance from its B digit. Once the B digits are hidden with a
   lookup flag (`IgnoreLigatures`), every slot also sits at the same distance from its A digit. One
   right-to-left Type 8 lookup then does the column fetch and the carry together.
2. **A tight lower bound (cut/information theorem, PROVEN).** Suppose a font produces `A+B=C` for all
   N-digit A, with the result to the right of the operator. Pass ℓ has context span C_ℓ, the font has G
   glyphs, and pass ℓ has R_ℓ rules. Then
   `Σ_ℓ [ C_ℓ·log2(G+1) + log2(64·R_ℓ+1) ] ≥ N·log2(10) − 1`.
   With G ≤ 65,535 this means **Σ_ℓ C_ℓ ≥ ≈0.2·N** for any font. If context is constant, passes must be
   Θ(N), so the baseline design is optimal *within its regime*. If passes are constant, context must be
   Θ(N), and the construction in (1) is optimal *within its regime*. For every cap C in between, a
   **conveyor** construction with `2⌈(W+1)/C⌉+3` lookups and 275 glyphs is VERIFIED-EMPIRICALLY. The
   tradeoff L = Θ(N/C) is therefore tight.
3. **Every fixed font computes a rational function (PROVEN).** No fixed font can add numbers of unbounded
   length, and no font is Turing complete. Every length-preserving rational function can be computed in
   2 passes, so for a fixed font the pass hierarchy collapses. All of the interesting structure is in how
   the resources (L, G, R, C, bytes, time) scale with N.
4. **Multiplication: 2 Type-8 passes per multiplier digit, with a constant alphabet (1,261 glyphs).**
   VERIFIED-EMPIRICALLY for 50×50 digits (102 lookups, 0 failures). With constant context, Θ(N) passes is
   tight via Atrubin's real-time iterative multiplier. **With expansion E = Θ(N), O(1) passes are
   practical.** The abacus agent's 7-pass "soroban grid" carry-save multiplier is verified exhaustively
   at W ≤ 3 and on random cases up to W = 16. It works because of the *raster-scan lemma* (§6.3): one
   forward pass with constant backtrack offsets evaluates any causal 2-D local recurrence on a grid.
   With linear expansion, O(1) passes remain open (Conjecture 2).
5. **Minimum passes for addition.** With poly(N) rules, one pass is impossible (PROVEN). 3 passes are
   VERIFIED with O(1) glyphs and O(W) bytes. 2 passes are CONSTRUCTED with O(W) glyphs and O(W²) bytes.
   Whether 2 passes can be done with O(1) glyphs and O(W) bytes is open.

---

## 1. Formal model

### 1.1 Buffers, alphabets, views

- Γ is the glyph alphabet and G = |Γ| ≤ 65,535 (numGlyphs is a uint16). The buffer is w ∈ Γ*.
- GDEF assigns each glyph a class: 0 (unassigned), 1 (base), 2 (ligature), 3 (mark), 4 (component). It
  also defines mark filtering sets (MarkGlyphSetsDef, up to 65,535 sets).
- Each lookup ℓ has a **visibility set** V_ℓ ⊆ Γ, determined by its LookupFlag:
  - IgnoreBaseGlyphs removes class 1.
  - IgnoreLigatures removes class 2.
  - IgnoreMarks removes class 3.
  - MarkAttachmentType or UseMarkFilteringSet keeps only the marks in the selected class or set.

  The **view** π_ℓ(w) is the subsequence of w made of visible glyphs. Visibility is a function of the
  glyph ID only, never of the glyph's position.
  - VERIFIED: class-0 glyphs are **not** hidden by IgnoreBaseGlyphs. The first conveyor build failed
    for exactly this reason. Every glyph that must be hidden needs an explicit GDEF class.
  - VERIFIED: HarfBuzz zeroes the advance of class-3 glyphs at positioning time (`caX@-500,0+0`).
    Class-2 (ligature) glyphs keep their advance (`Bv3+500`). So the **ligature class is the safe way to
    hide visible operand digits.** Mark class needs a cleanup pass back to base glyphs before
    positioning.
- Glyphs that a lookup cannot see are neither matched nor rewritten by it. Contexts **jump over** them.

### 1.2 Semantics of one lookup (HarfBuzz reference semantics)

| Type | Abstract operation on the view | Direction / what context sees |
|---|---|---|
| 1 Single, 3 Alternate (default) | letter-to-letter morphism h: V→Γ on visible glyphs | none |
| 2 Multiple | morphism V→Γ⁺ (HarfBuzz also accepts an empty sequence, which deletes; the spec forbids it) | none |
| 4 Ligature | left-to-right greedy rewriting of ≤64 visible glyphs into 1 | input only |
| 5/6 Context / ChainContext | at each position, left to right: the first matching rule (backtrack b, input n ≤ 64, lookahead f) applies nested lookups at input positions, then the cursor jumps past the input | **backtrack reads the already-rewritten output buffer; lookahead reads unprocessed input** |
| 7 Extension | 32-bit offset wrapper, no semantics | none |
| 8 ReverseChainSingle | right to left, single substitution, no nesting | **lookahead reads already-rewritten glyphs; backtrack reads original glyphs** |

Facts used later, all VERIFIED-EMPIRICALLY with hb-shape 14.2.1 unless marked otherwise:

- Type 6 backtrack is output-sensitive. The `CONFIRM` lookup chains `B→Bv` through its own outputs.
- Type 8 lookahead is output-sensitive. Carry chains of length 32,000 propagate.
- **Input length is capped at 64.** A 64-glyph input rule applies and a 65-glyph one never does
  (`HB_MAX_CONTEXT_LENGTH`).
- **Backtrack and lookahead are not capped by HarfBuzz.** A 501-glyph lookahead and a 32,003-glyph
  Type 8 backtrack both work.
- Nesting depth is capped at 64 (`HB_MAX_NESTING_LEVEL`, from source, not tested).
- **Budgets are version-dependent.** Corrected after research/01 (hb-semantics, SOURCED + VERIFIED);
  `len` is the input length before any insertion.

  | HarfBuzz | max_len | max_ops |
  |---|---|---|
  | 3.4–11.x | max(64·len, 16,384) | max(1024·len, 16,384) |
  | **12.0–15.1**, incl. 14.2.1 and uharfbuzz's 15.0.0 | max(256·len, 65,536) | **max(4096·len, 65,536)** |
  | 15.2+ / main | max(512·len, 65,536) | clamp(65,536·len, 524,288, 2³⁰) |

  **Design target: the 12.0–15.1 budget**, because shipped browsers run those versions.
- **What is charged in 12.0–15.1:**
  - 1 per nested-lookup call;
  - the **span (backtrack + input + lookahead) of every successful context match, Type 8 included,
    when the span is ≤ 255**, through unsafe-to-break flagging. Spans over 255 are not charged.

  15.2+ adds charges for skipped glyphs (/32) and len/16 per pass. Walking long contexts costs time but
  no budget.
- **Abort semantics, VERIFIED here.** When `max_ops` runs out, `hb_shape_full()` returns false, and
  every later *forward* lookup becomes a no-op. **Type 8 lookups still run**, and insertions already
  committed survive.
  - So a pipeline that is all Type 8 after its insertion pass (the 4-pass and 3-pass adders, and the
    two-view multiplier) still produces **correct digits** after an abort.
  - Verified under uharfbuzz/HarfBuzz 15.0.0: `129+871=` on the W = 32,000 adder gives `1000` with
    shape_full = false. 17 of 25 aborted 50×50-class multiplications gave correct products, and none
    were wrong.
  - `hb_shape()`, which browsers use, ignores the flag. This **abort-immunity** is a useful safety net,
    but it is an engine-internal behaviour and must not be the design point.
- **Where an abort lands.** An abort can happen **mid-pass**: `apply_forward` checks `successful` on every
  iteration (abacus agent's trace: CSA partly applied). Single substitutions already made stay in place.
  That gives two safe pipeline shapes:
  - **Abort-exact.** Every pass after the last place an abort can occur is Type 8. Each such pass runs
    to completion on complete inputs, so the result is exact. This holds for the adders and the
    two-view multiplier *if* the forward CONFIRM pass (a few nested calls) cannot exhaust the budget.
    Even when the 1st MA pass aborts, every MA/MB pass still runs in full.
  - **Fail-closed** (abacus agent's rule, 08 §6.2). Every pass that turns internal state into visible
    digits is forward, and so is skipped after an abort, *unless* every pass it depends on is Type 8.
    The soroban grid is fail-closed: its last forward pass shows nothing after an abort.
  - **Unsafe.** A Type 8 pass that reads the output of a forward pass cut mid-way, and then writes
    visible digits. That produces plausible wrong numbers.

### 1.3 A font

A font is a fixed sequence of top-level lookups ℓ_1…ℓ_L. HarfBuzz applies them in LookupList order
within a stage. The function the font computes is F = ℓ_L ∘ … ∘ ℓ_1.

### 1.4 Resource measures

| Symbol | Meaning |
|---|---|
| N | operand digits; W is the designed maximum |
| L | top-level lookups ("passes") |
| G | glyphs |
| R | rules: subtables for Type 8 / format 3, or rules for format 1/2 |
| C | context span: max visible glyphs read by one rule, including nested rules |
| S | GSUB bytes |
| E | expansion: output length / input length |
| T | shaping time |

---

## 2. Expressive power

### Theorem 1 (each lookup is rational). PROVEN (sketch)

**Claim.** For every lookup ℓ under HarfBuzz semantics, the map w ↦ ℓ(w) is a rational function, that
is, it is realised by a functional finite-state transducer.

**Proof sketch.**

1. Invisible glyphs are copied unchanged and do not change state. So it suffices to treat π_ℓ(w),
   interleaved back in, and a transducer can do that directly.
2. *Forward contextual (5/6).* Simulate with a transducer whose state is the last b visible output
   glyphs (backtrack), plus a pending-rewrite buffer of at most 64 input glyphs. Lookahead of f visible
   glyphs is a regular property of the suffix, so it is supplied by a right-to-left automaton
   (bimachine). Nested lookups act inside a bounded window (input ≤ 64, nesting ≤ 64, each nested rule
   has a bounded context), so each application is a bounded rewrite. The jump-past-input rule is
   finite-state.
3. *Type 8* is the mirror image: a right-sequential transducer with bounded left lookahead.
4. *Types 1–4* are morphisms or bounded greedy rewrites.

Rational functions are closed under these constructions (Eilenberg 1974; Berstel 1979). ∎

### Theorem 2 (fixed font = rational function; no unbounded addition). PROVEN

**Claim.** F is rational, because rational functions are closed under composition (Elgot & Mezei 1965).

**Corollary 2a.** No fixed font adds correctly for all N.

*Proof.* The image of a regular language under a rational function is regular. Restrict F to the
regular input language `10*+0=` and intersect the image with `10*+0=10*`. A correct adder would give
{10ⁿ+0=10ⁿ}, which is not regular (pumping lemma). ∎

So every arithmetic font has a hard N_max, and the research question is how resources scale with N.

**Corollary 2b.** Fonts are not Turing complete. Every shaping run is a bounded computation: L passes,
each a finite-state sweep. HarfBuzz's max_len, max_ops and nesting caps make it total and bounded even
on hostile fonts.

**Corollary 2c (decidability).** Functionality and equivalence of rational transductions are
decidable (Schützenberger 1975; Gurari–Ibarra 1983 for functionality). So "does this font equal that
reference transducer?" is decidable in principle. This is a route to *formally verifying* a calculator
font for all inputs up to N_max.

*Realised (v3, research/v3-proof.md).* The + / − engine is proven at W = 3..8, and on the shipped v2.0 and
v2.1 fonts for operands of up to 8 digits, relative to a validated HarfBuzz 15.0 model and for shapings that
complete. The proof does not build one transducer: any automaton that reads `A+B=C` left
to right needs ≥ 10^W states (Myhill–Nerode). It runs the cascade symbolically instead, per layout, over
decision diagrams ordered by digit column.

### Theorem 3 (depth collapse). PROVEN

**Claim.** Every length-preserving rational function f: Σ*→Δ* is computed by 2 lookups (Type 8, then
Type 1 or Type 6). This holds up to glyph renaming: the output glyphs carry a hidden state tag, and a
third Type 1 pass removes it if needed. The construction uses G ≤ |Σ|·|Q_R| + |Δ|·|Q_L| glyphs.

**Proof.** Take a bimachine (Schützenberger 1961) with a right automaton Q_R, a left automaton Q_L and
an output function ω.

- Pass 1 (Type 8): position i becomes (x_i, q_R after reading x_{i+1..n}). Its lookahead reads the
  already-tagged neighbour, so the state propagates right to left.
- Pass 2 (Type 6, backtrack 1, output-sensitive): emit (ω(p, x_i, q), p′), where p is read from the
  processed left neighbour. ∎

General (non-length-preserving) rational functions follow from Elgot–Mezei: a right-sequential
labelling (Type 8) followed by a sequential transducer with string outputs (Type 6 calling Type 2, and
Type 2-with-empty-output or Type 4 for erasure). This is CONSTRUCTED, with the caveat that erasure
relies on HarfBuzz accepting empty MultipleSubst sequences.

**Consequence.** For a fixed font, depth L buys nothing beyond 2–3. Depth matters only when G is
constrained. Krohn–Rhodes then applies: a cascade of forward passes is exactly a cascade (wreath)
product of automata. A pass with transition monoid M can be traded for several passes whose glyph
alphabets carry only flip-flops and the simple groups dividing M (Krohn & Rhodes 1965). The carry monoid
{kill, propagate, generate} is aperiodic, so carry needs a single flip-flop. This is the automata-theoretic
reason carry is cheap.

### 2.1 Circuit analogy (pass = depth). CONJECTURED (proof sketch)

Allow G, R, C and E to be poly(N).

- **Upper bound.** One pass is in non-uniform **NC¹**:
  - rule matching over a window is AC⁰ with poly fan-in;
  - locating the k-th visible glyph and computing insertion offsets is counting, which is TC⁰ ⊆ NC¹;
  - the sequential state sweep is a prefix product over a finite monoid, which is NC¹.

  So O(1) passes stay in NC¹.
- **Lower bound.** Lay out a Barrington width-5 permutation branching program (Barrington 1989) as an
  inserted "instruction tape" with one cell per instruction. Each cell fetches its input digit at a
  cell-specific offset (poly many rules and cell glyphs). One Type 6 sweep composes S₅ permutations,
  with the state (120 values) held in the glyph identity. The output cells are then fetched to the
  result slots.

**Conjecture.** O(1)-pass poly-resource fonts = non-uniform NC¹.

Multiplication and division are in TC⁰ ⊆ NC¹ (division: Hesse, Allender & Barrington 2002), so they
have O(1)-pass font families *in principle*. The polynomials are astronomically large, and HarfBuzz's
max_len and the 65,535-glyph cap kill this in practice. It is a theoretical statement only.

The circuit analogy also explains why **one pass is strictly stronger than one AC⁰ layer**. A single
Type 6 sweep computes parity, A mod d, or A ÷ d for a constant d (long division with the remainder as
state). Barrington–Thérien (1988): aperiodic monoids give AC⁰, and non-solvable ones give NC¹-complete
word problems.

---

## 3. The cut (information) lower bound

### Theorem 4. PROVEN

**Setup.** Let a font compute, for every A with exactly N digits and a fixed B (for example B = `1`),
an output in which C = A+B is spelled entirely by descendants of `B=`.

- *Lineage*: an inserted glyph descends from the glyph whose Type 2 produced it; a ligature descends
  from its first component.
- GSUB preserves lineage order, so "descendants of the left part u = …A+" and "descendants of the
  right part v = B=" form a prefix and a suffix of the buffer at every stage.

Let pass ℓ have context span C_ℓ (visible glyphs, nested contexts included) and R_ℓ rules. Then

```
Σ_ℓ [ C_ℓ · log2(G+1) + log2(64·R_ℓ + 1) ]  ≥  N·log2(10) − 1.
```

**Proof.** Fix a pass and the cut between the u-part and the v-part.

- *Type 8 pass.* Positions in v are processed first. Their rules read lookahead inside v and backtrack
  that reaches into u by at most C_ℓ visible glyphs, which are still original. So the new v-part is a
  function of (old v-part, last ≤C_ℓ visible glyphs of the old u-part).
- *Forward pass.* The new v-part is a function of:
  - the old v-part;
  - the last ≤C_ℓ visible glyphs of the *new* u-part (the output-sensitive backtrack);
  - at most one match that starts in u and whose input (≤64) extends across the cut. That match is
    identified by its rule index and start offset: ≤ log2(64·R_ℓ+1) bits.

Glyphs hidden by flags carry no information, because the match outcome depends only on visible
identities. So each pass moves at most C_ℓ·log2(G+1) + log2(64R_ℓ+1) bits of information about u into
v. After the last pass, v must determine C and hence A. That is 9·10^(N−1) possibilities, which needs
≥ N·log2 10 − 1 bits. ∎

**Corollaries** (the same bound holds for subtraction, multiplication with B = 1, and division with
B = 1):

| Regime | Consequence |
|---|---|
| C, G constant (baseline design) | L = Ω(N). With G ≈ 1,700 and C ≈ 3: L ≳ 0.08·N. The baseline's N+1 transport passes are optimal up to a constant. |
| L constant | Σ C_ℓ·log2 G = Ω(N). With G ≤ 65,535: Σ_ℓ C_ℓ ≥ 0.2076·N − O(L·log R). Context **must** grow linearly. |
| L, C constant | log2 G = Ω(N): an exponential alphabet. Infeasible beyond N ≈ 5·C·L, because log2 65,535 = 16. |
| Engine caps context at C_max | L ≥ N·log2(10) / ((C_max+1)·16). For example, a cap of 64 gives L ≥ N/313. |
| HarfBuzz input cap of 64 | **Not** binding: backtrack and lookahead are uncapped, as verified. |

The bound treats the output as a glyph string. A **rendering escape hatch** exists outside the model:
glyph outlines may draw outside their advance box. In a monospace layout, B-digit k could be replaced by
a composite that draws result digit k at a constant offset of (W+2) advances. That gives one Type 8 pass
with rules per |B|, and no inserted result glyphs at all. It breaks copy/paste and selection semantics,
so it is noted as CONSTRUCTED and not recommended.

---

## 4. Addition constructions

Notation: the buffer is `a_|A| … a_1  op  b_|B| … b_1  =  r_K … r_1`, with K = W+1 inserted result
slots. Digits are numbered from the right.

### Lemma 5 (constant offsets). PROVEN

- In the full view, dist(r_k, b_k) = K+1 for every k. The slot r_k is K+1−k glyphs right of `=`, and
  b_k is k glyphs left of it.
- In the view V that hides exactly the B digits, dist_V(r_k, a_k) = K+2 for every k. The glyphs
  between them are a_{k−1..1}, op, `=`, and r_{K..k+1}: (k−1) + 1 + 1 + (K−k) + 1.

Without hiding, dist(r_k, a_k) = |B|+K+2 depends on |B|. That dependence is the entire reason the
baseline needed one pass per column.

### 4.1 The 4-pass adder. VERIFIED-EMPIRICALLY

| # | Lookup | Type / flags | Job |
|---|---|---|---|
| 1 | TAG | 8 | Right to left: `=` after a digit and not before a digit → EQT; digits before EQT → B; `+` → OPT; digits before OPT → A (maximal runs). |
| 2 | CONFIRM | 6 → nested 1 and 2 | Left to right: B after OPT/Bv → **Bv (GDEF ligature class)**; EQT after Bv → `EQV STOP S^W` (Type 2 inserts K = W+1 slots). Only valid expressions get slots. |
| 3 | FETCHB | 8, no flag | Slot r_k reads Bv_x at backtrack distance K+1 → S_x. If the right neighbour is exhausted, or no Bv is found, → SE. Exhaustion propagates leftward, so digits of earlier expressions are never read. |
| 4 | ADD | 8, **IgnoreLigatures** | Slot reads A_a at distance K+2 in the B-free view, and (carry, A-exhausted) from the processed right neighbour. Writes the final digit glyph `r{d}c{c}e{e}`, or blank RB when both operands are exhausted and the carry is 0 (k > 1). STOP (r_K) shows the final carry, or OVF if A has ≥ K digits. |

**Costs (independent of W except C and S).**

| Measure | Value |
|---|---|
| L | 4 (plus 2 nested) |
| G | 106 |
| R | 62 subtables: 7 + 2(+2 nested) + 12 + 39 |
| C | W+2 (FETCHB) and W+3 (ADD) |
| S | ≈ 90·W + 3 KB (measured) |
| E | (2W+2+K)/(|A|+|B|+2) |

**Correctness (PROVEN).** By Lemma 5 and induction from k = 1 leftwards in ADD, slot r_k holds
((a_k + b_k + c_k) mod 10, carry-out, [k > |A|]):

- For k ≤ |A|, the glyph at V-distance K+2 is a_k.
- For k = |A|+1, it is the glyph immediately left of A in V. That glyph is never an A tag, because TAG
  runs are maximal, and never a hidden Bv, because Bv glyphs are always followed by their own EQV.
  So that slot is marked exhausted, and the flag propagates.

**Empirical results** (scripts listed in Appendix B):

| W | Cases | Failures | Font size | hb time, `129+871=` | hb time, full-width W+W |
|---|---|---|---|---|---|
| 8 | 105 | 0 | 4.9 KB | — | — |
| 20 | 106 | 0 | 5.9 KB | 0.05 ms | ≈0.1 ms |
| 70 | 155 | 0 | 10 KB | — | — |
| 100 | 101 | 0 | 12.8 KB | 0.15 ms | 3.3 ms |
| 300 | 65 | 0 | 30 KB | 0.69 ms | 34 ms |
| 1,000 | 3 | 0 | 91 KB | 1.7 ms | 311 ms |
| 3,000 | 3 | 0 | 263 KB | 3.9 ms | 2.07 s |
| 16,400 | 3 (incl. 300-digit) | 0 | 1.4 MB | ≈0.1 s* | — |
| 32,000 | 3 (incl. 600-digit) | 0 | 2.76 MB | ≈0.1 s* | — |
| 33,000 | build did not finish in >9 min (fontTools Offset16 overflow resolution) | — | — | — | — |

\* Wall clock including process start.

Times are from `hb-shape -n` on this Mac. Full-width time is ≈3.1·10⁻⁷·W² s, i.e. quadratic: each
non-exhausted slot walks a backtrack of length about W in each of the subtables it tries. Edge cases
also checked:

- `12+34=5` is not evaluated (guard).
- `123=` and `1+2` are not evaluated.
- `99 1+1=` → 2.
- `x 7+8= 9+9=` → 15 and 18 (several expressions per run, computed in parallel by the same passes).
- A with W+1 digits → OVF.

The B > W guard was not built; it needs one CONFIRM rule with a (W+1)-glyph lookahead.

### 4.2 The 3-pass adder. VERIFIED-EMPIRICALLY (W = 12, 200, 1,000; 152 cases each; 0 failures)

1. INS: unconditional Type 2, `= → EQV STOP S^W`.
2. FETCHB + TAG in one Type 8. The slots are processed first and read the still-raw digits at distance
   K+1. The same lookup then tags B → Bv (ligature class), `+` → OPT and A digits as it continues
   leftwards.
3. ADD (IgnoreLigatures). r_1 validates the structure (OPT at V-distance K+1 and an A digit at K+2, and
   no digit, A, OPT or EQV immediately right of r_1). Otherwise it writes INV, which propagates as
   blank.

Costs: L = 3, G = 107, R ≈ 62, C = W+3, S ≈ 90·W. Cost of the saved pass: every `=` in the text gets
W+1 zero-width slot glyphs, even outside arithmetic. That affects performance and caret/cluster
behaviour, so **the 4-pass version is the better product choice**. The 3-pass version is the better
theorem.

### 4.3 Minimum number of passes

- **L = 1 is impossible with poly R. PROVEN.** Results must be inserted, which needs a forward lookup
  (Type 8 cannot change length). In one forward pass, all glyphs after `=` come from the single rule
  match at `=` (inserted glyphs are not revisited), so there are at most R·(bounded nested variation)
  distinct results. That is far fewer than 10^N. The only way out is the rendering escape hatch in §3.
- **L = 2. CONSTRUCTED.**
  1. Unconditional insertion.
  2. One unfiltered Type 8. r_1 learns m = |B| by matching `op` at distance K+1+m with digits in
     between (W rules). It fetches b_1 at K+1 and a_1 at K+m+2, and propagates (digit, carry, m) as
     glyph state, so G = O(W). r_k fetches b_k at K+1 and a_k at K+m+2, with rules per (m, a, b, c).

  Cost: R ≈ 200·W, C ≤ 2W+3, S ≈ 800·W² bytes, G ≈ 40·W.
- **Open problem 1.** Is L = 2 achievable with G = O(1) and S = O(W)? A single Type 8 has one view. In
  any view containing both a_k and b_k, their separation is |B|+1, so one of the two fetches has a
  |B|-dependent offset. That suggests "no", but no proof is known.

### 4.4 The tradeoff curve: conveyor with context cap C. VERIFIED-EMPIRICALLY

Use this if a target engine caps backtrack or lookahead (unknown for CoreText and DirectWrite; see the
hb-semantics and coretext-dwrite reports). It also confirms that the lower bound is tight.

CONFIRM inserts a hidden lane cell next to each operand digit (`A_d → A_d ca_d`) and a barrier cell
`caX` before the first one, and does the same for B (all mark class). In the view
`IgnoreBaseGlyphs + UseMarkFilteringSet{ca*, slots}`, the tape `caX ca… ca s_K … s_1` is contiguous, and
dist(s_k, ca_k) = K. Each conveyor pass is a Type 8 lookup: every visible cell copies the A-lane of the
cell c ≤ C positions to its left. Type 8 backtrack reads old values, so the whole tape shifts
synchronously by c. After passes totalling K, slot r_k holds a_k (or X past the barrier). The same is
done for the B-lane. A final Type 8 adds the two lanes plus carry with context 1.

`L = 2⌈(W+1)/C⌉ + 3`, G = 275, R ≤ 12 subtables per pass, context ≤ C.

| W | C | L (top-level lookups) | Cases | Failures |
|---|---|---|---|---|
| 20 | 1 | 45 | 103 | 0 |
| 20 | 2 | 25 | 103 | 0 |
| 20 | 4 | 15 | 103 | 0 |
| 20 | 8 | 9 | 103 | 0 |
| 20 | 21 | 5 | 103 | 0 |
| 60 | 1 | 125 | 43 | 0 |
| 60 | 7 | 21 | 43 | 0 |
| 60 | 64 | 5 | 43 | 0 |

Every test line also contains a second expression (` 7+8=`). Together with Theorem 4, **L = Θ(N/C) for
G = O(1) is tight** (PROVEN lower bound, VERIFIED construction).

### 4.5 Answers to the specific design ideas (a)–(e)

| Idea | Verdict | L / G / R / C |
|---|---|---|
| (a) Skip flags making the k-th digits adjacent | Works only with per-column glyph IDs (A_{x,k}, B_{x,k}) and one MarkFilteringSet per column, so one lookup per column. **No gain in L.** The useful use of skip flags is §4.1: hide B so that A is at a *constant offset* from every slot. | N+O(1) / 20N+O(1) / O(1) per pass / O(1) |
| (b) Pad both operands to width W | Works in O(1) passes without any filter. Padding needs |A| and |B|: either W counting rules with lookahead ≤ W (S = O(W²)) or Type 8 position tags (G = O(W)). Dominated by §4.1. | 4 / O(1) / O(W) / O(W), S = O(W²) |
| (c) Alphabet blow-up, k digits per glyph | Transport with packed glyphs: L ≈ N/k. Pairing rules ~10^{2k}, so k ≤ 2 is practical. Optimal for constant C by Theorem 4. | N/k / ~2·10^k·const / ~10^{2k} / O(1) |
| (d) Interleaving with Type 2 | Interleaving A with B requires moving Θ(N) digits across the operator cut. Theorem 4 applies unchanged, and with C = O(N) it reduces to §4.1/§4.4. **No independent gain.** | — |
| (e) Doubling (distance 2^r in round r) | L = O(log N), with C_max = Θ(N) in the last round and Σ C = Θ(N). Consistent with Theorem 4, but strictly dominated by §4.1 (O(1) passes with the same max C). | log N / O(1) / O(1) / up to N |
| Baseline transport (orchestrator draft) | Optimal for C = O(1). | N+1 (+cleanups) / ≈1,700 / ≈300 per pass / O(1) |

---

## 5. Subtraction, comparison, signs, fixed point

All of these are CONSTRUCTED (not built here). They use the same skeleton as §4.1 (TAG, CONFIRM/INSERT,
FETCHB, and a Type 8 core with IgnoreLigatures).

**Update (abacus agent, VERIFIED-EMPIRICALLY by them).** A 5-pass add/sub with negative results has
been built, using `fea_abacus.py` variant "compact". It returned 0 failures on all 2,464,200 cases at
W = 3. Instead of the dual-borrow core below, it uses:

- one Type 8 pass fusing fetch-A, carry/borrow, and an "all lower digits are zero" flag;
- one forward pass that, when the top borrow is −1, selects per digit (10−d) mod 10 if the lower digits
  are zero, else 9−d.

That is the ten's-complement variant compressed into two passes. L = 5 is confirmed.

- **Subtraction with negative results, 5 passes.**
  - The core Type 8 computes **both** a−b and b−a at once. State per slot: (d₁, d₂, borrow₁, borrow₂,
    A-exhausted). The b−a digit satisfies d₂ = (−d₁ − bo₁ − bo₂) mod 10, so G ≈ 10·2·2·2 + tags ≈ 200.
  - STOP (r_K, which is always past both operands) receives borrow₁, which is the sign.
  - Pass 5 is a forward Type 6. It broadcasts the sign left to right, selects d₁ or d₂, blanks leading
    zeros, and writes `−` into the blank immediately left of the first nonzero digit. It uses a
    one-glyph lookahead on the raw neighbour. Because |a−b| < 10^W, there is always a free slot (STOP
    itself if needed).
  - L = 5, G ≈ 250, R ≈ 100, C = W+3.
  - Alternative with a smaller G: ten's complement, i.e. a borrow pass, then sign broadcast (Type 6),
    then complement (Type 8, state "seen nonzero"), then zero suppression (Type 6). L = 7.
- **Comparison** (`a<b`, `a=b`, `a>b`, or a boolean). The core Type 8 tracks (borrow, all-equal). STOP
  displays the verdict glyph. L = 4, G ≈ 120.
- **Decimal fixed point** (F fractional digits). CONFIRM also pads each operand's fraction on the right
  to F digits: a nested Type 2 at the last fractional digit, with one rule per fraction length f ≤ F
  matched by backtrack `period D^{f−1}`. This adds 2F rules with C ≤ F.
  - The slots get a fixed `.` at position F+1 from the right, so both fetch distances stay constant
    (the `.` is counted on both sides).
  - L is unchanged (4 for +, 5 for −).
  - Multiplication yields 2F fractional digits. Trailing-zero suppression is one more right-to-left
    Type 8 pass.

---

## 6. Multiplication

### 6.1 Shift-and-add with two views. VERIFIED-EMPIRICALLY

K = 2W slots start as `P0`. For each multiplier digit j = 1..W there are two Type 8 lookups:

- **MA_j (IgnoreLigatures, B hidden).** r_k fetches a_{k−j+1} at the constant V-distance K+3−j and
  writes Q(acc, a, exhausted).
  - If the fetched glyph is op, `=` or a slot (k < j), it reads 0 and is not exhausted.
  - If it is anything else, A is exhausted, and the flag propagates leftwards.
- **MB_j (no flag).** r_1 fetches b_j at distance K+j. The pair (b_j, carry), with carry ≤ 9, flows
  right to left as glyph state. Output T(digit, carry, b) = (acc + a·b_j + c) split into digit and
  carry.

| W | L (top-level) | G | Cases | Failures | Size | Full-width hb time |
|---|---|---|---|---|---|---|
| 4 | 10 | 1,261 | 104 | 0 | 217 KB | — |
| 12 | 26 | 1,261 | 104 | 0 | 443 KB | — |
| 25 | 52 | 1,261 | 44 | 0 | 792 KB | 8.7 ms |
| 50 | 102 | 1,261 | 14 | 0 | 1.62 MB | 45 ms |

Costs: L = 2W+2; G = 1,261 (constant); R = 13 + 111 subtables per digit; C ≤ 3W; S measured ≈ 32 KB
per digit.

- The size is dominated by the 1,010-entry substitute arrays in MA_j. One normalising Type 1 pass per
  digit would remove them (estimated ≤ 2 KB + 4·W bytes per digit), at the cost of L = 3W+2.
- Time grows roughly as W^2.3–W^3.

### 6.2 Other multiplication regimes

| Construction | L | G | R per pass | C | Status |
|---|---|---|---|---|---|
| §6.1 two views | 2W+2 | 1,261 | ≈124 | ≤ 3W | VERIFIED (W ≤ 50) |
| m multiplier digits per pass (state carries b_j…b_{j+m−1}, m fetches of A) | ≈2W/m + 2 | ≈10·10^m·(9m+2)·2; m = 2 → ~40k | ≈10^m·(9m+2) | O(W) | CONSTRUCTED; m ≤ 2 under the 65,535-glyph cap |
| Systolic / iterative array (Atrubin 1965 real-time multiplier; one pass simulates one CA step, with old+new state in the glyph) | Θ(W) | O(1) | O(1) | O(1) | CONSTRUCTED. **Tight against Theorem 4 for C = O(1).** |
| **Soroban grid** (abacus agent): carry-save array multiplier laid out as a 2-D raster with row stride 2W+1 | **7** | ≈880 + 20W (the 20W are position tags; grid states are constant) | ≈400 rules in total | 2W+2 | VERIFIED by abacus: exhaustive W = 2, 3 (1.23M cases); random W = 4, 8, 16; hb-shape 14.2.1, HB 15.0 and CoreText. **E = Θ(W).** Binding limit is HB 15 max_ops (W = 24: 13/493 inputs abort; W = 32: 69/173 abort; aborts never produce a wrong digit) |
| Barrington / NC¹ tape | O(1) | poly(W), huge | poly | poly | theoretical (§2.1); superseded in practice by the grid |
| Karatsuba / FFT | — | — | — | — | Irrelevant. The cost driver is data movement (C, L), not digit-product count, and N ≤ a few hundred. |

**Conjecture 2.** With linear expansion (E = O(1)), G = O(1), C = O(N) and poly R, multiplication needs
ω(1) passes. Reasoning: a product digit is an inner product of Θ(N) digit pairs plus carries. A pass
offers only (i) poly-size decision lists of cubes over a window, which cannot sum N products (they
cannot even compute parity of N terms), and (ii) one finite-state sweep over a linear-length layout.

**Gap.** For C = Θ(N) and **linear** expansion, the bounds for multiplication are Ω(1) and O(N) passes.
With E = Θ(N) the gap is closed at Θ(1) by the grid. Closing the linear-expansion gap is the main open
theoretical question.

### 6.3 Raster-scan lemma (why the grid works). PROVEN

**Claim.** Let a buffer contain a grid of h rows × d cells laid out row-major with stride d. Let every
cell's value be a function f of its own input and of cells at fixed offsets in the **past** of a raster
order: (−1, 0) above, (−1, ±1) diagonals, (0, −1) left, and so on. Then one forward Type 6 lookup
computes all cell values in a single pass, with:

- backtrack length d+O(1);
- R = |rules of f|;
- G = |cell state space| + |input alphabet|.

**Proof.** A forward pass visits positions in raster order. Its backtrack reads the *already-rewritten*
output buffer (verified, §1.2), so the glyph at offset −d (or −d±1, or −1) already holds the computed
value of the cell above (diagonal, left). Apply f via nested Type 1. ∎

**Consequence.** One pass is not just "a finite-state sweep plus a window". It is a sweep over a
**2-D causal cellular automaton of width d**: a whole systolic array (h rows, i.e. h time steps) is
evaluated in one lookup. That turns the Θ(N)-pass systolic multiplier into O(1) passes once the grid of
Θ(N²) cells exists (E = Θ(N)). Theorem 4 is not violated, because C = Θ(N).

**Limits of the trick.**

- Dependencies must be raster-causal. A right-to-left dependency *inside* a row (ordinary carry
  propagation along the row) is not causal. The grid handles it with carry-save representation: the low
  digit goes down, the high digit goes down-left, and every cell value stays ≤ 99. Only one final Type 8
  ripple is needed on the last row.
- E = Θ(N) is required. Rows are inserted only for actual B digits, so the grid has ≈2W·|B| glyphs.
  HarfBuzz max_len (≥ max(256·len, 65,536) since 12.0) is not binding for realistic W.
- **max_ops binds on HarfBuzz 12.0–15.1** (14.2.1 included). Every successful match with span ≤ 255 is
  charged its span (§1.2). That gives ≈8W²·|B| charges against max(4,096·len, 65,536), so aborts start
  near W ≈ 24 (abacus agent's measurement). On 15.2+ the budget is 16× larger.
  - Spans > 255 are reportedly not charged, so a stride ≥ 256 (i.e. padding rows to at least 256 cells)
    would escape the budget at the cost of length and time. CONJECTURED; this is an engine-version
    detail.

---

## 7. Division

All CONSTRUCTED.

- **Dividing by a constant d.** One forward Type 6 pass does long division with the remainder as state,
  in place on A. Two more passes fetch the quotient to the slots (constant distance) and suppress
  zeros. A mod d alone is one pass.
- **Dividing by a variable single digit, L ≈ 6.**
  1. TAG.
  2. INSERT.
  3. Type 8: broadcast the divisor leftwards over A as state.
  4. Type 6: long division over A, state (divisor, remainder).
  5. Type 8: fetch quotient digits at V-distance K+2.
  6. Type 6: zero suppression.

  G ≈ 10·10·10 + tags.
- **Dividing by a W-digit B, restoring division with binary-greedy trials.**
  1. Precompute 2B, 4B and 8B with three single-digit multiplications. Each is one fetch plus one
     Type 8 carry pass, and the three blocks can run in the same passes.
  2. For each quotient digit (from the most significant), try subtracting 8B, 4B, 2B and B from the
     current remainder window. Greedy works because q ≤ 9 < 15.
  3. Each trial is a Type 8 subtract, fetching the multiple at an offset constant for that step, plus a
     forward Type 6 that commits or rolls back. That pass broadcasts the left-end borrow left to right
     and increments the current quotient slot, marked by a pointer glyph advanced once per digit.

  L ≈ 9·W_q + O(1) with W_q ≤ W; G ≈ 2–3k; R = O(100) per pass; C = O(W).
- **Lanes alternative.** Run 9 parallel comparison lanes, gather q* through 9 monotone rules, then one
  subtract. L ≈ 4·W_q.
- **O(1)-pass division via a raster SRT grid. CONJECTURED.** Restoring division is not raster-causal:
  choosing q needs a full comparison of the row, which is a right-to-left dependency. SRT /
  non-restoring division with a **redundant (carry-save) partial remainder** chooses each quotient digit
  from a constant number of leading remainder digits, plus the leading digits of B normalised by a
  constant-size table (Robertson / SRT; radix-10 SRT needs a digit set like {−9..9} and a selection
  table over about 2–3 leading digits).
  - In a row-major grid (one row per quotient digit, stride ≈2W), q is selected at the row's left end
    and flows rightward as state.
  - Each cell computes remainder′ = 10·remainder − q·b_k in carry-save form, reading the cell above at
    offset −d+1 (the ×10 shift) and b_k copied down from the row above.
  - Every dependency is raster-causal, so by the raster-scan lemma: one forward pass for the grid, plus
    TAG, INSERT, FILL, a final conversion of the signed-digit quotient (Type 8 ripple) and display.
  - Estimated L ≈ 7–8, G ≈ O(10³), C ≈ 2W+2, E = Θ(W).
  - Main risk: the size of the selection table and normalising B. Normalisation itself is a
    leading-digit-dependent scaling, which costs extra passes.

---

## 8. Expression evaluation

CONSTRUCTED. **Design rule: every intermediate result lives in a fixed-width K-slot register.** Fixed
widths keep every later fetch at a constant offset, and inner text can be hidden with mark filtering
(with a final cleanup back to base class).

- **Chained + and − (M operands, M fixed by the font).**
  - TAG counts operands right to left and tags operand t's digits with (t, sign). That costs 20·M
    glyphs; the tags are mark class.
  - Then one Type 8 accumulate pass per operand, using MarkFilteringSet {operand t}. Slot-to-digit
    distance is K+1. Accumulation is in ten's complement mod 10^K; for subtraction, add the 9's
    complement with carry-in 1.
  - Then sign/complement and display: 2–3 passes.
  - L = M + 5.
- **Precedence (`2+3*4`).** Treat the expression as a sum of products. Each term's products are computed
  in a hidden register inserted after the term. All terms run *in parallel in the same passes*, because
  the geometry is local and term-relative.
  - L ≈ (F_max − 1)·(2W+2) + M + O(1), where F_max is the most factors in one term.
- **Parentheses of depth d.** Evaluate inner groups first. Outer fetches skip the inner text via mark
  filtering and read the inner register at a fixed offset.
  - L ≈ d·[(F_max − 1)(2W+2) + M + c].
  - Glyphs grow additively with d (tags per depth), not multiplicatively.

---

## 9. Limits and maximum feasible N

**Hard caps.**

| Cap | Value |
|---|---|
| Glyphs | ≤ 65,535 |
| Lookups | ≤ 65,535 |
| Subtables per lookup | ≤ 65,535 |
| Context counts | uint16 |
| Coverage offsets in Type 8 / format 3 subtables | **Offset16**: 2·C + header must fit before the shared coverage, so C ≲ 32,700. W = 32,000 built; 33,000 did not. Format 2 (class-based) avoids per-position offsets, but it has no wildcard class. |
| HarfBuzz max_len | max(256·len, 65,536) in 12.0–15.1; max(512·len, 65,536) in 15.2+; max(64·len, 16,384) in 3.4–11.x, which would cap K ≈ 16,380 for short inputs |
| **HarfBuzz max_ops (design target: 12.0–15.1)** | max(4096·len, 65,536). Charges: 1 per nested call, plus the span of each successful match when the span is ≤ 255. 15.2+: clamp(65,536·len, 524,288, 2³⁰). |
| HarfBuzz sanitizer | ≤ 16,384 subtables in total, counted per LookupList entry; above that **the whole GSUB is ignored** (research/01 §7.4). Binds the two-view multiplier at ≈124·W subtables → W ≤ 132. |
| HarfBuzz input length | 64 |
| HarfBuzz nesting | 64 |
| OTS / browser size limits | not measured here (≈30 MB decompressed WOFF2 is commonly cited; to be verified by the browser track) |

**Practical cap: shaping time** on the reshape-per-keystroke path. Columns: **16 ms** is one
interactive frame; **1 s** is a tolerable worst case.

| Op | Construction | L | Hard-cap N_max (binding cap) | N at ≤16 ms full width | N at ≤1 s |
|---|---|---|---|---|---|
| + | 4-pass fetch (VERIFIED) | 4 | ≈32,700 (Offset16). **Within the 12.0–15.1 budget: K ≲ 16,000 for short inputs.** Each slot costs ≈4 ops (two span-2 Type 8 matches), measured with uharfbuzz 15.0: W = 16,400 needs len ≥ 17, and W = 32,000 needs len ≥ 32. Above that it aborts but stays correct. | ≈230 | ≈1,800 |
| + | 3-pass (VERIFIED) | 3 | same | ≈230 | ≈1,800 |
| + | Conveyor, C = 64 | 2⌈(W+1)/64⌉+3 | lookups: W ≲ 2·10⁶ (time binds first) | similar, O(W²) | similar |
| + | Fixed frame: pad both operands to W, one window of span ≈2W+3 (the abacus agent's construction) | O(1) | Offset16 on span 2W+3 → W ≲ 16,300 (half of the unpadded 4-pass, which fetches A and B in separate passes with span W+3) | ≈230 (est.) | ≈1,800 (est.) |
| + | Conveyor relay with hop C = 32,000 (beats Offset16) | 2⌈(W+1)/32,000⌉+3 (5–7) | HarfBuzz max_len: K ≲ 65,500 for short inputs | — | W ≈ 1,800; W = 65k would take ≈20 min |
| + | Multi-board, one glyph family per board, context cap 64 (§9.1) | B+O(1) with W_b ≈ 31 | G ≈ 60·B ≤ 65,535 → B ≲ 1,090 → N ≲ 33,000 | — | — |
| + | Multi-board, 3 shared families (done/current/pending), cap 64 (§9.1) | ≈2B | lookups 2B ≤ 65,535 → N ≲ 10⁶ (time binds long before) | — | — |
| + | Baseline transport | N+1+cleanups | G: position tags ≈20N → N ≲ 3,000 | not measured | not measured |
| + | k = 2 digit packing | ≈N/2 | rules 10⁴ per pass; G | not measured | not measured |
| − | Dual-borrow (CONSTRUCTED) | 5 | ≈32,700 | ≈220 (est.) | ≈1,700 (est.) |
| < = > | CONSTRUCTED | 4 | ≈32,700 | ≈230 (est.) | ≈1,800 (est.) |
| × | Two views (VERIFIED W ≤ 50) | 2W+2 | **max_ops on 12.0–15.1: within budget for every tested input at W ≤ 32**. At W = 40, short inputs (4×4 digits and up) abort; at W = 50, even 1×1 aborts. Outputs stay correct (abort-immunity), but this is out of budget. Cost ≈ W³ from the slots with k < j, whose zero-fetches carry charged spans ≈ 2W. Sanitizer: W ≤ 132. | ≈32–35 | ≈140–190 (15.2+ only) |
| × | m = 2 chunks (CONSTRUCTED) | ≈W+2 | G ≈ 40k | ≈45 (est.) | ≈250 (est.) |
| × | Soroban grid (abacus, VERIFIED to W = 16) | 7 | max_ops on 12.0–15.1: aborts from W ≈ 24 (a stride ≥ 256 might escape) | ≥16 (measured working); timing in report 08 | — |
| ÷ by digit | CONSTRUCTED | ≈6 | ≈32,700 | ≈200 (est.) | ≈1,500 (est.) |
| ÷ by W digits | Binary-greedy restoring (CONSTRUCTED) | ≈9W | C, lookups ≈ 9W | ≈15–20 (est.) | ≈70–90 (est.) |

Estimates scale the measured per-pass costs (≈3·10⁻⁷·W² s per O(1)-subtable fetch pass) by the pass
count. Short inputs stay fast even in huge fonts, because exhausted slots resolve in O(1): `129+871=`
took 1.7 ms at W = 1,000.

### 9.1 Recursion, multi-board, and beating the caps

Added after leads from the team lead.

**HarfBuzz limits (lead 1).** These match what is recorded in §1.2 from `hb-limits.hh` on GitHub main:

| Limit | Value |
|---|---|
| Nesting | 64 |
| Input context | 64 |
| max_ops | len·65,536, floor 524,288 |
| max_len | max(512·len, 65,536) |

Empirically, only the **input** length is capped at 64 (VERIFIED). Backtrack and lookahead are not
capped: 501 and 32,003 glyphs both worked here, and the arith-design helper independently reports a
103-glyph backtrack passing 600/600 cases. The binding structural cap is therefore not 64, and not the
65,535 count field. It is the **Offset16** coverage offsets in Type 8 and format-3 subtables, which
limit span to ≈32,700 (W = 32,000 built; W = 33,000 did not).

**Self-recursive lookups as a loop (Litherum's 2019 Addition Font, as reported; not re-fetched).**
VERIFIED-EMPIRICALLY with `recur.py`. A Type 5 rule `d1' lookup ONE  d1' lookup REC`, with REC calling
itself, rewrote exactly 64 glyphs per anchor in hb-shape 14.2.1:

| Run length | Rewritten | Later lookup (d5→d6) still ran? |
|---|---|---|
| ≤ 65 | n−1 | yes |
| 66, 70, 200 | 64 | **no** |

When the depth limit is hit, HarfBuzz sets `buffer->successful = false` (source: `recurse()`). That
**aborts every remaining lookup for the run**. A recursive loop must therefore be guaranteed by its own
context to terminate before depth 64; otherwise the whole calculator silently stops.

Theory (PROVEN within Theorems 1 and 4): recursion adds no power. A top-level pass with recursion depth
d ≤ 64 is one rational pass whose effective context span is ≤ d·(64 + lookahead). It enters Theorem 4
only through a larger C_ℓ. Recursion can therefore cut passes by at most a factor of about 64 versus
an equally capped non-recursive font. It helps only on an engine that caps backtrack/lookahead but
allows deep nesting. In HarfBuzz, plain long contexts already give 3–4 passes, and they have no
abort-on-overflow hazard. Recommendation: do not use recursion as a loop. Note also that the nesting
limit is engine-specific; Litherum reports 6 at the time.

**Fixed-frame theoretical max W.** A padded frame fetches a_k and b_k in one window of span ≈2W+3, so
Offset16 limits it to W ≲ 16,300. The unpadded 4-pass adder reaches ≈32,700 because each fetch spans
only W+3.

Offset16 can be beaten in two ways:

1. **Relay across passes** (the conveyor of §4.4 with hop C ≈ 32,000, CONSTRUCTED). Each extra 32K of
   distance costs 2 passes.
2. **Offset aliasing** (untested). Point every wildcard offset at a coverage table placed within the
   first 64 KB; only the offsets array itself has to be small, and it is 2 bytes per position. That
   gives a span of ≈32K by construction, so there is nothing to gain beyond relaying.

Formats 1 and 2 have no per-position offsets, but they have no wildcard either. Intermediate positions
contain operand digits of varying value, so they cannot be matched by a single class.

After relaying, the next caps are HarfBuzz max_len (K ≲ 65,500 for short inputs) and, far earlier,
**time**: full width costs ≈3·10⁻⁷·W² s, so W = 65,000 takes ≈20 minutes.

**O(log W) passes are pointless here.** With uncapped context, O(1) passes already work. With a cap
C_max, Theorem 4 forbids sub-linear depth: L ≥ N·log2 10 / ((C_max+1)·log2 G) ≈ N/313 for C_max = 64.
Window-chaining, doubling or hierarchy cannot change that.

**Multi-board / limbs** (abacus agent's construction; analysis here).

- *Cost model.* Split the operands into B boards of width W_b. Each board's SUM lookup uses
  UseMarkFilteringSet to hide every other board, so its windows are ≈2W_b+2 ≤ C_max. One Type 8 carry
  ripple then crosses all boards.
  - Glyphs: G ≈ B·g_b, where g_b ≈ 60 per board family (10 A, 10 B, ≈40 slot states). Each board needs
    its own glyph family because visibility is per glyph ID.
  - Lookups: L = B + O(1). Digits: N = B·W_b.
- *Optimal split under the caps* (C_max = 64, G ≤ 65,535, lookups ≤ 65,535).
  - W_b = ⌊(C_max − 2)/2⌋ = 31, because larger W_b only lowers B.
  - B ≤ 65,535 / 60 ≈ 1,090, so N_max ≈ 33,800 with L ≈ 1,090.
  - **Glyphs bind, not lookups.** Replacing per-board families with three shared families ("done",
    "current", "pending") makes G constant. Each board then costs one extra pass to promote the next
    "current", so L ≈ 2B ≤ 65,535 and N ≲ 10⁶. Time binds long before either cap.
- *Compared with the lower bound.* For C_max = 64 the bound is L ≥ N/313, and boards achieve L ≈ N/31.
  The 10× gap is the log2 G factor: each visible glyph carries one decimal digit (3.3 bits) instead of
  up to 16 bits. Packing 2 digits per glyph (100 values, 10⁴ pair rules) halves L. Going further needs
  10^{2k} rules and is not practical.
- *Boards versus the conveyor.* The conveyor (§4.4) gets the same order, L ≈ 2N/C, with G = 275 and no
  per-board families. **In HarfBuzz neither is needed**, because uncapped context gives L = 3–4. Boards
  and conveyors are the right tool only for an engine whose context cap the coretext-dwrite track
  confirms.
- *Hierarchical boards (boards of boards).* **No O(log N).** PROVEN by Theorem 4: under a context cap,
  every pass moves at most (C_max+1)·log2 G bits across the operator cut, whatever the hierarchy.
  Hierarchy can help only the carry, and the carry is already a single Type 8 pass.
- *Multiplication with boards.* Board-pair products (i, j) give O(B²) pair passes, each W_b-step:
  Θ(B²·W_b) = Θ(N²/W_b) passes. That is **worse** than the alternatives below.
  - With a cap C_max, the best known is Θ(N) passes, CONSTRUCTED:
    1. Align A with the slots once by conveyor (≈2N/C passes).
    2. For each multiplier digit, one Type 8 pass shifts the A-lane right by 1 and advances a pointer
       glyph.
    3. One Type 8 multiply-accumulate pass picks up b_j at the pointer slot and carries (b_j, carry)
       leftward.

    That is ≈2N + O(N/C) passes with context ≤ 1 for the per-digit work, G = O(1). It matches Atrubin's
    Θ(N) and the Ω(N/313) bound up to a constant.
  - So the answer to "O(B²) or O(B)?" is: Θ(N) = Θ(B·W_b) passes, not O(B). O(B) would need each pass to
    multiply a whole board, which means fetching W_b digits per slot per pass, with rules ~10^{W_b}.

---

## 10. Turing completeness: precise statement

- A font is a **fixed-depth cascade of L rational transductions**, so it computes a rational function
  (Theorem 2). Equivalently, it is a single (huge) functional finite-state transducer.
- It is **not Turing complete**. It cannot even recognise {aⁿbⁿ}, reverse a string, copy w ↦ ww, or add
  unbounded numbers. The input length is unbounded, but the computation is a constant number of
  finite-state sweeps.
- A *family* of fonts indexed by N can compute any function on inputs of length ≤ N (trivially, by
  lookup table). The real content is the resource tradeoff, captured by Theorem 4 and §2.1.
- **Unbounded recursion.** The spec does not forbid recursive contextual lookups. With unbounded
  nesting, recursive Type 5/6 calling Type 2 would be a context-sensitive rewriting system and plausibly
  Turing complete (CONJECTURED). Every shipping engine caps it (HarfBuzz: nesting 64 plus max_ops), so
  the point is moot.
- **Not GSUB.** HarfBuzz's experimental WASM shaper (used by "llama.ttf", 2024) is a different
  mechanism and is Turing complete by construction. It is out of scope.

---

## 11. Best construction recommendation

1. **Addition: use the 4-pass constant-offset adder of §4.1** (TAG, CONFIRM+INSERT, FETCHB, ADD with
   IgnoreLigatures).
   - L = 4, G = 106 (constant), R = 62 (constant), C = W+3, S ≈ 90·W bytes.
   - Verified with 0 failures up to W = 32,000.
   - Recommended product setting: **W ≈ 200**, which keeps worst-case shaping under one frame (≈34 ms at
     W = 300, ≈3 ms at W = 100). Larger W is safe because short inputs stay fast.
   - Budget on 12.0–15.1: ≈4·(W+1) ops for exhausted slots plus ≤ 2·max(|A|,|B|)·min(W+3, 255) for
     the fetches, against max(4096·len, 65,536). That is ≈ 1–2% of the budget at W = 200, and
     re-verified under uharfbuzz 15.0.0 with 0 failures and 0 aborts at W ≤ 3,000.
   - Hide B with the **ligature** GDEF class, not the mark class, so digits keep their advances.
   - Add the B > W guard: one CONFIRM rule with a (W+1)-glyph lookahead.
2. **Subtraction, comparison and decimals:** the same skeleton with the dual-borrow core (§5). L = 5,
   G ≈ 250.
3. **Multiplication: choose by W.**
   - For W ≤ ≈16–20, use the abacus agent's **7-pass soroban grid** (§6.2, §6.3). It has a constant
     pass count and is also verified on CoreText.
   - For larger W, use the **two-view shift-and-add** of §6.1. L = 2W+2, G = 1,261, verified to 50×50 on
     hb-shape 14.2.1. Add the normalising pass if font size matters.
   - **Design target W ≤ 32.** Re-tested under uharfbuzz 15.0.0 (the 12.0–15.1 budget):
     - W = 25 and 32: 0 aborts and 0 wrong, including full-width and 1×1 inputs.
     - W = 40: short inputs (4×4 and up) abort.
     - W = 50: every input class tested aborts, 1×1 included.
     - All aborted runs still produced the correct product.
   - Possible optimisation (CONSTRUCTED): add a pointer glyph so the slots with k < j skip the long
     zero-fetch. That removes the ≈W³ charge and should lift the budget limit to W ≈ 60–70.
4. **Division:** single-digit divisors via §7 (≈6 passes). Multi-digit divisors via binary-greedy
   restoring (≈9W passes), with W_q ≈ 15–20 for interactivity.
5. **If a target engine caps context length,** switch addition to the conveyor of §4.4. The lower bound
   guarantees you cannot beat 2⌈(W+1)/C⌉+O(1) by more than a constant factor.
6. **Baseline transport (N+1 passes)** is correct but provably wasteful whenever long contexts are
   available. Keep it only as a fallback for engines that cap context at a small constant.

---

## 12. Open problems

1. Can addition be done in 2 passes with G = O(1) and S = O(W)? (§4.3)
2. Multiplication with C = Θ(N), G = O(1) and linear expansion: Θ(1), Θ(log N), or Θ(N) passes?
   (Conjecture 2)
3. Prove the NC¹ characterisation of O(1)-pass poly-resource fonts (§2.1), including the exact role of
   skip flags. Counting the k-th visible glyph is TC⁰, which is harmless inside NC¹.
4. Measure the context caps and Type 8 semantics of CoreText and DirectWrite. Theorem 4 turns any cap
   C_max into a concrete minimum L for each N.

---

## Appendix A: generated FEA for the 4-pass adder, W = 3

@ANY is the class of all glyphs. Bv0–9 are GDEF ligature class. The ADD lookup has 39 rules following
the pattern shown.

```
lookup TAG {            # type 8, right to left
  rsub equal' @DIG by EQG;   rsub @DIG equal' by EQT;
  rsub @DIG' EQT by @B;      rsub @DIG' @B by @B;
  rsub @DIG plus' @B by OPT; rsub @DIG' OPT by @A;  rsub @DIG' @A by @A;
} TAG;
lookup BVAL { sub @B by @BV; } BVAL;
lookup INS  { sub EQT by EQV STOP S S S; } INS;                 # K = W+1 slots
lookup CONFIRM { sub [OPT @BV] @B' lookup BVAL;  sub @BV EQT' lookup INS; } CONFIRM;
lookup FETCHB {                                                 # distance K+1 = W+2
  rsub S' SE by SE;
  rsub Bv7 @ANY @ANY @ANY @ANY S' by S7;     # x10, one per digit
  rsub S' by SE;
} FETCHB;
lookup ADD { lookupflag IgnoreLigatures;                        # distance K+2 = W+3 in B-free view
  rsub [S0..S9 SE]' [r?c0e1 RB] by [r0c0e1 .. r9c0e1 RB];        # A exhausted, carry 0
  rsub A4 @ANY @ANY @ANY @ANY @ANY [S0..S9 SE]' [r?c1e0] by [r5c0e0 .. r4c1e0 r5c0e0];  # a=4, c=1
  ...
  rsub STOP' [r?c1e?] by r1c0e1;   rsub STOP' [all r, RB] by RB;
} ADD;
feature calt { lookup TAG; lookup CONFIRM; lookup FETCHB; lookup ADD; } calt;
```

## Appendix B: reproduction

Scripts are in `/private/tmp/claude-501/s/953631655332/scratchpad/theory/`. This is a scratch directory
and may be cleared; copy it if it needs to be kept.

| Script | What it does |
|---|---|
| `common.py` | font builder and hb-shape wrapper |
| `adder.py W trials` | 4-pass adder, random tests |
| `scale.py W…` | adder size and timing |
| `maxlen.py W…` | very wide adders |
| `adder3.py W` | 3-pass adder |
| `conveyor.py W C1,C2,… trials` | context-capped adder |
| `multiplier.py W trials` | two-view multiplier |
| `ctx64.py` | input cap of 64 vs lookahead of 501 |
| `recur.py` | self-recursive lookup: depth 64, then the rest of shaping aborts |
| `uhb.py` | re-tests under uharfbuzz (bundled HarfBuzz 15.0.0, the 12.0–15.1 budget) |

HarfBuzz source excerpts (fetched from GitHub main) are in `…/theory/dl/`.

## References

- Atrubin, A. J. (1965). A one-dimensional real-time iterative multiplier. *IEEE Trans. Electronic
  Computers* EC-14(3):394–399.
- Barrington, D. A. M. (1989). Bounded-width polynomial-size branching programs recognize exactly those
  languages in NC¹. *JCSS* 38:150–164.
- Barrington, D. A. M., & Thérien, D. (1988). Finite monoids and the fine structure of NC¹. *JACM*
  35(4):941–952.
- Berstel, J. (1979). *Transductions and Context-Free Languages*. Teubner.
- Eilenberg, S. (1974). *Automata, Languages, and Machines*, Vol. A. Academic Press.
- Elgot, C. C., & Mezei, J. E. (1965). On relations defined by generalized finite automata. *IBM J. Res.
  Dev.* 9:47–68.
- Engelfriet, J., & Hoogeboom, H. J. (2001). MSO definable string transductions and two-way finite-state
  transducers. *ACM TOCL* 2(2):216–254. Two-way transducers compute strictly more than any fixed font
  (e.g. reversal, copy).
- Gurari, E., & Ibarra, O. (1983). A note on finite-valued and finitely ambiguous transducers. *Math.
  Systems Theory* 16:61–66.
- Hesse, W., Allender, E., & Barrington, D. A. M. (2002). Uniform constant-depth threshold circuits for
  division and iterated multiplication. *JCSS* 65:695–716.
- Krohn, K., & Rhodes, J. (1965). Algebraic theory of machines I. *Trans. AMS* 116:450–464.
- Schützenberger, M.-P. (1961). A remark on finite transducers. *Information and Control* 4:185–196
  (bimachines).
- Schützenberger, M.-P. (1975). Sur les relations rationnelles. *LNCS* 33 (equivalence of functional
  transducers).
- HarfBuzz source, `src/hb-limits.hh` and `src/hb-ot-layout-gsubgpos.hh` (GitHub main, fetched
  2026-12-23).
- OpenType spec 1.9, GSUB/GDEF chapters.

Bibliographic details are from memory and were not re-fetched in this session. They should be
spot-checked before citation in the thesis.
