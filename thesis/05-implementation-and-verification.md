# Chapter 5. Implementation and verification

Source convention: `[research/NN §x]` is a research file and section, `[Dn]` a DECISION-LOG entry, `[RTn-m]` a
red-team objection, `[report: name.json]` a file in `glyphcalc/tests/reports/`, `[stats: name]` a file in
`glyphcalc/build/`. No `[[...]]` placeholder remains in this chapter: the one result that does not exist, DirectWrite, is stated as not run (Section 5.2.13). The v3.2 totals in Section 5.3 are read from the report files. The constructions
themselves (what each lookup computes and why) belong to Chapter 4. The engine limits that the tests are built
around belong to Chapter 6, and this chapter refers to them instead of repeating them.

This chapter answers two questions. How is the font produced, and what evidence says that it computes
correctly? The second question is the harder one. A font cannot be run under a debugger, it runs inside engines
that the author does not control, and most of its failure modes are silent (Chapter 6, Section 6.1). So the
chapter spends more space on the test methodology and on what the tests cannot show than on the build.

Numbers in this chapter are those of the **v3.2 release** (tag `v3.2`, commit `9158fcb`, released 2026-12-24) unless
marked. Sections 5.1 and 5.2 were written at the v2.0 release and describe the generator and the test methods in v2.0
terms. Where a v3.2 figure exists it is added and labelled "v3.2"; an unlabelled figure in those two sections is a v2.0
figure (release candidate 26f049f, or D54 where the text says so). Section 5.3 gives the v3.2 results first and keeps
the v2.0 and v3.0 tables below them as history. The v3.2 reports are the output of one full run, `sh tests/run_all.sh
--parallel` with real Safari: ALL GREEN, 0 SKIPPED, 22 steps, 4,099 s wall on 8 worker slots, 2026-12-24
[research/artifacts/v3.2/run_all-parallel-safari.log; docs/releases/v3.2.md]. I did not re-run the suite for this
chapter. A number from the earlier D43 build (main `80d0e45`, fonts built in `70b5a0f`) is marked "(80d0e45, D43)".

The release history since v2.0 is: v2.0 (D54), v2.1 (decimal division, D55), v3.0 (tiered rods, `=?`, division grid with
a divisor of 1 or 2 digits; D56 to D61), v3.1 (divisors of 3 digits, unique glyph names; D62) and v3.2 (division
subtables in measured frequency order; D63) [docs/releases/v3.0.md, v3.1.md, v3.2.md]. Chapter 4 describes the
constructions of each. Section 5.6 reports the formal proof of `+` and `-` and its re-runs on v3.0, v3.1 and v3.2.
Section 5.2.16 tabulates the red-team rounds RT1 to RT9, Section 5.2.17 the reproducible build and Section 5.2.18 the
glyph-ID map.

---

## 5.1 Generator architecture

### 5.1.1 The pipeline

The font is generated, never edited. One command, `python3 src/build_font.py`, writes all three fonts
[glyphcalc/README.md, "Rebuild and test"]. The stages are:

1. **Glyph inventory** (`src/glyph_inventory.py`). A list of glyph specifications: name, what the glyph shows
   (for the test decoders), the outline it reuses, its advance, and whether it is a visible result glyph.
   Its order is the glyph ID order.
2. **Outlines** (`glyph_outlines.py`, `segment_glyphs.py`, `bead_glyphs.py`). Seven-segment digits and
   operators, a 14-segment style for the rest of printable ASCII (so ordinary text around an expression is
   drawn in the same font), and soroban rod shapes for `ss01`. Outlines are reused: the many internal glyphs
   share a few empty or visible outlines.
3. **GSUB program** (`gsub_program.py`, 1,746 lines of Python; 1,352 at 80d0e45, D43). It emits OpenType feature-file text, about
   701 KB for the Regular font [stats: GlyphCalc-Regular]. The program is generated, not hand-written, because its rules
   are tables over digit values, column distances and operator kinds (for example MUL_CSA has 101 rules
   and PAD has 252, Chapter 4, Section 4.3).
4. **Compilation** with fontTools' `feaLib` (`addOpenTypeFeaturesFromString`), about 0.6 to 1.0 s for the full program
   [stats: seconds_feaLib_compile].
   The GSUB and GDEF tables come from this step.
5. **Post-processing** in fontTools. Every lookup is wrapped in a Type 7 (Extension) lookup, which avoids 16-bit
   offset overflow [D8]. For Strict, `disable_rtl_scripts` registers all 31 right-to-left script tags with an
   empty default language system [D41]. For LCD, COLRv0 layers are added. Glyph names are exported so that a PDF text
   layer reads the typed text (`uniXXXX.<internal name>`), and `vhea`/`vmtx` tables give upright vertical text a
   1 em advance for visible glyphs only [D49].
6. **Output**: TTF, WOFF2, the `.fea` text, a display map (`.display.json`: glyph name to what it shows) and a
   statistics file (`.stats.json`).

The toolchain choice has a history. FontForge cannot compile Type 8 (`reversesub`), so fontTools was chosen
[D12]. feaLib has two traps found during the research: it silently splits inline substitutions into hidden extra
lookups (a 300-rule pass became 11 lookups), and it is slow on large programs [D23; research/01 §8]. The
generator works with feaLib anyway, and the compiled lookup count is recorded in the statistics file (135 lookups in
total, 26 top level; 97 and 20 at 80d0e45, D43) [stats: GlyphCalc-Regular]. Writing otTables
directly was kept as a fallback and was not needed.

### 5.1.2 Constants and parameters

Every name, limit and character set is in `src/constants.py` (590 lines; 388 at 80d0e45, D43): operator characters,
the glyph-name prefixes, the `TOP_LEVEL_LOOKUPS` tuple (the execution order), `FEATURE_TAGS` (`rlig`),
`DISPLAY_LOOKUPS` (BEADS, CAPS_LOWER and CAPS_UPPER, which are outside `rlig`) with the `DISPLAY_FEATURES` allow-list
[D49], `RTL_SCRIPT_TAGS`, and the widths: `DEFAULT_MAX_DIGITS` = 20 (N, for `×` and `÷`),
`DEFAULT_ADDSUB_DIGITS` = 160 (W, integer digits of `+` and `−`; 169 at 80d0e45, D43), `DEFAULT_FRACTION_DIGITS` = 8
(F) and `DEFAULT_CHAIN_OPERANDS` = 4 (M). The rod frame of a `+`/`−` chain has R = W + F + 1 = 169 rods, the same frame
size as before [D52]. The widths are build options (`--max-digits`, `--addsub-digits`); `--max-digits 4` was used
to test boundaries densely [README].

The tests import the same `constants` module as the generator. That is convenient (one place to change N), and
it is a limit on independence, which Section 5.2.3 returns to.

### 5.1.3 Glyph inventory

The v2.0 fonts have **3,109 glyphs** [stats: all three fonts] (v3.0: 4,005 [docs/releases/v3.0.md]; v3.2: **4,126** [stats; docs/releases/v3.2.md]; 2,239 at 80d0e45, D43; D50 added 162, D51 one,
D53 the chain glyphs, and D54 297 inert covered glyphs and look-alike points). The inventory has these groups:

- the visible glyphs: digits, `+ − − * × / ÷ = r E`, printable ASCII, full-width digits, the space and its
  look-alikes (no-break space, narrow no-break space and the other fixed-width spaces, all mapped to one space
  glyph), plus the result glyphs, which carry an underline bar [README, "Glyphs"]
- 162 look-alike glyphs that never compute: look-alike operators, dashes, currency signs, `≠ ≮ ≯`, roots, primes and
  digits of other notations. Each is a bad predecessor of an operand, and a foreign digit guards `=` like an ASCII digit
  [D50]
- internal state glyphs: tagged operands, rods, grid cells, result states. Every internal glyph has **zero
  advance and no outline**, with one family of exceptions. This is an invariant of the design, not a style choice: it
  is what makes an aborted shaping show nothing instead of garbage [D33; Chapter 4]. The exception is the 14 sealed
  glyphs `hs*`, which draw a solid underlined block at digit width, so that a result cut by HarfBuzz 15.2 or later
  shows a pending block and never a wrong digit [D51; D53 added `hsPoint`; Chapter 4, Section 4.10]
- ten soroban bead glyphs for `ss01` [D39]

Glyph **order** is a design parameter. The sanitizer charges a wildcard class once per glyph-ID range, so the
inventory places each long-read wildcard class (the glyphs a rule may skip over at a fixed distance) in one or two
contiguous ID ranges, with the grid classes and the hidden-result class laid out for the same reason
(`glyph_inventory.py`, "Layout block" comments) [RT2 "Biggest lever"; Chapter 6, Section 6.2]. A random glyph order
was 10.8 times over the sanitizer budget for the v1-era multiplier [RT2], so this is a correctness property of the
build, not an optimisation.

Two GDEF classes carry meaning in the program, not only in layout: the **ligature class** holds the operand glyphs
that a `+`/`−` chain has already read (`dH*`, `ptH`, `padH`), the row heads of the `×` grid and the blank result glyph
`bq`; the **mark class** holds the combining marks and the blank upper cells and carry-save body cells of the `×`
grid. In the RC Regular font the classes hold 2,627 base glyphs, 53 ligatures and 131 marks, and one glyph
(`.notdef`) is unclassified [GDEF of GlyphCalc-Regular.ttf; test_invariants]. Lookup flags (`IgnoreLigatures`,
`IgnoreMarks`) then give each lookup a "view" of the line in which those glyphs do not exist, so a read at a fixed
distance lands on the intended glyph [D36, D43, D53; Chapter 2, Chapter 4].

### 5.1.4 The lookup program

There are 26 top-level lookups (135 in all, counting the 109 nested lookups), run in the order of
`TOP_LEVEL_LOOKUPS`: GLUE, TAG, CONFIRM, PAD_OPERANDS, PAD, COPY_A, FETCH_1 to FETCH_4, NORMALIZE, the five `MUL_*`
grid lookups, LOCAL, RIPPLE, REMAINDER, ZEROS, SEAL, REVEAL, BEADS, CAPS_LOWER, CAPS_UPPER, CLOSURE
[glyphcalc/README.md, "How it works"; Chapter 4, Section 4.3, which has the table]. Twenty-three are registered under
`rlig` for scripts `DFLT` and `latn`. BEADS (`ss01`), CAPS_LOWER (`smcp`, `pcap`) and CAPS_UPPER (`c2sc`, `c2pc`) are
display lookups, outside `rlig` [D25, D39, D49]. The lookup types inside the Extension wrappers are Type 1 (79),
2 (34), 3 (1), 6 (8) and 8 (13) [stats]. Nesting depth is 1. At 80d0e45 (D43) there were 20 top-level lookups
(97 in all), including FETCH_B and FETCH_A, which D53 replaced by PAD_OPERANDS, FETCH_1 to FETCH_4 and NORMALIZE.

The statistics file writes the longest backtrack as 174 glyphs and the longest context as 175, computed by a formula
[stats]. In the compiled GSUB of the Regular font the longest backtrack is 175 glyphs, in FETCH_4 (backtrack R + t + 2 =
172 to 175 for FETCH_1 to FETCH_4) [measured from GlyphCalc-Regular.ttf; Chapter 4, Section 4.3]. At 80d0e45 (D43) the
figures were 172 and 173 [stats].

Two lookups exist for the sake of verification and deployment, not computation:

- **GLUE** (first) matches every adjacent pair of expression glyphs as a no-op. This makes HarfBuzz mark them
  unsafe-to-break, which forces Chrome to reshape the whole expression while the user types [D26]. It has an explicit
  negative control in the live-typing test (Section 5.2.10).
- **CLOSURE** (last, Type 3) is a no-op under `rlig`. It exists so that `hb-subset`'s depth-limited GSUB closure
  keeps the deep pipeline glyphs [D34].

The display lookups BEADS, CAPS_LOWER and CAPS_UPPER do no arithmetic. CAPS_LOWER and CAPS_UPPER touch letters only,
so that synthesized small caps cannot split a run and turn `0x10+1=` into a computed `11` [D49, C-2].

**v3.2.** The program has 164 lookups, 54 of them top-level, and `rlig` holds 48 lookups, `ss01` one and `ss02` three
[stats: GlyphCalc-LCD; docs/releases/v3.2.md]. The list of top-level lookups above is the v2.0 list; the v3 list
(tiers, `=?`, the division grid) is in Chapter 4.

### 5.1.5 The three fonts

| Font | Left boundary of an expression | Result drawn as | Special build steps |
|---|---|---|---|
| Regular (default) | loose: start of run, a space, or an uncovered character | underlined digits | none |
| Strict | strict: a `=` or space must precede the first number in the same run | underlined digits | `disable_rtl_scripts` (31 script tags) |
| LCD | loose, like Regular | COLRv0 digits over a ghost 8 | COLR layers (14 result glyphs) [stats] |

The reason for two syntaxes is RT1-1: GSUB cannot see across shaping runs, so "start of run" and "start of text"
are indistinguishable, and a browser that splits a run inside operand A makes the font read a shorter, valid-looking
operand. Strict turns every such split into "no result" instead of a wrong one. The project owner chose the loose
syntax as the default and shipped Strict beside it [RT1-1]. Sizes [stats]:

| Font | Glyphs | Lookups (top) | Subtables | Rules | GSUB bytes | TTF bytes | WOFF2 bytes |
|---|---|---|---|---|---|---|---|
| Regular | 3,109 | 135 (26) | 639 | 1,766 | 169,202 | 328,012 | 35,416 |
| Strict | 3,109 | 135 (26) | 642 | 1,769 | 169,642 | 328,488 | 35,448 |
| LCD | 3,109 | 135 (26) | 639 | 1,766 | 169,202 | 328,276 | 35,540 |
| Regular (80d0e45, D43, for comparison) | 2,239 | 97 (20) | 400 | 1,442 | 127,548 | 182,724 | 20,776 |
| Regular (v3.0, for comparison) | 4,005 | 163 (54) | 2,042 | n/a | 303,168 | 492,356 | 58,592 |
| Regular (v3.2) | 4,126 | 164 (54) | 1,990 | 3,582 | 317,464 | 491,696 | 59,832 |
| Strict (v3.2) | 4,126 | 164 (54) | 1,991 | 3,585 | 320,470 | 494,740 | 60,100 |
| LCD (v3.2) | 4,126 | 164 (54) | 1,990 | 3,582 | 317,464 | 492,264 | 59,772 |

The first three rows are v2.0. The v3.0 and v3.2 rows are from `docs/releases/v3.0.md` and `docs/releases/v3.2.md`, the
rule counts of v3.2 from D62 and the LCD stats file; a rule count for v3.0 is not in those sources. v3.2 has the same
glyphs, lookups and GSUB bytes as v3.1 and differs from it only in the order of subtables inside two division lookups
(Section 5.3.1; D63). At v3.2 the LCD font still shares Regular's GSUB byte for byte (317,464 B) and carries 33 COLR
result glyphs [stats; run_all log].

Regular and Strict contain no COLR table, because forced-colours mode in Chrome drops colour fonts for digits and
the expression then splits [RT1-6]. Only Regular and Strict are tested in the main suites. **LCD is covered by
the canary** (Section 5.2.11) **and by the structural invariants** (Section 5.1.6) and shares the Regular GSUB, byte for
byte (317,464 B at v3.2; 167,644 B at D45) [D45; report: invariants.json; stats].

### 5.1.6 Invariants: how each is enforced

The design depends on rules that each cost a red-team round [`docs/invariants.md`]. Some are enforced by the construction, some
by a test, and some by neither. The table says which, because the answer matters for the threats in Section 5.5. At
80d0e45 (D43) three rows had no direct test. D45 added `tests/test_invariants.py`, which checks the structural
invariants with fontTools on all three fonts, from the TTF and from the decoded WOFF2, and runs in `run_all.sh`
right after OTS. It had 216 checks at D45, 282 after D49 and 288 at the RC, all passing [D45, D49, D51; report:
invariants.json]. It has 390 at the v3.0 release candidate and 399 at v3.1 and v3.2, all passing
[docs/releases/v3.0.md, v3.1.md; report: invariants.json].

