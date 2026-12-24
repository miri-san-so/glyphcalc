# Chapter 3. Model and theorems

This chapter fixes a model of a deployed GSUB engine and states what the model can and cannot compute. Under bounded nesting a fixed font
computes a rational function, so no font adds numbers of every length, and at a fixed width the number of passes is
bounded below by how far each pass reads. The chapter also gives the constant-offset lemma behind the adder and the
raster-scan lemma behind the multiplier. Section 3.11 reports the machine proof of + and − (operands up to 8 digits,
relative to a validated HarfBuzz 15.0 model), and Section 3.12 derives why the division grid takes at most three divisor
digits under the project's growth target.

Source convention: `[research/05 §x]` is the theory report, which this chapter follows. `[Dn]` and `[RTn-m]`
are DECISION-LOG entries and red-team objections. The first five status labels are copied from research/05;
the sixth, ARGUED, is added by the thesis:

- **PROVEN**: a proof or a complete proof sketch is given, under the stated model assumptions.
- **PROVEN (sketch)**: the argument is given in outline.
- **VERIFIED-EMPIRICALLY**: a font was built, shaped with an engine, and checked against big-integer arithmetic.
- **CONSTRUCTED**: an explicit construction is given on paper but was not built.
- **CONJECTURED**: believed, with supporting argument, but no proof.
- **ARGUED**: a claim that depends on documented or measured engine behaviour (HarfBuzz source, traces,
  CoreText measurements), not on the abstract model of Section 3.3 alone. It is supported by an argument that
  is complete relative to that behaviour, and by tests, but not by a proof. Chapter 4 uses it for layout
  safety, column locality and the fail-closed property.

Where the source gives a label for a theorem, this chapter repeats it unchanged. Where this chapter adds a
remark about how complete the written proof is, it says so in a separate "Thesis note".

---

## 3.1 Framing: the de-facto model of deployed engines

The model below is **not** a model of the OpenType specification. It is the de-facto computational model of
the engines that actually ship (HarfBuzz and CoreText), and it is valid where the specification is silent
[RT3-8].

What the specification says and does not say:

- It describes backtrack and lookahead sequences and the rule that after a match the client skips the
  glyphs that took part [research/04 §3 row 5; RT3-8].
- It does **not** state that the backtrack of a forward chained rule is matched against already-substituted
  glyphs. The spec's example for reverse chaining (Arabic) implies the output-sensitive lookahead for type 8
  only [RT3-8].
- It does not say what happens when a client runs out of work budget, and it has no word on a cap for
  backtrack, lookahead or nesting [research/01 §7].

Evidence that the engines agree on the behaviour the constructions need:

- HarfBuzz: from its source (`apply_forward` writes to an output buffer; `apply_backward` works in place)
  and from tests with 100,000-glyph ripples [research/01 §2, §3].
- CoreText: Swift harness plus Safari 17.6, 5,000-glyph ripples, 65 of 66 cases identical to HarfBuzz
  [research/02 §0.1; D15]. The one difference is the 20,000-glyph insertion stress test, a CoreText growth
  cap (Section 3.5).
- Numderline ships both behaviours in browsers [research/04 §1.3].
- **DirectWrite: unknown.** No Windows machine was available. Maxfield reports that DirectWrite confines a
  nested match to the span of the outer match, a semantic difference [research/02 §6; research/04 §1.2].

The spec's silence is itself a finding. Chapter 6 lists the other places where engines disagree.

---

## 3.2 Hypotheses

Every theorem below holds under these hypotheses. They are the ones the red team required [RT3-6, RT3-8,
RT3-17] plus the ones the model needs to be well defined.

- **H1 (bounded nesting).** Nested lookup depth is at most d. HarfBuzz uses d = 64; HarfBuzz 2.6.4 used 6
  [research/01 §7.1]. Without H1, Theorem 2 is false: Maxfield's font adds operands of unbounded length when
  nesting is unbounded [RT3-6; research/04 §1.2].
- **H2 (finite alphabet).** The glyph alphabet Γ is finite, with G = |Γ| ≤ 65,535, because `numGlyphs` is a
  uint16 [research/05 §1.1]. Everything a lookup can see about a glyph (GDEF class, membership in
  mark-filtering sets) is a function of the glyph ID, so it is part of the alphabet [RT3-17;
  research/05 §1.1].
- **H3 (input window).** The input sequence of a rule has at most 64 glyphs. Backtrack and lookahead are
  not capped by the engine [research/01 §9.2; research/02 §5]. (This is an engine fact, verified in
  HarfBuzz and CoreText. DirectWrite unknown.)
- **H4 (one shaping run).** The buffer is one run: the host has not split the expression
  [RT1-1; research/03 §2.2]. A split run is a different input. The model says nothing about which host
  markup splits runs; Chapter 6 maps that.
- **H5 (no budget exhaustion), except where stated.** The shaping budgets (`max_ops`, `max_len`, the
  CoreText growth cap) are not exhausted, and the font survives the sanitizer. Section 3.5 states what
  happens when this fails, because it can and it is silent.
- **H6 (no `morx`).** The font has no AAT `morx` table. With one, CoreText and HarfBuzz ignore GSUB for
  horizontal text [D16; research/02 §0.2].
- **H7 (feature stage).** All lookups run in one stage, in LookupList index order. This holds when every
  lookup is in `rlig` and the run is not shaped by the Arabic complex shaper. Under the Arabic shaper
  HarfBuzz runs `rlig` and `calt` in different stages [D25; research/03 §0 item 2].

---

## 3.3 The model

### 3.3.1 Buffers, classes and views

[research/05 §1.1]

- Γ is the glyph alphabet and the buffer is a word w in Γ*.
- GDEF assigns each glyph a class: 0 unassigned, 1 base, 2 ligature, 3 mark, 4 component. It may also
  define mark-filtering sets.
- Each lookup ℓ has a **visibility set** V_ℓ ⊆ Γ, fixed by its lookup flag. The **view** π_ℓ(w) is the
  subsequence of w that consists of glyphs in V_ℓ.
- A lookup neither matches nor rewrites hidden glyphs. Contexts jump over them.

Verified details that the model must respect [research/05 §1.1]:

- Class-0 glyphs are **not** hidden by `IgnoreBaseGlyphs`.
- HarfBuzz zeroes the advance of class-3 glyphs. Class-2 glyphs keep it. Hiding with the ligature class is
  therefore safe for glyphs that must still advance.

### 3.3.2 Semantics of one lookup

[research/05 §1.2, table]

