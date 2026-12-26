# Chapter 4. Constructions

This chapter describes how the font computes. It covers the front end that recognises an expression, the rods for
+ and −, the multiplication grid, one-digit division, the back end that reveals the result, the guards and the
fail-closed design. Sections 4.12 to 4.16 add the v3 constructions: tiered rods, the `=?` mark, division by two and three
digits in a raster grid, GSUB compaction and subtable order. Each construction comes with a worked example and its
measured cost.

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

`[measured RC, §4.A]` marks a stream or output measured the same way on the **v2.0 release candidate**: the
fonts in `glyphcalc/fonts/` on `main` at 26f049f (D52, D53, after the RT4 fixes D49 to D51), with the same
uharfbuzz build. Sections 4.3, 4.11 and the guard table of Section 4.9.2 use the release candidate; the
× and ÷ streams of Sections 4.6.4 and 4.7.2 were re-measured on it and are unchanged.

`[measured v3.2, §4.A]` marks a stream or a count measured the same way on the **released v3.2 fonts**: `glyphcalc/fonts/GlyphCalc-Regular.ttf`
(Version 3.200) on `main` at 9158fcb (tag `v3.2`), shaped with uharfbuzz 0.57.0 (HarfBuzz 15.0.0), with the glyph names
read from `glyphcalc/build/GlyphCalc-Regular.glyphids.json` (Section 4.15.5). Sections 4.3.1 and 4.12 to 4.16 use it.
A number without a mark in those sections comes from the source named beside it.

Status labels are those of Chapter 3:

- **PROVEN**: a proof or a complete proof sketch is given, under the model of Chapter 3.
- **VERIFIED-EMPIRICALLY**: built, shaped with an engine, and checked against big-integer arithmetic.
- **CONSTRUCTED**: an explicit construction on paper, not built.
- **CONJECTURED**: believed, with an argument, but no proof.

It also uses the sixth label, **ARGUED**, defined at the head of Chapter 3: a claim that depends on documented
or measured engine behaviour, not on the abstract model alone, supported by argument and tests but not by a
proof. Here it is used for the layout-safety, column-locality and fail-closed claims, whose arguments run over
the engine semantics of Chapter 3 §3.5 (SOURCED from HarfBuzz code and VERIFIED by trace).

Counts in Sections 4.2 to 4.10 that carry no other mark are for the build at 80d0e45 (D43). The release
candidate replaced the two-operand + and − front end and fetch passes of Section 4.5 by the chain mechanism of
Section 4.11 (D52, D53), and added the RT4 fixes (D49 to D51). Its totals, from
`glyphcalc/build/GlyphCalc-Regular.stats.json` and checked against the compiled font: **3,109 glyphs, 135
lookups (26 top-level: 23 under `rlig`, plus BEADS under `ss01` and CAPS_LOWER and CAPS_UPPER under the
small-caps features), 639 subtables, 1,766 rules, GSUB 169,202 bytes, WOFF2 35,416 bytes** (Strict: 642
subtables, 1,769 rules, GSUB 169,642 bytes, WOFF2 35,448 bytes) [D54; stats; v2 §5]. Section 4.3 gives them
per lookup. These are the totals of **v2.0**, confirmed by D54's full run.

**What changed after v2.0.** The released fonts are v3.2 (D56 to D63). Regular has **4,126 glyphs, 164 lookups (54
top-level), 1,990 subtables, 3,582 rules, GSUB 317,464 bytes, TTF 491,696 bytes and WOFF2 59,832 bytes** (Strict: 1,991
subtables, 3,585 rules, GSUB 320,470 bytes, WOFF2 60,100 bytes) [stats; docs/releases/v3.2.md]. Section 4.3.1 gives them
per lookup and by release. Sections 4.5 to 4.11 describe the engine as it was in v2.0 and v2.1. Four things changed in it
and have their own sections: the + and − frame (4.12), the `=` mark (4.13), division by two and three digits (4.14), and the
shape of the GSUB itself (4.15, 4.16). Where an earlier section states a number that these sections changed, the earlier
number belongs to the release named beside it.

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

Since v3.0 the same three tools are used more widely. The short frame of Section 4.12 is the rod tool with a variable length. The division grid of Section 4.14 is the view tool in two dimensions, as the multiplier grid is. Sections 4.15 and 4.16 are not new tools but the way the font's tables are arranged, which decides whether it fits in the engines' limits and how fast it runs.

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
| `eqDone`; `hs…`; `res…` | `=` of a sealed expression; sealed hidden glyph; visible result glyph | `=`; nothing (since D51: a pending block ▮, see below); the underlined result | SEAL; SEAL; SEAL and REVEAL |

Two facts about this table matter for safety (Section 4.10). Every tag and confirmed glyph left of the result
draws exactly the character it replaces, with the same advance. Every inserted glyph (the padding and grid
cells left of `=`, everything after `=`) is empty and zero-width until it becomes a `res…` glyph [code: `glyph_inventory.add_hidden_state`, `add_grid_cell`; v1 §4,
invariant "every internal glyph is zero-width and blank"]. The release candidate has one exception, made on
purpose by D51: the 14 sealed glyphs `hs0`…`hs9`, `hsMinus`, `hsRem`, `hsErr` and `hsPoint` draw a solid
underlined block at digit width, so that a reveal cut short on HarfBuzz 15.2 or newer shows blocks and not a
shorter number (Section 4.10). `test_invariants` holds them as an explicit allow-list of the zero-advance
invariant [D51; RT5-B B6 for the count of 14]. At v3.2 the family has 32 glyphs: these 14, the 16 sealed decimal-division
glyphs `hsBar1` to `hsBar8` and `hsDivPt1` to `hsDivPt8` (D55), and the sealed barred 0 and 9 of the grid (D58) [code:
`test_invariants.pending_glyphs`; glyphcalc/README.md].

In the release candidate the + and − rows of this table (`aP`, `baV`, `bsV`, `stopA`, `slotA`, `bA…`, `s…`,
`sd…`, `dx…`) no longer exist; the chain families that replace them are listed in Section 4.11.2.

GDEF classes in the shipped font [measured, §4.A]: 2,046 base glyphs, 61 ligatures (`baV`, `bsV`, `bq`,
`bx*`) and 131 marks (the combining-mark glyph, the 30 blank cells `xbMb`, `xbMt`, `xbT`, and the 100
carry-save body cells `xsR`), plus `.notdef`: 2,239 glyphs. Release candidate [measured RC, §4.A]: 2,627 base
glyphs, 53 ligatures (the 40 row heads `bx{L,M,T,U}*`, the 10 hidden chain digits `dH*`, `ptH`, `padH` and
`bq`), the same 131 marks, and one unclassified glyph: 2,812 glyphs (the pre-D54 count; D54 adds 297 inert glyphs, 3,109 in all).

---

## 4.3 The pipeline

The release candidate has 26 top-level lookups, each wrapped in a Type 7 Extension lookup [D8]. Twenty-three
are registered under `rlig` only [D25]. Three are display lookups, outside `rlig`: BEADS, which only changes
how finished digits are drawn, under `ss01` [D39], and CAPS_LOWER (under `smcp`, `pcap`) and CAPS_UPPER (under
`c2sc`, `c2pc`), which touch letters only and keep synthesized small caps from splitting the run [D49, C-2].
All run in one stage in LookupList order (hypothesis H7 of Chapter 3), so every lookup is one pass over the
whole line, and every pass runs over every expression on the line. A pass that has nothing to do for an
operator costs that operator only coverage misses [research/06 §2.2].

The table gives, for each lookup, the values measured in the release-candidate Regular font [measured RC,
§4.A] and the rule counts from `build/GlyphCalc-Regular.stats.json`, which agree with the compiled font except
for the three display lookups (the stats file counts one rule per subtable; the compiled tables hold 10, 26
and 26 mappings). "Reach" is the longest backtrack (B) or lookahead (F) of any rule, in glyphs of the lookup's
view. R = 169 is the number of value rods of a + / − chain (Section 4.11). Strict differs only in CONFIRM (80
rules and subtables).

| # | Lookup | Type | Flag | Rules | Subtables | Reach | Operators | Job |
|---|---|---|---|---|---|---|---|---|
| 0 | GLUE | 6 | – | 1 | 1 | B 1 | all | identity match on every adjacent pair of covered glyphs (D26) |
| 1 | TAG | 8 | – | 80 | 80 | B 3, F 9 | all | right guard (written answers, D42, D50); tag `=`; tag + / − operands by index t from the right, points, signs and operators; tag B of ×, the divisor, A of × and ÷ |
| 2 | CONFIRM | 6 | – | 77 | 77 | B 2, F 1 | all | left boundary; revert malformed chains; term signs; hyphen guard; × row kinds |
| 3 | PAD_OPERANDS | 6 + 2 | – | 36 | 1 | B 9 | +, − | pad each operand's fraction to F = 8 glyphs (a virtual point for an integer) |
| 4 | PAD | 2 | – | 252 | 1 | – | all | insert × and ÷ padding, the chain frame, grid rows, ÷ slots |
| 5 | COPY_A | 6 | – | 10 | 10 | B 23 = N+3 | ÷ | slot reads its A digit |
| 6 to 9 | FETCH_1 to FETCH_4 | 8 | IgnoreLigatures | 29 each | 29 each | B 172 to 175 = R+t+2, F 1 | +, − | rod k adds digit k of operand t to its signed sum; then operand t is hidden |
| 10 | NORMALIZE | 8 | – | 31 | 31 | F 1 | +, − | signed column sum and carry to signed digit and carry; unused rods to `bq` |
| 11 | MUL_FILL_A0 | 8 | IgnoreLigatures IgnoreMarks | 10 | 10 | B 22 = N+2 | × | row 0 reads A |
| 12 | MUL_FILL_A | 8 | – | 10 | 10 | F 22 = N+2 | × | other rows copy A from the row to the right |
| 13 | MUL_CSA | 8 | – | 101 | 101 | F 22 = N+2 | × | carry-save accumulation |
| 14 | MUL_CARRY | 8 | – | 21 | 21 | F 1 | × | carry ripple along the top row |
| 15 | MUL_READ | 8 | IgnoreLigatures IgnoreMarks | 13 | 13 | B 42 = 2N+2 | × | product rod c reads column c |
| 16 | LOCAL | 6 | – | 60 | 1 | B 1 | +, −, ÷ | sign of a chain result; remainder transducer |
| 17 | RIPPLE | 8 | – | 14 | 14 | F 1 | +, − | magnitude with borrow; the point passes the borrow |
| 18 | REMAINDER | 6 + 2 | – | 2 | 2 | F 1 | ÷ | append `r` and the remainder |
| 19 | ZEROS | 6 | – | 14 | 14 | B 1, F 2 | all | leading zeros; minus sign; overflow to `dead`; normalise to `h…`, `hPoint` |
| 20 | SEAL | 6 | IgnoreLigatures | 3 | 3 | B 1, F 1 | all | last forward pass: seal each result from its `=`; last glyph visible |
| 21 | REVEAL | 8 | – | 2 | 2 | F 1 | all | uncover sealed glyphs right to left; re-hide the sealed glyphs of a cut seal (D51) |
| 22 | BEADS | 1 | – (`ss01`) | 1 | 1 | – | all | draw result digits as soroban rods (display only) |
| 23 | CAPS_LOWER | 1 | – (`smcp`, `pcap`) | 1 | 1 | – | letters | a–z to A–Z (display only, D49) |
| 24 | CAPS_UPPER | 1 | – (`c2sc`, `c2pc`) | 1 | 1 | – | letters | A–Z to themselves (display only, D49) |
| 25 | CLOSURE | 3 | – | 1 | 1 | – | – | no-op in shaping; keeps subsetters from dropping glyphs |

Totals: 135 lookups (26 top-level, the other 109 nested Type 1 and Type 2 bodies), 639 subtables, 1,766
rules, GSUB 169,202 bytes [stats; D54]. Nesting depth is 1 [measured RC, §4.A]: the forward chain passes
(GLUE, CONFIRM, PAD_OPERANDS, COPY_A, LOCAL, REMAINDER, ZEROS, SEAL) call nested Type 1 or Type 2 lookups, and
those call nothing. Type 8 lookups cannot call nested lookups at all [Chapter 2 §2.2]. The longest backtrack
is FETCH_4's 175 glyphs (`build/*.stats.json` writes 174 and 175 for "longest backtrack" and "longest
context" from a formula; see the author notes).

At 80d0e45 (D43) the pipeline had 20 top-level lookups: GLUE, TAG (36 rules), CONFIRM (34), PAD (253),
COPY_A, FETCH_B (Type 8, no flag, B 171 = W+2), FETCH_A (Type 8, IgnoreLigatures, B 172 = W+3), the five
MUL_* lookups as above, LOCAL (57), RIPPLE (13), REMAINDER, ZEROS (12), SEAL, REVEAL (1 rule), BEADS and
CLOSURE; 97 lookups, 400 subtables, 1,442 rules, GSUB 127,548 bytes [v2 §5; D43]. Section 4.5 describes that
build's + and − passes.

Which lookups act on which operator in the release candidate [measured RC, §4.A, the streams of Section 4.11.6
and of Sections 4.6.4 and 4.7.2; the counts are for a result of more than one glyph, otherwise REVEAL has
nothing to do]:

| Operator | Lookups that rewrite its glyphs, in order | Count |
|---|---|---|
| `+`, `−`, chain of 2 operands | GLUE, TAG, CONFIRM, PAD_OPERANDS, PAD, FETCH_1, FETCH_2, FETCH_3, NORMALIZE, LOCAL, RIPPLE, ZEROS, SEAL, REVEAL | 14 |
| chain of 3 or 4 operands | the same with FETCH_4 | 15 |
| `×` | GLUE, TAG, CONFIRM, PAD, MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_CARRY, MUL_READ, ZEROS, SEAL, REVEAL | 12 |
| `÷` | GLUE, TAG, CONFIRM, PAD, COPY_A, LOCAL, REMAINDER, ZEROS, SEAL, REVEAL | 10 |
| `÷0` | GLUE, TAG, CONFIRM, PAD, SEAL | 5 |

For a chain of n < 4 operands, FETCH_{n+1} finds no operand and only marks every rod exhausted (Section
4.11.4); for n = 4 the rods are left live and NORMALIZE accepts both states. GLUE rewrites nothing visible: it
replaces each glyph by itself through a nested call, which only marks the pair unsafe-to-break [D26]. The counts
include it because it is a pass that matches.

**Why this order.** Three constraints fix it.

1. TAG must run before CONFIRM because the right guard has to see the expression to the right of an `=` in
   its tagged form, and that needs a right-to-left pass; the left boundary needs a left-to-right pass.
2. PAD_OPERANDS and PAD insert after validation, so only valid expressions grow. This keeps malformed text
   untouched and the CoreText growth bounded [D29]. PAD_OPERANDS comes first because the fetch distance of
   Section 4.11 assumes every operand already ends in exactly F fraction glyphs.
3. SEAL is the **last forward pass** and REVEAL is the only later pass that can make a digit visible. This is
   the fail-closed rule (Section 4.10). Every computing pass sits before SEAL. The five MUL_* lookups are
   Type 8 and could sit anywhere between PAD and SEAL; they come after the chain passes (after FETCH_A at
   80d0e45) [research/v2-multiply §2].

**Lineage.** v1 had 13 top-level lookups and padded both operands of + and − to N = 20 [v1 §3]. v2 replaced
COPY_B by FETCH_B and FETCH_A (D36), added BEADS (D39) and the five MUL_* lookups (D43), and removed the v1
one-digit multiplier with its 10 nested MB_* lookups, so the total went down from 117 (v1) and 102 (before
D43) to 97 [v2 §3.3, §5]. After the first red-team round, D49 added CAPS_LOWER and CAPS_UPPER and D51 a
second REVEAL rule. The syntax extensions (D52, D53) replaced FETCH_B and FETCH_A by PAD_OPERANDS, FETCH_1 to
FETCH_4 and NORMALIZE: 26 top-level lookups and 135 in all [D53; v2 §5].

### 4.3.1 The pipeline at v3.2

The table above is the v2.0 release candidate. The released v3.2 font (Version 3.200, tag `v3.2`, commit 9158fcb) has **54
top-level lookups**: 48 under `rlig`, BEADS under `ss01`, three under `ss02` (KDIV_FORM, REMFORM_JOIN, REMFORM_SPLIT), and
CAPS_LOWER and CAPS_UPPER under the small-caps features. It has 164 lookups in all and 1,990 subtables (Strict 1,991).
The 48 `rlig` lookups, in order, with the rule counts of `glyphcalc/build/GlyphCalc-Regular.stats.json` and the type, flag
and subtable counts read from the compiled `GlyphCalc-Regular.ttf` [measured v3.2, §4.A]. The rule and subtable counts
differ where compaction merged rules (Section 4.15). "Set" is a mark filtering set.

| # | Lookup | Type | Flag | Rules | Subtables | Job |
|---|---|---|---|---|---|---|
| 0 | GLUE | 6 | – | 1 | 1 | identity match on every adjacent pair (D26) |
| 1 | TAG | 8 | – | 90 | 89 | right guard; tag `=`, operands and operators; A and B of × and ÷ (B up to 3 digits) |
| 2 | CONFIRM | 6 | – | 100 | 24 | left boundary; revert malformed chains; term signs; hyphen guard; × row kinds; the divisor of a grid division |
| 3 | PAD_OPERANDS | 6 + 2 | – | 56 | 2 | pad each + / − operand to F = 8 fraction glyphs; calls KDIV_UNPAD_A for a grid division |
| 4 | PAD | 2 | – | 290 | 1 | padding; **the short frame of R1 = 29 rods**; × rows; division slots and rods |
| 5 | COPY_A | 6 | – | 10 | 10 | one-digit ÷: slot reads its A digit |
| 6 to 9 | FETCH_1 to FETCH_4 | 8 | IgnoreLigatures | 29 each | 24 each | short tier, distance R1 + t + 2 = 32 to 35; hides operand t |
| 10 | EXPAND | 2 | – | 1 | 1 | `ovf1` becomes 140 long slots (Section 4.12) |
| 11 | UNHIDE | 1 | – | 1 | 1 | hidden operands become readable again |
| 12 to 15 | FETCH_1L to FETCH_4L | 8 | IgnoreLigatures | 25 each | 22 each | long tier, the v2.1 distances R + t + 2 = 172 to 175 |
| 16 | NORMALIZE | 8 | – | 31 | 16 | signed column sum and carry to digit and carry, both rod families |
| 17 to 21 | MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_CARRY, MUL_READ | 8 | as in Section 4.6 | 10, 10, 101, 21, 13 | 10, 10, 101, 21, 12 | × grid, unchanged since v2.0 |
| 22 to 39 | KDIV_COPY to KDIV_FREAD (18 lookups) | 8 (EXPAND: 2) | IgnoreMarks (FILL_B); IgnoreLigatures + set (QREAD to FREAD) | 1,388 | 1,369 | the division grid (Section 4.14) |
| 40 | LOCAL | 6 | – | 60 | 1 | sign of a chain result; one-digit remainder transducer |
| 41 | RIPPLE | 8 | – | 14 | 8 | magnitude with borrow |
| 42 | REMAINDER | 6 + 2 | – | 2 | 1 | one-digit ÷: append `r` and the remainder |
| 43 | ZEROS | 6 | – | 21 | 7 | leading zeros; minus sign; overflow to `dead`; rods to hidden digits |
| 44 | SEAL | 6 | IgnoreLigatures | 3 | 1 | **last forward pass**: seal each result from its `=` |
| 45 | REVEAL | 8 | – | 2 | 2 | uncover sealed glyphs right to left |
| 46 | REVEAL_EQ | 8 | IgnoreLigatures | 1 | 1 | sealed `=` next to a visible result becomes plain `=` (Section 4.13) |
| 47 | CLOSURE | 3 | – | 1 | 1 | no-op in shaping |

The table does not give reach, because compaction moved rules into class-based subtables. The stats file gives the longest
backtrack, 175, and the longest context, 176; since v3.0 both are measured on the compiled rules. Before v3.0 a formula in
`build_font.py` gave 174 and 175, which is the discrepancy that the author notes of this chapter list [glyphcalc/README.md;
stats `longest_backtrack`, `longest_context`].

**Growth by release (Regular, from the sources named in the last column).** "Top" is the number of top-level lookups.

| Release | Glyphs | Lookups (top) | Subtables | GSUB bytes | WOFF2 bytes | Source |
|---|---|---|---|---|---|---|
| v2.0 (D54 build) | 3,109 | 135 (26) | 639 | 169,202 | 35,416 | D54; stats; v2 §5 |
| v2.1 | 3,166 | 137 | not stated in the sources read | 170,848 | 36,240 | D56 "before" |
| v3.0 candidate, tiers + `=?` | 3,409 | 144 (35) | 744 | 189,272 | 39,336 | D58 "before" |
| v3.0 (tag) | 4,005 | 163 (54) | 2,042 | 303,168 | 58,592 | D62 "before" |
| v3.1 | 4,126 | 164 (54) | 1,990 | 317,464 | 59,720 | D62 |
| **v3.2** | **4,126** | **164 (54)** | **1,990** | **317,464** | **59,832** | D63 |

