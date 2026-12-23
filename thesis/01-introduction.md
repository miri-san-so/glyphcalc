# Chapter 1. Introduction

Source convention: `[research/NN §x]` is a research file, `[Dn]` a DECISION-LOG entry, `[RTn-m]` a red-team
objection, `[PLAN §x]` the project plan, `[v1 §x]` and `[v2 §x]` the version documents in `docs/versions/`.
Placeholders of the form `[[v2: ...]]` mark numbers that are not final; `[[v2-syntax: being integrated]]`
marks syntax that is built on a branch but is not on `main` (80d0e45) and is therefore not claimed.

---

## 1.1 The idea

Type `129+871=` into a text box that uses the GlyphCalc font. The line shows

```
129+871=1000
```

The `1000` is not in the text. The text still reads `129+871=`. Copying the line gives `129+871=`; searching the
page for `1000` finds nothing; a screen reader reads the expression and never the answer [PLAN §1; RT1-5].
The answer is drawn by the font. There is no JavaScript, no server and no plug-in, only a font file.

How a font can do this: before a browser draws text it hands the characters to a **shaping engine** (HarfBuzz in
Chrome, Edge and Firefox; CoreText in Safari). The engine applies the font's `GSUB` rules, which have the form
"replace this glyph by that glyph when its neighbours look like this". Ordinary fonts use these rules for
ligatures such as f + i and for the joining forms of Arabic. A font may also contain rules that insert glyphs,
and rules whose conditions read glyphs that earlier rules have already rewritten. With those two facilities a
glyph's identity can serve as memory (for example "digit 7, column 3, carry 1"), and a fixed list of passes over
the line can add, subtract, multiply and divide [PLAN §2; research/05 §1, §4].

The font is a fixed cascade of passes. It has no loop. The current engine has 20 top-level lookups, 97 lookups
in all, 2,239 glyphs and 1,442 rules, and the Regular font is 20,776 bytes as WOFF2 [v2 §3.3, §5]. How such a
cascade can line up the columns of numbers whose lengths are not known when the font is built is the technical
core of Chapters 3 and 4.

Four things GlyphCalc is not:

- It is not a product for contexts where the number matters. The result is invisible to assistive technology,
  copy, search and PDF text, and it can mislead (Chapter 7) [RT1-5; RT1-7].
- It is not a claim that fonts should compute. The research question below asks what deployed engines allow.
- It is not an unbounded adder. Every font has a maximum width (Section 1.4).
- It is not faster than other ways to add numbers (Section 1.4).

## 1.2 The research question

The question this thesis asks is:

> What can the text-shaping engines that ship today (HarfBuzz and CoreText) compute when driven only by the
> `GSUB` table of a font, within which resource limits, and where do the engines disagree?

The question is deliberately about the engines and not about OpenType in the abstract. Three reasons.

1. **The specification is silent where it matters.** It does not say that the backtrack of a forward chained
   rule is matched against glyphs that this same pass has already substituted, yet every construction here
   depends on that. It sets no cap on backtrack or lookahead length, and it says nothing about what a client
   does when it runs out of work budget [RT3-8; research/01 §7; research/04 §3 row 5]. A model that claims to
   describe OpenType would claim too much. Chapter 3 therefore presents the model as the de-facto model of the
   engines, valid where the specification is silent [RT3-8].
2. **The limits are real and mostly silent.** Several budgets make an engine discard the whole `GSUB` table, skip
   later lookups or stop at an intermediate state, with no error, and the page renders normally. The
   limits and the disagreements are mapped in Chapter 6 [PLAN §9 item 4].
3. **The defensible version of the question has security value.** The red team's strongest objection to the
   project was "why not JavaScript?" [RT3-14]. The answer is not a product argument. It is that engine-dependent
   rendering is a deception primitive, that a font can silently stop working when it crosses an internal
   budget, and that the same engine reads one font differently in different hosts. The calculator is the
   instrument for measuring this, not the product [RT3 §14; PLAN §8].

## 1.3 Why arithmetic is a good benchmark

