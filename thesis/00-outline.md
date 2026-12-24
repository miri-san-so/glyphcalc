# GlyphCalc: thesis outline

Working title: **What can a deployed text-shaping engine compute? Arithmetic with OpenType GSUB substitutions.**

Scope note. The research question is about the computational model and resource envelope of deployed
shaping engines, and where those engines disagree. The calculator font is the benchmark workload, not a
product claim [PLAN §8; RT3-14 in research/DECISION-LOG.md].

Convention. Placeholders of the form `[[v2: ...]]` mark results that do not exist yet; numbers are those of
the v2.0 release (main 5d98de4, D54 verified) unless marked D43, 80d0e45 or RC. Claims carry a source in brackets: `[research/05 §4.1]` is a research file and
section, `[D29]` is a DECISION-LOG entry, `[RT3-6]` is a red-team objection.

Status of the chapters in this folder:

| Chapter | File | Status |
|---|---|---|
| 1 Introduction | `01-introduction.md` | drafted |
| 2 Background and prior art | `02-background.md` | drafted |
| 3 Model and theorems | `03-model-and-theorems.md` | drafted |
| 4 Constructions | `04-constructions.md` | drafted; Sections 4.2 to 4.10 at 80d0e45 with release-candidate notes, Section 4.11 (decimals, signed first operand, chains) at the v2.0 release candidate 26f049f; totals to confirm after D54 |
| 5 Implementation and verification | `05-implementation-and-verification.md` | drafted (numbers are the v2.0 release, D54 verified; DirectWrite placeholder remains) |
| 6 Engine limits | `06-engine-limits.md` | drafted |
| 7 Ethics and dual use | `07-ethics.md` | drafted |
| 8 Conclusion and open problems | `08-conclusion.md` | drafted (v3.0 released; red-team rounds through RT7 described; D54 and D60 fixes adopted) |

---

## Chapter 1. Introduction (drafted: `01-introduction.md`)

- The idea: type `129+871=` and the font draws `1000` after the `=`. The answer is drawn, not stored in
  the text. Copy gives `129+871=` [PLAN §1].
- The research question: what can deployed shaping engines (HarfBuzz, CoreText) compute, within which
  resource limits, and where do they disagree? [RT3-14; PLAN §9 item 4]
- Why arithmetic: it is a benchmark workload that needs carries (a right-to-left dependency) and column
  alignment (a variable-distance dependency) [D1, D2].
- Honest scope: width-N, not arbitrary precision; not Turing complete; no speed claim [PLAN §9 "Not claimed"].
- Contributions, stated in the narrowed form (see the list below), each with a pointer and its evidence.
- What the artifact does today (capability table), and a reading guide.

## Chapter 2. Background and prior art

- The shaping pipeline: runs, cmap, GSUB stages, lookup order, GPOS, drawing.
- The GSUB lookup types used (1, 2, 3, 6, 7, 8), lookup flags and GDEF classes as "views".
- Prior art with honest positioning: Skala 2010, Johnson 1972, Kaplan and Kay 1994, Chandlee et al.,
  Atrubin 1965, Numderline, Litherum's Addition Font, glyph-machine, Geist Mono Highlight, Fontemon,
  llama.ttf.
- What each prior work did, what is new here, and what is not claimed.

## Chapter 3. Model and theorems

- Framing: the de-facto computational model of deployed engines, valid where the specification is silent
  [RT3-8].
- Hypotheses: bounded nesting [RT3-6], finite glyph alphabet, one shaping run, no budget exhaustion.
- Lookup semantics (table of types), views, resource measures.
- Theorems 1 to 4, Lemma 5, the raster-scan lemma, each with its status label and a proof or sketch.
- Conjectures and open problems.

## Chapter 4. Constructions (drafted: `04-constructions.md`)

- Three tools turn a variable distance into a constant one: padding (× and ÷ A), rods (+, −, ×) and GDEF views
  [D19, D31, D36, D43; research/05 §4; research/06; research/08].
- The pipeline: 20 top-level lookups, per-lookup type, flag, reach and rule counts, and which lookups act on
  which operator; why SEAL is the last forward pass.
- Front end: GLUE, TAG (position-free tags for + and −, and for B of ×), CONFIRM (revert cascade, row kinds), PAD.
- + and −: rods at constant distances W+2 and W+3 (Lemma 5 with K = W+1), exhaustion, overflow to `dead`,
  sign-magnitude subtraction; W = 169 set by the CoreText growth cap [D29, D36, D38].
