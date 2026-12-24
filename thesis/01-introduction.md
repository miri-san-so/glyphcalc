# Chapter 1. Introduction

This chapter states the idea and the research question: what can a deployed text-shaping engine compute? The
benchmark is a font that does arithmetic while the text is shaped. The chapter explains why arithmetic is a useful
benchmark, sets the scope of the claims and lists the contributions with their evidence. Section 1.6 says what the
released v3.2 font does, and Section 1.7 is a reading guide.

Source convention: `[research/NN §x]` is a research file, `[Dn]` a DECISION-LOG entry, `[RTn-m]` a red-team
objection, `[PLAN §x]` the project plan, `[v1 §x]` and `[v2 §x]` the version documents in `docs/versions/`.
Placeholders of the form `[[v2: ...]]` mark results that do not exist yet. Numbers are those of the v3.2
release (tag `v3.2`, `main` 9158fcb, Version 3.200; D54 to D63) unless marked v2.0, v3.0, v3.1, D43, 80d0e45 or RC.
Sections 1.1 to 1.4 and 1.7 were written at v2.0 and still quote its figures where they say so; Section 1.6 gives the v3.2
state. `[v3 §x]` is `docs/versions/v3.md`.

---

## Summary

GlyphCalc is an OpenType font that does arithmetic while the text is shaped. Typed as `129+871=`, it draws `1000` after the
`=`. The answer is drawn and is not in the text. The thesis asks what the shaping engines that ship today (HarfBuzz and
CoreText) can compute from a font's `GSUB` table alone, within which resource limits, and where they disagree.

The released font, v3.2, adds and subtracts chains of up to four numbers of up to 160 integer and 8 fraction digits, multiplies
numbers of up to 20 digits, and divides by a divisor of up to three digits. A quotient is an exact decimal with the repeating
digits barred (`1000/37=27.0̅2̅7̅`), or its first 8 digits cut and a `…`. A recognised `=` that got no result draws `=?`. The
Regular font has 4,126 glyphs, 164 lookups and 1,990 subtables, and is 59,832 bytes as WOFF2 [docs/releases/v3.2.md; D63].

The thesis claims five kinds of result. First, theorems in a model of the deployed engines, including a lower bound on passes
against reach (Chapter 3). Second, constructions that give a variable-length typed number a constant distance to its answer
slot (Chapter 4). Third, a formal proof that `+` and `−` are correct for every bare line with operands of up to 8 digits,
relative to a model of HarfBuzz 15.0 that was validated against the engine (Chapter 3 §3.11; D59). Fourth, a map of the engine
limits, of which the sanitizer's subtable count was the binding resource for division: the project's budget of 2,048
subtables (8 walks under the hard cap of 16,384), together with a 64-times growth target (Chapter 6; Chapter 3 §3.12).
Fifth, a verification method: red-team reports RT1 to RT9, forced-abort sweeps with a negative control, and builds that
reproduce byte for byte. The measured evidence for v3.2 is in Section 1.6 and Chapter 5. It includes every A / B with A and B in 0 to 999,
plain and with `ss02` (2,000,000 of 2,000,000 shapings), 134,200 of 134,200 exhaustive 1- to 3-digit divisions, and a full test suite with real
Safari that is ALL GREEN in 22 steps [docs/releases/v3.2.md].

What it does not claim: arbitrary precision, Turing completeness, speed, or any result on Windows DirectWrite, which was not
run. The answer is invisible to assistive technology, copy and search (Chapter 7).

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

The font is a fixed cascade of passes. It has no loop. The release candidate has 26 top-level lookups, 135 lookups
in all, 3,109 glyphs and 1,766 rules, and the Regular font is 35,416 bytes as WOFF2 [D54; v2 §5; build stats]. How such a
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
  argued as robustness against engines' hard limits, not as speed [RT3-4]. The measured costs are in Chapter 5;
  for orientation, on HarfBuzz 15, `1+1=` shapes in 208 µs and `12+30=` in 238 µs, about 7 times slower than v1,
  a sum of two 160-digit numbers takes about 9 ms, and a 20 × 20 digit product about 4.6 ms (median 4,609 µs in
  the latest report), depending on the run [D53; v2 §5; report: harfbuzz-Regular.json].
- **The transducer view and the constant-offset read are not new.** Skala (2010) said that GSUB is a finite-state
  transducer, rewrite-rule theory established the cascade (Johnson 1972; Kaplan and Kay 1994), and glyph-machine
  and Geist Mono Highlight read at constant offsets [RT3-2; RT3-3; Chapter 2 Section 2.4]. The multiplier matches
  the order of Atrubin's 1965 iterative array and does not improve it [RT3-7].