Arithmetic is chosen because it exercises the two things that are hard for a cascade of finite-state passes,
and because its answer can be checked exactly.

- **Carries are a right-to-left dependency.** In `129+871=` the carry out of the units column changes the tens
  column, which changes the hundreds column. A forward pass cannot know a carry before it has read the digits to
  the right. The reverse-chaining lookup (type 8) runs right to left and reads glyphs that it has already
  rewritten, so one pass can ripple a carry across any number of digits [D1; research/01 §2; PLAN §2].
- **Column alignment is a variable-distance dependency.** The units digits of two typed numbers are far apart,
  and the distance depends on how many digits each number has. A rule can only read a fixed number of glyphs
  back. The first design solved this by moving one digit per pass, which needs a number of passes that grows
  with N; the adopted designs give every answer slot a fixed distance to its digits [D2, D19, D28, D36;
  research/05 §4, Lemma 5]. This is the part where the thesis contributes (Section 1.5).
- **Insertion, hiding and a bounded window.** Answer glyphs must be inserted, which only forward lookups can do;
  some glyphs must be skipped by a pass, which is done through GDEF classes; and a rule may change at most 64
  glyphs at once, while its context may be far longer [research/01 §9.2; research/05 §1.2].
- **An exact oracle exists.** Every font can be compared with big-integer arithmetic on the same inputs. That
  makes the behaviour of the engine, not the taste of a reviewer, the thing under test. (The oracle is still
  written by people, and Chapter 8 records a case where its blind spot matched the font's, D42.)

Arithmetic is also a weak benchmark in one respect. For N up to about 3 a plain lookup table adds two numbers in
one pass, so any claim must be stated for larger widths [RT3-15]. The suites therefore include exhaustive runs at
small N as a baseline, and the measurements of interest are at larger widths [D31; D34].

## 1.4 Honest scope

The scope statements below follow PLAN §9 "Not claimed", RT3 and Chapter 2 Section 2.5. They are stated here so
that no later chapter has to be read with a larger claim in mind.

- **Width-N, not arbitrary precision.** Every font has a maximum number of digits. Corollary 2a of Chapter 3
  proves that no font adds for all N, and independently there are format ceilings (glyph IDs are 16-bit, offsets
  in type 8 and format-3 subtables cap the span near 32,700 glyphs) [RT3-1; RT3-16; research/05 §2, §9]. The
  phrase "arbitrary precision" was withdrawn [RT3-1].
- **Not Turing complete.** Under bounded nesting a fixed font computes a rational function (Theorem 2), and
  every shipping engine bounds nesting [RT3-6; research/05 §10]. With unbounded nesting the answer would be
  different (Maxfield's font adds operands of any length in a patched HarfBuzz), which is why the bounded-nesting
  hypothesis H1 is stated explicitly.
- **No speed claim.** Both families of designs cost Θ(N²) shaping time for full-width inputs. Constant passes are
  argued as robustness against engines' hard limits, not as speed [RT3-4]. The measured costs are in Chapter 5
  `[[v2: timings]]`; for orientation, `12+30=` shapes in 56 to 81 µs and a 20 × 20 digit product in 4.6 ms on
  HarfBuzz 15, depending on the run [v2 §5].
- **The transducer view and the constant-offset read are not new.** Skala (2010) said that GSUB is a finite-state
  transducer, rewrite-rule theory established the cascade (Johnson 1972; Kaplan and Kay 1994), and glyph-machine
  and Geist Mono Highlight read at constant offsets [RT3-2; RT3-3; Chapter 2 Section 2.4]. The multiplier matches
  the order of Atrubin's 1965 iterative array and does not improve it [RT3-7].
- **The model is of engines, not of OpenType** [RT3-8].
- **Not tested on DirectWrite.** No Windows machine has run these fonts. Word and native Windows applications
  are therefore unsupported until tested [research/02 §6; D15; v2 §11].
- **Safari is one version.** For v2 the evidence is CoreText through a Swift harness (2,402 of 2,402 oracle
  checks; 2,311 of 2,311 glyph streams identical to HarfBuzz), WebKit (51 of 51 plus 3 known rows) and
  real Safari 17.6 (macOS 14.6.1) 51/51 + 3 known, the same rows as WebKit (2026-12-23, `run_browsers.py --no-demo` on main `c3d29e9`) [v2 §10; PLAN §6; report: browsers.json]. Other Safari and macOS versions are untested.
- **A wrong answer is possible in one way that cannot be removed.** If a host splits the shaping run inside the
  first number, the font sees a valid-looking suffix and shows a plausible wrong sum. No font can see across a
  style change. The project ships a second font (Strict) that turns such splits into "no result", and states the
  host rules [RT1-1; Chapter 6 Section 6.4].

## 1.5 Contributions

The contributions are stated in the narrowed form produced by the red team [PLAN §9; RT3 §19]. Each has a pointer
to where it is argued and to the strength of the evidence. Chapter 8 repeats them with their final status.

**C1. Theorems in an engine-accurate model** (Chapter 3).
The informal "a font is a transducer" view is old (Skala 2010; Johnson 1972; Kaplan and Kay 1994). New here:

- the **passes-versus-reach lower bound** (Theorem 4, PROVEN) and its tightness: the conveyor construction
  achieves L = Θ(N/C) passes for a context cap C, VERIFIED-EMPIRICALLY at W = 20 and W = 60;
- the **raster-scan lemma** (PROVEN): one forward pass evaluates a two-dimensional local recurrence, because a
  pass's backtrack reads its own earlier output;
- the precise statement that a fixed font, under bounded nesting, computes a rational function (Theorem 2,
  PROVEN), with the corollaries that no font adds for all N and that a font is not Turing complete.

Status caveat. Theorem 1 is PROVEN (sketch), and the written proof of Theorem 4 is compressed; the full write-up
needs three flagged steps (Chapter 3, thesis notes) [research/05 §2, §3].

**C2. Constant-pass arithmetic for variable-length typed numbers** (Chapters 3, 4 and 5).
Constant-offset reads exist in prior art. New is the derivation of the alignment for *typed operands whose
lengths are unknown at build time*, by position tags with padding, or by fixed rods with a view that
temporarily hides the other operand (Lemma 5, PROVEN). What was built:

- a theory-track 4-pass adder, correct on every test to 32,000 digits (VERIFIED-EMPIRICALLY; the large widths use
  very few cases) [research/05 §4.1; D32]. It is not the adder that ships, because Safari's growth cap limits
  addition to about 169 digits [D29];
- the shipped adder and subtractor for up to 169 digits, 2 fetch lookups among 19 `rlig` lookups [D36; v2 §3];
- an N × N multiplier for up to 20 × 20 digits, built from five reverse-chaining lookups on a worksheet grid
  (D43). An earlier prototype of the grid reached 7 passes and aborted from about 24 digits on HarfBuzz 12.0 to
  15.1, always without showing a wrong digit [D30; D32; research/05 §6.3];
- division by one digit, and, as insurance for engines that might cap context, a multi-board variant built and
  verified (D33; research/08 §6A).

Evidence for the shipped fonts is in Chapter 5 `[[v2: case counts, coverage, engine matrix, timings]]`. The
claim is about the *number of passes*, which is constant in the width; the cost in glyphs, bytes and time is
reported in the same chapters and is not constant [RT3-4].

**C3. A width-N calculator font that works in unmodified browsers.**
The only earlier adder font known to the project, Maxfield's (2019), needed a patched HarfBuzz. The shipped fonts
compute in Chrome and Firefox as they ship, and in CoreText; the Safari caveat is in Section 1.4. The wording
"first" is limited by a literature and code search, which found no source doing decimal positional addition of
variable-length typed operands, with the result inserted after `=`, using only `GSUB`, in stock HarfBuzz and
CoreText [RT3 "What survives"]. That is a search result and not a proof of absence [research/04 §2.1].

**C4. A map of the real engine limits and of where the engines disagree** (Chapter 6).
This is the contribution the red team considered the most robust [RT3 "What survives"]. It covers the sanitizer
budgets that silently discard the whole `GSUB`, the shaping budgets by HarfBuzz version and the three
abort-safety classes, CoreText's 128-fold growth cap, run-splitting in each browser, and the silence of the
specification on backtrack semantics. Chapter 6 gives 26 rows, each with the engine, the failure mode, whether it
is silent, the defence and the source. Chapter 7 treats the consequences for accessibility and deception.

**Methodological contribution (not in PLAN §9).** The verification method is itself a result worth reporting
(Chapter 5): every font is classified as abort-exact or fail-closed and never unsafe, with forced aborts and a
negative control that must still report the old font as unsafe (790 wrong of 15,626 aborted shapings in the latest run) [D33; D37;
v2 §10].

## 1.6 What the artifact does today

On `main` at 80d0e45, three fonts are built: Regular (loose syntax), Strict (a start marker is required) and a
colour LCD variant. The capability, from [v2 §2, §10]:

| Operation | Example | Limit | Where the limit comes from |
|---|---|---|---|
| Add, subtract | `129+871=` gives `1000`; `3-5=` gives `-2` | A and B up to 169 digits | CoreText growth: `1+1=` becomes 174 glyphs, 43.5 times its length, against a cap of 128 [D29; D36] |
| Multiply | `12*34=` gives `408` | A and B 1 to 20 digits each | grid size chosen to share the cap with division [D43] |
| Divide | `17/5=` gives `3r2` | A up to 20 digits, B one digit | v1 design, unchanged |
| Several sums on a line | `12+30= 7-9=` | separated by spaces | guard refinement [D35] |
| Invalid or too long | `2+2= 5`, 170-digit operand | no result, text left as typed | fail-closed by design [D33] |

Decimals, a negative first number and chains such as `1+2+3=` are `[[v2-syntax: being integrated]]`. Precedence,
brackets and division by a multi-digit divisor are not built (Chapter 8, Section 8.5).

Verification on the same build, from `glyphcalc/tests/reports/` as quoted in [v2 §10]: 267,574 of 267,574
HarfBuzz 15 cases correct and abort-free in Regular (including every 3-digit by 2-digit product); CoreText
2,402 of 2,402; six HarfBuzz versions from 2.6.4 to 15.2.0 all pass; forced-abort sweeps show 0 wrong
results. Chapter 5 gives the definitions and the limits of these numbers. `[[RT4: final red team results]]`

## 1.7 Reading guide

| Chapter | Contents | Read it if |
|---|---|---|
| 2 Background and prior art | the shaping pipeline, the lookup types used, GDEF views, each prior work with what is new and what is not | you know fonts but not transducers, or the reverse |
| 3 Model and theorems | the de-facto model, hypotheses H1 to H7, Theorems 1 to 4, Lemma 5, raster-scan lemma, conjectures, with status labels | you want the claims that are proven |
| 4 Constructions | position tags and rods, the adder, signs, multiplication grid, division by one digit, abort classes | you want to know how the font works |
| 5 Implementation and verification | build toolchain, the two shipped fonts, test strategy, engine matrix, canaries, results | you want to know how much to trust the font |
| 6 Engine limits | the 26-row table of limits and disagreements, sanitizer, budgets, CoreText, run splitting | you ship fonts or maintain a shaping engine |
| 7 Ethics and dual use | accessibility, deception, the proposal that validators flag fonts that insert digits | you evaluate risk |
| 8 Conclusion and open problems | what was shown and not shown, limits, open problems, lessons | you want the summary or a research topic |

Two routes through the thesis: a reader interested in the theory reads 2, 3, then the first half of 4 and Section
8.4; a reader interested in the engineering reads 6, 5, then 7 and 8.6.

Conventions. The six status labels PROVEN, PROVEN (sketch), VERIFIED-EMPIRICALLY, CONSTRUCTED, CONJECTURED and
ARGUED are defined at the head of Chapter 3 and are used unchanged in every chapter. ARGUED marks a claim that
depends on documented or measured engine behaviour rather than on the abstract model, supported by argument
and tests but not by a proof. A statement marked INFERRED was
not measured. When two sources disagree, the later and source-checked one is followed and the disagreement is
listed in the author notes of the chapter.