- ×: the N×N soroban grid of five Type 8 passes, GDEF fill and read views, carry-save invariant; N = 20 [D43].
- ÷ by one digit: the remainder transducer, and from v2.1 the exact decimal with a repetend bar (`ss02` for `3r2`; D55, D55a); `÷0` gives `E`; long division as design only [research/06 §5].
- Guards: loose and strict left boundary; right guard including space runs and signed answers [RT1, D35, D40, D42];
  layout safety [D19]; column locality.
- Fail-closed per expression, argued per failure mode, with the abort-sweep evidence [D33, D37, D38].
- Worked examples with the glyph stream after each pass (re-derived by cutting the lookup list).
- Syntax extensions: decimals (F = 8), a signed first operand, + − chains of up to M = 4 operands; fetch
  distance R+t+2 (Lemma 4.7), signed accumulator and NORMALIZE (Claims 4.8, 4.9), hyphen guard, run-split
  residuals [D52, D53; RT5]. Constructions kept on paper or as fallbacks (theory adder, conveyor, multi-board,
  two-view multiplier, D30 grid) [D28, D30, D32, D33].

## Chapter 5. Implementation and verification (drafted: `05-implementation-and-verification.md`)

- Generator architecture: Python to feature-file text to feaLib to fontTools post-processing (Type 7 wrapping,
  RTL script tags off for Strict, COLR for LCD); one constants module; glyph inventory and glyph order as a design
  parameter; the GDEF ligature and mark classes as lookup "views"; the three fonts [D8, D12, D25, D41].
- Which invariants are enforced by construction, which by a test, and which by neither (Section 5.1.6).
- Verification methodology: the independent Oracle and hand-written RT1 cases; the outline decoder; exhaustive
  small-domain, random and length-pair HarfBuzz suites with abort assertions; CoreText glyph-stream comparison and
  growth ratio; forced-abort sweeps with per-expression CORRECT / NO_RESULT / PARTIAL / WRONG and the v1 positive
  control [D33, D37]; the six-version patched HarfBuzz matrix with packed lines and Arabic runs [D38, D41]; sanitizer
  headroom; browser width checks and Chrome live typing with a negative control [D26, D34]; canary, OTS and
  subsetting; mapping coverage; Windows kit; red-team process [RT1 to RT3].
- Results table with sources, and the cases where a document and a report differ.
- What the tests taught the tests (D32, D37, D38, D42).
- Threats to validity: DirectWrite, one Safari version, width-only browser checks, oracle shares policy and constants,
  "exhaustive" is small-domain, coverage (85.7% of mappings observed at D43; after D44 every unobserved mapping is
  proven unreachable, 1,486 of them, and reachable coverage is 100%; release 13,611 observed, 3,085
  proven unreachable, D54), abort-sweep sampling, six versions only,
  timing noise, untested invariants.
- Formal verification route: decidable equivalence of rational transductions; the product construction is not
  carried out, but + / − is proven by symbolic simulation relative to a HarfBuzz 15.0 model (§5.6.1) [RT3-10;
  research/05 Corollary 2c; research/v3-proof.md].
- Open placeholders: `[[v2: Windows DirectWrite results]]` (no Windows data exists). Filled for the release
  candidate: syntax-extension tests, the red-team rounds (RT4 and RT5; D54 adopted and verified), final numbers (D54, verified).

## Chapter 6. Engine limits (drafted: `06-engine-limits.md`)

- Sanitizer budgets and the silent whole-GSUB drop.
- Shaping budgets per HarfBuzz version, partial aborts, and the abort-safety taxonomy.
- CoreText's 128x growth cap and its other cutoffs.
- Run-splitting rules per browser, the Arabic double application, Chrome's reshaping of edited text, and
  `morx` disabling GSUB.
- One summary table: limit, engine, how it fails, defence.

## Chapter 7. Ethics and dual use (drafted: `07-ethics.md`)

- Accessibility: the answer is invisible to assistive technology, copy, search and PDF text (WCAG 1.3.1).
- Deception and dual use: data-dependent display is new compared with ordinary "lying glyph" fonts.
- Mitigations built in, and mitigations proposed.
- A proposal: renderers or validators flag fonts whose substitutions insert digit glyphs.

