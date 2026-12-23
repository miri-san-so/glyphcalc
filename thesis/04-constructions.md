# Chapter 4. Constructions

Source convention, as in the other chapters: `[research/NN §x]` is a research file, `[Dn]` a DECISION-LOG
entry, `[RTn-m]` a red-team objection. In this chapter `[v1 §x]` and `[v2 §x]` are `docs/versions/v1.md` and
`docs/versions/v2.md`, and `[code: f]` is the function `f` in `glyphcalc/src/gsub_program.py`, the generator
that writes the font's whole GSUB program. Where the documents and the generator disagree, the generator is
taken as the ground truth and the disagreement is listed in the author notes at the end.

`[measured, §4.A]` marks a glyph stream or an output that was produced for this chapter, by the method in
Appendix 4.A: the shipped `GlyphCalc-Regular.ttf` (and `GlyphCalc-Strict.ttf`) at commit 80d0e45, shaped with
uharfbuzz 0.57.0, which bundles HarfBuzz 15.0.0. A fresh run of the generator on that commit gives a
feature file byte-identical to `glyphcalc/build/GlyphCalc-Regular.fea`, so the shipped font and the source
agree. The generator (`glyphcalc/src`) is unchanged between 80d0e45 and the later documentation and coverage
commits up to baaa2ad (D44).

Status labels are those of Chapter 3:

- **PROVEN**: a proof or a complete proof sketch is given, under the model of Chapter 3.
- **VERIFIED-EMPIRICALLY**: built, shaped with an engine, and checked against big-integer arithmetic.
- **CONSTRUCTED**: an explicit construction on paper, not built.
- **CONJECTURED**: believed, with an argument, but no proof.

It also uses the sixth label, **ARGUED**, defined at the head of Chapter 3: a claim that depends on documented
or measured engine behaviour, not on the abstract model alone, supported by argument and tests but not by a
proof. Here it is used for the layout-safety, column-locality and fail-closed claims, whose arguments run over
the engine semantics of Chapter 3 §3.5 (SOURCED from HarfBuzz code and VERIFIED by trace).

All counts in this chapter (glyphs, rules, bytes, test totals) are for the build at 80d0e45. The v2 syntax
extensions (Section 4.11) will change them `[[v2: recount after the syntax extensions land]]`.

---

## 4.1 What has to be constructed

Chapter 3 settles what a fixed font cannot do (Theorem 2: no unbounded adder) and what it costs to do the
rest (Theorem 4: passes versus reach). This chapter describes the constructions that the shipped font uses to
add, subtract, multiply and divide decimal numbers typed in ordinary text, and argues that each is correct
and abort-safe.

The input is a line such as `129+871=`. Two dependencies make it hard [D1, D2]:

1. **Carry** runs right to left. One Type 8 (reverse chaining) pass handles it at any length, because a
   Type 8 lookahead sees the already rewritten right neighbour [Chapter 2 §2.2; research/01 §2].
2. **Alignment.** Digit k of A and digit k of B are |B|+1 glyphs apart, a distance that depends on the
   input. A GSUB rule has a fixed shape, so no single rule pairs a_k with b_k for every |B| [research/08 §1].

Every construction below turns the variable distance into a constant one. Three tools do it, and the shipped
font uses all three:

| Tool | Idea | Used by | Source |
|---|---|---|---|
| Padding | left-pad an operand to exactly N digits with zero-width zeros, using the position tag that TAG wrote | × (A only) and ÷ (A) | D19; research/06 §0 |
| Rods | insert a fixed number of result glyphs after `=`, so that rod k is a fixed distance from the `=` | + and − (W+1 rods), × (2N+1 rods) | D31; research/08 §1; research/05 §4 |
| Views | give the glyphs that sit in the way a GDEF class that a lookup flag hides, so that they do not count | + and − (B hidden), × (row heads and some cells hidden) | D28, D36, D43; research/05 §4.1 |

Chapter 1 §1.1 introduces the idea and §1.5 states the contribution claims; this chapter gives the mechanisms
behind C2 (constant-pass arithmetic for typed operands of unknown length) as they exist in the shipped font.
Chapter 8 §8.1 summarises the results. Lemma 5 of Chapter 3 is the rod-plus-view statement for addition. The rest of this chapter instantiates it
for the shipped engine, adds the multiplication grid (a two-dimensional use of the same idea) and the
remainder transducer for division, and describes the parts that do not compute but are needed for a font that
works in browsers: the guards, the display back end and the fail-closed reveal.

---

## 4.2 Notation and glyph families

A buffer is written left to right as a list of glyph names. `g×n` means n copies of g. Digits of an operand
are numbered from the right: a_1 is the units digit in the adder sections (as in Lemma 5), a_0 in the
multiplication and division sections (as in research/v2-multiply.md). p = |A|, q = |B|.

The shipped font has two widths [code: `generate_fea`; constants `DEFAULT_ADDSUB_DIGITS`, `DEFAULT_MAX_DIGITS`]:

- **W = 169**, the maximum operand length for + and −;
- **N = 20**, the maximum length of A for × and ÷ and of B for ×.

Main glyph families (names as in `glyph_inventory.py`; "looks like" is what the glyph draws):

| Family | Meaning | Looks like | Written by |
|---|---|---|---|
| `aP{v}` | A digit of + or −, no position | the digit | TAG |
| `aT{v}_{p}`, `aO{v}` | A digit of × or ÷ at position p from the right; `aO` = position N+1 (overflow) | the digit | TAG |
| `bT{v}`, `dT{v}` | B digit of +, −, × (no position); divisor digit of ÷ | the digit | TAG |
| `opT_*`, `eqAT`, `eqDT` | tagged operator; tagged `=` (+, −, × share `eqAT`) | `+`, `=` etc. | TAG |
| `aV{v}`, `aF{v}_{p}` | confirmed A digit; first A digit of × or ÷, still carrying p for PAD | the digit | CONFIRM |
| `baV{v}`, `bsV{v}` | confirmed B digit of + / of − (**GDEF ligature**) | the digit | CONFIRM |
| `bx{L,M,T,U}{v}` | confirmed B digit of ×: head of a grid row of kind L, M, T or U (**GDEF ligature**) | the digit | CONFIRM |
| `opV_*`, `eqA`, `eqS`, `eqX`, `eqD{d}` | confirmed operator; confirmed `=` per operator (`eqD` carries the divisor) | `+`, `=` etc. | CONFIRM |
| `spG`, `spD` | a space with a guard digit to its right / a digit to its left (D40) | a space | TAG / CONFIRM |
| `pad` | zero-width zero padding A of × and ÷ | nothing, zero advance | PAD |
| `stopA`, `slotA` (`stopS`, `slotS`) | top rod and rods of + (of −) | nothing, zero advance | PAD |
| `bA{v}`, `bAx` (`bS…`) | rod after FETCH_B: B digit read, or B exhausted | nothing | FETCH_B |
| `s{t}`, `sx{b}`, `sxx`; `sd…`, `dx{b}`, `dxx` | column sum (+) or difference (−); A exhausted; both exhausted | nothing | FETCH_A |
| `ovfA`, `ovfS`, `ovfX`, `dead` | overflow at the top rod; a rod of an overflowed expression | nothing | FETCH_*, MUL_READ; ZEROS |
| `xb…`, `xf…`, `xs…`, `xc…` | multiplication grid cells: blank, filled (a, b), carry-save pair, carried digit | nothing, zero advance | PAD; MUL_* |
| `topX`, `rodX`, `xr{v}` | × top rod, product rods, product digit read | nothing | PAD; MUL_READ |
| `slotD`, `da{v}`, `q{d}_{r}_{v}` | ÷ result slot; copied A digit; quotient digit v with running remainder r | nothing | PAD; COPY_A; LOCAL |
| `ra{v}_{c}`, `rs…`, `rn…` | result digit with carry / borrow out; `rs` positive, `rn` negative result | nothing | RIPPLE |
| `bq` | blank rod (leading zero or empty column) (**GDEF ligature**) | nothing, zero advance | RIPPLE, ZEROS |
| `h{v}`, `hMinus`, `hRem`, `hErr` | final hidden result glyph | nothing | ZEROS, REMAINDER, PAD |
| `eqDone`; `hs…`; `res…` | `=` of a sealed expression; sealed hidden glyph; visible result glyph | `=`; nothing; the underlined result | SEAL; SEAL; SEAL and REVEAL |

Two facts about this table matter for safety (Section 4.10). Every tag and confirmed glyph left of the result
draws exactly the character it replaces, with the same advance. Every inserted glyph (the padding and grid
cells left of `=`, everything after `=`) is empty and zero-width until it becomes a `res…` glyph [code: `glyph_inventory.add_hidden_state`, `add_grid_cell`; v1 §4,
invariant "every internal glyph is zero-width and blank"].

GDEF classes in the shipped font [measured, §4.A]: 2,046 base glyphs, 61 ligatures (`baV`, `bsV`, `bq`,
`bx*`) and 131 marks (the combining-mark glyph, the 30 blank cells `xbMb`, `xbMt`, `xbT`, and the 100
carry-save body cells `xsR`), plus `.notdef`: 2,239 glyphs.

---

## 4.3 The pipeline

The font has 20 top-level lookups, each wrapped in a Type 7 Extension lookup [D8]. Nineteen are registered
under `rlig` only [D25]; BEADS, which only changes how finished digits are drawn, is registered under `ss01`
only [D39]. All run in one stage in LookupList order (hypothesis H7 of Chapter 3), so every lookup is one pass
over the whole line, and every pass runs over every expression on the line. A pass that has nothing to do for
an operator costs that operator only coverage misses [research/06 §2.2].

The table gives, for each lookup, the values measured in the shipped font [measured, §4.A, script `reach.py`]
and the rule counts from `build/GlyphCalc-Regular.stats.json`. "Reach" is the longest backtrack (B) or
lookahead (F) of any rule, in glyphs of the lookup's view.