The "v3.0 candidate" row is D58's "before" state, which D58 gives as 3,409 glyphs and 744 subtables. The v3.0 candidate and
the v3.0 tag differ by the division grid and by name strings; D58 states the grid's cost as +595 glyphs (to D58's 4,004; the compiled v3.0 tag has 4,005), +19 top-level
lookups, 744 to 2,042 subtables, +113.9 KB of GSUB and +18.8 KB of WOFF2. A TTF is 491,696 bytes in v3.2 (Regular), 494,740
(Strict), 492,264 (LCD) [docs/releases/v3.2.md].

**The totals to confirm after D54.** The chapter outline (`thesis/00-outline.md`) listed the release-candidate totals as
"to confirm after D54". They are confirmed: 3,109 glyphs, 135 lookups (26 top-level), 639 subtables, 1,766
rules, GSUB 169,202 bytes and WOFF2 35,416 bytes are the D54 build, which the orchestrator's full run on `5d98de4` verified
(ALL GREEN) [D54; Section 4.11.8]. They are the totals of **v2.0**. This chapter now states v3.2 numbers for everything that
changed afterwards and marks the older ones with the release. The frame, for the same reason, is stated by release: the
D36 adder's W + 1 = 170 rods (v1 and the 80d0e45 build, Section 4.5.9), the chain frame of R = W + F + 1 = 169 rods with
W = 160 integer digits and F = 8 (v2.0 and v2.1, Section 4.11), and from v3.0 a **short frame of R1 = 29 rods** with the
169-rod frame as the long tier (Section 4.12).

Which lookups act on which operator in v3.2 (derived by reading the pass-by-pass streams of Sections 4.12.5 and 4.14.8
[measured v3.2, §4.A]; for 1+1 the lookups after UNHIDE only re-hide operands):

| Operator | What runs besides GLUE, TAG, CONFIRM, PAD, ZEROS, SEAL, REVEAL, REVEAL_EQ |
|---|---|
| `+`, `−` (chains) | PAD_OPERANDS, FETCH_1 to FETCH_4, [EXPAND], UNHIDE, FETCH_1L to FETCH_4L, NORMALIZE, LOCAL, RIPPLE |
| `×` | the five MUL passes |
| `÷` by one digit | COPY_A, LOCAL, REMAINDER |
| `÷` by 2 or 3 digits | PAD_OPERANDS (KDIV_UNPAD_A), KDIV_COPY to KDIV_FREAD |
| `÷0` | nothing more: PAD inserts `hErr` instead of slots (Section 4.7.2) |

---

## 4.4 The front end: GLUE, TAG, CONFIRM, PAD

Scope of this section. GLUE and the × and ÷ rules below are those of the release candidate. The + and −
rules of TAG, CONFIRM and PAD described here (position-free `aP`/`bT` tags, `baV`/`bsV`, `eqA`/`eqS` with
W+1 rods) are those of 80d0e45; in the release candidate + and − operands are tagged by their index in a
chain and padded by PAD_OPERANDS (Section 4.11.1). The guard rules gained the RT4 fixes of D50 and the chain
rules of D52; Section 4.9 gives the current set.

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

One Type 2 lookup with 253 rules performs every insertion [code: `emit_pad`]. In the release candidate it has
252: the two rows for `eqA` and `eqS` are replaced by one, `eqC` → `eqC sgnSlot stopC slotC×R` (R = 169, so
171 glyphs inserted), and the fraction padding of + and − operands is done before it by PAD_OPERANDS
(Section 4.11.1) [measured RC, §4.A; stats]. The table is the 80d0e45 version:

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
for the CoreText growth cap (Section 4.10.2, item 4). In the release candidate PAD_OPERANDS also inserts
(F+1 glyphs at most per operand), and it too runs before SEAL.

---

## 4.5 Addition and subtraction: rods at constant distance (D36)

**Status of this section.** It describes the two-operand rod adder and subtractor of D36 as built at 80d0e45,
with FETCH_B and FETCH_A, and all its streams were measured on that build. The release candidate no longer
contains these two lookups: D53 replaced them by one fetch pass per chain operand (Section 4.11), which reads
at distance R+t+2 instead of W+2 and W+3. The section is kept because the release-candidate mechanism is the
same idea one step further: Lemma 4.7 of Section 4.11 is Lemma 4.1 with every operand already read hidden,
and the sign-magnitude back end (LOCAL, RIPPLE, Claim 4.4) and the overflow rule carry over almost unchanged.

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
and hb-shape 14.2.1 gave identical streams on 69 random 1 to 169-digit sums [D36]; on main at 80d0e45 the
HarfBuzz 15 suites gave 267,574 / 267,574 lines in Regular, 0 aborts [D43; v2 §10]. These numbers are for the
D36 mechanism. The release candidate's + and − are the chain mechanism of Section 4.11, whose suite numbers
are in Section 4.11.8 and Chapter 5.

*Update for v3.0.* The 169-rod frame of this section (and of Section 4.11, where R = W + F + 1 = 169 with W = 160) is paid
only by expressions with an operand of more than 20 integer digits. Every other expression has R1 = 29 rods, and `1+1=` is
53 glyphs (13.25 times) instead of 193 (Section 4.12).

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
20 nines gives all 40 digits [measured, §4.A; D43]. On the release candidate the per-pass streams of `12*34=`
(N = 20) are identical to these; only the lookup numbering moved (the chain passes now sit between PAD and
the grid, and leave a × line untouched) [measured RC, §4.A].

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