- **The model is of engines, not of OpenType** [RT3-8].
- **Not tested on DirectWrite.** No Windows machine has run these fonts. Word and native Windows applications
  are therefore unsupported until tested [research/02 §6; D15; v2 §11].
- **Safari is one version.** The v3.2 release evidence is CoreText through a Swift harness (3,580 of 3,580 oracle
  checks per font, glyph streams identical to HarfBuzz), WebKit through `WKWebView` (103 of 103) and real Safari on the
  release build (103 of 103; its user-agent string records Safari 17.6) [D63; report: coretext-*.json, browsers.json].
  No report records the macOS version. Other Safari and macOS versions are untested.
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
- the shipped adder and subtractor: at D43 two operands of up to 169 digits with 2 fetch lookups (D36); in the
  release candidate chains of 2 to 4 operands with up to 160 integer and 8 fraction digits and a signed first
  operand, with 4 fetch lookups and a normalising pass among 23 `rlig` lookups (D52, D53; Chapter 4 §4.11);
- an N × N multiplier for up to 20 × 20 digits, built from five reverse-chaining lookups on a worksheet grid
  (D43). An earlier prototype of the grid reached 7 passes and aborted from about 24 digits on HarfBuzz 12.0 to
  15.1, always without showing a wrong digit [D30; D32; research/05 §6.3];
- division by one digit, and, as insurance for engines that might cap context, a multi-board variant built and
  verified (D33; research/08 §6A).

Evidence for the release candidate is in Chapter 5: 290,447 of 290,447 HarfBuzz 15 cases in Regular and 290,476
of 290,476 in Strict, 0 aborts; reachable rule coverage 13,611 of 13,611, with 3,085 mappings proven
unreachable; the six-version HarfBuzz matrix 12 of 12; timings as above [D54]. The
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
specification on backtrack semantics. Chapter 6 gives 35 rows (rows 27 to 35 added since v2.0), each with the engine, the failure mode, whether it
is silent, the defence and the source. Chapter 7 treats the consequences for accessibility and deception.

**C5. A formal proof of `+` and `−`** (Chapter 3 §3.11, Chapter 5).
For every bare line `A op B =` with op `+`, `-` or U+2212 and 1 to 8 digits in each operand, the shipped Regular font shows
exactly `str(int(A) op int(B))`. The proof is relative to a model of HarfBuzz 15.0 that agreed with the engine on 19.7 million
final buffers, only for shapings that complete, and as read through the build's display map (what each glyph
draws, checked against the outlines). It covers the v2.0, v2.1 and v3.2 shipped fonts (v3.0 and v3.1 at n = 3 and
n = 8); the W = 8 test build covers 7.0 × 10¹⁷ inputs in under two CPU-minutes [D59; research/v3-proof.md; docs/releases/v3.2.md].
Multiplication and division are not proven.

**C6. Multi-digit division with exact decimals in `GSUB`** (Chapter 4 §4.14).
A non-restoring long division on a grid of reverse-chaining lookups, with a divisor of up to three digits and a dividend of up to
20, showing the exact decimal with a bar over the repetend, or 8 cut digits and `…`. Exhaustive tests at K = 3: 150,110 lines per
style, and every A / B with A and B in 0 to 999, plain and with `ss02` (2,000,000 shapings), all correct. Red team RT8 checked about 530,000 divisions against Fraction
with 0 WRONG [D58; D62; D63; research/RT8-k3.md].

**C7. The sanitizer subtable budget as the binding resource** (Chapter 3 §3.12, Chapter 4 §4.15, Chapter 6).
The division grid fits growth for K = 3 only with trims, and fits the 8-walk margin of 2,048 subtables only with compaction
(1,990 subtables); K = 4 misses both design targets (Proposition 8). Both are design targets: CoreText's cap is 128 times
and the sanitizer drops the GSUB only at 16,384 subtables. The result that compaction saves subtables but not bytes is
measured [research/v3-compact.md; D62].

**C8. Subtable order as a performance lever** (Chapter 4 §4.16).
Ordering the subtables of mutually exclusive rules by measured frequency made division 30 to 50% faster on short dividends
(`1000/37=`: 845 to 495 µs) and about 28% faster on a 20-digit dividend, with output identical to v3.1. A static check shows that all
12,061 reordered pairs cannot match the same glyphs [D63; research/RT9-order.md].

**C9. The shipped-font hazards of glyph names** (Chapter 6, Chapter 7 §7.2.4).
Repeated post names break PostScript output (91 of 142 runs wrong; the PostScript was measured, the drawing simulated) and Apple FontValidator; no names break PDF text from Safari
and Firefox (178 mismatches). Unique short names `uXXXX.<n>` work and keep about 1.4 to 2.1 KB of a 4 KB saving [D62;
research/RT8-names.md].