| # | Lookup | Type | Flag | Rules | Subtables | Reach | Operators | Job |
|---|---|---|---|---|---|---|---|---|
| 0 | GLUE | 6 | – | 1 | 1 | B 1 | all | identity match on every adjacent pair of covered glyphs (D26) |
| 1 | TAG | 8 | – | 36 | 36 | B 3, F 2 | all | right guard; tag `=`, B, operator, A |
| 2 | CONFIRM | 6 | – | 34 | 34 | B 1, F 1 | all | left boundary; revert malformed chains; confirm; × row kinds |
| 3 | PAD | 2 | – | 253 | 1 | – | all | insert padding, rods, grid rows, slots |
| 4 | COPY_A | 6 | – | 10 | 10 | B 23 = N+3 | ÷ | slot reads its A digit |
| 5 | FETCH_B | 8 | – | 26 | 26 | B 171 = W+2 | +, − | rod k reads b_k |
| 6 | FETCH_A | 8 | IgnoreLigatures | 26 | 26 | B 172 = W+3 | +, − | rod k reads a_k (B hidden); column sum or difference |
| 7 | MUL_FILL_A0 | 8 | IgnoreLigatures IgnoreMarks | 10 | 10 | B 22 = N+2 | × | row 0 reads A |
| 8 | MUL_FILL_A | 8 | – | 10 | 10 | F 22 = N+2 | × | other rows copy A from the row to the right |
| 9 | MUL_CSA | 8 | – | 101 | 101 | F 22 = N+2 | × | carry-save accumulation |
| 10 | MUL_CARRY | 8 | – | 21 | 21 | F 1 | × | carry ripple along the top row |
| 11 | MUL_READ | 8 | IgnoreLigatures IgnoreMarks | 13 | 13 | B 42 = 2N+2 | × | product rod c reads column c |
| 12 | LOCAL | 6 | – | 57 | 1 | B 1 | −, ÷ | sign of a difference; remainder transducer |
| 13 | RIPPLE | 8 | – | 13 | 13 | F 1 | +, − | carry and borrow; blank empty rods |
| 14 | REMAINDER | 6 + 2 | – | 2 | 2 | F 1 | ÷ | append `r` and the remainder |
| 15 | ZEROS | 6 | – | 12 | 12 | B 1, F 1 | all | leading zeros; minus sign; overflow to `dead`; normalise to `h…` |
| 16 | SEAL | 6 | IgnoreLigatures | 3 | 3 | B 1, F 1 | all | last forward pass: seal each result from its `=`; last glyph visible |
| 17 | REVEAL | 8 | – | 1 | 1 | F 1 | all | uncover sealed glyphs right to left |
| 18 | BEADS | 1 | – (`ss01`) | 1 | 1 | – | all | draw result digits as soroban rods (display only) |
| 19 | CLOSURE | 3 | – | 1 | 1 | – | – | no-op in shaping; keeps subsetters from dropping glyphs |

Totals: 97 lookups (20 top-level, the rest nested Type 1 and Type 2 bodies), 400 subtables, 1,442 rules,
GSUB 127,548 bytes [build stats; v2 §5]. Nesting depth is 1: the forward chain passes (GLUE, CONFIRM,
COPY_A, LOCAL, REMAINDER, ZEROS, SEAL) call nested Type 1 or Type 2 lookups, and those call nothing. Type 8
lookups cannot call nested lookups at all [Chapter 2 §2.2].

Which lookups act on which operator:

| Operator | Lookups that rewrite its glyphs, in order | Count |
|---|---|---|
| `+` | GLUE, TAG, CONFIRM, PAD, FETCH_B, FETCH_A, RIPPLE, ZEROS, SEAL, REVEAL | 10 |
| `−` | the same plus LOCAL (sign) | 11 |
| `×` | GLUE, TAG, CONFIRM, PAD, MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_CARRY, MUL_READ, ZEROS, SEAL, REVEAL | 12 |
| `÷` | GLUE, TAG, CONFIRM, PAD, COPY_A, LOCAL, REMAINDER, ZEROS, SEAL, REVEAL | 10 |
| `÷0` | GLUE, TAG, CONFIRM, PAD, SEAL | 5 |

GLUE rewrites nothing visible: it replaces each glyph by itself through a nested call, which only marks the
pair unsafe-to-break [D26]. The counts include it because it is a pass that matches.

**Why this order.** Three constraints fix it.

1. TAG must run before CONFIRM because the right guard has to see the expression to the right of an `=` in
   its tagged form, and that needs a right-to-left pass; the left boundary needs a left-to-right pass.
2. PAD inserts after validation, so only valid expressions grow. This keeps malformed text untouched and the
   CoreText growth bounded [D29].
3. SEAL is the **last forward pass** and REVEAL is the only later pass that can make a digit visible. This is
   the fail-closed rule (Section 4.10). Every computing pass sits before SEAL. The five MUL_* lookups are
   Type 8 and could sit anywhere between PAD and SEAL; they come after FETCH_A [research/v2-multiply §2].

**Lineage.** v1 had 13 top-level lookups and padded both operands of + and − to N = 20 [v1 §3]. v2 replaced
COPY_B by FETCH_B and FETCH_A (D36), added BEADS (D39) and the five MUL_* lookups (D43), and removed the v1
one-digit multiplier with its 10 nested MB_* lookups, so the total went down from 117 (v1) and 102 (before
D43) to 97 [v2 §3.3, §5].

---

## 4.4 The front end: GLUE, TAG, CONFIRM, PAD

### 4.4.1 GLUE

`sub @GLUE_ALL @GLUE_ALL' lookup GLUE_IDENTITY` [code: `emit_glue`]. Every successful context match marks its
span unsafe-to-break in HarfBuzz, so Chrome's reusing shaper reshapes the whole expression on every edit
instead of reusing a stale tail [D26; Chapter 6 §6.8]. Spaces are covered on purpose: the guards read across
them. The cost is one nested call per covered glyph, which counts against the HarfBuzz 2.x budget of
64 per character (Section 4.10.5).

### 4.4.2 TAG (Type 8, right to left)

TAG reads the line from the end. Its lookahead sees glyphs this pass has already rewritten, so each tag can
depend on the tag of its right neighbour [Chapter 2 §2.2]. The first matching rule wins at each glyph. The
rules, in order [code: `emit_tag`]:

1. **Right guard** (Section 4.9.2). `=` stays raw when it is followed by a digit (raw, full-width, or any
   tagged digit form), by another `=`, or by a sign or point and a digit (D42). A space before a guard digit
   becomes `spG`, and a space before `spG` too, so the mark travels left through a space run of any length;
   `=` before `spG` stays raw (D40).
2. **`=`.** After a raw digit it becomes `eqDT` if the pattern is `digit ÷ digit =` (one divisor digit), and
   `eqAT` otherwise.
3. **Right operand.** The digit before `eqDT`, if a `÷` precedes it, becomes `dT`. Digits before `eqAT` or
   before `bT` become `bT`: B of +, − and × carries **no position** [D36, D43].
4. **Operator.** A raw operator between a raw digit and `bT` becomes `opT_*` (+, −, ×); before `dT`, `opT_÷`.
5. **Left operand.** Digits before `opT_+`, `opT_−` or `aP` become `aP`: A of + and − carries no position
   [D36]. Digits before `opT_×` or `opT_÷` become `aT…_1`, then `aT…_{p+1}` before `aT…_p`, and the digit
   before `aT…_N` becomes `aO` (overflow) [D19].

Position tags cost glyphs (10 per position), so v2 removed them where a construction does not need them: the
+ and − width W costs no glyphs at all [D36]. Only A of × and ÷ keeps them, because PAD needs p to insert
N − p padding zeros.

### 4.4.3 CONFIRM (Type 6, left to right)

CONFIRM's backtrack reads the output buffer, so a reverted glyph is seen by the next rule as raw, and one
revert cascades through the whole expression in a single pass [research/06 §2.3]. The rules, in order
[code: `emit_confirm`]:

1. `aO` reverts to its raw digit (A too long for × or ÷).
2. An A tag after a **bad predecessor** reverts (Section 4.9.1 lists the class).
3. Space states: a space after any digit (or after `spD`) becomes `spD`; `spG` goes back to `space`. An A tag
   after `spD` reverts. Together these make the left boundary look through space runs of any length (D40).
4. An A tag after a confirmed A digit becomes `aV`. Otherwise, in loose mode, it is the first digit and
   becomes `aF…_p` (× and ÷) or `aV` (+ and −). In strict mode the first digit is accepted only after a space
   or a raw `=`; any other first digit reverts (Section 4.9.1).
5. An operator tag after a raw digit reverts (the revert cascades); otherwise it becomes `opV_*`.
6. B digits: after `opV_+` or `baV` → `baV`; after `opV_−` or `bsV` → `bsV`; after `opV_×`, a row head
   `bx{T,U}`; after a row head, `bx{L,M}` (L when `eqAT` follows). Any other B tag reverts. `dT` after a
   confirmed × or ÷ operator → `dV`, else reverts.
7. `=`: after `baV` → `eqA`, after `bsV` → `eqS`, after a row head → `eqX`, after `dV{d}` → `eqD{d}`;
   otherwise back to raw `=`.

The row kinds of × are: **U** for the single row (q = 1); for q ≥ 2, **T** next to the operator (b_{q−1}),
**L** next to `=` (b_0) and **M** in between [D43].

After CONFIRM, every glyph of a valid expression is confirmed, and every glyph of an invalid one is raw again.
The confirmed B digits of + and − and the × row heads are in the GDEF ligature class, which is what the
later views rely on.

### 4.4.4 PAD (Type 2)

One Type 2 lookup with 253 rules performs every insertion [code: `emit_pad`]:

| Glyph | Becomes | Rules |
|---|---|---|
| `aF{v}_{p}` (× and ÷) | `pad×(N−p) aV{v}` | 10N = 200 |
| `eqA` | `eqA stopA slotA×W` (W+1 = 170 glyphs inserted) | 1 |
| `eqS` | `eqS stopS slotS×W` | 1 |
| `bx{kind}{b}` | the head followed by its row of N+1 cells, b baked into every cell (Section 4.6.1) | 40 |
| `eqX` | `eqX topX rodX×2N` | 1 |
| `eqD{d}`, d ≠ 0 | `eqD{d} slotD×N` | 9 |
| `eqD0` | `eqD0 hErr` | 1 |

Insertions happen only here and in REMAINDER (two glyphs per ÷ expression with a non-zero remainder), both before SEAL. This matters
for the CoreText growth cap (Section 4.10.2, item 4).

---

## 4.5 Addition and subtraction: rods at constant distance (D36)

### 4.5.1 Layout

After PAD a valid + or − expression is

```
a_p … a_1   op   b_q … b_1   =   r_{W+1}   r_W … r_1
                                 (stop)    (slots)          W = 169; r_{W+1} is the top rod
```

The B digits are GDEF ligatures (`baV`, `bsV`). No operand is padded.

**Lemma 4.1 (rod distances). PROVEN.** For 1 ≤ k ≤ W+1:

1. in the full view, the glyph W+2 positions before r_k is b_k when k ≤ q;
2. in the view that hides ligatures, the glyph W+3 positions before r_k is a_k when k ≤ p.

*Proof.* This is Lemma 5 of Chapter 3 with K = W+1 result slots. Directly: between `=` and r_k lie the top rod
and r_W … r_{k+1}, that is W+1−k glyphs, and b_k is k glyphs before `=`; so the distance is
(W+2−k) + k = W+2. With B hidden, the glyphs strictly between a_k and r_k are a_{k−1} … a_1, op, `=`, the top
rod and r_W … r_{k+1}: (k−1) + 1 + 1 + 1 + (W−k) = W+2 glyphs, so a_k is at distance W+3. ∎

