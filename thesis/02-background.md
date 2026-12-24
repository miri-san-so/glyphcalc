# Chapter 2. Background and prior art

This chapter gives the background that the later chapters assume. It describes the shaping pipeline, the GSUB
lookup types the font uses, and how lookup flags and GDEF classes act as "views" of the buffer. It then places the work
against prior art and says what is not claimed. Section 2.6 adds what the v3 work needed: subtable formats, the HarfBuzz
sanitizer, the op and length budgets, and glyph names.

Source convention: `[research/NN §x]` is a research file, `[Dn]` a DECISION-LOG entry, `[RTn-m]` a red-team
objection. Where a statement is general background that the research files do not state, it is marked
`[background]` and listed in the author notes at the end.

---

## 2.1 The shaping pipeline

A shaping engine turns a string of characters into a list of positioned glyphs. For this thesis the relevant
steps are these.

1. **Segmentation into runs.** The host splits text into runs that share script, direction, font and style.
   Each run is shaped alone. A rule in the font cannot see across a run boundary [RT1-1; research/03 §2.2].
   Which edits create a boundary depends on the browser (Chapter 6).
2. **Character to glyph.** Characters become glyphs through the font's `cmap`. A character that the font does
   not contain makes the host fall back to another font, which also ends the run [research/03 §1 row 11]. [background for the cmap step]
3. **GSUB.** The engine applies the font's glyph substitution lookups to the glyph buffer. Lookups are
   grouped into stages. Within one stage the lookups of all enabled features are merged, sorted by their
   index in the font's LookupList, and applied one after another. Listing a lookup twice runs it once.
   Distinct indices that point to identical lookup bodies each run [research/01 §6]. CoreText does the same:
   `ccmp`, `locl`, `rlig`, `rclt`, `liga`, `clig`, `kern` and `calt` are merged and run by lookup index,
   while `rvrn` runs in an earlier stage [research/02 §4, TStages row].
4. **GPOS and drawing.** Positioning follows. GlyphCalc uses GSUB only; it has no `morx` and no GPOS-based
   logic [D16].

**Features.** A feature is a named list of lookups. The thesis registers every lookup under one feature,
`rlig` (required ligatures). Chrome and Firefox switch `calt` off in several CSS situations, for example
non-zero `letter-spacing` or `font-variant-ligatures: none`. `rlig` stays on in all of those cases
[research/03 §0 item 2; D7, D25].

**The engines studied.**