| Type | Abstract operation on the view | What context sees |
|---|---|---|
| 1 Single, 3 Alternate (default) | letter-to-letter morphism V → Γ on visible glyphs | none |
| 2 Multiple | morphism V → Γ⁺. HarfBuzz also accepts an empty sequence, which deletes; the spec forbids it | none |
| 4 Ligature | left-to-right greedy rewriting of at most 64 visible glyphs into one | input only |
| 5, 6 Contextual, Chained | at each position, left to right: the first matching rule (backtrack b, input n ≤ 64, lookahead f) applies nested lookups at input positions, then the cursor jumps past the input | backtrack reads the **already-rewritten output buffer**; lookahead reads unprocessed input |
| 7 Extension | 32-bit offset wrapper, no semantics | none |
| 8 Reverse chaining single | right to left, single substitution, no nesting | lookahead reads **already-rewritten** glyphs; backtrack reads original glyphs |

Engine-specific facts used later (all VERIFIED-EMPIRICALLY with hb-shape 14.2.1 unless marked
[research/05 §1.2]):

- Input is capped at 64: a 64-glyph input rule applies, a 65-glyph one never does.
- Backtrack and lookahead are not capped. A 501-glyph lookahead and a 32,003-glyph type 8 backtrack work.
- Nesting depth is capped at 64 (from source, not tested there; tested for HarfBuzz in research/01 §9.3).

### 3.3.3 A font

A font is a fixed sequence of top-level lookups ℓ_1 ... ℓ_L, applied in LookupList order within a stage.
The function it computes is F = ℓ_L ∘ ... ∘ ℓ_1 [research/05 §1.3].

### 3.3.4 Resource measures

[research/05 §1.4]

| Symbol | Meaning |
|---|---|
| N | operand digits; W is the designed maximum |
| L | top-level lookups ("passes") |
| G | glyphs |
| R | rules: subtables for type 8 and format 3, or rules for format 1 and 2 |
| C | context span: the largest number of visible glyphs read by one rule, nested rules included |
| S | GSUB bytes |
| E | expansion: output length divided by input length |
| T | shaping time |

The thesis reports all of these for every design. RT3-4 showed that a single measure such as the number of
passes is misleading: both designs take Θ(N²) time [RT3-4].

---

## 3.4 Expressive power

### Theorem 1 (each lookup is rational). PROVEN (sketch)

**Statement.** Under H1 to H3, for every lookup ℓ the map w ↦ ℓ(w) is a rational function, that is, it is
realised by a functional finite-state transducer [research/05 §2].

**Proof sketch** [research/05 §2].

1. Hidden glyphs are copied unchanged and do not change state. It suffices to treat the view π_ℓ(w) and
   to interleave hidden glyphs back in. Because visibility is a function of the glyph ID (H2), this is
   finite-state.
2. *Forward contextual (types 5 and 6).* Take a transducer whose state is the last b visible output
   glyphs (for the backtrack) plus a pending-rewrite buffer of at most 64 input glyphs. A lookahead of f
   visible glyphs is a regular property of the remaining suffix, so a right-to-left automaton supplies it
   (a bimachine). Nested lookups act in a bounded window (input ≤ 64, depth ≤ d by H1, each nested rule
   with bounded context), so every application is a bounded rewrite. The jump past the input is finite-state.
3. *Type 8* is the mirror image: a right-sequential transducer with a bounded left lookahead.
4. *Types 1 to 4* are morphisms or bounded greedy rewrites.

Rational functions are closed under these constructions [Eilenberg 1974; Berstel 1979, as cited in
research/05].

**Thesis note.** With skipping flags a lookahead reaches an unbounded distance in the raw buffer, so a pass
is a rational function with *regular lookahead* and is not sequential in general [RT3-17]. The sketch above
already uses a bimachine for this reason. The hypothesis H1 is what RT3-6 required; the source sketch does
not spell out the nested type 2 case, and the full write-up must.

### Theorem 2 (a fixed font computes a rational function; no unbounded adder). PROVEN

**Statement.** Under H1 to H7, F = ℓ_L ∘ ... ∘ ℓ_1 is a rational function [research/05 §2].

**Proof.** Rational functions are closed under composition [Elgot and Mezei 1965]. Apply Theorem 1 to each
lookup. ∎

**Corollary 2a (no font adds for all N).** *Proof* [research/05 §2]. The image of a regular language under a
rational function is regular. Restrict F to the regular input language `10*+0=` and intersect the image
with the regular language `10*+0=10*`. A correct adder would give {10ⁿ+0=10ⁿ : n ≥ 0}, which is not regular
by the pumping lemma. The identification of glyph output with text goes through the font's display map,
which is letter to letter. ∎

So every arithmetic font has a hard maximum width N_max. The research question is how the resources scale
with N [research/05 §2].

**Corollary 2b (not Turing complete).** Every shaping run is a bounded computation of L finite-state sweeps.
HarfBuzz's `max_len`, `max_ops` and nesting caps make it total and bounded even for hostile fonts
[research/05 §2, §10]. The font cannot recognise {aⁿbⁿ}, reverse a string, copy w ↦ ww or add unbounded
numbers [research/05 §10]. (Two-way transducers compute strictly more [Engelfriet and Hoogeboom 2001,
cited in research/05].)

**Corollary 2c (decidability).** Functionality and equivalence of rational transductions are decidable
[Schützenberger 1975; Gurari and Ibarra 1983, as cited in research/05]. So whether a font equals a reference
transducer is decidable in principle, for every input up to N_max. This is a route to formal verification
[research/05 §2].

**Thesis note.** The route in 2c has not been carried out. RT3-10 required either transducer equivalence
checking or a per-pass invariant argument; PLAN §10 and D34 record exhaustive small-N tests and an
independent oracle in its place, and a formal argument "goes on the thesis roadmap" [RT3-10 verdict].

**Update for v3.** The product construction of 2c is still not carried out, and Section 3.11 shows that it cannot be
carried out for the shipped widths. A different formal argument was made for + and − (D59): symbolic simulation of
the cascade, relative to a validated model of HarfBuzz 15.0. Section 3.11 states what it proves and what it assumes
[D59; research/v3-proof.md §0, §2].

### Theorem 3 (depth collapse). PROVEN

**Statement.** Every length-preserving rational function f: Σ* → Δ* is computed by 2 lookups (type 8, then
type 1 or type 6), up to glyph renaming. The output glyphs carry a hidden state tag, and a third type 1
pass removes it if needed. The construction uses G ≤ |Σ|·|Q_R| + |Δ|·|Q_L| glyphs [research/05 §2].

**Proof** [research/05 §2]. Take a bimachine [Schützenberger 1961] with a right automaton Q_R, a left
automaton Q_L and an output function ω.

- *Pass 1 (type 8).* Position i becomes (x_i, q), where q is the state of the right automaton after reading
  x_{i+1..n}. The lookahead reads the already tagged neighbour, so the state travels right to left.
- *Pass 2 (type 6, backtrack 1, output-sensitive).* Emit (ω(p, x_i, q), p′), where p is read from the
  already processed left neighbour. ∎