## Chapter 8. Conclusion and open problems (drafted: `08-conclusion.md`)

- Summary of what was shown, with the status labels of the theorems.
- Open problem: addition in 2 passes with O(1) glyphs and O(W) bytes [research/05 §12.1].
- Open problem: multiplication with linear expansion, O(1), O(log N) or O(N) passes [research/05 Conjecture 2].
- Open problem: the NC1 characterisation of O(1)-pass polynomial-resource fonts [research/05 §2.1, §12.3].
- Open problem: context caps and Type 8 semantics in DirectWrite [research/05 §12.4; research/02 §6].
- Open problem: formal verification by transducer equivalence [RT3-10].
- Future work: long division in a raster grid (conjectured), precedence and brackets (design only)
  [PLAN §4; research/05 §7, §8].
- v3.0 released 2026-12-24 (D56 to D61): tiered rods (W1 = 20), `=?`, ÷ by two digits (K = 2), the keycap fix and the proof
  re-run, with RT6/RT7 (ch4 §4.14, ch5 §5.3.1, ch6 §6.3.6, ch8 §8.5 and §8.7).
- Future work: ÷ by three or more digits, precedence, brackets, the long-tier proof at W = 160, DirectWrite.
- What was not shown, platform limits, limits of the tests, lessons (D32, D37, D38, D42, D51), and the two
  red-team rounds on the finished fonts (RT4: D48 to D51; RT5: D54, verified; RT6 and RT7 on v3: D60).

---

## The contribution list (as PLAN §9 states it, after red-team narrowing)

1. **New theorems in an engine-accurate model.** We model one lookup as a finite-state transducer pass, whose
   backtrack or lookahead sees output, with mark skipping, insertion and bounded nesting. The informal
   transducer analogy is old (Skala 2010; rewrite-rule theory, Johnson 1972 and Kaplan & Kay 1994). What is
   new:
   - the **passes-versus-reach lower bound** (Theorem 4) and its tightness
   - the **raster-scan lemma** (one pass evaluates a 2-D local recurrence)
   - the precise "a fixed font computes a rational function" statement.
2. **Constant-pass arithmetic for variable-length typed numbers.** Constant-offset reads exist in prior
   art (glyph-machine, Geist Mono Highlight). New:
   - deriving the alignment for variable-length operands (position tags with padding, or fixed rods with
     temporary mark-skipping)
   - a 4-pass adder correct to 32,000 digits
   - N×N multiplication in a constant number of passes: the shipped grid of five Type 8 lookups, N = 20 (D43);
     the earlier 7-pass prototype (D30, research/08 §6.2) is superseded and is not in any shipped font
   - multi-board (limbs) for engines that cap reach.
3. **The first width-N calculator font that works in unmodified browsers** (Chrome, Firefox, Safari). The only
   earlier adder font (Litherum, 2019) needed a patched HarfBuzz.
4. **A map of the real engine limits, and where engines disagree.** It covers:
   - the sanitizer budgets that silently drop GSUB
   - partial aborts and the three abort-safety classes
   - Safari's 128x growth cap
   - run-splitting rules in each browser
   - the spec's silence on backtrack semantics.

Not claimed: Turing completeness (it is not), arbitrary-size numbers (every font has a maximum N), speed
(both designs take Θ(N²) time for full-width inputs; constant passes buy robustness inside the limits).

[PLAN §9. Reproduced verbatim except that "128×" is written "128x", "Θ(N²)" is kept, and the bullet "7-pass multiplication" is replaced by the shipped D43 grid, with the 7-pass prototype marked as superseded (Chapter 1 §1.5, C2; Chapter 4 §4.6).]

Notes for the author on this list:

- Item 3 depends on the v2 font and on Safari evidence. The wording "the first ... that works in unmodified
  browsers" is limited by the RT3 check that no earlier source does decimal positional addition of
  variable-length typed operands in stock HarfBuzz and CoreText; that is a search result, not a proof of
  absence [RT3 "What survives"; research/04 §2.1 marks absence as unverified].
- Item 2's "4-pass adder correct to 32,000 digits" is a theory-track construction, tested with hb-shape
  14.2.1 and uharfbuzz 15.0.0 [research/05 §4.1; D32]. It is not the adder that fits inside Safari's
  growth cap; the shipped rod adder uses W = 169, a chosen width inside the measured limits [D36; v2 §5].