| Invariant | Source | Enforced by | Checked by |
|---|---|---|---|
| Computing lookups under `rlig` only; display lookups only under the `DISPLAY_FEATURES` allow-list (`ss01`, `smcp`, `pcap`, `c2sc`, `c2pc`), each holding only its own letters-only or display lookup | D25, D39, D49 | generator (`FEATURE_TAGS`, `DISPLAY_LOOKUPS`, `DISPLAY_FEATURES`) | `test_invariants.py` (feature tags, each feature's lookups, CAPS lookups map letters to letters); `test_harfbuzz.py` feature check; `calt`/`rclt` off must still compute; Arabic-script context must print the result once |
| GLUE is the first lookup; SEAL the last forward pass; CLOSURE the last lookup | D26, D33 | generator | `test_invariants.py`; live-typing test with a GLUE-less control |
| No `morx`, no COLR in Regular and Strict | D16, RT1-6 | the builder never emits them | `test_invariants.py` (no `morx`/`mort`/`kerx`; no COLR/CPAL outside LCD) |
| Every font abort-exact or fail-closed | D33, D51 | SEAL last forward pass, REVEAL Type 8, zero-advance internals, pending blocks | forced-abort sweeps (5.2.7); every HarfBuzz shaping also asserts `hb_shape_full` success; `test_invariants.py` (every internal glyph has advance 0 except the pending glyphs, which draw the block) |
| Sanitizer use below 25% on every HarfBuzz version | D21, RT2 | few lookups, glyph order | version matrix (5.2.8) per version, limit 25%; `test_invariants.py` subtable count under the cap |
| Wildcard classes in contiguous glyph-ID ranges | RT2 | `glyph_inventory.py` layout blocks | `test_invariants.py`: each class has at most its documented number of ranges (1 or 2), and the sanitizer percentage |
| CoreText growth below 64x the input (cap 128x) | D29 | per-operator widths | `test_coretext.py`: worst-case input of each operator (limit 64) |
| Nested calls per expression grow with digits, not with W | D38 | design of ZEROS, SEAL, RIPPLE | packed-line family on HarfBuzz 2.6.4 (5.2.8) |
| GDEF ligature and mark classes hold only the listed glyphs | D36, D38, D43, D53 | generator | `test_invariants.py`: both classes equal an independent name-pattern derivation |
| Strict never computes in RTL-script runs; Regular and LCD register no RTL tag | D41 | `disable_rtl_scripts` | `test_invariants.py` (empty ScriptRecords in Strict); `test_harfbuzz.py` (no result in Arabic-script runs), version matrix (Arabic family) |
| LCD shapes like Regular | D45 | the LCD build adds COLR layers only | `test_invariants.py`: GSUB, GDEF and cmap byte-identical to Regular's |

No row is now without a direct test. Two limits remain, and Section 5.5 (item 11) states them. A check that a class has
"at most k ranges" is a bound, not a proof that the sanitizer cost is small. And D45's own run found that the
documented bound for `@WILD_READ` was wrong: the class occupied 3 ranges where `research/v2-multiply.md` said "one or
two", so the bound was amended to 3. The RC report states "at most 2" for it [D45; report: invariants.json].

---

## 5.2 Verification methodology

### 5.2.1 What is being checked

The property under test is not only "the answer is right". It is the conjunction of:

1. **Correct or no result.** For every input text, each expression shows exactly the right result, or shows nothing
   beyond the typed text. It never shows digits that are not its result.
2. **Untouched means untouched.** Text that is not a valid expression renders exactly as typed. This is a large part
   of the specification, because a font that rewrites `1+2=3` or `1 000+1=` is wrong.
3. **No silent engine failure.** No shaping call aborts, the GSUB is not dropped by a sanitizer, and an abort that
   does happen leaves the line fail-closed.
4. **Same behaviour across engines**, where the engines agree at all (Chapter 6).

Property 1 is why test suites compare the whole decoded line, not only the result digits, and why the classifier has
a WRONG class and not only pass or fail.

### 5.2.2 The oracle

`tests/testlib.py` holds the `Oracle` class, which states the input policy as ordinary Python over the text, with
`compute_result` for `×` and `÷` and `chain_result` for `+` and `−`, which do the arithmetic with Python integers.
Neither reads the font's GSUB, glyph names or lookups. The oracle takes a text and returns the rendering the font must
produce.

The policy it states [testlib.py docstring; D36, D40, D42, D43, D50, D52]:

- a multiplicative expression is `A op B =`, where A is the maximal run of ASCII digits before the operator.
  `*`, `×`: A and B have 1 to N (20) digits each. `/`, `÷`: A has 1 to N digits and B is exactly one digit
- an additive expression is a **chain** of 2 to M (4) operands joined by `+`, `-` or `−`, read right to left from its
  `=` like the font's TAG pass. Each operand has 1 to W (160) integer digits and, optionally, a point and 1 to F (8)
  fraction digits. Only the first operand may carry a sign (`-` or `−`, written directly before its first digit). A
  longer chain, fraction or integer part gives no result
- **hyphen guard**: two consecutive ASCII `-` operators give no result (`2024-12-23=`, `555-123-4567=`); with `−` or a
  `+` in between the chain computes
- **result of a chain**: the exact decimal sum, with the scale of the longest fraction (`1.50+2.5=4.00`), one zero
  before the point, never `-0` (`0.5-0.5=0.0`). `chain_result` scales every operand to the longest fraction and adds
  Python integers; it does not use `decimal.Decimal`
- **right guard**: `=` followed by a digit, by `=`, by a combining mark, directly by any covered visible glyph and then
  a digit, or by spaces and then a digit that does not start another valid expression, leaves the `=` alone; so does
  a sign, a point, a dash or a currency sign followed by a digit, directly or across spaces (a written answer, D42,
  D50)
- **left boundary**: a digit, an operator or a look-alike operator followed by spaces before the leftmost element
  invalidates it (a thousands group, `10 - 3+2=`, D50); loose and strict rules for the character before it
- space runs of any length (D40)

Why separate the oracle from the program? Because a test that derives its expectation from the same tables as the
font would confirm the program's bugs. Here the oracle is a different formulation of the policy (a left-to-right
text scan with integer arithmetic, against a cascade of substitution passes) in a different language of
description. Agreement between the two on hundreds of thousands of inputs is evidence that the compiled lookups
implement the stated policy.

Three further layers reduce the dependence on one oracle:

- **Hand-written expected lines** (`tests/rt1_cases.py`, 151 cases, and `tests/rt4_cases.py`, 185 cases, in the
  current tree; 83 and none at 80d0e45, D43). Each states, by hand and independently of the oracle, the exact line
  each font must show, with `NO_RESULT` meaning "as typed". A result that differs from the stated one is a WRONG
  answer whatever the oracle says. These cases came from the red-team rounds RT1 and RT2 (misread notation, guard
  bypasses, run-split lookalikes), from D35 and D42, and from RT4-A (D50). The pre-fix fonts fail 107 (Regular) and 73
  (Strict) of the 185 RT4 lines; the RC fonts pass all [D50].
- **An independent outline decoder** (`tests/outline_decoder.py`, 234 lines). The default decoder maps glyph names back
  to what they show using the build's own display map, which is output of the generator. The outline decoder never
  looks at glyph names, the display map or the inventory. It identifies a shaped glyph only by what it draws: an
  outline table built from the cmap, an underline-bar test for result glyphs, and "empty outline with zero advance"
  for internal glyphs. Anything unrecognised decodes to `<?gid>`, so a test fails loudly. This removes the generator
  from the trust chain for the pixels, and it works on subset fonts whose glyph names and IDs differ.
- **A negative control** for each test that claims to detect a failure (Sections 5.2.7 and 5.2.10).

### 5.2.3 What the oracle shares with the font

The oracle is independent of the GSUB program. It is not independent of the author. Three shared things limit it.

**Shared policy.** A human wrote both. D42 is the example. The right guard covered `=` followed by a digit, `=`, or
spaces and a digit. It did not cover a written answer with a sign or a point, so `3-5=-2` rendered as `3-5=-2-2`, `2+2=.5`
as `2+2=4.5`, and `1+1=+2` as `1+1=2+2`. The oracle encoded the same gap, so no test could fail, and the full
suite was green with the defect present [D42]. It was found by a different method: the v2 syntax study's "misread
suite", a set of inputs chosen to look like something else, produced by a sub-agent that was not building the font.
The same shape appears in D36: 77 first-run failures of the new adder were all the oracle and the font disagreeing about
the guard policy, and a human had to decide which side was right and change the oracle. An oracle can say that the font
and the policy agree. It cannot say that the policy is the right policy.

The same shape recurred with the syntax extensions. The second red-team round found that a signed chain after
`(2+3) -3+5=` shows `2`, and that `1+1=．5` (a full-width point) shows `1+1=2．5`; in every one of the seven findings of
RT5-A the font equals the oracle, so the gap is in the policy and no test could fail [RT5-A, R5-A1 and R5-A3;
`git show rt5-syntax:research/RT5-A-syntax.md`]. D54 fixes them (Section 5.2.15).

**Shared constants.** The tests import `src/constants.py`. N, W, F, M, the character sets and the operator spellings
come from the same file as the generator. A wrong value of W would be applied consistently to both. The RT1 cases and
the README syntax table state the widths separately, as text, but only the overflow lines (`W+1` digits gives no
result) test the boundary.

**Shared display map.** The default decoder uses the generator's display map. That is why the outline decoder exists,
and also why its numbers are reported separately (5.3).

The mitigations are procedural, not mathematical: the red-team rounds (Section 5.2.15), the misread suites, the
rule from the HANDOFF that every new syntax needs RT1-style misread cases before it ships, and, for the chain
arithmetic, one check that does not use the oracle: RT5-A's random signed decimal chains compared with Python's
`Decimal` (Section 5.5, item 4). Chapter 8 should state
plainly that the oracle check establishes consistency with a written policy, and that the policy is the thing a
user would dispute.

### 5.2.4 HarfBuzz suites

`tests/test_harfbuzz.py` is the main differential test. It shapes every case in-process with uharfbuzz (HarfBuzz
15.0.0) using `hb_shape_full`, so a budget abort is detected and counted as a failure and not only compared by output
[D32 "methodology correction"]. A sample is also shaped with the `hb-shape` command line tool (HarfBuzz 14.2.1), a
different build, as a cross-check on the binding. Each output is decoded to text and compared with the oracle. The
random generators use a fixed seed (20261223 in the reports), so a failure can be reproduced.

Suites, per style:

| Suite | What it covers |
|---|---|
| `add`, `sub`, `mul`, `div` | 3,000 random expressions each, all operator spellings; `mul` has A and B of 1 to 20 digits |
| `lengths` | every operand-length pair per operator, several cases each (10,425 cases); `/` with a multi-digit B must stay untouched |
| `maxlen` | maximum-length operands for every operator (60) |
| `edge` | hand-written boundary and malformed inputs (776), including the overflow cases at W+1 and N+1 digits |
| `rt1`, `rt4` | the hand-written red-team expectations, from RT1/RT2 (151) and from RT4-A (185) |
| `strict-splits` | (Strict only) runs that start inside A must show no result (44) |
| `chain`, `chain-short` | 3,000 random `+ - −` chains each: decimals of 1 to F digits, a leading sign, 2 to M operands, over-long chains and fractions, consecutive ASCII hyphens (the hyphen guard) |
| `chain-edge` | 62 hand-written cases: widths W and F, carries through the point, zero results, malformed decimals |
| `answer-guard` | 3,000 chains followed by a written answer, a sign or point, or another expression |
| `multi`, `text`, `noise` | several expressions per line, expressions inside prose, random noise (1,000 / 1,000 / 3,000) |
| `guard` | space-guard fuzz: lines built around `=`, spaces and a following digit (9,000) |
| `exhaustive` | every operand pair of 1 to 2 digits for all seven operator characters (12,100 per operator, 84,700); every 3-digit A with a 1-digit B for `*`, `×`, `/`, `÷` (40,000); every 3-digit A with a 2-digit B for `*` (100,000). Total 224,700 |
| `exhaustive-chain` | every small `[sign] a op b` and `a op b op c` over decimal operands (10,431 cases; construction in Chapter 4, Section 4.11.8) |
| `bead_display` | 3,000 lines with `ss01` on: the decoded line must equal the oracle and no seven-segment result digit may remain [D39] |
| `feature_variants` | 30 checks: `rlig` off leaves text untouched; `calt` or `rclt` off still computes; Arabic-script context prints the result once; the structural feature check of Section 5.1.6 |

The word "exhaustive" needs care. It is exhaustive over a **bounded sub-domain**: all pairs of 1- to 2-digit operands,
and 3-digit by 1-digit and 3-digit by 2-digit for the multiplier, and a small set of decimal operands for chains. The
supported domain is much larger (160-digit integer parts with 8 fraction digits and four operands, 20-digit by 20-digit
products), and for that part the evidence is random sampling and the length-pair coverage
(Section 5.2.12). The argument that small cases generalise is structural, not statistical: the programs are
column-local, so a column rule is exercised by small cases and the long-distance machinery (rods, views, grid reads)
by the length-pair and maximum-length suites. Chapter 4 gives the column-local argument. This is also the
motivation for the formal route of Section 5.6.

**v3.2 suites.** The same file now runs 471,988 cases for Regular and 472,033 for Strict, with 0 failures and 0 aborts
[report: harfbuzz-{Regular,Strict}.json, `total_cases`]. Suites added since v2.0 include `rt5` (110), `rt6` (16) and `rt7`
(27) for the red-team rounds, `div` (3,000), `div-decimal` (20,920) and `grid-merge` (6) for division; `exhaustive`
(224,700) and `exhaustive-chain` (10,431) are unchanged. I could not recover the exact decomposition of the totals from the
reports: the suite entries sum to 305,886 (Regular) and the rest comes from further checks in the same file (the
remainder form, `bead_display`, the `hb-shape` sample, `feature_variants`) [report: harfbuzz-Regular.json]. A `qmark`
check compares the `=?` mark with the oracle on 468,958 lines: 2,067 marks expected and 2,067 seen, none next to a
result [same].

**Division checks outside the run_all reports.** Two division results come from the grid studies, not from a file in
`glyphcalc/tests/reports/`. `test_div_v2` at K = 3 passes 150,110 / 150,110 in Regular and in Strict (random 3,000,
lengths 180, edges 57, overflow 60, multi 300, every divisor 1,980, exhaustive 134,200, context 1,980, `ss02` 8,353)
[research/grid-b.md; docs/releases/v3.2.md]. Every A divided by every B with A and B in 0..999, plain and with `ss02`,
passes 2,000,000 / 2,000,000 [docs/releases/v3.2.md, grid-b]. The grid-a study's exhaustive check of 1- to 3-digit A by
1- to 3-digit B passes 134,200 / 134,200 [docs/releases/v3.2.md]. These are exhaustive over the stated 0..999 range; a
dividend of up to 20 digits is covered by the random, length and context suites, as in Section 5.2.4.

### 5.2.5 CoreText cross-checks

`tests/test_coretext.py` compiles a Swift program (`tests/coretext/ctbatch.swift`) that shapes all lines in one
CoreText process and returns the glyph stream. Three checks run on each line:

1. the decoded text equals the oracle (and the hand-written RT1 expectations)
2. for lines that contain only GlyphCalc characters, the **glyph-name sequence equals HarfBuzz's** (a stricter check
   than equal visible output, because it also compares every internal state)
3. the CoreText growth cap [D29]: for the shortest valid input of each operator (`1+1=`, `1-2=`, `1*2=`, `9/3=`, ...)
   the output-to-input glyph ratio is computed from CoreText's own output and must stay below 64 (half the cap of 128)

This is the evidence that CoreText runs the same semantics as HarfBuzz for this program: backtrack and lookahead
that see output of the same pass, `IgnoreLigatures` and `IgnoreMarks` views, Type 2 growth, and Type 7 wrapping. The
raw CoreText path was also probed directly during the design (a 5,000-glyph ripple, 650 ordered lookups) [D15;
research/02]. CoreText applies no GSUB at all to a line of more than 10,240 UTF-16 units, which is fail-closed (the
line shows no result) [D51, F6]. Safari (WebKit) is a separate matter, covered by the browser tests.

### 5.2.6 Why the HarfBuzz and CoreText runs are separate suites

HarfBuzz and CoreText do not shape the same way, and their failure modes differ. HarfBuzz has an operation budget
and a buffer cap, both version-dependent. CoreText has the 128x growth cap and no op budget that was found. A test
that passes on one tells little about the other, which is why the CoreText check compares glyph streams and growth,
not only the final text.

### 5.2.7 Forced-abort sweeps

A HarfBuzz budget abort cannot be provoked from outside: the budget depends on the input length and the version.
`tests/test_abort_safety.py` makes it controllable [D33, D37].

**Method.** A test copy of the font gets **burner** passes in front of the whole program. A burner is a chain lookup
that matches every glyph and calls an identity lookup, so it spends a fixed number of operations per glyph and changes
nothing. The burners are split into 13 coarse groups of 1, 2, 4, ... 4,096 aliased passes, each group under its own
feature tag (`cv01` to `cv13`), so one compiled font can burn any number of passes from 0 to 8,191 by switching
features. Since D47 ten further "fine" groups (`cv14` to `cv23`) place aborts inside lookups cheaper than one coarse
step [D47]. At 80d0e45 (D43) the sweep took 600 burner counts above the first abort for each of 26 test lines
(26 times 601 = 15,626 aborted shapings per font). D45 found that this sampled the front of the pipeline: 70 to 90% of
the aborts fell inside the burners, before GLUE, and GLUE, TAG and CONFIRM got 1 or 2 samples each, SEAL 1 to 7 and
REVEAL 0 or 1 [D45, D47]. The sweep now works per lookup. For each of 41 test lines (all operators, maximum lengths,
maximum-width sums, chains, several expressions per line):

1. build fonts truncated to the first k lookups of `rlig`, to find the abort threshold of each lookup
2. shape up to 32 evenly spaced burner counts per lookup, from its first abort to the burner-only threshold, and assert
   that the threshold is reached
3. classify the output of each aborted shaping

Every line of 20 or more characters must hit each ops-charging lookup of its operators; a lookup that the fine search
shows costs no ops is reported as zero-cost [D47]. The sweep is still HarfBuzz 15.0 in process (uharfbuzz) only. The
release sweep is 4,115 aborted shapings in Regular and 4,102 in Strict [report: abort-safety-Regular.json,
abort-safety-Strict.json]. The count is lower than the 15,626 of the D43 sweep because the sampling is per lookup, not
a fixed 600 steps per line, and the number of aborted shapings is not a measure of strength. The measure is that each
op-charging lookup is hit (GLUE 119, TAG 90, FETCH_1 837, SEAL 206, REVEAL 20 in Regular) [report: abort-safety-Regular.json,
`lookup_hits_total`].