General rational functions that change length follow from Elgot and Mezei: a right-sequential labelling
(type 8) followed by a sequential transducer with string outputs (type 6 calling type 2, and type 2 with an
empty output, or type 4, for erasure). That extension is **CONSTRUCTED**, and erasure relies on HarfBuzz
accepting empty multiple-substitution sequences [research/05 §2].

**Consequence** [research/05 §2]. For a fixed font, depth buys nothing beyond 2 or 3 passes. Depth matters
only when the alphabet is constrained. A cascade of forward passes is exactly a wreath product of
automata. By Krohn and Rhodes (1965), a pass with transition monoid M can be traded for several passes whose
glyphs carry only flip-flops and the simple groups dividing M. The carry monoid {kill, propagate, generate}
is aperiodic, so carry needs one flip-flop. This is the automata-theoretic reason that carry is cheap.

**How this fits Theorem 4.** Theorem 3 does not contradict a pass-count lower bound, because the glyph
count G in Theorem 3 is part of the cost and can be exponential in N. The width-N adder has a function table
of exponential size, so "2 passes suffice for any fixed N" is true and useless, at the price of an
exponential alphabet [RT3-5]. Theorem 4 prices G in bits.

---

## 3.5 Engine failure semantics (part of the model)

These are facts about HarfBuzz and CoreText, not theorems. They belong to the model because a failing
shaping run produces output, and Chapter 4 classifies fonts by what that output is.

**Budgets.** `len` is the number of input characters before any insertion [research/01 §7.1].

| HarfBuzz | max_len | max_ops | Source |
|---|---|---|---|
| 2.6.4 (2019) | max(32·len, 8,192) | max(64·len, 1,024), nesting 6 | research/01 §7.1 |
| 3.4 to 11.x | max(64·len, 16,384) | max(1,024·len, 16,384) | research/05 §1.2 |
| **12.0 to 15.1**, incl. 14.2.1 and uharfbuzz 15.0.0 | max(256·len, 65,536) | **max(4,096·len, 65,536)** | research/01 §7.1; research/05 §1.2 |
| 15.2 and main | max(512·len, 65,536) | max(65,536·len, 524,288), clamped to 2³⁰ | research/01 §7.1; research/05 §1.2 |

Design target: the 12.0 to 15.1 budget, because shipped browsers lag the newest release [D30].

**What is charged in 12.0 to 15.1** [research/05 §1.2; research/01 §7.2]: one per nested-lookup call, plus
the span (backtrack + input + lookahead) of every successful context match, type 8 included, when the span
is at most 255. Spans over 255 are not charged. Walking long contexts costs time but no budget. Version
15.2 and later add charges for skipped glyphs and per-pass charges.

**Abort semantics, VERIFIED.** From HarfBuzz 12.0, when `max_ops` runs out, the nesting limit is hit or
`max_len` is exceeded, `buffer->successful` becomes false. Every later **forward** lookup does nothing.
**In 12.0 to 15.1, Type 8 lookups still run; in 15.2 and later they do not**: `apply_backward`, the stage loop
and the nested-record loop check the flag too, so nothing runs after an abort, and the lookup in which it lands
stops mid-pass [D51]. Changes already made in place survive, and insertions of the failing lookup are
discarded. `hb_shape()`, which browsers use, ignores the failure flag, so the application receives the partial
buffer [research/01 §7.3; research/05 §1.2]. In HarfBuzz 11.x and earlier, an exhausted nested call is
skipped and shaping continues [research/01 §0 finding H]. Research/05 §1.2 states the abort semantics
without this version qualifier; follow research/01.

**Where an abort lands.** An abort can fall in the middle of a forward pass. Single substitutions already
made stay in place [research/05 §1.2; D33, "VERIFIED by trace"].

**Abort-safety taxonomy** [research/05 §1.2; D33]. Every font is in exactly one class.

1. **Abort-exact.** Every pass after the last possible abort point is type 8. Each such pass runs to
   completion on complete inputs, so the answer is still correct. This holds for the adders and the two-view
   multiplier, *provided* the forward CONFIRM pass cannot itself exhaust the budget.
   Evidence: `129+871=` on the W = 32,000 adder gives `1000` with `hb_shape_full` reporting failure; 17 of 25
   aborted 50×50-class multiplications still gave the correct product and none gave a wrong one
   [research/05 §1.2; D32].
2. **Fail-closed.** Digits become visible only in a final forward pass, which is skipped after an abort. The
   result is no answer. The abacus fonts of the research track (D30, D31), including the 7-pass grid
   prototype, are of this kind, and so are the shipped v1 and v2 fonts, including the shipped D43 grid
   multiplier: every computed glyph is empty and zero-width until SEAL, the last forward pass [D33; D43].
   On a line with several expressions an abort inside SEAL leaves some expressions with exactly their
   result and the rest with none; D37 calls this PARTIAL and counts it as fail-closed.
3. **Unsafe.** A type 8 pass reads the output of a forward pass that was cut off, then writes visible
   digits. The result is a plausible wrong number.

**Design rule (D33).** Every GlyphCalc font must be abort-exact or fail-closed, never unsafe. A type 8
digit-revealing pass is safe only if everything it reads was also produced by type 8 passes. Abort immunity
is an engine-internal behaviour and "must not be the design point" [research/05 §1.2].

**Methodology correction (D32).** An earlier claim of "50×50 multiply, 0 failures" was masked: those runs
aborted but still printed correct digits. Harnesses must assert that `hb_shape_full` succeeded, not only
check the output. The safe multiplier limit under the 12.0 to 15.1 budget is W ≤ 32 [D32].

**CoreText.** A separate growth cap applies: if the glyph count at any stage exceeds 128 × the input length,
CoreText skips every later lookup and shows the raw intermediate glyphs [D29; research/02 §4.3]. Chapter 6
covers it.

---

## 3.6 The cut lower bound

### Theorem 4 (passes versus reach). PROVEN

**Setup** [research/05 §3]. Let a font compute, for every N-digit A and a fixed B (for example B = `1`), an
output in which C = A + B is spelled entirely by glyphs that descend from `B=`.

- A glyph's *lineage*: an inserted glyph descends from the glyph whose type 2 produced it. A ligature
  descends from its first component.
- GSUB preserves lineage order. So at every stage, the descendants of the left part u = ...A+ and the
  descendants of the right part v = B= form a prefix and a suffix of the buffer.

Let pass ℓ have context span C_ℓ (visible glyphs, nested contexts included) and R_ℓ rules. G is the number
of glyphs.

**Statement.**

```
Σ_ℓ [ C_ℓ · log2(G+1) + log2(64·R_ℓ + 1) ]  ≥  N · log2(10) − 1.
```

