# RT3: Red-team attack on theory, novelty, methodology and value

Reviewer stance: the most skeptical member of the committee. The job here is to find where the thesis is wrong,
overstated, not novel, or weakly supported. Each objection gives the **claim** under attack, the **evidence**,
a **severity** (FATAL = the claim as worded cannot stand; MAJOR = a committee would block it until fixed; MINOR =
needs rewording or one more experiment), and **what the defenders must show** to refute it.

Scope read: DECISION-LOG D1–D22, research/00, 01 (skimmed), 02 (§0, §6), 04, 06, 07, prototype/README,
research/artifacts/arith-design. **research/05 (theory) and research/08 (abacus) did not exist when this was
written (2026-12-23, ~01:50)**, so the theory objections target the formal claims in 00, 04 §2.4, 06 §1 and D14.
Theory track: these are the objections 05 has to answer.

All experiments are reproducible from `/private/tmp/claude-501/s/953631655332/scratchpad/redteam-research/`:
`bench.py` (fixed-frame vs transport timing), `benchmul.py` (N×N scaling), `coverage.py` (rule coverage of the
shipped tests), `exhaust.py` (exhaustive small-N test), `table1pass.py` (one-pass lookup-table adder),
`recurse.py` (single-lookup recursion depth). Engines: uharfbuzz 0.57 (in-process) and hb-shape 14.2.1.

---

## Summary table

| # | Objection | Severity |
|---|---|---|
| 1 | "Arbitrary-precision" contradicts the project's own impossibility argument | FATAL (as worded) |
| 2 | The fixed-frame technique (pad, then read at a constant long offset) is prior art: glyph-machine Life, Oct 2026 | FATAL for contribution 2 as worded |
| 3 | The "formalisation" is a corollary of 1972–2015 rewrite-rule theory | MAJOR |
| 4 | "Constant passes" is a cost-measure artifact: time is Θ(N²) for both designs, and font bytes go from Θ(1) to Θ(N²) | MAJOR |
| 5 | Lower bound and constant-pass claims contradict each other; the stated dichotomy is false | MAJOR |
| 6 | The rationality theorem ignores nested-lookup recursion, which stock HarfBuzz allows to depth 64 (measured) | MAJOR |
| 7 | The N×N multiplier is asymptotically beaten by a 1965 construction; "3N+5 instead of N²" compares against a strawman | MAJOR |
| 8 | The formal model describes HarfBuzz and CoreText, not OpenType: the spec does not guarantee that backtrack sees same-pass output | MAJOR |
| 9 | Random tests left 38% of PAD rules and 77% of length pairs untested at N=50 | MAJOR |
| 10 | No verification argument, even though the theory makes one possible | MAJOR |
| 11 | Cross-engine evidence is mostly one engine; fixed-frame fonts were tested in zero browsers; DirectWrite was never tested | MAJOR |
| 12 | The oracle shares its display map with the font under test (circular) | MINOR |
| 13 | Value: displayed ≠ text (accessibility, copy, search), and the font can show a WRONG answer in Chrome | MAJOR |
| 14 | Value: the no-JS niche barely exists where web fonts work; JS does this in one line | MAJOR |
| 15 | For N ≤ 3 a one-pass lookup table works, so every claim must be stated for N ≥ 4 | MINOR |
| 16 | "Any N" is capped by format limits (glyph IDs, uint16 counts) | MINOR |
| 17 | Sloppy automaton claims (Type 6 "is" a sequential FST; the information bound omits the input window) | MINOR |
| 18 | Performance numbers mix engines, versions and harnesses | MINOR |
| 19 | List of statements to weaken | — |

What survives the attack is listed at the end.

---

## 1. "First arbitrary-precision adder" contradicts the thesis's own theorem — FATAL (as worded)

- **Claim (D14):** "the first arbitrary-precision adder that works in unmodified browsers."
- **Evidence:** 04 §2.4 argues, correctly, that no fixed lookup list computes `A+B=` for unbounded |A|, |B|. Every
  font in this project has a build-time width N: the prototype is tested to N=400, and the fixed-frame fonts to
  N=50 (add), 120 (÷1) and 20 (N×N). So the font is a **bounded-width** adder. "Arbitrary precision" in the usual
  sense (bignum, no fixed bound) is exactly what the thesis proves impossible.