*Status at v2.1 (D55).* This section describes the remainder transducer, which v1 and v2.0 showed as `17÷5=3r2`. It is still the computing part of v2.1. What changed is the end of the pass: REMAINDER now calls REM_INSERT (Type 2), which writes the point and the exact fraction, repetend barred, in one substitution (the fraction depends only on the divisor and the final remainder, 36 pairs with r ≠ 0), and the stylistic set `ss02` restores `hRem h{r}` with two lookups, REMFORM_JOIN (Type 4) and REMFORM_SPLIT (Type 2), that run on hidden glyphs before SEAL. They must not run later: a Type 4 ligature that touches visible glyphs is not abort-atomic on HarfBuzz 12 and newer (D55a, Chapter 6 §6.3.5; MEASURED, not PROVEN). The worked example below is the v2.0 form; in v2.1 `17÷5=` shows `3.4` and `22÷7=` shows `3.1̅4̅2̅8̅5̅7̅`. The bounded-fraction fact (at most 3 digits before the repeat, a repetend of at most 6) is elementary and PROVEN; the v2.1 measurements are in `docs/versions/v2.1.md` (orchestrator's full run ALL GREEN). *Status at v3.1:* a divisor of two or three digits no longer reaches this path; it is computed by the grid of Section 4.14, and only a one-digit divisor uses the transducer.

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

The `17÷5=` streams were re-measured on the release candidate and are identical, pass for pass [measured RC,
§4.A]. Exact decimal quotients, with the repeating part (the repetend) marked by a bar, are the v2.1
extension (D55, shipped in v2.1; Chapter 8 §8.5); nothing of it is in the v2.0 release candidate.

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

In the release candidate the + and − rules read the chain states instead: a leading zero after `bq` is blanked
only when a digit (not the point) follows it, so the one zero before the point stays; the point state becomes
`hPoint`; the minus goes on the blank rod (or the blanked zero) left of the first digit shown, and the sign
slot guarantees that such a rod exists. ZEROS has 14 rules [code: `emit_zeros`; stats; Section 4.11.5].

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

**Release candidate: pending blocks and the re-hide rule (D51).** The sealed glyphs `hs…` now draw a solid
underlined block at digit width (Section 4.2), and REVEAL has a second rule:

```
REVEAL  rsub @SEALED_DIGIT' @HIDDEN_FINAL     by [h…];                    # hs… before an unsealed h… -> h…
```

It fires only when SEAL was cut inside an expression, so that the last sealed glyph has a hidden, unsealed
right neighbour: on HarfBuzz 12.0 to 15.1 after an abort, and on 11.x and earlier after a refused nested call.
The ripple then re-hides the whole sealed prefix and the expression shows nothing, as before D51. On
HarfBuzz 15.2 and newer no lookup runs after an abort, REVEAL included, so the blocks of a cut SEAL or REVEAL
stay visible: a pending result, not a number [D51; code: `emit_reveal`]. Without the rule, blocks stayed on
2.6.4 (1,320 shapings) and 14.2.1 (5,239) of the D51 sweep [D51]. Section 4.10 gives the argument.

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

Release-candidate additions [D50, D52]:

- **A space run after an operator is no boundary (D50, A1).** An operator, a look-alike operator or dash,
  `√ ∛ ∜ ± ∓ ′ ″ ‴ ° ‰`, or `x`/`X` after a digit, an operator or a space run blocks A across any run of spaces
  that follows it, in both fonts: `10 - 3+2=` and `- 5+3=` show nothing. `=` does not block, so `1+1= 2+2=`
  still computes both.
- **Look-alikes and foreign digits are covered (D50, A4/A9).** 162 glyphs in the raw-text block (look-alike
  operators, dashes, currency, `≠`, roots, primes, mathematical, super- and subscript, Arabic-Indic, Devanagari
  and circled digits) keep these characters in the run, where they are bad predecessors and never compute.
- **Strict sentinel (D50, A8).** In Strict, an `=` directly after a digit is not a start marker, so
  `1+1=2+2=` and `8/2=9/3=` show nothing there (at 80d0e45 Strict showed `4` and `3`).
- **Signed chains (D52).** The leftmost element of a + / − chain may be a sign, and the sign itself must pass
  the boundary rule: `-3+5=` computes in Regular, `x-3+5=` and `--3+5=` do not, and a sign after spaces and an
  operator (`1 - -3+5=`) is invalid by the A1 rule.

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

The release candidate widens the written-answer part [D50 A3; D52]:

- `=` directly followed by **any visible glyph and then a digit** stays raw (`@GUARD_VISIBLE`): `2+2=?5`,
  `1+1=x2`;
- `=` directly followed by `[sign].digit` stays raw (`2+2=-.5`);
- across spaces, the sign and point set adds the dashes U+2010 to U+2015 and U+FE63, full-width `±`, and the
  currency signs, **unless a valid signed chain starts there**: the sign's own chain tag releases the guard, as
  an A tag does;
- `=` directly followed by a combining mark stays raw, and `≠ ≮ ≯` are their own glyphs (D50, A2).

Still computing, on purpose: `1+1=-x`, `2+2=-`, `1+1=)`, `2+2=?`, `7+5= ____` [D50]. The example lines of this
list (`2+2=?5`, `1+1=x2`, `2+2=-.5` as typed; `2+2=?` and `1+1=-x` computing in Regular) were checked on the
release candidate [measured RC, §4.A].

What counts as "the start of another valid expression" is an A tag, or in the release candidate the leftmost
tag of a chain (a sign or an operand-t digit). For + and − these tags carry no position and no width check,
so a well-formed but too-long + / − expression after `= ` still releases the guard; its own overflow then gives
it no result [D36; research/v2-syntax §2 item 4]. For × and ÷ an A of more than N digits is tagged `aO`, which
is in the guard class, so the guard holds [D36, D43].

Measured outcomes on the release candidate [measured RC, §4.A, whole line shaped with the full font, decoded
with `build/*.display.json`; no shaping aborted]. Lines start without a space, so Strict computes only after
an `=` or a space inside the line.

| Line | Regular shows | Strict shows | Why |
|---|---|---|---|
| `129+871=` | `129+871=1000` | `129+871=` | strict needs a space or `=` before A |
| `=129+871=` | `=129+871=` | `=129+871=1000` | loose: `=` is a bad predecessor; strict: `=` is the sentinel |
| ` 129+871=` | ` 129+871=1000` | ` 129+871=1000` | a space is a boundary in both |
| `x12+3=` | `x12+3=` | `x12+3=` | `x` is a bad predecessor |
| `1 000+1=` | `1 000+1=` | `1 000+1=` | a space after a digit is not a boundary |
| `2+2= 5` | `2+2= 5` | `2+2= 5` | right guard across a space |
| `1+1= 2+2=` | `1+1=2 2+2=4` | `1+1= 2+2=4` | the A tag of `2+2=` releases the guard (D35) |
| `1+1=2+2=` | `1+1=2+2=` | `1+1=2+2=` | first `=` guarded in both; Strict: `=` after a digit is not a sentinel (D50, A8) |
| `8/2=9/3=` | `8/2=9/3=` | `8/2=9/3=` | as `1+1=2+2=` |
| `3-5=-2` | `3-5=-2` | `3-5=-2` | signed answer guards `=` (D42) |
| `2+2=.5` | `2+2=.5` | `2+2=.5` | decimal answer guards `=` (D42) |
| `2+2=-` | `2+2=4-` | `2+2=-` | a sign with no digit does not guard (D42) |
| `1+1=)`, `7+5= ____` | `1+1=2)`, `7+5=12 ____` | as typed | no digit after the visible glyph (D50) |
| `2+2= -3+5=` | `2+2=4 -3+5=2` | `2+2= -3+5=2` | a valid signed chain after `= ` releases the guard (D52) |
| `1+1= -3+5=` | `1+1=2 -3+5=2` | `1+1= -3+5=2` | the same |
| `2+2= –3+5=` (en dash) | as typed | as typed | an en dash is no sign: the guard holds, and the dash blocks `3+5=` (D50, D52) |
| `1+1=-3+5=` | as typed | as typed | Regular: sign right after `=` guards; Strict: `=` after a digit is no sentinel (D52) |
| `2+2= 3*12=` | `2+2=4 3*12=36` | `2+2= 3*12=36` | × needs only A ≤ N to release the guard (D43) |
| `12×34= 56` | as typed | as typed | right guard |
| `3×4×5=`, `1.5×2=`, `-3×4=`, `2+3*4=` | as typed | as typed | no chains, decimals, signs or mixing with × and ÷ (D52) |
| `2+2=  1-` + 170 ones + `=` | `2+2=4  1-1…1=` | `2+2=  1-1…1=` | 80d0e45, not re-measured: a too-long + / − expression still releases the guard (D36) |
| `2+2= ` + 21 ones + `*2=` | as typed | as typed | 80d0e45, not re-measured: × with A > N is tagged `aO`, which guards |

The chain lines (`1+2+3=`, `-3+5=`, `1.5+2=`, the hyphen guard) are in Section 4.11.7.

At 80d0e45 two rows differed: in Strict, `1+1=2+2=` showed `4` after the second `=` and `8/2=9/3=` showed `3`,
because the guarded `=` of the first expression served as the sentinel of the second. Each displayed result was
the correct value of the expression after the sentinel, but the line read as a false equation; RT4-A reported it
as A8 and D50 removed it. `2+2= -3+5=` showed nothing in both fonts, because a sign was then a bad predecessor
of A.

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

**Refined for HarfBuzz 15.2 and newer (D51).** The first red-team round found that the property above, as
argued at 80d0e45, rested on an engine fact that changed in HarfBuzz 15.2: Type 8 lookups no longer run after
an abort (RT4-B F1; Chapter 6 §6.3.2). The release candidate promises a third outcome, on those versions only:

> Each expression shows exactly its correct result, nothing, or pending blocks (▮), possibly followed by the
> true last digits of its result. It never shows a number that is not its result. Blocks appear only when
> HarfBuzz 15.2 or newer stops shaping partway [D51].

The abort sweeps count a block outcome as PENDING, a form of no result; WRONG still means a number that is not
the result.

### 4.10.2 The argument. ARGUED

The argument uses four facts.

- **F1 (drawing).** Every glyph that replaces a typed character (tags, confirmed glyphs, `spG`, `spD`,
  `eqDone`) draws exactly that character with the same advance, and every inserted glyph other than `res…`
  (and `bead…`) is empty with zero advance: `pad` and the × grid cells left of `=`, the rods, slots and
  hidden results after it (Section 4.2). So the only way a line can show something that was not typed is
  through `res…` glyphs. In the release candidate there is one more visible inserted family, the 14 sealed
  glyphs `hs…`, which draw a block that no reader can take for a digit, a sign or a point (D51); `hs…` glyphs
  are written only by SEAL.
- **F2 (writers).** `res…` glyphs are written only by SEAL's END rule and by REVEAL. REVEAL writes `res…`
  only on a sealed glyph whose right neighbour is already `res…`. So every visible result block ends, on its
  right, with a glyph written by SEAL's END rule. BEADS only renames `res` digits.
- **F3 (END).** SEAL is a forward pass whose backtrack reads its own output. It writes END on a glyph only
  if every sealable glyph between the expression's `=` and that glyph was sealed earlier in the same pass, and
  no sealable glyph follows. So an expression has an END only if SEAL processed its whole result.
- **F4 (position).** SEAL is the last forward lookup in the LookupList. Every insertion (PAD_OPERANDS, PAD,
  REMAINDER) and every computing pass comes before it.

Now take each failure mode of Chapter 3 §3.5 and Chapter 6.

1. **HarfBuzz 12.0 to 15.1, budget abort.** After the abort no forward lookup runs, while Type 8 lookups do
   [research/01 §7.3]. If the abort happens before SEAL starts, no END exists anywhere (F3), so no `res`
   glyph is ever written (F2), and the Type 8 passes that still run write only hidden glyphs (F1). If the
   abort happens inside SEAL, everything before SEAL completed, so every expression whose result SEAL
   finished is exactly correct; the expression in which the abort lands has no END; expressions to its right
   were not reached. REVEAL then uncovers only the finished ones. This is the PARTIAL case of D37. In the
   release candidate the expression cut inside SEAL has visible `hs…` blocks and no END; REVEAL's second rule
   sees a sealed glyph before an unsealed hidden one and re-hides the sealed prefix right to left, so it too
   shows nothing (Section 4.8.2).
1b. **HarfBuzz 15.2 and newer, budget abort (D51).** After the abort no lookup runs at all: HarfBuzz checks
   `buffer->successful` in `apply_backward`, in the stage loop and between the nested lookup records of one
   rule [D51, orchestrator check of the 14.2.1 and 15.2.0 sources]. If the abort lands before SEAL, no `hs…`
   or `res…` glyph exists and the line shows its typed text. If it lands inside SEAL, the expressions SEAL
   finished show their END digit and blocks; the one cut shows blocks only. If it lands inside REVEAL, an
   expression shows blocks followed by the true trailing glyphs of its result, which REVEAL uncovered right to
   left. No rule can repair this afterwards, because nothing runs. So the 80d0e45 font, whose sealed glyphs
   were empty, showed the true tail alone, a shorter and wrong-looking number (`129+871=000`); with blocks, the
   tail is preceded by one block per hidden glyph. REVEAL works right to left, so the minus of a negative
   result, its leftmost glyph, is still under a block whenever any block is shown, and no cut shows a
   misleading sign. A point can be uncovered before the integer digits, so forms such as `▮.5` occur; RT5-B
   judged them cosmetic under this policy (B4).
2. **HarfBuzz 11.x and earlier, nested-call budget.** There is no abort; an exhausted nested call is refused
   silently and shaping continues [research/01 §0 finding H; D38]. The remaining budget never increases, so
   once one call is refused, every later call in the run is refused. SEAL uses one nested call per sealed
   glyph, so an END is written only if every nested call made before it, in every earlier pass and over the
   whole line, succeeded. Type 8 lookups and the top-level Type 2 PAD are not charged and always complete. So
   an expression with an END was computed exactly as with an unlimited budget.
3. **HarfBuzz 2.x output-length cap** (max(32·len, 8,192) glyphs). Measured: a line of many short sums that
   exceeds it shows no result on the whole line, never a wrong digit [D38; v2 §4].
4. **CoreText growth cap.** If the glyph count exceeds 128 times the input length at any stage, every later
   lookup is skipped [D29]. The count grows only in PAD and REMAINDER (and PAD_OPERANDS), all before SEAL
   (F4), so SEAL is skipped and nothing is shown. The cap is not reached by any shipped expression: the worst
   was `1+1=` at 43.5× at 80d0e45 [v2 §5] and is `1+1=` at 48.25× (193 glyphs; Strict `=1+1=` 38.8×) in the
   release candidate [report: coretext-Regular.json, coretext-Strict.json; D53].
5. **Display feature.** BEADS runs after REVEAL. If it is skipped, the digits stay in 7-segment form, which is
   still the right answer.

**Status.** ARGUED. The argument is complete relative to the engine semantics it cites, which are SOURCED
from HarfBuzz code and VERIFIED by trace [Chapter 3 §3.5; research/01 §7.3; D33], and to the drawing facts,
which are checked by the outline decoder [v2 §10]. It is not a statement about DirectWrite, which is untested
[Chapter 6 §6.1 row 26]. The episode of D51 is the warning attached to this label: the 80d0e45 version of the
argument was complete relative to the semantics it cited, and those semantics stopped being true in a later
engine release. An ARGUED claim is only as current as the engine versions it was checked against, here 2.6.4,
3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.0.0 and 15.2.0.

### 4.10.3 Evidence

| Run | Result | Source |
|---|---|---|
| Forced-abort sweep, HarfBuzz 15, Regular: 15,626 aborted shapings | correct 614, no result 15,002, PARTIAL 10, **WRONG 0** | v2 §10; D43 |
| Same, Strict | 611 / 15,006 / 9 / **0** | v2 §10 |
| Negative control: the v1 font before the SEAL/REVEAL rework | **790 WRONG** of 15,626, so the test detects wrong digits | v2 §10 |
| Grid prototype, HarfBuzz 15 abort sweep, N = 16 and N = 20 | 12,431 and 9,331 aborted shapings, 0 WRONG | research/v2-multiply §4 |
| Grid prototype, budget exhaustion on 2.6.4, 3.4.0, 11.0.0 (burner passes) | 0 WRONG | research/v2-multiply §4 |
| HarfBuzz 2.6.4, `1+1= ` × n | n = 48 to 51 and 71 to 77 show no result on the whole line; other n compute every sum; never wrong | D38; v2 §4 |

The rows above are the 80d0e45 build. Release candidate [D53; the report files named]:

| Run | Result | Source |
|---|---|---|
| Forced-abort sweep, uharfbuzz 15.0, per-lookup thresholds (D47), 41 lines: Regular 4,115 aborted shapings | correct 146, no result 3,949, PARTIAL 20, pending 0, **WRONG 0** | abort-safety-Regular.json |
| Same, Strict: 4,102 | 131 / 3,953 / 18 / 0 / **0** | abort-safety-Strict.json |
| Negative control: the v1 font before the SEAL/REVEAL rework, same harness | **790 WRONG** of 21,636, verdict unsafe (v2.0 run; the v3.2 report has 1,096 of 26,444) | abort-safety-v1-control.json |
| Real engines 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0 (budget-override probes, every op in SEAL and REVEAL, 24 samples in every other op-charging lookup, 43 lines), both fonts: 139,561 budget-cut shapings over 12 sweeps (141,092 at the pre-D54 RC) | **WRONG 0** in every sweep; pending blocks only on 15.2.0 (Regular 10,203 of 27,861; Strict 11,277 of 29,107) | abort-engines.json |
| Negative control: the pre-D50 font (`tests/fixtures/d50-control`, before the D51 blocks) on 15.2.0 | **5,948 WRONG** of 21,164 (v2.0 run; the v3.2 report has 6,198 of 23,072) | abort-engines-control.json |
| RT5-B, per-op cuts at every budget on 14.2.1 and 15.2.0, 12 v2-syntax lines, both fonts | 481,283 cuts, **WRONG 0**; pending 0 on 14.2.1, 3,485 on 15.2.0 | RT5-B §"Abort safety"; Section 4.11.8 |
| HarfBuzz 2.x output cap, six versions, packed lines | 2.6.4: 170 of 172 packed lines correct, 2 blank (`blank_over_hb2_buffer_cap`); 3.4.0 and later 172 of 172 | hb-versions.json; D52 |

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

On HarfBuzz 15.2 and newer even fail-closed in the strict sense ("result or nothing") is out of reach, and the
price becomes the PENDING outcome. A reveal would have to be atomic to avoid it, and it cannot be: every
visibility change is a separate glyph substitution, an abort can fall between any two, and the only
operations that change several glyphs at once (a Type 4 ligature, a Type 2 expansion) would need one glyph
per possible result value. So every intermediate state of a reveal must look like no number, which is what the
blocks are for [D51]. Chapter 6 §6.3.4 states this as a claim with its hypotheses (ARGUED).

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

Release (D54): worst sanitizer use 8.12% (Regular) and 8.125% (Strict), both on 2.6.4, and 3.52 to 4.80%
on the other five versions [report: hb-versions.json]; the subtable cap is 3.9% used, so 25 complete walks
would fit before the GSUB is dropped [report: sanitizer_budget.json]. `@WILD_READ` occupied 3 glyph-ID ranges at
80d0e45 (bound amended to 3 in D45); the release-candidate glyph order puts it back in 2, and each FETCH_t
wildcard is 2 ranges [D45 update; D53; `tests/test_invariants.py`]. On HarfBuzz 15, a packed
`1+1=` now uses 25.8% of the op budget per expression, against 6.7% before the chain passes [D53]: the four
fetch passes each match a span of about R glyphs per column read (Section 4.11.8).

---

## 4.11 Syntax extensions: decimals, a signed first operand, chains (D52, D53)

At 80d0e45 none of these was syntax: `1+2+3=`, `1.5+2=` and `-3+5=` showed no result in either font
[measured, §4.A; D43]. In the release candidate one mechanism handles all three for + and −: a **signed
multi-operand decimal accumulator** on the same 169-rod frame as D36 [D52, D53; research/v2-syntax §0]. × and ÷
are unchanged and take none of the extensions. The design and a prototype were made by an Opus sub-agent
(research/v2-syntax.md); the integrated font differs from the prototype in one respect that matters for
reading that file: the prototype turned unused rods into GDEF marks and ran the back end with IgnoreMarks,
while the integrated font uses the blank ligature `bq` for them, as D38 does, and keeps LOCAL and ZEROS
without a flag [measured RC, §4.A; code: `emit_normalize`]. Everything below is the integrated font.

The section answers the three questions the earlier placeholders left open. D42's sign guard is now released
by a signed number that starts a valid chain (Section 4.11.7). Chains are built not as research/05 §8 proposed
(intermediate results in fixed-width registers) but by one fetch pass per operand index into a shared
accumulator. Decimals are aligned by padding every operand to F fraction glyphs, so the constant-distance read
of D36 survives. Decimal quotients for ÷ are not part of v2.0 (Section 4.7.2).

### 4.11.1 Grammar and front end

```
additive  = [sign] number (addop number){1..M-1} "="          M = 4 operands
number    = digit{1..W} ( "." digit{1..F} )?                 F = 8, W = R - (F+1) = 160
addop     = "+" | "-" | "−" (U+2212)
sign      = "-" | "−"                                        (no unary "+")
```

[D52; research/v2-syntax §1]. Evaluation is left to right. The result is exact and has as many fraction digits
as the longest operand fraction (`1.50+2.5=4.00`); exactly one zero stays before the point (`1.5−2=-0.5`), and
there is never a `-0` (`0.5-0.5=0.0`). Only the leftmost operand may have a sign, directly before its first
digit, with no space after it. W went down from 169 to 160 so that the frame R = W + F + 1 = 169 rods stays
the same size [D52].

**TAG** (right to left) tags operands by index t, counted from the right: operand 1 ends at `=`, operand t+1
ends at the operator tagged `oT{t}`. Digits right of a point (or of an operand without a point) become
`xT{t}_v`; a point with 1 to F tagged digits after it becomes `ptT{t}`; digits left of it become `xI{t}_v`. An
operator with a digit on its left and an operand-t tag on its right becomes `oT{t}_{plus|hyphen|minus}`, for
t ≤ M − 1. A sign before the leftmost tagged operand becomes `sgT_{hyphen|minus}` [code: `emit_tag`]. A point
with more than F digits after it is not tagged, and an operand t > M is never tagged, so such lines show
nothing (`1.123456789+1=`, `1+2+3+4+5=`).

**CONFIRM** (left to right) confirms from the leftmost element. Every confirmed digit records its operand index
and its **term sign** s ∈ {P, H, N}: P for a term added, N for a term subtracted with `−` or under a leading
sign, H for a term subtracted with an ASCII hyphen. The glyphs are `cd{t}{s}_v` for digits, `cp{t}{s}` for the
point, `oV{t}_op` for operators, `sgV_…` for the sign and `eqC` for the `=` of a confirmed chain. The leftmost
element (a sign, or a digit of an operand t ≥ 2) must pass the left-boundary rule of Section 4.9.1; any chain
tag not confirmed reverts to what was typed. The **hyphen guard** is one rule per operator index:

```
sub @CD_{t+1}H oT{t}_hyphen' by hyphen;        # a second ASCII '-' operator breaks the chain
```

so in `2024-12-23=` operator 1 reverts to a plain hyphen, operand 1 and `=` stay raw, and nothing is computed
[D52; code: `emit_confirm`].

**PAD_OPERANDS** (Type 6, one nested Type 2 call per operand) makes every operand end in exactly F fraction
glyphs: looking back at most F + 1 glyphs from the operator or `eqC` on its right, a point followed by j
confirmed digits gets F − j glyphs `pad{t}`, and an integer gets a virtual point `vpt{t}` and F pads. **PAD**
then replaces `eqC` by `eqC sgnSlot stopC slotC×R`: a sign slot, a top rod (column R+1) and R value rods
[code: `emit_pad_operands`, `emit_pad`]. After both, every operand has its point (real or virtual) in the same
column relative to its right end, which is what makes a constant-distance read possible.

### 4.11.2 Glyph families

All counts are glyphs in the release-candidate Regular font [measured RC, §4.A].

| Family | Count | Pass | Meaning | GDEF |
|---|---|---|---|---|
| `xT{t}_v`, `xI{t}_v`, `ptT{t}`, `oT{t}_op`, `sgT_…` | 40, 40, 4, 9, 2 | TAG | operand, point, operator and sign tags | base |
| `cd{t}{s}_v`, `cp{t}{s}`, `oV{t}_op`, `sgV_…`, `eqC` | 120, 12, 9, 2, 1 | CONFIRM | confirmed with operand index and term sign | base |
| `pad{t}`, `vpt{t}` | 4, 4 | PAD_OPERANDS | fraction padding, virtual point (empty) | base |
| `sgnSlot`, `stopC`/`stopX`, `slotC`/`nrX`, `ptrL`/`ptrX`, `ovfC` | 8 | PAD, FETCH | frame: sign slot, top rod, never-real rod (live / exhausted), point rod, overflow | base |
| `rv{p\|n}{x}_{L\|X}`, x = 0 to 9M = 36 | 146 | FETCH | a rod that has read a real digit: signed column sum x, live or exhausted | base |
| `dH{v}`, `ptH`, `padH` | 12 | FETCH | operand glyphs already read (draw the typed digit or point; pads stay empty) | ligature |
| `ne{e}_{c}`, `ptc{c}`, `bq` | 133, 7, 1 | NORMALIZE | signed digit e ∈ [−9, 9] with outgoing carry c ∈ [−3, 3]; the point with its carry; blank | base; `bq` ligature |
| `sg{e}{P\|M}`, `sgU`, `p{U\|P\|M}` | 39, 3 | LOCAL | digit with the result's sign (P, M) or still undecided (U) | base |
| `rs{m}_{b}`, `rn{m}_{b}`, `pR{U\|P\|M}{b}` | 40, 6 | RIPPLE | magnitude digit m with borrow b, positive or negative result | base |
| `hPoint`, `hsPoint`, `resPoint` | 3 | ZEROS, SEAL, REVEAL | the point of the shown result (the minus reuses `hMinus` and `resMinus`) | base |

The hidden operands are ligatures so that the next FETCH pass, which ignores ligatures, does not count them;
that is the whole trick of Lemma 4.7. They draw what was typed, so F1 of Section 4.10.2 holds.

### 4.11.3 The fetch distance

Number the value rods k = 1 to R from the right; the top rod is k = R + 1. After PAD_OPERANDS, number the
glyphs of operand t from its right end, k = 1 being its last fraction glyph; glyph F + 1 is its point.

**Lemma 4.7 (distance R+t+2).** At the start of FETCH_t, if operands 1 to t − 1 have been hidden (by FETCH_1
to FETCH_{t−1}), then in the IgnoreLigatures view glyph k of operand t lies exactly R + t + 2 glyphs to the
left of rod k, for every k ≤ R + 1 that is no larger than the operand's length.

*Proof.* Between the two glyphs lie: the k − 1 glyphs of operand t right of glyph k (base glyphs); operands 1 to
t − 1, all ligatures and skipped; the t − 1 operators `oV{t−1}` … `oV{1}` and `eqC`, which are t base glyphs;
the sign slot and the top rod; and the R − k value rods left of rod k. That is (k − 1) + t + 2 + (R − k) =
R + t + 1 glyphs, so the distance is R + t + 2. Nothing else lies there: PAD inserted only the frame, and
PAD_OPERANDS inserted only pads inside operands. ∎

**Status:** PROVEN. It is the same counting argument as Lemma 4.1 and an instance of Chapter 3's Lemma 5, with
one more fact: a lookup flag removes a whole block of hidden operands from the count. For R = 169 the four
distances are 172, 173, 174 and 175, the measured backtracks of FETCH_1 to FETCH_4 (Section 4.3).

### 4.11.4 FETCH_t (Type 8, IgnoreLigatures)

Each FETCH_t has 29 single-rule subtables, in this order [code: `emit_fetch`; stats]:

1. **Exhaustion** (3 rules): a rod, the point rod or the top rod whose right neighbour, already rewritten in
   this pass, is exhausted becomes exhausted.
2. **Padding** (1): `pad{t}` at distance R+t+2: the rod stays live with its value unchanged.
3. **Point** (1): `cp{t}…` or `vpt{t}` at that distance: the rod becomes the point rod `ptrL`.
4. **Real digits** (19, one per signed value δ ∈ [−9, 9]): a confirmed digit of operand t with term sign s and
   value v, s·v = δ, at that distance: the rod's sum x becomes x + δ, live and real.
5. **Overflow** (1): a confirmed digit of operand t at the top rod's distance: the top rod becomes `ovfC`.
6. **Nothing found** (3): any other rod becomes exhausted.
7. **Hide** (1): every glyph of operand t becomes `dH{v}`, `ptH` or `padH`.

Rule 7 comes last in the rule list, but it acts on operand glyphs, which lie left of the rods, so a right-to-left
pass reaches them only after every rod of their expression has read them.

**Claim 4.8 (the accumulator).** For a confirmed chain with n operands, after FETCH_1 to FETCH_4:

- rod k (k ≤ R) holds x_k = Σ_t s_t·a_{t,k}, where a_{t,k} is the digit of operand t in column k (0 for a pad
  or beyond the operand) and s_t = ±1 is its term sign; |x_k| ≤ 9n ≤ 36;
- the rod is *real* exactly when some operand has a digit (not a pad) in column k; the point rod (column
  F + 1) is always `ptr…`, because every padded operand has a real or virtual point there;
- the top rod is `ovfC` exactly when some integer part has more than W digits;
- no rod reads a glyph outside its own expression.

*Proof sketch.* Induction on t, with Lemma 4.7 for the position of every read. Within FETCH_t, rods are
processed right to left. Rod k ≤ L_t (the padded length of operand t) finds glyph k of operand t at distance
R + t + 2 and applies rule 2, 3 or 4. Rod L_t + 1 finds the glyph left of operand t: an operator of index
t, a sign, or the text before the chain. None of these is in a source class, so rule 6 marks the rod
exhausted, and from there rule 1 marks every rod to its left exhausted before any read rule is tried. This is
the exhaustion chain of D36 (Claim 4.2). It keeps reads inside the expression together with the layout-safety
argument of Section 4.9.3 (ARGUED): every glyph of a read window must be in WILD_t (the frame, the operators of
index below t and operand t), and two expressions are always separated by a glyph outside it, such as a space
or a raw `=`. The top rod reads
glyph R + 1 of operand t, which exists only if the integer part has more than R − F − 1 = W digits (rule 5).
For n < 4, FETCH_{n+1} finds no operand: every rod is either exhausted by rule 6 or by the chain. NORMALIZE
accepts both flags, so a 4-operand chain, whose rods stay live, needs no fifth pass. The bound on |x_k| holds
because each pass adds one digit of absolute value at most 9. ∎

**Status:** PROVEN (sketch). The sketch was written for this thesis from the generator code and D53; nobody has
reviewed it independently. The column model of D53 (Section 4.11.8) checks the rule-level reachability that the
sketch relies on, not the sketch itself.

### 4.11.5 NORMALIZE and the back end

**NORMALIZE** (Type 8, right to left, 31 rules) reads each rod's sum x and the carry c_in that its right
neighbour, already rewritten in this pass, passes on, and writes

```
(e, c_out) = (x + c_in − 10·trunc((x + c_in)/10), trunc((x + c_in)/10))      as ne{e}_{c_out}
```

[code: `emit_normalize`]. So e has the sign of x + c_in or is 0, and |c_out| ≤ ⌊39/10⌋ = 3 by induction. The
point rod passes its carry through as `ptc{c}`. A rod that no operand reached becomes `bq` (a ligature that the
forward passes after it never see), unless a non-zero carry arrives, in which case it becomes the digit
`ne{c}_0`. A point rod whose right neighbour is `bq` becomes `bq` too: no operand has a fraction. The sign slot
always becomes `bq`.

LOCAL, RIPPLE and ZEROS are the v1 subtraction back end extended to signed digits. LOCAL (forward) passes the
sign of the leftmost non-zero digit to the right (`sg{e}P`, `sg{e}M`; `sgU` while only zeros have been seen;
`ovfC` counts as undecided, the integration bug of D53). RIPPLE (Type 8, right to left) turns the signed digits
into magnitude digits with a borrow (`rs…` for a positive result, `rn…` for a negative one), and the point
passes the borrow. ZEROS blanks leading zeros except the one before the point, writes `hPoint`, puts the minus
on the blank rod left of the first digit shown (the sign slot guarantees that one exists), turns `ovfC` and
everything after it into `dead`, and maps a zero with an undecided sign to a positive zero, so no `-0` can
appear [code: `emit_local`, `emit_ripple`, `emit_zeros`].

**Claim 4.9 (chain correctness).** For every chain of the grammar of Section 4.11.1 whose integer parts have at
most W digits, the release-candidate pipeline shows exactly the value Σ_t s_t·A_t, with as many fraction
digits as the longest operand fraction, one zero before the point when the integer part is zero, a minus sign
exactly when the value is negative, and no other glyph. If an integer part has more than W digits, the
expression shows nothing.

*Proof sketch.* By Claim 4.8 the rods hold x_k. NORMALIZE's identity x_k + c_{k−1} = e_k + 10·c_k (the point
column passing its carry unchanged), summed over the columns with their place values, gives
Σ_k x_k·10^{p(k)} = Σ_k e_k·10^{p(k)}: the final carry is moved into the next rod by the `ne{c}_0` rule, and
|c| ≤ 3 makes that one digit. So the value V = Σ_t s_t·A_t has the signed-digit form Σ_j e_j·10^j with
|e_j| ≤ 9. Since |Σ_{j<k} e_j·10^j| ≤ 10^k − 1 < 10^k, the sign of V is the sign of the leading non-zero e_j,
which LOCAL computes; then |V| = σ·Σ e_j·10^j is an ordinary subtraction of the negative part from the positive
part, which RIPPLE performs with a borrow, as in Claim 4.4. A column is real exactly when some operand had a
digit there (Claim 4.8), so the trailing fraction columns that only pads reached are `bq`, and the scale is the
longest fraction. Leading zeros and the minus are as described above. With more than W integer digits, `ovfC`
turns into `dead` and SEAL never seals it. ∎

**Status:** PROVEN (sketch), with the same caveat as Claim 4.8. VERIFIED-EMPIRICALLY by the suites of Section
4.11.8.

### 4.11.6 Worked examples

Measured on the release-candidate Regular font, one prefix of the `rlig` list at a time [measured RC, §4.A].
The glyph names are the internal names; the rod streams list only the non-blank right end.

`1.5+2.25=` (193 glyphs after PAD):

| After | Stream (operands; then the right end of the rods) |
|---|---|
| TAG | `xI2_1 ptT2 xT2_5 oT1_plus xI1_2 ptT1 xT1_2 xT1_5 eqAT` |
| CONFIRM | `cd2P_1 cp2P cd2P_5 oV1_plus cd1P_2 cp1P cd1P_2 cd1P_5 eqC` |
| PAD_OPERANDS | operand 2 gains `pad2×7`, operand 1 `pad1×6` |
| FETCH_1 | `… nrX×159 rvp2_L ptrL rvp2_L rvp5_L slotC×6` (operand 1 hidden) |
| FETCH_2 | `… rvp3_L ptrL rvp7_L rvp5_L slotC×6` |
| FETCH_3 | the same with every `_L` as `_X` and `slotC` as `nrX` (no third operand) |
| NORMALIZE | `bq×161 nep3_0 ptc0 nep7_0 nep5_0 bq×6` |
| LOCAL, RIPPLE | `sgp3P pP sgp7P sgp5P`; `rs3_0 pRP0 rs7_0 rs5_0` |
| ZEROS, SEAL, REVEAL | `h3 hPoint h7 h5`; `hs3 hsPoint hs7 res5`; `res3 resPoint res7 res5` |

The display is `1.5+2.25=3.75`. The six trailing fraction rods held only padding and are blank.

`12-4+7=` (205 glyphs): CONFIRM gives `cd3P_1 cd3P_2 oV2_hyphen cd2H_4 oV1_plus cd1P_7 eqC`. The ones rod goes
7, then 7 − 4 = 3, then 3 + 2 = 5, and the tens rod gets 1 in FETCH_3; NORMALIZE gives `nep1_0 nep5_0` and the
display is `15`. One ASCII hyphen is allowed; the term sign H only marks it for the hyphen guard.