**Classification, per expression** (D33 for the first three, D37 for the fourth):

| Class | Meaning |
|---|---|
| CORRECT | the line is the oracle's rendering |
| NO_RESULT | the line is exactly the typed text |
| PARTIAL | every expression shows either exactly its result or no result, with at least one of each |
| PENDING | (D51) an expression shows pending blocks, possibly followed by the true last digits of its result; counted as no result. Only HarfBuzz 15.2 and later produce it |
| WRONG | some expression shows digits that are not its result |

A font is **fail-closed** if WRONG = 0 over the whole sweep, **abort-exact** if every aborted shaping is CORRECT, and
**unsafe** otherwise. The per-expression refinement came from the first v2 run. It reported "UNSAFE: 22 WRONG of
12,020", but in every case the abort had landed inside SEAL on a line of several expressions, and the expressions
left of the abort point showed their correct results and those to the right showed none, for example
`129+871=1000 3-5=-2 12×9= 17/5=`. No digit shown was wrong. The v1 SEAL was a one-glyph substitution that a forced
abort rarely hit. The v2 SEAL walks every result rod, so it is hit often [D37]. The earlier per-line rule had been
testing a stricter property than the one D33 promises.

**Positive control.** The pre-rework v1 font (`tests/fixtures/v1-control/`), whose results were revealed by a Type 8
RIPPLE pass and finished by forward passes, must be classified UNSAFE. It is: 790 WRONG of 21,636 aborted shapings in the v2.0 run (1,096 of 26,444 at v3.2, Section 5.3.1; 15,626 at 80d0e45, D43; the RC corpus is larger, the WRONG count is the
same), with outputs such as `129+871=001000` and `129+871=000000000000001000` [report: abort-safety-v1-control.json],
and the earlier `1-99999999999999999999=0` and `17/5=0000000000003r2` [README]. This is what makes "0 wrong" mean something: the same
harness, run on a design known to be unsafe, finds the wrong answers.

The control reports `lines_wrong_without_abort = 6` (5 at 80d0e45, D43). That is not an error in the test. The v1
control cannot compute multi-digit products or a signed first operand (the six lines include `-3+5=` and four lines
with a product of more than one digit), so those lines do not match the oracle even with no abort
[report: abort-safety-v1-control.json]. The test requires this for the control and requires 0 for the two shipped
fonts.

**Real engines (D50, D51).** The burner sweep moves the abort on one engine version, and the engines do not agree on
what an abort does [D48, D51]. On HarfBuzz 11 and earlier an exhausted budget refuses further nested calls and every
lookup keeps running. On 12.0 to 15.1 a forward pass stops at the abort, and Type 8 passes always run to the end. On
15.2 and later every pass stops at the abort glyph and no later lookup runs, Type 8 included (D51 checked the
14.2.1 and 15.2.0 sources). D33's argument assumed the middle case. On 15.2 a cut REVEAL showed truncated numbers
(`129+871=000`, `3-5=2`, `512*512=62144`), and the uharfbuzz 15.0 sweep could not see it. This was found by the
first red-team round (RT4-B F1) and not by the project's own tests [D48].