- **Defenders must:** reword it as "a width-N decimal adder, N fixed at build time (tested to N=400)", or show
  one font that adds operands of every length. Their own theorem says they cannot.

## 2. Fixed-frame alignment is prior art — FATAL for contribution 2 as worded

- **Claim (D4, D14, D19):** "a constant-pass fixed-frame construction for bounded width" is a contribution.
  Pad operands with invisible glyphs so every column sits at a constant distance, then read it with a long
  wildcard backtrack.
- **Evidence:**
  - **glyph-machine Life** (agustingianni, created 2026-10-17, already cited in 04 §1.4b for other reasons).
    `src/build_life.py` does exactly this, two months earlier:
    - It lays a 2-D board out with a constant stride `W = ROWS + 1`.
    - It **pads with Type 2**: `lookup EXPAND { sub open by pad×W; sub close by pad×W; }`, with the comment
      "Each bracket becomes W pads … so LEFT and RIGHT always have a glyph to look at".
    - It reads the neighbour at a constant long distance through a wildcard gap:
      `sub <v=k> [pad sep CELLS]×(W−1) cell' lookup SETX_k;`.

    That is the same rule shape as 06 §0 `sub aV7 @LAYOUT×(D−1) slot' by sa7;`. Source checked:
    https://github.com/agustingianni/glyph-machine/blob/main/src/build_life.py and the README ("the cells to its
    left and right are one column (21 glyphs) away").
  - **Geist Mono Highlight** (2026-12-21) ships a class-based rule with an **8,160-glyph backtrack**
    (04 §1.1). Reading state at a fixed long offset with a wildcard context is therefore shipped practice.
  - **glyph-machine's calculator** already uses the lookup-table approach ("a rule for every pair of numbers").
- **What is left that is new:** normalising *variable-length, user-typed* operands into a fixed frame, by
  driving a Type 2 PAD from the R→L position tags (TAG → CONFIRM → PAD). That is a real but small step.
- **Defenders must:** cite glyph-machine Life and Geist as the source of the stride/long-context technique.
  Restate contribution 2 as "position-tag-driven padding that turns variable-length decimal operands into a fixed
  stride". Then show that this step is non-obvious, for example that a reader knowing glyph-machine would not
  immediately do it.

## 3. The formal model is not new — MAJOR

- **Claim (D14, 04 §2.1):** "No peer-reviewed work formalises the computational power of font shaping";
  formalising GSUB as a cascade of finite-state transducer passes is publishable.