**Proof** [research/05 §3]. Fix a pass and the cut between the u-part and the v-part.

- *Type 8 pass.* Positions in v are processed first. Their rules read lookahead inside v, and backtrack that
  reaches into u by at most C_ℓ visible glyphs, which are still original. So the new v-part is a function of
  (old v-part, last ≤ C_ℓ visible glyphs of the old u-part).
- *Forward pass.* The new v-part is a function of: the old v-part; the last ≤ C_ℓ visible glyphs of the
  **new** u-part (the output-sensitive backtrack); and at most one match that starts in u and whose input
  (≤ 64) extends across the cut. That match is identified by its rule index and start offset, which is at
  most log2(64·R_ℓ + 1) bits.

Glyphs hidden by flags carry no information, because match outcomes depend only on visible identities. So
each pass moves at most C_ℓ·log2(G+1) + log2(64·R_ℓ + 1) bits of information about u into v. After the last
pass, v must determine C and hence A. There are 9·10^(N−1) such A, which needs at least N·log2(10) − 1 bits.
∎

The same bound holds for subtraction, and for multiplication and division with B = 1 [research/05 §3].

**Corollaries** [research/05 §3]:

| Regime | Consequence |
|---|---|
| C, G constant (transport design) | L = Ω(N). With G ≈ 1,700 and C ≈ 3, L ≳ 0.08·N. The N+1 transport passes are optimal up to a constant |
| L constant | Σ C_ℓ·log2 G = Ω(N). With G ≤ 65,535, Σ C_ℓ ≥ 0.2076·N − O(L·log R). Context must grow linearly |
| L, C constant | log2 G = Ω(N): an exponential alphabet. Infeasible beyond N ≈ 5·C·L, because log2 65,535 = 16 |
| Engine caps context at C_max | L ≥ N·log2(10) / ((C_max+1)·16). A cap of 64 gives L ≥ N/313 |
| HarfBuzz input cap of 64 | not binding: backtrack and lookahead are uncapped |

**Tightness.** For constant G, the conveyor construction achieves L = 2⌈(W+1)/C⌉ + 3 with G = 275 for every
cap C. VERIFIED-EMPIRICALLY for W = 20 with C ∈ {1, 2, 4, 8, 21} and W = 60 with C ∈ {1, 7, 64}, 103 and 43
cases each, 0 failures [research/05 §4.4]. So L = Θ(N/C) is tight. The lower bound is PROVEN and the
construction is VERIFIED.

**Hypotheses that matter.** The bound is about *glyph strings*. A "rendering escape hatch" lies outside the
model: glyph outlines may draw outside their advance box, so B-digit k could be replaced by a composite that
draws result digit k at a constant offset of (W+2) advances. That gives one type 8 pass and no inserted
result glyphs. It breaks copy and selection semantics and is CONSTRUCTED, not recommended
[research/05 §3]. This also means the bound says nothing about what a renderer draws, only about the glyph
sequence the shaper outputs.

**Thesis note.** The proof in research/05 is a compressed argument. For the thesis, the following steps need
a full write-up: (i) that nested lookups inside one match add no information beyond the match's span, which
holds because they act inside the ≤ 64-glyph input window by H1 and H3; (ii) the lineage-order claim in the
presence of type 2 insertions that happen *inside* a straddling match; (iii) that the extra "+1" in
log2(G+1) accounts for the blank. I do not find an error in these steps, but the source does not write them
out.

### Proposition 6 (one pass is impossible). PROVEN

*(Numbering of propositions is introduced in this thesis. Status and argument are from research/05 §4.3.)*

L = 1 is impossible with polynomially many rules. Results must be inserted, and only a forward lookup can
insert (type 8 cannot change length). In one forward pass, every glyph after `=` comes from the single rule
match at `=`, because inserted glyphs are not revisited. There are at most R times a bounded nested variation
distinct results, far fewer than 10^N. The only escape is the rendering escape hatch above [research/05 §4.3].

### Proposition 7 (recursion adds no power; boards of boards give no O(log N)). PROVEN

[research/05 §9.1; stated there as "PROVEN within Theorems 1 and 4".]

- A top-level pass with recursion depth d ≤ 64 is one rational pass whose effective context span is at most
  d·(64 + lookahead). It enters Theorem 4 only through a larger C_ℓ. Recursion cuts passes by at most a
  factor of about 64 compared with an equally capped non-recursive font.
- Under a context cap, every pass moves at most (C_max+1)·log2 G bits across the operator cut, whatever the
  hierarchy. So hierarchical boards ("boards of boards") cannot give O(log N) passes.
- Recursion as a loop is also unsafe: iteration 65 aborts all later forward lookups, so a recursive loop
  must terminate by its own context before depth 64 [research/05 §9.1, VERIFIED with `recur.py`; D6, D23].

---

## 3.7 Constant offsets and the adder

### Lemma 5 (constant offsets). PROVEN

[research/05 §4]

Notation: the buffer is `a_|A| ... a_1  op  b_|B| ... b_1  =  r_K ... r_1`, where K = W+1 is the number of
inserted result slots, and digits are numbered from the right.

**Statement.**

1. In the full view, dist(r_k, b_k) = K+1 for every k.
2. In the view V that hides exactly the B digits, dist_V(r_k, a_k) = K+2 for every k.

**Proof.** Slot r_k is K+1−k glyphs to the right of `=`, and b_k is k glyphs to the left of it, so the
distance is (K+1−k) + k = K+1. In V the glyphs between a_k and r_k are a_{k−1..1}, op, `=`, and
r_{K..k+1}, that is (k−1) + 1 + 1 + (K−k) = K+1 glyphs, so r_k is K+2 glyphs from a_k. ∎

Without hiding, dist(r_k, a_k) = |B| + K + 2, which depends on |B|. That dependence is the whole reason the
baseline needed one pass per column [research/05 §4].

### The 4-pass adder (VERIFIED-EMPIRICALLY; correctness PROVEN from Lemma 5)

[research/05 §4.1]

| # | Lookup | Type / flags | Job |
|---|---|---|---|
| 1 | TAG | 8 | Right to left: `=` after a digit and not before a digit becomes EQT; digits before EQT become B; `+` becomes OPT; digits before OPT become A (maximal runs) |
| 2 | CONFIRM | 6, nested types 1 and 2 | Left to right: B after OPT or Bv becomes Bv (GDEF ligature class); EQT after Bv becomes `EQV STOP S^W` (type 2 inserts K = W+1 slots). Only valid expressions get slots |
| 3 | FETCHB | 8, no flag | Slot r_k reads Bv_x at backtrack distance K+1 and becomes S_x; exhausted slots become SE, and exhaustion propagates leftward |
| 4 | ADD | 8, `IgnoreLigatures` | Slot reads A_a at distance K+2 in the B-free view and (carry, A-exhausted) from the processed right neighbour. Writes the final digit glyph, or blank when both operands are exhausted and carry is 0. STOP shows the final carry, or OVF if A has K or more digits |