`10−2−3=` (205): the operands get term signs P, N, N (`cd3P_1 cd3P_0 oV2_minus cd2N_2 oV1_minus cd1N_3`). The
ones rod goes −3, −5, −5 (FETCH_3 adds the 0 of `10`) and the tens rod +1: NORMALIZE gives `nep1_0 nen5_0`, the
signed-digit form 1·10 − 5. LOCAL makes the sign positive (`sgp1P sgn5P`), RIPPLE borrows (`rs0_0 rs5_1`), and
ZEROS blanks the leading zero: `5`.

`1000-1=`: NORMALIZE `nep1_0 ne0_0 ne0_0 nen1_0`, RIPPLE `rs0_0 rs9_1 rs9_1 rs9_1`, display `999`. `3-5=`:
NORMALIZE `nen2_0`, LOCAL `sgn2M`, display `-2` (ZEROS writes `hMinus h2`). `-3+5=`: TAG `sgT_hyphen`, CONFIRM
`sgV_hyphen cd2N_3 oV1_plus cd1P_5 eqC`, display `2`. `1+2+3+4=`: FETCH_4 leaves the ones rod at `rvp10_L`,
NORMALIZE gives `nep1_0 ne0_p1`, display `10`. `0.5-0.5=`: NORMALIZE `ne0_0 ptc0 ne0_0`, LOCAL `sgU pU sgU`,
display `0.0`. `12*34=` and `17/5=` give the same streams as in Sections 4.6.4 and 4.7.2.

### 4.11.7 Guards and misread cases

The new syntax makes text compute that did not compute before, so the guards had to grow with it [D52;
research/v2-syntax §1 and §7]. Outcomes measured on the release candidate, whole line, both fonts, no shaping
aborted [measured RC, §4.A]; lines start without a space, so Strict computes only after a space or an `=`:

| Line | Regular | Strict | Rule |
|---|---|---|---|
| `1.5+2=`, `3.14+1=`, `1.50+2.5=`, `0.1+0.2=` | `3.5`, `4.14`, `4.00`, `0.3` | nothing | decimals; scale of the longest fraction |
| `0.5-0.5=`, `-0.5+0.5=`, `-0+0=` | `0.0`, `0.0`, `0` | nothing | never `-0` |
| `99999999.99999999+0.00000001=` | `100000000.00000000` | nothing | carry through the point |
| `-3+5=`, `-3-5=`, `−3−5=`, `-1.25-0.75=` | `2`, `-8`, `-8`, `-2.00` | nothing | signed first operand |
| ` -3+5=`, `=-3+5=` | `2`, nothing | `2`, `2` | the sign passes the boundary rule |
| `x-3+5=`, `--3+5=`, `+3+5=`, `5--3=`, `5+-3=`, `-3=` | nothing | nothing | sign rules |
| `1+2+3=`, `1+2+3+4=`, `1-2+3-4=`, `-1+2+3+4=` | `6`, `10`, `-2`, `8` | nothing | chains, M = 4 |
| `1+2+3+4+5=` | nothing | nothing | more than M operands |
| `2024-12-23=`, `555-123-4567=`, `10-2-3=` | nothing | nothing | hyphen guard |
| `10−2−3=`, `10-2−3=` | `5`, `5` | nothing | one ASCII hyphen, or U+2212 |
| `2024−12−23=` | `1989` | nothing | the guard is ASCII-only (R5-A6: argued not a bug) |
| `.5+1=`, `1.+1=`, `1.2.3+1=`, `1,5+2=`, `1.123456789+1=` | nothing | nothing | malformed numbers; fraction longer than F |
| `- 5+3=`, `10 - 3+2=`, `1 - -3+5=` | nothing | nothing | a sign after spaces and an operator (D50, A1) |
| `3-5=-2`, `2+2=.5`, `2+2=-.5`, `2+2=?5` | nothing | nothing | written answers (D42, D50 A3) |
| `2+2= -3+5=`, `2+2= 1.5+1=` | `4` and `2`; `4` and `2.5` | `2`; `2.5` | a valid signed or decimal chain releases the guard |
| `2+2= –3+5=` (en dash), `2+2= -3=` | nothing | nothing | the guard holds |
| `3×4×5=`, `1.5×2=`, `-3×4=`, `2+3*4=` | nothing | nothing | no extensions for × ÷, no mixing |
| `9`×160 `+1=` | `1` and 160 zeros (352 glyphs) | nothing | 160-digit operands; the top rod holds the final carry |
| `1`×161 `+1=` | nothing | nothing | more than W integer digits |

**Known residuals.** Each shows a number that the whole line does not mean, and none is a font-versus-oracle
mismatch: the font does what the grammar says, and the grammar's boundary is the shaping run.

- **Run split after the point** (research/v2-syntax §6): if an application splits `1.5+1=` after the point,
  Regular sees `5+1=` and the line reads `1.5+1=6`. Strict shows nothing. This is RT1-1 with a new split point.
  RT5-B found it in Firefox's 32,760-character cut (B2: `12.5+1=` drawn as `12.5+1=3.5` or `12.5+1=6`), the
  documented RT4-B F2 class.
- **Run split before a sign** (RT5-B B1): Firefox splits a line with no ordinary space at NBSP, so the tail of
  `5␣-1.5+2=` (␣ = U+00A0) starts a run with a valid signed chain and Regular draws `0.5`; in v1 the tail never
  computed. Chrome and WebKit show nothing, and so does Strict.
- **A character the font does not cover before a sign** (RT5-A R5-A2): `π-0.14+1=` shows `0.86` in Regular,
  because the fallback font splits the run in front of the sign.
- **Operand-ending glyph, spaces, signed chain** (R5-A1): `(2+3) -3+5=` shows `2` in both fonts, which a
  reader takes for `(2+3) − 3 + 5`. Measured on the release candidate: yes, in both [measured RC, §4.A].
- **Look-alike decimal points not covered** (R5-A3): `1+1=．5` shows `1+1=2．5` in Regular (full-width point);
  `1．5+2=` shows `7`.
- **Visible glyph, then sign or point, then digit** (R5-A4): `7-9=(-2)` shows `7-9=-2(-2)` in Regular.
- **Strict sentinel after spaces** (R5-A5): ` 1+1 =2+3=` shows `5` in Strict.

D54 is the fix round for these (Section 4.11.9).

### 4.11.8 Resources and evidence

**Resources.**

- *Growth (v2.0 and v2.1; v3.0 changes it, Section 4.12).* `1+1=` grows from 4 to 193 glyphs: 2 × (F + 1) = 18 padding glyphs, the sign slot and the top rod,
  and R = 169 rods. 48.25× in Regular and 38.8× in Strict (`=1+1=`, 194 glyphs), under CoreText's cap
  [report: coretext-*.json; D53]. M does not change growth; F does [research/v2-syntax §5].
- *HarfBuzz 2.x output cap.* 48.25× is above the 32× cap of HarfBuzz 2.x, so on 2.x a line of 43 or more packed
  `1+1= ` units shows nothing (fail-closed, D52). The version matrix reports 2.6.4: 170 of 172 packed lines
  correct and 2 blank `blank_over_hb2_buffer_cap`; 3.4.0 and newer: 172 of 172 [report: hb-versions.json].
- *HarfBuzz 15 op budget.* A packed `1+1=` uses 25.8% of the op budget per expression, against 6.7% for the D36
  adder [D53]: each fetch pass matches a window of about R glyphs per rod.
- *Time (HarfBuzz 15, D53).* `1+1=` 51 → 208 µs, `12+30=` 58 → 238 µs, a 160-digit sum 3,985 → 9,015 µs. × and ÷
  are unchanged. The suite medians are in Chapter 5.
- *Sanitizer.* Worst 8.12% on 2.6.4 (Section 4.10.5).
- *Size.* GSUB 127,548 bytes at 80d0e45 and 169,202 in the release (167,644 before D54); WOFF2 20,776 and 35,416 bytes (30,304 before D54).
  Most of the growth is the chain passes: WOFF2 went from about 25.6 KB after D51 to 30.3 KB [v2 §5; D53;
  stats].

**Coverage (D44 model extended, D53).** `tests/coverage_chain.py` models a chain column by column: which
operands reach the column, carries bounded by [−(n−1)⁺, (p−1)⁺] for n subtracted and p added terms, and no
NORMALIZE output whose digit and carry have opposite signs. It proves 3,085 of the 16,696 defined substitution
mappings unreachable and generates a witness line for each of the others. All 13,611 reachable mappings are
observed in the suites: 13,611 / 13,611 [D54; report: coverage-Regular.json]. Status: the model is CONSTRUCTED;
the observation is VERIFIED-EMPIRICALLY.

**Evidence.** All for the release candidate, HarfBuzz 15 (uharfbuzz) unless named; every line compared with the
Python oracle.

| Run | Result | Source |
|---|---|---|
| Chain suites: `chain` 3,000, `chain-short` 3,000, `chain-edge` 62, `answer-guard` 3,000, `exhaustive-chain` 10,431 (every `[sign] a op b` over 11 numbers, every `[sign] a op b op c` over 7, every operator triple of one 4-operand chain) | all pass, both fonts, 0 aborts | harfbuzz-*.json |
| All HarfBuzz suites | Regular 290,447 / 290,447, Strict 290,476 / 290,476, 0 aborts (orchestrator's full run on merged main `5d98de4`, ALL GREEN) | D54; harfbuzz-*.json |
| CoreText (macOS) | 3,163 / 3,163 lines per font; glyph streams equal to HarfBuzz on 3,154 / 3,154 | coretext-*.json |
| Six HarfBuzz versions 2.6.4 to 15.2.0 | 12 / 12 PASS (5,000 Regular and 5,044 Strict lines each, packed lines excluded) | hb-versions.json |
| Browsers (Playwright) | Chrome 97 / 97, Firefox 95 / 95, WebKit 86 / 86, real Safari 86 / 86 | browsers.json; D54 |
| Abort safety | Section 4.10.3: 0 WRONG on every sweep | abort-*.json |
| RT5-A (main 97d7099) | 163 hand lines on six HarfBuzz versions, 0 disagreements; 150,000 structured random lines, 0 font-versus-oracle mismatches; 8,994 random signed decimal chains against Python's `Decimal`, 0 wrong | RT5-A |
| RT5-B (main 97d7099) | per-op cuts on 14.2.1 and 15.2.0, both fonts, 481,283 shapings, 0 WRONG | RT5-B |

### 4.11.9 Limits and what is pending

- **Not built:** × and ÷ with decimals or signs, mixed chains and precedence, more than 4 operands, comma
  decimals, unary `+` [D52]. These are v3 questions (Chapter 8 §8.5).
- **The hyphen guard costs real chains:** `10-2-3=` needs `−` (U+2212) [D52; research/v2-syntax §6].
- **The second red-team round's misread findings are fixed in D54.** RT5-A found seven policy
  gaps (R5-A1 to R5-A7) and RT5-B six engine and application findings (B1 to B6) on main 97d7099. D54 (branch
  `rt5a-fix`, `ff9d695`, merged as `5d98de4`) fixes the signed-chain boundary (a signed first operand needs a space
  or `=` right before it, after the text start, `=`, a word of 2 or more letters, or `, ; : ?`), covers 285 inert
  glyphs and 11 look-alike points and separators, guards written answers such as `7-9=(-2)`, makes
  "digit, spaces, `=`" prose equality, and redraws the pending block crossed by a white X. In Regular, `-3+5=` at
  the very start of a run no longer computes. Residuals documented, not fixed: an uncovered character (CJK, emoji)
  still ends the run (`字 -3+5=` computes), Firefox's unsigned no-break-space split, an 8-letter word look-back,
  and `(2+3) = 5+1=`. The orchestrator's full run on merged main `5d98de4` was ALL GREEN.
- **Untested:** DirectWrite (Chapter 5 §5.5). Real Safari passed on the v2.0 release build (86 / 86) [D54].

---

## 4.12 Tiered rods: a short frame for short sums (D56)

Section 4.11 gives every + and − expression a frame of R = W + F + 1 = 169 rods, whatever the size of its operands
(W = 160 integer digits, F = 8 fraction digits). v3.0 keeps that frame for the rare long operand and gives every
other expression a short one. This section says why, what the short frame costs, and why W1 = 20.
The design note is `research/v3-tiers-v2.md`; the decision is D56.

### 4.12.1 The problem: the frame is paid for by every sum

Rod k of a chain reads digit k of operand t at distance R + t + 2 (Lemma 4.7), that is 172 to 175 glyphs back
[Lemma 4.7 with R = 169; stats `longest_backtrack` 175; D56 writes 171..174, one less]. `1+1=` therefore grows to 193 glyphs, 48.25 times the input. The count is 4 typed glyphs, 2 × (F + 1) = 18
padding glyphs, the sign slot and the top rod, and 169 rods. Three costs follow [D56; research/v3-tiers-v2.md §0]:

- a line of 50 short sums uses 25.9% of HarfBuzz 14.2.1's operation budget;
- two packed lines of the test family are blank on HarfBuzz 2.6.4, because they pass the 32 times output cap of
  HarfBuzz 2.x (D38);
- CoreText's growth is highest for + and − (48.25 times, against the cap of 128 times).

### 4.12.2 The cost model

*Definition.* The **distance** of a read is how far back a rule looks: for a FETCH rule it is the backtrack, R + t + 2.
A failed match still walks glyphs, and a rod tries about ten digit rules.
The design note's own estimate for one FETCH pass is therefore *live rods × rules × distance* [research/v3-tiers-v2.md
§2.7; research/v3-research.md §2.1: "the cost of a read is its distance"]. Section 4.5.9 gives the same shape for the
whole expression: O(W²), because each rod's backtrack scans W + 1 positions for each of 10 digit rules [D38; v2 §4].

The model says what to change. The rule count and the number of rods are fixed by the arithmetic. The distance is
not: it is R + t + 2 only because every expression carries all R rods. If the frame is short when the operands are short,
the distance is short too. That is the whole idea of D56.

Glyph count of a short sum, with R1 rods in place of R:

    glyphs = typed + 2 × (F + 1) + 2 + R1
    `1+1=`:  4 + 18 + 2 + 29 = 53      (R = 169 gives 4 + 18 + 2 + 169 = 193)

53 / 4 = 13.25 times, against 48.25 times. The 53 was checked on the shipped font: the glyph stream after PAD has 53
glyphs [measured v3.2, §4.A].

### 4.12.3 Why W1 = 20

The first-tier width was chosen on the earlier prototype, built on the D43 engine with two operands and no chains
(`research/v3-research.md` §2.3). It tried W1 = 10, 20 and 40 against the unchanged frame (median microseconds,
uharfbuzz 15.0, a loaded machine; MEASURED on the prototype, not on the shipped engine):

| line | untiered | W1 = 10 | W1 = 20 | W1 = 40 |
|---|---|---|---|---|
| `12+30=` | 80.6 | 10.3 | 14.1 | 23.3 |
| 20 + 20 digits | 484 | 303 | 83 | 142 |
| 21 + 21 digits | 490 | 323 | 166 | 148 |
| 40 + 40 digits | 899 | 719 | 562 | 261 |
| growth of `1+1=` | 43.5 times | 3.75 | 6.25 | 11.25 |

The reasons given [research/v3-research.md §2.4]:

1. W1 = 20 equals N = 20, the operand width of × and ÷. Ordinary numbers of 11 to 20 digits stay in the fast tier.
2. W1 = 10 sends those numbers to the slow tier (20 + 20 digits takes 303 µs against 83 µs).
3. W1 = 40 makes short sums 1.65 times slower than W1 = 20, for a gain only on operands of 21 to 40 digits.

There is no proof that 20 is the optimum. It is the best of the three widths tried, and it is a round number that
agrees with N. The prototype was not re-run for other widths on the v2.1 engine (the sources report only W1 = 20 there).

### 4.12.4 The design: a short tier, EXPAND, UNHIDE, a long tier

The pipeline of + and − (new lookups in bold) [research/v3-tiers-v2.md §2]:

    TAG CONFIRM PAD_OPERANDS PAD(short) COPY_A
    FETCH_1 .. FETCH_4       short tier: R1 = 29 rods, read at distance R1 + t + 2 = 32 to 35
    **EXPAND**               Type 2: ovf1 becomes 140 long slots
    **UNHIDE**               Type 1: hidden operands become readable
    **FETCH_1L .. FETCH_4L** long tier: the v2.1 distances R + t + 2 = 172 to 175
    NORMALIZE  ...  LOCAL  RIPPLE  ZEROS  SEAL  REVEAL

1. **Short tier.** PAD inserts the sign slot, the top rod and R1 = W1 + F + 1 = 29 rods. FETCH_1 to FETCH_4 are the v2.1
   passes with W1 for W. If the top rod reads a digit, the operand has more than 20 integer digits, and FETCH writes
   the state `ovf1` ("this expression needs the long tier"). Operand t is hidden as a signed GDEF ligature
   `hd{t}{P|N}_{v}` (with `hpt{t}` and `hpad{t}`), so that it can be restored.
2. **EXPAND** (Type 2, top level, one rule): `ovf1` becomes the top rod and 140 long slots. The frame is per
   expression, not per operand, so one `ovf1` expands the frame for every operand. The low rods move to the right but
   they are finished. EXPAND makes no nested call, so HarfBuzz 2.x's nested-call budget (D38) is not touched.
3. **UNHIDE** (Type 1, no lookup flag) turns every hidden operand back into a readable one. It runs in every
   expression, and each pair of glyphs draws the same, so nothing visible changes.
4. **FETCH_tL** (Type 8, IgnoreLigatures) reads the long columns at the v2.1 distances and hides operand t again as
   the v2.1 `dH*`. In a short frame no long glyph exists, so FETCH_tL only re-hides operand t.
5. **NORMALIZE** takes both rod families as input classes. Rod R1 + 1 (long family) reads the carry of rod R1 (short
   family) as any rod reads its right neighbour, so a carry crosses the tier boundary unchanged.

*Why UNHIDE exists.* In v2, FETCH_t hides operand t so that FETCH_{t+1} reads at a constant distance. After the short
tier every operand is hidden, but a long read of operand t needs operands before t hidden and operand t visible. GDEF
classes belong to glyphs and IgnoreLigatures is all or nothing, so the long tier cannot see one operand among hidden
ones. The design note lists four rejected alternatives: hidden operands as marks (the operand glyphs would collapse,
because shaping zeroes the advance of marks), a probe before FETCH_1, interleaving FETCH_t, EXPAND_t and FETCH_tL,
and sharing the rod family [research/v3-tiers-v2.md §1].

Two invariants change [D56]. The top-level list gains six lookups between FETCH_4 and NORMALIZE. EXPAND and UNHIDE are
forward and make no nested call, so SEAL is still the last forward pass and the ordering argument of Section 4.10
holds. The GDEF ligature class gains 88 hidden glyphs. They draw like the typed operand, so a cut between FETCH and
UNHIDE shows the typed text.

### 4.12.5 Worked example: `1+1=` in the short frame

Streams measured on the shipped v3.2 Regular font, by the method of Appendix 4.A [measured v3.2, §4.A]. Glyph names are
the internal ones. `x19` means that the glyph repeats 19 times.

| After | Glyphs | Stream |
|---|---|---|
| GLUE | 4 | `one plus one equal` |
| TAG | 4 | `xT2_1 oT1_plus xT1_1 eqAT` |
| CONFIRM | 4 | `cd2P_1 oV1_plus cd1P_1 eqC` |
| PAD_OPERANDS | 22 | each operand gets `vpt` (a point) and `pad` x8: `cd2P_1 vpt2 pad2 x8 oV1_plus cd1P_1 vpt1 pad1 x8 eqC` |
| PAD | 53 | the same, then `sgnSlot stopC slotC x29` |
| FETCH_1 | 53 | operand 1 hidden (`hd1P_1 hpad1 x9`); `stopX nrX x19 rvp1_L ptrL slotC x8`: rod 1 holds +1 |
| FETCH_2 | 53 | operand 2 hidden; rod 1 holds `rvp2_L`: the signed column sum is 2 |
| FETCH_3 | 53 | no third operand: rods marked exhausted (`rvp2_X ptrX nrX ...`) |
| UNHIDE | 53 | `cd2P_1 pad2 x9 oV1_plus cd1P_1 pad1 x9 eqC ...`: operands readable again |
| FETCH_1L, FETCH_2L | 53 | no long rods; each only re-hides an operand (`dH1 padH x9`) |
| NORMALIZE | 53 | all rods but rod 1 are `bq`; rod 1 is `nep2_0` (digit 2, carry 0) |
| LOCAL, RIPPLE | 53 | `sgp2P` (sign positive), then `rs2_0` |
| ZEROS | 53 | rod 1 becomes the hidden digit `h2` |
| SEAL | 53 | `eqDone`; `res2` |
| REVEAL_EQ | 53 | `eqShown`; `res2` visible: the expression draws `1+1=2` |

The glyph count is 22 after PAD_OPERANDS and 53 after PAD, and it does not change again. The six new lookups cost a
short expression almost nothing: UNHIDE and FETCH_1L to FETCH_4L only rewrite the operand glyphs.

**The long tier: `100000000000000000000+1=`** (a 21-digit operand and a 1). Measured on the same font [measured v3.2, §4.A]:

| After | Glyphs | What happens |
|---|---|---|
| GLUE | 24 | 21 + 1 + 1 + 1 typed glyphs |
| PAD_OPERANDS | 42 | +18 padding glyphs |
| PAD | 73 | +31: sign slot, top rod, 29 short rods |
| FETCH_1 | 73 | operand 1 (`1`) read into rod 1 (`rvp1_L`) |
| FETCH_2 | 73 | the 21st digit of operand 2 lands on the top rod: `ovf1` in place of `stopC`; the 20 lower digits go into rods |
| FETCH_3 | 73 | no third operand: rods exhausted (`rv0_X ...`); `ovf1` stays |
| EXPAND | 213 | `ovf1` becomes `topL` and 140 `vL` slots: 73 − 1 + 141 = 213 |
| UNHIDE | 213 | operands readable again: `cd2P_1 cd2P_0 ...` |
| FETCH_1L | 213 | operand 1 has no long digit: long rods `nrXL`; operand 1 re-hidden as `dH` |
| FETCH_2L | 213 | operand 2's top digit is read by long rod 1: `rvLp1_L`; operand 2 re-hidden |
| FETCH_3L | 213 | exhausted: `rvLp1_X` |
| NORMALIZE | 213 | `nep1_0 ne0_0 x19 nep1_0`: digits across the tier boundary |
| ZEROS, SEAL, REVEAL | 213 | `h1 h0 x19 h1`, then `hs..`, `res1`, then all visible |
| REVEAL_EQ | 213 | `eqShown`: the line shows `100000000000000000000+1=100000000000000000001` |

The result has 21 digits (1, nineteen 0s, 1); the long tier added 140 glyphs (the 213 against 73), as D56 says.

### 4.12.6 Results

Measured on the v2.1 engine against the tiered engine (uharfbuzz 15.0, interleaved medians) [D56; research/v3-tiers-v2.md §6]:

| Measure | v2.1 | v3.0 (tiers) |
|---|---|---|
| `1+1=` glyphs / growth | 193 / 48.25 times | 53 / 13.25 times |
| `1+1=` time | 253 µs | 58 µs |
| 4-operand chain | 465 µs | 118 µs |
| 50 sums on one line | 16.0 ms | 3.6 ms |
| 160 + 160 digits | 9.0 ms | 7.5 ms |
| two packed lines blank on HarfBuzz 2.6.4 | 170 / 172 correct | 172 / 172 |
| operations on 14.2.1 and 15.2.0 | | about 4.7 times lower for short sums, 4% higher for 160 + 160 |
| worst CoreText growth | + and − | × (21.25 times) |

Cost: +239 glyphs, +6 top-level lookups, +18.4 KB of GSUB (Regular glyphs 3,166 to 3,405, lookups 137 to 143,
GSUB 170,848 to 189,228 bytes, WOFF2 36,240 to 38,912 bytes) [D56]. The worst sanitizer use on 2.6.4 is 7.90% for the
tiers alone (v2.1: 8.07%).

Evidence (MEASURED): the tier-boundary suite 2,930 / 2,930; exhaustive and random suites unchanged; CoreText streams
identical to HarfBuzz; six HarfBuzz versions pass. In RT6-A, 315,863 forced budget cuts gave 0 WRONG and no misread
caused by the tiers [D56; D60]. The operation budget can cut inside EXPAND or UNHIDE only on HarfBuzz 15.2 and newer
(0 of 144,364 cuts on 14.2.1); on older versions only the output cap stops there (4,374 such stops, all with no
result) [D56]. The + / − proof (D59, relative to a validated HarfBuzz 15.0 model, for shapings that complete) covers the long tier on
small frames; the step to W = 160 is argued, not proven
[docs/versions/v3.md; Chapter 5 §5.6.1].

*Limit.* Long sums barely improve (160 + 160 digits 9.0 to 7.5 ms): the long tier still costs about O((R − R1) × R). The
prototype note suggests a third tier (20 / 60 / 169) if long sums matter; it was not built [research/v3-research.md §2.4].
At W1 = 20, 21 + 21 digits costs about twice 20 + 20 digits in the prototype table above (166 against 83 µs).
Fraction padding (F + 1 = 9 glyphs per operand) is now the larger part of a short sum's growth (18 of the 53 glyphs
of `1+1=`); tiering it was not attempted [research/v3-tiers-v2.md §6.6].

---

## 4.13 The `=?` mark: telling "no result" from "not an expression" (D57)

### 4.13.1 Why the bare `=` was ambiguous

Fail-closed means that a cut expression shows its `=` and nothing after it (Section 4.10). A text that is not an
expression also shows its `=` and nothing after it. So a reader cannot tell "the font gave up" from "the font did not
see a sum". The same holds for an operand over its limit (a 161-digit operand of +, a 21-digit multiplier): the line
shows a bare `=` [research/v3-qmark-v2.md §1; D57]. The ambiguity is a property of the design, not a bug. A font that
computes in GSUB cannot report an error in any other way than by drawing something.

### 4.13.2 The states of an `=`

The `=` passes through these glyphs [research/v3-qmark-v2.md §2]:

| Stage | Glyph | Meaning |
|---|---|---|
| typed | `equal` | any `=` |
| TAG (Type 8) | `eqAT`, `eqDT` (grid division: `kdEqT`) | a candidate: a digit stands to its left and no guard fired |
| CONFIRM (Type 6) | `eqC` (+ −), `eqX` (×), `eqD0` to `eqD9` (÷ by one digit), `kdEq` (grid division) | **recognised**: the whole expression passed the left-boundary and syntax checks |
| CONFIRM | `equal` again | the candidate was rejected (left boundary, hyphen guard, an operand over its limit, a chain of five or more operands) |
| SEAL | `eqDone` | the last forward pass reached this `=` |
| REVEAL_EQ | `eqShown` | the result is visible and complete: plain `=` |

The shipped display map lists 16 glyphs that draw `=?`: `eqC`, `eqX`, `eqD0` to `eqD9`, `eqDone`, `kdEq`, `kdEq0` and
`kdEqR` [glyphcalc/build/GlyphCalc-Regular.display.json, key `qmark_glyphs`; measured v3.2].

### 4.13.3 The construction

1. A recognised `=` draws `=?`: a condensed `=` and a full-height `?` side by side, inside the `=`'s own cell, so the
   advance is unchanged. The drawing was picked from a contact sheet (design D, "`stacked:D`").
2. The TAG candidates `eqAT` and `eqDT` stay plain. CONFIRM turns most of them back into `equal` (dates such as
   `2024-12-23=`, `x1=`). Marking them would put a `?` on text that is not an expression whenever a cut lands in TAG or
   CONFIRM.
3. **REVEAL_EQ** (Type 8, IgnoreLigatures, right after REVEAL) has one rule: `rsub eqDone' @VISIBLE_FINAL by eqShown`.
   With IgnoreLigatures the leading blanks `bq` are skipped, so the glyph it looks at is the leftmost result glyph.
4. The display text of every `=?` glyph stays `=` (post name `uni003D.*` in v3.0, `u003D.<n>` since v3.1), so copy,
   paste and PDF text read `=`. The mark is not text.
5. Cost: +2 glyphs, +1 lookup, +1 rule, +44 bytes of GSUB; no measurable time and no sanitizer change [D57].

*Rejected drawings.* A two-cell drawing (an `=` and an underlined `?`) lost line breaks in Apple PDFKit (26 of 30
lines). A small `?` above the `=` was a dot at 20 px. The chosen drawing reads as `=?` from 12 px and passes the PDF
layer, 30 / 30 and PDFKit 30 / 30 [D57].

### 4.13.4 The fail-closed guarantee

*Claim.* A plain `=` never stands next to anything but the complete, correct result. [ARGUED; VERIFIED-EMPIRICALLY]

*Argument* [research/v3-qmark-v2.md §3]. REVEAL_EQ turns `eqDone` into the plain `=` only if the glyph after the blanks
is a visible result glyph. REVEAL makes a sealed glyph visible only when its right neighbour is visible (D36), starting
from the END glyph that SEAL wrote. So a visible leftmost result glyph means that every result glyph is visible. SEAL
writes the END of an expression only after it has sealed every glyph before it, so a visible END means that every
computing pass finished for that expression (D33, D51). Therefore a plain `=` implies the full, correct result. The
mark is removed by the same event that shows the result, so no cut can leave a plain `=` beside a partial result.

The cut-point table of the design note gives what one expression shows, by the lookup running at the cut and by engine
class (at most 11.x: an exhausted budget refuses nested calls; 12.0 to 15.1: the forward pass at the cut stops, later
forward passes are skipped; 15.2 and newer: every pass stops at the cut glyph). Read against the claim:

- **Plain `=` with blocks or partial digits: argued impossible** on every engine class (ARGUED, Section 4.18).
- **`=?` with the full correct result: possible** on 15.2 and newer (a cut in REVEAL or REVEAL_EQ). The result is
  right and the mark only says "unsure".
- **A bare `=` on a recognised expression: possible** when the cut is in GLUE, TAG or CONFIRM before CONFIRM confirmed
  the `=`. That is the old behaviour: a gap in the signal, never a wrong number. It is 12 to 13% of the no-result cases
  [D57].
- **`=?` on text that is not an expression: impossible.** Only confirmed `=` glyphs draw it, and CONFIRM confirms an `=`
  only after its leftmost element passed the boundary rule in the same pass.

Other limits stated by D57: a bare `=` also stays for × and ÷ with A over 20 digits (the left boundary of such an A
cannot be checked, because TAG stops counting at 21 digits, so marking it could mark text that is not an expression);
and, from RT8 K3, for a divisor of more than 3 digits [D62]. RT7 found one new problem, F5: `=?` beside a written answer
after a host run split (a false mark; host splits only) [D60].

*Evidence* (MEASURED). 0 misleading marks and 0 false marks in all 24 engine sweeps and both uharfbuzz sweeps of v3.0
(HarfBuzz 2.6.4 to 15.2.0, both fonts, plain and `ss02`). Every cut in the tiered passes and in NORMALIZE leaves `=?`.
The proof (D59) models `=?` as `=` plus a mark, so a mark left next to a result breaks it: with REVEAL_EQ removed, 27 of
27 shapes were refuted [D57].

### 4.13.5 Worked example: `1000/37=`

The `=` through the pipeline, from the stream of Section 4.14.7 [measured v3.2, §4.A]:

| After | The `=` | Right of it |
|---|---|---|
| TAG | `kdEqT` (candidate, plain `=`) | nothing yet |
| CONFIRM | `kdEq` (recognised, draws `=?`) | nothing |
| PAD | `kdEq` | 20 quotient rods `kdqrod20 ... kdqrod1`, `kdptrod`, 8 `kdfrod`, `kdmkrod` |
| ZEROS | `kdEq` | hidden digits: `bq` x18 `h2 h7 hPoint hBar0 hBar2 hBar7` and blanks |
| SEAL | `eqDone` (draws `=?`) | sealed glyphs, then `res` for the last one |
| REVEAL | `eqDone` | `res2 res7 resPoint resBar0 resBar2 resBar7`: all visible |
| REVEAL_EQ | `eqShown` (plain `=`) | the same six visible glyphs |

Stopping the lookup list after any pass before REVEAL_EQ gives `=?` beside whatever that pass left, and REVEAL_EQ is the
only pass that makes it plain.

### 4.13.6 Related fixes from the red-team rounds (D60)

RT6 and RT7 found three places where an expression could be split or misread by characters that no lookup covered
[D60]:

- **Keycap (RT6-A A2, RT6-B B2).** The uncovered combining keycap U+20E3 inside an operand started a new operand, a WRONG
  result in Regular. v3.0 covers U+20E3 (as a key frame) and VS16 (no outline, no advance) as inert glyphs, as D54 did for
  other characters. `1⃣000/7=` and `1️⃣2+3=` now show nothing on HarfBuzz and CoreText. The fix does not reach Chrome and
  Firefox, which pick an emoji fallback font for the sequence and split the run (RT7 F2).
- **Hidden default ignorables (RT7 F1).** The code points TAG U+E0020 to E007F, FVS U+180B to 180D and U+180F split an
  expression inside one HarfBuzz run (WRONG on every HarfBuzz). The 100 code points now map to one inert zero-advance
  glyph (`hiddenignorable`): 0 new lookups, 0 new subtables. RT7's F1 sweep went from 636 of 2,550 (Regular) and 18 of
  2,540 (Strict) wrong to 0 on four HarfBuzz versions (research/RT7-fix.md). `2+2=\u180b 5` still shows `2+2=4 5` (a
  documented limit; closing it needs new subtables).
- **Host run splits and others** (Firefox, WebKit; HarfBuzz 2.6.4 skipping CGJ and VS16; CoreText over 10,240 UTF-16
  units) are host behaviour, documented and not fixed (Chapter 6).

---

## 4.14 Division by two and three digits: long division in a raster grid (D58, D62)

Section 4.7 divides by one digit with a remainder transducer, because one pass can carry a remainder from the left to
the right when the divisor is a single digit. A divisor of two or three digits needs the remainder to be compared with
a multi-digit number at every step. v3.0 builds that as a grid of Type 8 passes, in the way Section 4.6 builds the
multiplier. v3.0 handled divisors of two digits (K = 2, D58). v3.1 handles three (K = 3, D62). v3.2 changed only the
order of subtables (Section 4.16). This section describes the shipped K = 3 grid. The design notes are
`research/v3-div-v2.md` (K = 2) and `research/v3-compact.md` (K = 3).

### 4.14.1 What the font does

For `A / B =` or `A ÷ B =` with A of 1 to 20 digits and B of two or three typed digits (a leading zero is allowed), the
font shows the quotient as a decimal [D58; D62]. The display was the author's choice, option (c) of three:

- if the remainder reaches 0, or repeats, within 8 fraction digits, the exact decimal with a bar over the repeating
  digits: `1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`, `84/12=7`, `1000/123=8.1̅3̅0̅0̅8̅`;
- otherwise the first 8 fraction digits, cut and not rounded, followed by the cut marker `…`: `1/97=0.01030927…`;
- `5/00=E` for a zero divisor; a one-digit divisor keeps the D55 path of Section 4.7;
- with the stylistic set `ss02`, every grid division shows the remainder form: `1000/37=27r1`, `1000/123=8r16`.

A divisor of four digits shows nothing. A divisor longer than three digits (`5/0007=`) shows a bare `=` and not `=?`
(RT8 K3) [D62]. Dates such as `12/25=` now compute as a division (`0.48`). That is a policy question and not an engine
error; the user decided to keep it (D60 RT6-B B3, D61).

The terms used below. A **phase** is the part of the line that handles one digit of A. A **block** is the glyphs of one
phase. A **slot** holds one digit of A before it becomes a block. A **rod** is a result glyph placed after the `=`,
as in Section 4.5. The **divisor width** K is the number of divisor digits the grid has room for.

### 4.14.2 The construction: non-restoring division in a raster scan

*Long division.* School division takes the digits of A from the left. For each digit it brings the digit down beside
the remainder, finds how many times B goes in (the quotient digit), and keeps what is left. The grid has one phase for each
digit of A, and then 8 more phases that bring down a 0 each, to continue into the fraction. Phase j of the fraction gets
the digit d_j and the remainder r_j from r_(j−1), where r_0 is the integer remainder.

*One phase.* A phase is a **non-restoring** division step with binary trial weights. It has five rows of K + 2
cells: the rows 8B, ±4B, ±2B, ±B and a correction row, with a head glyph between rows [research/v3-div-v2.md §1.2]. (The
reading that the weights 8, 4, 2 and 1 reach every digit from 0 to 9 is ours; the source does not say it. It is an
inference.) Numbers are in ten's complement over K + 2 digits; a number is negative when its top digit is 5 or more;
carries are signed and lie in [−8, 8]. The quotient digit is the partial sum carried in head 4 of the phase.

*Why it is one pass.* The raster-scan lemma of Chapter 3, which Section 4.6 uses for the multiplier, says that one Type 8 pass can evaluate a
two-dimensional local recurrence in raster order. Here the recurrence has two parts. A cell takes its carry from its right
neighbour (distance 1). A row takes its operation from the sign of the row before it, which is the last cell written in
that row, K + 3 glyphs to the right. So the rows must be laid out row by row. A column-major layout would make the
distances independent of K, but then the next row's operation would not yet be known [research/grid-b.md §1]. Type 8
processes the line from right to left, so by the time a cell is computed everything on its right is final (Section 4.1).
The most significant phase is the rightmost block, so every pass meets the phases in long-division order. The row sign
makes this a **carry-save** scheme in the sense of Claim 4.6: each cell keeps a digit and a signed carry for the cell on
its left, and no carry ripples along a row.

*Block size.* A block has 5 rows of K + 2 cells and 4 heads: 5(K + 2) + 4 = **5K + 14 glyphs** after the trims of
Section 4.14.7. Before the trims it also had a dividend glyph: 5K + 15 [research/v3-div-v2.md §1.2; research/grid-b.md §1].
At K = 3 a block is 29 glyphs, which is what the measured stream shows (Section 4.14.8).

The line, with A and B of the example's shape (the null slots and the rods are explained below):

    A  op  [frac 8] .. [frac 1] [slot 1] .. [slot |A|]  null .. null  B(K)  =  q_20 .. q_1  pt  f_1 .. f_8  mk

### 4.14.3 The passes

The grid has 18 top-level lookups under `rlig`, one display lookup under `ss02` (D58 counts 19 with it) and one nested
lookup. Rules and subtables are from the shipped v3.2 Regular font
(`glyphcalc/build/GlyphCalc-Regular.stats.json`; subtables read from the compiled GSUB) [measured v3.2]. Flags: IL is
IgnoreLigatures, IM is IgnoreMarks, "set" is a mark filtering set.

| Lookup | Type, flag | Rules | Subtables | Reads | What it does |
|---|---|---|---|---|---|
| KDIV_UNPAD_A | 1, nested | – | – | – | called from PAD_OPERANDS: rewrites A's first digit so PAD inserts no padding (trim 1) |
| KDIV_COPY | 8, none | 221 | 221 | A digit t at distance 2t | slot t reads A digit t; a slot with no digit becomes a null |
| KDIV_EXPAND | 2 | 20 | 1 | – | each slot becomes its phase block; slot 1 also gets the 8 fraction phases |
| KDIV_FILL_B | 8, IM | 31 | 31 | B at K; the row to the right at K + 3; the previous phase at K + 2 | every cell gets its divisor digit |
| **KDIV_CASCADE** | 8, none | 400 | 400 | right neighbour at 1; previous row at K + 3 | every cell and head of every phase, in one pass |
| KDIV_QREAD | 8, IL + set | 220 | 220 | head 4 of slot p at 2(N − p + 1) | quotient rod p reads its digit |
| KDIV_RREAD | 8, IL + set | 20 | 20 | slot 1's final row at 2N + K + 2 | remainder rods (`ss02` layout) |
| KDIV_EQ0 to EQ8 | 8, IL + set | 8, then 34 each | 8, then 34 each | the same column p phases away, p(K + 3) | EQ0: is r_j = 0? EQp: is r_j = r_(j−p)? |
| KDIV_DECIDE | 8, IL + set | 11 | 11 | previous phase at K + 3 | the first event so far |
| KDIV_STATUS | 8, IL + set | 14 | 14 | – | digit and status of each fraction phase |
| KDIV_FREAD | 8, IL + set | 171 | 171 | head 4 of fraction phase k at 2N + 2k + 1 | marker, fraction rods and point rod read their digits |
| KDIV_FORM | 1, under `ss02` | 1 | 1 | – | turns `kdEq` into `kdEqR`: the remainder form |

Reads that do not depend on K are those of COPY, QREAD and FREAD; the comparison passes depend on K because a phase is
K + 3 glyphs in their view [research/grid-b.md §1]. The longest division context in the shipped Regular font is 59
glyphs (stats `longest_div_context`), under HarfBuzz's limit of 64 glyphs (research/v3-div-v2.md §1.5).

**The grid lookups sit between MUL_READ and LOCAL.** They are Type 8 passes, except KDIV_EXPAND (Type 2, context-free) and
KDIV_FORM (Type 1), so SEAL is still the last forward pass and the argument of Section 4.10 holds for them. The only nested call is KDIV_UNPAD_A. If HarfBuzz 11 or
older refuses it after an exhausted budget, A stays padded and the old pad rule of COPY still produces the null slots
(0 WRONG in the sweeps) [D62].

### 4.14.4 CASCADE: carry-save rows

KDIV_CASCADE is the one pass that does the arithmetic. It writes every cell and every head of every phase. A cell's glyph
carries the new digit and a **carry tag** (the shipped font has 19 groups of operation and carry, for example `A0`, `A1`,
`Sm1`, `S0`, `I0`). The stream of Section 4.14.8 shows them: `kdvo9_Sm1` is a cell with digit 9 and tag `Sm1`; the
heads are `kdhd{row}_{digit}_{sign}`. Row 1 of a phase reads the final row of the previous phase at K + 3, which hands the
remainder from phase to phase. CASCADE has 400 subtables, so it is also the largest lookup; this is why the order of its
subtables matters (Section 4.16).

### 4.14.5 The decide and status passes: the bar and the cut marker

The display needs to know, for the fraction, whether the decimal ends, whether it repeats and where. Three kinds of pass
compute this from the remainders, in a **comparison view**: the final-row cells are GDEF marks and the passes use
IgnoreLigatures with a mark filtering set of those cells, so a phase looks like `[c_(K+1) .. c_0] head4`, K + 3 glyphs
[research/v3-div-v2.md §1.5].