`tests/test_abort_engines.py` makes the abort controllable on the real engines 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and
15.2.0. Each engine is the unchanged release except that the budget it computes for a shaping (`max_ops`) can be
replaced per case, so an abort lands where that version's own accounting puts it
(`tests/hb_versions/build_abort_probes.sh`). Per version, style and line (43 lines, the abort corpus plus two lines of the
attacker's sweep) it shapes once with an unlimited budget to get the cost, attributes cost intervals to lookups with
truncated fonts, then aborts at every op inside SEAL and REVEAL and at 24 evenly spaced budgets in every other
op-charging lookup. Each output is decoded twice, from the display map and independently from the outlines, and the two
must agree. It fails on any WRONG, on any pending block before 15.2, and on any lookup that is not hit [D51;
`tests/test_abort_engines.py`].

The fix for the D51 finding is that the 14 sealed glyphs (32 at v3.2, Chapter 6, Section 6.11.2) draw a pending block and that REVEAL has a second rule that
re-hides the sealed glyphs of an expression whose SEAL was cut (Chapter 4, Section 4.10). The evidence is in Section
5.3. In short: 12 sweeps (6 versions times 2 fonts), 139,561 budget-cut shapings (141,092 at the pre-D54 RC), 0 WRONG; pending blocks appear only on
15.2.0 (10,203 of 27,861 in Regular, 11,277 of 29,107 in Strict) [report: abort-engines.json]. The negative control is
the pre-D50 font on 15.2.0: 5,948 WRONG of 21,164 aborted shapings in the v2.0 run (6,198 of 23,072 at v3.2) [report: abort-engines-control.json]. Before the
fix the same per-op sweep on 15.2.0 gave 5,094 WRONG of 19,801 [D51]. A pending block is not a wrong number, but it is
not a result either, so it counts as no result.

**v3.2.** The forced-abort sweep on uharfbuzz 15.0 aborts 17,283 shapings in Regular (309 CORRECT, 16,920 NO_RESULT, 54
PARTIAL, 0 PENDING, 0 WRONG) and 17,301 in Strict (273, 16,962, 66, 0, 0); both fonts are fail-closed
[report: abort-safety-{Regular,Strict}.json]. With `=?` the classifier also counts MISLEADING (a mark that says no result
beside a result) and FALSE_MARK (a mark beside a written answer): both are 0 [same, `qmark_states`]. The v1 control is
still UNSAFE: 26,444 aborted shapings, 1,096 WRONG [report: abort-safety-v1-control.json]. The real-engine sweep runs 24
sweeps (six versions, each with Regular, Regular `ss02`, Strict, Strict `ss02`) and cuts 382,889 shapings: 0 WRONG,
0 MISLEADING, 0 FALSE_MARK. Pending blocks appear only on 15.2.0 (37,420 shapings) [report: abort-engines.json; the totals
are my sums of its per-sweep entries]. The pre-D50 control font on 15.2.0 gives 6,198 WRONG [report:
abort-engines-control.json]. The `qmark` and `ss02` classes are new since v2.0 (Chapter 4).

### 5.2.8 The HarfBuzz version matrix

HarfBuzz changed its budgets across versions (Chapter 6, Section 6.3.1), and shipped products use different versions.
`tests/test_hb_versions.py` runs the fonts on **six builds: 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0**
[`tests/hb_versions/build_harfbuzz.sh`]:

- each version's release tarball is downloaded and extracted into its own directory
- `hb-sanitize.hh` is **patched** (RT2's patch, `patch_sanitizer.py`) to report how much of the sanitizer budget was
  used, and the amalgamated `harfbuzz.cc` plus a small driver (`hbshape.cc`) is compiled into `hbshape-<version>`
- budget use is measured with an unlimited budget, so that a table that would have been dropped still reports its true
  cost. The formula is 64 times the GSUB bytes for 2.8 and later, and 8 times the bytes with one op per check for
  2.7 and earlier. The subtable counter (cap 16,384, versions that have one) is held to the same limit.

For every version and font, four families run:

| Family | What it checks |
|---|---|
| **budget** | sanitizer use is below 25% on that version's own formula (the worst is reported) |
| **correctness** | about 500 lines per generator family (5,000 Regular, 5,044 Strict per version, packed lines excluded; 4,635 and 4,679 at 80d0e45, D43): random sums for every operator, maximum lengths, length corners, edge cases, RT1, RT4, multi-expression, guard fuzz, text, noise; a shaping abort counts as a failure |
| **packed** | 172 lines (132 at 80d0e45, D43) of K repetitions of short units (`1+1= `, `7-9= `, `6×7= `, `12+30= 7-9= `, 40-digit and maximum-length sums, text mixed with sums, `1×1= `, `512*512= `), K from 1 to 400, plus the grid's peak unit and the full N by N grid; every line must be fully correct on every version, and independently classified, with any WRONG failing hard. The one exception is `blank_over_hb2_buffer_cap` (below) |
| **arabic** | the same expressions as a left-to-right run with script Arabic and language `ar` (what a browser hands the font after Arabic text), 183 lines, including 10 expressions typed backwards |

The packed family exists because of a defect that all other tests missed. After v2 passed the first matrix, a direct
probe of packed lines on 2.6.4 failed: `"1+1= " * 3` showed results for the first two sums only. On 2.6.4,
`max_ops = max(64 x length, 1024)`, and only nested calls from chain rules are charged. The v2 passes ZEROS, SEAL and
(for subtraction) LOCAL each made one nested call per rod, 170 rods per expression, so about 350 charged operations for
a short sum against 64 per input character. The failure was still fail-closed, but it was not the behaviour the font
was meant to have, and v1 had computed 60 packed sums on the same build. The fix made nested calls proportional to the
result digits [D38], and the packed family keeps it fixed.

The chain mechanism changed this once more. A `+` or `−` expression now grows 48.25 times in Regular (`1+1=` becomes
193 glyphs), which is above the 32 times output cap of HarfBuzz 2.x. On 2.6.4 a line of 43 or more packed `1+1= ` units
therefore shows nothing on the whole line. The matrix reports those lines as `blank_over_hb2_buffer_cap` and accepts
exactly that outcome; a partial or wrong line still fails [D52]. In the RC report, 2.6.4 has 170 of 172 packed lines
correct and 2 blank, in both fonts; every later version has 172 of 172 [report: hb-versions.json]. The accepted limit
is documented, and the proposed remedy (tiered rods, D46) is v3 work and unbuilt in v2.

**v3.2.** The matrix passes 12 of 12 version-font runs [report: hb-versions.json, verdict PASS]. Each version runs 5,048
correctness lines in Regular and 5,092 in Strict, and the packed family is 172 / 172 on every version, 2.6.4 included. The
tiered rods of v3.0 grow a packed `1+1=` 13.25 times (not 48.25), so the two blank lines that v2.0 accepted on 2.6.4
(`blank_over_hb2_buffer_cap`) are gone [report; D56; Chapter 6, Section 6.3.2]. The worst sanitizer use (Regular, Strict)
is 10.994% and 10.904% on 2.6.4, 5.88% and 5.843% on 3.4.0, 4.147% and 4.123% on 8.0.0, 11.0.0 and 14.2.1, and 4.158%
and 4.135% on 15.2.0, against the limit of 25% [same]. On 2.6.4 the Arabic-script family keeps the v2.0 limit: the report
tolerates 10 backwards-typed lines as WRONG [same; D41].

### 5.2.9 Sanitizer headroom

`tests/measure_sanitizer_budget.py` measures the margin to the silent whole-GSUB drop in a different way from the
matrix. It appends K extra LookupList entries that alias the entire lookup program. fontTools stores identical lookups
once, so the table barely grows while the sanitizer's work grows by one full walk per copy, and it binary-searches the
smallest K at which a canary expression stops computing. The real font is checked once per walk, so it uses at most
about 1/(K+1) of whichever budget binds first. For both fonts the binding limit is the subtable cap, and 26 complete
walks fit (40 at 80d0e45, D43): 621 (Regular) or 624 (Strict) subtables per walk against 16,384, which is 3.79 and 3.81%
of the cap [report: sanitizer_budget.json, sanitizer_budget-Strict.json]. The headroom shrank because the RC has 221 more
subtables than the 80d0e45 build (D49 to D53). The matrix measures the byte budget on every version
(Section 5.3). The two together bound both of the limits of Chapter 6, Section 6.2.

**v3.2.** One full walk is 1,990 subtables in Regular and 1,991 in Strict, 12.15% of the cap, and eight walks still fit; the
margin to the 2,048 that eight walks allow is 58 subtables [report: sanitizer_budget*.json; docs/releases/v3.2.md,
Known limits]. At v3.0 a walk was 2,042 of 2,048 (Strict 2,045) [docs/releases/v3.0.md]. This margin is what bounded the
division grid; Chapter 6, Section 6.11.1 tells the story.

### 5.2.10 Browser checks

Chrome 159 and Firefox 151 run headless with throwaway profiles. WebKit is the system engine through a `WKWebView`
snapshot tool; real Safari runs in one extra window and **was run in the report this chapter reads**
[report: browsers.json]: real Safari passed 86 / 86 width rows on the v2.0 release build [D54]. At v3.2 the report records
the user-agent string `Version/17.6`, so the Safari of that run was 17.6.

**Width checks** (`tests/browser/make_test_page.py`, `run_browsers.py`). The test page has 97 rows (62 at 80d0e45, D43): 81 width rows, 8 "correct or blank" rows, 6 look-only rows and 2 rows of
check type `width-not-webkit`, counted from `tests/browser/make_test_page.py`. A "width" row
renders an input in GlyphCalc and compares the measured width of the element with the width of the expected text. This
works because every visible glyph advances 0.6 em (full-width digits 1 em) and every internal glyph has zero advance.
A correctly computed row is exactly as wide as the expected text, and a row with a missing result is as wide as the
typed text. Rows are also marked "correct or blank" (Strict across a run split: either the result or nothing), and
"known" for an engine where a limitation is documented. The known rows are reported separately and do not count as
passes.

This is a **width** check, not a reading of the digits. A wrong result with the same number of digits has the same
width and would pass. The digits themselves are checked by the HarfBuzz and CoreText decoders, and by eye on the
screenshots (`tests/reports/screens/`); the width check shows that the browser's engine produced a result of the
expected size, with no result, no double result and no leftover internal glyphs. That is a weaker claim and the
chapter keeps it separate.

**Live typing** (`tests/browser/live_typing.py`). Chrome reshapes only the tail of edited text [D26], so a correct font
could still fail while typing. The test drives Chrome over the DevTools protocol, typing character by character
(`Input.insertText`, or `appendData` on a text node) into a textarea, a contenteditable and a plain div, plus
backspace-then-retype and an edit in the middle of A. It then repeats on the real demo page. Each state passes when
the typed element is **pixel-identical** to the same text set in one go (a full reshape) and, if the oracle expects a
result, differs from the text rendered with `rlig` off.

The **negative control** is the GlyphCalc-Regular font with GLUE removed. The test must fail on it, and it does: 32
control cases fail, the first case fails, and 82 genuine cases pass with 0 genuine failures (72 genuine and 28 control
at 80d0e45, D43) [report: live-typing.json]. A second control types into the demo page with its
`@media (max-width: 600px)` rule deleted, because that rule happens to make Chrome restyle the textarea on every input
and mask a stale shaping even without GLUE. Without the rule the control fails 9 of 9. Live typing is Chrome only. A
broader live-typing probe in Chrome, Firefox and WebKit (14 scenarios) was part of the first red-team round, on the
pre-fix build, and is not in `run_all.sh` [D48].

**PDF text layer** (`tests/test_pdf_text.py`, D49). Printing to PDF puts the typed text, not the computed result, in the
text layer, and the test checks that this survives in three engines: Chrome (command line), WebKit (`createPDF`) and
Firefox (BiDi print). Chrome's tagged PDFs carry the typed text in `/ActualText` spans; Quartz PDFs (WebKit, Firefox on
macOS) build the layer from post glyph names, which D49 sets to the typed character for state glyphs and to U+0020 for
everything else. The extractor reads `/ActualText`. At the RC all three engines give 26 / 26 lines for Regular and 17 /
17 for Strict [report: pdf-text.json]. The pre-D49 fonts give 94 mismatches, which is the negative control [D49]. A
reader that ignores `/ActualText` (pdfminer, pypdf) shows NULs for Chrome PDFs, and no font can change that [D49].

**v3.2.** The test page has 114 rows. Chrome 159 passes 114 / 114, Firefox 151 passes 112 / 112 and WebKit passes 103 / 103; **real
Safari 17.6 passes 103 / 103** in the same run [report: browsers.json; run_all log]. Rows with a documented limitation
are reported as known rows and not counted as passes, as before. The test page still sets `word-break: keep-all`. PDF text
passes 31 / 31 lines in Regular and 21 / 21 in Strict in each of Chrome, WebKit and Firefox, and also through PDFKit; a
PostScript leg converts the printed PDF with `cupsfilter` and checks that no `/CharStrings` key repeats (0 repeated, 0
unresolved) [report: pdf-text.json; D62; Section 5.2.18]. Live typing has 0 genuine failures, 46 failures in the
GLUE-less control, and 12 of 12 failures in the control that deletes the demo page's media rule
[report: live-typing.json]. 100 genuine cases pass (38 Regular, 38 Strict, 12 + 12 on the demo page), 24 more pass on the demo page with its media rules deleted, and the controls fail 46 times (34 GLUE-less plus 12 without the media rules; 4 control rows pass).

### 5.2.11 Canary, OTS and subsetting

The **canary** (`tests/test_canary.py`) shapes a few known expressions in every font, Regular, Strict and LCD, through
every path the project can reach: HarfBuzz in-process on the TTF and on the decoded WOFF2, the `hb-shape` command
line, HarfBuzz on the font after the OTS sanitizer (which is what Chrome and Firefox load), CoreText, and HarfBuzz on
copies made with `pyftsubset` (default options) and `hb-subset`. Subset copies change glyph IDs, so they are decoded by
outline. `run_all.sh` also runs the OTS sanitizer (`python -m ots`) on all three WOFF2 files.

What the canary cannot see is as important as what it can. It catches a whole-GSUB drop. It does not catch
context-dependent failures: Arabic context, packed runs, truncation by subsetting, misread input [RT2 "Canary limits",
CONCEDED]. So it is one layer. The Arabic, packed-run, subsetting and misread suites above are the others.

**Subsetting.** The outline-decoder suite subsets both fonts with `pyftsubset` and `hb-subset` (default options, all
code points) and checks 209 lines on each of the four copies (208 at 80d0e45, D43) [report: outline-decoder.json]. This is about
all-code-point subsetting. The tool-specific failures that the project found (`hb-subset` drops 410 deep state glyphs
without the CLOSURE lookup; feature-whitelist subsetting removes the features) are fixed or documented, not re-tested
by whitelist subsets [D34; RT1-8; RT2-4].

The canary and OTS steps print pass or fail inside `run_all.sh`; they have **no report file** in `tests/reports/`.

### 5.2.12 Coverage

Passing many tests says little if they never exercise a rule. `tests/test_coverage.py` measures it.

**Program side.** Every substitution **mapping** that a top-level lookup can perform is extracted from the compiled GSUB:
Type 1, Type 2, Type 6 chain context (each nested substitution applied to the glyphs allowed at its input position),
and Type 8. Identity mappings (the GLUE lookup, the `=` guard) are counted separately and left out of the denominator.

**Observation side.** Each test line is shaped with a HarfBuzz message callback that reads the glyph buffer at the
start and end of each top-level lookup. The before and after difference gives the mappings that really fired.

**Length-pair coverage.** For `+`, `−` and (since D43) `×`, every pair of lengths in 1..N by 1..N must compute; for
`/`, every (1..N, 1). Missing pairs fail the test. At the RC `length_pairs_missing` is empty for all four operator
classes [report: coverage-Regular.json].

Results at the D43 build (80d0e45, D43), before D44: 67,344 lines for Regular and 67,388 for Strict, 0 wrong,
0 aborted; every top-level lookup with non-identity mappings fires at least once; no length pair is missing. Mappings
observed at the D43 build: 9,227 of 10,767 (85.7%) for Regular and 9,230 of 10,767 (85.7%) for Strict. The lookups
with the largest unobserved share were MUL_CSA (4,335 of 5,700 observed), ZEROS (634 of 749) and MUL_CARRY (1,064 of
1,100). The v1 font had 91.5% with a written argument that the remaining 480 mappings were unreachable
(impossible carry combinations, 21st position, overflow tags) [D34].

**Reachable coverage (D44).** D44 makes the same argument for v2, and makes it a test. `tests/coverage_unreachable.py`
lists 1,486 mappings that cannot fire, in 8 families, each with a reason. The largest is MUL_CSA: 1,350 cells whose
carry-in exceeds 9 + a. In each row the high part of column k is at most a_k and the low part at most 9; by induction
over the rows the cell sum is s ≤ 10a + 9, so the new high part is again at most a, and carry-in = low + high ≤ 9 + a.
A 200,000-product simulation found no violation. The other families are CONFIRM `aT*_20 -> aV*` (10), LOCAL
`dx* -> sg*P` (10), ZEROS `state -> dead` (110, plus two single mappings) and 4 SEAL/REVEAL glyphs that are never the
last result glyph. `tests/coverage_reach.py` adds a reach suite that is never sampled: 214 × pairs from a set cover,
every A in 0..99 divided by 1..9, borrow chains such as `1999-2000=`, and over-width lines. The test asserts that
observed ∪ unreachable = defined, that observed ∩ unreachable = ∅ (so it **fails if an "unreachable" mapping is ever
observed**), that no entry is stale, and that reachable coverage is 100%.

Results at D44 (80d0e45 plus D44; these reports were overwritten by the D53 run): 68,564 lines (Regular) and 68,608 (Strict), 0
wrong, 0 aborted; **9,281 of 10,767 mappings observed, 1,486 proven unreachable, reachable coverage 9,281 / 9,281 =
100 % in both fonts**. The 15 mappings that were unobserved but reachable before D44 (MUL_CSA/MUL_CARRY, ZEROS,
REMAINDER) were all test gaps, and none produced a wrong output. Re-runs with other seeds gave the same result
[D44]. **Limit:** the result depends on the default corpus size. A much smaller corpus (`--cases-per-operator 200
--sample-limit 1000`) misses some revert rules and the test fails, so the corpus size is part of the test [D44]. This
limit was not re-tested at the RC. D51 added 13 abort-only re-hide mappings to the unreachable list (1,499 unreachable
at D51) [D51].

**Chain coverage (D53).** The chain passes have too many column states for the D44 argument by hand.
`tests/coverage_chain.py` extends the D44 model with a column model: which operands reach each column, carries bounded
by [−(n−1)⁺, (p−1)⁺] for n subtracted and p added terms, and no NORMALIZE output whose digit and carry have opposite
signs. The model proves a set of mappings unreachable and generates a witness line for each of the others (Chapter 4,
Section 4.11.8). The asserts of D44 stay: observed and unreachable are disjoint and together equal the defined set.

Results at the release [report: coverage-Regular.json, coverage-Strict.json; D54]: 16,696 mappings defined; **13,611
observed (81.52%)**; **3,085 proven unreachable**; reachable coverage **13,611 / 13,611**; 92,256 lines (Regular) and
92,285 (Strict) traced, 0 wrong, 0 aborted, `reachability_failures` 0. Status: the unreachability model is
CONSTRUCTED (an argument with a test that fails if it is contradicted); the observation of every reachable mapping is
VERIFIED-EMPIRICALLY.

**v3.2.** Coverage defines 27,102 mappings; 20,696 are observed (76.36%) and 6,406 are listed as unreachable, so reachable
coverage is 20,696 / 20,696 in both fonts, over 115,184 traced lines in Regular and 115,213 in Strict, 0 wrong, 0 aborted,
`reachability_failures` 0, no length pair missing [report: coverage-{Regular,Strict}.json]. The coverage step is the
critical path of the full run (3,079 s of 4,099 s) [run_all log]. The v3.0 release notes give 20,237 reachable and 6,412
unreachable [docs/releases/v3.0.md]; the v3.2 report has the figures above. The unreachability arguments for the division
grid are CONSTRUCTED in the sense of Section 5.2.12.

### 5.2.13 Windows and DirectWrite

No DirectWrite result exists. DirectWrite is untested, for the RC as for every earlier build, and no data on it is in
this chapter. The project holds a **test kit** (`tests/windows/`): a test page with PASS/FAIL checks, a file of test
lines for Notepad and Word, a checklist, and a sourced note on what is known about DirectWrite
(`DIRECTWRITE-NOTES.md`, where the status of `rlig` for Latin text, Type 8 support and context caps are all
"unknown" or "inferred"). The kit contains the multiplication cases `12×34=`, `512*512=` and 20 digits by 20 digits, and
decimal and chain lines [README]. The multiplication grid needs `IgnoreLigatures IgnoreMarks` on Type 8 lookups and a
backtrack of 42 glyphs [D43]. The chain passes FETCH_1 to FETCH_4 need `IgnoreLigatures` on Type 8 lookups with
backtracks of 172 to 175 glyphs, the longest in the font (Section 5.1.4). None of this has been checked there, and
the 175-glyph backtracks are one more reason DirectWrite must be tested before any claim is made for Windows
applications. **Status at v3.2: DirectWrite has still not been run.** The release notes say so ("Windows DirectWrite was not run"), D63 lists "the Windows DirectWrite check" as the next step, and the red-team rounds RT7, RT8 and RT9 each list DirectWrite as not covered [docs/releases/v3.2.md; D63; RT7-fix; RT8-k3; RT9-order]. The kit has had no results at any release. The thesis makes no claim for DirectWrite or for native Windows applications.

### 5.2.14 Performance measurements

The suites record median shaping time per line class in microseconds (HarfBuzz 15.0, in-process, this Mac; 200 shapings
per line, median). RC values, Regular and Strict [report: harfbuzz-Regular.json, harfbuzz-Strict.json]:

| Line | Regular | Strict |
|---|---|---|
| `12+30=` | 263.6 | 273.8 |
| 20 nines + 20 nines (`add`) | 1,209.6 | 1,337.6 |
| `1-` and 20 nines (`sub`) | 302.1 | 325.2 |
| 20 nines `*9=` (`mul`) | 402.5 | 426.6 |
| 20 nines `/7=` (`div`) | 78.1 | 82.5 |
| `512*512=` | 363.3 | 380.4 |
| 20 nines `*` 20 nines (`mul_grid`) | 4,609.0 | 5,120.1 |

At 80d0e45 (D43) the same classes gave `12+30=` 78.4 (Regular) and 79.2 (Strict), 20 + 20 digits 536.5 and 537.0, random
`×` 397.5 and 400.1, `512*512=` 359.2 and 359.6, 20 by 20 digits 4,644.5 and 4,582.0, and `÷` 73.2 and 73.4. So `512*512=`, 20
by 20 digits and `÷` are unchanged within noise, and `+` and `−` are slower by a factor of 3.4 for `12+30=` and 2.3 for
a 20-digit sum (the labels of the other D43 lines are not the same line classes as the table).
D53 measured the same change with its own run: `1+1=` 51 to 208 µs, `12+30=` 58 to 238 µs, a 160-digit sum 3,985 to
9,015 µs, and a packed `1+1=` uses 25.8% of the HarfBuzz 15 operation budget per expression, against 6.7% before [D53].
The `12+30=` figure differs between D53 (238 µs) and the suite (263.6 µs) because they are separate runs on a shared
machine (Section 5.5, item 9). These are measurements, not tests: no assertion depends on them. Chrome layout times from
D43 are 0.33 ms for `512*512=` and 3.8 ms for 20 by 20 (80d0e45, D43); they were not re-measured for `+` and `−`. The
performance claim is limited to "inside the limits"; the thesis makes no speed claim (Chapter 1). The cost of the chain
passes is the price of the decimal and chain syntax [D53].

**v3.2.** In-process medians from the v3.2 run, on a loaded machine and so not comparable with the v2.0 table above: a short
sum 74.7 µs, a sum of two 20-digit operands 347.3 µs, a short subtraction 95.0 µs, a multiplication 502.0 µs,
`512*512=` 430.8 µs, a 20-digit by 20-digit product 7,943.3 µs, division by one digit 97.9 µs, `17/5=` 32.8 µs and `22/7=`
36.2 µs [report: harfbuzz-Regular.json, `median_shaping_microseconds`]. The release-notes timings are interleaved runs and
more reliable: `1000/37=` 845 µs at v3.1 and 495 µs at v3.2 (about 41% faster; about 620 to 640 µs at v3.0), `1/97=` 668 to 484
µs, `1000/123=` 835 to 475 µs, and `129+871=` 68 µs in both [docs/releases/v3.2.md, MEASURED]. RT9 repeated the comparison in 301
interleaved rounds: `1000/37=` 41.6% faster, `17/50=` 50.3%, `999/999=` 33.6%, a 20-digit dividend over 999 27.6%, and the
controls `1/7=`, `129+871=` and `512*512=` unchanged within 0.1% [RT9-order, H12, O1].

### 5.2.15 Red-team process

The tests are only as good as the questions put to them. The project used five attack rounds, each by agents told to
break the build [DECISION-LOG, "Red-team round"]:

- **RT1, platforms and deployment** produced the run-split result (a wrong answer under inline markup in all three
  browsers), notation misreads, guard bypasses, forced-colours, subsetting and reach. It changed the product: two
  fonts, and the RT1 cases (`rt1_cases.py`).
- **RT2, robustness** patched six HarfBuzz versions to measure the sanitizer, found the glyph-order lever and the
  Arabic double result, and its follow-up re-attacked the shipped v1 fonts on six versions. It produced the version
  matrix as a CI step, per-expression cost as a metric, and the packed-run and subsetting tests.
- **RT3, research and method** produced the test-coverage objection ("38% of PAD rules never ran at N = 50"), which
  led to the exhaustive small cases, the coverage tracer, the independent outline decoder and the no-abort assertion
  [RT3-9, RT3-10, RT3-12].
- **RT4, round 1 of the final red team** (three Opus attackers on main 80d0e45, D48): RT4-A misreads, RT4-B engines,
  RT4-C applications. The attackers only reported; fixes were separate branches.
- **RT5, round 2** (on main 97d7099, which has the RC's fonts): RT5-A misreads of the v2 syntax, RT5-B engines and
  applications.

Objections are recorded in the form objection, defense, verdict (CONCEDED, PARTLY CONCEDED, REFUTED), plan change. The
verdicts are the author's. A reviewer can read the objections with the defences, which is the reason they are in
the log and not only the conclusions.

**RT4 (D48), findings and fixes.** The D48 table lists the findings with a disposition for each. Those marked "fix" were
resolved in three entries, each merged separately and verified by a full run:

- **D49** (RT4-C): the PDF text layer of Quartz-made PDFs, which turned computed lines into garbage (old fonts: WebKit 4 of 16
  lines and Firefox 4 of 16 correct); synthesized small caps, which split letters and showed `0x10+1=` as a sum
  (fixed with display-only CAPS lookups); vertical text, where hidden glyphs advanced 1 em (`12+30=` was 7,040 px tall
  at 40 px, now 320 px). The finding C-1 had a flawed first check: the orchestrator's own Chrome PDF test used an
  untagged PDF read with pdfminer, which ignores `/ActualText`, so the finding was first reported for the wrong engine
  and corrected in D49.
- **D50** (RT4-A): operator and spaces before A (`10 - 3+2=`), `≠` decomposed to `=` plus a mark, written answers
  starting with a dash or currency sign, look-alike signs and foreign digits that split the run, letters drawn like
  digits (`O l S`), unusual spaces and tab, and a Strict sentinel (`2+2=5+1=`). Fix: 162 new inert glyphs, wider guards,
  redrawn letters, and the 185-line `rt4_cases.py`.
- **D51** (RT4-B F1): HarfBuzz 15.2 stops every lookup after an abort, so REVEAL could stop mid-result. Evidence before:
  5,094 WRONG of 19,801 shapings on 15.2.0; after: 0 WRONG [D51]. Fix: pending blocks and the REVEAL re-hide rule
  (Section 5.2.7).

Findings that cannot be fixed in the font were documented as host rules: Firefox's 32,760-character pieces (B-F2),
`unicode-range` slicing (C-4), Chrome canvas word-by-word shaping (C-5), WebKit's line break after `= ` (C-6) and slow
layout on 100,000-character lines (B-F4) [D48, D49, D51]. The lesson of D48 is about the tests: engine behaviour that
the project relied on had changed (Type 8 finishing after an abort, which held up to 15.1) or had never been tested (the
print path), and correctness tests on one engine version do not cover abort semantics on another [D48]. The orchestrator's
re-run of D51 also silently skipped the new real-engine abort test, because a shell `ls` over three probe locations
failed when one did not exist; the check now counts matches, and the step ran in the later full run [D51, D53].

**RT5 (second round, on main 97d7099).** Findings are in two reports that are on branches, not on `main`
(`git show rt5-syntax:research/RT5-A-syntax.md`, `git show rt5-engines:research/RT5-B-engines-apps.md`).

- **RT5-A** found seven misread findings, R5-A1 to R5-A7. In every one the font equals the oracle, so each is a gap in
  the policy and none is a font-versus-oracle disagreement. Examples: a signed chain after an operand-ending glyph and
  spaces (`(2+3) -3+5=` shows `2`), a character the font does not cover directly before the sign (`π-3+5=` shows
  `2` in Regular), full-width and Arabic decimal points that are not covered (`1+1=．5` shows `1+1=2．5`), and a Strict
  `=` after spaces as a sentinel. The report's checks that held: 163 hand-written lines on all six HarfBuzz versions
  with 0 disagreements between versions, 150,000 structured random lines with 0 font-versus-oracle mismatches, and
  8,994 random signed decimal chains compared with Python's `Decimal` with 0 wrong.
- **RT5-B** found six findings, B1 to B6. B1: Firefox splits a run at a no-break space, and in Regular a signed first
  operand makes the tail compute, so `5␣-1.5+2=` (␣ is U+00A0) draws `0.5`. B2: Firefox's 32,760-character cut can land in a
  decimal. B3: WebKit measures each piece after an ASCII `-` separately, so a chain line's box can be several cells too
  narrow or wide. B4: on HarfBuzz 15.2 a cut REVEAL can leave blocks next to a visible point (`▮.5`), which is within the
  D51 policy because the digits shown are true. B5: Firefox shows no result for a WORD JOINER inside a decimal. B6: D51
  says 13 sealed glyphs, and there are 14. What held: per-op abort cuts of 12 v2-syntax lines on 14.2.1 and 15.2.0, both
  fonts, 481,283 shapings, 0 WRONG (pending blocks 0 on 14.2.1 and 3,485 on 15.2.0); output-cap probes on all six
  engines, 0 WRONG; PDF text 36 / 36 (Regular) and 27 / 27 (Strict) in each of the three engines.
- **Not covered by RT5**: a CoreText re-run, an LCD abort sweep, and a full per-op sweep on 2.6.4 to 11.0.0.
- **Fixes are D54, merged and verified.** The fixes are on `main` (`rt5a-fix`, `ff9d695`, merged as `5d98de4`) and the
  orchestrator's full run on that commit was ALL GREEN. RT5 attacked the fonts of `97d7099`.

Rounds followed after D54 (RT6 to RT9, Section 5.2.16). The sentence of the v2.0 text, that no red team had run on the D54
fonts, no longer holds.

### 5.2.16 Red-team methodology and history, RT1 to RT9

**Method.** Each round gives one or more agents a named build and the instruction to break it. The attackers report;
they do not fix. Reports are on branches (`rt6-tiers`, `rt6-div`, `rt7-rc`, `rt8-k3`, `rt8-names`, `rt9-order`) or in
`research/`. Each report states a method (what was attacked, which engines, how many shapings), findings with an ID and a
severity, and what was not covered. The orchestrator then decides each finding in a DECISION-LOG entry: fixed, documented as
a host rule, or left as is [D60, D62, D63]. The severity words are the reports' own. From RT6 on, the attackers use the
classes of the abort classifier (WRONG, MISLEADING, FALSE_MARK, MISREAD, COSMETIC, DOC) for what a reader would see.
The rounds forced aborts on real engines, but not always on all six: RT4-B and RT5-B used 14.2.1 and 15.2.0, RT8 four
engines and RT9 five (2.6.4, 3.4.0, 11.0.0, 14.2.1, 15.2.0) [D48; RT5-B; D62; RT9-order].

| Round | Target (build) | Method | Findings by severity | Fixes and dispositions |
|---|---|---|---|---|
| RT1 | v1 platforms and deployment | browsers, subsetting, notation misreads | run split gives a wrong answer in all three browsers; guard bypasses; forced colours | two fonts (Regular, Strict); `rt1_cases.py` [D18; RT1-1] |
| RT2 | v1 robustness | six patched HarfBuzz versions | sanitizer budget and glyph order; Arabic double result | version matrix, packed and subsetting tests [RT2] |
| RT3 | research and method | method review | coverage objection | outline decoder, coverage tracer, no-abort assertion [RT3-9, RT3-10, RT3-12] |
| RT4 | v2 candidate, main 80d0e45 | misreads (A), engines (B), applications (C) | one WRONG on HarfBuzz 15.2 (F1); PDF text, small caps, vertical text, misreads | D49, D50, D51 [D48] |
| RT5 | v2 RC, main 97d7099 | misreads of the v2 syntax (A), engines and applications (B) | 7 policy gaps (A1 to A7); 6 findings (B1 to B6); 481,283 per-op cuts, 0 WRONG | D54 |
| RT6-A | v3-tiers at d1654fc (3,405 glyphs) | 106,256 lines per style against the oracle; 108,732 engine shapings; 315,863 per-op cuts; CoreText, Firefox, WebKit, PDF | 0 WRONG and 0 MISREAD caused by the tiers; A1 run split (WRONG-looking, documented); A2 keycap U+20E3 (WRONG-looking); A3 to A6 COSMETIC; A7 DOC | A2 fixed in v3.0; others documented [RT6-A; D60] |
| RT6-B | v3-div at c3dc45b (grid K = 2, 4, 8) | 155,000 arithmetic lines; 770,969 per-op cuts; 36,732 `max_len` stops; CoreText; browsers; PDF | 0 WRONG and 0 MISREAD caused by the grid; B1 run split; B2 keycap; B3 dates such as `12/25=` compute (MISREAD, policy); B4 LCD build failed (COSMETIC); B5 K = 8 blank on 2.6.4; B6, B7 COSMETIC; B8 DOC | B2 and B4 fixed; B3 decided to compute (D61); K = 8 not shipped; others documented [RT6-B; D60, D61] |
| RT7 | v3.0 release candidate, v3-rc at 3eff286 | about 120 hand lines; 104,450 and 104,640 false-mark fuzz lines; about 820,000 forced aborts; about 128,000 `max_len` stops; browsers; PDF | F1 WRONG on every HarfBuzz (hidden TAG and variation-selector characters inside an expression: 636 of 2,550 Regular lines wrong, Strict 18); F2 to F4 WRONG on host splits; F5 FALSE_MARK (new in v3.0, host split only); F6 to F8 MISLEADING; F9, F10 COSMETIC | F1 fixed (D60: 100 code points mapped to one inert glyph; 0 of 2,550 and 0 of 2,540 after); F2 to F10 documented host rules [RT7; RT7-fix] |
| RT8-k3 | v3.1 candidate: 3-digit divisors, trims, GSUB compaction (4,126 glyphs, 1,990 subtables) | 90,036 arithmetic shapings; 440,000 exhaustive 1- to 2-digit A by 000..999; 323,198 per-op cuts; 115,575 `max_len` stops; CoreText; Chrome, Firefox, WebKit | 0 WRONG, 0 MISLEADING, 0 FALSE_MARK; K1 MISREAD (3-digit denominators compute) and K2 borderline MISREAD (year-first and zero-padded forms); K3 MISLEADING as a doc gap (a bare `=` where the README promised `=?`; nothing misleading is drawn); K4 and K6 COSMETIC (HarfBuzz 2.6.4 windows); K5 COSMETIC (WebKit layout); K7, K8 | K1, K3, K4, K6, K8 recorded in D62; K2 and K5: no disposition in the log [RT8-k3; D62] |
| RT8-N | v3.1 proposal: shared `post` glyph names | PostScript output (`cupsfilter`), Apple FontValidator, six PDF engines | F1 WRONG: 91 of 142 PostScript runs wrong (PostScript text measured, drawing simulated); F2 TOOL-REJECT: FontValidator fails the `post` table; F3, F4 COSMETIC | shared names rejected; unique `uXXXX.<n>` names shipped in v3.1 (D62) [RT8-names] |
| RT9 | v3.2: frequency subtable order, `grid-b` at 0c43ad1 | static disjointness proof of 12,061 subtable pairs; about 900,000 glyph streams against v3.1; 693,660 per-op cuts per font on five versions; CoreText; three browsers | verdict SHIP: 0 WRONG, 0 MISLEADING, 0 FALSE_MARK; O1 and O2 DOC (speed claims) | O1 adopted in D63 (a 20-digit dividend gains about 28%) [RT9-order; D63] |

Notes on the table.

- The RT6 to RT9 counts are the reports' own; I did not re-run any attack. RT6-A and RT7 give no explicit verdict word. RT9
  states SHIP. RT8-N states "DON'T SHIP shared names as built; SHIP WITH CHANGES: unique short names" [RT8-names, section 0].
- RT8-k3 and RT8-N are two reports of the "RT8" round. K4 (HarfBuzz 2.6.4 packed-line windows) and K5 (WebKit word-by-word
  layout) are findings inside RT8-k3, not separate rounds; Chapter 6, Section 6.11 treats them.
- Across RT6 to RT9, the only wrong-digit finding that did not need a host run split was RT7 F1, and it predates v3 (the same
  lines were wrong in v2.1) [RT7; D60]. The other WRONG findings (RT6-A A1, RT6-B B1, RT7 F2 to F4) need a split or an emoji
  fallback and are documented host rules. This is a statement about what the rounds found, not a proof that none remain.
- RT8-N found a defect that the whole test suite could not see. `test_pdf_text` showed no difference between the shared-name
  font and the default [RT8-names, no-finding list]. D62 therefore added a PostScript leg and a FontValidator check to the
  suite, each verified to fail on the shared-name font (Section 5.2.18).
- No round has tested DirectWrite (Section 5.2.13). RT9 lists as not run: the exhaustive 0..999 check (the release notes report it from grid-b), the
  v3.1 Strict forced-abort sweep on the real engines (timed out), LCD shaping and the print paths [RT9-order].

### 5.2.17 Reproducible builds

The release fonts are built with `SOURCE_DATE_EPOCH=1798000000`. fontTools reads that variable and fixes the timestamps in
the `head` table, so two builds from the same sources give the same bytes [docs/releases/v3.0.md, v3.1.md, v3.2.md;
glyphcalc/README.md]. The README says that the release fonts "are byte-identical across builds" and that a build without
the variable "varies by about 150 B in WOFF2"; it still names the fonts "Version 2.000", which is stale (v3.2 is Version
3.200) [README, build section].

What was checked. At v3.0 and v3.1 the notes record that the six fonts (three styles, TTF and WOFF2) rebuild byte-identically.
At v3.2, the full run was made with the variable set, and the fonts it built were byte-identical to the committed ones
[docs/releases/v3.2.md, verification table]. The v3.1 full run was not: it rebuilt without the variable, and only the `head`
timestamps differed from the committed fonts [docs/releases/v3.1.md; D62].

**A caveat on `run_all.sh`.** The script's build step runs `python3 src/build_font.py` and sets no `SOURCE_DATE_EPOCH` of its
own, and nothing else in `glyphcalc/src` or `glyphcalc/tests` sets it either (checked by search). So the run rebuilds the
fonts with whatever the caller exported. Without the variable the tests run on fonts that differ from the committed ones in
timestamps, and the suite still passes; with it, the rebuild is the committed font. This reading is mine, from the script and
a search; the README does not state it. The command that reproduces the v3.2 result is therefore
`SOURCE_DATE_EPOCH=1798000000 sh tests/run_all.sh --parallel` [README, the v3 run command].

The same build is what makes the proof (Section 5.6) address a definite object: the proof's report names the MD5 of the font
it read (2061052a1086f9bce186dd34211144c9 for v3.2 Regular) [docs/releases/v3.2.md].

### 5.2.18 The glyph-ID map, and why the tests read glyph IDs

Until v3.0 the fonts exported glyph names of the form `uniXXXX.<internal name>`, so that the Quartz PDF text layer, which
reads the part before the dot, finds the typed character (D49 C-1; Section 5.1.1). That put long internal names in the
`post` table. v3.1 changed this (D62). The glyphs that the `cmap` reaches and `.notdef` keep their names. Every other glyph gets a
name `u` + code point + a counter (`u0020.1`, `u0031.43`); the counter makes each name unique. The meaningful internal name
(`dH3`, `hs7`, a grid cell) lives only in a JSON file the build writes beside the font,
`glyphcalc/build/GlyphCalc-<style>.glyphids.json`, which maps glyph ID to internal name and is never shipped
[D62; docs/releases/v3.1.md; `constants.py`, `GLYPH_IDS_SUFFIX`].

Why. Three alternatives were measured in the v3.1 size study and rejected [research/v3-size.md; RT8-names; D62]:

- **Shared names.** Every glyph outside the `cmap` named `uniXXXX`, repeating (about 3,400 glyphs named `uni0020`). WOFF2 is 3.7 to
  4.2 KB smaller. RT8-N found two defects. PostScript output turns each embedded subset into a Type 42 font whose
  `/CharStrings` dictionary is keyed by glyph name; with repeated names the last definition wins, so every result, rod and pad
  glyph is drawn as one glyph, and `129+871=1000` would print as `129+871=` plus a row of `1`. That was 91 of 142 runs wrong (the
  PostScript drawing is simulated, the PostScript text measured). Apple FontValidator, the check that Font Book runs on install,
  rejected the font with `'post' table usability`, exit status 255, and one duplicated name is enough [RT8-names F1, F2].
- **`post` format 3 (no names).** WOFF2 is 5.1 to 5.4 KB smaller, but PDF text from Safari and Firefox on macOS breaks: 178
  mismatches, WebKit 10 of 31 lines and PDFKit 0 of 31. That is the D49 C-1 defect again [D62; research/v3-size.md].
- **The v3.0 names.** Correct, but long.

The unique short names save about 1.6 KB of WOFF2 against the v3.0 names [D62]; RT8-N put the saving at 1.4 to 2.1 KB.

Why the tests read glyph IDs. A test that decoded shaped glyphs by name would now read `u0020.2636`, a counter, as if it were
meaning. The tests therefore read the glyph-ID map: they call `constants.load_glyph_id_names`, decode by glyph ID, and the
suites that take internal names (forced aborts, the version matrix, the sanitizer canary) use the map [D62; README].
D62 adds a guard: `uXXXX.<n>` does not match the pattern for exported names, "so a tool that skips the map fails loudly instead
of reading a counter as a glyph name" [D62]. RT8-N's third finding (F3) is that four repository scripts still read glyph names;
the log records no disposition for it, and D62's own risk note says tools must use the map. I did not check each script.
The independent outline decoder (Section 5.2.2) never used names and was not affected.

Guards added by D62 [D62]: `test_invariants` checks that all names are unique and that the part of each hidden name that the
Adobe Glyph List parses gives the intended PDF text (4c); check 12 runs Apple FontValidator on the three TTFs (0 failures, 0
warnings at v3.1 [D62]; at v3.2 the report lists check 12 as PASS on all three TTFs, exit 0, no failures or warnings
[report: invariants.json]); `test_pdf_text` has a
PostScript leg that fails if a `/CharStrings` key repeats. Each guard was run against the shared-name font and fails there. The
Windows font validator was not run [D62, Risks].

---

## 5.3 Results

### 5.3.1 Results at v3.2

All counts are for the v3.2 release (tag `v3.2`, `9158fcb`), from the reports of one run of `sh tests/run_all.sh --parallel` with
real Safari: ALL GREEN, 0 SKIPPED, 22 steps, 4,099 s wall on 8 worker slots, 2026-12-24 (the v3.1 run took 3,390 s with
Safari; the coverage step, 3,079 s, is the critical path) [research/artifacts/v3.2/run_all-parallel-safari.log;
docs/releases/v3.1.md, v3.2.md]. The 22 steps are: structural invariants; the abort sweep on real HarfBuzz versions; the
sanitizer budget (Regular and Strict, two steps); the HarfBuzz version matrix; the canary; CoreText (Regular, Strict); OTS (three
fonts); the pre-D50 abort control; forced-abort safety (Regular, Strict); its v1 control; lookup and rule coverage with length
pairs; HarfBuzz Regular and Strict; the independent outline decoder; browsers (Chrome, Firefox, WebKit, Safari, with screenshots);
the PDF text layer; and Chrome live typing with its negative control [run_all log]. The font build comes before them and is not one
of the 22. Engines: uharfbuzz with HarfBuzz 15.0.0 in process, six engines 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0 in the
matrix, Chrome 159, Firefox 151, WebKit through `WKWebView`, real Safari 17.6 (from the user-agent string in browsers.json) [reports]. No report records the operating
system version; the browsers' user-agent strings give a frozen `Mac OS X 10_15_7`, which is not the real version. The release fonts
(Version 3.200) were built with `SOURCE_DATE_EPOCH=1798000000` and are byte-identical to the committed ones (Section 5.2.17).

| Check | Regular | Strict | Source |
|---|---|---|---|
| Structural invariants (all three fonts) | 399 / 399 | (same run) | invariants.json |
| HarfBuzz suites, every shaping abort-free | 471,988 / 471,988 | 472,033 / 472,033 | harfbuzz-{Regular,Strict}.json (`total_cases`) |
| of which exhaustive 1 to 2 digits (and 3 by 1, 3 by 2); exhaustive chains | 224,700; 10,431 | 224,700; 10,431 | same |
| of which `div`, `div-decimal`, `grid-merge` | 3,000; 20,920; 6 | same | same |
| Division at K = 3 (`test_div_v2`) | 150,110 / 150,110 | 150,110 / 150,110 | research/grid-b.md; docs/releases/v3.2.md (not a run_all report) |
| Every A / B, A and B in 0..999, plain and `ss02` | 2,000,000 / 2,000,000 | | same |
| `=?` mark against the oracle (`qmark`) | 2,067 expected, 2,067 seen, 0 mismatches | | harfbuzz-Regular.json |
| CoreText: oracle match; glyph streams equal to HarfBuzz | 3,580 / 3,580; 3,571 / 3,571 | same | coretext-*.json |
| CoreText worst growth (target 64x, cap 128x) | 63.2x (`1/10=`) | 52.83x (`=1/97=`) | same |
| Outline decoder, full fonts | 61,252 / 61,252 | 61,289 / 61,289 | outline-decoder.json |
| Outline decoder, subset copies (pyftsubset, hb-subset) | 226 / 226 each | 226 / 226 each | same |
| Forced-abort sweep, uharfbuzz 15.0: aborted shapings | 17,283 | 17,301 | abort-safety-*.json |
| ... CORRECT / NO_RESULT / PARTIAL / PENDING / WRONG | 309 / 16,920 / 54 / 0 / **0** | 273 / 16,962 / 66 / 0 / **0** | same |
| ... MISLEADING / FALSE_MARK | 0 / 0 | 0 / 0 | same, `qmark_states` |
| Positive control (v1 font): same sweep | 26,444 aborted, **1,096 WRONG**, UNSAFE | | abort-safety-v1-control.json |
| Real-engine sweeps: 24 (6 versions x Regular, Regular `ss02`, Strict, Strict `ss02`) | 382,889 cut shapings in all, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK | same | abort-engines.json (my sums) |
| ... cut shapings per version | 22,180 each on 2.6.4, 3.4.0, 8.0.0, 11.0.0; 129,062 on 14.2.1; 165,107 on 15.2.0 | same | same |
| ... pending blocks | 37,420, all on 15.2.0 | | same |
| Negative control: pre-D50 font on 15.2.0 | 6,198 WRONG (1,142 CORRECT, 15,732 NO_RESULT) | | abort-engines-control.json |
| Coverage: mappings defined; observed; proven unreachable; reachable coverage | 27,102; 20,696 (76.36%); 6,406; 20,696 / 20,696 = 100% | same | coverage-*.json |
| Coverage: lines traced, wrong, aborted | 115,184, 0, 0 | 115,213, 0, 0 | same |
| Version matrix: runs passing (6 versions, 2 fonts) | 12 / 12 (verdict PASS) | | hb-versions.json |
| ... correctness per version; packed lines per version | 5,048 / 5,048; 172 / 172 on every version | 5,092 / 5,092; 172 / 172 | same |
| ... sanitizer use, worst (2.6.4); 3.4.0; 8.0.0 to 14.2.1; 15.2.0 | 10.994%; 5.88%; 4.147%; 4.158% | 10.904%; 5.843%; 4.123%; 4.135% | same |
| Sanitizer headroom: subtables per walk; walks that fit | 1,990; 8 (12.15% of the cap) | 1,991; 8 | sanitizer_budget*.json |
| Chrome 159, width rows passed | 114 / 114 | | browsers.json |
| Firefox 151, width rows passed | 112 / 112 | | same |
| WebKit (`WKWebView`), width rows passed | 103 / 103 | | same |
| Real Safari 17.6, width rows passed | 103 / 103 | | same |
| PDF text layer, each of Chrome, WebKit, Firefox (and PDFKit) | 31 / 31 | 21 / 21 | pdf-text.json |
| ... PostScript leg: repeated `/CharStrings` keys; unresolved names | 0; 0 | 0; 0 | same |
| Chrome live typing: genuine failures; failures of the GLUE-less control | 0; 46 | | live-typing.json |
| Canary; OTS (three WOFF2 files) | pass; "sanitized successfully" | | run_all log (no report file) |
| Proof of `+` and `-`, all operands up to 8 digits | PROVEN on the shipped v3.2 Regular (MD5 2061052a...), 192 shapes, 97 s | | docs/releases/v3.2.md; Section 5.6 |

The DirectWrite row is absent on purpose: no data exists (Section 5.2.13).

Notes on reading the table.

- The two division rows that carry the "0..999" claims are the only rows not in a file of `glyphcalc/tests/reports/`. They come
  from the grid-b study and the release notes. Their counts agree with the release notes of v3.1 and v3.2 [docs/releases/v3.1.md,
  v3.2.md]. The 2,000,000 are 1,000 x 1,000 pairs, run plain and with `ss02` (my arithmetic; the sources give only the total).
- The totals of the real-engine sweeps are my sums of the per-sweep entries of `abort-engines.json`. The v3.0 notes give 378,122
  cut shapings for the earlier build; the v3.2 report sums to 382,889 [docs/releases/v3.0.md].
- The version-matrix verdict PASS still includes ten Regular lines on HarfBuzz 2.6.4 that are classified WRONG (an expression typed
  backwards after right-to-left text) as a known limit [D41; Section 5.3.2]. The two blank packed lines of v2.0 no longer occur: the
  tiered rods of v3.0 keep a packed line inside the 2.x output cap (Section 5.2.8).
- The coverage figures changed against the v3.0 notes (20,237 reachable and 6,412 unreachable); the v3.2 report has the figures in
  the table. I take the report.
- The v3.2 wall time (4,099 s) is longer than v3.1's (3,390 s) because the coverage step on its own is 3,079 s on the critical path
  [run_all log].
- The v3.2 release changed no output. RT9 compared about 900,000 glyph streams and 693,660 per-op cuts per font with v3.1 and
  found no difference (Section 5.2.16).

Earlier releases follow as history. The tables below were not recomputed.

### 5.3.2 Results at v2.0 (D54, `5d98de4`)

All counts are for the v2.0 release (main `5d98de4`, D54; reports from the orchestrator's full run of `sh tests/run_all.sh`, ALL GREEN in 2,415 s). "Report" files are
in `glyphcalc/tests/reports/`. Machine: one Mac (the report does not record the macOS version), uharfbuzz with HarfBuzz 15.0.0 in process, `hb-shape` 14.2.1,
Chrome 159, Firefox 151, WebKit through `WKWebView`. Real Safari was run on the release build (the v2.0 report records no Safari version). Results
from the 80d0e45 build are labelled. The release fonts (Version 2.000, `SOURCE_DATE_EPOCH=1798000000`) differ from the tested fonts only in the head and name tables.

| Check | Regular | Strict | Source |
|---|---|---|---|
| Structural invariants (checks, TTF and decoded WOFF2, all three fonts) | 288 / 288 | (same run) | invariants.json |
| HarfBuzz suites, all cases, every shaping asserted abort-free | 290,447 / 290,447, 0 aborts | 290,476 / 290,476, 0 aborts | harfbuzz-{Regular,Strict}.json (`total_cases`) |
| of which: exhaustive over the bounded sub-domain (5.2.4); exhaustive chains | 224,700; 10,431 | 224,700; 10,431 | same, `suites.exhaustive`, `suites.exhaustive-chain` |
| of which: random 4 x 3,000, length pairs 10,425, max-length 60, edge 776, RT1 153, RT4 185, RT5 110, multi 1,000, guard 9,000, text 1,000, noise 3,000, sign-context 3,000 | all pass | all pass, plus 44 strict-split lines | same |
| of which: chain 3,000, chain-short 3,000, chain-edge 77 (Strict 62), answer-guard 3,000 | all pass | all pass | same |
| of which: `hb-shape` 14.2.1 sample, `ss01` bead lines, feature variants | 2,500 + 3,000 + 30 | 2,500 + 3,000 + 30 | same |
| CoreText: oracle match; glyph streams identical to HarfBuzz | 3,163 / 3,163; 3,154 / 3,154 | 3,163 / 3,163; 3,154 / 3,154 | coretext-{Regular,Strict}.json |
| CoreText worst growth (limit 64x, cap 128x) | 48.25x (`1+1=`, 193 glyphs) | 38.8x (`=1+1=`, 194 glyphs) | same |
| Outline decoder, full fonts | 15,586 / 15,586 | 15,615 / 15,615 | outline-decoder.json |
| Outline decoder, subset copies (pyftsubset, hb-subset) | 209 / 209 each | 209 / 209 each | same |
| Forced-abort sweep, uharfbuzz 15.0 (5.2.7): aborted shapings | 4,115 | 4,102 | abort-safety-*.json |
| ... CORRECT / NO_RESULT / PARTIAL / PENDING / WRONG | 146 / 3,949 / 20 / 0 / **0** | 131 / 3,953 / 18 / 0 / **0** | same |
| ... verdict | fail-closed | fail-closed | same |
| Positive control (v1 font): same sweep | 6,016 / 14,830 / 0 / 0 / **790** of 21,636, UNSAFE | | abort-safety-v1-control.json |
| Real-engine abort sweeps, 2.6.4 / 3.4.0 / 8.0.0 / 11.0.0 (each): aborted shapings; CORRECT / NO_RESULT / PARTIAL / PENDING / WRONG | 4,310; 120 / 3,928 / 262 / 0 / **0** | 4,554; 73 / 4,219 / 262 / 0 / **0** | abort-engines.json |
| ... 14.2.1 | 22,917; 2,966 / 17,610 / 2,341 / 0 / **0** | 24,220; 3,234 / 18,645 / 2,341 / 0 / **0** | same |
| ... 15.2.0 | 27,861; 1,158 / 16,500 / 0 / 10,203 / **0** | 29,107; 855 / 16,975 / 0 / 11,277 / **0** | same |
| ... total, 12 sweeps (6 versions x 2 fonts) | 139,561 budget-cut shapings, 0 WRONG (141,092 at the pre-D54 RC) | | same |
| Negative control: pre-D50 font on 15.2.0 | 5,948 WRONG of 21,164 | | abort-engines-control.json |
| Coverage: mappings defined; observed; proven unreachable; reachable coverage | 16,696; 13,611 (81.52%); 3,085; 13,611 / 13,611 = 100% | same | coverage-*.json |
| Coverage: lines traced, wrong, aborted | 92,256, 0, 0 | 92,285, 0, 0 | same |
| Version matrix: runs passing (6 versions, 2 fonts) | 6 / 6 | 6 / 6 | hb-versions.json (verdict PASS) |
| ... correctness per version | 5,000 / 5,000, 0 aborts | 5,044 / 5,044, 0 aborts | same |
| ... packed lines per version (172) | 2.6.4: 170 correct + 2 `blank_over_hb2_buffer_cap`; others 172 / 172 | same | same |
| ... sanitizer use, worst (2.6.4, 8x formula) | 8.12% | 8.125% | same |
| ... sanitizer use, 3.4.0 / 8.0.0 to 14.2.1 / 15.2.0 | 4.785 / 3.518 / 3.525% | 4.796 / 3.525 / 3.532% | same |
| ... Arabic-script lines (183), 3.4.0 to 15.2.0 | all correct | 10 correct, 173 no result, 0 wrong | same |
| ... Arabic-script lines on 2.6.4 | 173 no result, **10 WRONG** (known limit) | 10 correct, 173 no result, 0 wrong | same |
| Sanitizer headroom (subtable cap, 5.2.9) | 3.9% (25 walks fit) | 3.92% (25 walks fit) | sanitizer_budget*.json |
| Chrome, width rows passed (one test page, not split by font) | 97 / 97 | | browsers.json |
| Firefox, width rows passed | 95 / 95 | | same |
| WebKit, width rows passed | 86 / 86 | | same |
| Real Safari (release build; version not recorded at v2.0) | 86 / 86 | | D54 |
| PDF text layer, each of Chrome, WebKit, Firefox (5.2.10) | 26 / 26 | 17 / 17 | pdf-text.json |
| Chrome live typing: genuine cases / control cases failing | 82 pass, 0 genuine failures; 32 control failures (GLUE removed) | | live-typing.json |

The DirectWrite row is absent on purpose: no data exists (Section 5.2.13).

Notes on reading the table.

- The headline 290,447 and 290,476 are the totals of everything the HarfBuzz test runs, not only the exhaustive suites.
  The exhaustive suite is 224,700 for each font and the exhaustive chain suite 10,431. At 80d0e45 (D43) the totals were
  267,574 and 267,618; where an older document says "exhaustive Regular 267,574 / 267,574" [D43], the exhaustive part was
  224,700 of it.
- The version-matrix verdict PASS includes ten lines that are classified WRONG in Regular on HarfBuzz 2.6.4. They are
  expressions typed **backwards** after right-to-left-script text (`=99+21` reaches the font as `12+99=` and shows
  `111=99+21`). They are counted as `reversed_wrong_known_limit` and are not a failure of the run, by design of the
  test [D41]. The matrix requires 0 WRONG on 2.8 and later and 0 WRONG for Strict on every version. They are a
  documented platform limit of Regular on HarfBuzz 2.7 and older, which no browser ships. The README states it; this
  chapter should not summarise the matrix as "0 wrong everywhere". The two blank packed lines on 2.6.4 are accepted
  as a fail-closed platform limit [D52], and the matrix PASS includes them.
- The abort sweeps count aborted shapings, and their sizes are not comparable between rows: the uharfbuzz sweep samples
  burner counts per lookup, the real-engine sweeps place the abort by each version's own accounting (all ops in SEAL and
  REVEAL, 24 samples elsewhere). The number that carries the claim is WRONG = 0, together with the two negative
  controls that show the harness can produce WRONG. A pending block counts as no result.
- Counts of packed lines and the Arabic family are per run (one font on one version), not per font over all versions.
- The 481,283 per-op cuts of RT5-B (0 WRONG on 14.2.1 and 15.2.0) and the other RT5 figures are in Section 5.2.15. They are
  not in a report file of `glyphcalc/tests/reports/`.
- D43 records further figures that no report file in the tree contains (80d0e45, D43): HarfBuzz 2.6.4 nested calls per
  character (`1×1=` 19.5%, `512*512=` 12.3%, 20 by 20 6.1%, worst line `17/5=` 23.1%), a HarfBuzz 14.2.1 ops peak of
  42.2% of its budget, and a maximum growth of 21.9x for multiplication. Those come from sub-agent runs recorded in the
  decision log and `research/v2-multiply.md`. I cite them as D43 values, not as RC values or report values.

### 5.3.3 The v3.0 release candidate (v3-rc at `8f0acb4`)

The figures in this section are from the orchestrator's `sh tests/run_all.sh --no-safari --parallel` on the merged
`v3-rc`: ALL GREEN, 0 SKIPPED. The parallel run takes about 20 minutes (46 sequentially); the 19 reports are identical in
both modes, and `compare_reports` is an ALL-GREEN gate. The six fonts rebuild byte-identically. This run skipped real Safari; the release candidate's later full run with real
Safari was ALL GREEN, 0 SKIPPED [D61]. No DirectWrite data exists. The earlier tables of this section are for v2.1 and v2.0.

| Check | Regular | Strict | Source |
|---|---|---|---|
| Structural invariants (all three fonts) | 390 / 390 | (same run) | invariants.json |
| HarfBuzz suites, every shaping abort-free | 471,949 / 471,949 | 471,994 / 471,994 | harfbuzz-{Regular,Strict}.json |
| of which `div`, `div-decimal`, `grid-merge` | 3,000, 20,920, 6 | same | same |
| CoreText cases; glyph streams equal to HarfBuzz | 3,580; 3,571 | 3,580; 3,571 | coretext-{Regular,Strict}.json |
| CoreText worst growth | 59.6 times | 49.83 times | same |
| Forced aborts, uharfbuzz 15.0 | 0 WRONG of 16,714 | 0 WRONG of 16,660 | abort-safety-{Regular,Strict}.json |
| Real-engine sweeps (6 versions, plain and `ss02`) | 378,122 cut shapings in all, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK; pending blocks only on 15.2.0 | same | abort-engines.json |
| Reachable coverage | 20,237 / 20,237 (6,412 argued unreachable) | same | coverage-{Regular,Strict}.json |
| Outline decoder | 61,219 cases, 0 failures | 61,256, 0 failures | outline-decoder.json |
| Version matrix, six versions | PASS; packed lines 172 / 172 on every version | same | hb-versions.json |
| Sanitizer | 8 full walks fit; 2,042 / 2,045 of 2,048 subtables | | sanitizer_budget.json |
| Browsers (in-page) | Chrome 114, Firefox 112, WebKit 103, all passing | | browsers.json |
| PDF text layer (each of three) | 31 / 31 | 21 / 21 | pdf-text.json |
| Live typing in Chrome | 0 failures; the negative control (media rules deleted) fails 12 of 12 | | live-typing.json |

The sanitizer margin is the tight point. The full walk uses 2,042 of the 2,048 subtables that eight walks fit in, so one
more grid or tier lookup would need a new plan (a larger walk count is not available on HarfBuzz 2.6.4). Coverage grew
because the new lookups add reachable mappings; the unreachable count was derived again with the tier-aware column model.

**Red-team rounds on v3.** RT6-A attacked the tiers (315,863 per-op cuts on six engines, 0 WRONG, tiers equal to v2.1),
RT6-B the division grid (770,969 cuts, 155,000 independently checked lines, 0 WRONG), and RT7 the release candidate
(about 820,000 cuts, 128,000 output-cap stops, 209,000 fuzz lines for the `=?` mark: 0 MISLEADING and 0 FALSE_MARK).
They found, in Regular, wrong-looking numbers of the same kind as RT4 and RT5 found: a combining keycap inside an operand
(fixed in v3.0) and host run splits (documented); and, new in RT7, hidden default-ignorable characters (TAG characters
U+E0020 to U+E007F, Mongolian free variation selectors) inside an expression, which act as an invisible boundary inside one
HarfBuzz run and give a wrong number on every HarfBuzz version. That one predates v3; it was fixed in v3.0 by mapping the 100 code points to one inert glyph (cf56b47; D60). RT7
also found one new v3 issue: after a host run split, a `=?` can stand beside a written answer (F5, FALSE_MARK, host split
only). The README's host rules were wrong in places and are corrected in v3.0. Chapter 8 §8.7 lists all of them.

---

## 5.4 What the tests taught the tests

Several of the project's results are about the verification itself, and they bear on how much to trust the numbers
above.

1. **A pass can hide an abort** [D32]. The theory report's "50 by 50 multiply, 0 failures" ran aborted, and still printed
   correct digits, because the passes after the abort point were Type 8 and completed. Every harness now asserts
   `hb_shape_full` success and counts aborts separately. The claim was withdrawn.
2. **The test's own classification was too strict, then too loose** [D37]. The per-line classification flagged correct
   per-expression behaviour as UNSAFE; the per-expression classification fixed that, and the positive control keeps the
   fix honest (790 WRONG would not appear if the classifier accepted everything).
3. **The version matrix found nothing the first time, and the probe found a defect** [D38]. The matrix of 12 runs was
   green, and a hand-written probe of packed lines on 2.6.4 failed. The probe became a family of the matrix. A suite
   is only a list of the questions someone thought to ask.
4. **The oracle and the font can share a policy gap** [D42], Section 5.2.3. The gap was found by a differently
   constructed suite, not by more cases of the same kind.
5. **The builder reported "fully green" while reading old stats** [HANDOFF §4]. The handoff therefore requires a
   re-run and a spot check with `hb-shape`; D35 and D43 record that the orchestrator re-ran `run_all.sh` and spot-checked
   after a merge.
6. **A passing abort sweep depended on one engine version** [D48, D51]. The forced-abort sweep was green and had a
   positive control, and it still missed that HarfBuzz 15.2 stops Type 8 passes after an abort, because it ran on
   uharfbuzz 15.0 only. The first red-team round found it, and the evidence is 5,094 WRONG of 19,801 on 15.2.0 before
   the fix and 0 after. The abort sweep now also runs on the real engines (Section 5.2.7).
7. **A test step can be skipped without anyone noticing** [D51]. The orchestrator's re-run of D51 reported ALL GREEN
   while `test_abort_engines` had not run, because `run_all.sh` listed three probe locations with `ls` and the command
   failed when one did not exist. The step now counts matches, and D53 records that it ran.
8. **The oracle gap came back with the new syntax** [RT5-A]. Each of the seven RT5-A findings has the font equal to the
   oracle, so a green suite could not show them. The fuzz against `Decimal` checks the arithmetic of the chains
   independently of the oracle, and it does not check the policy.

---

## 5.5 Threats to validity

What the evidence does not show. These are ordered roughly by how much a reader could be misled.

**1. DirectWrite is untested.** No data exists for any Windows text stack, nor for Android. "Works in unmodified browsers"
(contribution 3) is established for Chrome, Firefox and WebKit on macOS, and for HarfBuzz and CoreText directly. Chrome and
Firefox on Windows use HarfBuzz, so the Windows browsers are probably covered, and that is an inference. Native Windows apps,
Word included, are an open question [research/02 §6; D15; Chapter 6, Section 6.1 row 26]. The multiplication grid and
the chain passes (backtracks up to 175 glyphs) add to the questions (Section 5.2.13). **Status at v3.2: DirectWrite has still not been run** (Section 5.2.13).

**2. Safari is one version.** Real Safari 17.6 passed 103 / 103 on the v3.2 release build (86 / 86 at v2.0). The other
evidence for Apple's engines is WebKit through `WKWebView` (103 / 103) and CoreText (3,580 / 3,580) [report: browsers.json,
coretext-*.json]. Safari 17.6 is one version, and the host is one macOS, whose version no report records; newer
CoreText may differ. RT8-k3 ran WebKit 26 through Playwright and found a layout gap that Safari 17.6's rows do not show
(Chapter 6, Section 6.11.6).

**3. The browser checks are width checks.** A width row cannot tell digits apart (Section 5.2.10). The v2.0 page had
97 rows. Six were look-only (no automatic check). WebKit's counted rows plus its known rows gave 89, so two more rows were
not counted there: the two rows of check type `width-not-webkit`, which the page code skips in WebKit
(97 - 6 - 2 = 89). The v3.2 page has 114 rows (Section 5.2.10); I did not recount its look-only rows. Live typing is Chrome only. The test page always sets `word-break: keep-all`, so the suite cannot
see WebKit's per-piece box width after an ASCII `-`, which RT5-B found to be off by several cells for chain lines [RT5-B,
B3].