Resources, from the theory track's construction [research/05 §4.1]: L = 4 (plus 2 nested), G = 106,
R = 62 subtables, C = W+2 and W+3, S ≈ 90·W + 3 KB. G and R do not depend on W. The shipped engine is a different construction with the
same core (Chapter 4 §4.5): rods inserted after `=` read b_k at the constant distance W+2 (FETCH_B, no
flag) and a_k at W+3 in the B-free view (FETCH_A, `IgnoreLigatures`), with W = 169 [D36]. Its numbers
cover the whole calculator (+, −, ×, ÷, guards and display), not the adder alone: 2,239 glyphs, 20
top-level lookups, 97 lookups, 400 subtables, 1,442 rules, GSUB 127,548 bytes (D43 build) [D43; v2 §5]. The
v2.0 release candidate replaces FETCH_B and FETCH_A by one Type 8 fetch pass per chain operand, reading at
R+t+2 in a view where the operands already read are hidden ligatures (Chapter 4 §4.11, Lemma 4.7): 2,812
glyphs, 26 top-level and 135 lookups, GSUB 167,644 bytes [D53]; D54 raised these to 3,109 glyphs and 169,202 bytes.
The + and − rods add no glyphs that depend on W [D36].

**Correctness** [research/05 §4.1, PROVEN by Lemma 5 and induction from k = 1 leftwards in ADD]. Slot r_k
holds ((a_k + b_k + c_k) mod 10, carry-out, [k > |A|]):

- For k ≤ |A|, the glyph at V-distance K+2 is a_k.
- For k = |A|+1, it is the glyph just left of A in V. That glyph is never an A tag, because TAG runs are
  maximal, and never a hidden Bv, because Bv glyphs are always followed by their own EQV. So the slot is
  marked exhausted and the flag propagates.

**Empirical support** [research/05 §4.1]: 0 failures at every width tested. The suites are small at large W
(3 cases from W = 1,000 up), so the large-W rows show that the construction builds and computes, not that
every input was covered.

| W | Cases | Failures |
|---|---|---|
| 8 | 105 | 0 |
| 20 | 106 | 0 |
| 70 | 155 | 0 |
| 100 | 101 | 0 |
| 300 | 65 | 0 |
| 1,000 | 3 | 0 |
| 3,000 | 3 | 0 |
| 16,400 | 3 | 0 |
| 32,000 | 3 | 0 |
| 33,000 | build did not finish in more than 9 minutes (fontTools Offset16 overflow resolution) | n/a |

Re-test under the stricter HarfBuzz 15.0 budget: W = 8 to 3,000, 0 wrong and 0 aborts; in-budget limit for
short inputs about 16,000 slots; W = 200 uses 1 to 2 % of the budget [D32; research/05 §11]. The abacus track
adds exhaustive small cases: all 2,464,200 add and subtract cases at W = 3, 0 failures [D31;
research/05 §5 update]. For the shipped fonts (D43 build): the exhaustive HarfBuzz suite gives Regular
267,574 / 267,574 and Strict 267,618 / 267,618 lines correct with 0 aborts, CoreText 2,402 / 2,402 per
style, and every defined GSUB mapping is either observed (9,281) or proven unreachable (1,486), so reachable
coverage is 100 % [D43; D44]. For the release (D54): Regular 290,447 / 290,447 and Strict 290,476 /
290,476, CoreText 3,163 / 3,163, reachable coverage 13,611 / 13,611 with 3,085 mappings proven unreachable
[D54]. Chapter 5 gives the suites.

**Limits** [research/05 §9; D29]. Offset16 in type 8 and format-3 subtables caps the span at about 32,700
glyphs (W = 32,000 builds, W = 33,000 did not). Within the 12.0 to 15.1 budget, K ≲ 16,000 for short inputs.
Safari's 128× growth cap lowers the practical width for addition to about 169 [D29]. The shipped fonts use
W = 169 for + and − [D36]. That number was derived from the growth of the v1 frame (3N+4 glyphs, so
3N+4 ≤ 512 for `1+1=`). With rods, `1+1=` grows only to 174 glyphs (43.5×, inside the 64× target; 193 glyphs and 48.25× in the
v2.0 release candidate, whose 169 rods hold 160 integer and 8 fraction digits [D52, D53]), so the
growth cap no longer binds at 169; W = 169 is a chosen width inside the measured limits (Chapter 4 §4.5.9).

**The 3-pass adder** [research/05 §4.2, VERIFIED-EMPIRICALLY, W = 12, 200, 1,000]. It folds the tagging into
the fetch. It puts invisible slots after every `=`, even outside arithmetic, so the 4-pass version is the
better product choice and the 3-pass version the better theorem.

**The 2-pass adder** [research/05 §4.3, CONSTRUCTED]. L = 2 works with G = O(W), R ≈ 200·W and
S ≈ 800·W² bytes. **Open problem 1:** is L = 2 achievable with G = O(1) and S = O(W)? A single type 8 has one
view; in any view containing both a_k and b_k their separation is |B|+1, so one fetch has a |B|-dependent
offset. That suggests no, but there is no proof [research/05 §4.3, §12.1].

---

## 3.8 Multiplication and the raster-scan lemma

### Lemma (raster scan). PROVEN

[research/05 §6.3]

**Statement.** Let a buffer contain a grid of h rows by d cells, laid out row-major with stride d. Let every
cell's value be a function f of its own input and of cells at fixed offsets in the *past* of raster order:
(−1, 0) above, (−1, ±1) diagonals, (0, −1) left, and so on. Then one forward type 6 lookup computes all cell
values, with backtrack length d + O(1), R = |rules of f| and G = |cell state space| + |input alphabet|.

**Proof.** A forward pass visits positions in raster order. Its backtrack reads the already-rewritten
output buffer (engine fact, Section 3.3.2). So the glyph at offset −d (or −d±1, or −1) already holds the
computed value of the cell above (diagonal, left). Apply f through nested type 1 lookups. ∎

**Consequence.** One pass is not only "a finite-state sweep plus a window". It is a sweep over a 2-D causal
cellular automaton of width d. A whole systolic array, with h rows meaning h time steps, is evaluated in one
lookup. That turns a Θ(N)-pass systolic multiplier into O(1) passes once the grid of Θ(N²) cells exists,
that is, with expansion E = Θ(N). Theorem 4 is not violated, because C = Θ(N) [research/05 §6.3].

**Limits of the lemma** [research/05 §6.3].

