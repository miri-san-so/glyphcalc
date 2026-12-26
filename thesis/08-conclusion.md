# Chapter 8. Conclusion and open problems

This chapter collects what the thesis showed and what it did not. It lists each result with its status label and
its evidence, then the negative results of v3, the limits of the artifact and of the tests, and the open problems. It
ends with the lessons of the project and the final red-team round.

Source convention as in Chapter 1: `[research/NN §x]`, `[Dn]` (DECISION-LOG), `[RTn-m]` (red team),
`[PLAN §x]`, `[v2 §x]` and `[v3 §x]` (`docs/versions/`). Status labels are those of Chapter 3 and are copied,
not upgraded. `[[v2: ...]]` marks results that do not exist yet. Numbers are those of the v3.2 release
(tag `v3.2`, main 9158fcb, Version 3.200; D54 to D63) unless marked v2.0, v3.0, v3.1, D43, 80d0e45 or RC. Where a
section below still describes an earlier release, it says so. Section references to Chapter 4 follow the new
numbering: tiered rods 4.12, the `=?` mark 4.13, the division grid 4.14, compaction 4.15, subtable order 4.16.

---

## 8.1 What was shown

The research question was what deployed shaping engines can compute from a font's `GSUB` table alone, within
which limits, and where they disagree (Section 1.2). The results, each with its strength:

| # | Result | Status | Evidence | Where |
|---|---|---|---|---|
| 1 | A fixed font under bounded nesting computes a rational function. No font adds for all N, and a font is not Turing complete | Theorem 2 and Corollaries 2a, 2b: PROVEN. Theorem 1, which Theorem 2 uses: PROVEN (sketch) | proof; HarfBuzz nesting cap of 64 [research/05 §2] | Ch. 3 |
| 2 | Depth collapse: every length-preserving rational function is computed by 2 lookups, at the price of a glyph alphabet that can be exponential | Theorem 3: PROVEN. General rational functions: CONSTRUCTED | proof [research/05 §2] | Ch. 3 |
| 3 | Passes versus reach: total reach times log of the alphabet size is at least about 0.2 N for addition. Tight: L = Θ(N/C) passes for a context cap C | Theorem 4: PROVEN. Tightness: VERIFIED-EMPIRICALLY (W = 20 and 60, 103 and 43 cases per cap, 0 failures) | proof; conveyor construction [research/05 §3, §4.4] | Ch. 3 |
| 4 | One pass is not enough for addition with polynomially many rules; recursion adds no power; boards of boards give no O(log N) | Propositions 6 and 7: PROVEN | proofs [research/05 §4.3, §9.1] | Ch. 3 |
| 5 | Raster-scan lemma: one forward pass evaluates a 2-D causal grid, so multiplication needs a constant number of passes once a grid with expansion Θ(N) exists | PROVEN | proof [research/05 §6.3]. The shipped grid (D43) uses the mirrored, type 8 form of the lemma, whose proof carries over but is not written separately (Ch. 3 §3.8) | Ch. 3, 4 |
| 6 | Constant-offset lemma: with the other operand hidden by a GDEF class, every answer slot is at a fixed distance from its digit | Lemma 5: PROVEN | proof; shipped as FETCH_B and FETCH_A [research/05 §4; D36], and in the release candidate as one fetch pass per chain operand at distance R + t + 2, with the operands already read hidden as ligatures (Lemma 4.7: PROVEN) [D53] | Ch. 3, 4 |
| 7 | A theory-track adder with 4 passes, 106 glyphs and 62 subtables, correct to 32,000 digits | correctness PROVEN from Lemma 5; VERIFIED-EMPIRICALLY (3 cases from W = 1,000 up) | `hb-shape` 14.2.1 and uharfbuzz 15.0.0 [research/05 §4.1; D32] | Ch. 3 |
| 8 | Shipped + and − chains of up to 4 operands with up to 160 integer and 8 fraction digits each and a signed first operand, and an N × N multiplier to 20 × 20 digits, in unmodified HarfBuzz and CoreText | correctness of chains: PROVEN (sketch), Claims 4.8 and 4.9, not independently reviewed; VERIFIED-EMPIRICALLY | release after D54: 290,447 of 290,447 HarfBuzz 15 cases correct and abort-free in Regular (Strict 290,476 of 290,476; orchestrator's full run on merged main `5d98de4` ALL GREEN); CoreText 3,163 of 3,163 per font; six HarfBuzz versions 2.6.4 to 15.2.0 pass (12 / 12); 13,611 of 16,696 mappings observed and the other 3,085 proven unreachable by the column model of `tests/coverage_chain.py`, so reachable coverage is 13,611 / 13,611; the test fails if an "unreachable" mapping is ever observed, and it depends on the default corpus size. At D43 and D44 (two-operand integer adder to 169 digits): 267,574 of 267,574, CoreText 2,402 of 2,402, 9,281 of 9,281 reachable [D43; D44; D54] | Ch. 4, 5 |
| 9 | Fail-closed or abort-exact under every engine limit tested, never unsafe; on HarfBuzz 15.2 and newer, a cut reveal shows pending blocks (▮), never a number that is not the result | ARGUED (Ch. 4 §4.10, over the engine semantics of Ch. 3 §3.5); VERIFIED-EMPIRICALLY. That no atomic reveal exists: ARGUED (Ch. 6 §6.3.4) | release candidate: 4,115 forced aborts in Regular (146 correct, 3,949 no result, 20 partial, 0 wrong) and 4,102 in Strict, plus 139,561 budget-cut shapings on six real HarfBuzz versions, 0 wrong, pending outcomes only on 15.2.0; RT5-B's 481,283 per-op cuts, 0 wrong. Negative controls: the v1 font 790 wrong, the pre-D50 font 5,948 wrong on 15.2.0 [D51; D53; RT5-B]. At D43: 15,626 per font, 0 wrong [v2 §10; D37] | Ch. 4, 5, 6 |
| 10 | A map of engine limits and disagreements | Findings, each labelled VERIFIED, SOURCED or INFERRED in Chapter 6 | 35-row table [Ch. 6 §6.1] | Ch. 6 |
| 11 | The specification is silent on the behaviours that the constructions need (same-pass backtrack, context length caps, budget exhaustion, run splitting) | a finding about the standard | [RT3-8; research/04 §3 row 5; research/01 §7] | Ch. 3, 6 |
| 12 | The `+` and `−` engine is proven for every bare line with operands of up to 8 digits, relative to a validated model of HarfBuzz 15.0 | PROVEN under the model, for shapings that complete (trust base in Ch. 3 §3.11) | symbolic simulation over decision diagrams; 7.0 × 10¹⁷ inputs in 77 to 102 CPU-seconds on the W = 8 test build; model checked on 19.7 million final buffers, 0 disagreements; 7 planted defects and the review's 7 mutants refuted; shipped v3.2 Regular proven at n = 8 (192 shapes, 97 s) [D59; research/v3-proof.md; docs/releases/v3.2.md] | Ch. 3 §3.11, Ch. 5 |
| 13 | Division by up to 3 digits with exact decimals in `GSUB`: the repetend is barred, or 8 digits are cut and `…` shown; `ss02` shows the remainder form | VERIFIED-EMPIRICALLY | `test_div_v2` at K = 3, 150,110 of 150,110 lines in Regular and in Strict; every A / B with A and B in 0..999, plain and `ss02`, 2,000,000 of 2,000,000; RT8 checked about 530,000 division shapings against Fraction, 0 WRONG; worst growth 63.2 times against a 64-times target [D58; D62; D63] | Ch. 4 §4.14 |
| 14 | The sanitizer subtable count, not growth alone, is the binding resource of the division grid: K = 3 fits the 8-walk budget (a design margin, 2,048 subtables; the sanitizer itself fails at 16,384) only with trims and compaction (1,990 subtables), and K = 4 loses a walk | PROVEN for the growth part (Prop. 8, Ch. 3 §3.12); MEASURED for the subtable counts | 2,157 subtables without compaction, 2,082 at K = 4 with both [research/v3-compact.md §2.2; D62] | Ch. 3 §3.12, Ch. 4 §4.15 |
| 15 | Subtable order is a performance lever: ordering the subtables of mutually exclusive rules by measured frequency makes division 30 to 50% faster on short dividends with identical output | VERIFIED-EMPIRICALLY; the exclusion of every reordered pair is shown by a static check | 12,061 reordered pairs cannot match the same glyphs; about 900,000 intermediate glyph streams and 693,660 cuts per font on five HarfBuzz versions identical to v3.1; `1000/37=` 845 to 495 µs; a 20-digit dividend about 28% faster; RT9 verdict SHIP [D63; research/RT9-order.md] | Ch. 4 §4.16 |
| 16 | Glyph names in a shipped font are a hazard: repeated post names break PostScript output (91 of 142 runs wrong) and Apple FontValidator; no names break PDF text from Safari and Firefox (178 mismatches); unique names `uXXXX.<n>` work | MEASURED (PostScript text; the drawn output is simulated) | RT8-N; invariants 4c and 12 and a PostScript test added; Apple FontValidator 0 failures and 0 warnings on all three TTFs [D62; research/RT8-names.md] | Ch. 6, Ch. 7 §7.2.4 |

The multi-board fallback for engines that cap context was built and verified (13 configurations on HarfBuzz and
CoreText; exhaustive at W = 3 with 3 boards, 2,464,200 cases) and gave a speed gain of only 1.1 to 1.4 times at
full width. It is insurance, not a result about the engines tested [D33; research/08 §6A; v3 §2.5].

The statement in the title of the project, "a font that does arithmetic", is true in a bounded sense: for
operands within the widths of Section 1.6, in the engines and versions tested, the fonts produced the answer or
no answer on every input in the suites. It is not a statement about all inputs or all hosts. One slice is
stronger: for + and − on a bare line with operands of up to 8 digits, the shipped v2.0, v2.1 and v3.2 fonts (and v3.0 and
v3.1 at n = 3 and n = 8) are PROVEN correct for every input, relative to a model of HarfBuzz 15.0 that was validated by
testing and for shapings that complete [Ch. 3 §3.11; Ch. 5 §5.6.1; research/v3-proof.md; D59]. The released font also
divides by up to three digits and the promise of D51 holds for it: an expression shows its correct result, nothing
(usually `=?`), or pending blocks, never a number that is not its result. That promise is VERIFIED-EMPIRICALLY (RT6 to RT9
found a few WRONG cases, all fixed or documented as host limits, and none on the released division and reorder work), not proven [docs/releases/v3.2.md].

## 8.2 What was not shown

Collected so that the summary cannot be read more strongly than the evidence:

- **No unbounded arithmetic and no Turing completeness.** Corollaries 2a and 2b show the opposite for any fixed
  font under H1 to H7 [research/05 §2]. Maxfield's recursive font is the case that needs H1.
- **No speed advantage.** Both design families are Θ(N²) in time for full-width inputs [RT3-4]. The v2 adder
  costs O(W²) per expression from the backtrack scans of the fetch lookups. Since the chain passes, a short sum
  is about 7 times slower than in v1 (`12+30=` 35 µs in v1, 238 µs now; `1+1=` 51 µs before D53, 208 µs now)
  and a 160 + 160-digit sum takes about 9 ms on HarfBuzz 15 [v2 §5; D53].
- **No formal verification beyond + and − on a bare line.** Corollary 2c says that equivalence of rational
  transductions is decidable, so verification for all inputs up to N_max is possible in principle. It was done
  only for that slice, up to 8-digit operands, relative to a HarfBuzz 15.0 model and for completed shapings
  (Ch. 3 §3.11, Ch. 5 §5.6.1); × and ÷, text around the expression, aborts and other engines were not verified [RT3-10;
  research/05 §2; v3 §2.4]. Elsewhere, verification is bounded and statistical: exhaustive for small N (all
  2,464,200 add and subtract cases at W = 3; every 3-digit by 2-digit product), random and structured above that,
  with a rule-coverage report [D31; D43].
- **No claim about every input at large width.** The 32,000-digit adder was checked on 3 cases per width from
  W = 1,000 up. Those rows show that it builds and computes, not that it is correct on every input [research/05
  §4.1].
- **No result on DirectWrite.** Whether type 8 lookups, long backtrack, `IgnoreLigatures IgnoreMarks` and
  nesting behave as in HarfBuzz and CoreText is unknown. Maxfield reports that DirectWrite confines a nested
  match to the span of the outer match [research/02 §6; research/04 §1.2]. No D-entry for Windows exists [v2 §11].
- **No Android test, no test inside TextEdit, Pages or Keynote** (engine-level CoreText tests pass; the apps were
  not tried) [PLAN §6; v2 §11].
- **Only one Safari version was tested.** The v3.2 release build passed in real Safari, 103 / 103 (the report's
  user-agent string records Safari 17.6; no report records the macOS version), in WebKit (103 / 103) and in macOS
  CoreText (3,580 / 3,580); other Safari versions are untested [D63; report: browsers.json].
- **The independence of the engines is limited.** hb-shape, uharfbuzz, Chrome and Firefox are one engine at
  different versions and wrappers. CoreText is the only independent implementation tested [RT3-11; Ch. 2 §2.1].
- **No performance comparison against any other way of adding.** No JavaScript or native baseline was measured,
  and the thesis does not claim one.
- **No user study.** The accessibility consequences (Chapter 7) were derived from the structure of the browsers
  and not tested with a screen reader [Ch. 7, author notes].
- **Some second-round residuals remain.** RT5 found seven misread policy gaps and six engine and application
  findings (Section 8.7). D54 fixed the misreads; documented residuals: an uncovered character (CJK, emoji) still
  ends the run (`字 -3+5=` computes), Firefox's unsigned NBSP split (`1\u00a0000.5+1=` shows `1.5` in Regular), an
  8-letter word look-back, and `(2+3) = 5+1=`.

### 8.2.1 Negative results of v3

These are results that say "this does not work", each with its measurement. They are as much part of the contribution as
the constructions [docs/releases/v3.1.md, v3.2.md; D62; D63].

- **K = 4 does not fit.** Division by four digits is 72.4 times in growth with every trim that was built (MEASURED) and 64.8
  times with the one further trim costed on paper (ESTIMATE), against a target of 64, and 2,082 subtables lose the eighth
  sanitizer walk. A divisor of four or more digits shows nothing, and over 3 digits a bare `=` and not `=?` (RT8 K3)
  (Ch. 3 §3.12).
- **The divisor-sized grid was not built.** A separate K = 2 grid needs 2,422 subtables, over 2,048 (6 walks, not 8). A K = 2
  dummy column inside the K = 3 grid fits (1,991 subtables) but gains only 3 to 4% for 44 glyphs and +0.6 KB. Blocks sized to
  the divisor are infeasible, because CASCADE and FILL_B read at the row stride, no ignore flag can hide a column, and narrow
  copies need about 760 more subtables (ESTIMATE) [D63; research/grid-a.md and grid-b.md, cited through D63 and
  docs/releases/v3.2.md].
- **Shared glyph names were rejected.** They save about 4 KB of WOFF2 and break PostScript output (91 of 142 runs wrong) and
  Apple FontValidator [RT8-N; D62].
- **Post format 3 (no names) was rejected.** It saves 5.1 to 5.4 KB of WOFF2 and breaks PDF text from Safari and Firefox
  (178 mismatches; PDFKit 0 of 31 lines survive) [D62; research/v3-size.md].
- **Compression limits.** No GSUB rewrite that keeps shaping identical makes the WOFF2 noticeably smaller. The best was
  −168 B (0.3%, unwrapping Extension lookups, not recommended); subtable merges cost +52 to +828 B because Brotli
  compresses many similar small subtables about as well as fewer large ones. Compaction pays in subtables, not in bytes:
  −148 subtables at K = 2 for +660 B. Differences under 1% are noise [research/v3-compact.md §0, §1.2].
- **Class-based Type 8 does not exist.** Type 8 has only format 1, so its passes cannot be merged by class; turning a Type 8
  pass into a forward Type 6 would break the abort rule of D32 [research/v3-compact.md §1.2].
- **No speed claim even after v3.2.** The division is now 30 to 50% faster than in v3.1 and faster than in v3.0 (`1000/37=`
  about 495 µs against about 620 to 640 µs), which is still the cost of Θ(N²) shaping (Section 8.2) [D63].

## 8.3 Limits of the artifact and of the evidence

### 8.3.1 Platform limits

From the README, `docs/versions/v2.md` §11 and Chapter 6. Every row either fails closed or is out of scope, and
none was found to show a wrong answer by itself except where marked.

| Limit | Effect | Source |
|---|---|---|
| DirectWrite (Windows native apps, Office) untested | unknown; probably ignores `rlig` by default (INFERRED) | [research/02 §6; PLAN §6] |
| HarfBuzz 2.x caps output at max(32 × length, 8,192) glyphs (64 and 16,384 from 3.x) | at D43, on 2.6.4, a line of `1+1= ` repeated 48 to 51 or 71 to 77 times showed no result for the whole line. In the release candidate packed `1+1= ` grows 48.25 times, so lines of 43 or more packed units show nothing on 2.x. Never a wrong digit. No browser ships 2.x | [D38; D52; v2 §4] |
| HarfBuzz 2.7 and older reverse a right-to-left-script run before the font sees it (Ubuntu 22.04 ships 2.7.4, an inference) | Strict never computes in such a run. **Regular shows a false line** for an expression typed backwards after RTL text: 10 of 10 test lines on 2.6.4. Correct from 2.8; 3.4.0 to 15.2.0 tested. Browsers are not affected | [D41; v2 §8] |
| CoreText growth cap of 128 times the input length (the count that matters is the largest count at any stage) | all later lookups skipped; raw intermediate glyphs shown. Bounds the rod frame of addition (169 rods): `1+1=` grows 48.25 times in the release candidate (43.5 at D43), under the 64-times target. The formula is INFERRED from data points | [D29; D53; research/02 §4.3] |
| CoreText raw typesetter cutoff at 10,240 UTF-16 units | no GSUB at all in `CTTypesetter`, `CTLine`, `CTFramesetter`. Not Safari, not TextKit 1 | [research/02 §0.6] |
| Sanitizer budgets (16,384 subtables; 64 times GSUB bytes, 8 times in 2.7 and older) | the whole GSUB is dropped. The v2.0 release used 3.9% of the subtable cap and 8.12% of the byte budget on the tightest version (2.6.4); 2.44% and 6.38% at D43; v3.2 uses 12.15% and 10.99% [report: sanitizer_budget.json, hb-versions.json]; the CI limit is 25% | [research/01 §7.4; v2 §10; D53] |
| Glyph order changes sanitizer cost by an order of magnitude (a random order was 10.8 times over budget on the old multiplier) | the font depends on a build-time ordering that must be checked in CI | [RT2 "Biggest lever"] |
| Run splitting (inline markup, line wrap, bidi, fallback, `<wbr>`, ZWJ, NBSP in Firefox, every inline element in WebKit) | missing result, or **a wrong answer in Regular** when a valid-looking suffix remains. Strict converts this to no result. Right-side splits (`1+1=<b>3</b>`) remain | [RT1-1; Ch. 6 §6.4] |
| Overflow of an operand shows no result and no message | a 161-digit integer part, or a fraction of more than 8 digits, looks like bad input | [v2 §11; D52] |
| HarfBuzz 15.2 and newer stop every lookup at an abort | a cut reveal shows pending blocks (▮), possibly followed by the true last digits of the result; never a number that is not the result | [D51] |
| The hyphen guard | `10-2-3=` and other chains with two ASCII hyphens show nothing; `10−2−3=` (U+2212) computes | [D52] |
| Accessibility: the answer is not in the text | fails WCAG 1.3.1; inherent | [RT1-5; Ch. 7] |
| Subsetting | `hb-subset` drops state glyphs (fail-closed); a feature whitelist removes the rules. README: `pyftsubset` defaults only | [D34; RT2-4] |
| Firefox splits at a no-break space when a line has no ordinary space | a wrong `1 000+1=1` in Regular (Strict shows no result). The earlier eight-space limit of the guard was closed for any run length in D40. With the signed first operand, `5␣-1.5+2=` draws `0.5` in Regular (RT5-B B1, open) | [Ch. 6 §6.4.3; D40; RT5-B] |

### 8.3.2 Limits of the tests

- **Same-author oracle.** The arithmetic oracle and the policy of what counts as an expression were written by
  the same team as the font. D34 added an independent outline-based decoder (10,331 of 10,331 agreement), which
  checks that glyphs draw the digits they claim. It does not check policy. See Section 8.6, lesson 1 [RT3-12;
  D34; D42].
- **Coverage is reachability by argument and corpus.** In the release 13,611 of 16,696 mappings are
  observed and the other 3,085 are proven unreachable by a column model of the chain (D54; at D44, 9,281 and
  1,486); reachable coverage is 100% and the test fails if an "unreachable" mapping is ever observed. The
  reasons are arguments checked by simulation, not machine-checked proofs, and the result depends on the default
  corpus size [D44; D53].
- **The chain oracle is the same team's grammar.** The chain suites compare the font with the project's own
  oracle, so they check the font against the grammar, not the grammar against readers. RT5-A's Decimal fuzz
  (8,994 shapings, 0 wrong) checks the arithmetic independently; its misread findings, all with font equal to
  oracle, are exactly the kind of gap lesson 1 predicts [RT5-A].
- **Lines versus hosts.** The engine suites shape lines. Hosts add behaviour (run splitting, reuse of old
  shaping in Chrome) that a canary cannot see, which is why CI adds Arabic, packed-run, subsetting and misread
  suites [RT2 "Canary limits"; D26].
- **Machine load.** Timings in the documents come from runs on machines with different load and do not agree
  with each other; RT3 objected to mixed harnesses and the thesis reports ranges [RT3-18; v2 §5].
- **Exhaustive only for small widths.** Exhaustive coverage is at W = 3 for addition and at 3 digits by 2 digits
  for multiplication; for chains it is every combination over a fixed set of 11 small numbers (two operands) and
  7 (three operands), 10,431 lines. Wider widths are random and structured samples.

## 8.4 Open problems

The first four are the theory report's [research/05 §12]. Problem 5 is the verification route. Each states what
would settle it.

1. **Addition in 2 passes with O(1) glyphs and O(W) bytes?** A 2-pass adder exists with G = O(W), R about 200 W
   and S about 800 W² bytes (CONSTRUCTED). With one type 8 pass there is one view, and in any view containing
   both a_k and b_k their separation is |B| + 1, which suggests the answer is no, but there is no proof
   [research/05 §4.3, §12.1]. *What would decide it:* a proof by a cut argument that sharpens Theorem 4 to count
   views, or a construction.
2. **Multiplication with linear expansion.** With expansion E = O(1), G = O(1), C = O(N) and polynomially many
   rules, does multiplication need Θ(1), Θ(log N) or Θ(N) passes? Conjecture 2 says ω(1); the argument is that
   a pass offers only polynomial-size decision lists over a window, which cannot sum N products. With E = Θ(N)
   the grid gives Θ(1), so the open region is exactly the linear-expansion one [research/05 §6.2, §12.2].
3. **The NC¹ characterisation.** Conjecture 1: fonts with O(1) passes and polynomial resources compute exactly
   non-uniform NC¹. The upper bound is a proof sketch; the lower bound goes through a Barrington width-5 program
   and has not been written out. The role of skip flags (regular lookahead, so not sequential) is part of the
   open problem [research/05 §2.1, §12.3; RT3-17].
4. **Context caps and type 8 semantics in DirectWrite.** CoreText was measured to 1,000 glyphs and DirectWrite
   not at all. Theorem 4 turns any cap C_max into a minimum number of passes L ≥ N log2(10) / ((C_max + 1) 16), so
   a measured cap would give a concrete lower bound for each width [research/05 §12.4; research/02 §6].
5. **Formal verification by transducer equivalence.** Is a font equal to a reference transducer for all inputs
   up to N_max? Decidable in principle (Corollary 2c). The practical difficulties are the product construction
   over a cascade with more than 2,000 glyphs and 20 top-level lookups (D36 gives the earlier 1,524 and 14 [D36]), and the need to validate the model of HarfBuzz semantics against the real
   shaper; otherwise the proof would be about the wrong machine. A staged route is in v3 §2.4: begin with the
   adder at W = 3, cross-check with `uharfbuzz` on all shapings, and if that is out of reach state the result as
   bounded exhaustive testing [RT3-10; research/05 Corollary 2c; v3 §2.4]. Partly solved for + and −: the product
   construction provably needs ≥ 10^W states, but symbolic simulation per layout proves the adder up to 8-digit
   operands relative to a validated HarfBuzz 15.0 model, re-run on the shipped v3.2 Regular font (Ch. 3 §3.11,
   Ch. 5 §5.6.1). Open: a formal proof for × and ÷ (the product digits have no small decision diagram, v3 §2.4), proof
   with budgets and aborts, with text around the expression, and on other engines.
6. **Subregular classification.** RT3 lists an exact classification of each lookup type in the subregular
   hierarchy (Chandlee et al.) as a candidate result. A type 6 lookup with backtrack and no lookahead is an
   output strictly local rule. Not attempted [RT3-3; Ch. 2 §2.4].
7. **Escape from the ops budget by stride.** Spans over 255 are not charged in HarfBuzz 12.0 to 15.1, so a stride
   of at least 256 might avoid the multiplier grid's budget limit. CONJECTURED, engine-version specific
   [research/05 §6.3].
8. **Precedence and brackets.** `2+3*4=` and bracketed expressions are design only. A register per product term and an
   additive chain over fixed registers is CONSTRUCTED on paper, and brackets of depth up to 2 are a design. Each term
   multiplies glyph growth, which the division grid already pushes to 63.2 times against the 64-times target, and the
   sanitizer margin is 58 subtables below 2,048 [research/05 §7, §8; docs/versions/v3.md; D62].
9. **The multi-board fallback.** Built and verified as insurance for engines that cap context (Section 8.1), and left
   archived. Whether it is needed depends on the DirectWrite study of problem 4 [D33; research/08 §6A].
10. **Write-up debts in the theory** (not open mathematically, open as text): Theorem 1's handling of nested type
   2 lookups; the three steps flagged after Theorem 4 (nested lookups add no information beyond the match span;
   lineage order with insertions inside a straddling match; the "+1" in log2(G + 1)); spot-checking of the
   references marked "from memory" [Ch. 3 author notes].

## 8.5 Future work: the v3 directions

From `docs/versions/v3.md`. Multi-digit division (K = 2 in v3.0, K = 3 in v3.1), tiered rods and `=?` are in the
released fonts (below), and v3.2 reordered the division subtables for speed. The rows of the table below that name K = 2
are kept as the plan was written; the released state is in the paragraphs after the table. The items still in the table
are not in any font, and every item carries a stated engine-budget risk and a
result that would decide it. The first step is a measurement, not a build [v3 §3].

| Item | Idea | Status | The risk named in v3 | What decides it |
|---|---|---|---|---|
| Long division by a multi-digit divisor (K up to 2 built in v3.0) | an SRT grid with carry-save remainder, one row per quotient digit, estimated 7 to 8 passes; or binary-greedy restoring division at about 4N + 7 passes | SRT: CONJECTURED. Restoring: CONSTRUCTED, not built | the grid has the multiplier's shape and so its ops cost; CoreText growth on short inputs; the selection table and normalisation of B add rules | does a radix-10 SRT selection table with digit set {-9..9} fit a few hundred rules (paper-and-Python check), then a prototype at N = 4 and 8, exhaustive, with the abort-free assertion |
| Operator precedence (`2+3*4=`) | a register per product term, terms in parallel, then an additive chain over fixed registers | CONSTRUCTED, not built | glyph growth per term in CoreText, already 48.25 times for one term in the release candidate | a two-term prototype and the CoreText ratio of `1+1*1=` against 64 times |
| Brackets, depth up to 2 | depth tags, innermost first, fixed-width level results | design only | passes repeat per depth; rods of every level live in the line | depth 1 measured first; unbalanced input must show no result |
| Formal verification | Section 8.4, problem 5 | + / − proven up to 8 digits, relative to a HarfBuzz 15.0 model (Ch. 5 §5.6.1) | x and ÷ (product digits have no small decision diagram) | extend to context and chains |
| Multi-board fallback | already built (Section 8.1) | VERIFIED as insurance | more lookups; slower short sums | only the DirectWrite study; if long backtrack works there, boards stay archived |
| DirectWrite study | run the Windows kit (including the multiplier, which needs `IgnoreLigatures IgnoreMarks` on type 8 and a backtrack of 42 glyphs) | not run | none; it gates the multi-board decision | the results and a D-entry |

The syntax extensions that this list once carried (decimals, a signed first operand, chains) are in v2.0
(D52, D53; Chapter 4 §4.11), with the misread cases they needed; the second red team then
found the gaps listed in Section 8.7, whose misread fixes are D54.

**v2.1: exact decimal division (D55, D55a; built; the orchestrator's full run, real Safari included, ALL GREEN).**
÷ by one digit now answers with the exact decimal and marks the repeating digits with a bar (`10/3=3.3̅`,
`22/7=3.1̅4̅2̅8̅5̅7̅`); the remainder form `17÷5=3r2` is available under the stylistic set `ss02` [v2.1; D55]. The mechanism,
cost and fail-closed argument are in `docs/versions/v2.1.md`; the engine result found on the way (a Type 4 ligature
is not abort-atomic from HarfBuzz 12, so no ligature may touch visible glyphs) is in Chapter 6 §6.3.5 [D55a;
MEASURED]. One elementary fact bounds the design for a one-digit divisor d: the fraction of
A/d has at most 3 digits before it repeats or ends (d = 8) and a repetend of at most 6 digits (d = 7; 1 digit
for d = 3, 6, 9), so the remainder transducer of Section 4.7 only has to be continued a bounded number of steps
past the point (PROVEN, elementary: the remainders mod d take at most d values, and the period is the order of
10 modulo the part of d prime to 10).

**v3.0 (released 2026-12-24, tag `v3.0`, D56 to D61).** The three D46 prototypes were re-built
on the v2.1 engine, measured, and merged: tiered rods for + and − (a 29-rod short tier; growth 48.25 → 13.25 times; all 172
packed test lines pass on HarfBuzz 2.6.4, against 170 in v2.1), the `=?` mark (+2 glyphs, +44 B) and division by a two-digit divisor (K = 2,
an exact decimal with a bar or 8 cut digits and `…`; worst growth 59.6 times, where K = 3 gives 68.8 and K = 4 78.0
against a 64-times target). Chapter 4 §4.14 gives the constructions, Chapter 5 §5.3.1 the figures, and Chapter 5 §5.6.1
the proof re-run. The release candidate's full run with real Safari was ALL GREEN [D61]; DirectWrite was not run. What stays future work: division by three or more
digits (it needs a restructured grid; at K = 3 the grid exceeds the growth target), precedence, brackets, a proof of
the long tier at W = 160, and a cheaper MUL_CSA for the O(q N²) cost of products [v2 §12; research/v2-multiply §7].
The v3.0 statement that division by three digits needs a restructured grid was met in v3.1.

**v3.1 (released 2026-12-24, tag `v3.1`, D62).** Division takes a divisor of up to three digits (K = 3), with the display
unchanged. Two trims (A is not padded; no dividend glyph in any phase) bring the worst growth from 68.8 to 63.2 times, and
GSUB compaction (merged Type 8 subtables, Type 6 format 3 runs turned into format 2) brings the font from 2,157 to 1,990
subtables, which keeps 8 sanitizer walks. Compaction changes no shaping (911,565 shapings, 0 differences; 182,741 cuts on six
engines, 0 differences). Every hidden glyph gets a unique short name `uXXXX.<n>`. The cost was division about 35% slower, because
two-digit divisions run on the three-digit grid [D62; docs/releases/v3.1.md]. Regular WOFF2 is 59,720 B.

**v3.2 (released 2026-12-24, tag `v3.2`, D63).** The subtables of KDIV_CASCADE and KDIV_FREAD are ordered by measured
frequency inside groups of mutually exclusive rules. The output is identical to v3.1 and the v3.1 slowdown is gone: `1000/37=`
845 to 495 µs. Fonts are Version 3.200: 4,126 glyphs, 164 lookups, 1,990 subtables, Regular WOFF2 59,832 B. The full suite
with real Safari is ALL GREEN, 22 steps, 4,099 s; the proof was re-run on the shipped Regular font; RT9 said SHIP
[docs/releases/v3.2.md]. Still not run: Windows DirectWrite. What is next in the sources: the DirectWrite check, optional
removal of the COPY null-slot cost (+22 µs) and the shared K = 2 dummy column (3 to 4%) [D63].

**v3.3 (after the thesis snapshot).** Two speed extras were added after the numbers in this chapter were fixed (tag `v3.3`, Version 3.300,
D64). A null-slot pre-pass (KDIV_NULLS) nulls the unused grid slots in one walk each before KDIV_COPY: MEASURED alone, `1000/37=` 518 to
490 µs. A K = 2 dummy column lets a 1- or 2-digit divisor run with 4 of 5 CASCADE columns: MEASURED alone, 482 to 459 µs. The output is
identical to v3.2. Combined speed: `1000/37=` 496 → 443 µs (−10.6%), `1/97=` 491 → 442 µs (−10.1%), `17/50=` 348 → 306 µs (−12.0%), `1000/123=` 469 → 447 µs (−4.8%), `999/999=` 559 → 534 µs (−4.4%); `12345678901234567890/999=`, `129+871=` and `512*512=` unchanged within ±0.5% (MEASURED, uharfbuzz, median of 301 interleaved runs against the v3.2 tag); subtables 2,013 (limit 2,048); Regular WOFF2 60,768 B
[docs/releases/v3.3.md; D64]. The figures elsewhere in this chapter are v3.2's.

**v3.4 (after the thesis snapshot).** A third speed change was added to the multiplication grid (release date 2026-12-25, tag `v3.4`, Version 3.400, D65). Each cell now takes its carry from its right neighbour in the same row, which the right-to-left Type 8 pass has already rewritten, instead of from the previous row's carry-save pair; every cell is final after MUL_CSA, so MUL_CARRY is removed (`×` is four lookups) and a wrong rule fails at the first glyph it tests. The 110 MUL_CSA rules are ordered by measured frequency, as D63 did for division. The carry of a cell is at most the row's multiplier digit, so every cell sum is at most 99 and no carry leaves the leftmost cell (PROVED, `research/mul-ripple.md`). The output is identical to v3.3: an independent checker found 0 visible differences and 0 wrong products in 8,451,518 lines (MEASURED); `--mul-grid csa` rebuilds v3.3's grid byte for byte. Speed (MEASURED against the v3.3 tag): `7×5=` 290 → 119 µs (−59%), `7391×5026=` 433 → 190 µs (−56%), `739184620×502648193=` 1,004 → 388 µs (−61%), `73918462057391846205×5=` 348 → 187 µs (−46%), `5×73918462057391846205=` 485 → 309 µs (−36%), `125125*12512521=` 616 → 259 µs (−58%); `129+871=` (67 → 66 µs) and `1000/37=` (443 → 447 µs) did not move (MEASURED, uharfbuzz, Regular, median of 301 interleaved runs against the v3.3 tag, research/artifacts/v3.4/speed-v34.json); subtables 2,001 (limit 2,048); Regular WOFF2 60,192 B [docs/releases/v3.4.md; D65]. The figures elsewhere in this chapter are v3.2's, and chapters 2, 4 and 5 describe the grid as five MUL lookups (with MUL_CARRY), which is v3.3's and a `--mul-grid csa` build; v3.4 has four.

**v4.0 (released 2026-12-26, tag `v4.0`, Version 4.000; D66 to D68; after the thesis snapshot).** v4.0 rebuilds the two slowest operations and keeps the output of the old range.
The sections that describe it are 4.19 to 4.21 (construction), 5.8 (verification) and 6.12 (engine limits).

*What v4 adds.* (1) A running-total register for `×`: one row of 41 cells instead of a grid of |B| rows, so a 20 × 20 product is 84 glyphs instead of 503 and takes 257.5 µs instead of
1,153.5 µs, 4.5 times faster (MEASURED, final bench). (2) Serial long division by divisors of 2 to 20 digits, where v3.4 stopped at 3, with a completion token that blocks SEAL until
all 280 passes have run, so an unfinished division shows nothing. Long divisors show the exact decimal when it ends within 8 fraction digits, else 8 truncated digits and the cut marker;
`ss02` shows `q r rem`. (3) 80 more merged subtables (D66), and a shared glyph-ID layout that makes HarfBuzz's coverage digest skip the lookups a line does not need. (4) Test
infrastructure: independent checkers, `test_coverage` 4.3 times faster, a memory guard that re-reads free RAM.

*Same output for the old range.* The `×` output equals v3.4's on 4,316,341 lines (0 differ, 0 wrong); division by 1 to 3 digits is identical to v3.4 on 334,000 lines (RT12). The red team RT12
said SHIP on correctness (62,295 pure long-division lines × 3 styles × plain and `ss02`, 281,878 forced cuts with 0 WRONG), the full suite passed including Safari, coverage is 1,628,322 / 1,628,322
reachable mappings in both styles, and the `+` and `−` proof was re-run on the tested font (PROVEN, 192 shapes). The shipped Regular WOFF2 is 66,424 B (v3.4: 60,192 B) with 9,552 glyph IDs
(v3.4: 3,970).

*The comparison with Abacus, stated fairly.* In the project's final bench (uharfbuzz on HarfBuzz 15.0, one machine, interleaved medians, shaping time only), v4.0 is faster than the rival font
Abacus 4.001 on 20 × 20 multiplication (257.5 against 510.0 µs, 2.0 times), on every other `×` case measured, on every `+` and `−` case measured, and on divisions with divisors of up to 10 digits.
The rival is faster on a 20-digit by 20-digit division: 515 against 670 µs with the plain display, and 509 against 608 µs even with `ss02`, which is the same `q r rem` display as the
rival's; the plain v4.0 display also computes 8 decimal places, which the rival does not show. v3.4 was slower than the rival on 20 × 20 (1,153.5 against 510.0 µs). I
claim nothing about other engines, other machines or rendering. Prior art is in `research/04-prior-art-and-factcheck.md`: the running total and long division are schoolbook methods and
the contribution remains the encoding in GSUB and its verification, not a new algorithm.

*What v4.0 does not show.* DirectWrite is still not run. On HarfBuzz 2.6.4 a short line with a long divisor such as `8/0000000000009=` uses 99.41% of that engine's operation budget; no tested
line crossed 100%, and one that did would show nothing (Section 6.12.3). The sanitizer margin is 7 extra full walks, not the 8 that the design rule asks for, because the new MUL_ACC lookups
cost about 804 KB of walk work per walk (ESTIMATE); the project owner accepted it, and a v4.1 plan to win it back is measured on a patched copy (Section 6.12.4). The correctness
of the long division is VERIFIED-EMPIRICALLY, not proved; the formal proof still covers only `+` and `−` to width 8. The figures elsewhere in this chapter are v3.2's.

*Next.* The Windows DirectWrite check; the v4.1 items (the 2.6.4 margin for long-divisor lines, the 8th sanitizer walk, long-divisor speed above about 15 digits, a per-pass profile of the register,
a faster abort-engine sweep) [PLAN.md].

## 8.6 Lessons

These are lessons about method, drawn from episodes in the DECISION-LOG. Each names the episode.

1. **An oracle written by the same people shares their policy blind spots (D42).** Through D41 the test suite was
   green while both fonts showed `3-5=-2` as `3-5=-2-2`, `7-9= -2` as `7-9=-2 -2`, `2+2=.5` as `2+2=4.5` and
   `1+1=+2` as `1+1=2+2`. The right-hand guard covered a digit, `=` or spaces and then a digit after `=`, and did
   not cover a signed or decimal number. The oracle encoded the same gap, so no test could fail. It was found by
   a separate syntax study that wrote its own misread suite. The outline-based decoder (D34) did not help,
   because it checks what a glyph draws, not what policy says is an expression. A tester independent of the
   author of the policy is part of the method, not an optional extra [RT3-12; D34; D42].
2. **Abort safety needs per-expression classification (D37).** The first full v2 run reported 22 WRONG of 12,020
   aborted shapings. In every case the abort fell inside SEAL on a line of several sums: those to the left showed
   their correct result and those to the right showed none, and no digit was wrong. The classifier judged whole
   lines. The cure was to classify per expression and add the class PARTIAL, with WRONG meaning that some
   expression shows digits that are not its own result. The converse risk was checked: the v1 negative control
   still reads 779 wrong under the new classifier (790 of 15,626 at D43; 790 of 21,636 with the per-lookup
   thresholds of D47 on the release candidate). A classifier that is too strict hides what it should show, and
   one that is too lax hides what it should find; the negative control is what tells the two apart [D37].
3. **Harnesses must assert that shaping succeeded (D32).** An early "50 × 50 multiply, 0 failures" was masked:
   the runs had aborted and still printed correct digits, because type 8 lookups kept running after an abort. The
   claim was withdrawn, and the safe limit for the two-view multiplier became 32. A test that checks only the
   output cannot see the budget that was exhausted [D32].
4. **Cost must scale with the digits typed, not with the width built (D38).** The version matrix passed, yet a
   probe of three packed sums on HarfBuzz 2.6.4 showed results for the first two only. The first v2 adder made one
   nested call per rod for all 170 rods, about 350 ops for a short sum against a budget of 64 per input
   character. The font stayed fail-closed, which is why it was a regression and not a defect. Moving the work on
   empty rods into type 8 lookups, which are not charged on 2.x, made nested calls proportional to the result.
   The general rule: on engines that charge per call, measure cost per input character, because a fixed-width
   frame of empty work is paid for by every short expression on the line [D38].
5. **Safety nets must not be the design point.** Abort behaviour (type 8 still runs, insertions of the failing
   lookup are discarded) is engine-internal and differs by version: before 12.0 only the nested call is skipped,
   and from 15.2 type 8 lookups stop too (D51).
   A design that is correct only because of what an aborted engine happens to do is unsafe in another version
   [D33; research/05 §1.2]. The fail-closed rule (no digit becomes visible until the last forward pass) does not
   depend on it, but the v2 fonts did depend on one part of it: the Type 8 REVEAL had to run to the end. HarfBuzz
   15.2 stopped running it after an abort, and the 80d0e45 fonts showed the true tail of a result as a shorter
   number (`129+871=000`) without any change to the font. The first red team found it (RT4-B F1); D51 drew the
   intermediate states as pending blocks and Chapter 6 §6.3.4 argues that no font can do better [D48; D51].
6. **Silent failure is the common case, so the build must watch for it.** Every budget in Chapter 6 fails without
   a message. The defences are in the build and in CI: a sanitizer margin asserted on the worst formula, glyph
   order fixed as a design parameter, a canary that fails if `1+1=` does not compute (also after OTS, WOFF2 and
   subsetting), and a negative control for each test that guards a fix [D21; D23; RT2; D26].
7. **Theory-track numbers are not product numbers (D29).** The theory report recommended W of about 200 for
   addition. CoreText's growth cap puts the shipped limit at 169 and made 200 unsafe in Safari. A construction
   verified to 32,000 digits in HarfBuzz is a statement about HarfBuzz at a given budget. The thesis keeps the
   two numbers apart [D29; research/05 §11].
8. **Claims shrink under attack, and should.** The red team removed "arbitrary precision" (RT3-1), "first
   formal model" (RT3-3), "constant passes are faster" (RT3-4), and "works in browsers" for designs that had been
   run only in HarfBuzz and CoreText (RT3-11); it required the bounded-nesting hypothesis (RT3-6); and it
   objected that the multiplier was compared with a strawman (RT3-7, refuted by the existing 2N + O(N/C) construction, with Atrubin now cited). Each concession made the
   remaining claim checkable. The claim that survived most completely is the map of engine limits (C4) [RT3
   "What survives"; PLAN §10].
9. **When sources disagree, the measurement made later and nearer to the engine wins, and the disagreement is
   kept.** Colour-only spans were declared safe (D27, research/03) and then measured to split runs in Safari
   (RT1-1); `<wbr>` was recorded as kept and then measured as split. The correction was recorded as a correction
   [RT1-1; Ch. 6 §6.4.1].

## 8.7 Final red team

The finished fonts were attacked in four rounds (RT4 and RT5 on v2.0, RT6 and RT7 on v3.0, RT8, RT8-N and RT9 on v3.1
and v3.2), after RT1 to RT3 had attacked the research. Attackers only
reported; every fix went through its own branch and DECISION-LOG entry.

**Round 1 (RT4, D48): three Opus attackers on main 80d0e45** (misreads, engines, applications)
[research/RT4-A-misreads.md, RT4-B-engines.md, RT4-C-apps.md; D48]. The findings that mattered most:

- **B-F1, HarfBuzz 15.2 partial reveal.** An abort stops every later lookup, Type 8 REVEAL included, so a cut
  reveal showed the true tail of a result as a shorter number (`129+871=000`); on 15.2.0 the 80d0e45 font gave
  5,094 WRONG of 19,801 aborted shapings, and a natural 656,700-character line had 29,595 false expressions.
  **Conceded and fixed (D51):** sealed glyphs draw as pending blocks and REVEAL re-hides a cut seal; after the
  fix, 0 WRONG in the same sweep and on the long line. The promise was refined to "correct, nothing, or
  pending blocks" on 15.2 and newer.
- **Misreads (A1 to A10).** An operator and spaces before A (`10 - 3+2=5`), a decomposed `≠`, written answers
  starting with a dash, currency or other glyph, uncovered look-alike signs and foreign digits, letters drawn
  like digits, other space characters, and Strict's earlier `=` acting as a sentinel. **Conceded and fixed
  (D50).**
- **Applications.** The PDF text layer (C-1, corrected in D49: Chrome writes /ActualText; the real breakage
  was elsewhere), synthesized small caps splitting letters (C-2) and vertical text advancing hidden glyphs
  (C-7, B-F3). **Fixed (D49).**
- **Documented, not fixed:** Firefox's 32,760-character pieces (B-F2), `unicode-range` slicing (C-4), Chrome
  canvas shaping word by word (C-5), a WebKit line break after `= ` (C-6), slow layout of 100,000-character
  product lines (B-F4) [D48].

The lesson the round recorded: two engine facts the project relied on had changed or had never been tested
(Type 8 continuing after an abort; the print path's text extraction), so the abort sweep must run per engine
version [D48]. It now does: 139,561 budget-cut shapings on six versions, 0 WRONG (141,092 at the pre-D54 RC) [D54].

**Round 2 (RT5): two attackers on main 97d7099**, which has the release candidate's fonts (D54 then fixed the misreads).

- **RT5-A (misreads in the v2 syntax)** found seven items, R5-A1 to R5-A7, every one with the font equal to the
  oracle: policy gaps, not implementation errors. The most serious: `(2+3) -3+5=` shows `2` (a signed chain
  after spaces after an operand-ending glyph); `π-0.14+1=` shows `0.86` in Regular (an uncovered character
  before the sign); full-width and Arabic decimal points are not covered (`1．5+2=` shows `7`); `7-9=(-2)` is
  not guarded; in Strict an `=` after spaces after a digit is still a sentinel; the hyphen guard is ASCII-only
  (argued not a bug). Its checks found no arithmetic error: 163 hand lines on six HarfBuzz versions with no
  disagreement, 150,000 structured random lines with no font-versus-oracle mismatch, and 8,994 random signed
  decimal chains against Python's `Decimal`, 0 wrong [RT5-A].
- **RT5-B (engines and applications)** found six: Firefox's NBSP split before a sign (`5␣-1.5+2=` draws
  `0.5` in Regular, WRONG-looking); Firefox's 32,760-character cut inside a decimal (the documented F2 class);
  WebKit measuring chain lines per piece after `-` (layout); pending blocks next to a visible point (cosmetic,
  within D51); a WORD JOINER inside a decimal giving no result in Firefox (fail-closed inconsistency); and D51's
  glyph count (13, really 14). What held: 481,283 per-op cuts on 14.2.1 and 15.2.0 in both fonts, 0 WRONG;
  length-cap probes on all six engines, 0 WRONG; the PDF text layer in all three engines [RT5-B]. RT5-B did not
  re-run CoreText, the LCD font's abort sweep or a full per-op sweep on 2.6.4 to 11.
- **Disposition: D54, adopted.** The fixes (signed-chain boundary, covered inert glyphs, look-alike separators,
  written-answer guard, a leading sign needing an in-run space, the crossed pending block) are on `main`
  (`ff9d695`, merged as `5d98de4`) and verified by the orchestrator's full run (ALL GREEN, 2,415 s). The numbers in
  this thesis are from the fixed build unless marked RC.

**Round 3 (RT6, RT7) on v3-rc.** RT6-A attacked the tiers (315,863 per-op cuts, 0 WRONG), RT6-B the division grid
(770,969 cuts, 155,000 checked lines, 0 WRONG), and RT7 the release candidate (about 820,000 cuts, 128,000 output-cap
stops, 209,000 fuzz lines for the mark; 0 MISLEADING and 0 FALSE_MARK) [research/RT6-A-tiers.md, RT6-B-div.md,
RT7-rc.md; D60]. The new engines held. What the rounds found:

- **Fixed in v3.0:** a combining keycap inside an operand (A2, B2; WRONG in Regular), the LCD build crash with the grid
  flag (B4), a K = 8 claim about HarfBuzz 2.6.4 that did not reproduce (B5), and two doc gaps (A7 and B8: only the output
  cap cuts inside EXPAND on 14.2.1 and older).
- **RT7 F1, the largest:** hidden default-ignorable characters (TAG characters, Mongolian free variation selectors)
  inside an expression end it for GSUB and give a wrong number on every HarfBuzz, in Strict as well, with no host split
  involved. It predates v3 and the v2 tests shared the oracle's blind spot (the oracle did not list U+180F). The fix
  covers them as inert glyphs (D60, cf56b47) and brings RT7's F1 sweep to 0 WRONG on every engine tested.
- **RT7 F2 to F8, host behaviour:** the keycap fix does not reach Chrome and Firefox (emoji fallback); several hosts split
  a run at invisible characters, so the piece after the split computes; a written answer after such a split computes in
  Strict too; and CoreText over 10,240 UTF-16 units shows a bare `=`. Two of the README's host rules were wrong and are
  corrected in v3.0.
- **RT7 F5, new in v3:** after a host run split, a `=?` can stand beside a written answer (FALSE_MARK). It needs a host
  split and is documented.
- **Policy question (RT6-B B3), decided in D61:** dates such as `12/25=` compute as a two-digit division (`0.48`);
  the user kept v2.1's rule.

The lesson repeats the earlier rounds. The arithmetic and the new engines held; the failures were again in what the
engine treats as part of the expression, and the shared oracle again hid one of them (Section 8.6).

**Round 4 (RT8, RT8-N, RT9) on v3.1 and v3.2.** RT8 attacked three-digit division: about 530,000 division shapings checked
against Fraction (an exhaustive 440,000 of 1- to 2-digit A by 3-digit B among them), 323,198 per-op cuts on 4 engines, 115,575
output-cap stops and 147,530 compaction comparisons, with 0 WRONG, 0 FALSE_MARK and 0 MISLEADING; its doc findings were that
fractions with a three-digit denominator compute (`1/128= inch`, K1), a divisor over three digits shows a bare `=` (K3), and
the worst growth and the HarfBuzz 2.x line limits changed (K4, K8) [research/RT8-k3.md; D62]. RT8-N rejected the shared glyph
names that the v3.1 plan had approved (Section 8.2.1; Ch. 7 §7.2.4). RT9 attacked the subtable reorder: a static check that
all 12,061 reordered pairs are disjoint (a planted overlap is caught), 693,660 per-op cuts per font on five HarfBuzz versions
identical to v3.1, CoreText 3,580 of 3,580, and the verdict SHIP [research/RT9-order.md; D63]. The three reports show the same
pattern as before: the arithmetic held, and the failures were in the surroundings (names, order, documentation). The
reproducible builds and the full red-team history are in Chapter 5.

What the first two rounds show together: the arithmetic held under attack in both rounds; the failures were in what
counts as an expression and in what an engine does after it gives up. Both are places where the specification
says nothing (Chapter 6 §6.10).

## 8.8 Closing

A font is a fixed cascade of finite-state passes whose reach is bounded only by what the engine lets a rule look
at. That is enough to add and subtract chains of up to four numbers of up to 160 integer and 8 fraction digits,
to multiply numbers of up to 20 digits, and to divide by a number of up to three digits with an exact decimal,
inside HarfBuzz and CoreText as they ship, and it is provably not enough to add numbers of every length. Between
those two statements lies the work of this thesis: the model in which the second statement is a theorem, the
constructions that make the first true, and the list of places where the engines stop, silently, before the
mathematics does.

The most durable result may not be the calculator. The engines accept fonts whose behaviour depends on budgets
that the specification does not mention and that differ by version, and a font can be built to show different
text from the one that was typed. The calculator makes both facts measurable, and Chapters 6 and 7 record what
was measured and what follows from it. What remains is to run the same fonts on DirectWrite, to extend the proof that now covers + and − to × and ÷, and to find out whether the two open bounds on addition and multiplication
are the truth or only the limit of the constructions found so far.

---

## Author notes for the v3.2 update

- Rows 12 to 16 of Section 8.1 and Section 8.2.1 compile statements from D59, D62, D63, `docs/releases/v3.1.md`, `v3.2.md`,
  `research/v3-compact.md`, `research/RT8-names.md` and `research/RT9-order.md`. `research/grid-a.md` and `grid-b.md` are
  in this checkout; their numbers (2,422 subtables; 3 to 4% for 44 glyphs; about 760 subtables) match D63 and the v3.2
  release notes (checked in the red-team review).
- "Row 13" evidence combines `test_div_v2` (D62, D63) and RT8's Fraction check; the 2,000,000 figure is grid-b's own exhaustive run
  from the v3.2 notes.
- The sentence in Section 8.2.1 that K = 4 misses "the target and the 8-walk margin" distinguishes two constraints; the sources
  list both, and calling the eight walks a margin is an inference (Ch. 3 §3.12).
- Table rows in Section 8.5 still mention K = 2 and v3.0 status, as the plan was written; the paragraphs after the table are
  the current state.
- Older figures in Sections 8.1 to 8.3 (D54 numbers: 290,447 cases, 13,611 mappings, 169-rod frames) describe the v2.0 release and
  were not recomputed for v3.2. The v3.2 suite figures are in `docs/releases/v3.2.md`.
- *Red-team review (v3.2, 2026-12-24).* Added an orientation paragraph; joined the results table, which a blank line had split
  after row 11; row 14 names the 8 walks as a design margin; "PostScript printing" became "PostScript output"; the v3.0
  paragraph now says that the release candidate's full run had real Safari (D61) and that all 172 packed lines pass on 2.6.4
  (not that the 2.x limit is gone); B3 is decided (D61); the Safari bullet in Section 8.3.1 uses the v3.2 figures.