**4. The oracle shares the author's policy and constants.** Section 5.2.3. The oracle can show that the font does what the
policy says, not that the policy is right. D42 is a case where both were wrong together. The same risk applies to the
syntax extensions of D52 and D53 (decimals, a signed first operand, chains), where each new rule is a new place for the
oracle and the font to share an error. What the chain oracle shares with the font: the grammar decisions of D52 (M = 4,
F = 8, W = 160, who may carry a sign, the hyphen guard, the scale of the result, the answer guards), the constants
module, and the human who wrote both. What it does not share: the mechanism. The oracle is a left-to-right text scan with
integer arithmetic (`chain_result`), the font a cascade of substitution passes. The arithmetic of the chains has one
check independent of the oracle: RT5-A compared random signed decimal chains of 2 to 4 operands with Python's `Decimal`
and found 0 wrong in 8,994 shapings [RT5-A], and this is an independent check only of the arithmetic and not of the
guards. The policy has had its own independent probes: RT5-A's 163 hand-written lines and 150,000 structured random
lines agreed with the oracle everywhere, and still found seven cases where the policy reads badly (R5-A1 to R5-A7). The
`exhaustive-chain`, `chain-edge` and `answer-guard` suites test the font against the oracle and so carry no independence
from it. D54 changed the policy again, and the oracle with it.