**Methodological contribution (not in PLAN §9).** The verification method is itself a result worth reporting
(Chapter 5): every font is classified as abort-exact or fail-closed and never unsafe, with forced aborts and a
negative control that must still report the old font as unsafe (1,096 wrong of 26,444 aborted shapings in the v3.2 run)
[D33; D37; D53; v2 §10; report: abort-safety-v1-control.json]. Since D51 the sweep also runs on six real HarfBuzz versions,
with a second control (the pre-D50 font shows 6,198 wrong on 15.2.0 in the v3.2 run) [report: abort-engines-control.json].

## 1.6 What the artifact does today

On `main` at 26f049f (the v2.0 release candidate), three fonts are built: Regular (loose syntax), Strict (a start
marker is required) and a colour LCD variant. The capability, from [v2 §2, §10; D52]:

| Operation | Example | Limit | Where the limit comes from |
|---|---|---|---|
| Add, subtract | `129+871=` gives `1000`; `3-5=` gives `-2`; `1.5+2.25=` gives `3.75`; `-3+5=` gives `2`; `12-4+7=` gives `15` | 2 to 4 operands, each up to 160 integer and 8 fraction digits; a sign on the first operand only; two ASCII `-` operators give no result (`2024-12-23=`), `10−2−3=` with U+2212 computes | CoreText growth: `1+1=` becomes 193 glyphs, 48.25 times its length, against a design target of 64 and a cap of 128 [D29; D36; D52; D53] |
| Multiply | `12*34=` gives `408` | A and B 1 to 20 digits each | grid size chosen to share the cap with division [D43] |
| Divide | `17/5=` gives `3.4`; `22/7=` gives `3.1̅4̅2̅8̅5̅7̅` (repetend barred); the stylistic set `ss02` gives `3r2` | A up to 20 digits, B one digit | v2.1: exact decimal by default [D55]; v1 and v2.0 gave `3r2` |
| Several sums on a line | `12+30= 7-9=` | separated by spaces | guard refinement [D35] |
| Invalid or too long | `2+2= 5`, 161-digit integer part, `1+2+3+4+5=` | no result, text left as typed | fail-closed by design [D33] |
| Engine stops partway (HarfBuzz 15.2 and newer) | | pending blocks (▮), never a wrong number | D51 |

Decimals, a signed first number and chains work for + and − only; × and ÷ take two unsigned integers. Precedence,
brackets, decimal quotients (planned for v2.1) and division by a multi-digit divisor are not built (Chapter 8,
Section 8.5).

Verification on the same build, from `glyphcalc/tests/reports/` (the orchestrator's full run on merged main `5d98de4`, D54,
ALL GREEN in 2,415 s): 290,447
of 290,447 HarfBuzz 15 cases correct and abort-free in Regular (including every 3-digit by 2-digit product and
10,431 small chains; Strict 290,476 of 290,476) [D54]; CoreText 3,163 of 3,163; six HarfBuzz versions from
2.6.4 to 15.2.0 all pass; forced-abort sweeps in uharfbuzz and in the six real versions show 0 wrong results.
Chapter 5 gives the definitions and the limits of these numbers. Two red-team rounds attacked the finished
v2.0 fonts; RT6 to RT9 followed on v3 (Chapter 8, Section 8.7). The first (D48) led to the fixes D49 to D51, all in these numbers. The second
(RT5) found no arithmetic error but seven misread policy gaps and six engine and application findings, some
of which show a wrong-looking number in Regular; their misread fixes (D54: signed chains need an in-run space, 285 inert
covered glyphs and 11 look-alike points, the written-answer guard, prose equality, a pending block crossed by a white X)
are in these numbers.

**v3.0 (released 2026-12-24, tag `v3.0`).** On top of v2.1: tiered rods make + and − 3.6
times cheaper in growth (13.25 times instead of 48.25) and pass all 172 packed test lines on HarfBuzz 2.6.4 (v2.1: 170) [D56]; the mark `=?` shows
that an expression was recognised and got no result; ÷ takes a divisor of one or two digits, with the exact decimal (the
repetend barred) or 8 cut digits and `…` (`1000/37=27.0̅2̅7̅`, `1/97=0.01030927…`); a keycap or VS16 inside an operand makes
the text inert; the + / − engine is proven for operands up to 8 digits relative to a HarfBuzz 15.0 model. The font has
4,005 glyphs and 163 lookups (Regular WOFF2 58,592 B).¹ All-green `run_all.sh --parallel` on `8f0acb4`: HarfBuzz
471,949 of 471,949 Regular cases, CoreText 3,580 of 3,580, 378,122 forced-abort shapings on six real versions with 0
wrong, 20,237 of 20,237 reachable mappings. The release candidate's full run with real Safari was ALL GREEN [D61];
DirectWrite was not run. Chapter 4 §4.14 describes the
mechanisms and Chapter 5 §5.3.1 gives the figures. The tables above describe v2.1.

