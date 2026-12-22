# Baseline design (orchestrator draft, to be challenged by research agents)

Goal: an OpenType font where typing `129+871=` renders `129+871=1000`, computed purely by
GSUB during text shaping (no JS). PhD-grade research: push limits, measure, be rigorous.

## Key corrections to the pasted research (to verify)
- Carry propagation does NOT need one lookup per digit. GSUB Type 8 (reverse chaining single
  subst) runs right-to-left and its *lookahead* sees glyphs already substituted in the same pass,
  so it is a right-to-left finite-state transducer in ONE lookup.
- Likewise a forward Type 6 chain-context lookup in HarfBuzz matches *backtrack* against the
  already-processed output buffer, so it is a left-to-right finite-state transducer.
- So: each lookup = one pass of a finite-state transducer over the glyph run (state = glyph identity).
  The hard part is not carry, it is PAIRING digit i of operand A with digit i of operand B across a
  variable distance. That needs one pass per column ("transport"), so ~N+1 passes for N-digit operands.

## Syntax (design B)
`<A digits><op><B digits>=` where `=` is NOT followed by a digit. Result is INSERTED after `=` via
Type 2 multiple substitution (K = N+1 hidden "slot" glyphs). The expression stays visible.

## Pipeline (lookup order)
1. TAG (Type 8, R->L): `=` preceded by digit -> EQ_C (unless followed by digit/tag -> guard, keep `=`);
   digits left of EQ_C -> B_x_p (p = position 1..N, length limit); op left of B -> OP_T;
   digits left of OP_T -> A_x_p.
2. CONFIRM (Type 6, L->R): A valid if predecessor is AU (output) or space or nothing; invalid if
   predecessor is any other glyph in the font (digit/./,/op...) -> revert whole chain to raw.
   Valid tags become AU_x / OP_T / BU_x / EQ_V.
3. SLOTS (Type 2): EQ_V -> EQ_V + SU x K.
4. TRANSPORT x K passes (Type 6 L->R + Type 1 cleanup each):
   pick rightmost unprocessed A digit (lookahead = processed A or op) -> carry t (0..9) rightward;
   op converts to (op,t); rightmost unprocessed B digit (lookahead = processed B or EQ) combines:
   s = t+y or t-y (s in -9..18); s travels over processed B, EQ, unfilled slots; rightmost unfilled
   slot (lookahead = filled slot SF_{r,c} or end) becomes SF_{(s+c) mod 10, floor((s+c)/10)},
   c in {-1,0,1}. Exhausted operands transport 0.
5. NEGATIVE: if top slot carry = -1, mark all slots negative (Type 6 L->R), ten's complement
   (Type 8 R->L, state = "still zeros from right"), leading zero before first nonzero -> minus sign.
6. LEADING ZEROS (Type 6 L->R): zero slots preceded by EQ/blank and followed by a slot -> blank.
7. Display: all internal glyphs are composites of their visible digit or empty zero-width;
   result glyphs are COLRv0 (ghost "8" LCD segments + lit digit in currentColor).

Estimated: ~1,700 glyphs, ~300 chain rules per pass, K = N+1 passes for N = 20.

## Open questions
- Exact engine semantics (HarfBuzz, CoreText/Safari, DirectWrite) for the assumptions above.
- Browser run segmentation / word caches / font fallback splitting / letter-spacing disabling calt.
- Multiplication, division, larger N, performance limits (max_ops, max_len, subtable counts).
- Prior art, and fact-checking the pasted research's sources.