- Dependencies must be raster-causal. A right-to-left dependency inside a row, such as ordinary carry
  propagation, is not causal. The grid uses carry-save form (low digit goes down, high digit goes down and
  left, cell values stay at most 99), and needs one final type 8 ripple on the last row.
- E = Θ(N) is required.
- `max_ops` binds on HarfBuzz 12.0 to 15.1: about 8W²·|B| charges against max(4,096·len, 65,536), so aborts
  start near W ≈ 24. A stride of at least 256 might escape the budget (spans over 255 are not charged); that
  is CONJECTURED and engine-version specific.

### Multiplication constructions

[research/05 §6.1, §6.2; D30, D32]

| Construction | L | G | Status |
|---|---|---|---|
| Two views, shift-and-add | 2W+2 | 1,261 | Built to W = 50. The "0 failures" claim was masked by aborts. **Safe limit W ≤ 32** under the 12.0 to 15.1 budget [D32] |
| m = 2 multiplier digits per pass | ≈ W+2 | ≈ 40k | CONSTRUCTED |
| Systolic array (Atrubin 1965), one cellular-automaton step per pass | Θ(W) | O(1) | CONSTRUCTED. Tight against Theorem 4 for C = O(1) |
| Soroban grid, 7-pass prototype (superseded, never shipped) | 7 | ≈ 880 + 20W | VERIFIED-EMPIRICALLY on the prototype fonts: exhaustive at W = 2, 3 (1.23 M cases), random at W = 4, 8, 16; HarfBuzz 14.2.1, 15.0 and CoreText. Aborts from W ≈ 24 on HarfBuzz 12.0 to 15.1 (never a wrong digit; fail-closed). Its forward passes need 125 % of HarfBuzz 2.6.4's budget at N = 12 and 174 % at N = 16 [D30; D43] |
| **Shipped grid (D43)** | **5** type 8 passes, the same for every N | 702 glyphs added to the font | VERIFIED-EMPIRICALLY at N = 20: every 3-digit × 2-digit pair and all 400 length pairs in the exhaustive suite, 3,000 random products of 1 to 20 digits each, CoreText 2,402 / 2,402 per style. No nested calls; within every measured budget for N = 2 to 24; peak 42.2 % of the HarfBuzz 14.2.1 budget. Fail-closed: 0 wrong in 15,626 forced aborts per style [D43] |

The shipped grid is the D30 idea rebuilt with type 8 passes instead of forward ones: row 0 reads A at a
fixed view distance, every other row copies A from its right neighbour, carry-save sums run least
significant row first, one pass ripples the top row's carries, and one pass reads each product column
(Chapter 4 §4.6). The lemma above is stated for one forward pass. MUL_CSA uses its mirror image: a type 8
pass's lookahead sees glyphs the same pass has already rewritten (Section 3.3.2), so one right-to-left pass
evaluates the carry-save grid in reverse raster order. The proof carries over with the directions swapped;
it is not stated separately here. Expansion and context are as in the prototype, E = Θ(N) and C = Θ(N). The A and B
operands are capped at N = 20 digits, the same cap as ÷'s A [D43; v2 §2].

**Conjecture 2** [research/05 §6.2]. With linear expansion (E = O(1)), G = O(1), C = O(N) and polynomial R,
multiplication needs ω(1) passes. Reasoning: a product digit is an inner product of Θ(N) digit pairs plus
carries. A pass offers only polynomial-size decision lists over a window, which cannot sum N products (they
cannot compute parity of N terms), and one finite-state sweep over a linear-length layout. Status:
**CONJECTURED**. For C = Θ(N) and linear expansion, the bounds for multiplication are Ω(1) and O(N). With
E = Θ(N) the grid closes the gap at Θ(1). Closing the linear-expansion gap is the main open question
[research/05 §6.2].

---

## 3.9 Conjectures and open problems

**Conjecture 1 (circuit analogy). CONJECTURED (proof sketch)** [research/05 §2.1]. Allow G, R, C and E to
be polynomial in N.

- *Upper bound.* One pass lies in non-uniform NC¹: rule matching over a window is AC⁰ with polynomial
  fan-in; locating the k-th visible glyph and computing insertion offsets is counting, which is in TC⁰ and
  hence NC¹; the sequential state sweep is a prefix product over a finite monoid, which is NC¹. So O(1)
  passes stay in NC¹.
- *Lower bound.* Lay out a Barrington width-5 permutation branching program as an inserted instruction tape
  with one cell per instruction. Each cell fetches its input digit at a cell-specific offset. One type 6
  sweep composes S₅ permutations, with the state (120 values) held in the glyph identity.
- **Conjecture.** O(1)-pass polynomial-resource fonts equal non-uniform NC¹.

Multiplication and division are in TC⁰ and so have O(1)-pass font families in principle [Hesse, Allender and
Barrington 2002, as cited]. The polynomials are astronomically large, and HarfBuzz's `max_len` and the
65,535-glyph cap rule this out in practice. It is a theoretical statement only [research/05 §2.1]. The
circuit analogy also explains why one pass is stronger than one AC⁰ layer: a single type 6 sweep computes
parity, A mod d, or A ÷ d for constant d [research/05 §2.1].

**Division** [research/05 §7]. All CONSTRUCTED. One forward pass divides by a constant d with the remainder as
state. Division by a variable single digit takes about 6 passes. Division by a W-digit number with
binary-greedy restoring division takes about 9·W passes. An O(1)-pass division in a raster SRT grid
(carry-save remainder, selection table over 2 to 3 leading digits) is **CONJECTURED** at about 7 to 8 passes;
the main risk is the selection table and the normalisation of B.

**Expression evaluation** [research/05 §8]. CONSTRUCTED. Intermediate results live in fixed-width K-slot
registers, so later fetches stay at constant offsets. Chained addition and subtraction of M operands takes
L = M + 5. Precedence takes about (F_max − 1)(2W+2) + M + O(1) passes. Parentheses of depth d multiply that
by d.

**Open problems** [research/05 §12].

1. Can addition be done in 2 passes with G = O(1) and S = O(W)? (Section 3.7.)
2. Multiplication with C = Θ(N), G = O(1) and linear expansion: Θ(1), Θ(log N) or Θ(N) passes?
3. Prove the NC¹ characterisation of O(1)-pass polynomial-resource fonts, including the role of skip flags.
4. Measure the context caps and type 8 semantics of CoreText (done to 1,000 glyphs) and DirectWrite (not
   done). Theorem 4 turns any cap C_max into a concrete minimum L for each N.

---

## 3.10 Status table