Neither distance depends on p, q or k, so one rule per digit value reads every column of every expression
[research/08 §1]. Without hiding B the A distance would be q + W + 3.

### 4.5.2 FETCH_B (Type 8, no flag)

Rules for + in order (− is the same with its own glyphs) [code: `emit_fetch_b`]:

```
rsub slotA' bAx                                   by bAx;     # right neighbour exhausted
rsub baV{v} @WILD_FETCH_B_ADD×(W+1) slotA'        by bA{v};   # v = 0..9
rsub slotA'                                       by bAx;     # nothing found
rsub @BAV  @WILD_FETCH_B_ADD×(W+1) stopA'         by ovfA;    # B longer than W
```

`@WILD_FETCH_B_ADD` contains only glyphs that can lie between a rod and its B digit inside a valid +
expression: `baV…`, `slotA`, `stopA`, the FETCH_B outputs, `ovfA` and `eqA` [code: `emit_classes`]. The
operator is not in it.

**Claim 4.2. PROVEN (sketch).** After FETCH_B, rod k (1 ≤ k ≤ W) holds `bA{b_k}` if k ≤ q and `bAx` if
k > q; the top rod holds `ovfA` exactly when q ≥ W+1.

*Proof sketch.* Type 8 processes r_1 first, then leftwards. The backtrack of a Type 8 rule reads glyphs not yet
processed, which are the original `slotA` and `stopA`. Induction on k. For k ≤ q, the right neighbour is not
exhausted (or is the glyph after the expression, which is never `bAx`, because rods only follow their own
`=`), and by Lemma 4.1 the window of rule 2 ends on b_k with only B digits, `eqA`, `stopA` and `slotA` in
between, all in the class. For k = q+1, the window contains the operator, so rule 2 fails and rule 3 writes
`bAx`. For k > q+1 rule 1 fires. For the top rod, the operator is q+2 glyphs back; it lies inside the
wildcard span when q ≤ W−1 and at the read position when q = W, and is not a `baV` glyph in either case; only
when q ≥ W+1 is b_{W+1} at distance W+2. ∎

Exhaustion is passed along by the right neighbour, so after the first failed read no rod reads again. No read
leaves its own expression: the only reads that reach the operator fail on it [code: `emit_fetch_b` docstring;
D36].

### 4.5.3 FETCH_A (Type 8, IgnoreLigatures)

FETCH_A sees the line with the B digits hidden. Rules for + in order [code: `emit_fetch_a`]:

```
rsub @FB_ADD' @AX_ADD                                   by [sx0 … sx9 sxx];      # A exhausted to the right
rsub aV{a} @WILD_FETCH_A_ADD×(W+2) @FB_ADD'            by [s{a+b} for b in 0..9, then s{a+0} for bAx];
rsub @FB_ADD'                                           by [sx0 … sx9 sxx];      # A exhausted here
rsub @AV @WILD_FETCH_A_ADD×(W+2) stopA' @S_READ         by ovfA;                 # A longer than W
```

The output of rule 2 keeps the B digit that FETCH_B wrote and adds the A digit: `s{t}` with t ≤ 18. For −
the output is the signed difference `sd{a−b}`, −9 ≤ a−b ≤ 9. A rod above A keeps the B digit as `sx{b}` (or
`dx{b}`); a rod above both operands becomes `sxx` (`dxx`), which RIPPLE blanks without a nested call (D38).

**Claim 4.3. PROVEN (sketch).** After FETCH_A, rod k holds the column state (a_k, b_k) for k ≤ max(p, q),
with 0 for an exhausted operand, `sxx` for max(p, q) < k ≤ W, and the top rod holds `ovfA` exactly when
p ≥ W+1 or q ≥ W+1.

*Proof sketch.* As for Claim 4.2, using part 2 of Lemma 4.1. The wildcard class contains the A digits,
`pad`, the confirmed operator, `eqA`, `stopA`, `ovfA` and the FETCH_B outputs. For k = p+1 the read position
is the glyph just left of A in the view. That glyph is never a confirmed A digit (TAG runs are maximal) and
never a hidden B digit seen through (B digits are always followed by their own `=`), so the read fails and
exhaustion starts there [research/05 §4.1; code docstring]. The top-rod rule additionally requires that rod
W read a real A digit (`@S_READ`), which happens only if p ≥ W. ∎

CoreText honours `IgnoreLigatures` on Type 8: the theory adder gave identical glyph streams in CoreText and
HarfBuzz [D36].

### 4.5.4 Subtraction: sign, then magnitude (LOCAL, RIPPLE)

Subtraction uses sign-magnitude, decided before borrowing [research/06 §3.2]:

- **LOCAL** (forward, most significant column first) gives each difference a sign. A column whose left
  neighbour is the top rod, an empty column (`dxx`) or an undecided zero column takes the sign of its own
  value: positive, negative, or still undecided for 0. A column whose left neighbour already has a sign
  copies it [code: `emit_local`]. So every column carries the sign of the **most significant non-zero
  difference**, which is the sign of A − B.
- **RIPPLE** (Type 8) then forms the magnitude. For a positive result each column computes v − borrow_in,
  for a negative result −v − borrow_in, and writes the digit with its borrow out (`rs{d}_{c}` or `rn{d}_{c}`).
  Undecided columns become `rs0_0` [code: `emit_ripple`].

**Claim 4.4. PROVEN (sketch).** The digits written by RIPPLE for − are those of |A − B|, and the sign glyph
family (`rs` or `rn`) is the sign of A − B.

*Proof sketch.* With s the sign of the leading non-zero column difference, Σ_k s·v_k·10^{k−1} = |A − B| ≥ 0,
and every partial sum from the right is then a valid borrow chain. The deciding column has s·v ≥ 1, so it
absorbs any incoming borrow and passes none on. The undecided columns to its left therefore never receive a
borrow, which is why the rule `sgu → rs0_0` needs no lookahead. ∎

### 4.5.5 RIPPLE for +

`rsub @S_ALL' @RA_CARRY1 by [ra{(t+1)%10}_{(t+1)/10}]` and the same without carry [code: `emit_ripple`]. A
column sum is at most 18, so with carry at most 19 and the carry out is 0 or 1. The empty columns (`sxx`) and
the top rod become `bq` directly, unless a carry arrives, in which case the first of them becomes `ra1_0`
[D38]. Correctness is the textbook ripple-carry adder, evaluated by one right-to-left pass whose lookahead
sees the processed right neighbour [Chapter 2 §2.2].

### 4.5.6 Overflow becomes `dead`

ZEROS turns `ovfA` (`ovfS`, `ovfX`) into `dead`, then every rod state to its right into `dead`
[code: `emit_zeros`]. `dead` is not sealable, so SEAL writes no END for the expression and nothing is shown
(Section 4.8). A 170-digit operand therefore leaves the typed text as it is [D36; v2 §3.5]. Measured: 170 ones
plus `1=` shapes to `aV1×170 opV_plus baV1 eqDone dead×170` (343 glyphs, no `res` glyph), and 169 nines plus
`1=` to `aV9×169 opV_plus baV1 eqDone res1 res0×169` [measured, §4.A].

### 4.5.7 Worked example: `129+871=`

[measured, §4.A; the lookups not listed leave the stream unchanged]

| After | Glyphs | Stream |
|---|---|---|
| input | 8 | `one two nine plus eight seven one equal` |
| TAG | 8 | `aP1 aP2 aP9 opT_plus bT8 bT7 bT1 eqAT` |
| CONFIRM | 8 | `aV1 aV2 aV9 opV_plus baV8 baV7 baV1 eqA` |
| PAD | 178 | `… baV1 eqA stopA slotA×169` |
| FETCH_B | 178 | `… eqA stopA bAx×166 bA8 bA7 bA1` |
| FETCH_A | 178 | `… eqA stopA sxx×166 s9 s9 s10` |
| RIPPLE | 178 | `… eqA bq×166 ra1_0 ra0_1 ra0_1 ra0_1` |
| ZEROS | 178 | `… eqA bq×166 h1 h0 h0 h0` |
| SEAL | 178 | `… eqDone bq×166 hs1 hs0 hs0 res0` |
| REVEAL | 178 | `… eqDone bq×166 res1 res0 res0 res0` |

Reading it: FETCH_A forms the column sums 9+1 = 10, 2+7 = 9, 1+8 = 9. RIPPLE carries 1 out of the units,
which turns each 9 into 0 with carry 1, and the first empty column receives the last carry (`ra1_0`). The
inserted 170 glyphs are 166 blanks and four digits. 178 = 8 + 170. The streams of `12+30=` and `3-5=` in
v2 §3.4 were re-derived the same way on the current build and are unchanged.

### 4.5.8 Worked example with borrow: `1000-1=`

[measured, §4.A]

| After | Stream (after `eqS`) |
|---|---|
| FETCH_B | `stopS bSx×168 bS1` |
| FETCH_A | `stopS dxx×165 sdp1 sd0 sd0 sdn1` |
| LOCAL | `stopS dxx×165 sgp1P sg0P sg0P sgn1P` |
| RIPPLE | `bq×166 rs0_0 rs9_1 rs9_1 rs9_1` |
| ZEROS | `bq×167 h9 h9 h9` |
| REVEAL | `bq×167 res9 res9 res9` (and `eqS` became `eqDone`) |

The column differences are +1, 0, 0, −1. LOCAL gives all of them the sign P of the leading +1. RIPPLE
borrows through the zeros, and the leading column absorbs the borrow (1 − 1 = 0, no borrow out); ZEROS blanks
that leading 0. For a negative result, as in `3-5=`, ZEROS puts the hidden minus on the blank rod just left of
the first digit; that rod always exists because the top rod never holds a digit for − [v2 §3.4; D38].

### 4.5.9 Resources and the reason for W = 169

| Measure | Value | Source |
|---|---|---|
| Glyphs that depend on W | none: W only sets the number of wildcards and inserted rods | D36 |
| Inserted glyphs per expression | W+1 = 170 | Section 4.4.4 |
| Longest read | W+3 = 172 glyphs (FETCH_A, in the B-free view) | measured, §4.A |
| CoreText growth of `1+1=` | 174 / 4 = 43.5× (target 64×, cap 128×) | v2 §5; D29 |
| Time, HarfBuzz 15, median | `12+30=` 78 µs; 20 + 20 digits 537 µs; 169 + 169 digits 2.6 to 4.1 ms (run-dependent) | v2 §5; D36 |
| Cost on modern HarfBuzz | O(W²) per expression: each rod's backtrack scans W+1 positions for each of 10 digit rules | D38; v2 §4 |