| Engine | Used by | Source |
|---|---|---|
| HarfBuzz | Chrome, Edge, Firefox, Android, GNOME, KDE, LibreOffice, Figma and others | research/02 §6 (the project's own user list, not checked app by app) |
| CoreText | Safari, TextEdit, Pages, Keynote | research/02 §6 |
| DirectWrite | native Windows applications, Office | research/02 §6 (INFERRED; **not tested**: no Windows machine) |

Agreement among hb-shape, uharfbuzz, Chrome and Firefox tests HarfBuzz versions and browser wrappers, not
independent implementations. CoreText is the only independent engine tested [RT3-11].

---

## 2.2 The GSUB lookup types used

Every lookup is one pass over the buffer. The types, with the role each plays in the shipped fonts (D43
build: 20 top-level lookups, 97 lookups in total; the lookup names are those of Chapter 4 §4.3):

| Type | Name | Semantics (engine-accurate) | Role in the shipped fonts | Source |
|---|---|---|---|---|
| 1 | Single substitution | one glyph becomes one glyph | 77 lookups: the state changes nested inside type 6 rules, and BEADS (the `ss01` display, D39) | research/05 §1.2, §4.1; v2 §5 |
| 2 | Multiple substitution | one glyph becomes a sequence; this is the only way to insert glyphs | 2 lookups: PAD inserts the rods, cells and slots after `=` and pads A; REMAINDER's nested lookup appends `r` and the remainder digit | research/01 §5; research/05 §4.1; v2 §3.3 |
| 3 | Alternate substitution | one glyph becomes one of several alternates; with the default behaviour it does not change the buffer unless the application selects an alternate | 1 lookup: CLOSURE, a run-time no-op (`zero` to alternate 0, itself) whose alternate list names every glyph, so that `hb-subset`'s bounded closure keeps the deep pipeline glyphs (D34). The theory-track constructions of research/05 do not use type 3 | research/04 §3 row 4; research/05 §1.2; Chapter 4 §4.8.4 |
| 4 | Ligature | several glyphs become one | not used | research/05 §1.2 |
| 5 | Contextual | rule with input and nested lookups | not used in the shipped fonts (feaLib emits it when a rule has no backtrack or lookahead) | research/01 §4 |
| 6 | Chained contextual | rule with backtrack, input, lookahead and nested lookups | 7 forward passes: GLUE, CONFIRM, COPY_A, LOCAL, REMAINDER, ZEROS, SEAL | research/05 §4.1; v2 §3.3 |
| 7 | Extension | 32-bit offset wrapper; no semantics of its own | wraps every lookup so that 16-bit offsets do not overflow | D8; research/04 §3 row 4 |
| 8 | Reverse chaining single | applied right to left; single substitution only; cannot be nested | 10 passes: TAG, the operand fetches FETCH_B and FETCH_A, the five multiplication-grid passes (MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_CARRY, MUL_READ), the carry and borrow ripple RIPPLE, and REVEAL | research/01 §2; research/05 §4.1; D43 |

The table is the D43 build. In the v2.0 release candidate (D49 to D53) the counts are: Type 1, 79 lookups
(adding the display lookups CAPS_LOWER and CAPS_UPPER, D49); Type 2, 34 (PAD, REMAINDER's body and the 32
nested padding lookups of PAD_OPERANDS); Type 6, 8 forward passes (PAD_OPERANDS added); Type 8, 13 passes
(FETCH_B and FETCH_A replaced by FETCH_1 to FETCH_4 and NORMALIZE); 135 lookups, 26 top-level [D53; build
stats; Chapter 4 §4.3].

Earlier drafts and research/05 name the theory-track passes differently (`BVAL`, `INS`, `FETCHB`, `ADD`).
They are the predecessors of TAG, PAD, FETCH_B and FETCH_A/RIPPLE, but the shipped pipeline is the one in
the table.

Two engine facts matter for everything that follows.

- **Type 6 (forward).** The backtrack is matched against the output buffer, so it sees what this pass has
  already written. The lookahead is matched against input not yet processed [research/01 §3, VERIFIED in
  HarfBuzz and in CoreText, research/02 §0.1].
- **Type 8 (backward).** The lookahead sees glyphs already rewritten by this pass, and the backtrack sees
  the original glyphs [research/01 §2, VERIFIED in both engines].

So a forward pass is a left-to-right transducer and a type 8 pass is a right-to-left transducer. A carry
that must move from the ones column to the left is one type 8 pass of any length. A 200-digit carry and a
100,000-glyph ripple were both verified in HarfBuzz [research/01 §2].

**Length rules.** The input sequence of a rule is capped at 64 glyphs (`HB_MAX_CONTEXT_LENGTH`). A rule with
a longer input silently never fires, in HarfBuzz and in CoreText. Backtrack and lookahead are not capped by
HarfBuzz and were verified to 1,000 glyphs in both engines, and to 32,003 glyphs in HarfBuzz
[research/01 §9.2; research/02 §5; research/05 §1.2]. Everything in the constructions relies on this
asymmetry: long reach goes into backtrack and lookahead, never into the input.

**Inserting glyphs.** Type 2 inserted 20,000 glyphs in HarfBuzz [research/01 §5]. Every inserted glyph takes the
cluster value of the glyph that produced it, so the whole result belongs to the `=` cluster. For editing
this means caret, selection and hit-testing treat `=` plus its result as one character [research/03 §2.4].

**Nesting.** A chained rule may call other lookups. HarfBuzz caps the depth at 64 (6 in HarfBuzz 2.6.4,
2019) [research/01 §7.1]. Type 8 cannot be called from a rule [research/01 §2].

---

## 2.3 Lookup flags, GDEF and "views"

A lookup flag makes a lookup ignore some glyphs. The flags used here are `IgnoreBaseGlyphs`,
`IgnoreLigatures`, `IgnoreMarks`, `UseMarkFilteringSet` and `MarkAttachmentType` [research/05 §1.1].
Which glyphs these hide depends on the glyph class that GDEF assigns to each glyph ID: base, ligature, mark
or component. The shipped fonts use only two flag values: `IgnoreLigatures` (FETCH_A, SEAL) and
`IgnoreLigatures IgnoreMarks` (MUL_FILL_A0, MUL_READ) [Chapter 4 §4.3; D43].

The thesis calls the subsequence of visible glyphs the **view** of a lookup. A rule that matches in a view
jumps over the hidden glyphs, at any distance. HarfBuzz skipped 50,000 marks in one match
[research/01 §9.1]. Four facts are needed:

1. Visibility depends only on the glyph ID, never on position [research/05 §1.1].
2. A class-0 glyph (no GDEF class) is **not** hidden by `IgnoreBaseGlyphs`. A glyph that must be hidden
   needs an explicit class [research/05 §1.1, VERIFIED: the first conveyor build failed for this reason].
3. A substitution changes the glyph class immediately, even inside the same pass, so a pass can hide glyphs
   it has just created [research/01 §9.1, SOURCED in `_set_glyph_class`].
4. HarfBuzz zeroes the advance of mark glyphs when the font has no GPOS. Ligature-class glyphs keep their
   advance. The adder therefore hides the B digits with the **ligature** class and `IgnoreLigatures`
   [research/05 §1.1, §4.1].

The view is what turns a variable distance into a fixed one. This is the central trick of Chapter 4.

---

## 2.4 Prior art and positioning

This section states for each work what it did, what is new in this thesis relative to it, and what the
thesis does **not** claim. Sources are cited the way research/04 and RT3 cite them. Bibliographic details of
the formal-language references come from research/04 §2.2 and research/05 (references), which says they
"are from memory and were not re-fetched" and "should be spot-checked before citation"; the same applies
here.

### Formal models of rewrite rules and transducers

| Work | What it did | New here | Not claimed |
|---|---|---|---|
| **M. Skala**, "The Terrible Secret of OpenType Glyph Substitution", blog, 2010 (updated 2011), https://ansuz.sooke.bc.ca/entry/131 [D14 update; RT3-3] | Said informally that GSUB tables are equivalent to finite-state transducer tables, argued that substitution terminates, and noted that Turing completeness would need backward movement. No formal proofs, no transducer citations, no arithmetic | Formal statements and proofs in an engine-accurate model (Chapter 3) | That the transducer view of GSUB is new. It is not [RT3-3] |
| **C. D. Johnson**, *Formal Aspects of Phonological Description*, Mouton, 1972 [RT3-3] | Showed that ordered, non-cyclic rewrite rules are finite-state | See Chapter 3 | That the cascade of directional rewrite rules is new |
| **R. M. Kaplan and M. Kay**, "Regular Models of Phonological Rule Systems", *Computational Linguistics* 20(3):331-378, 1994 [RT3-3] | Compiled each rule to a transducer; the cascade is their composition; treated left-to-right and right-to-left application | Resource bounds specific to deployed engines; the passes-versus-reach bound | The fixed-cascade result as such. It follows in a few lines from Kaplan and Kay plus Elgot and Mezei [RT3-3] |
| **M. Mohri and R. Sproat**, "An Efficient Compiler for Weighted Rewrite Rules", ACL 1996 [RT3-3] | Directional application modes for rewrite rules | none directly | |
| **J. Chandlee, R. Eyraud, J. Heinz**, "Learning Strictly Local Subsequential Functions", *TACL* 2014, and "Output Strictly Local Functions", MoL 2015 [RT3-3] | Defined function classes in which a rule's left context reads output (output strictly local, OSL). A type 6 lookup with backtrack and no lookahead is such a rule | Not placed in the subregular hierarchy here. RT3 lists an exact classification of each lookup type in that hierarchy as a candidate contribution | A subregular classification of GSUB [RT3-3] |
| **C. C. Elgot and J. E. Mezei**, "On Relations Defined by Generalized Finite Automata", *IBM J. Res. Dev.* 9(1), 1965 [research/04 §2.2] | Rational functions are closed under composition. Every rational function is a left-sequential function followed by a right-sequential one | Used as a tool in Theorems 1 to 3 | |
| **M.-P. Schützenberger**, "A remark on finite transducers", *Information and Control* 4, 1961 [research/04 §2.2] | Bimachines: a left and a right automaton plus an output function | Used in Theorem 3 | |

Research/04 §2.1 found no peer-reviewed paper that formally analyses the computational power of GSUB, `morx`
or Graphite. That is a search result and not a proof of absence, and research/04 marks it uncertain [U].
The earlier decision to call the formalisation "first formal" was withdrawn after red-team objection RT3-3,
and the final wording is in PLAN §9 [D14; RT3-3].

### Pass count, reach and iterative arrays

| Work | What it did | New here | Not claimed |
|---|---|---|---|
| **A. J. Atrubin**, "A One-Dimensional Real-Time Iterative Multiplier", *IEEE Trans. Electronic Computers* EC-14(3):394-399, 1965 [RT3-7; research/05 refs] | Multiplication on a one-dimensional array of identical finite-state cells in O(N) steps | A multiplier at 2N+O(N/C) passes that matches this order, and a 7-pass grid with expansion Θ(N) built on the raster-scan lemma [research/05 §6.2; D30]. The shipped multiplier is a later grid of five type 8 passes at N = 20 (D43; Chapter 4 §4.6); the 7-pass grid is a superseded prototype | A new asymptotic multiplier. The linear-pass multiplier is matched, not improved |
| Krohn and Rhodes 1965; Barrington 1989; Barrington and Thérien 1988; Hesse, Allender and Barrington 2002 [research/05 refs] | Algebraic and circuit complexity results | Used only in the conjectured circuit analogy (Section 3.9) | Any theorem about NC1 for fonts. That characterisation is CONJECTURED |

### Fonts that compute

| Work | What it did | New here | Not claimed |
|---|---|---|---|
| **Numderline** (T. Hume, 2019) https://thume.ca/numderline/ [research/04 §1.3] | Digit grouping with one type 8 lookup whose lookahead sees glyphs rewritten in the same pass, plus a forward propagation lookup. Works in browsers. Uses `calt` | Arithmetic, and the engine-accurate model | That type 6 backtrack and type 8 lookahead see same-pass output. Numderline already depended on both in shipped browsers [research/04 §4 item 2] |
| **Addition Font** (M. C. Maxfield, "Litherum" blog, March 2019) https://litherum.blogspot.com/2019/03/addition-font.html [research/04 §1.2] | `=1234+5678=` gives `6912`. Used recursive type 5 lookups, interleaving of operands and a carry table. 14 glyphs, 75 rules. Needed a patched HarfBuzz: nesting limit raised from 6 to 2^32, buffer limits multiplied by 10 and a `break` in `apply_lookup()` removed. Does not work in shipping browsers | A calculator in unmodified engines, using an iterative design with a fixed number of passes. Result is a width-N font, not an unbounded adder | That recursion is useless in principle. With unbounded nesting a fixed font can add operands of any length, which is why Theorem 2 needs the bounded-nesting hypothesis [RT3-6]. Whether Maxfield's font runs in stock HarfBuzz for small N was not checked [RT3 §19] |
| **glyph-machine** (GitHub user agustingianni, created 2026-10-17) https://github.com/agustingianni/glyph-machine [research/04 §1.4b; RT3-2] | (a) A GSUB calculator limited to values 0..99 as a lookup table. (b) A GSUB Game of Life that pads with type 2 to a constant stride and reads neighbours at a constant long offset through a wildcard gap; runs in Chromium, Firefox and WebKit at about 3 passes per generation. (c) MD5 in Firefox through Graphite and in Safari through 2,690 AAT `morx` machines | Deriving the alignment for variable-length typed decimal operands, with carries | The stride and constant-offset technique. It is prior art [RT3-2]. Also not claimed: that decimal arithmetic is new on the whole; only the narrow combination in PLAN §9 item 3 |
| **Geist Mono Highlight** (Vercel, S. Ding, 2026-12-21) https://geist-mono-highlight.vercel.app/ [research/04 §1.1] | A syntax-highlighting font. One `rlig` feature with 222 top-level lookups, 3,603 lookups in total, all wrapped in type 7, 4,488,860 rules, 49,563 glyphs, GSUB of 5.2 MB. One rule has a backtrack of 8,160 glyphs. Arithmetic runs on a unary number line | Positional arithmetic with carries | Long contexts and `rlig` registration. Geist ships both. It also shows that size is not the binding constraint in browsers [research/04 §4 item 8] |
| **Fontemon** (M. Mulet, 2021) https://www.coderelay.io/fontemon.html [research/04 §1.5] | A game as a finite-state machine in type 4 ligatures | none | The 16-bit offset estimate of about 3,277 lookups, which D13 shows is not a hard cap with type 7 [D13] |
| **llama.ttf** (S. F. Jørgensen, 2024) [research/04 §1.6] | Llama inference in WebAssembly, run by HarfBuzz's experimental WASM shaper. Needs a HarfBuzz built with `-Dwasm=enabled` | none | WASM is Turing complete by construction and is out of scope. No browser enables it [research/04 §1.6; research/05 §10] |
| **Syntax-highlighting fonts** (GlyphDrawing.Club, c. 2024; K. V. Rajeesh and C. V. Radhakrishnan, TUGboat 46:2, 2025) [research/04 §1.4] | COLR colour copies of letters and contextual substitutions that select them | none | Colour styling is well trodden. GlyphCalc's default fonts drop COLR for accessibility reasons [RT1-6] |

### What the earlier memo got wrong

The project began from a pasted memo. Research/04 §3 fact-checked it: the numbers about the Geist model
card were true but stale, the Sulat article is real, and the lookup-type list omitted type 7 [D9]. None of
this changes the thesis claims, but it explains why type 7 is called out here.

### Related theory on the claim "a fixed font is not Turing complete"

Maxfield's recursion shows that the answer depends on the nesting bound. Research/05 §10 states: a font is a
fixed-depth cascade of rational transductions, hence not Turing complete. With unbounded recursion,
recursive type 5/6 lookups calling type 2 would plausibly be Turing complete, which is CONJECTURED. Every
shipping engine caps nesting (HarfBuzz: 64 plus the `max_ops` budget), so the point is moot in practice
[research/05 §10]. AAT `morx` subtables are explicit finite-state machines; research/04 §1.7 found no
published proof of their Turing completeness [U].

---

## 2.5 What this thesis does not claim

Collected here so that later chapters can refer back [PLAN §9 "Not claimed"; RT3 §19].

- **Not Turing complete.** A fixed font computes a rational function (Theorem 2).
- **Not arbitrary precision.** Every font has a maximum width N. "Arbitrary precision" was withdrawn as
  worded [RT3-1].
- **Not faster.** Both the constant-pass design and the transport design take Θ(N²) time for full-width
  inputs. Constant passes are argued as robustness against hard limits, not as speed [RT3-4].
- **Not the first transducer view of GSUB** [RT3-3].
- **Not the first constant-offset read** [RT3-2].
- **Not a new multiplication algorithm** [RT3-7].
- **Not a claim about OpenType in general.** The model describes deployed engines. The specification is
  silent on some of the behaviour the constructions use (Chapter 3) [RT3-8].
- **Not tested on DirectWrite** [research/02 §6; D15].

---

## 2.6 Further background used by the v3 work

The v3 fonts (tiered rods, the division grid, glyph names, compaction and subtable order) rest on five more facts
about the formats and the engines. Each is sourced; statements that are general knowledge of the formats are marked
`[background]` and listed in the author notes.

### 2.6.1 Subtable formats and Extension lookups

A lookup holds one or more **subtables**. The engine tries them in order for each glyph position, and the first
subtable that matches decides the result [research/01 §4; research/v3-compact.md §1.2; D63]. The order is therefore part of the
semantics whenever two subtables can match the same glyphs. Where the rules of a group exclude each other, order
cannot change the output, and that is what v3.2 uses (Chapter 4 §4.16).

Three formats matter, as the build meets them [research/v3-compact.md §1.2]:

- **Chained contextual (type 6), format 3.** One subtable per rule, with a coverage table for every position of the
  backtrack, the input and the lookahead. The feature-file compiler (feaLib) picks the smallest format by bytes, not by
  subtable count, so a pass of 100 rules can become 100 subtables. CONFIRM is the example in the build.
- **Chained contextual (type 6), format 2.** Class-based: rules are grouped by the class of their first glyph and the
  contexts are spelled with classes. A run of format 3 subtables whose coverages are pairwise equal or disjoint can be
  rewritten as one format 2 subtable without changing which rule matches first.
- **Reverse chaining (type 8), format 1 only.** Coverage-based and one rule per subtable, so the Type 8 subtable count is
  the rule count. There is no class-based form, so Type 8 passes cannot be merged by class [research/v3-compact.md §1.1,
  §1.2].

Types 1 (single) and 2 (multiple) also come in more than one format [background]; the thesis does not depend on which.

**Extension lookups** (type 7) wrap another lookup behind a 32-bit offset so that the 16-bit offsets of the lookup list do
not overflow. The shipped fonts wrap every lookup (D8). Unwrapping all of them would save about 7.7 KB of GSUB but only
168 B of WOFF2, and the packer would have to promote 55 of 163 lookups back to Extension, so the project did not do it
[research/v3-compact.md §1.2].

### 2.6.2 The HarfBuzz sanitizer

Before shaping, HarfBuzz sanitizes each table, and a table that fails is dropped whole, with no error to the page
[research/01 §7.4; Chapter 6 §6.2]. Two limits matter here.

- **Subtable count.** The limit is `HB_SANITIZE_MAX_SUBTABLES` = 16,384, summed over the entries of the LookupList. An
  entry that is aliased to another lookup counts again [research/01 §7.4].
- **Byte budget.** The limit is 64 times the table size in the versions from 2.8, and 8 times in 2.7 and older
  [research/01 §7.4; RT2; DECISION-LOG, red-team round, "Formula (≥ 2.8)"; Chapter 6 §6.1 row 2].

For the v3 work the first limit is the binding resource. The tests express it as "full walks": how many copies of the
whole lookup list would fit under 16,384. At 2,048 subtables eight copies fit. Eight walks is the project's design
margin; the hard limit is the 16,384 itself. The v3.0 font uses 2,042 subtables, the v3.2 font 1,990 (Strict 1,991), a
margin of 58 under 2,048 [D56; D58; D62; D63]. Section 3.12 uses this limit in the
capacity argument.

### 2.6.3 Operation and length budgets

The shaping budgets are separate from the sanitizer. From HarfBuzz 12.0, `max_ops` is `max(4096 · len, 65536)`, and from
15.2 `max(65536 · len, 524288)`, where `len` is the input length before any insertion. A nested call costs 1 plus the span
of the matched context. `max_len` bounds the output length. Past either budget `buffer->successful` becomes false, every
later forward lookup does nothing and Type 8 lookups still run in the versions up to 15.1 [research/01 §0 findings G, H,
§7.1 to §7.3]. Older versions (2.6.x) allow nesting of only 6 levels and a smaller `max_ops` [research/01 §7.1, item 7 of
its list]. Chapter 3 §3.5 puts these into the model, and Chapter 6 §6.3 treats them in detail. The v3 fonts measure their
cost as a share of this budget (worst share 28.9% on 14.2.1 for a grid division, D62).

### 2.6.4 The `post` table and glyph names

The OpenType `post` table stores glyph names in format 2, or no names in format 3 [background; research/v3-size.md §B].
Names matter for text because other software reads them:

- **PDF text.** Apple's Quartz builds the PDF's text mapping from the `cmap` and the `post` names. It reads the part of a
  name before the first dot, so a hidden glyph named `uni0031.rod` yields the text `1`. Chrome's Skia writes explicit
  replacement text for multi-glyph clusters instead [D49 C-1, corrected; research/DECISION-LOG.md D62].
- **PostScript output.** Quartz turns each embedded subset into a Type 42 font whose `/CharStrings` dictionary is keyed by
  glyph name, and in PostScript the last definition of a repeated key wins [research/RT8-names.md §0, F1]. This is the
  hazard of Chapter 7 §7.2.4.
- **Font validation.** Apple FontValidator, which Font Book runs on install, rejects a `post` table with a repeated name
  (`'post' table usability`) [research/RT8-names.md F2].

Three naming schemes were tried [D62; research/v3-size.md; research/RT8-names.md]: format 3, which saves 5.1 to 5.4 KB of
WOFF2 and breaks PDF text from Safari and Firefox (178 mismatches); shared names (`uniXXXX` repeated), which save about
4 KB and break PostScript and the validator; and unique short names `uXXXX.<n>` (for example `u0020.1`), which work and keep
about 1.4 to 2.1 KB of the saving. The `uXXXX` prefix is the Adobe Glyph List form that Quartz reads as the code point
[background]. Chapter 5 and Chapter 6 give the verification.

### 2.6.5 What the compiler and the compressor do

Two build-side facts explain several v3 measurements. fontTools writes any two subtables whose bytes are identical once
and shares them, lookup tables included [research/01 §6, `t5c_sharing.py`]. And WOFF2 is
Brotli-compressed, so many similar small subtables compress about as well as fewer large ones: merging subtables saved
subtables but cost +52 to +828 B of WOFF2, and reordering them in v3.2 cost +112 B for the same reason, with the TTF
unchanged [research/v3-compact.md §0; D63]. Differences under about 500 B in WOFF2 are inside the build's noise
[D62].

---

## Author notes for Chapter 2

Statements not traced to a research file:

- The description of the cmap step in 2.1 step 2 is general background. The research files show only the
  consequence (missing characters end the run).
- Type 3: none of the constructions in research/05 uses it, but the shipped fonts do, for CLOSURE only (a
  run-time no-op that keeps subsetters from dropping glyphs; D34, Chapter 4 §4.8.4). Section 2.2 now says
  this. Confirmed against `glyphcalc/src/gsub_program.py` (`emit_closure`) and v2 §5 (Type 3 x1).
- The table of lookup flags names five flags. Their numeric bit values are not given in the research files
  except in passing (0x02, 0x08, 0x10 in research/04 §1.1), so none are quoted.
- Section 2.6: the existence of formats 1 to 3 beyond those named in the research files, the existence of more than one
  format for types 1 and 2, the `post` format numbers (2 and 3) and the Adobe Glyph List `u` form are general
  OpenType knowledge ([background]). The HarfBuzz 2.6.x nesting of 6 and the `max_ops` formulas are copied from research/01 and were not
  re-measured.
- Citation details for Johnson, Kaplan and Kay, Mohri and Sproat, Chandlee et al. come from RT3 §3, which
  gives links for the last two, and were not independently re-fetched for this chapter.

- *Red-team review (v3.2, 2026-12-24).* Added an orientation paragraph. Section 2.6.2 now says that eight walks is the
  project's design margin and the 16,384-subtable cap is the hard limit. The byte budget's
  version boundary ("from 2.8") is sourced in RT2 and the DECISION-LOG's red-team round, not in research/01; the citation
  now names them.