| Result | Label (as in research/05) |
|---|---|
| Theorem 1: each lookup is a rational function | PROVEN (sketch) |
| Theorem 2: a fixed font computes a rational function; Corollaries 2a to 2c | PROVEN |
| Theorem 3: depth collapse (length-preserving case) | PROVEN |
| Theorem 3, general rational functions | CONSTRUCTED |
| Theorem 4: cut lower bound | PROVEN |
| Tightness of Theorem 4 (conveyor) | VERIFIED-EMPIRICALLY |
| Lemma 5: constant offsets | PROVEN |
| 4-pass adder, correctness for all W within limits | PROVEN from Lemma 5; VERIFIED-EMPIRICALLY to W = 32,000 |
| 3-pass adder | VERIFIED-EMPIRICALLY (W = 12, 200, 1,000) |
| 2-pass adder | CONSTRUCTED |
| Proposition 6: L = 1 impossible | PROVEN |
| Raster-scan lemma | PROVEN |
| Soroban grid multiplier, 7-pass prototype (D30, superseded) | VERIFIED-EMPIRICALLY (exhaustive W ≤ 3; random W ≤ 16) |
| Shipped grid multiplier, 5 type 8 passes, N = 20 (D43) | VERIFIED-EMPIRICALLY (exhaustive 3 × 2 digits and all length pairs; 3,000 random up to 20 × 20 digits; CoreText) |
| Proposition 7: recursion adds no power; no O(log N) by hierarchy | PROVEN (within Theorems 1 and 4) |
| Proof of + and − on a bare line, operands of 1 to 8 digits, relative to the HarfBuzz 15.0 model (Section 3.11); shipped v2.0, v2.1 and v3.2 Regular, and v3.0 and v3.1 Regular at n = 3 and n = 8 | PROVEN under the model M (model validated by testing; shapings that complete) |
| Division capacity: K ≤ 3 at N = 20 under the 64-times growth target (Proposition 8, Section 3.12) | PROVEN from the measured growth formula; the formula is VERIFIED-EMPIRICALLY |
| Conjecture 1 (NC¹) | CONJECTURED |
| Conjecture 2 (multiplication, linear expansion) | CONJECTURED |
| SRT-grid division in about 7 to 8 passes | CONJECTURED |
| Escape from the budget by stride at least 256 | CONJECTURED |

---

## 3.11 The formal proof of + and − (D59)

This section connects the theorems above to the one machine-checked result of the project. Source: D59 and
`research/v3-proof.md`, with the independent review `research/v3-proof-review.md`. The labels PROVEN, MEASURED and
ARGUED are used as in that report.

**What is proven.** Let F be a shipped font and M the model of HarfBuzz 15.0 GSUB defined in research/v3-proof.md §3.
For every bare line `A op B =` with op in `+`, `-` and U+2212, with A and B each of 1 to n ASCII digits (n ≤ 8, leading
zeros allowed), the glyphs that F's `rlig` lookups produce under M read the line followed by exactly
`str(int(A) op int(B))`. The statement is PROVEN under M, for shapings that complete, as read through the build's
display map [research/v3-proof.md §0, §1; D59].

**Which fonts.** The report lists proofs for the shipped v2.0 and v2.1 Regular fonts (n = 3 and n = 8; 3.7 × 10¹⁶ lines at
n = 8) and for test builds with frame W = 3, 4, 5 and 8. The D59 re-runs add the v3.0 Regular font with tiered rods (n = 3
and n = 8), the v3.1 GSUB at n = 3 and n = 8, and the shipped v3.2 Regular font (md5 2061052a…, n = 8, 192 shapes, 97 s)
[research/v3-proof.md §1, §12 to §17; docs/releases/v3.0.md, v3.1.md, v3.2.md]. For the tiered fonts the proof
covers the long tier on small frames. The transfer to W = 160 is ARGUED, not run [D56].

**Method.** Two simpler routes were rejected. Plain enumeration at W = 8 would take about 1.3 million CPU-years at 60 µs
per shaping. One transducer for the whole cascade (the product construction behind Corollary 2c) needs at least 10^W
states, by a Myhill–Nerode fooling-set argument, which gives 10¹⁶⁰ at W = 160 [research/v3-proof.md §2]. What was built
runs every `rlig` lookup once on a buffer whose cells are sets of guarded glyphs, with guards held as ordered decision
diagrams over the digits, taken column by column from the units digit. Reduced ordered diagrams are canonical, so
"the displayed text differs from the correct sum" is unsatisfiable exactly when its diagram is the empty node. The proof
takes 77 to 102 CPU-seconds at W = 8, which covers 7.0 × 10¹⁷ inputs on the test build [research/v3-proof.md §0, §2, §8].

**Trust base.** The result is as strong as these items, in the order of the report's §4:

1. The model M is HarfBuzz. This is MEASURED, not proven. On the v2.0 and v2.1 fonts it agreed glyph for glyph with
   uharfbuzz 15.0 on 19.7 million final buffers and 218,500 per-lookup snapshots, with 0 disagreements. At W = 8 the
   check is exhaustive only for |A| + |B| ≤ 5 and sampled above. A divergence at larger widths would need a behaviour
   that appears only in long buffers. The report names budgets and the 64-glyph input cap and rates this ARGUED.
2. The decision-diagram package (about 300 lines) is correct. ARGUED; it is also exercised by every validation input.
3. The display map says what each glyph draws. It was checked against the font's outlines for every glyph that can end a
   proven line (0 problems; glyf outlines only, not COLR or a browser).
4. The specification is ordinary integer arithmetic, cross-checked against the oracle on every validated input.
5. Every assignment is compared. A partition assertion checks that the guards of each final cell are disjoint and cover
   the path; 0 broken cells in all runs after it was added.

The checker was tested against itself: 7 planted defects (3 in the font, 3 in the engine model, 1 in the specification)
were all refuted with confirmed counterexamples, and the independent review's 7 further mutants were all refuted. The
review's verdict is SOUND WITH CAVEATS, with no soundness hole [D59].

**What is not covered** [research/v3-proof.md §7]:

- Operation and length budgets and aborts. The theorem is about a shaping that completes. Fail-closed behaviour under
  aborts stays a tested property (Chapter 5).
- Other engines: CoreText, DirectWrite, and HarfBuzz versions other than 15.0.
- Multiplication and division. The model loads their lookups and the v3.0 re-run shows the grid and `=?` in the model at
  n = 3, but no theorem about × or ÷ is claimed.
- Text around the expression and the guards of RT1 to RT5; the Strict and LCD builds; chains beyond the small widths of
  the report's §6.

**Relation to the earlier theorems.** Theorem 2 says a fixed font computes a rational function. The proof checks a
particular font against a particular one, on a bounded input set, so it is a statement about the artifact and not a
new theorem about the model. It uses Lemma 5 only in that the layout of a bare line depends on its shape alone (one path
through all 23 `rlig` lookups in v2), which the prover establishes as a fact of the font [research/v3-proof.md §2].
The chapter-level reading: Corollary 2c says verification is possible in principle. D59 shows that it is possible in
practice for + and − at 8 digits, by a route other than the one 2c names.