**Why W = 169.** The number comes from the CoreText growth cap as it applied to the v1 frame: CoreText skips
every later lookup once the glyph count exceeds 128 times the input length, the worst case is the shortest
valid input `1+1=` (512 glyphs allowed), and v1's padded frame grew 3N+4 glyphs, which gives N ≤ 169 [D29;
D36]. D36 kept 169 for the rod design, where `1+1=` grows only to 4 + 170 glyphs, 43.5×, inside the 64×
target. For the rods the growth cap is therefore not the binding limit at 169: by arithmetic alone
(4 + W + 1 ≤ 256), the 64× target would allow W up to 251, which was not built or measured. Other costs
grow with W first: every short sum carries W+1 rods (a short sum is about 2× slower than v1, v2 §5), the
HarfBuzz 2.x buffer factor of 32× is already exceeded by packed one-digit sums at 35× (keeping them under
32× would need W ≤ 154, not adopted, D38), and the cost per expression on modern HarfBuzz is O(W²). W = 169
is a chosen width inside the measured limits, not the edge of one. The theory-track adder of Chapter 3 §3.7
runs to W = 32,000 in HarfBuzz but would break the growth cap.

**Correctness, summary.** PROVEN (sketch) by Claims 4.2 to 4.4 and the ripple argument, for all p, q ≤ W.
VERIFIED-EMPIRICALLY: 321 smoke cases including 169-digit sums, negatives and 170-digit overflow [D36]; CoreText
and hb-shape 14.2.1 gave identical streams on 69 random 1 to 169-digit sums [D36]; the full suite numbers are
in Chapter 5 `[[v2: final suite numbers]]` (on main at 80d0e45: HarfBuzz 15 267,574 / 267,574 lines in
Regular, 0 aborts [v2 §10]).

---

## 4.6 Multiplication: the N×N soroban grid (D43)

**Two grids; only one ships.** This section is about the **shipped** multiplier: the D43 grid, five Type 8
lookups, N = 20 [D43; research/v2-multiply]. It must not be confused with the **earlier 7-pass prototype**
(D30; research/08 §6.2), which used forward passes, was VERIFIED in its own prototype fonts (exhaustive
W ≤ 3, random to 16) and aborted on HarfBuzz 12.0 to 15.1 from about 24 digits, always without a wrong digit.
That prototype is superseded and is not in any GlyphCalc font. Chapter 1 §1.5 (C2) states the same split. In
this chapter the prototype appears only as a comparison: Section 4.6.5 (why it was replaced), Section 4.10.4
(why its last pass could not be made Type 8) and the table of Section 4.12. Chapter 3 §3.8 currently describes
the prototype under the name "soroban grid"; its figures (7 passes, ≈ 880 + 20W glyphs, aborts from W ≈ 24) are
the prototype's, not the shipped font's.

### 4.6.1 Layout

A product cannot be read by rods alone. Rod k of A·B depends on up to N digit products and on every lower
column through the carries, so one rule per rod would need exponentially many cases [research/08 §6.1].
The grid splits that sum into constant-distance steps, one cell per digit product, as a soroban user lays out
partial products [research/08 §6.2; research/v2-multiply §1].

After PAD a valid × expression with p ≤ N and q ≤ N is

```
a_{N-1} … a_0   ×   [b_{q-1} row]  …  [b_1 row]  [b_0 row]   =    top    r_{2N-1} … r_0
(padded to N)        T               M          L             eqX  topX   rodX × 2N

row   = head b_j (GDEF ligature) + N+1 cells k' = N … 0, left to right; b_j baked into every cell
cell (j, k') stands for product column c = j + k'
```

- A is padded to exactly N digits by the shared ÷ padding (Section 4.4.4). B is not padded and has no
  position tags; the row of b_0 is next to `=` (little-endian rows).
- The k' = N cell of row 0 (kind L or U) is inserted already filled with a = 0: A has at most N digits, so
  a_N = 0, and every later read of A then stays inside A's padding.
- GDEF classes give the two views. Row heads are ligatures. The blank cells of rows M and T, and the
  carry-save **body** cells `xsR` of rows L and M, are marks. Everything else is a base glyph. Marks lose
  their advance in HarfBuzz, which is harmless here because every grid glyph already has zero advance
  [v2 §3.9].