**5. "Exhaustive" is exhaustive over small operands.** 224,700 cases per font cover operands of 1 to 2 digits (and 3 by 1 or
3 by 2 for the multiplier), and 10,431 `exhaustive-chain` cases cover small decimal chains. The 160-digit sums with 8
fraction digits and four operands, and the 20 by 20 products, are covered by random sampling, the maximum-length
suite and the length-pair coverage. Random operands reach long carry chains only by chance. The maximum-length suite and the edge suite add
deliberate cases at the boundary widths. Correctness at large widths is
supported by the structure of the argument (Chapter 4) and by the length-pair, maximum-length and random suites, not
by enumeration.

**6. Coverage rests on a reachability argument and a corpus.** At v3.2, 20,696 of 27,102 defined mappings are observed
(76.36%) and the other 6,406 are listed as unreachable, each with a reason (Section 5.2.12); reachable coverage is
20,696 / 20,696 in both fonts [report: coverage-*.json]. (At v2.0: 13,611 of 16,696, 3,085 unreachable [D54].) Two limits remain. First, the unreachability reasons are
arguments, checked by simulation and by the test failing if an "unreachable" mapping is ever observed, not
machine-checked proofs; at D44 MUL_CSA's 1,350 rest on the row induction (carry-in ≤ 9 + a), and the unreachable set (3,085 at v2.0, 6,406 at v3.2) includes the
column model of the chain passes, which is CONSTRUCTED (Section 5.2.12). Second, observing every
mapping is not observing every combination of mappings, and at D44 the result depended on the default corpus size: a
much smaller corpus failed the test [D44]. That dependence was not re-tested for the chain model.