---

## 3.12 The division capacity bound

The shipped fonts divide by a divisor of up to K = 3 digits. This section shows why K = 3 is the largest value that fits
the growth target, and states the derivation so that it can be checked. Source: research/v3-compact.md §2.1, §2.2;
D58; D62.

**Quantities.** N is the grid width for the dividend (N = 20). K is the number of divisor digits the grid takes. The
growth of a line is its glyph count after shaping divided by the number of typed characters. CoreText skips every
later lookup once a stage exceeds 128 times the input length, and the design target is 64 times, which leaves half the
cap [D29; research/v3-compact.md §0]. The worst growth is that of the shortest line, `1/10=` (5 characters), and it is
reached by any one-digit dividend over a two-digit divisor [D62, RT8 K8].

**Growth formula.** For the untrimmed grid, the line `1/10=` (|A| = 1) shapes to 3N + 46K + 146 glyphs. The terms, as listed in
v3-compact §2.1: A padded to N, the operator, (|A| + 8) phase blocks of 5K + 15 glyphs, N − |A| null slots, B padded to
K, `=`, N quotient rods and 10 decimal rods. Two trims remove (N − |A|) glyphs (A is not padded) and (|A| + 8) glyphs
(no dividend glyph in any phase), a total of N + 8 that does not depend on |A|. The trimmed count is therefore
2N + 46K + 138.

**Check against measurement.** At N = 20 and 5 characters:

| K | untrimmed glyphs | growth | measured | trimmed glyphs | growth | measured |
|---|---|---|---|---|---|---|
| 2 | 298 | 59.6 | 59.6 | 270 | 54.0 | 54.0 |
| 3 | 344 | 68.8 | 68.8 | 316 | 63.2 | 63.2 |
| 4 | 390 | 78.0 | 78.0 | 362 | 72.4 | 72.4 |

The measured figures are from the built fonts [research/v3-compact.md §2.2]. The formula reproduces all six.

**Proposition 8 (capacity of the division grid).** At N = 20, and for the layout of this thesis, a grid division with
K = 3 fits a growth target of 64 times (at most 320 glyphs for a 5-character line) only with the trims, and K = 4 does
not fit with any trim built or planned. *Status:* PROVEN from the formula above. The formula itself is
VERIFIED-EMPIRICALLY (six measured points).

*Derivation.* The target requires 2N + 46K + 138 ≤ 320. With N = 20 this is 46K ≤ 142, so K ≤ 3.09, and K ≤ 3 since K is
an integer. Without the trims the condition is 46K ≤ 114, so K ≤ 2.48 and K ≤ 2. At K = 3 the trimmed line has 316
glyphs, 63.2 times. At K = 4 the built trims give 362 glyphs (72.4 times). The one further trim that was only costed on
paper sizes the null slots and quotient rods to |A| and removes 38 more glyphs, which gives 324 glyphs, 64.8 times, still
above 320. Its constant read distances (QREAD, RREAD, FREAD) make it need per-length rules, about 20 times the read
rules [research/v3-compact.md §2.1; D62]. ∎

*Second constraint, independent of growth.* The sanitizer drops the whole GSUB at 16,384 subtables summed over the
LookupList [research/01 §7.4]. The build checks how many whole copies of the lookup list would fit (the "walks"); the
shipped fonts keep 8, which needs at most 2,048 subtables. At K = 4 with trims and compaction the font has 2,082
subtables and loses the eighth walk (7). Without compaction K = 3 has 2,157 and also loses it. Only the trims together
with the compaction keep K = 3 inside 8 walks (1,990 subtables, 12.15% of the cap) [research/v3-compact.md §2.2; D62].
This constraint is chosen margin, not a failure threshold: the font would still load at 7 walks. The binding hard limit
is the sanitizer cap; the 64-times target and the 8-walk margin are design choices [INFERRED from D62; the sources
call both "target" and "keeps 8 walks"].

*Limits of the statement.* It holds for N = 20, which the multiplier shares (D43). A smaller N would change the
constant and, by the formula, give back 2 glyphs per digit of N; no such font was built. The proposition is about the
shaped glyph count at CoreText's per-stage maximum on the shortest line, as the sources measure it. It does not say
that K = 4 cannot be built under the 128-times cap (362 glyphs is 72.4 times, below 128). It says that K = 4 misses the
target the project set and the 8-walk margin.

---

## Author notes for Chapter 3

**Conflicts between sources and how they were resolved.**

- *Abort semantics by version.* research/05 §1.2 states the abort semantics with no version. research/01 §0
  finding H says they apply from HarfBuzz 12.0 and that earlier versions skip the failing nested call and
  continue. This chapter follows research/01 (a later, source-checked statement).
- *50×50 multiplier.* research/05 §0 item 4 and §6.1 still read "VERIFIED ... 0 failures" for 50×50 digits.
  D32 withdrew that claim (the runs aborted and were masked). This chapter follows D32.
- *Recommended W.* research/05 §11 recommends W ≈ 200 for addition. D29 shows Safari caps addition near
  169. An earlier v2 plan targeted W ≈ 100; the shipped v2 fonts use W = 169 (D36). This chapter follows
  D29 and D36.
- *Pass-count wording.* research/04 §0 item 5 and §2.4 say "the pass count must grow with N". RT3-5 and
  research/05 (Theorem 4) replace that with the trade-off bound. This chapter follows research/05.
- *Limits table in research/05 §9.1.* It lists the 15.2+ values as "HarfBuzz limits", while §1.2 sets the
  design target at 12.0 to 15.1. This chapter uses the version table in Section 3.5.

**Items that need a fuller write-up before submission.** Theorem 1's treatment of nested type 2 lookups;
the three steps flagged in the thesis note after Theorem 4; the formal-verification route (Corollary 2c).

**Added for v3.2.** Sections 3.11 and 3.12 are new. Section 3.11 follows research/v3-proof.md and D59; the sentence that
the layout of a bare line is one path is the report's, and the link to Lemma 5 is the thesis's reading (INFERRED). In
Section 3.12 the formula 2N + 46K + 138 is derived here by subtracting the trims' N + 8 from the report's untrimmed formula;
the report states the two trims separately and the table of §2.2 confirms the sums. The statement that the 8-walk margin
is a design choice is an inference.
References in research/05 are marked "from memory" and need a spot check.

*Red-team review (v3.2, 2026-12-24).* Added an orientation paragraph. In Section 3.12 the growth formula is now stated for
`1/10=` (|A| = 1), as research/v3-compact.md §2.1 states it; the six table values and the derivation were re-computed and are
correct. Section 3.11's figures (19.7 million buffers = 15.9 million + 3.76 million; 218,500 snapshots = 161,000 + 57,500) match D59.