1. **EQ passes (right to left).** EQ0 tests r_j = 0. EQp, for p = 1 to 8, tests r_j = r_(j−p): each cell compares its
   digit with the digit in the same column p phases to the right, and with the verdict of its own right neighbour, so the
   cell c_(K−1) holds "all K digits equal" and the cell c_K records the match. Every rule spells out each glyph between
   the two phases, with no wildcards, so a phase j < p can never match and no rule can reach another expression.
2. **DECIDE.** The top cell of each phase reads the one of the previous phase and keeps the **first event**. The state
   is `pre` (nothing yet), `evZ` (r_j = 0: the decimal ends after d_j), `ev{p}` (r_j = r_(j−p): the repetend is
   d_(j−p+1) to d_j) or `post` (an event happened earlier).
3. **STATUS.** Head 4 of fraction phase k becomes the digit d_k with a status: hidden (H) if the phase is after the
   event, plain (P) if the decimal ended, barred (B) if k lies inside the repetend, and cut (C) for phase 8 if no event
   happened at all.

*Why the first repeat gives the repetend.* The digits are a function of the remainders, so once r_j = r_(j−p) with all
earlier remainders different, the digits d_(j−p+1) to d_j repeat for ever. Up to the first event the match is unique, so
the order of the EQ passes does not matter there [research/v3-div-v2.md §1.5]. This is the elementary property that D55
uses for one-digit divisors (a bounded pre-period and period). We call the argument PROVEN as an arithmetic fact; the font's
agreement with it is VERIFIED-EMPIRICALLY (Section 4.14.9).

### 4.14.6 Read-out, the marker and the abort rule

KDIV_QREAD fills the 20 quotient rods from head 4 of each slot. KDIV_FREAD fills the fraction rods and the point rod. The
**marker rod** reads the status of phase 8 and becomes blank only if that status proves an end (H, P or B); otherwise it
becomes the cut marker `hCut`. FREAD works from right to left, so the marker is written first. That makes it the last result
glyph, which is where SEAL puts its END. The abort rule follows [D58]:

> No abort can show a digit of a cut decimal without the marker.

The argument of the design note, in three steps [research/v3-div-v2.md §4.1]. (1) FREAD is Type 8 and writes the marker
first. On HarfBuzz 12 and newer a cut inside it leaves the later forward passes, SEAL among them, unrun; on 15.2 and newer
it stops everything. So whenever SEAL runs, the hidden result is complete: `h{q}.. hPoint h{d}.. hCut`. (2) SEAL writes
the last glyph of the run visible, the END. For a cut decimal that glyph is `hCut`, so the END is the visible `…`. A cut
SEAL leaves no END. (3) REVEAL ripples right to left from the END, so every visible digit has the marker to its right. An
exact result never shows the marker: status C exists only for phase 8 when no event was found, and the marker rod is blank
exactly when phase 8 is H, P or B.

*The empty glyph.* In the `ss02` layout a remainder with leading zeros (`10001/1000=10r1`) needs an empty result glyph
`hNull`, because blanks would stop REVEAL. The first drawing of its sealed form was a block, and 520 shapings of `1/10=`
then showed `▮▮▮▮▮1`, a misleading number of digits. This added a rule to the D51 family: **a sealed glyph may draw a
block only if its revealed form draws a character.** The sealed marker draws three small squares, which cannot be read as
a digit or a point [D58; research/v3-div-v2.md §1.4, §1.6].

### 4.14.7 K = 2 to K = 3, the trims, and why K = 4 does not fit

**What limits K.** Two resources: the growth of the line (CoreText skips every later lookup beyond 128 times the input,
and the design target is 64 times, D29), and the number of GSUB subtables (HarfBuzz's sanitizer keeps 8 walks only up to
2,048 subtables, 16,384 divided by the subtables rounded down; D56; research/v3-compact.md §1.2). The hard limit is the
sanitizer's 16,384 subtables, above which the whole GSUB is dropped [research/01 §7.4]; 8 walks and 64 times are the
project's design targets.

**The growth formula.** The shortest line, `1/10=` (5 characters), has the most growth, because the 8 fraction phases are
laid out whatever the value of the remainder. Its glyph count before the trims is

    3N + 46K + 146       (N = 20)        K = 2: 298    K = 3: 344    K = 4: 390
    growth:                               59.6 times    68.8 times    78.0 times

[research/v3-div-v2.md §1.3; research/v3-compact.md §2.1; the build's formula, which "matches uharfbuzz's glyph count
exactly"]. The grid itself is (|A| + 8) phases of 5K + 14 glyphs (5K + 15 before the trims).

**The trims** (`--div-trim`) take 28 glyphs off `1/10=` [research/v3-compact.md §2.1]:

1. *A is not padded.* A new nested Type 1 lookup, KDIV_UNPAD_A, rewrites A's first digit so that PAD inserts no padding
   (−19 glyphs for `1/10=`); COPY gets a last context-free rule that gives a slot with no A digit a null.
2. *No dividend glyph.* Row 1's cell c_0 carries the dividend digit itself (110 new glyphs replace the 10 dividend glyphs),
   so no phase has a dividend glyph (−(|A| + 8), which is −9 for `1/10=`). The comparison passes ignore ligatures, and the
   dividend glyphs were ligatures, so none of their distances change.

Net: +100 glyphs and +1 lookup. With the trims the count becomes 2N + 46K + 138 (the two trims remove N + 8 glyphs for any |A|: N − |A| padding slots and |A| + 8 dividend glyphs), which we checked against the table of the
design note: K = 2 gives 270 glyphs (54.0 times), K = 3 gives 316 (63.2 times), K = 4 gives 362 (72.4 times). The check is
ours; the three growth figures are the note's. On the shipped v3.2 font, `1/10=` shapes to 316 glyphs [measured v3.2], as
the formula says.

| Regular | glyphs | subtables | GSUB bytes | worst growth `1/10=` | sanitizer walks |
|---|---|---|---|---|---|
| v3.0, K = 2 (shipped) | 4,005 | 2,042 | 303,168 | 59.6 times | 8 |
| K = 3, no trims | 4,026 | 2,134 | 313,688 | 68.8 times, over the target | 7 |
| K = 3, trims, no compaction | 4,126 | 2,157 | 316,738 | 63.2 times | 7 |
| **K = 3, trims and compaction (v3.1, v3.2)** | **4,126** | **1,990** | **317,464** | **63.2 times** | **8** |
| K = 4, trims and compaction | 4,147 | 2,082 | 329,638 | 72.4 times | 7 |

[research/v3-compact.md §2.2, MEASURED]. Only the combination of trims and compaction works: the trims bring the growth
under 64 times but add subtables, and compaction keeps the subtables but not the growth. Section 4.15 describes the
compaction.

**Why K = 4 does not fit.** It misses both design targets; Chapter 3 §3.12 derives the bound (Proposition 8). The built
K = 4 font has 72.4 times growth, and 64.8 times on paper with one more trim (ESTIMATE), against the target of 64; both are
below CoreText's cap of 128. It has 2,082 subtables, over the 2,048 that keep 8 sanitizer walks (the sanitizer itself
fails only at 16,384) [research/v3-compact.md §2.1, §2.2; D62]. The project ships neither, so four-digit divisors show
nothing. K = 4 is therefore excluded by the targets the project set, not by an engine limit.