**7. The abort sweeps sample abort points.** The 80d0e45 sweep covered 600 burner counts above the largest abort-free
count for each of 26 lines and was found to spend most of its aborts before GLUE (D45); since D47 the sweep reaches every
op-charging lookup by a per-lookup threshold, with at most 32 samples per lookup. Many lookups therefore have a few samples, not
every abort point. The uharfbuzz sweep forces aborts through the HarfBuzz 12.0 or later budget (HarfBuzz 15.0 in
process) only. The real-engine sweeps (Section 5.2.7) cover every op in SEAL and REVEAL and 24 samples in every other
lookup, on six versions; the report's `full` flag is false. Per-op cut sweeps were done by the red teams: RT5-B on 12 lines on 14.2.1 and 15.2.0 (481,283 cuts by the sum of its
table), RT6-A (315,863), RT6-B (770,969), RT7 (about 820,000), RT8 (323,198 on four engines) and RT9 (693,660 per font on five
versions), all 0 WRONG [D51; RT5-B; D60; D62; D63]. None of them is a sweep at every op of every line on all six versions. Behaviour before 12.0,
where a refused nested call is silent and no flag is set, is also covered by the packed lines on 2.6.4 (Section 5.2.8).
CoreText's growth cap is checked as a ratio on the worst input, not by forcing it, and the LCD font has no abort sweep.
No other abort mechanism (HarfBuzz buffer cap overflow, 2.x output cap) is forced; the 2.x cap is documented as
whole-line blank, "never wrong", from probes and from the `blank_over_hb2_buffer_cap` outcome [D38 correction; D52].

**8. Version coverage is six builds.** 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0. Versions between them (2.8 to 3.3, 4 to 7, 9 and 10,
12 to 14.1, 15.0 and 15.1) are inferred from the code reading of research/01, not run, with one exception: D51 read the
14.2.1 and 15.2.0 sources for the abort semantics. In-process shaping is 15.0.0 and the CLI is 14.2.1. The Chromium, Firefox and WebKit builds each contain their own HarfBuzz or CoreText; only the major browsers
tested above are covered. Chrome's experimental HarfRust shaper was observed once, not run in the suite (Chapter 6, row 7).

**9. Timing is noisy.** The median times in Section 5.2.14 come from a Mac that other processes were also using, and
the README notes that a run on a different load does not compare with another (its v1 versus v2 figures differ by up
to a factor of 2 with load). D53 and the suite give `12+30=` as 238 and 263.6 µs. Nothing in the verification depends on timing, but any statement of speed in the thesis must
carry that caveat.

**10. Canary and OTS leave no artefacts.** Their results are visible only as a step of `run_all.sh` passing; the reports
directory has no file for them.

**11. Invariants are checked structurally, not semantically.** `test_invariants.py` checks 399 structural facts at v3.2 (288 at v2.0) (Section
5.1.6) and closes the three gaps that D43 listed. A check that a wildcard class has at most 1 or 2 glyph-ID ranges is a
bound, not a measurement of cost, and a bound can be wrong: D45 found that `@WILD_READ` occupied 3 ranges where the
documentation said "one or two". The sanitizer percentage (10.99% worst at v3.2, 8.12% at v2.0; limit 25%) remains the guard that the
structure is cheap. The GDEF check compares the classes with an independent name-pattern derivation, which is still
derived from the same naming scheme as the generator.

**12. The shared machine and the single author.** All runs are on one Mac. The tests were largely written and the suite run by
agents under one orchestrator, and the orchestrator re-ran and spot-checked after merges [D35, D43]. That is a process
safeguard, not independent replication. No one outside the project has run the suite.

**13. LCD is lightly tested.** The LCD font is covered by the canary and by `test_invariants.py`, which checks that its
GSUB, GDEF and cmap are byte-identical to Regular's and that it has the build's COLR layers [D45]. No suite shapes
with it, and it has no abort sweep. Its COLR result glyphs (14 at v2.0, 33 at v3.2) are not otherwise checked.

**14. The chapter's method sections describe v2.0, and the counts are v3.2.** Sections 5.1 and 5.2 keep their v2.0 wording and add
v3.2 paragraphs; where a table of those sections has a v2.0 figure only, the v3.2 figure is in Section 5.3.1. Two policy
facts from the v2 RC no longer apply: the RT5 findings were fixed in D54, and `÷` is no longer by one digit only (v3.2 divides
by up to three digits; a longer divisor shows a bare `=`) [docs/releases/v3.1.md; RT8-k3 K3]. Known limits that remain at v3.2:
host run splits (Chapter 6, Section 6.4), a divisor of four or more digits, a decimal with more than 8 fraction digits cut at
8, no precedence or brackets, fewer long divisions per line on HarfBuzz 2.x, a worst op share on 14.2.1 of about 29% and a
sanitizer margin of 58 subtables [docs/releases/v3.2.md, Known limits]. No red team has run on a build after v3.2, and the
thesis does not claim one.

**15. The proof covers a small part of the font.** Section 5.6: `+` and `-` on a bare line, operands up to 8 digits, relative to a
model of HarfBuzz 15.0, for shapings that complete. The long-tier rods of the v3 engine are not reached by any proved shape
at n up to 8 (Section 5.6.2).

---

## 5.6 Formal verification

Testing establishes the absence of known failures over sampled inputs. The structure of the program offers a stronger
route. Each fixed font computes a rational function (a finite composition of finite-state transducer passes, Chapter 3),
and **equivalence of rational transductions is decidable** [RT3-10; research/05 Corollary 2c]. A reference transducer for
the policy (the oracle written as a transducer on a bounded width) could be compared against the composed GSUB passes.
Two obstacles are known and are why this has not been done:

- the width is large (a 169-rod frame and backtracks of up to 175 glyphs), so the state space of the composed transducer is large,
  and an explicit product construction is not obviously feasible. A proof by induction over columns plus local rule checks
  is the roadmap form of the argument (RT3-9, HANDOFF §3)
- the passes have view semantics (`IgnoreLigatures`, `IgnoreMarks`) and output-visible context, which must be
  modelled exactly as in Chapter 3

The explicit product construction is still future work, and it cannot scale: Section 5.6.1 shows that one automaton
for the cascade needs at least 10^W states. For + and − on a bare line, a different route has since produced a
proof relative to a model of HarfBuzz (Section 5.6.1). No other claim in this chapter depends on it. Outside that
slice, the tests should be read as strong, structured, differential testing with a positive control, and not as a
proof.

### 5.6.1 Formal verification of the + / − engine (v3 §2.4)

Labels: **PROVEN** means established for every input of the stated set by a decision procedure or a short argument,
and for a font always *relative to the model below*. **MEASURED** means observed on the stated runs. **ARGUED** means
reasoned, not machine-checked. Source: [research/v3-proof.md; independent review research/v3-proof-review.md;
draft D59].

We also asked whether "tested" can be strengthened to "proven" for the adder. GSUB application under HarfBuzz was
modelled as an interpreter for the compiled tables. Its semantics are the ones the construction relies on (Chapter 3):
Type 8 lookahead reads glyphs already rewritten in the same pass, Type 6 backtrack reads the output buffer, glyphs are
skipped by GDEF class under the lookup flags, and lookups nest. Only the lookups that rlig can reach are read; any
other lookup raises if it is ever applied.

- **MEASURED.** The interpreter agreed glyph for glyph with uharfbuzz (HarfBuzz 15.0) on about 16 million final
  buffers and on all 161,000 per-lookup intermediate buffers compared, with 0 disagreements and 0 aborts. On the
  W = 3 test build, 39 of the 45 shapes were checked exhaustively; the 6 overflow shapes with 10⁷ inputs each were
  sampled. The v2.1 font was validated separately, by the author and by the review.