| Row kind | Cells after the head (k' = N … 0) |
|---|---|
| L (j = 0, q ≥ 2) | `xfR_0_b`, `xbLb{b}`×(N−1), `xbLt{b}` |
| M (0 < j < q−1) | `xbMb{b}`×N, `xbMt{b}` |
| T (j = q−1 ≥ 1) | `xbT{b}`×(N+1) |
| U (q = 1) | `xfP_0_b`, `xbU{b}`×N |

The suffix of a cell name gives its role: body R, tail Q (k' = 0 of a non-top row), top P (any cell of the top
row, or of the single row) [code: `mul_grid_rows`].

### 4.6.2 The five passes

All five are Type 8, they make no nested call, and the same five lookups serve every N
[code: `emit_mul_*`; D43].

| Pass | Flag | Reads | Distance | Writes |
|---|---|---|---|---|
| MUL_FILL_A0 | IgnoreLigatures IgnoreMarks | a_{k'} (pad counts as 0), backtrack | N+2 in the fill view | row 0 cells: `xf{R,Q,P}_a_b` |
| MUL_FILL_A | – | the cell (j−1, k'), lookahead | N+2 (the row stride) | rows j ≥ 1: `xf…_a_b` |
| MUL_CSA | – | low of (j−1, k'+1) and high of (j−1, k'), lookahead | N+1 and N+2 | `xs{R,Q,P}_{s mod 10}_{s div 10}` |
| MUL_CARRY | – | the right neighbour's carry and high, lookahead | 1 | top row: `xc_{d}_{carry}_{high}` |
| MUL_READ | IgnoreLigatures IgnoreMarks | column c, backtrack | 2N+2 in the read view | rods: `xr{v}`; top rod `xr0` or `ovfX` |

**Lemma 4.5 (grid distances). PROVEN.** Let p, q ≤ N.

1. *Fill view* (heads and marks hidden). Before MUL_FILL_A0 the M and T rows contain only blank cells, which
   are marks. In the view, row 0's cell k' is preceded by a_{N−1} … a_0, the operator and row 0's cells
   N … k'+1. So a_{k'} lies N+2 positions back, for every k' ≤ N−1 and every q.
2. *Row stride.* A row is a head plus N+1 cells, so in the full view cell (j−1, k') is N+2 positions to the
   right of cell (j, k') and cell (j−1, k'+1) is N+1 positions to the right.
3. *Read view.* The heads are hidden and so are the body cells of rows L and M. What is left is A, the
   operator, the N+1 top-row cells, one tail per lower row, `=`, the top rod and the rods:
   `A op T_N … T_0 t_{q−2} … t_0 = top r_{2N−1} … r_0`. Column c is then c+1 positions left of `=` (tails are
   columns 0 … q−2, the top row columns q−1 … q−1+N), and rod c is 2N+1−c positions right of it. The
   distance is 2N+2 for every c.

*Proof.* Counting, as written. In part 1, the count of glyphs strictly between a_{k'} and cell k' is
k' + 1 + (N − k') = N+1. In part 3, (c+1) + (2N+1−c) = 2N+2. ∎

**The raster-scan lemma, mirrored.** Chapter 3 states the raster-scan lemma for a forward pass: the backtrack
reads cells of the previous row that the pass has already rewritten. Here the rows run from right (row 0) to
left, and the passes are Type 8, whose **lookahead** sees cells already rewritten in the same pass. So in
MUL_FILL_A and MUL_CSA, row j−1 is fully computed when row j is processed, and one pass evaluates the whole
recurrence over the grid [research/05 §6.3; research/v2-multiply §2]. The proof is the same as in Chapter 3
with left and right exchanged.

### 4.6.3 Carry-save accumulation and correctness

MUL_CSA has 100 rules, one per pair (low of the cell to the upper right, high of the cell above), plus one
fallback for row 0, whose lookahead reaches the product rods instead of a grid cell
[code: `emit_mul_csa`]. Cell (j, k') computes

```
s(j, k') = low(j−1, k'+1) + a_{k'}·b_j + high(j−1, k')          with low(j−1, N+1) = 0 and row −1 = 0
```

and stores (s mod 10, s div 10). For k' = N, the "cell to the upper right" is the previous row's head, which
the class `@LOW_SRC_0` reads as low 0.

**Claim 4.6 (grid invariant). PROVEN.** Let
P_j = Σ_{k'=0}^{N} s(j, k')·10^{j+k'} + Σ_{i<j} low(i, 0)·10^i. Then P_j = A · Σ_{i≤j} b_i·10^i, and every s(j, k')
is at most 99.

*Proof.* P_0 = Σ a_{k'} b_0 10^{k'} = A·b_0. For j ≥ 1, substituting the definition of s(j, k') and
shifting indices, Σ_{k'} s(j, k') 10^{j+k'} = Σ_{k''=1}^{N} low(j−1, k'') 10^{j−1+k''} + A·b_j·10^j +
Σ_{k'} 10·high(j−1, k') 10^{j−1+k'}. Adding Σ_{i<j} low(i, 0) 10^i supplies the missing k'' = 0 term of row
j−1, so P_j = P_{j−1} + A·b_j·10^j. Bound: by induction low, high ≤ 9, so s ≤ 9 + 81 + 9 = 99. ∎

Also high(j, N) = 0 for every j, because a_N = 0 and, inductively, s(j, N) = 0 + 0 + high(j−1, N) = 0. So
nothing is lost off the left edge of a row [research/v2-multiply §2].

A sharper bound holds and is used by the coverage analysis: high(j, k') ≤ a_{k'}. By induction,
s ≤ 9 + 9·a_{k'} + a_{k'} = 10·a_{k'} + 9, so s div 10 ≤ a_{k'}. Consequently 1,350 of MUL_CSA's cell mappings,
those whose carry-in exceeds 9 + a, can never fire; D44 lists them as unreachable and reports 100% coverage of
the reachable mappings [D44].

The tails low(i, 0) for i < q−1 are final product digits. **MUL_CARRY** resolves the top row
(j = q−1): with t_{k'} = low(q−1, k') + high(q−1, k'−1) + carry_{k'−1}, the cell keeps the digit t_{k'} mod 10
and passes carry_{k'} = t_{k'} div 10 to its left. t_{k'} ≤ 9 + 9 + 1 = 19, so the carry is 0 or 1. Type 8 lookahead sees the right neighbour already resolved, and the lowest top cell's right
neighbour is a row head or `=`, which takes the no-carry fallback [code: `emit_mul_carry`]. The top row then
holds the decimal digits of (P_{q−1} − tails)/10^{q−1}. Since A·B < 10^{p+q} ≤ 10^{q+N}, no carry leaves
cell k' = N.

**MUL_READ** copies column c onto rod c (Lemma 4.5, part 3). Columns above the top row land on the operator,
on A or on its padding, all of which read as 0 (`@READ_SRC_ZERO`). The top rod is column 2N. For q ≤ N it lands
on the operator or A and becomes `xr0`; for q ≥ N+1 the top row reaches column q−1+N ≥ 2N, so the top rod lands
on a grid cell and becomes `ovfX`, which ZEROS turns into `dead` [code: `emit_mul_read`]. An A of N+1 or more
digits gets the overflow tag `aO` in TAG and the whole expression reverts in CONFIRM.

**Correctness, summary.** For 1 ≤ p, q ≤ N the rods hold the 2N digits of A·B, most significant first, and
ZEROS blanks the leading zeros. PROVEN (sketch): Lemma 4.5, Claim 4.6 and the carry argument; the D19-style
layout argument (Section 4.9.3) for "reads stay inside the expression". VERIFIED-EMPIRICALLY on the shipped
font: every 3-digit × 2-digit pair and all 400 length pairs inside the HarfBuzz 15 suite of 267,574 lines,
0 aborts; 3,000 random products of 1 to 20 digits each equal to Python's; CoreText 2,402 / 2,402 lines with
glyph streams identical to HarfBuzz [D43; v2 §10]. The prototype measured exhaustive N = 2 (24,200 cases) and
CoreText 3,258 / 3,258 [research/v2-multiply §4].

### 4.6.4 Worked example: `12×34=`

The shipped grid has N = 20 and is 107 glyphs wide for this line, which does not fit a table. The per-pass
streams below come from the same generator built with N = 3 and W = 4
(`build_font.py --boundary loose --max-digits 3 --addsub-digits 4`); the construction is identical, only the
row length and the rod count differ [measured, §4.A].

| After | Stream (N = 3) |
|---|---|
| input | `one two multiply three four equal` |
| TAG | `aT1_2 aT2_1 opT_multiply bT3 bT4 eqAT` |
| CONFIRM | `aF1_2 aV2 opV_multiply bxT3 bxL4 eqX` |
| PAD | `pad aV1 aV2 opV_multiply │ bxT3 xbT3 xbT3 xbT3 xbT3 │ bxL4 xfR_0_4 xbLb4 xbLb4 xbLt4 │ eqX topX rodX×6` |
| MUL_FILL_A0 | row L: `xfR_0_4 xfR_0_4 xfR_1_4 xfQ_2_4` |
| MUL_FILL_A | row T: `xfP_0_3 xfP_0_3 xfP_1_3 xfP_2_3` |
| MUL_CSA | row T: `xsP_0_0 xsP_0_0 xsP_3_0 xsP_0_1`; row L: `xsR_0_0 xsR_0_0 xsR_4_0 xsQ_8_0` |
| MUL_CARRY | row T: `xc_0_0_0 xc_0_0_0 xc_4_0_0 xc_0_0_1` |
| MUL_READ | rods: `xr0 xr0 xr0 xr0 xr4 xr0 xr8` (top rod first) |
| ZEROS | rods: `bq×4 h4 h0 h8` |
| SEAL | `eqDone bq×4 hs4 hs0 res8` |
| REVEAL | `eqDone bq×4 res4 res0 res8` |

Reading it, by columns (c = j + k'):

- Row L (b_0 = 4) holds a·4 for a = (0, 0, 1, 2): products 0, 0, 4, 8 in columns 3, 2, 1, 0.
- Row T (b_1 = 3), column 1: low 4 from row L column 1, plus 2·3 = 6, plus high 0 gives 10, stored as (0, 1).
  Column 2: 0 + 1·3 + 0 = 3.
- MUL_CARRY: column 1 keeps 0 and passes its high 1 left; column 2 becomes 3 + 1 = 4.
- MUL_READ: column 0 is row L's tail (8), columns 1 to 4 are the top row (0, 4, 0, 0), column 5 is the
  operator (0), and the top rod reads `aV2` and gives 0 because q ≤ N. So the rods are 0000408 and the result
  shows `408`.

The shipped font (N = 20) gives the final stream
`pad×18 aV1 aV2 opV_multiply bxT3 xc_0_0_0×19 xc_4_0_0 xc_0_0_1 bxL4 xsR_0_0×19 xsR_4_0 xsQ_8_0 eqDone bq×38 res4 res0 res8`,
107 glyphs, the same digits [measured, §4.A; v2 §3.9]. `512*512=` gives `262144` in 129 glyphs; 20 nines times
20 nines gives all 40 digits [measured, §4.A; D43].

### 4.6.5 Resources, and why the shipped grid replaced the 7-pass prototype

| Measure | Value | Source |
|---|---|---|
| Top-level lookups for the grid | 5, the same for every N | D43 |
| Glyphs added by the grid | 702 (1,537 → 2,239), constant in N apart from the shared A tags | v2 §5 |
| Inserted glyphs per expression | (N − p) padding + q·(N+1) cells + 2N+1 rods; `12×34=` 107 glyphs | Section 4.4.4; measured |
| CoreText growth, worst | `1*2=` 85 / 4 = 21.25× (Strict `=1*2=` 17.2×) | D43; v2 §5 |
| Nested calls | none in the grid; HarfBuzz ≤ 11 charges it nothing | D43 |
| HarfBuzz 2.6.4, nested calls per character | `1×1=` 19.5% of 64; `512*512=` 12.3%; 20 × 20 digits 6.1% | D43 |
| HarfBuzz 14.2.1 ops, peak | 42.2% of max(4,096·len, 65,536), at `9×` followed by 11 digits | D43 |
| Time | `512*512=` 359 µs, 20 × 20 digits 4.6 ms (HarfBuzz 15); Chrome layout 0.33 ms and 3.8 ms | v2 §5; D43 |
| Cost order on modern HarfBuzz | O(q·N²), mostly MUL_CSA (about 50 of 100 rules tried per cell, each with an N-step lookahead) | research/v2-multiply §7 |

The 7-pass prototype (D30; research/08 §6.2) is the same idea with forward passes, rows of 2W cells and the
most significant row first. Its forward FILL_A and CSA passes charge about two nested calls per cell, which
needs 174% of HarfBuzz 2.6.4's budget at N = 16 (125% at N = 12), measured on the prototype's fonts when the
replacement was chosen. The shipped D43 grid makes every grid pass Type 8 with no nested call, so it stays
inside every measured budget for N = 2 … 24, and it is about 3 times faster [D43; research/v2-multiply §3, §5].
N = 20 was chosen because it equals ÷'s existing A cap, so the A position tags are shared, and it keeps at least
2.3 times headroom on every budget [research/v2-multiply §5].

Relation to Chapter 3: the grid realises the E = Θ(N) branch of the multiplication bounds, with a constant
number of passes and context C = Θ(N). It says nothing about Conjecture 2, which assumes linear expansion
[research/08 §6.2; Chapter 3 §3.8].

---

## 4.7 Division by one digit: the remainder transducer

### 4.7.1 Layout and passes

`A ÷ d =` with A ≤ N digits and one divisor digit. TAG accepts `÷` only with exactly one divisor digit. After
PAD the expression is `a_{N−1} … a_0 ÷ d eqD{d} slot_{N−1} … slot_0`: A is padded to N and N result slots are
inserted [research/06 §5.1].

1. **COPY_A** (forward, backtrack N+3): name the slots s_{N−1} … s_0 from left to right; slot s_i reads
   a_i. Strictly between a_i and s_i lie a_{i−1} … a_0 (i glyphs), the operator, d, `=`, and
   s_{N−1} … s_{i+1} (N−1−i glyphs): N+2 glyphs, so the distance is N+3 for every i. One rule per digit value:
   `sub aV{v} @LAYOUT_DIV×(N+2) slotD' by da{v}` [code: `emit_copy_a`]. `pad` counts as 0. The pass is
   forward, so the slots to the left of s_i have already become `da…`; `@LAYOUT_DIV` contains them.
2. **LOCAL** (forward): the most significant slot calls `DIV_d_0`, every later slot calls `DIV_d_r` with r
   read from the left neighbour's state. `DIV_d_r` maps `da{v}` to `q{d}_{(10r+v) mod d}_{(10r+v) div d}`
   [code: `emit_nested_lookups`, `emit_local`]. Because the backtrack of a forward pass reads the output
   buffer, the remainder travels left to right through the whole quotient in one pass. There are 45 nested
   lookups (d = 1 … 9, r < d) of 10 rules each.
3. **REMAINDER** (forward, Type 6 calling Type 2): the last quotient glyph (one not followed by another)
   gets `hRem h{r}` appended when r ≠ 0 [code: `emit_remainder`].
4. **ZEROS** blanks leading zero quotient digits, keeping the last digit.
5. `÷0`: CONFIRM turns `eqDT` after `dV0` into `eqD0`, PAD inserts `hErr` instead of slots, and nothing else
   acts until SEAL. The result is `E`.

**Correctness. PROVEN (sketch).** LOCAL is the schoolbook remainder recurrence r_{i} = (10 r_{i+1} + a_i) mod d,
q_i = (10 r_{i+1} + a_i) div d, from the most significant digit, with r = 0 at the start; padding digits are
0 and do not change it [research/05 §7; research/06 §5.1]. VERIFIED-EMPIRICALLY in v1 and unchanged in v2
[v2 §1; v1 §5].

### 4.7.2 Worked examples: `17÷5=` and `7÷0=`

[measured, §4.A]

| After | `17÷5=` |
|---|---|
| TAG | `aT1_2 aT7_1 opT_divide dT5 eqDT` |
| CONFIRM | `aF1_2 aV7 opV_divide dV5 eqD5` |
| PAD | `pad×18 aV1 aV7 opV_divide dV5 eqD5 slotD×20` (43 glyphs) |
| COPY_A | `… eqD5 da0×18 da1 da7` |
| LOCAL | `… eqD5 q5_0_0×18 q5_1_0 q5_2_3` |
| REMAINDER | `… eqD5 q5_0_0×18 q5_1_0 q5_2_3 hRem h2` (45 glyphs) |
| ZEROS | `… eqD5 bq×19 h3 hRem h2` |
| SEAL | `… eqDone bq×19 hs3 hsRem res2` |
| REVEAL | `… eqDone bq×19 res3 resRem res2` |

The last two A digits give partial dividends 1 (quotient 0, remainder 1) and 17 (quotient 3, remainder 2).
The display is `17÷5=3r2`.

For `7÷0=`: CONFIRM gives `aF7_1 opV_divide dV0 eqD0`, PAD gives `pad×19 aV7 opV_divide dV0 eqD0 hErr`, and SEAL
gives `… eqDone resErr`. The display is `7÷0=E`.

Resources: N+3 = 23 glyph reach; `1/7=` grows to 45 glyphs from 4 characters (11.25×) [measured, §4.A]; the
worst line of the whole font on the HarfBuzz 2.6.4 nested-call budget is `17/5=` at 23.1% [D43]; 73 µs median
on HarfBuzz 15 [v2 §5].

Long division by a multi-digit divisor is designed, not built: about 4N+7 passes, or about 9·W with binary
restoring division, and an O(1)-pass SRT grid is CONJECTURED [research/06 §5.3; research/05 §7; Chapter 3
§3.9].

---

## 4.8 The back end: ZEROS, SEAL, REVEAL, BEADS, CLOSURE

### 4.8.1 ZEROS (forward)

Rules in order [code: `emit_zeros`]:

1. `ovf*` → `dead`, and `dead` followed by any rod state → `dead` (Section 4.5.6).
2. A leading zero after `eqA` or `bq` that is followed by another digit becomes `bq`. The same for ×
   (`xr0` after `eqX` or `bq`) and ÷ (`q…_0` after `eqD` or `bq`). The lookahead "another digit follows"
   keeps the last digit, so a zero result shows `0`.
3. For −: a leading zero before a negative digit becomes `hMinus`; a blank rod before the first negative digit
   becomes `hMinus` (D38).
4. Every remaining result state becomes its hidden final glyph `h{v}`.

Since D38, rods with no digit are blanked by RIPPLE (a Type 8 rewrite, no nested call), and `bq` is a GDEF
ligature that SEAL steps over. Nested calls per expression therefore grow with the number of result digits,
not with W [D38; Chapter 6 §6.3.2].

### 4.8.2 SEAL (forward, IgnoreLigatures) and REVEAL (Type 8)

```
SEAL    sub @EQ_SEALABLE'                     by eqDone;
        sub @SEAL_LEFT @SEALABLE' @SEALABLE   by @SEALED_OF_SEALABLE;     # h…  -> hs…
        sub @SEAL_LEFT @SEALABLE'             by @END_OF_SEALABLE;        # last h… -> res…
REVEAL  rsub @SEALED_DIGIT' @VISIBLE_FINAL    by [res…];                  # hs… before res… -> res…
```

[code: `emit_seal`, `emit_reveal`]. `@SEAL_LEFT` is `eqDone` or a sealed glyph; `@SEALABLE` is the hidden final
glyphs `h…`. SEAL walks each result from its `=` to the right. Its backtrack reads the output buffer, so a
glyph is sealed only if its left neighbour (skipping `bq`) was sealed in this pass, and only the **last**
sealable glyph becomes visible. REVEAL then runs right to left and uncovers a sealed glyph whose right
neighbour is already visible; a Type 8 lookahead sees the neighbour it has just rewritten, so one pass uncovers
the whole result [Chapter 2 §2.2]. Both cost O(1) per result glyph. v1's REVEAL had one rule per distance from
`eqDone`, O(N²) work per result glyph [D36; v1 §3].

`dead`, the leading blanks and the grid cells are not sealable, so an overflowed expression gets `eqDone` but
no END, and shows nothing.

### 4.8.3 BEADS (`ss01`, display only)

`sub [res0 … res9] by [bead0 … bead9]`, one Type 1 lookup after REVEAL, registered under `ss01` only [D39;
code: `emit_beads`]. It reads only finished, visible digits, so it cannot change what a result says, and with
`ss01` off it does not run. `−`, `r` and `E` keep their 7-segment form.

### 4.8.4 CLOSURE

`sub zero from [zero, every other glyph]`, a Type 3 lookup. `rlig` selects alternate 0, so it is a no-op when
shaping. It exists because hb-subset's GSUB closure is bounded in depth and otherwise dropped about 400 deep
pipeline glyphs, which silently lost long results [D34; RT2-4; code: `emit_closure`].

---

## 4.9 Guards and layout safety

A guard decides whether a stretch of text is an expression at all. The design rule is "correct or no result,
never wrong" [v1 §2], so every guard errs towards no result.

### 4.9.1 Left boundary: loose and strict (RT1-1, RT1-2)

**Bad predecessors** (loose font): every covered character except the space, that is digits, `.`, `,`, `=`,
every operator, `r`, `E`, the other text glyphs and the combining mark, plus the confirmed operators and
confirmed `=` glyphs [constants `BAD_PREDECESSOR_RAW_GLYPHS`; code: `emit_classes`]. A space counts as a
boundary unless a digit precedes it (`spD`), so `1 000+1=` is not an expression. Characters the font does not
cover never reach GSUB in the same run, because the browser falls back to another font and starts a new run
[constants comment; research/03 §1].

- **Loose (Regular, LCD).** A is valid at the start of the run or after a space that has no digit before it.
- **Strict (Strict font).** A is valid only after such a space or after a raw `=` in the same run. The start
  of a run is not valid, so a run split inside A can only make the result disappear, not shorten A into a
  plausible wrong sum [RT1-1; Chapter 6 §6.4.3]. The strict font has `=` removed from its bad predecessors.

### 4.9.2 Right guard (RT1-3, D35, D36, D40, D42)

The right guard protects an `=` that is followed by text which already reads as an answer. TAG leaves `=` raw
when it is followed by:

- a digit, raw or tagged (the tagged forms must be included because TAG runs right to left and has already
  tagged the expression to its right; research/06 found the bug `8/2=9/3=` when only raw digits were listed)
  [D19];
- another `=`;
- `+`, `-`, `−` or `.` and then a digit, directly or across spaces: a written signed or decimal answer (D42);
- any number of spaces and then a digit that is **not** the start of another valid expression (D35, D40).
  The `spG` chain makes "any number" cost O(1) per glyph.

What counts as "the start of another valid expression" is an A tag. For + and − the A tag carries no position,
so a well-formed but too-long + / − expression after `= ` still releases the guard; its own overflow then gives
it no result [D36]. For × and ÷ an A of more than N digits is tagged `aO`, which is in the guard class, so the
guard holds [D36, D43].

Measured outcomes [measured, §4.A, decoded with `build/*.display.json`]:

| Line | Regular shows | Strict shows | Why |
|---|---|---|---|
| `129+871=` | `129+871=1000` | `129+871=` | strict needs a space or `=` before A |
| `=129+871=` | `=129+871=` | `=129+871=1000` | loose: `=` is a bad predecessor; strict: `=` is the sentinel |
| ` 129+871=` | ` 129+871=1000` | ` 129+871=1000` | a space is a boundary in both |
| `x12+3=` | `x12+3=` | `x12+3=` | `x` is a bad predecessor |
| `1 000+1=` | `1 000+1=` | `1 000+1=` | a space after a digit is not a boundary |
| `2+2= 5` | `2+2= 5` | `2+2= 5` | right guard across a space |
| `1+1= 2+2=` | `1+1=2 2+2=4` | `1+1= 2+2=4` | the A tag of `2+2=` releases the guard (D35) |
| `1+1=2+2=` | `1+1=2+2=` | `1+1=2+2=4` | first `=` guarded in both; in Strict it is also the sentinel of `2+2=` |
| `3-5=-2` | `3-5=-2` | `3-5=-2` | signed answer guards `=` (D42) |
| `2+2=.5` | `2+2=.5` | `2+2=.5` | decimal answer guards `=` (D42) |
| `2+2=-` | `2+2=4-` | `2+2=-` | a sign with no digit does not guard (D42) |
| `2+2= -3+5=` | `2+2= -3+5=` | `2+2= -3+5=` | a sign is a bad predecessor of A, so `-3+5=` never starts an expression |
| `8/2=9/3=` | `8/2=9/3=` | `8/2=9/3=3` | as `1+1=2+2=` |
| `2+2= 3*12=` | `2+2=4 3*12=36` | `2+2= 3*12=36` | × needs only A ≤ N to release the guard (D43) |
| `2+2=  1-` + 170 ones + `=` | `2+2=4  1-1…1=` | `2+2=  1-1…1=` | a too-long + / − expression still releases the guard (D36) |
| `2+2= ` + 21 ones + `*2=` | unchanged | unchanged | × with A > N is tagged `aO`, which guards |
| `12×34= 56` | unchanged | unchanged | right guard |
| `1+2+3=`, `3×4×5=`, `1.5×2=`, `-3×4=` | unchanged | unchanged | chains, decimals and signed operands are not yet syntax (Section 4.11) |

Two rows show the strict sentinel at work inside a line: in Strict, `1+1=2+2=` shows `4` after the second `=`
and `8/2=9/3=` shows `3`. Each displayed result is the correct value of the expression that follows the
sentinel `=`. The red-team case list has `=1+1= =2+2=` for this rule but no case where the sentinel is the `=`
of a guarded expression [`tests/rt1_cases.py` lines 53 to 69].

### 4.9.3 Layout safety: reads never leave their expression (D19)

Every long read uses a wildcard class that lists only glyphs that can lie between a reader and its source
inside a **validated expression of the same operator**, and every operator has its own slot or rod glyphs
[D19; code docstring "Layout safety"]. Two consequences:

1. A rule of one operator never fires on another operator's rods, because the rod glyph is the rule's input.
2. A read that would run past the start of its own expression meets the operator, a space or another
   expression's glyph, which is not in the class, so it fails. The constructions are arranged so that such a
   read is never needed: + and − stop reading at the first exhausted rod (Claims 4.2, 4.3); × and ÷ pad A to
   N digits, so every read of A ends inside the padding; the × top rod reads past the grid only when q > N,
   which is the overflow case.

Status: ARGUED, per lookup, in the claims above. It is not a proof over all lines; it is exercised by the
multi-expression families of the suites (packed lines, noise, several sums per line) [v2 §10; Chapter 5].

### 4.9.4 Column locality: why small operands exercise the rules

Chapter 5 §5.2.4 notes that the exhaustive suites cover only small operands and relies on this section for
why that is informative. Every rule of the computing passes is of one of two kinds:

1. **Local rules** read at most one neighbour on each side (TAG, CONFIRM, LOCAL, RIPPLE, MUL_CARRY, ZEROS,
   SEAL, REVEAL; Section 4.3, column "Reach").
2. **Long reads** (COPY_A, FETCH_B, FETCH_A, MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_READ) read one glyph at a
   constant distance, with a wildcard class in between. By Lemmas 4.1 and 4.5 the distance does not depend
   on p, q or the column, and on a valid line every glyph in between is in the wildcard class, so whether
   the rule fires depends only on the identity of the glyph read and of the glyph rewritten.

So the behaviour of a column is a function of a few digit values and a few state bits (carry or borrow,
sign, exhaustion, row kind, overflow), not of the width. Every reachable combination of digit values with
carry, borrow, sign, exhaustion and row-kind states can therefore be reached with short operands (overflow
cannot), but not every one is reached by the
small exhaustive domain: some carry-save states of MUL_CSA need particular digit patterns, which is why D44
added a 214-product set-cover suite. What short operands cannot reach at all is the long spans themselves
and the boundaries where a read switches from "digit" to "exhausted" or "overflow" at large p and q, which is
what the length-pair, maximum-length and over-width suites target [Chapter 5 §5.2.4, §5.2.12]. D44's
reachability analysis is the mapping-level form of the argument: every defined substitution is either
observed in the suites or proven unable to fire [D44].

Status: ARGUED. It is the informal core of the formal route of Chapter 5 §5.6, not a substitute for it.

---

## 4.10 Fail-closed design: why every construction is abort-safe (D33, D37)

### 4.10.1 The property

Chapter 3 §3.5 classifies fonts by what an engine shows when it runs out of budget: abort-exact,
fail-closed, or unsafe [D33]. Every GlyphCalc font must be one of the first two. The shipped font is
**fail-closed**, in the per-expression form of D37:

> On every line and under every budget outcome of HarfBuzz and CoreText, each expression on the line shows
> either exactly its correct result or no result.

D37 calls a line with both kinds PARTIAL; that is allowed. WRONG, some expression showing digits that are not
its result, is not.

### 4.10.2 The argument. ARGUED

The argument uses four facts.

- **F1 (drawing).** Every glyph that replaces a typed character (tags, confirmed glyphs, `spG`, `spD`,
  `eqDone`) draws exactly that character with the same advance, and every inserted glyph other than `res…`
  (and `bead…`) is empty with zero advance: `pad` and the × grid cells left of `=`, the rods, slots and
  hidden results after it (Section 4.2). So the only way a line can show something that was not typed is
  through `res…` glyphs.
- **F2 (writers).** `res…` glyphs are written only by SEAL's END rule and by REVEAL. REVEAL writes `res…`
  only on a sealed glyph whose right neighbour is already `res…`. So every visible result block ends, on its
  right, with a glyph written by SEAL's END rule. BEADS only renames `res` digits.
- **F3 (END).** SEAL is a forward pass whose backtrack reads its own output. It writes END on a glyph only
  if every sealable glyph between the expression's `=` and that glyph was sealed earlier in the same pass, and
  no sealable glyph follows. So an expression has an END only if SEAL processed its whole result.
- **F4 (position).** SEAL is the last forward lookup in the LookupList. Every insertion (PAD, REMAINDER) and
  every computing pass comes before it.

Now take each failure mode of Chapter 3 §3.5 and Chapter 6.

1. **HarfBuzz 12.0 and later, budget abort.** After the abort no forward lookup runs, while Type 8 lookups do
   [research/01 §7.3]. If the abort happens before SEAL starts, no END exists anywhere (F3), so no `res`
   glyph is ever written (F2), and the Type 8 passes that still run write only hidden glyphs (F1). If the
   abort happens inside SEAL, everything before SEAL completed, so every expression whose result SEAL
   finished is exactly correct; the expression in which the abort lands has no END; expressions to its right
   were not reached. REVEAL then uncovers only the finished ones. This is the PARTIAL case of D37.
2. **HarfBuzz 11.x and earlier, nested-call budget.** There is no abort; an exhausted nested call is refused
   silently and shaping continues [research/01 §0 finding H; D38]. The remaining budget never increases, so
   once one call is refused, every later call in the run is refused. SEAL uses one nested call per sealed
   glyph, so an END is written only if every nested call made before it, in every earlier pass and over the
   whole line, succeeded. Type 8 lookups and the top-level Type 2 PAD are not charged and always complete. So
   an expression with an END was computed exactly as with an unlimited budget.
3. **HarfBuzz 2.x output-length cap** (max(32·len, 8,192) glyphs). Measured: a line of many short sums that
   exceeds it shows no result on the whole line, never a wrong digit [D38; v2 §4].
4. **CoreText growth cap.** If the glyph count exceeds 128 times the input length at any stage, every later
   lookup is skipped [D29]. The count grows only in PAD and REMAINDER, both before SEAL (F4), so SEAL is
   skipped and nothing is shown. The cap is not reached by any shipped expression: the worst is `1+1=` at
   43.5× [v2 §5].
5. **Display feature.** BEADS runs after REVEAL. If it is skipped, the digits stay in 7-segment form, which is
   still the right answer.

**Status.** ARGUED. The argument is complete relative to the engine semantics it cites, which are SOURCED
from HarfBuzz code and VERIFIED by trace [Chapter 3 §3.5; research/01 §7.3; D33], and to the drawing facts,
which are checked by the outline decoder [v2 §10]. It is not a statement about DirectWrite, which is untested
[Chapter 6 §6.1 row 26].

### 4.10.3 Evidence

| Run | Result | Source |
|---|---|---|
| Forced-abort sweep, HarfBuzz 15, Regular: 15,626 aborted shapings | correct 614, no result 15,002, PARTIAL 10, **WRONG 0** | v2 §10; D43 |
| Same, Strict | 611 / 15,006 / 9 / **0** | v2 §10 |
| Negative control: the v1 font before the SEAL/REVEAL rework | **790 WRONG** of 15,626, so the test detects wrong digits | v2 §10 |
| Grid prototype, HarfBuzz 15 abort sweep, N = 16 and N = 20 | 12,431 and 9,331 aborted shapings, 0 WRONG | research/v2-multiply §4 |
| Grid prototype, budget exhaustion on 2.6.4, 3.4.0, 11.0.0 (burner passes) | 0 WRONG | research/v2-multiply §4 |
| HarfBuzz 2.6.4, `1+1= ` × n | n = 48 to 51 and 71 to 77 show no result on the whole line; other n compute every sum; never wrong | D38; v2 §4 |

### 4.10.4 Why fail-closed and not abort-exact

An abort-exact font would make every pass after the last possible abort point Type 8, so that an aborted run
still finishes. D32 first proposed that. D33 revised it: a Type 8 pass that reveals digits is safe only if
everything it reads was itself produced by Type 8 passes, because after an abort a forward pass can be cut off
half-way, and a Type 8 pass reading its output prints a plausible wrong number. research/08 §6.2 met exactly
this with the superseded 7-pass prototype grid (D30): making its last pass Type 8 "would print digits computed
from a half-summed grid"
[D33; research/08 §6.2]. The shipped pipeline has forward passes after the insertion (CONFIRM is before it,
but LOCAL, REMAINDER, ZEROS and SEAL are after), so it is built fail-closed: the reveal is gated by SEAL, a
forward pass, and REVEAL only extends what SEAL finished.

The price is the PARTIAL class: an abort inside SEAL on a line of several sums shows the results left of the
abort point and not the others [D37]. v1's SEAL was one substitution per `=`, which a forced abort almost
never hit; v2's walks every result glyph, so aborts land inside it often [D37].

### 4.10.5 Cost discipline that keeps aborts rare

Fail-closed makes an abort safe, not invisible: the user sees no answer. The constructions therefore also
keep the cost per character low on every engine generation.

- **HarfBuzz 2.x charges nested calls (64 per character).** v2 moved all work on rods without digits into
  Type 8 passes and let SEAL skip the blanks, so nested calls grow with the result digits, not with W [D38].
  The grid makes no nested call [D43]. Worst line in the font: `17/5=` at 23.1% of the 2.6.4 budget [D43].
- **HarfBuzz 12.0 to 15.1 charge matched spans up to 255 glyphs.** The grid's MUL_CSA dominates; peak 42.2%
  of the budget [D43].
- **Sanitizer.** Worst 6.38% of the 2.6.4 sanitizer budget; wildcard classes are kept to one or two
  contiguous glyph-ID ranges [D43; RT2; Chapter 6 §6.2].

---

## 4.11 Syntax extensions: decimals, a negative first operand, chains

`[[v2-syntax: being integrated]]`

This section will describe the v2 syntax extensions when they land on main. As of 80d0e45 none of them is
syntax: `1+2+3=`, `3×4×5=`, `1.5×2=` and `-3×4=` show no result in either font [measured, §4.A; D43]. What is
known now:

- **Negative first operand.** D42 makes a signed number after `=` guard the `=`. When signed operands land,
  that guard is to be released for a signed number that starts another expression [D42].
- **Chains.** research/05 §8 constructs chained addition and subtraction of M operands in L = M + 5 passes,
  keeping intermediate results in fixed-width registers so that later fetches stay at constant offsets
  (CONSTRUCTED). research/06 §9 and D20 planned chains of up to 4 operands for v2.
- **Decimals.** research/06 §5.1 notes that decimal quotients for ÷ continue the remainder transducer with
  a_i = 0 (design). research/06 §2.2 places a fraction-trim pass in the back end.
- **Safety requirement.** Each extension needs RT1-style misread cases that show "correct or no result, never
  wrong" before it ships [v2 §12].

`[[v2-syntax: passes, glyph families, worked examples and evidence for each extension]]`

---

## 4.12 Constructions kept on paper or as fallbacks

These are not in the shipped font. They are listed so that the shipped choices can be compared with them, and
because some are insurance for engines that behave differently.

| Construction | Passes | Status | Why not shipped | Source |
|---|---|---|---|---|
| Theory 4-pass adder (TAG, CONFIRM, FETCHB, ADD) | 4 | VERIFIED-EMPIRICALLY to W = 32,000; correctness PROVEN | needs W ≲ 169 for CoreText anyway; the shipped adder reuses its view trick inside the v1 pipeline so that it can share the fail-closed back end | Chapter 3 §3.7; research/05 §4.1; D28, D36 |
| 3-pass and 2-pass adders | 3; 2 | VERIFIED (W ≤ 1,000); CONSTRUCTED | 3-pass puts slots after every `=`; 2-pass needs G = O(W) | Chapter 3 §3.7 |
| Fixed-frame padded adder (v1) | 7 (+ shared) | VERIFIED, shipped in v1 at N = 20 | width costs glyphs and CoreText growth (3N+4) | D19; v1 §3 |
| Capped-context conveyor | 2⌈(W+1)/C⌉ + 3 | VERIFIED (W = 20, 60) | only needed if an engine caps reach at C | Chapter 3 §3.6; research/05 §4.4 |
| Multi-board (limbs) | 2B + 6 | VERIFIED (13 board configurations) | insurance for a 64-glyph reach cap: W = 63·B | D33; research/08 §6A |
| Two-view shift-and-add multiplier | 2W + 2 | built to W = 50; safe limit W ≤ 32 | passes grow with N | D32; research/05 §6.1 |
| 7-pass soroban grid prototype (D30; forward passes; superseded by the shipped D43 grid) | 7 | VERIFIED in prototype fonts (exhaustive W ≤ 3, random to 16); aborts from about 24 digits on HarfBuzz 12.0 to 15.1, never a wrong digit | 174% of the 2.6.4 budget at N = 16 | D30; research/08 §6.2; research/v2-multiply §3 |
| Fixed-stride schoolbook M2 | 3N + 5 | VERIFIED (N = 3 to 20) | passes grow with N; about 23 ms at 20 × 20 | research/06 §4.3; D19 |
| ÷ by a 2-digit divisor, one transducer pass | O(1) | CONSTRUCTED | about 5k glyphs and 1 MB of GSUB | research/06 §5.2 |
| Long division | 4N + 7 or ≈ 9·W | CONSTRUCTED | pass count and time | research/06 §5.3; research/05 §7 |
| SRT division in a raster grid | ≈ 7 to 8 | CONJECTURED | selection table and normalisation of B | research/05 §7 |

---

## 4.13 Status of the claims in this chapter

| Claim | Label |
|---|---|
| Lemma 4.1: rod distances W+2 and W+3 (instance of Lemma 5) | PROVEN |
| Claims 4.2, 4.3: FETCH_B and FETCH_A read the right digits, exhaustion, overflow detection | PROVEN (sketch) |
| Claim 4.4: sign-magnitude subtraction | PROVEN (sketch) |
| + and − correct for all operands up to W = 169 digits | PROVEN (sketch); VERIFIED-EMPIRICALLY (suites, CoreText) |
| Lemma 4.5: grid distances N+2, N+1 and 2N+2 | PROVEN |
| Claim 4.6: carry-save invariant, cell sums at most 99 | PROVEN |
| × correct for 1 ≤ p, q ≤ N = 20 | PROVEN (sketch); VERIFIED-EMPIRICALLY (exhaustive 3 × 2 digits, all length pairs, 3,000 random, CoreText) |
| ÷ by one digit correct for A ≤ N | PROVEN (sketch); VERIFIED-EMPIRICALLY |
| Layout safety: no read leaves its expression | ARGUED per lookup; exercised by multi-expression suites |
| Column locality: behaviour depends on digit values and local state, not on width | ARGUED; mapping-level reachability in D44 |
| Fail-closed per expression on HarfBuzz and CoreText | ARGUED; VERIFIED-EMPIRICALLY (0 WRONG in 15,626 forced aborts per style; v1 control 790 WRONG) |
| Fail-closed on DirectWrite | unknown, untested |
| Syntax extensions | `[[v2-syntax: being integrated]]` |

---

## Appendix 4.A How the glyph streams were obtained

Lookups run in LookupList order within one stage (hypothesis H7), and no lookup reads the output of a later
one, so the buffer after lookup k equals the output of the same font with only the first k lookups enabled.
The script below enables a prefix of the `rlig` lookup list, re-serialises the font in memory and shapes the
line with uharfbuzz. It was run with uharfbuzz 0.57.0 (HarfBuzz 15.0.0) on `glyphcalc/fonts/GlyphCalc-Regular.ttf`
at 80d0e45, and on a font built from the same source with `--max-digits 3 --addsub-digits 4` for the ×
example. The full-length streams were checked against the full font's output. The script does not check
`hb_shape_full`'s success flag; every line used here is far inside the budgets of Section 4.10.5, and the same
lines are in the abort-free suites.

```python
import io, sys
import uharfbuzz as hb
from fontTools.ttLib import TTFont

NAMES = ["GLUE", "TAG", "CONFIRM", "PAD", "COPY_A", "FETCH_B", "FETCH_A", "MUL_FILL_A0", "MUL_FILL_A",
         "MUL_CSA", "MUL_CARRY", "MUL_READ", "LOCAL", "RIPPLE", "REMAINDER", "ZEROS", "SEAL", "REVEAL",
         "CLOSURE"]                                   # the rlig lookups, in LookupList order

font = TTFont(sys.argv[1])
text = sys.argv[2]
order = font.getGlyphOrder()
rlig = [r for r in font["GSUB"].table.FeatureList.FeatureRecord if r.FeatureTag == "rlig"]
full = list(rlig[0].Feature.LookupListIndex)
for cut in range(1, len(full) + 1):
    for record in rlig:
        record.Feature.LookupListIndex = full[:cut]
        record.Feature.LookupCount = cut
    data = io.BytesIO()
    font.save(data)
    shaper = hb.Font(hb.Face(data.getvalue()))
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(shaper, buffer, {})
    print(NAMES[cut - 1], [order[info.codepoint] for info in buffer.glyph_infos])
```

The per-lookup reach in Section 4.3 was read from the compiled font: for every Type 6 and Type 8 subtable under
`rlig`, the largest `BacktrackGlyphCount`, `InputGlyphCount` and `LookAheadGlyphCount` over its rules.

---

## Author notes for Chapter 4

**Sources and method.** The generator `glyphcalc/src/gsub_program.py` at 80d0e45 was read in full and taken as
the ground truth. Every stream in the worked examples was re-derived (Appendix 4.A), including the two in
v2 §3.4, which still hold on the D43 build. v2 §3.9 had no per-pass stream for ×; Section 4.6.4 supplies one
from a reduced-width build of the same generator.

**Inconsistencies found between documents and code.**

1. *DECISION-LOG D43, table of the five lookups.* The "Flags" column lists `IgnoreLigatures, IgnoreMarks` only
   for MUL_FILL_A0 and leaves MUL_READ blank. The code (`emit_mul_read` sets `LOOKUP_FLAG_GRID_VIEW`) and the
   compiled font (lookup flag 12) give MUL_READ the same view. v2 §3.3 and §3.9 are correct.
2. *Build statistics.* `build_font.py` does not measure `longest_backtrack` and `longest_context`; it writes the
   formulas max(W+3, N+4) and max(W+4, N+5). For the shipped widths the backtrack value (172) is right, but
   the longest context is W+3 + 1 + 1 = 174 (FETCH_A's overflow rule has a one-glyph lookahead), not 173. The
   formula also predates D43: it ignores MUL_READ's 2N+2 backtrack, so for a build with 2N+2 > W+3 it
   under-reports (N = 3, W = 4: reported 7, measured 8). v2 §5 inherited the 173; corrected there to 174 with
   this explanation. The code-side fix (measure instead of a formula) is open.
3. *Chapter 6 §6.3.3* says "internal state glyphs are drawn as visible '?' boxes [D31]". D31 recorded that idea
   as adopted, but v1 §4 states the opposite invariant ("every internal glyph is zero-width and blank ... this
   is also why a '?' box was not built"), and the code draws every hidden state empty with zero advance
   (`add_hidden_state`). "?" exists only as the test harness's display string `DISPLAY_UNFINISHED`. Fixed in
   Chapter 6.
4. *Chapter 6 §6.1 row 24* (old HarfBuzz reverses RTL-script runs) describes the pre-D41 state ("Strict shows
   `=12+3=` as `42=12+3=`; Regular shows no result"). D41 measured that forward expressions show no result and
   backwards-typed ones compute in both fonts, and fixed Strict, which now never computes in RTL-script runs.
   Fixed in Chapter 6 (row 24 and §6.4.3).
5. *Chapter 2 §2.2 table, "Role in GlyphCalc"* names the theory-track lookups (BVAL, INS, FETCHB, ADD) and says
   Type 3 is "not used by the constructions". The shipped font has no lookups with those names and uses
   Type 3 (CLOSURE) and Type 1 (BEADS and nested bodies). This is correct for research/05 but not for the
   shipped font. Fixed: the table now describes the shipped fonts and names the theory-track predecessors.
6. *Chapter 3 §3.8 and its status table* describe the soroban grid as 7 passes, ≈ 880 + 20W glyphs, aborting
   from W ≈ 24. Those are the figures of the superseded 7-pass prototype (D30). The shipped grid is D43: 5 Type 8 passes, 702 added glyphs, within every
   measured budget for N = 2 … 24. Chapter 3's placeholder `[[v2: soroban-grid width limit, pass count and
   glyph count in the shipped font]]` can now be filled: N = 20, 5 passes, 2,239 glyphs in the whole font.
   Fixed: Chapter 3 now lists the prototype and the shipped grid as separate rows.
7. *Outline, Chapter 4 bullets* named the theory adder and the 7-pass grid; updated in this pass to the
   shipped constructions.
8. *Module docstring of `gsub_program.py`.* Its pipeline list numbers the grid lookups 7a to 7e and then LOCAL
   7, RIPPLE 8, which does not match the LookupList (`constants.TOP_LEVEL_LOOKUPS`: grid 7 to 11, LOCAL 12);
   its TAG line does not mention the D42 sign guard (the function docstring and the rules do); it omits BEADS.
   Cosmetic.

9. *Coverage wording.* Chapter 5 §5.2.12 and §5.5 threat 6, Chapter 8 §8.1 row 8 and §8.3.2, and v2 §10 and §11
   said "coverage is 85.7%, and the unobserved 14.3% is unexplained". D44 (baaa2ad) superseded this: 1,486
   provably unreachable mappings and 100% reachable coverage. Resolved: all of them now give the D44 figures.

10. *Status labels.* Chapter 1 §1.7 said the five labels of Chapter 3 "are used unchanged in every chapter",
    while this chapter used a sixth, ARGUED. Resolved: ARGUED is kept, defined once in Chapter 3's label list,
    and Chapter 1 §1.7 now says six labels.

11. *Why W = 169.* v2 §5 ("This ratio is what limits W: it is the reason for 169") and v2 §9 ("W = 169 is a
    CoreText growth limit") read as if the growth cap binds at 169. D36 derives 169 from the research/06
    budget, which assumed v1's 3N+4 growth; with rods `1+1=` is at 43.5×, inside the 64× target. Section
    4.5.9, Chapter 3 §3.7 and Chapter 6 now say that 169 is a chosen width inside the measured limits.

12. *21.9× for products.* v2 §5 says "D43 gives at most 21.9× for any product"; D43 says the worst × in the
    CoreText report is `1*2=` at 21.25× and that 21.9× was the prototype's CoreText worst. Chapter 6 follows
    D43.

**Observation, not an inconsistency.** In Strict, the sentinel `=` can be the guarded `=` of a preceding
expression: `1+1=2+2=` shows `1+1=2+2=4` and `8/2=9/3=` shows `8/2=9/3=3` (Regular shows nothing for both).
Each shown result is the correct value of the expression after the sentinel, so this is not a wrong answer
under the D33 and D37 definitions. Whether the whole line misleads a reader is a red-team question; RT1's case
list has no line of this shape.

**Items to strengthen before submission.**

- Claims 4.2 to 4.4 and the ÷ correctness are sketches. A full write-up should state the invariant per rod as
  an induction over Type 8 processing order, including the glyph that follows the expression.
- Layout safety (4.9.3) is argued per lookup. A proof over all lines would need an argument about which glyph
  sequences can precede a valid A; the guard rules make this a finite case analysis that has not been written.
- The fail-closed argument (4.10.2) depends on the engine semantics of Chapter 3 §3.5; it should be restated
  as a lemma with those semantics as explicit hypotheses.
- Section 4.11 waits for the syntax extensions `[[v2-syntax: being integrated]]`.