**The margin at K = 3.** The shipped font has 58 subtables below the 8-walk budget (1,990 of 2,048; 12.15% of the sanitizer's cap of 16,384). A
feature that adds more loses a walk [D62].

### 4.14.8 Worked example: `1000/37=`

Streams from the shipped v3.2 Regular font, one row per pass, by the method of Appendix 4.A [measured v3.2, §4.A].

| After | Glyphs | What changed |
|---|---|---|
| GLUE | 8 | `one zero zero zero slash three seven equal` |
| TAG | 8 | `aT1_4 aT0_3 aT0_2 aT0_1 opT_slash kdT3_2 kdT7_1 kdEqT`: A tagged with positions 4 to 1; B (`kdT`) tagged with positions 2 and 1 |
| CONFIRM | 8 | `aF1_4 aV0 aV0 aV0 kdOp_slash kdF3_2 kdV7 kdEq`: operator confirmed as a grid division; `kdEq` draws `=?` |
| PAD_OPERANDS | 8 | `aV1 aV0 aV0 aV0 ...`: KDIV_UNPAD_A rewrote A's first digit (no padding will be inserted) |
| PAD | 59 | A (4), `kdOp_slash`, 20 slots `kdslot1 .. kdslot20`, `kdpad kdV3 kdV7` (B padded to K = 3), `kdEq`, 20 quotient rods, `kdptrod`, 8 `kdfrod`, `kdmkrod` |
| KDIV_COPY | 59 | slots 1 to 4 read A's digits: `kdcpL0 kdcp0 kdcp0 kdcp1` (slot 1 is the units digit); slots 5 to 20 become `kdnull` |
| KDIV_EXPAND | 403 | 12 blocks of 29 glyphs (8 fraction phases and 4 slots) replace the 4 slots: 59 − 4 + 12 × 29 = 403 |
| FILL_B to FREAD | 403 | the length does not change again |

The line grows from 8 to 403 glyphs, 50.4 times (ours; the counts are measured). Reading the blocks after KDIV_STATUS,
from the right (the most significant phase) to the left. "Final row" is the three remainder cells of a block:

| Block (right to left) | Brings down | Final row | Meaning | Digit and status |
|---|---|---|---|---|
| slot 4 | 1 | `001` | 1 = 0 × 37 + 1: q0, r1 | integer |
| slot 3 | 0 | `010` | 10 = 0 × 37 + 10: q0, r10 | integer |
| slot 2 | 0 | `026` | 100 = 2 × 37 + 26: q2, r26 | integer |
| slot 1 | 0 | `001` | 260 = 7 × 37 + 1: q7, r1; `kdptF`: a point follows | integer |
| fraction 1 | 0 | `010` | 10: d1 = 0, r10 | `kdfd0B`, `kdDpre` |
| fraction 2 | 0 | `026` | 100: d2 = 2, r26 | `kdfd2B`, `kdDpre` |
| fraction 3 | 0 | `001` | 260: d3 = 7, r1 = r_0, so `kdDev3` | `kdfd7B` |
| fractions 4 to 8 | 0 | `026 010 001 026 010` | digits 2 0 7 2 0, after the event | `kdfd..H`, `kdDpost`: hidden |

(The remainders `001 010 026` are read from the stream's cells `kdc0_0 kdc0_0 kdc1_0` and so on; the arithmetic in the
"Meaning" column is ours and agrees with them.) The event at phase 3 is `ev3`: r_3 = r_0, so the repetend is d_1 d_2 d_3
= 027, barred. The quotient rods read the heads: `kdqr0` 18 times, `kdqr2`, `kdqr7`. ZEROS then writes the hidden
result:

    ZEROS     kdEq  bq x18  h2 h7 hPoint hBar0 hBar2 hBar7  bq x6
    SEAL      eqDone  bq x18  hs2 hs7 hsPoint hsBar0 hsBar2 resBar7  bq x6
    REVEAL    eqDone  bq x18  res2 res7 resPoint resBar0 resBar2 resBar7  bq x6
    REVEAL_EQ eqShown bq x18 res2 res7 resPoint resBar0 resBar2 resBar7  bq x6

which draws `27.0̅2̅7̅`. The marker rod is blank (the six `bq` at the end are the marker and the five unused fraction
rods) because phase 8's status is H: an end was proven. SEAL, which ignores ligatures and so skips the blanks, wrote the END on
the last glyph that is not blank, `resBar7`. Had the decimal been cut, that glyph would have been the marker `…` (the rule of
Section 4.14.6).

### 4.14.9 Cost and evidence

*Size* (Regular, MEASURED): K = 2 grid against the same tiered engine without it: +595 glyphs (D58 counts 4,004 after the grid; the compiled v3.0 tag has 4,005), +19 top-level lookups,
subtables 744 to 2,042, GSUB +113.9 KB, WOFF2 +18.8 KB [D58]. K = 3 with the trims and compaction against v3.0: glyphs
4,005 to 4,126, GSUB 303,168 to 317,464 bytes, WOFF2 58,592 to 59,720 bytes (+1,128 including the shorter glyph names of
Section 4.15) [D62].

*Speed* (uharfbuzz 15.0, median per line). In v3.0 a grid division took 0.6 to 1.7 ms [D58]. By release:
`1000/37=` 620 to 640 µs in v3.0, 845 µs in v3.1 (K = 3 made every grid division about 35% slower), 495 µs in v3.2
(Section 4.16). `129+871=` is 68 µs in both [D58; D62; D63].

*Correctness* (MEASURED, K = 3 fonts): `test_div_v2` 150,110 lines per style, 0 failures (exhaustive over |A| up to 3 and
|B| up to 3, with an independent property check); every A and B in 0 to 999, plain and `ss02`, 2,000,000 of 2,000,000
(grid-b, on the v3.2 order); CoreText 3,580 of 3,580 with streams equal to HarfBuzz; RT8 checked about 530,000 divisions
against Python's `Fraction`: 0 WRONG, 0 false marks, 0 misleading [D62; D63; research/grid-b.md §4.2].

*Abort safety.* RT6-B, on the K = 2, 4 and 8 prototype, found 0 WRONG in 770,969 forced budget cuts and 36,732 output-cap
stops. At K = 3, the forced-abort sweeps gave 0 WRONG of 17,283 shapings (Regular) and 24 engine sweeps with 0 WRONG, 0
misleading, 0 false marks; pending blocks only on HarfBuzz 15.2.0 [D58; D62].

*Limits.* On HarfBuzz 2.x a line of about 21 to 26 or more short divisions shows nothing (the output cap, D38), and some
counts of twenty-digit divisions by two or three digits show nothing on 2.6.4 (windows such as 10, 15, 22 to 23). The line
is blank, never wrong [D62]. On HarfBuzz 14.x a grid division is the heaviest line in the operation budget (28.9% on
14.2.1 for `00000000000/473=`, with 3.5 times of headroom) [D62; D63]. The bar, the marker and the answer are not text.

---

## 4.15 GSUB compaction (D62)

### 4.15.1 Why it was needed

K = 3 adds subtables, and the sanitizer keeps 8 walks of the GSUB only up to 2,048 of them (Section 4.14.7). In the v3.0
Regular font 1,783 of 2,042 subtables were Type 8, and a Type 8 subtable holds exactly one rule, so the Type 8 count is the
rule count [research/v3-compact.md §1.1]. The question was whether the subtables could be merged without changing what
the font shapes. The answer is yes, with two merges, and the claim is tested by measurement, not by proof.

### 4.15.2 The merges (`--compact-gsub all`)

1. **Type 8 merge.** Two Type 8 subtables with the same backtrack and lookahead coverages and disjoint inputs become one
   subtable. A rule may move earlier only past subtables whose input coverage does not meet its own, so for every glyph
   the first subtable that can match is unchanged. Few rules qualify: in COPY, CASCADE, QREAD, FREAD and the EQ passes
   every rule's context carries information (a digit at a distance), so no two share one.
2. **Type 6 format 3 to format 2.** feaLib picks the chain-context format with the fewest bytes, not the fewest subtables,
   so CONFIRM's 100 rules were 100 format 3 subtables. A run of format 3 subtables becomes one class-based format 2
   subtable when, in each role (backtrack, input, lookahead), the coverages are pairwise equal or disjoint. Every coverage
   becomes one class, class 0 stays unused, and a glyph is in class c exactly when it was in that coverage, so the rules
   of one first class keep their order.

Class-based contexts for Type 8 are impossible: Type 8 has only format 1. Turning a Type 8 pass into a forward Type 6 with
class rules would merge hundreds of rules but would give up the abort-immunity rule of D32 (every pass after the
insertion is Type 8) and change what every cut shows, so it is not a compaction [research/v3-compact.md §1.2].

*Measured result.* In the v3.2 Regular font, compaction saved 55 subtables by the Type 8 merge and 112 by the format 2
change (Strict: 55 and 114) [stats `subtables_saved_by_compaction`]. Without it the K = 3 font has 2,157 subtables; with it
1,990 (2,157 − 55 − 112 = 1,990). In the shipped font CONFIRM has 100 rules in 24 subtables and TAG 90 rules in 89
[measured v3.2, from the compiled GSUB].

### 4.15.3 Behaviour identity, by measurement

Compaction is not shown by a proof. It is shown to change nothing visible, in four ways [research/v3-compact.md §1.3; D62]:

| Check | Regular | Strict |
|---|---|---|
| uharfbuzz 15.0, every line of the suites (exhaustive included), default, `ss01`, `ss02`: glyph IDs, clusters, advances, offsets, success flag and glyph flags | **911,565 shapings, 0 differences** | 911,652, 0 |
| six engines (2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0), 24 sweeps: operations used after the first k lookups, and every planned cut (success flag, operations, glyphs, clusters) | 182,741 cuts, 0 cost and 0 cut differences | 194,290, 0 |
| CoreText: Oracle, streams equal to HarfBuzz | 3,580 of 3,580; 3,571 of 3,571 | same |
| forced aborts: the report against the shipped one | 0 WRONG; every field identical | same |

The default build with the flags off is byte-identical to v3.0 [D62]. RT8 made 147,530 more comparisons against v3.0, with 0
unexplained differences.

*Why it holds.* An engine checks a subtable's input coverage before its context, and neither merge changes which context
is tried for a glyph or how often. HarfBuzz 15.2 walks a format 2 rule set on its own fast path, which charges skipped
runs by count; on these fonts that costs exactly the same as the format 3 subtables, as the 15.2.0 rows show. That is a
measurement on this font, not a theorem: a later grammar change must run the comparison again [research/v3-compact.md §1.3;
D62 Risks].

### 4.15.4 What it does not do

- *It does not shrink the file.* Measured on v3.0 Regular: WOFF2 +660 bytes (+1.1%), GSUB +332 bytes. Brotli compresses the
  many small similar subtables as well as the fewer large ones. What compaction buys is **subtables**: 2,042 to 1,894 at
  K = 2 (−148), which is the headroom K = 3 needs. WOFF2 differences under about 1% are noise [research/v3-compact.md §0].
- *Unwrapping the Extension lookups* (an experiment) saves 7.7 KB of GSUB but only 168 bytes of WOFF2, and the packer must
  promote 55 of 163 lookups back to Extension. D8 chose all-Extension for safety on CoreText and DirectWrite, which were not
  tested with a mixed table. Not adopted.
- *Dropping the identity substitutions* (1,788 of 64,094 mappings) is not behaviour-identical: an identity match stops later
  subtables for that glyph. They stay.

### 4.15.5 Unique short glyph names (D62)

v3.1 also changed the glyph names, for size and for tools. Every glyph that the cmap does not reach is named `u` plus the
code point it stands for plus a counter (`u0020.1`, `u0031.43`); the part before the dot keeps PDF text extraction working
(D49 C-1), and every name is unique. This saves about 1.6 KB of WOFF2 against v3.0-style names (RT8-N: 1.4 to 2.1 KB). Two
cheaper schemes were **rejected after red-teaming**: shared names (every non-cmap glyph `uniXXXX`, repeated; about −4 KB)
make PostScript output draw the last glyph of a repeated name (`129+871=1000` would print as `129+871=` plus a row of `1`s, 91
of 142 runs wrong; the PostScript was measured, the drawing simulated) and make Apple FontValidator reject the font; post format 3 (no names) saves 5.1 to 5.4 KB but breaks PDF
text from Safari and Firefox (178 mismatches). The build writes a glyph-ID map (`<font>.glyphids.json`, never shipped) that
the tests read by glyph ID [D62; research/RT8-names.md]. This is also why the streams in this chapter are named from that map.

---

## 4.16 Subtable order as a performance lever (D63)

v3.2 changed nothing that the font draws, nothing in its size, and no rule. It changed the order of subtables inside two
lookups, and the division got 30 to 50% faster. This section says why that is safe and where the speed comes from.

### 4.16.1 The observation: 83 failing subtables per cell

KDIV_CASCADE was about two thirds of a grid division's time: 435 µs of 636 µs for `1000/37=` on v3.0, and 573 µs of 859
µs on v3.1 [research/grid-b.md §2; profile by building one copy of the font for each prefix of the lookup list and
differencing the medians]. Its rule count had not grown (409 to 400 subtables). The cost was in the order of the subtables.

A lookup tries its subtables in order, and the first that matches a glyph wins (Chapter 3). In CASCADE all the subtables
of a group share one input coverage, so HarfBuzz's per-subtable digest, which rejects a subtable by its input glyphs, rejects
none of them. Each failing subtable still costs a walk over its context. The group "rows 2 to 5 and final, c_j" has 190
subtables, ordered by carry tag (Sm8 to S0, A0 to A8, I0) and then by digit 0 to 9. The measured frequencies, over 300 random
divisions (72,150 cells), were very uneven:

- carry tags: A0 17,660, A1 16,658, Sm1 14,139, S0 5,666, A2 4,191, ..., I0 615, and A5 to A8 never;
- digits: 9 19,190, 0 15,168, 8 6,853, ..., 3 3,551.

The commonest tags sat in the middle of a 19-tag list, and the commonest digit, 9, was tried last. A cell tried on average
**8.3 tag groups of 10 subtables, failing at distance 1, and then 4.9 failing walks of K + 2 glyphs: about 83 failing
subtables before its own** [research/grid-b.md §0, §2]. In frequency order the averages fall to 2.7 tag groups and 2.9
failing walks.

### 4.16.2 The change, and the correctness condition

`--grid-order frequency` orders the subtables **inside groups of mutually exclusive rules** [research/grid-b.md §4]:

1. KDIV_CASCADE: carry tags in the order A0, A1, Sm1, S0, A2, Sm2, A3, Sm4, Sm3, Sm6, Sm5, Sm7, A4, Sm8, I0, A5 to A8, and
   digits in the order 9, 0, 8, 6, 2, 4, 7, 1, 5, 3. The groups keep their order.
2. KDIV_FREAD: each fraction rod tries its hidden rule first. A rod after the end of an exact decimal then walks one rule
   instead of 21.

**The condition.** Let S_1 to S_n be the subtables of a group. If for every pair there is a position of the context where
the two coverages are disjoint, then no glyph sequence matches two of them. Then at most one subtable matches at any
position, so the first-match rule gives the same answer in every order. If two subtables can match the same glyphs, order
decides the result, and moving one earlier is a change. This is a one-line argument from the first-match semantics; we
state it as a lemma and mark it PROVEN under the model of Chapter 3. **Exclusivity is the whole correctness condition.**
Frequencies decide only speed.

### 4.16.3 The static proof (RT9)

The red team did not trust the argument for the shipped font. RT9 checked the condition mechanically
[research/RT9-order.md H1]:

- Two lookups differ from v3.1: KDIV_CASCADE and KDIV_FREAD. The other 162 lookups are byte-identical. Each holds the same
  multiset of subtables, so only the order changed.
- CASCADE: 400 subtables, 369 moved, 79,800 pairs, of which **11,901** were inverted by the reorder. All 11,901 are disjoint
  at some backtrack, input or lookahead position. The 90 pairs that do overlap (a row-1 digit rule and its no-lookahead
  fallback) keep their order.
- FREAD: 171 subtables, 168 moved, 14,535 pairs, **160** inverted, all disjoint, after removing the 765 glyphs the lookup
  ignores. The 170 overlapping pairs keep their order.
- Together 12,061 reordered pairs, 0 conflicts, the same for Regular, Strict and LCD.
- *Negative control.* Swapping one overlapping CASCADE pair gives 9 conflict pairs; swapping one disjoint pair gives 0. The
  checker therefore does catch an overlap.

Under first-match semantics this proves that both fonts substitute identically at every position for every input. It is a
proof that v3.2 behaves as v3.1, not a proof that the division is correct; the division's arithmetic stays tested
(Section 4.14.9).

### 4.16.4 The dynamic evidence

Beyond the proof [research/RT9-order.md H2 to H5, H9; research/grid-b.md §4.2]:

| Check | Result |
|---|---|
| glyph stream after every `rlig` prefix, uharfbuzz (prefixes 25 to 48), Regular and Strict | 299,232 shapes each, 0 differing; a swapped font differs on 111 of 774 configurations |
| per-op cut sweep, 2.6.4, 3.4.0, 11.0.0, 14.2.1, 15.2.0 | 693,660 cut shapings per font: 0 WRONG, 0 misleading, 0 false marks; the sweep files equal v3.1's field by field |
| operation counts, five engines, 78 lines | identical (HarfBuzz charges per glyph and lookup, not per failed subtable) |
| worst operation share on 14.2.1 | 28.908% in v3.1 and in v3.2 |
| sanitizer | 8 walks, 1,990 subtables, GSUB 317,464 bytes, as in v3.1 |
| CoreText | 3,580 of 3,580; streams equal to HarfBuzz; worst growth 63.2 times |
| Chrome, Firefox, WebKit | the same tallies as v3.1 |
| 2.6.4 packed long divisions, 400 lines | same status and glyph stream; the fail-closed windows do not move |

The sanitizer figure follows from the equal subtable count, which is why a pure reorder cannot cost a walk. The claim that
the order changes only speed is therefore ARGUED by the lemma, PROVEN for the shipped fonts by H1 (a mechanical check of the
lemma's premise), and VERIFIED-EMPIRICALLY by H2 to H5.

### 4.16.5 The measured gain

Median per line, uharfbuzz, interleaved runs [D63; docs/releases/v3.2.md]:

| line | v3.1 | v3.2 | note |
|---|---|---|---|
| `1000/37=` | 845 µs | 495 µs | about 41% faster; v3.0 about 620 to 640 µs |
| `1/97=` | 668 µs | 484 µs | |
| `1000/123=` | 835 µs | 475 µs | |
| `129+871=` | 68 µs | 68 µs | not a grid line; unchanged |

RT9's own run on a shared machine gave `1000/37=` 1,075 to 628 µs (−41.6%), `17/50=` 894 to 444 (−50.3%), `1000/123=`
1,129 to 610 (−45.9%), and the controls `1/7=`, `129+871=` and `512*512=` unchanged within 0.1%. A 20-digit dividend
gains less: `12345678901234567890/999=` 2,797 to 2,025 µs (−27.6%). RT9 corrected grid-b's wording on this point
("33 to 43% faster") to say that it holds for short dividends only (RT9 O1). The result: 2-digit divisions are now faster than
in v3.0, and no line is slower. The last claim was checked by a simulation of CASCADE's subtable tries on 3,012 lines, which
reproduced HarfBuzz's output with 0 mismatches and needed fewer or equal tries on every line [research/RT9-order.md H12].

*A small illustration.* RT9 counted that on the 2,019 grid lines the reordered CASCADE needed 0.78 to 0.92 of v3.1's subtable
tries [research/RT9-order.md H12]. How this relates to the 41% gain is our inference and is loose: the try ratio counts every
subtable tried, while the time also depends on how far each failing try walks.

### 4.16.6 A negative result: the divisor-sized grid (2,422 subtables, over 2,048)

The same observation suggested a different fix: size the grid to the divisor, so that a 2-digit division would not pay for the
3-digit grid. Two studies say no [D63; docs/releases/v3.2.md].

- **grid-a** built it two ways. A separate K = 2 grid next to the K = 3 grid ("sized") needs **2,422 subtables**, over
  2,048, so it keeps 6 sanitizer walks, not 8. It does not fit. A K = 2 dummy column inside the K = 3 grid ("shared") fits
  (1,991 subtables) but gains only 3 to 4% over the reorder, for 44 new glyphs and +0.6 KB.
- **grid-b** argued that blocks sized to the divisor are infeasible. CASCADE and FILL_B read at the row stride K + 3, and every
  column of a row is both computed and read: the top cell carries the sign that the head reads, and the next row's same column
  reads every cell. No ignore flag, mark filtering set or ligature skip can hide a column without hiding the value it carries.
  A Type 8 subtable has one context, so a wide rule and a narrow rule never match the same sequence and compaction cannot
  merge them. A narrow copy of the stride-reading passes needs about 760 more subtables (ESTIMATE), about 2,750 in all against
  the 2,048 that keep 8 walks.

So the speed came from the order and not from a smaller grid. The cost of the order is the risk below.

### 4.16.7 Risks

- The order is measured on the present inputs. A grammar change needs the frequencies measured again, for speed only.
  Correctness does not depend on the order as long as the rules of each reordered group stay mutually exclusive, and RT9's
  static check can be run again [D63 Risks].
- The sanitizer margin is unchanged: 58 subtables below 2,048.
- Windows DirectWrite was not run [D63; Chapter 5 §5.5].

---

## 4.17 Constructions kept on paper or as fallbacks

These are not in the shipped font. They are listed so that the shipped choices can be compared with them, and
because some are insurance for engines that behave differently. The table was written at 80d0e45 and updated at v3.2:
two rows say what the division grid of Section 4.14 changed, and the last rows are the ideas that v3.1 and v3.2 tried and
rejected, with the number that rejected them.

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
| ÷ by a 2-digit divisor, one transducer pass | O(1) | CONSTRUCTED; not the shipped route | about 5k glyphs and 1 MB of GSUB. The shipped divisor of 2 or 3 digits is the multi-pass grid of Section 4.14 (v3.0, v3.1) | research/06 §5.2; D58 |
| Long division | 4N + 7 or ≈ 9·W | CONSTRUCTED on paper; **shipped from v3.0 as a raster grid for divisors of 2 and 3 digits** (a constant number of passes: 18 lookups under `rlig` and one display lookup) | the paper version's pass count and time; the shipped grid trades them for glyphs (5K + 14 per phase) | research/06 §5.3; research/05 §7; D58, D62 |
| SRT division in a raster grid | ≈ 7 to 8 | CONJECTURED | selection table and normalisation of B | research/05 §7 |
| Division by 4 digits (K = 4) | – | built as a variant | 72.4 times growth on `1/10=` (target 64), 64.8 times even on paper with every trim; 2,082 subtables (over 2,048) | research/v3-compact.md §2; D62 |
| Divisor-sized grid, separate K = 2 grid ("sized") | – | built (grid-a) | 2,422 subtables, over 2,048 (6 walks); the shared K = 2 dummy column fits but gains 3 to 4% | research/grid-a.md; D63 |
| Divisor-sized grid, narrow blocks (grid-b design B) | – | not built | needs about 760 more subtables (about 2,750; ESTIMATE); no ignore flag can hide a column | research/grid-b.md §3; D63 |
| Shared glyph names; post format 3 | – | built (variants) | PostScript output wrong (91 of 142 runs); FontValidator rejects; PDF text from Safari and Firefox breaks (178 mismatches) | research/RT8-names.md; D62 |
| Unwrapping the Extension lookups | – | experiment | −168 bytes of WOFF2 only; mixed table untested on CoreText and DirectWrite | research/v3-compact.md §1.2 |
| Class-based contexts for Type 8 | – | impossible | Type 8 has only format 1; a forward Type 6 would give up the abort-immunity rule (D32) | research/v3-compact.md §1.2 |
| A third rod tier (20 / 60 / 169) | – | not built | suggested for long sums; long sums barely improve with two tiers | research/v3-research.md §2.4 |

## 4.18 Status of the claims in this chapter

| Claim | Label |
|---|---|
| Lemma 4.1: rod distances W+2 and W+3 (instance of Lemma 5) | PROVEN |
| Claims 4.2, 4.3: FETCH_B and FETCH_A read the right digits, exhaustion, overflow detection | PROVEN (sketch) |
| Claim 4.4: sign-magnitude subtraction | PROVEN (sketch) |
| + and − correct for all operands up to W = 169 digits | PROVEN (sketch); VERIFIED-EMPIRICALLY (suites, CoreText) |
| Lemma 4.5: grid distances N+2, N+1 and 2N+2 | PROVEN |
| Claim 4.6: carry-save invariant, cell sums at most 99 | PROVEN |
| × correct for 1 ≤ p, q ≤ N = 20 | ARGUED on paper (proof sketch; no formal proof, Chapter 3 §3.11 covers only + and −); VERIFIED-EMPIRICALLY (exhaustive 3 × 2 digits, all length pairs, 3,000 random, CoreText) |
| ÷ by one digit correct for A ≤ N | ARGUED on paper (proof sketch; no formal proof); VERIFIED-EMPIRICALLY |
| Layout safety: no read leaves its expression | ARGUED per lookup; exercised by multi-expression suites |
| Column locality: behaviour depends on digit values and local state, not on width | ARGUED; mapping-level reachability in D44 |
| Fail-closed per expression on HarfBuzz and CoreText | ARGUED; VERIFIED-EMPIRICALLY (80d0e45: 0 WRONG in 15,626 forced aborts per style; release candidate: 0 WRONG in 4,115 and 4,102 uharfbuzz aborts and 139,561 budget-cut shapings on six HarfBuzz versions (141,092 at the pre-D54 RC); controls 790 and 5,948 WRONG) |
| HarfBuzz 15.2 and newer: correct, nothing, or pending blocks, never a wrong number (D51) | ARGUED; VERIFIED-EMPIRICALLY (0 WRONG; pending only on 15.2.0) |
| No atomic reveal exists, so intermediate states must look non-numeric (D51) | ARGUED (Chapter 6 §6.3.4) |
| Fail-closed on DirectWrite | unknown, untested |
| Lemma 4.7: fetch distance R+t+2 | PROVEN |
| Claim 4.8: the signed accumulator; exhaustion and overflow | PROVEN (sketch), not independently reviewed |
| Claim 4.9: + − chains with decimals and a signed first operand correct, W = 160, F = 8, M = 4 | PROVEN (sketch); VERIFIED-EMPIRICALLY (chain suites, CoreText, six HarfBuzz versions, RT5-A fuzz) |
| Chain coverage: 13,611 / 13,611 reachable mappings observed; 3,085 unreachable by the column model | model CONSTRUCTED; observation VERIFIED-EMPIRICALLY |
| Guards of the new syntax (hyphen guard, sign and written-answer guards, sign release) | VERIFIED-EMPIRICALLY on the listed cases; RT5-A and RT5-B misreads fixed in D54; residuals documented (uncovered characters, Firefox unsigned NBSP split, 8-letter look-back) |
| Short-tier reads are correct for operands up to 20 integer digits; the long tier is correct up to 160 (v3.0) | VERIFIED-EMPIRICALLY (tier-boundary suite 2,930 / 2,930, exhaustive and random suites, CoreText); PROVEN for Regular at n = 3 and n = 8 and on small tiered frames, relative to the validated HarfBuzz 15.0 model and for shapings that complete (Chapter 5 §5.6.1); the step to W = 160 is argued |
| Growth of + / − is 13.25 times (`1+1=` is 53 glyphs) | MEASURED (shipped v3.2: 53 glyphs after PAD) |
| A plain `=` stands only next to the full, correct result (4.13.4) | ARGUED; VERIFIED-EMPIRICALLY (24 engine sweeps, 0 violations); not proven; a `=?` can stand next to the correct result on HarfBuzz 15.2 and newer |
| A bare `=` on a recognised expression is possible only for cuts in GLUE, TAG and CONFIRM, for × and ÷ with A over 20 digits and for a divisor over 3 digits | MEASURED (12 to 13% of no-result cases, D57); documented |
| Division by one to three digits is correct for A up to 20 digits, with the 8-digit cut rule | VERIFIED-EMPIRICALLY (`test_div_v2` 150,110 lines per style; every A and B in 0 to 999, 2,000,000; RT8 about 530,000 against `Fraction`) |
| The first repeated remainder gives the shortest repetend (Section 4.14.5) | PROVEN (arithmetic fact); the font agrees by exhaustive test |
| A cut decimal never shows a digit without its marker (Section 4.14.6) | ARGUED (research/v3-div-v2.md §4.1); VERIFIED-EMPIRICALLY (0 WRONG in 770,969 K = 2 cuts, 0 in 17,283 K = 3 shapings, 24 engine sweeps) |
| K = 4 misses the design targets (72.4 times built; 64.8 times on paper; 2,082 subtables) | MEASURED (built figures); ESTIMATE (the paper figure) |
| GSUB compaction changes no shaping | VERIFIED-EMPIRICALLY (911,565 shapings, 0 differences; 182,741 cuts on six engines, 0); not a theorem, and HarfBuzz 15.2's format 2 path is measured, not proven |
| Reordering subtables inside a group of mutually exclusive rules cannot change a result (Section 4.16.2) | PROVEN (first-match semantics); for the shipped fonts a mechanical check of the premise: 12,061 reordered pairs, 0 conflicts (RT9 H1) |
| v3.2 divides 30 to 50% faster than v3.1 on short dividends; about 28% on a 20-digit dividend | MEASURED |
| Fail-closed of the tiers, `=?` and the grid, on HarfBuzz and CoreText | ARGUED (Section 4.10, extended); VERIFIED-EMPIRICALLY (RT6, RT7, RT8, RT9: 0 WRONG, 0 misleading, 0 false marks) |
| v4.0: the × register, the serial division, the 80 merges and the shared layout | see Section 4.21.4 for the labels |

## 4.19 v4.0: what changed in the construction (D66, D67, D68)

This section and the next two describe the v4.0 build (released 2026-12-26, tag `v4.0`, Version 4.000; D66 to D68). They were written after the
snapshot of Sections 4.1 to 4.18, which describe v3.2 and earlier. The grid of Sections 4.5 and 4.6 and the K grid of Section 4.14 are kept as
history: `--mul-grid ripple` rebuilds v3.4's grid, `--mul-grid csa` v3.3's, and `--div-path grid` v4-merge80's division grid [research/v4-mul-register.md §2;
research/v4-div-serial.md, The flag]. Every figure below is labelled by the source's own labels (MEASURED, PROVED, ESTIMATE, INFERRED). The ideas are the
schoolbook ones, a running total for multiplication and long division by trial subtraction; I claim no novelty for them. Prior art for the font technique is in
`research/04-prior-art-and-factcheck.md`, and the encoding in GSUB is the only new part.

### 4.19.1 Merging 80 more subtables (D66)

Two merges that a budget survey had verified as a post-process of the shipped fonts moved into the builder (`gsub_compact.py`) [research/v4-merge80.md]:

1. **Nested single helpers.** A helper is a lookup that no feature runs and that a chain rule calls. A helper with one Type 1 or Type 2 subtable and lookup flag 0
   is a candidate. Candidates of the same type whose input domains are pairwise disjoint are unioned into the lowest-index lookup of the group, and every call
   record and feature entry is repointed. The merge is exact because a nested call acts at one glyph position, and at every call site that glyph lies inside the
   helper's own domain (checked on all 92 sites). 56 lookups and 56 subtables were removed.
2. **One-position Type 8 unions.** Two Type 8 subtables with the same mapping and contexts that are equal except at one position become one subtable whose
   coverage at that position is the union, provided every subtable between them has an input coverage that does not meet theirs, so no glyph changes its first
   matching subtable. 24 subtables were removed, in KDIV_QREAD and TAG.

Regular went from 2,001 to 1,921 subtables, Strict from 2,002 to 1,922, and lookups from 165 to 109; the room under the 2,048 that keeps 8 sanitizer walks rose from
47 and 46 to 127 and 126 (MEASURED). The fonts draw the same glyphs and advances on 480,000 shapings (120,000 lines per style, 0 differences from v3.4; MEASURED).
The flag `--compact-gsub {off,reverse,v3,all}` defaults to `all`; `v3` rebuilds v3.4's layout.

### 4.19.2 The shared glyph-ID layout

HarfBuzz walks a lookup over the buffer only when the digest of the lookup's coverage may intersect the digest of the glyphs the buffer has held. The digest is
three 64-bit masks of the glyph ID shifted by 4, 0 and 6, and one miss is enough to skip (INFERRED from the sources of HarfBuzz 11.0, 14.2.1 and 15.2.0,
`hb-set-digest.hh`). The shift-6 mask keys on (ID >> 6) & 63, which repeats every 4,096 IDs [research/v4-glyph-blocks.md §1]. On the first register build the
register's cells aliased the digits, `+` and `=` in that mask, so 19 register lookups walked every `+` line and 61 every grid division (MEASURED).

`glyph_blocks.py` gives each lane residues of its own. Each lane tags its glyphs: F (front end and ordinary), M (the register) or D (division), with
sub-categories such as `M/P`. The planner gives every residue to exactly one category over all laps, pads with empty zero-advance fillers `gbf{n}`, never cuts a
protected span, and keeps a wildcard class in one range across a category boundary (a junction). A family of more than about one lap's block of residues needs a
sub-category of its own: without `M/P`, the 2,000 product cells filled all 28 M residues and `7*5=` took 88 µs against 46 (MEASURED).

On the merged v4.0 build the planner uses labels F, F/S, M, M/P, D/C, D/S and D, with residues per label F 3, F/S 8, M 7, M/P 14, D/C 24, D/S 4, D 4, giving 9,552
glyph IDs with 170 fillers in 3 laps (MEASURED, cd0286c, `research/artifacts/v4-rc/README.txt`). Prose walks exactly v3.4's lookups (GLUE, TAG, CONFIRM;
test_glyph_blocks check 5, all 3 styles). With no M or D glyph the order is unchanged, so a build without the new lanes is byte for byte v4-merge80
[research/v4-glyph-blocks.md §2].

### 4.19.3 What this does not claim

The layout changes speed only. A lookup that is skipped is a lookup whose coverage cannot match, so skipping cannot change an output; I do not state this as a
theorem for every HarfBuzz version, and the evidence is the equality of glyph streams with `--glyph-layout natural` on 48,009 shapings per style
(MEASURED) and the checks of Chapter 5.

## 4.20 The × running-total register (D67)

### 4.20.1 The problem with the grid

The grid of Section 4.5 builds |B| rows of N + 1 = 21 cells, so a 20 × 20 product is a buffer of 503 glyphs. At v3.4 the cost of that buffer was the bottleneck
(1,460 µs in the v4-mul bench; 1,153.5 µs in the final bench) [research/v4-mul-register.md §6; docs/releases/v4.0.md].

### 4.20.2 The construction