- **Evidence:** a GSUB lookup is a *directional, obligatory, context-sensitive rewrite rule*:
  - Type 6 is applied left to right, and its left context (backtrack) reads already-rewritten output.
  - Type 8 is applied right to left.
  - A feature is an ordered cascade of such rules.

  The theory of exactly this object is standard:
  - C. D. Johnson, *Formal Aspects of Phonological Description*, Mouton 1972: ordered non-cyclic rewrite rules
    are finite-state.
  - R. M. Kaplan and M. Kay, "Regular Models of Phonological Rule Systems", *Computational Linguistics*
    20(3):331–378, 1994 (https://aclanthology.org/J94-3001/). Each rule compiles to a transducer, and the
    cascade is their composition. Left-to-right and right-to-left iterative application are treated
    explicitly.
  - M. Mohri and R. Sproat, "An Efficient Compiler for Weighted Rewrite Rules", ACL 1996: directional
    application modes.
  - J. Chandlee, R. Eyraud and J. Heinz, "Learning Strictly Local Subsequential Functions", TACL 2014
    (https://aclanthology.org/Q14-1038/), and "Output Strictly Local Functions", MoL 2015
    (https://aclanthology.org/W15-2310/). A rule whose left context reads *output* is precisely their
    (left-)OSL class. That is a Type 6 lookup with backtrack and no lookahead.
  - Informal precedent inside typography: M. Skala, "The Terrible Secret of OpenType Glyph Substitution"
    (≤ Dec 2010, https://ansuz.sooke.bc.ca/entry/131). It says GSUB tables are "in a mathematical sense …
    equivalent to a finite state transducer's state-transition tables" and attributes non-Turing-completeness
    to the "forward-moving-pointer limitation".

  "Fixed cascade ⇒ rational function" therefore follows in a few lines from Kaplan & Kay plus Elgot–Mezei.
  The 04 bibliography cites Elgot–Mezei, Schützenberger, Choffrut and Mohri 1997, but not the rewrite-rule
  literature, which is the directly applicable body of work.
- **Defenders must:**
  - cite Johnson, Kaplan & Kay, Mohri & Sproat and Chandlee et al.;
  - state precisely what is new. Candidates that might be new:
    - an exact classification of each lookup type (with LookupFlag skipping, mark-filtering sets, nested
      lookups and Type 2 growth) in the subregular hierarchy (ISL / OSL / subsequential / rational);
    - per-engine resource bounds;
    - a cost model that predicts measured shaping time (see 4).

    "Fonts are transducers" alone is not a contribution.

## 4. "Constant passes" is a cost-measure artifact — MAJOR

- **Claims:**
  - D4/D19: "a constant number of lookups whatever N is".
  - D22: transport is "NOT v1" because "shaping time grows ~N²".
- **Evidence (measured).** Same engine (uharfbuzz in-process), same worst-case input `9…9+0…01=` at full width,
  best of 5. Fixed-frame = `build_addmul.py` from artifacts (which also carries the ×1 back end). Transport =
  prototype `GlyphCalc-N*.ttf`.

  | N | fixed-frame time | transport time | ff / tr | fixed-frame GSUB | transport GSUB |
  |---|---|---|---|---|---|
  | 10 | 49 µs | 60 µs | 0.82 | 17.5 KB | 12.3 KB |
  | 20 | 155 µs | 201 µs | 0.77 | 30.7 KB | 12.4 KB |
  | 50 | 802 µs | 1,140 µs | 0.70 | 104 KB | 12.6 KB |
  | 100 | 3,001 µs | 4,365 µs | 0.69 | 290 KB | 13.0 KB |
  | 200 | 11,431 µs | 17,228 µs | 0.66 | **963 KB** | 33.9 KB |

  - **Both designs are Θ(N²) in time.** Fixed-frame local exponents are 1.9 (50→100) and 1.93 (100→200). The
    win is a constant factor of 1.2–1.5×. Fewer passes, but each COPY rule walks a 2N-glyph wildcard
    backtrack for each of N+1 slots, so the work is the same order.
  - **The fixed-frame GSUB grows Θ(N²) in bytes.** The PAD lookup stores a separate pad sequence of length N−p
    for every (digit, p): about 10N² glyph IDs. The transport GSUB is Θ(1) in bytes, because identical passes
    share storage. That sharing is also what triggers D21, which is the one *real* reason to prefer fewer
    passes. It is an artifact of HarfBuzz's sanitizer budget, not a theoretical property.
  - Lower bound sketch: in HarfBuzz, reading a glyph at distance d costs Θ(d) skippy-iterator steps, and every
    one of the N result columns needs information from distance Θ(N). Either you walk (Θ(N) per slot) or you
    relay through carriers (Θ(N) glyph rewrites per digit). Under that model Ω(N²/log|Σ|) elementary operations
    are needed whatever the pass count. If so, "constant passes" buys nothing asymptotically in the measure that
    users feel.
- **Defenders must:**
  - adopt a multi-dimensional cost measure (top-level passes P, maximum context L, glyphs |Σ|, rules/bytes,
    and measured time) and report all of them for every design;
  - withdraw "shaping time grows ~N²" as the reason transport is not v1;
  - either prove the Ω(N²) time bound for HarfBuzz's matching model, or exhibit an o(N²) design.

## 5. Contradictory pass-count claims; the stated dichotomy is false — MAJOR

- **Claims:**
  - 00: "That needs one pass per column ('transport'), so ~N+1 passes."
  - 04 §0.5 / §2.4: "the pass count must grow with N (or the rule count must grow exponentially, using long
    contexts…) … O(N) passes is the right design."
  - D19: addition in 7 passes for any N, with **linear** context (2N+3) and **10** COPY rules.
- **Evidence:** D19 refutes the 04 dichotomy outright. Passes are constant, context is linear (not exponential),
  and the rule count is constant per pass. The 04 statement is a confusion between a *uniform* statement (no
  single font works for all N, which is true) and a *non-uniform* one (a width-N font needs Ω(N) passes, which
  is false).

  Worse, Elgot–Mezei, cited in the same section, says every rational function is a left-sequential function
  followed by a right-sequential one. Every function on a finite domain is rational, so **2 passes suffice for
  any fixed N**, at the price of an exponential state alphabet. Even with constant context, "N+1 passes" is not
  a lower bound: carriers that encode k digits per glyph (|Σ| ≤ 65,535 allows k ≈ 3–4) give about N/k passes.

  A defensible statement is an information trade-off:
  - In one L→R pass, what crosses a cut is at most the last L backtrack glyphs plus a ≤64-glyph input window
    that spans the cut. In one Type 8 pass, it is the L backtrack glyphs.
  - Hence Σ_passes (L_i + I_i)·log₂|Σ| ≥ N·log₂10 − O(1), since `A+0=` must copy A across the `+`/`=` cut.
  - Transport (L = O(1), P ≈ N) and fixed-frame (P = O(1), L ≈ 2N) are two corners of the same curve. Neither
    beats the bound. 06 §1 gestures at this but omits the input-window term.
- **Defenders must:**
  - retract "pass count must grow with N" and "exponential otherwise";
  - state the uniform impossibility result and the non-uniform trade-off separately;
  - prove the trade-off bound, including Type 2 insertion, LookupFlag skipping and nested lookups.

## 6. The rationality theorem ignores recursion, which stock engines allow — MAJOR

- **Claim (04 §2.4):** "Any fixed lookup list computes a rational function" (stated "without recursion"). 06 §1
  adds "nested lookups cost no passes".
- **Evidence:**
  - HarfBuzz allows nested and self-recursive lookups to `HB_MAX_NESTING_LEVEL = 64` (it was 6 in 2019). I built
    `recurse.py`: one top-level lookup `TOP` whose nested lookup `R` calls itself at the next position.
    **A single top-level lookup application rewrote 64 consecutive glyphs** in hb-shape 14.2.1 (input `s`+200
    `a`s gives 64 `b`s). In uharfbuzz 0.57, lengths 10 and 50 converted 9 and 49 glyphs, and length 70 aborted
    shaping (MemoryError, i.e. nesting overflow).
  - So (a) "top-level passes" undercounts work: up to 64 recursive steps fit inside one "pass". (b) The theorem
    only holds for a **bounded nesting depth**, which it must state.
  - Maxfield's 2019 addition font is a *fixed* font that adds operands of unbounded length when nesting is
    unbounded. It is a direct counterexample to the theorem without that hypothesis.
  - CoreText's nesting limit is not measured anywhere in research/02. Maxfield reports that CoreText follows
    nested matches beyond the outer span. DirectWrite confines them to it.
- **Defenders must:**
  - state the theorem as "for nesting depth ≤ d, a lookup list computes a rational function", and prove it
    including nested Type 2;
  - measure CoreText's nesting bound;
  - show that a recursion-based design cannot trivially reach "1 top-level lookup" for N ≲ 30 in HarfBuzz.
    That looks plausible: each column's transport sweep is a recursive walk of ≤2N ≤ 64 steps. If it can, the
    pass count is not a meaningful cost measure.

## 7. The N×N multiplier is beaten by a 1965 construction — MAJOR

- **Claim (D19, 06 §4):** N×N multiplication in 3N+5 lookups "instead of ~N²", with Θ(N³) time, so it is capped
  at N≈20.
- **Evidence:**
  - Measured M2 scaling (uharfbuzz, `9…9*9…9=`): 0.09 / 0.31 / 2.14 / 14.4 / 45.5 ms at N = 3/5/10/20/30.
    Local exponents are 2.4, 2.8, 2.75, 2.83, so the N³ model holds.
  - The comparison baseline M0 (≈N² transport passes) is a strawman. A. J. Atrubin, "A One-Dimensional Real-Time
    Iterative Multiplier", *IEEE Trans. Electronic Computers* EC-14(3):394–399, 1965 (doi:10.1109/PGEC.1965.264145),
    multiplies on a 1-D array of identical finite-state cells in O(N) synchronous steps. See also Knuth,
    TAOCP vol. 2, §4.3.3.
  - One synchronous cellular-automaton step fits in one forward GSUB pass. Make each glyph carry (new, old)
    state: the backtrack reads the left neighbour's *old* component and the lookahead reads the right
    neighbour's unprocessed state. glyph-machine Life runs a 2-D CA at 3 passes per generation in all three
    browser engines.
  - So an iterative-array multiplier is plausibly O(N) passes with **constant** context and **N-independent**
    glyph count, in Θ(N²) total time. That beats M2 on every axis except pass-count constant factors (and D21
    risk, which has a mitigation).
- **Defenders must:** either implement or cost an iterative-array (systolic) multiplier and compare it, or argue
  why it cannot fit GSUB (for example, the decimal cell-state count exceeds the glyph budget). Until then, "cap ×
  at N≈20" is a property of the chosen algorithm, not of fonts.

## 8. The model formalises two engines, not OpenType — MAJOR

- **Claim (00, 06 §1, D14):** a GSUB pass *is* an L→R or R→L transducer whose backtrack (Type 6) or lookahead
  (Type 8) sees same-pass output.
- **Evidence:**
  - The OpenType GSUB spec (checked in the saved spec text) describes backtrack and lookahead sequences and the
    "skip all the glyphs that participated" rule. It does **not** state that a forward chain rule's backtrack is
    matched against already-substituted glyphs.
  - The only support is HarfBuzz's out-buffer design, CoreText's observed behaviour (02), Numderline's
    deployment, and the spec's Type 8 Arabic example, which implies it for Type 8 only.
  - DirectWrite is UNKNOWN in 02 §6, and Maxfield documents a semantic difference in how DirectWrite handles
    nested matches.

  The CONFIRM revert cascade, the TAG guard and the carry ripple all depend on this behaviour.
- **Defenders must:** say "HarfBuzz/CoreText GSUB semantics" everywhere "OpenType" or "font shaping" is
  claimed, and test DirectWrite (and ideally Allsorts, fontkit and harfrust) before generalising.

## 9. The tests leave large parts of the rule space unexercised — MAJOR

- **Claim (D19):** "100% pass" at N = 8, 20, 50 is evidence of correctness.
- **Evidence:** `coverage.py` parses the shipped `cases_addmul{N}.txt` with the testers' own oracle regex and
  counts which rule-level combinations were exercised.

  | N | valid additions | PAD entries for A hit (of 10N) | PAD entries for B hit | (\|A\|,\|B\|) length pairs hit | carry (start column, length) pairs hit |
  |---|---|---|---|---|---|
  | 8 | 868 | 79/80 | 80/80 | 64/64 | 36/36 |
  | 20 | 890 | 181/200 (90%) | 180/200 | 295/400 (74%) | 185/210 (88%) |
  | 50 | 890 | **311/500 (62%)** | 316/500 (63%) | **587/2,500 (23%)** | 890/1,275 (70%) |

  Each PAD entry `aF{x}_{p} → pad×(N−p) aV{x}` is a separate generated rule. At N=50, **38% of them never ran**.
  A typo in one (x, p) entry, or an off-by-one at a particular p (say near the 64-glyph backtrack boundary),
  would pass the whole suite. Random digits also make long carry chains rare: a column propagates a carry with
  probability 1/10.

  The same harness is fine for small N. I ran `exhaust.py` on the fixed-frame +/×1 font:
  - **N=2:** 13,200 / 13,200 correct.
  - **N=3:** 1,243,200 / 1,243,200 correct (every operand string of length 1..N for `A+B=` and `A*d=`) in
    12 s.
- **Defenders must:**
  - add *structured* suites that hit every generated rule at least once: every (digit, position) for both
    operands, every length pair (at N=50 that is 2,500 cases, which is cheap), and every carry chain
    (start, length);
  - run the exhaustive N ≤ 3 (or 4) suite in CI;
  - report rule coverage, not only case counts. The same applies to ÷1 (every (d, r, x) DIVIDE entry) and M2.

## 10. No verification argument, though the theory makes one possible — MAJOR

- **Claim (implicit):** correctness at every N, from random tests at a few N.
- **Evidence:** the fonts are generated from templates in N, but no argument connects "correct at N ∈ {8, 20, 50}"
  to "correct at N = 37" or N = 200. Testing at N=200 or 400 covered only the transport prototype. Yet the
  project's own theory (finite transducers) makes formal verification *decidable*. Two routes:
  - Extract each lookup as an FST, compose them, and check equivalence against a specification transducer for
    width-N addition. Equivalence of functional transducers is decidable; tools: OpenFst/Pynini, HFST.
  - Prove a per-pass invariant, for example "after COPY_A, slot q holds a_{N−q}", by enumerating the rule's
    abstract window (wildcards make it finite), then induct over the generator's parameter N.
- **Defenders must:** provide one of these, or at least a per-pass invariant table with an exhaustive local
  check, plus exhaustive small-N runs. A committee will not accept "100% of 600 random cases" as a proof for a
  thesis that claims a formal model.

## 11. Cross-engine agreement is weaker than it looks — MAJOR

- **Claim (D15, D19, D22):** works in hb-shape, uharfbuzz, Chrome, Firefox and CoreText.
- **Evidence:**
  - hb-shape, uharfbuzz, Chrome and Firefox are all **HarfBuzz**: one implementation in four wrappers.
    Agreement among them tests OTS and version skew, not semantics. CoreText is the only independent engine.
  - The **fixed-frame fonts (the proposed v1 engine) were tested in zero browsers.** I found no addmul, div or
    mulnn font in 03-browser-integration or the demo pages. Only the transport prototype was screenshotted, on
    22 rows in Chrome and Firefox (Safari not screenshotted).
  - The N=400 "browser check" (`large.html`) compares *widths* (canvas measureText), which cannot detect a
    wrong digit.
  - DirectWrite (Word, native Windows) is untested. Adobe's engine (InDesign), Allsorts (recursion limit 2),
    fontkit (pdfkit/React-PDF) and opentype.js were never considered.
- **Defenders must:**
  - run the fixed-frame fonts in Playwright Chromium, Firefox and WebKit, checking glyph identity (read back
    the glyph IDs, or rasterize and compare against reference images), not widths;
  - test DirectWrite on Windows;
  - report a support matrix that marks HarfBuzz-derived engines as one entry.

## 12. The oracle is not independent of the font — MINOR

- **Evidence:** `test_addmul.py` maps glyph names to display text using the `display_text` dictionary returned
  by the same `build_font()` that builds the glyphs. A glyph whose outline or composite points to the wrong digit,
  but whose display-map entry is right, would pass. The policy regex (what counts as an expression) was written
  by the same agent as the font.
- **Defenders must:** add a check that renders the actual outlines (for example, rasterize the shaped glyph run
  and compare against rendered reference strings), and have the oracle and policy written independently.

## 13. Value: what the user sees is not in the text, and it can be wrong — MAJOR

- **Evidence:**
  - The result exists only as glyphs in the `=` cluster:
    - Screen readers announce "129 plus 871 equals" with no answer. Content conveyed only visually raises
      WCAG 1.3.1 concerns.
    - Copy, paste, find-in-page and indexing all miss the answer.
    - The caret cannot enter the result.
  - research/07 §5.3 shows **Chrome displays a wrong sum** (`111111+1=111112` for an expression that should
    stay untouched) when `word-break: break-all` splits an expression. D21 shows the whole GSUB can be silently
    dropped depending on an engine's sanitizer budget. A calculator that sometimes shows a confident wrong
    answer is worse than none.
  - Security: displayed-≠-encoded text is already used offensively. Examples: Proofpoint's 2019 phishing kit
    with a substitution-cipher web font
    (https://www.proofpoint.com/us/threat-insight/post/phishing-template-uses-fake-fonts-decode-content-and-evade-detection),
    and Xiong et al., "Invisible Prompts, Visible Threats: Malicious Font Injection…", Findings of EMNLP 2025
    (arXiv:2505.16957). What this project adds is *data-dependent* deception: a font can compute what to show
    from the text. Combined with engine divergence (D21), it can show different numbers to different
    renderers, for example humans in Safari versus automated reviewers in headless Chrome.
- **Defenders must:**
  - include an ethics and threat-model section;
  - make wrong-answer failure modes impossible or detectable, not just documented;
  - either turn the security angle into the research question (see 14) or address it explicitly.

## 14. Value: "why not JavaScript?" — MAJOR

- **Evidence:**
  - Most contexts that forbid JS also forbid or ignore web fonts. Many email clients strip `@font-face`. PDF
    stores glyph IDs *after* shaping, so the answer is frozen at export and does not recompute. Office uses an
    untested engine.
  - The remaining niche is "any app that uses this font with HarfBuzz or CoreText": editors, terminals and
    note apps. That is real but narrow, and it is a product claim, not a research question.
- **Steelman for the defenders:** the defensible research question is not "can fonts add?" but "**what is the
  exact computational model and resource envelope of deployed shaping engines, and where do engines
  diverge?**". That has security value:
  - silent GSUB drop (D21);
  - Θ(N²) backtrack walks as a CPU cost;
  - an input cap of 64 alongside uncapped context;
  - engine-dependent rendering as a deception primitive.

  Arithmetic is the benchmark workload.
- **Defenders must:** reframe the thesis around that question, or name concrete users for whom a font-level
  calculator beats JS.

## 15. Trivial lookup tables make small N uninteresting — MINOR

- **Evidence:** `table1pass.py` builds a **one-pass** adder: one top-level Type 6 lookup with one rule per
  (A, B) string, each calling a nested Type 2 lookup that inserts the precomputed sum.
  - For operands of 1–2 digits it is **12,100 / 12,100 exhaustively correct** in HarfBuzz, in a 300 KB font.
  - For N=3 it needs about 1.2M rules, which is within Geist's shipped 4.5M. At N=4 it needs about 123M, which
    is infeasible.
  - glyph-machine's calculator is this kind of table.
- **Defenders must:** state every claim for N ≥ 4, and report the table as the baseline in the cost comparison.

## 16. "Any N" hits hard format ceilings — MINOR

- **Evidence:**
  - Fixed-frame glyph count is about 40N + 350 (06 §7.2: 2,350 glyphs at N=50), so the 65,535 glyph-ID limit
    caps it at **N ≈ 1,630**.
  - `backtrackGlyphCount` is uint16, so 2N+3 ≤ 65,535.
  - Context length is verified only to 1,000 glyphs in CoreText, which is N ≈ 500.
  - The transport prototype's glyph count does not depend on N (869).
- **Defenders must:** state the maximum N for each design and each engine. Do not write "any N".

## 17. Imprecise automaton claims — MINOR

- **Evidence:**
  - With LookupFlag skipping, a Type 6 lookahead reaches unboundedly far (the next non-ignored glyph). A pass is
    then a rational function with *regular lookahead*, not a sequential transducer as 00 says.
  - Per-glyph hidden state (GDEF class, ligature id and component, mark-filtering membership) must be part of
    the alphabet. It is finite, so this is fine, but it must be stated.
  - The 06 §1 "information bound" counts only the backtrack window. A match whose ≤64-glyph input spans the cut
    also carries information across it.
- **Defenders must:** state these exactly in research/05.

## 18. Performance methodology — MINOR

- **Evidence:**
  - 06 times include 10–15 ms process start (hb-shape wall time) on HarfBuzz 14.2.1.
  - 07 uses in-process uharfbuzz with HarfBuzz 15.
  - The "~0.9 ms for 50-digit add" in D19 and "945 µs" for the transport at N=50 in 07 are therefore not
    comparable. My same-harness numbers (objection 4) show the gap is only 1.2–1.5×.
  - There are no browser layout timings for the fixed-frame designs. glyph-machine reports per-browser layout
    times, which sets the bar.
- **Defenders must:** use one harness and one engine version per comparison, report medians with spread, and
  add browser layout timings.

## 19. Statements to weaken (exact rewording proposed)

| Where | Current | Should say |
|---|---|---|
| D14 | "first arbitrary-precision adder that works in unmodified browsers" | "a GSUB-only decimal adder for width-N operands (N fixed at build time, tested to 400) that runs in stock HarfBuzz and CoreText". "First" only after citing Maxfield 2019 (patched HB), glyph-machine (lookup-table calc; 32-bit binary adds in its Safari `morx` MD5) and Geist. Also check whether Maxfield's recursive font now runs in stock HarfBuzz for small N, since nesting is now 64 (objection 6). |
| D14 | "Formalising it … is a publishable contribution" | "We apply directional rewrite-rule theory (Johnson 1972; Kaplan & Kay 1994; Chandlee et al. 2014/15) to GSUB, and add engine-specific bounds and a trade-off bound" |
| D14 | "constant-pass fixed-frame construction" | "position-tag-driven padding that normalises variable-length operands to a fixed stride (stride technique after glyph-machine Life / Geist)" |
| D4/D19 | "constant number of lookups whatever N is" | "O(1) top-level lookups, with context Θ(N), glyphs Θ(N), GSUB bytes Θ(N²), shaping time Θ(N²)" |
| D19 | "N×N multiply: 3N+5 (instead of ~N²)" | "3N+5 vs a naive N² transport design; iterative-array designs (Atrubin 1965) not yet compared" |
| D19 | "100% pass" | "100% on random suites covering 62–63% of PAD rules at N=50; exhaustive at N ≤ 3" |
| D22 | "Why it is NOT v1: shaping time grows ~N²" | "both designs are Θ(N²); fixed-frame is 1.2–1.5× faster and avoids the many-pass sanitizer drop (D21), at Θ(N²) font bytes" |
| 00 | "That needs one pass per column" | delete; replaced by the trade-off bound (objection 5) |
| 04 §0.5, §2.4 | "pass count must grow with N (or … exponentially)"; "O(N) passes is the right design" | "no fixed font handles unbounded N; for fixed N, passes × context × log\|Σ\| = Ω(N)" |
| 04 §2.4 | "any fixed lookup list computes a rational function" | "… for bounded nesting depth (HarfBuzz: 64)" |
| 00/06 | "a forward Type 6 pass is a left-to-right finite-state transducer" | "… a rational function with regular lookahead (sequential only without skip flags)" |
| D15/D19 | "works in browsers" (as applied to fixed-frame) | "verified in HarfBuzz (CLI) and CoreText (API); not yet run in any browser" |
| 06 §0 | "addition is 7 top-level lookups for any N" | "… for N ≤ ~1,600 (glyph IDs) and ≤ the verified context length per engine" |

---

## What survives

- No source I found (web searches across GitHub, HN, TypeDrawers, Litherum, glyph-machine, Geist, TUGboat) does
  **decimal positional addition of variable-length, user-typed operands, with the result inserted after `=`,
  using only GSUB, in stock HarfBuzz and CoreText.** That narrow claim appears to stand. Maxfield needed a patched
  engine. Geist is unary. glyph-machine's calculator is a 0..99 lookup table, and its morx MD5 adds fixed
  32-bit words inside a hash, not user-typed decimal operands.
- The engineering findings stand on their own and are arguably the real contribution:
  - context is uncapped but the input sequence is capped at 64;
  - the HarfBuzz sanitizer budget silently drops the GSUB (D21);
  - OTS rejects a Type 2 sequence longer than the glyph count;
  - Chrome re-shapes broken lines into wrong results;
  - `morx` overrides GSUB.
- The fixed-frame +/×1 font is exhaustively correct at N=2 and N=3 (1,243,200 cases, my run).

Sources: [Kaplan & Kay 1994](https://aclanthology.org/J94-3001/),
[Chandlee et al. 2014](https://aclanthology.org/Q14-1038/), [Chandlee et al. 2015](https://aclanthology.org/W15-2310/),
[Skala, Ansuz](https://ansuz.sooke.bc.ca/entry/131),
[glyph-machine](https://github.com/agustingianni/glyph-machine) (README and `src/build_life.py`),
[Litherum Addition Font](https://litherum.blogspot.com/2019/03/addition-font.html),
[Atrubin 1965](https://scilit.com/publications/73883db5e25aa4a52134ba12beeacfde),
[Proofpoint 2019](https://www.proofpoint.com/us/threat-insight/post/phishing-template-uses-fake-fonts-decode-content-and-evade-detection),
[Xiong et al. 2025](https://arxiv.org/abs/2505.16957),
[Jane Street / Numderline](https://blog.janestreet.com/commas-in-big-numbers-everywhere/),
[HN thread on ligatures and Turing completeness](https://news.ycombinator.com/item?id=9918285).