¹ *Note on sources.* D58 gives 4,004 glyphs, GSUB 303,166 B and WOFF2 58,100 B for v3.0. Those figures were measured on
an earlier build of the grid branch. This thesis uses the compiled release font's figures from `docs/releases/v3.0.md` and
`glyphcalc/build/*.stats.json` at the `v3.0` tag: 4,005 glyphs, GSUB 303,168 B, WOFF2 58,592 B (D61: the release WOFF2 is also larger
than the release candidate's 58,228 B because of the `name` strings).

**v3.1 and v3.2 (released 2026-12-24; D62, D63).** The state of the font that this thesis describes, from
`docs/releases/v3.2.md`:

| Operation | Example | Limit |
|---|---|---|
| Add, subtract | `129+871=` gives `1000`; chains of 2 to 4 operands, a signed first operand | each operand up to 160 integer and 8 fraction digits; tiered rods (v3.0) |
| Multiply | `12*34=` gives `408` | A and B 1 to 20 digits |
| Divide | `1000/37=` gives `27.0̅2̅7̅`; `1000/123=` gives `8.1̅3̅0̅0̅8̅`; `ss02` gives `8r16` | A up to 20 digits, B up to 3 digits (K = 3). A decimal that neither ends nor repeats in 8 digits is cut, not rounded, and marked `…` |
| No result | `=?` | a divisor of 4 or more digits shows nothing, and over 3 digits a bare `=` |

Sizes (Regular): 4,126 glyphs, 164 lookups (54 top-level), 1,990 subtables (Strict 1,991), GSUB 317,464 B, TTF 491,696 B, WOFF2
59,832 B. Timing (uharfbuzz, medians): `129+871=` 68 µs, `1000/37=` 495 µs, `1/97=` 484 µs, `1000/123=` 475 µs. Worst CoreText
growth 63.2 times (target 64, cap 128). Verification: `test_div_v2` 150,110 of 150,110 in Regular and Strict; forced aborts, 93,110
cuts and 0 WRONG / MISLEADING / FALSE_MARK in grid-b's sample; the proof re-run on the shipped Regular (n = 8, 192 shapes, 97 s); the
full suite `run_all.sh --parallel` with real Safari ALL GREEN, 0 SKIPPED, 22 steps, 4,099 s. Not run: Windows DirectWrite. The
tables above in this section describe v2.1 or v3.0 where they say so.

## 1.7 Reading guide

| Chapter | Contents | Read it if |
|---|---|---|
| 2 Background and prior art | the shaping pipeline, the lookup types used, GDEF views, each prior work with what is new and what is not | you know fonts but not transducers, or the reverse |
| 3 Model and theorems | the de-facto model, hypotheses H1 to H7, Theorems 1 to 4, Lemma 5, raster-scan lemma, conjectures, with status labels; the proof of + and − (3.11) and the division capacity bound (3.12) | you want the claims that are proven |
| 4 Constructions | position tags and rods, the adder, signs, multiplication grid, division by one digit, abort classes, decimals and chains; tiered rods, `=?`, the division grid, compaction and subtable order (4.12 to 4.16) | you want to know how the font works |
| 5 Implementation and verification | build toolchain, the three shipped fonts, test strategy, engine matrix, canaries, red-team history, results at v3.2, the formal proof | you want to know how much to trust the font |
| 6 Engine limits | the 35-row table of limits and disagreements, sanitizer, budgets, CoreText, run splitting, and the limits learned in v3 (6.11) | you ship fonts or maintain a shaping engine |
| 7 Ethics and dual use | accessibility, deception, the print-path hazard of glyph names, `=?` as a design for honesty, the proposal that validators flag fonts that insert digits | you evaluate risk |
| 8 Conclusion and open problems | what was shown and not shown, limits, open problems, lessons | you want the summary or a research topic |

Two routes through the thesis: a reader interested in the theory reads 2, 3, then the first half of 4 and Section
8.4; a reader interested in the engineering reads 6, 5, then 7 and 8.6.

Conventions. The six status labels PROVEN, PROVEN (sketch), VERIFIED-EMPIRICALLY, CONSTRUCTED, CONJECTURED and
ARGUED are defined at the head of Chapter 3 and are used unchanged in every chapter. ARGUED marks a claim that
depends on documented or measured engine behaviour rather than on the abstract model, supported by argument
and tests but not by a proof. A statement marked INFERRED was
not measured. When two sources disagree, the later and source-checked one is followed and the disagreement is
listed in the author notes of the chapter.