- **Method.** The font's 23 rlig lookups were then run *symbolically*: every digit is a variable, and every buffer
  cell is a set of glyphs guarded by multi-valued decision diagrams ordered by digit column. Comparing the result
  with exact integer arithmetic is then a canonical-form identity, and the prover asserts that every assignment
  reaches the comparison (each cell's guards partition its path).
- **PROVEN, relative to the model, for shapings that complete, through the display map.** For every bare line
  `A op B =`, with op one of `+`, `-` and U+2212 and A and B each of 1 to 8 ASCII digits (leading zeros allowed),
  the shipped v2.0 and v2.1 fonts display the line followed by exactly `str(int(A) op int(B))`: 3.7 × 10¹⁶ lines per
  font. On test builds of the same generator with integer frame W = 8, the same holds for every operand of up to
  8 digits (7 × 10¹⁷ lines, about 80 to 100 CPU-seconds), and a line with exactly one operand of 9 digits and the other
  of at most 8 displays unchanged. Short signed decimal chains are proven at small widths only, and there the set of shapes that compute
  is taken from the oracle.
- **MEASURED.** Planted defects in the font, in the engine model, in the specification and in the checker were all
  refuted with concrete counterexamples (8 in the author's check, 7 more in the review). On every shape small enough
  to enumerate, the review found the prover's counterexample counts equal to brute force.
- **PROVEN.** A single automaton for the whole cascade would need at least 10^W states, by a Myhill–Nerode argument.
- **MEASURED.** Column-ordered symbolic simulation avoids this blow-up: every shape stayed on one path, and the
  cost grew polynomially in W in our runs (W = 3 to 16). That is a trend, not a bound.

The proof is relative to the model, which is validated by testing, not proven, and to shapings that complete, since
operation budgets are not modelled. It covers neither multiplication and division, nor text around an expression,
nor budget aborts, nor other HarfBuzz versions, CoreText or DirectWrite. Those remain tested properties
(Sections 5.2 to 5.5). An independent review found the proof SOUND WITH CAVEATS and no soundness hole. Its two code
findings, a loader that could not read v2.1 and a partition invariant that was relied on but not checked, are fixed.

**Re-run on v3.0 (D59 re-run, `research/v3-proof.md` sections 12 to 14).** The model now loads the tiered pipeline
and the 48 `rlig` lookups of the grid; `=?` is shown as `=` plus a mark, so a mark left next to a result breaks the
property. The shipped v3.0 Regular font is PROVEN at n = 3 and n = 8 for + and −, and the model validates against
uharfbuzz at n = 3 (0 disagreements; 3,696,300 shapings and 96,000 per-lookup snapshots with the grid). The long tier
is proven only on small frames (W = 3 with W1 = 1 and 2), where both tiers work; the step to W = 160 is ARGUED, not
proven. The division grid is in the model at n = 3 for the display and for the absence of a left-over mark, and its
arithmetic is tested, not proven. Mutation checks (removing REVEAL_EQ refutes 27 of 27 shapes) behave as expected.

### 5.6.2 The proof of + and -: method, validation and regressions (D59)

This section collects what the proof does and does not rest on, and its re-runs on v3.0, v3.1 and v3.2. Labels are those of
Section 5.6.1. Sources: [research/v3-proof.md, sections cited as P*n*; research/v3-proof-review.md, R*n*; D59].

**What is proven.** For every bare line `A op B =` with `op` one of `+`, `-` and U+2212 and A and B of 1 to n ASCII digits, leading
zeros allowed, the `rlig` lookups give a line that displays `A op B =` followed by `str(int(A) op int(B))`. The statement is relative
to (i) a model of HarfBuzz 15.0.0 GSUB application, an interpreter over the compiled tables, (ii) shapings that complete, with no
budget abort, and (iii) reading the shaped glyphs through the build's display map [P0, P1]. The shipped v2.0 and v2.1 fonts are
proven for n = 3 (27 shapes, 3.70 x 10⁶ inputs) and n = 8 (192 shapes, 3.70 x 10¹⁶). Test builds of the same generator with
integer frame W = 3, 4, 5 and 8 are proven for every operand up to W digits (45, 72, 105 and 240 shapes; at W = 8, 7.04 x 10¹⁷
inputs), and W = 16 for two 16-digit operands (3 shapes, 3.0 x 10³²). On test builds, a line with exactly one operand of W + 1
digits is proven to be left unchanged [P1].

**Method.** The interpreter (`gsub_model.py`) runs the `rlig` lookups on symbolic input: forward passes of Types 1, 2, 3 and 6, Type 8
in place from right to left, Extension wrappers, and the lookup flags `IgnoreLigatures` and `IgnoreMarks`. Lookups that `rlig`
cannot reach are loaded as stubs that raise if applied [P3]. A buffer cell is a map from glyph to a guard, and a guard is a
reduced, ordered, hash-consed multi-valued decision diagram (MDD, 10-way, about 300 lines of code), so that "unsatisfiable"
is "the node is FALSE" [P2, P4]. The variables are ordered column by column from the units digit (a0, b0, a1, b1, ...), the order
of the carry. The largest single-cell diagram has 441 nodes at W = 3, 699 at W = 4, 952 at W = 5, 1,711 at W = 8 and 3,735 at
W = 16 [P8]. The specification is built as MDDs by ripple carry (or borrow), the final buffer is partitioned by displayed length,
and in each class a length mismatch and a character mismatch must both be unsatisfiable [P2].

**Path partition.** If a decision changes the length of the output, the symbolic run splits into paths. In every proof run
there was exactly one path per shape (the layout depends on the shape only). The code that splits paths is exercised only by a
unit test (`test_path_split.py`, 1,100 lines of 2 or 3 digits, split into 4 and 8 paths, agreeing with uharfbuzz) [P2, R1.9].
After the review, `prove_shape` also asserts that the guards of the cells of the final buffer are pairwise disjoint and cover
the path guard; a violation counts as REFUTED. Every run had 0 broken cells [P4.5, P1, R1.4].

**Model validation (MEASURED).** The model is validated against uharfbuzz, not proven. For the v2.0 fonts it agreed on
15,936,438 final buffers and on 161,000 per-lookup snapshots (7,000 lines times 23 lookups), with 0 disagreements and 0 aborts;
the v2.1 font added 3,757,866 lines and 57,500 snapshots [P3, P9]. On the W = 3 build 39 of the 45 shapes were checked
exhaustively, and the 6 overflow shapes of 10⁷ inputs each were sampled (20,002 lines each). The review re-ran the validation
with a new seed (91919: 10,416,312 lines, 23,000 snapshots) and with an independent checker written from scratch (16,312 lines on
each of v2.0 and v2.1; when given a wrong oracle it failed on all 16,312), 0 mismatches [R3].

**Mutation checks (MEASURED).** To show that a green proof can turn red, the author planted 7 defects at W = 3, n = 2 (24 shapes):
3 in the font (NORMALIZE showing digit 6 for a sum of 7; RIPPLE giving 4 for 5; FETCH_2 one glyph too close), 3 in the engine
model (Type 8 lookahead as a pre-pass; lookup flags ignored; Type 6 backtrack reading the input) and 1 in the specification
(`+` as A + B + 1). All 7 were refuted with confirmed counterexamples, and the unmutated control was proven (with the control, the source's
"8 of 8"). A ninth mutant, in
the checker (one cell loses a glyph guard), is caught only by the partition assertion [P5]. The review added 7 narrower
mutants (RIPPLE entry, FETCH_2 entry, NORMALIZE carry into the tens only, ZEROS lookahead short, SEAL 0 to 1, SEAL -7 to -8); all
were refuted, and on the 18 shapes small enough to enumerate the prover's counterexample counts equalled brute force [R5].
(The review's table lists six mutant rows and a control, the text says seven: one row is missing from the source.)

**Lower bound (PROVEN).** Any automaton that reads the displayed line left to right and accepts exactly the correct lines
`A+B=C` with at most W digits per operand needs at least 10^W states (a fooling set of the pairs `A+` and `0=` followed by
`str(int(A))`; the review corrected the suffix). That is about 10³ states at W = 3, 10⁸ at W = 8 and 10¹⁶⁰ at the shipped W = 160
[P2, R6 item 6]. Enumeration costs about 60 µs per shaping, about 4 minutes at W = 3 and, by the author's extrapolation, about
1.3 million CPU-years at W = 8 [P0, P2].

**Review verdict.** SOUND WITH CAVEATS, no soundness hole. Of nine issues, one was medium (the tool could not load the v2.1 font,
because of a Type 4 lookup under `ss02`) and is fixed with a loader that reads only the reachable lookups; the cell-partition
invariant was added as an assertion; the path-split code got its unit test; the others were wording [R7, D59].

**Regressions on the later fonts.**

| Release (font) | What was run | Result |
|---|---|---|
| v3.0, tiered rods (D56) | n = 3, n = 8 on the shipped release candidate; 29 `rlig` lookups; later 30 with `=?` and 48 with the K = 2 grid | PROVEN. n = 8: 192 shapes, 3.70 x 10¹⁶, 72 s wall; model agrees with uharfbuzz on 3,696,300 shapings and 58,000 to 96,000 per-lookup snapshots, 0 disagreements [P12 to P15] |
| v3.0, `=?` and grid | the `=?` mark is part of the specification, so a mark left beside a result breaks the property; the division grid is in the model for the display and for the absence of a left-over mark | PROVEN for `+` and `-` at n = 3 and 8; the arithmetic of division is tested, not proven [P13, P14] |
| v3.0, tiered small frames | W = 3 with W1 = 1 and 2, W = 8 with W1 = 3 and 4 (the long tier is reached by 42/45, 33/45, 213/240 and 192/240 shapes) | PROVEN. The shipped proof at n up to 8 reaches the long tier in 0 of 192 shapes [P12] |
| v3.1 candidate (K = 3, compaction; 164 lookups, 1,990 subtables) | n = 3 and 8 | PROVEN. n = 8 in 66.6 s; validation 0 disagreements; mutation 8 of 8 refuted; no change to the model [P16] |
| v3.1, shipped (unique glyph names) | the model could not at first match the new names and the run did not finish in 10 minutes; fixed by reading names from the glyph-ID map. n = 8 with overflow shapes on a copy with internal names restored (same GSUB bytes) | PROVEN, 240 shapes, 1,222 s wall on a loaded machine. On the shipped file itself, n = 3 without overflow is PROVEN [P17] |
| v3.2, shipped Regular (MD5 2061052a1086f9bce186dd34211144c9) | n = 8 | PROVEN, 192 shapes, 0 broken cells, 97.5 s, run on the shipped file; the W + 1 overflow shapes were not re-run (their lookups are byte-identical to v3.1) [P18; docs/releases/v3.2.md] |

The v3.2 line is from the proof file's §18 and the release notes. The per-lookup model validation was not repeated for v3.2. The reordering of D63 touches only the division lookups, and RT9 argues by a different method that it cannot change
the output (Section 5.2.16).

**ARGUED, not proven.** (a) Model fidelity at long buffers, with the 64-glyph input cap and budgets, is validated by testing [P4.1].
(b) The step from the small tiered frames to the shipped W = 160 long tier: the frames are different binaries from the same generator
with only (W, W1) changed [P12, caveat 2]. (c) Behaviour beyond n = 8 on the shipped font, and the overflow shapes at W = 160, are
tested, not proven [P1, P7]. (d) The cost is polynomial in W in our runs (about W^3.9 CPU for W = 4 to 8), which is a trend, not
a bound [P8].

**Not covered by the proof.** Multiplication and division (a lower bound for the middle digit of a product is known, Bryant 1991
[P7]); text around the expression and the guards of RT1 to RT5; chains and decimals beyond small shapes (their shape set was taken
from the oracle, which is circular [P6, R6 item 8], and they were not re-run after v2.1); budget aborts and fail-closed behaviour;
other HarfBuzz versions, CoreText and DirectWrite; the Strict and LCD fonts; rendering. These remain the tested properties of
Sections 5.2 to 5.5.

---

## 5.7 Summary

- The generator is Python to feature-file text to feaLib to fontTools post-processing, with every name and limit in one
  constants module. At v3.2 it produces three fonts of 4,126 glyphs and 164 lookups; Regular and Strict carry the evidence. The
  build is reproducible with `SOURCE_DATE_EPOCH` set (Section 5.2.17), and the tests read glyph IDs through a map the build
  writes (Section 5.2.18).
- Verification is layered: an independent oracle and hand-written cases, an independent outline decoder, HarfBuzz
  (in-process, CLI, six patched versions), CoreText with glyph-stream comparison, forced aborts with a positive
  control, browser width checks with real Safari and a live-typing test with a negative control, PDF text with a PostScript
  leg, coverage tracing, a canary, OTS and subsetting.
- At v3.2 the full run (`run_all.sh --parallel`, 22 steps, real Safari) is ALL GREEN. The suites report 0 failures and 0 aborts
  over 471,988 (Regular) and 472,033 (Strict) HarfBuzz cases, 0 wrong answers over 17,283 and 17,301 uharfbuzz forced aborts while
  the v1 control shows 1,096, 0 wrong over 382,889 budget-cut shapings in 24 real-engine sweeps (pending blocks only on 15.2.0),
  a PASS on the six-version matrix with packed lines 172 / 172 on every version, and all 20,696 reachable mappings observed
  (6,406 argued unreachable). Division at K = 3 passes 150,110 / 150,110, and every A / B with A and B in 0..999 passes
  2,000,000 / 2,000,000 (grid-b, outside the reports directory).
- Nine red-team rounds (RT1 to RT9) attacked the builds. From RT6 on, the only wrong-digit finding that needed no host run split
  was RT7 F1, which predates v3 and is fixed; the others are documented host rules (Section 5.2.16).
- For + and − on a bare line with operands of up to 8 digits, correctness is PROVEN on the shipped v2.0, v2.1, v3.0, v3.1 and v3.2
  fonts, relative to a HarfBuzz 15.0 model validated by testing and for shapings that complete (Section 5.6.2).
- The evidence does not cover DirectWrite (still not run), the 6,406 mappings argued unreachable (23.6% of the 27,102 defined
  mappings; my arithmetic), shared policy between oracle and font, large-width enumeration, or anything beyond n = 8 in the proof.
  Those are Section 5.5.

## 5.8 v4.0 verification (added after the v3.2 snapshot)

Sections 5.1 to 5.7 describe the v3.2 build and its totals. This section gives the v4.0 evidence (released 2026-12-26, tag `v4.0`, Version 4.000; D66 to D68). The
figures are from `docs/releases/v4.0.md` and the files it cites, and are MEASURED unless marked. The tested build is v4-rc cd0286c; the shipped fonts (v4-rc 08062e1) differ
from it only in the `head` and `name` tables (every table compared in all 3 styles; OTS × 3 and invariants-fast 423 / 423 re-run on them).

### 5.8.1 New and changed tools

- **Independent checkers (`research/artifacts/v4/check`).** `check4.py` (modes `mul-equal`, `div-equal`, `div-long`, `regression`), `cut4.py` (forced budget cuts on HarfBuzz
  2.6.4 to 15.2.0) and `long_div_oracle.py` (the decided display of A / B for a 4 to 20 digit divisor, pure Python). Each has negative controls that must fail
  (`--doctor swap38|dropcut|droplast|dupdigit`).
- **test_coverage 4.3 times faster.** The time went into `coverage_div.model_mappings`, which ran twice per run; it is now cached and split over `--jobs` (Regular, `--jobs 3`:
  5,091.8 s to 1,175.3 s, same output but the `seconds` line) [research/v4-infra.md].
- **`run_parallel.py` memory guard.** It re-reads free RAM every 2 s instead of once, which removes the one-step-at-a-time schedule of the v3.3 and v3.4 full runs.
- **Coverage models for the new lanes.** `coverage_mul_register.py` accounts for the register's 647,374 mappings (359,466 reachable, 287,908 claimed unreachable); `coverage_serial.py`
  does the same for the serial division.

### 5.8.2 Results on the merged build

| Check | Result |
|---|---|
| test_invariants | 426 / 426, with the sanitizer at 7 extra full walks (Section 6.12.3) |
| test_harfbuzz `--exhaustive` | Regular 471,988 / 471,988; Strict 472,033 / 472,033; 0 aborts |
| check4 `mul-equal` and `regression` | PASS, both styles: 4,316,341 lines, 0 differ from v3.4, 0 wrong |
| check4 `div-equal` | PASS, both styles: about 2.12 million lines per style, 0 differ, 0 wrong |
| check4 `div-long` | PASS, both styles, plain and `ss02`: 104,132 lines, 0 differ, 0 wrong, 0 none |
| test_coverage | PASS in both styles: Regular 188,911 lines and Strict 188,940, 0 wrong, 0 aborted, reachable 1,628,322 / 1,628,322, 803,023 proven unreachable, 0 reachability failures (41 and 42 min) |
| cut4, 5 HarfBuzz builds, plain and `ss02` | Regular 277,930 cuts, Strict 280,065: 0 WRONG, 0 MISLEADING, 0 FALSE_MARK, 0 pending before 15.2 |
| abort safety (uharfbuzz burners, D33) | FAIL-CLOSED in both styles: Regular 9,825 aborted shapings (correct 299, no result 9,461, partial 65, pending 0), Strict 9,731; the v1 control is UNSAFE (1,096 WRONG of 26,444), as it must be |
| abort engines (D50) | 24 version × font sweeps, 1,079,166 budget-cut shapings, WRONG 0, pending 0 on every version before 15.2; the pre-D50 control is detected (6,198 WRONG on 15.2). The sweep took 77 min, mostly from saving 368 prefix copies per style serially (367 `rlig` lookups against 48 in v3.4) |
| six-version matrix | 12 / 12 PASS (2.6.4 to 15.2.0, both styles) |
| CoreText | Regular 3,583 / 3,583 (worst growth 18.4 times) and Strict 3,583 / 3,583 (15.5 times), glyph streams identical to HarfBuzz |
| `+` and `−` proof | PROVEN on the tested Regular (md5 7b6e5515104181a9a7fda326c5bb50d7): width 8, no overflow shapes, 192 shapes, 0 broken cell partitions, 81.8 s; the shipped Regular (md5 49c3d9963b39e6272479339a9916cf20) differs from it only in `head` and `name`. The proof's scope is unchanged (Section 5.6) |
| PDF text layer | PASS (Chrome and Firefox, PDFKit and PostScript) |
| Chrome live typing | 0 genuine failures; the bare-editor control detects the bug |
| Browsers, width checks | Chrome 114 / 114, Firefox 112 / 112, WebKit 103 / 103, Safari 103 / 103 (on the shipped fonts), with the same 9 known engine-limitation rows as v3.4 |
| full suite | PASS: every step of the run_all set, plus check4 in all modes, cut4, abort engines, the proof and Safari |

### 5.8.3 Red team RT12

RT12 (`research/RT12-v4.md`, branch `rt12-v4`) attacked the register in phase 1 and the combined build in phase 2. Verdict: **SHIP on correctness** (MEASURED).

- Division by 4 to 20 digits: 62,295 pure lines × 3 styles × plain and `ss02`, 50,018 context lines and 50,000 fuzz lines, 0 unexplained mismatches against the oracle and against
  independent arithmetic.
- Division by 1 to 3 digits: 334,000 lines (Regular and Strict, plain and `ss02`) identical to v3.4 and to the oracle.
- Forced cuts on the division corpus: 281,878, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK. Real HarfBuzz builds 2.6.4 to 15.2.0: 3,502 lines per style per engine, all correct.
- × attacks re-run on the merged build: about 1.0 million shapings and 417,622 cuts, 0 differ from v3.4, 0 wrong products.
- Info finding: with U+061C or an Arabic-Indic digit in the line, `ss02` is not applied to a division (HarfBuzz guesses a non-Latin script); v3.4 behaves the same, and the number stays correct.
- Phase 1 found a performance cost on non-computing text (1.8 to 4.4 times slower than v3.4 on `hello world`-like lines). The lead root-caused it to the shared layout's F reorder (letters
  shared residues with front-end glyphs), not to the register, and fixed it with the F / S split before release. The phase-1 note had first blamed the 62 register lookups; a measurement with `rlig` off showed only where the cost sat, not why.

### 5.8.4 Speed

Final bench (MEASURED, quiet machine with load about 6, uharfbuzz, interleaved, 101 runs × 5 random lines per case, median; script and data in `research/artifacts/v4-rc/bench/`).
v3.4, rival (Abacus 4.001, iarmankhan/fonts-that-compute, byte-identical to its upstream demo font) and v4.0 Regular, in µs: × 20 × 20 1,153.5 / 510.0 / 257.5; × 9 × 9 402.2 / 377.7 / 107.9;
× 4 × 4 186.5 / 320.5 / 63.2; `20+20` 220.9 / 267.5 / 223.0; ÷ 20 / 3 digits 1,284.8 / 627.6 / 408.1; ÷ 20 / 20 digits no result / 515.1 / 670.3. Every answer is correct in every font.
Against v3.4 on the merged build, non-× lines cost 0 to +4% (at most +2.2 µs) and `1000/37=` is 26 to 27% faster. The cost is the fixed per-line skip check of the extra
top-level lookups (373 against 48).

### 5.8.5 Threats to validity added by v4.0

- The speed figures are medians on one Mac under load that varies (about 6 in the final bench, about 10 in earlier ones); read columns against each other. The older figures
  (1,460 µs, 325 µs) are from a bench at load about 10 and differ from the final bench (1,153.5 µs, 257.5 µs).
- The rival comparison is one font, one engine (HarfBuzz 15.0 through uharfbuzz), one machine, and shaping time only; I have not measured the rival's rendering or any other engine.
- The proof of `+` and `−` was run on the tested bytes, not the shipped ones; the two differ only in `head` and `name`, which the release record shows by a table-by-table comparison in all 3 styles.
- DirectWrite is still not run.