The register keeps **one row of 2N + 1 = 41 cells** after the confirmed `=` and adds a · b_p · 10^p into it place by place [research/v4-mul-register.md §1; D67].
PAD writes, after `eqX`: `mZ` × N, `mBLT`, `mBL` × N and `mEND`; cell 0 is next to `mEND`. A is padded to N digits as before, and B's digits are the `bx*` row
heads (GDEF ligatures). The lookups, in LookupList order:

| Lookup | Type | What it does |
|---|---|---|
| MUL_LOAD_A | 8, 14 subtables | cell k < N reads a_k at view distance N + 3; the cell above A's top digit becomes the window's top cell; the cells above become `mZ` (a GDEF mark) |
| MUL_B_OPEN | 1 | every `bx*` becomes `mBo{v}`, a base glyph that draws v, so the register's view sees B |
| per place p: MUL_SHIFT_p (p ≥ 1) | 6 Format 2 | a cell takes a from its right neighbour, so A moves one cell up; the bottom cell of the window retires to `mF{d}` |
| MUL_XB_p | 6 Format 2 | b_(p−1) is used up (`mBo` to `mBd`, a ligature, so the view skips it); the window's top cell reads b_p; every other window cell copies x from its left neighbour |
| MUL_ACC_p | 8, one subtable per carry-in | s = r + a·x + c, written as the cell's digit and a carry for the next cell; the top place `mL` writes a final cell `mK` |
| MUL_REG_READ | 8 | the completion chain: from `mEND` leftwards, `mF`, `mK` and `mZ` become the product rods only next to `mEND` or another rod; `eqX` becomes `eqXV` only next to a rod |

62 top-level lookups replace the grid's 4. The x lane is 274 subtables (budget 310, checked by the builder). The first build tagged B's digits with their place
(MUL_TAG_B, 20 more Type 8 subtables) and reached 2,053 and 2,054 subtables, over the 2,048 that keeps 8 sanitizer walks (INFERRED: 16,384 / 2,053 leaves 7 full
walks). The shipped design lets MUL_XB_p use up b_(p−1) itself, so the open digit next to `eqX` is always b_p and no tag is needed [research/v4-mul-register.md §1.1].

### 4.20.3 Correctness and fail-closed

**Bound (PROVED, the lemma of D65).** The carry-in c to a cell is at most x, the multiplier digit of the place, by induction along the window: the bottom cell has
carry-in 0, and c ≤ x gives s ≤ 9 + 9x + x = 10x + 9 ≤ 99, so the carry out is at most x. At place 0 every r is 0, so c ≤ x − 1 and ACC_0 has 9 subtables. The
window's top cell starts with a = 0 and r = 0, so no carry leaves the window; |A| + |B| ≤ 2N keeps cell 2N unused. The builder raises if a sum would reach 100.

**Fail-closed.** A product turns to rods only through MUL_REG_READ, which marks the `=` done (`eqXV`) only when every cell of the expression is final; SEAL holds only
`eqXV`. So an unfinished register never seals (the rule of D33). A B of more than N digits makes a rod digit next to an open cell `dead` (shows no result). Evidence:
abort safety 0 WRONG on 16,825 (Regular) and 16,785 (Strict) aborted shapings; cut4 on HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0 and 15.2.0, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK,
pending blocks only on 15.2.0 (MEASURED) [research/v4-mul-register.md §4]. A 20 × 20 costs 1,022 ops and gives one visible output for every cut (all or nothing)
[RT12 report, phase 1].

### 4.20.4 Cost and a trade-off

The register's work per place is |A| + 2 nested calls in SHIFT and |A| + 1 in XB. HarfBuzz up to 11.x counts nested calls against the operation budget, so the register's
share rises there (38.02% on 2.6.4 on 20 × 20 nines, from 8.50% on the same method) while it falls on 14.2.1 (36.62% to 3.90%); see Section 6.12 for the full table.
The speed gain is large: 20 × 20 from 1,153.5 to 257.5 µs, 4.5 times faster than v3.4 (MEASURED, final bench, v4-rc cd0286c, load about 6). The glyph count grows
(3,970 to 9,552 IDs on the merged build), mostly from the register's cell families (`mP` and `mL` 1,000 each, `mC` 1,000, `mM` and `mK` 100 each).

## 4.21 Serial long division (D68)

### 4.21.1 What the user chose, and the machine

At v3.4 the divisor was limited to 3 digits, and K = 4 did not fit (Section 4.14.7). v4.0 replaces the K grid for typed divisors of 2 to 20 digits with one
long-division register of |B| + 1 cells, walked through 28 places (20 integer, 8 fraction), all inside one cluster after the `=` [research/v4-div-serial.md; D68].
A divisor of one digit keeps D55's path. The display, as the project owner decided (J1 to J7):

- 2 to 3 digits: v3.4's display (exact decimal with the repetend barred, or 8 cut digits and the marker); `ss02` shows `q r rem`.
- 4 to 20 digits: the exact decimal when it ends within 8 fraction digits, with no marker; otherwise 8 truncated digits and the cut marker (`1/1234=0.00081037…`),
  no repetend bars; a remainder of 0 shows the integer; `0.00000000…` when the 8 digits are all 0.
- An all-zero divisor of any length up to 20 shows `E`. More than 20 typed digits, leading zeros included, shows nothing. A divisor of 4 to 20 typed digits computes by value
  (`1/0001=1`). `=?` is unchanged.

The machine: TAG marks the `=` with the divisor's typed length; CONFIRM confirms B's digits left to right; PAD spawns `kstk0 X x 21 [queue of 28 places] end`. KS_LOADB and
KS_LOADA load divisor and dividend digits at fixed distances. Each register cell holds its own divisor digit, its right neighbour's digit and a value, so the digits of 5B,
2B and B are local and no carry crosses a cell. Per place p = 1 to 28, KS_SLIDE moves the register one glyph right (its top cell becomes quotient slot p, the queue head
joins at the bottom); then four trials 5B, 2B, 2B and B: KS_RIPPLE ripples the borrow (Type 8) and KS_COMMIT adds the weight to the slot and applies the trial when the top
cell does not borrow. For 2 and 3 digits, snapshots of the last nine remainders feed v3.4's EQ, DECIDE and STATUS logic, so that display is unchanged [research/v4-div-serial.md].

### 4.21.2 The completion token

Every one of the 280 gated passes advances a token `kstk` that sits right after the `=`; only KS_DELM, the last pass, removes it, and only at its final value. SEAL seals
from the `=` rightwards and is blocked while the token sits there, so a run cut anywhere before KS_DELM seals nothing: this is the fail-closed argument, and it answers the
question of what shows when a run stops early structurally, not by testing [research/v4-div-serial.md, Completion proof]. A model that refuses one serial pass at a
time shows no result in every case (MEASURED); v3.4's grid showed a wrong-looking result when one of several passes was skipped. No engine does this; it is a model of a
partial failure, not an observed behaviour (that is the source's own caveat).

### 4.21.3 Placement and cost

The first production build appended 3,500 machine glyphs after the shipped ones and made every line slower (`12+34=` 56 to 182 µs; HarfBuzz skipped 7 of 309 lookups; MEASURED).
Placing them only at digest blocks that no other glyph uses (`div_serial.place_entries`), with empty fillers between, restored the skipping (56.7 µs; 287 of 309 lookups
skipped). In the merged v4.0 build this became the D labels of the shared layout (Section 4.19.2). The "|A| + 8 places only" idea was measured and dropped (435 µs against 421 µs).
Final figures (MEASURED, final bench): 20 / 3 digits 1,284.8 to 408.1 µs, 3 / 2 digits 459.5 to 325.0 µs, 20 / 1 unchanged; 10 / 5, 20 / 4, 20 / 10 and 20 / 20 digits, which v3.4
does not compute, take 339.0, 322.5, 476.8 and 670.3 µs [docs/releases/v4.0.md]. Growth at worst is 18.4 times (ESTIMATE from the spawn formula).

### 4.21.4 Status of the claims in Sections 4.19 to 4.21

| Claim | Label |
|---|---|
| The 80 merged subtables change no shaping | VERIFIED-EMPIRICALLY (480,000 shapings, 0 differences); the merge conditions are argued in Section 4.19.1 |
| Register cell sums are at most 99; no carry leaves the window | PROVED (lemma of D65, `research/v4-mul-register.md` §1) |
| × output equals v3.4's | VERIFIED-EMPIRICALLY (check4: 4,316,341 lines on the merged build, 0 differ, 0 wrong) |
| An unfinished register never seals; an unfinished division never seals | ARGUED (completion chain; token); VERIFIED-EMPIRICALLY (abort safety, cut4, abort engines, 0 WRONG) |
| The layout cannot change a result | ARGUED (a skipped lookup could not match); VERIFIED-EMPIRICALLY (streams equal to `--glyph-layout natural`) |
| Division by 4 to 20 digits is correct | VERIFIED-EMPIRICALLY (RT12: 62,295 pure lines × 3 styles × plain and `ss02`, 0 mismatches against the oracle and independent arithmetic); no formal proof |

---

## Appendix 4.A How the glyph streams were obtained

Lookups run in LookupList order within one stage (hypothesis H7), and no lookup reads the output of a later
one, so the buffer after lookup k equals the output of the same font with only the first k lookups enabled.
The script below enables a prefix of the `rlig` lookup list, re-serialises the font in memory and shapes the
line with uharfbuzz. It was run with uharfbuzz 0.57.0 (HarfBuzz 15.0.0) on `glyphcalc/fonts/GlyphCalc-Regular.ttf`
at 80d0e45, and on a font built from the same source with `--max-digits 3 --addsub-digits 4` for the ×
example. For `[measured RC]` the same method was run on the fonts of main 26f049f with the release-candidate
list of 23 `rlig` lookups (below); in those fonts the exported glyph names are `uniXXXX.<internal>`, which
`constants.internal_glyph_name` (or `testlib.open_font`) maps back to the internal names used in this chapter. The full-length streams were checked against the full font's output. The script does not check
`hb_shape_full`'s success flag; every line used here is far inside the budgets of Section 4.10.5, and the same
lines are in the abort-free suites.

```python
import io, sys
import uharfbuzz as hb
from fontTools.ttLib import TTFont

NAMES = ["GLUE", "TAG", "CONFIRM", "PAD", "COPY_A", "FETCH_B", "FETCH_A", "MUL_FILL_A0", "MUL_FILL_A",
         "MUL_CSA", "MUL_CARRY", "MUL_READ", "LOCAL", "RIPPLE", "REMAINDER", "ZEROS", "SEAL", "REVEAL",
         "CLOSURE"]                                   # the rlig lookups, in LookupList order (80d0e45)
# release candidate (26f049f):
# NAMES = ["GLUE", "TAG", "CONFIRM", "PAD_OPERANDS", "PAD", "COPY_A", "FETCH_1", "FETCH_2", "FETCH_3",
#          "FETCH_4", "NORMALIZE", "MUL_FILL_A0", "MUL_FILL_A", "MUL_CSA", "MUL_CARRY", "MUL_READ", "LOCAL",
#          "RIPPLE", "REMAINDER", "ZEROS", "SEAL", "REVEAL", "CLOSURE"]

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

**v3.2 streams.** The streams of Sections 4.12.5, 4.13.5 and 4.14.8 were produced by the same prefix method on
`glyphcalc/fonts/GlyphCalc-Regular.ttf` at 9158fcb (Version 3.200), with uharfbuzz 0.57.0. Three differences from the script above.
The `rlig` list has 48 lookups, in the order of `feature rlig` in `glyphcalc/build/GlyphCalc-Regular.fea` (GLUE, TAG, CONFIRM,
PAD_OPERANDS, PAD, COPY_A, FETCH_1 to FETCH_4, EXPAND, UNHIDE, FETCH_1L to FETCH_4L, NORMALIZE, the five MUL lookups, the
eighteen KDIV lookups from KDIV_COPY to KDIV_FREAD, LOCAL, RIPPLE, REMAINDER, ZEROS, SEAL, REVEAL, REVEAL_EQ, CLOSURE). The
exported glyph names are `uXXXX.<n>`, so the script maps each glyph ID to its internal name through the `glyph_names_by_id`
list of the build's `GlyphCalc-Regular.glyphids.json` (Section 4.15.5). And a cut after lookup k is checked only for lines
far inside the budgets of Section 4.10.5. The lines used were `1+1=`, `100000000000000000000+1=`, `1000/37=` and `1/10=`.
The lookup table of Section 4.3.1 was read from the compiled GSUB with fontTools: type and flag from each lookup, the
number of subtables from its `SubTable` list (the Extension wrapper looked through), and the rule counts from the build's
stats file. Glyph counts of Section 4.14.7 (`1/10=` is 316 glyphs) were taken from the same runs.

---

## Author notes for Chapter 4

**Sources and method.** The generator `glyphcalc/src/gsub_program.py` at 80d0e45 was read in full and taken as
the ground truth. Every stream in the worked examples was re-derived (Appendix 4.A), including the two in
v2 §3.4, which still hold on the D43 build. v2 §3.9 had no per-pass stream for ×; Section 4.6.4 supplies one
from a reduced-width build of the same generator. For this revision the generator at 26f049f (the release candidate) was read for the
chain passes, PAD, ZEROS, SEAL and REVEAL, and the streams, lookup table and guard outcomes marked
`[measured RC]` were measured on its fonts.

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

**Observation, now resolved.** At 80d0e45, in Strict, the sentinel `=` could be the guarded `=` of a preceding
expression: `1+1=2+2=` showed `1+1=2+2=4` and `8/2=9/3=` showed `8/2=9/3=3`. Each shown result was the correct
value of the expression after the sentinel, so it was not WRONG under D33 and D37, but RT4-A reported the line
as misleading (A8) and D50 removed it; the release candidate shows nothing for both (Section 4.9.2). RT5-A
found the residual with spaces (R5-A5: ` 1+1 =2+3=` shows `5` in Strict), open in D54.

**Inconsistencies found in the release-candidate sources (this revision).**

13. *Pending glyph count.* D51 was written with 13 sealed glyphs; since D53 added `hsPoint` there are 14 (RT5-B
    B6). The log's D51 entry now carries that note, but its allow-list sentence still says "13-glyph". Section
    4.2 uses 14 for v2.0 and 32 for v3.2 (D55 adds 16 sealed decimal glyphs, D58 the sealed barred 0 and 9; counted from
    `test_invariants.pending_glyphs(3)` in the red-team review).
14. *Pending count in D53.* D53's evidence gives "pending blocks only on 15.2.0 (11,277)". That is the Strict
    sweep; Regular had 11,273 then and has 10,203 after D54 [report: abort-engines.json]. Section 4.10.3 gives both.
15. *Longest backtrack.* `build/*.stats.json` reports `longest_backtrack` 174 and `longest_context` 175 from its
    formula; the compiled font's longest backtrack is 175 (FETCH_4, R + 4 + 2) [measured RC, §4.A]. Item 2's
    code-side fix (measure, not compute) is still open.
    *Resolved at v3.0:* the stats file now measures them on the compiled rules and reports 175 and 176 (v3.2 Regular;
    glyphcalc/README.md; stats).
16. *WOFF2 size.* D53 and v2 §5 give "about 30.4 KB"; the stats file gives 30,304 B (30.3 KB). This chapter
    uses the byte count. At D54 the Regular WOFF2 is 35,416 B (release build).
17. *Prototype versus integrated back end.* research/v2-syntax §3.5 describes GDEF marks `trl`, `byd`, `blk` and
    IgnoreMarks on LOCAL, RIPPLE, ZEROS and SEAL. The integrated font has none of these: the blank is the
    ligature `bq`, LOCAL and ZEROS have no flag and SEAL keeps IgnoreLigatures (Section 4.3). research/v2-syntax
    §7 row 53 (Strict `1+1=-3+5=` shows 2) is also superseded: the release candidate shows nothing (D50 A8).
18. *Docstring.* `emit_reveal` labels the re-hide rule "D50"; it is D51.
19. *Abort semantics in Chapter 3 §3.5 and Chapter 6 §6.3.2.* "Type 8 lookups still run after an abort" is
    false for HarfBuzz 15.2 and newer (D51). Both chapters now qualify it.
20. *RT5-B total.* RT5-B's summary says "about 478,000" per-op cuts; its own table sums to 481,283. This chapter
    uses the sum.

**Items to strengthen before submission.**

- Claims 4.2 to 4.4 and the ÷ correctness are sketches. A full write-up should state the invariant per rod as
  an induction over Type 8 processing order, including the glyph that follows the expression.
- Layout safety (4.9.3) is argued per lookup. A proof over all lines would need an argument about which glyph
  sequences can precede a valid A; the guard rules make this a finite case analysis that has not been written.
- The fail-closed argument (4.10.2) depends on the engine semantics of Chapter 3 §3.5; it should be restated
  as a lemma with those semantics as explicit hypotheses.
- Claims 4.8 and 4.9 (Section 4.11) were written for this revision from the generator code and D53; they need
  an independent read, and Claim 4.9's carry bound and point-column step should be written out in full.
- Sections 4.2 to 4.10 still give many 80d0e45 numbers and streams (marked as such). Re-measuring every stream
  on the final v2.0 build, after D54, would let the chapter drop the two-build convention.

**Revision for v3.2 (this revision).**

*What was done.* Sections 4.12 to 4.16 are new. The old Section 4.12 (constructions kept on paper) is now 4.17 and the old
4.13 (status of the claims) is now 4.18; both were extended. The old Section 4.14 (a short v3.0 summary of tiers, `=?` and
the division grid, with the keycap fix) is replaced by 4.12, 4.13 (which holds the keycap and ignorable fixes in 4.13.6) and
4.14, and its status table is merged into 4.18. **Other chapters that cite `§4.14` (the outline says "ch4 §4.14" for the v3.0
material, and Chapter 8 §8.5 and Chapter 5 §5.3.1 are named there) should be re-pointed:** tiers are 4.12, `=?` 4.13, the
grid 4.14, compaction 4.15, ordering 4.16. Sections 4.5 to 4.11 were not rewritten; they carry notes that point forward.

*Numbers that are inferences or derived, not copied.*

21. *Trimmed growth formula.* 2N + 46K + 138 after the trims is derived here: 3N + 46K + 146 minus the N − |A| padding
    slots and the |A| + 8 dividend glyphs that the two trims remove (D62, research/v3-compact.md §2.1), N + 8 in all for
    any |A| (19 + 9 for `1/10=` at N = 20). It matches Chapter 3 §3.12. It reproduces the note's 54.0, 63.2 and
    72.4 times, and the shipped font's 316 glyphs for `1/10=`.
22. *50.4 times for `1000/37=`.* The ratio 403 / 8 is computed from the two measured glyph counts.
23. *The binary trial weights.* The reading that the weights 8, 4, 2, 1 plus a correction row reach every digit from 0 to 9 is
    ours (Section 4.14.2); the source states only the layout.
24. *The step from 0.78 to 0.92 of the subtable tries to the 41% gain* (Section 4.16.5) is our connection of two reported
    figures.
25. *Rules of the lookup table.* The "Subtables" column of Section 4.3.1 was read from the compiled font, and the grid totals
    (1,388 rules, 1,369 subtables for the 18 lookups) are sums of per-lookup figures.
26. *Per-operator lookup list in Section 4.3.1.* Derived from the streams of the three worked examples; the lookups for `×`
    were not re-run on v3.2.

*Sources that disagree.* D58 says the v3.0 Regular font has 4,004 glyphs and GSUB 303,166 bytes; D62 and the v3.1 notes say
4,005 and 303,168. This chapter uses D62's figures (the shipped tag). D58 says 19 new top-level lookups for the grid; 18 are
under `rlig` and the nineteenth, KDIV_FORM, is under `ss02` (Section 4.14.3). The v3.2 notes say "164 lookups (54
top-level)", which the stats file confirms.

*Claims without a source found.* None are asserted without one. Three are labelled as ours: the explanation of why the
weights are 8, 4, 2, 1; the statement that W1 = 20 is the best of the three widths tried and not a proven optimum; and the
paper figure for K = 4 (64.8 times), which the sources call an ESTIMATE. The v2.1 subtable count is not given in the sources
read and is left blank in the growth table. The prototype timing table of Section 4.12.3 is for the D43 engine, not the shipped one.

*Red-team review (v3.2, 2026-12-24).* Changes: an orientation paragraph; the fetch distance of the long tier is 172 to 175
(R + t + 2 with R = 169; stats `longest_backtrack` 175), where D56 writes 171..174; "+595 glyphs" is marked as D58's count
against 4,004 (the compiled v3.0 tag has 4,005); §4.14.7 says that K = 4 misses the design targets and points to Chapter 3
§3.12 for the bound instead of repeating it; the 16,384 hard limit is cited [research/01 §7.4]; the × and one-digit ÷ rows of
Section 4.18 are ARGUED on paper, not PROVEN; RT9's check is stated as a proof of equivalence to v3.1, not of division; the
PostScript result is stated as measured text and simulated drawing; the §4.17 table no longer splits at a stray rule; the
pending family is 32 glyphs at v3.2. Still unsourced: "a rod tries about ten digit rules" (§4.12.2; research/v3-tiers-v2.md
gives only the product live rods × rules × distance).
