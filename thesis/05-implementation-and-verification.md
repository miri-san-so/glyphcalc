# Chapter 5. Implementation and verification

Source convention: `[research/NN §x]` is a research file and section, `[Dn]` a DECISION-LOG entry, `[RTn-m]` a
red-team objection, `[report: name.json]` a file in `glyphcalc/tests/reports/`, `[stats: name]` a file in
`glyphcalc/build/`. Placeholders of the form `[[v2: ...]]` mark results that are not final. The constructions
themselves (what each lookup computes and why) belong to Chapter 4. The engine limits that the tests are built
around belong to Chapter 6, and this chapter refers to them instead of repeating them.

This chapter answers two questions. How is the font produced, and what evidence says that it computes
correctly? The second question is the harder one. A font cannot be run under a debugger, it runs inside engines
that the author does not control, and most of its failure modes are silent (Chapter 6, Section 6.1). So the
chapter spends more space on the test methodology and on what the tests cannot show than on the build.

Numbers in this chapter are the state of `main` at the D43 build (fonts built in commit `70b5a0f`, logged in
`80d0e45`, 2026-12-23), read from the report files. Fonts and reports in the working tree are unchanged since
that commit. I did not re-run the suite for this chapter. D43 and `glyphcalc/README.md` record
`run_all.sh --no-safari` as ALL GREEN on that build; the reports are its output.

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
3. **GSUB program** (`gsub_program.py`, 1,352 lines of Python). It emits OpenType feature-file text, about 573 KB
   for the Regular font [stats: GlyphCalc-Regular]. The program is generated, not hand-written, because its rules
   are tables over digit values, column distances and operator kinds (for example MUL_CSA has 101 rules
   and PAD has 253, Chapter 4).
4. **Compilation** with fontTools' `feaLib` (`addOpenTypeFeaturesFromString`), about 0.4 s for the full program.
   The GSUB and GDEF tables come from this step.
5. **Post-processing** in fontTools. Every lookup is wrapped in a Type 7 (Extension) lookup, which avoids 16-bit
   offset overflow [D8]. For Strict, `disable_rtl_scripts` registers all 31 right-to-left script tags with an
   empty default language system [D41]. For LCD, COLRv0 layers are added.
6. **Output**: TTF, WOFF2, the `.fea` text, a display map (`.display.json`: glyph name to what it shows) and a
   statistics file (`.stats.json`).

The toolchain choice has a history. FontForge cannot compile Type 8 (`reversesub`), so fontTools was chosen
[D12]. feaLib has two traps found during the research: it silently splits inline substitutions into hidden extra
lookups (a 300-rule pass became 11 lookups), and it is slow on large programs [D23; research/01 §8]. The
generator works with feaLib anyway, and the compiled lookup count is recorded in the statistics file (97 lookups in
total, 20 top level) [stats: GlyphCalc-Regular]. Writing otTables
directly was kept as a fallback and was not needed.

### 5.1.2 Constants and parameters

Every name, limit and character set is in `src/constants.py` (388 lines): operator characters, the glyph-name
prefixes, the `TOP_LEVEL_LOOKUPS` tuple (the execution order), `FEATURE_TAGS` (`rlig`), `DISPLAY_LOOKUPS`
(BEADS, the only lookup under `ss01`), `RTL_SCRIPT_TAGS`, and the two widths: `DEFAULT_MAX_DIGITS` = 20 (N, for
`×` and `÷`) and `DEFAULT_ADDSUB_DIGITS` = 169 (W, for `+` and `−`). The widths are build options
(`--max-digits`, `--addsub-digits`); `--max-digits 4` was used to test boundaries densely [README].

The tests import the same `constants` module as the generator. That is convenient (one place to change N), and
it is a limit on independence, which Section 5.2.3 returns to.

### 5.1.3 Glyph inventory

The shipped fonts have **2,239 glyphs** [stats: all three fonts]. The inventory has these groups:

- the visible glyphs: digits, `+ − − * × / ÷ = r E`, printable ASCII, full-width digits, the space and its
  look-alikes (no-break space, narrow no-break space and the other fixed-width spaces, all mapped to one space
  glyph), plus the result glyphs, which carry an underline bar [README, "Glyphs"]
- internal state glyphs: tagged operands, rods, grid cells, result states. Every internal glyph has **zero
  advance and no outline**. This is an invariant of the design, not a style choice: it is what makes an aborted
  shaping show nothing instead of garbage [D33; Chapter 4]
- ten soroban bead glyphs for `ss01` [D39]

Glyph **order** is a design parameter. The sanitizer charges a wildcard class once per glyph-ID range, so the
inventory places each long-read wildcard class (the glyphs a rule may skip over at a fixed distance) in one or two
contiguous ID ranges, with the grid classes and the hidden-result class laid out for the same reason
(`glyph_inventory.py`, "Layout block" comments) [RT2 "Biggest lever"; Chapter 6, Section 6.2]. A random glyph order
was 10.8 times over the sanitizer budget for the v1-era multiplier [RT2], so this is a correctness property of the
build, not an optimisation.

Two GDEF classes carry meaning in the program, not only in layout: the **ligature class** holds the confirmed B
digits of `+` and `−`, the row heads of the `×` grid and the blank result glyph `bq`; the **mark class** holds
only the blank upper cells and carry-save body cells of the `×` grid. Lookup flags (`IgnoreLigatures`,
`IgnoreMarks`) then give each lookup a "view" of the line in which those glyphs do not exist, so a read at a fixed
distance lands on the intended glyph [D36, D43; Chapter 2, Chapter 4].

### 5.1.4 The lookup program

There are 20 top-level lookups (97 in all, counting nested lookups), run in the order of `TOP_LEVEL_LOOKUPS`:
GLUE, TAG, CONFIRM, PAD, COPY_A, FETCH_B, FETCH_A, the five `MUL_*` grid lookups, LOCAL, RIPPLE, REMAINDER,
ZEROS, SEAL, REVEAL, BEADS, CLOSURE [glyphcalc/README.md, "How it works"; Chapter 4]. Nineteen are registered under
`rlig` for scripts `DFLT` and `latn`. BEADS is the twentieth and is registered under `ss01` only [D25, D39]. The
lookup types inside the Extension wrappers are Type 1 (77), 2 (2), 3 (1), 6 (7) and 8 (10) [stats]. Nesting depth is 1.
The longest backtrack is 172 glyphs and the longest context is 173 glyphs [stats].

Two lookups exist for the sake of verification and deployment, not computation:

- **GLUE** (first) matches every adjacent pair of expression glyphs as a no-op. This makes HarfBuzz mark them
  unsafe-to-break, which forces Chrome to reshape the whole expression while the user types [D26]. It has an explicit
  negative control in the live-typing test (Section 5.2.10).
- **CLOSURE** (last, Type 3) is a no-op under `rlig`. It exists so that `hb-subset`'s depth-limited GSUB closure
  keeps the deep pipeline glyphs [D34].

### 5.1.5 The three fonts

| Font | Left boundary of an expression | Result drawn as | Special build steps |
|---|---|---|---|
| Regular (default) | loose: start of run, a space, or an uncovered character | underlined digits | none |
| Strict | strict: a `=` or space must precede the first number in the same run | underlined digits | `disable_rtl_scripts` (31 script tags) |
| LCD | loose, like Regular | COLRv0 digits over a ghost 8 | COLR layers (13 result glyphs) |

The reason for two syntaxes is RT1-1: GSUB cannot see across shaping runs, so "start of run" and "start of text"
are indistinguishable, and a browser that splits a run inside operand A makes the font read a shorter, valid-looking
operand. Strict turns every such split into "no result" instead of a wrong one. The project owner chose the loose
syntax as the default and shipped Strict beside it [RT1-1]. Sizes [stats]:

| Font | Glyphs | Lookups (top) | Subtables | Rules | GSUB bytes | TTF bytes | WOFF2 bytes |
|---|---|---|---|---|---|---|---|
| Regular | 2,239 | 97 (20) | 400 | 1,442 | 127,548 | 182,724 | 20,776 |
| Strict | 2,239 | 97 (20) | 401 | 1,443 | 127,786 | 183,000 | 20,984 |
| LCD | 2,239 | 97 (20) | 400 | 1,442 | 127,548 | 182,972 | 20,872 |

Regular and Strict contain no COLR table, because forced-colours mode in Chrome drops colour fonts for digits and
the expression then splits [RT1-6]. Only Regular and Strict are tested in the main suites. **LCD is covered only by
the canary** (Section 5.2.11) and shares the Regular GSUB, byte for byte (127,548 B).

### 5.1.6 Invariants: how each is enforced

The design depends on rules that each cost a red-team round [HANDOFF §2]. Some are enforced by the construction, some
by a test, and some by neither. The table says which, because the answer matters for the threats in Section 5.5.

| Invariant | Source | Enforced by | Checked by |
|---|---|---|---|
| Computing lookups under `rlig` only; `ss01` holds display lookups only | D25, D39 | generator (`FEATURE_TAGS`, `DISPLAY_LOOKUPS`) | `test_harfbuzz.py` feature check: GSUB feature set is exactly `{rlig, ss01}`, the `ss01` lookups are the display lookups, none of them in `rlig`; `calt`/`rclt` off must still compute; Arabic-script context must print the result once |
| GLUE is the first lookup | D26 | generator | live-typing test with a GLUE-less control |
| No `morx`, no COLR in Regular and Strict | D16, RT1-6 | the builder never emits them | **no dedicated test**; the canary and suites would fail if `morx` disabled GSUB |
| Every font abort-exact or fail-closed | D33 | SEAL last forward pass, REVEAL Type 8, zero-advance internals | forced-abort sweeps (5.2.7); every HarfBuzz shaping also asserts `hb_shape_full` success |
| Sanitizer use below 25% on every HarfBuzz version | D21, RT2 | few lookups, glyph order | version matrix (5.2.8) per version, limit 25% |
| Wildcard classes in contiguous glyph-ID ranges | RT2 | `glyph_inventory.py` layout blocks | **no direct test**; only indirectly, through the sanitizer percentage |
| CoreText growth below 64x the input (cap 128x) | D29 | per-operator widths | `test_coretext.py`: worst-case input of each operator (limit 64) |
| Nested calls per expression grow with digits, not with W | D38 | design of ZEROS, SEAL, RIPPLE | packed-line family on HarfBuzz 2.6.4 (5.2.8) |
| GDEF ligature and mark classes hold only the listed glyphs | D36, D38, D43 | generator | **no direct test**; a wrong class changes a fixed read distance and fails the suites |
| Strict never computes in RTL-script runs | D41 | `disable_rtl_scripts` | `test_harfbuzz.py` (no result in Arabic-script runs), version matrix (Arabic family) |

Three rows say "no direct test". That is a finding of this chapter, not a flaw hidden in it: the HANDOFF invariant
table and Chapter 6 (row 3 of Section 6.1) say glyph order is "checked in CI", and in the present suite it is
checked only through the sanitizer percentage of the final font. See Section 5.5.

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

`tests/testlib.py` holds the `Oracle` class (lines 123 to 300), which states the input policy as ordinary Python
over the text, and `compute_result`, which does the arithmetic with Python integers. Neither reads the font's
GSUB, glyph names or lookups. The oracle takes a text and returns the rendering the font must produce.

The policy it states [testlib.py docstring; D36, D40, D42, D43]:

- an expression is `A op B =`, where A is the maximal run of ASCII digits before the operator
- `+`, `−`: A and B have 1 to W (169) digits. `*`, `×`: A and B have 1 to N (20) digits each. `/`, `÷`: A has 1 to N digits and B is exactly one digit
- **right guard**: `=` followed by a digit, by `=`, or by spaces and then a digit that does not start another valid
  expression, leaves the `=` alone; so does a sign or a point followed by a digit, directly or across spaces (a
  written answer, D42)
- **left boundary**: a digit followed by spaces before A invalidates A (a thousands group); loose and strict rules for
  the character before A
- space runs of any length (D40)

Why separate the oracle from the program? Because a test that derives its expectation from the same tables as the
font would confirm the program's bugs. Here the oracle is a different formulation of the policy (a left-to-right
text scan with integer arithmetic, against a cascade of substitution passes) in a different language of
description. Agreement between the two on hundreds of thousands of inputs is evidence that the compiled lookups
implement the stated policy.

Three further layers reduce the dependence on one oracle:

- **Hand-written expected lines** (`tests/rt1_cases.py`, 83 cases in the current tree). Each states, by hand and
  independently of the oracle, the exact line each font must show, with `NO_RESULT` meaning "as typed". A result that
  differs from the stated one is a WRONG answer whatever the oracle says. These cases came from the red-team rounds
  RT1 and RT2 (misread notation, guard bypasses, run-split lookalikes) and from D35 and D42.
- **An independent outline decoder** (`tests/outline_decoder.py`, 215 lines). The default decoder maps glyph names back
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

**Shared constants.** The tests import `src/constants.py`. N, W, the character sets and the operator spellings come
from the same file as the generator. A wrong value of W would be applied consistently to both. The RT1 cases and the
README syntax table state W = 169 and N = 20 separately, as text, but only the overflow lines (`W+1` digits gives no
result) test the boundary.

**Shared display map.** The default decoder uses the generator's display map. That is why the outline decoder exists,
and also why its numbers are reported separately (5.3).

The mitigations are procedural, not mathematical: the red-team rounds (Section 5.2.15), the misread suites, and the
rule from the HANDOFF that every new syntax needs RT1-style misread cases before it ships. Chapter 8 should state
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
| `rt1` | the hand-written red-team expectations (83) |
| `strict-splits` | (Strict only) runs that start inside A must show no result (44) |
| `multi`, `text`, `noise` | several expressions per line, expressions inside prose, random noise (1,000 / 1,000 / 3,000) |
| `guard` | space-guard fuzz: lines built around `=`, spaces and a following digit (9,000) |
| `exhaustive` | every operand pair of 1 to 2 digits for all seven operator characters (12,100 per operator, 84,700); every 3-digit A with a 1-digit B for `*`, `×`, `/`, `÷` (40,000); every 3-digit A with a 2-digit B for `*` (100,000). Total 224,700 |
| `bead_display` | 3,000 lines with `ss01` on: the decoded line must equal the oracle and no seven-segment result digit may remain [D39] |
| `feature_variants` | 30 checks: `rlig` off leaves text untouched; `calt` or `rclt` off still computes; Arabic-script context prints the result once; the structural feature check of Section 5.1.6 |

The word "exhaustive" needs care. It is exhaustive over a **bounded sub-domain**: all pairs of 1- to 2-digit operands,
and 3-digit by 1-digit and 3-digit by 2-digit for the multiplier. The supported domain is much larger (169-digit sums,
20-digit by 20-digit products), and for that part the evidence is random sampling and the length-pair coverage
(Section 5.2.12). The argument that small cases generalise is structural, not statistical: the programs are
column-local, so a column rule is exercised by small cases and the long-distance machinery (rods, views, grid reads)
by the length-pair and maximum-length suites. Chapter 4 gives the column-local argument. This is also the
motivation for the formal route of Section 5.6.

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
research/02]. Safari (WebKit) is a separate matter, covered by the browser tests.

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
nothing. The burners are split into 13 groups of 1, 2, 4, ... 4,096 aliased passes, each group under its own feature
tag (`cv01` to `cv13`), so one compiled font can burn any number of passes from 0 to 8,191 by switching features. For
each of 26 test lines (all four operators, maximum lengths, several expressions per line):

1. binary-search the largest burner count with no abort
2. shape the next 600 burner counts (each aborts, and each moves the abort point a few operations earlier in the
   pipeline)
3. classify the output of each aborted shaping

That is 26 lines times 601 shapings = 15,626 aborted shapings per font [report: abort-safety-Regular.json].

**Classification, per expression** (D33 for the first three, D37 for the fourth):

| Class | Meaning |
|---|---|
| CORRECT | the line is the oracle's rendering |
| NO_RESULT | the line is exactly the typed text |
| PARTIAL | every expression shows either exactly its result or no result, with at least one of each |
| WRONG | some expression shows digits that are not its result |

A font is **fail-closed** if WRONG = 0 over the whole sweep, **abort-exact** if every aborted shaping is CORRECT, and
**unsafe** otherwise. The per-expression refinement came from the first v2 run. It reported "UNSAFE: 22 WRONG of
12,020", but in every case the abort had landed inside SEAL on a line of several expressions, and the expressions
left of the abort point showed their correct results and those to the right showed none, for example
`129+871=1000 3-5=-2 12×9= 17/5=`. No digit shown was wrong. The v1 SEAL was a one-glyph substitution that a forced
abort rarely hit. The v2 SEAL walks every result rod, so it is hit often [D37]. The earlier per-line rule had been
testing a stricter property than the one D33 promises.

**Positive control.** The pre-rework v1 font (`tests/fixtures/v1-control/`), whose results were revealed by a Type 8
RIPPLE pass and finished by forward passes, must be classified UNSAFE. It is: 790 WRONG of 15,626, with outputs such
as `129+871=001000` and `129+871=000000000000001000` [report: abort-safety-v1-control.json], and the earlier
`1-99999999999999999999=0` and `17/5=0000000000003r2` [README]. This is what makes "0 wrong" mean something: the same
harness, run on a design known to be unsafe, finds the wrong answers.

The control reports `lines_wrong_without_abort = 5`. That is not an error in the test. The v1 control cannot compute
multi-digit products at all (5 of the 26 lines contain one), so those lines do not match the oracle even with no
abort. The test requires this for the control and requires 0 for the two shipped fonts.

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
| **correctness** | about 500 lines per generator family (4,635 Regular, 4,679 Strict per version): random sums for every operator, maximum lengths, length corners, edge cases, RT1, multi-expression, guard fuzz, text, noise; a shaping abort counts as a failure |
| **packed** | 132 lines of K repetitions of short units (`1+1= `, `7-9= `, `6×7= `, `12+30= 7-9= `, 40-digit and maximum-length sums, text mixed with sums, `1×1= `, `512*512= `), K from 1 to 400, plus the grid's peak unit and the full N by N grid; every line must be fully correct on every version, and independently classified, with any WRONG failing hard |
| **arabic** | the same expressions as a left-to-right run with script Arabic and language `ar` (what a browser hands the font after Arabic text), 183 lines, including 10 expressions typed backwards |

The packed family exists because of a defect that all other tests missed. After v2 passed the first matrix, a direct
probe of packed lines on 2.6.4 failed: `"1+1= " * 3` showed results for the first two sums only. On 2.6.4,
`max_ops = max(64 x length, 1024)`, and only nested calls from chain rules are charged. The v2 passes ZEROS, SEAL and
(for subtraction) LOCAL each made one nested call per rod, 170 rods per expression, so about 350 charged operations for
a short sum against 64 per input character. The failure was still fail-closed, but it was not the behaviour the font
was meant to have, and v1 had computed 60 packed sums on the same build. The fix made nested calls proportional to the
result digits [D38], and the packed family keeps it fixed.

### 5.2.9 Sanitizer headroom

`tests/measure_sanitizer_budget.py` measures the margin to the silent whole-GSUB drop in a different way from the
matrix. It appends K extra LookupList entries that alias the entire lookup program. fontTools stores identical lookups
once, so the table barely grows while the sanitizer's work grows by one full walk per copy, and it binary-searches the
smallest K at which a canary expression stops computing. The real font is checked once per walk, so it uses at most
about 1/(K+1) of whichever budget binds first. For both fonts the binding limit is the subtable cap, and 40 complete
walks fit: 400 (Regular) or 401 (Strict) subtables per walk against 16,384, which is 2.44 to 2.45% of the cap
[report: sanitizer_budget.json, sanitizer_budget-Strict.json]. The matrix measures the byte budget on every version
(Section 5.3). The two together bound both of the limits of Chapter 6, Section 6.2.

### 5.2.10 Browser checks

Chrome 159 and Firefox 151 run headless with throwaway profiles. WebKit is the system engine through a `WKWebView`
snapshot tool; real Safari can be run in one extra window, and **was not run in the report this chapter reads**
(`--no-safari`) [report: browsers.json; D43].

**Width checks** (`tests/browser/make_test_page.py`, `run_browsers.py`). The test page has 62 rows. A "width" row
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

The **negative control** is the GlyphCalc-Regular font with GLUE removed. The test must fail on it, and it does: 28
control cases fail, the first case fails, and 72 genuine cases pass [report: live-typing.json]. A second control types
into the demo page with its `@media (max-width: 600px)` rule deleted, because that rule happens to make Chrome
restyle the textarea on every input and mask a stale shaping even without GLUE. Without the rule the control fails 8 of
8. Live typing is Chrome only.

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
code points) and checks 208 lines on each of the four copies [report: outline-decoder.json]. This is about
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
`/`, every (1..N, 1). Missing pairs fail the test.

Results at the D43 build, before D44: 67,344 lines for Regular and 67,388 for Strict, 0 wrong,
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

Results at D44 [report: coverage-Regular.json, coverage-Strict.json]: 68,564 lines (Regular) and 68,608 (Strict), 0
wrong, 0 aborted; **9,281 of 10,767 mappings observed, 1,486 proven unreachable, reachable coverage 9,281 / 9,281 =
100 % in both fonts**. The 15 mappings that were unobserved but reachable before D44 (MUL_CSA/MUL_CARRY, ZEROS,
REMAINDER) were all test gaps, and none produced a wrong output. Re-runs with other seeds gave the same result
[D44]. **Limit:** the result depends on the default corpus size. A much smaller corpus (`--cases-per-operator 200
--sample-limit 1000`) misses some revert rules and the test fails, so the corpus size is part of the test [D44]. The
numbers are those at D44; they will change slightly when later fixes add glyphs or rules.

### 5.2.13 Windows and DirectWrite

No DirectWrite result exists. The project holds a **test kit** (`tests/windows/`): a test page with PASS/FAIL checks, a
file of test lines for Notepad and Word, a checklist, and a sourced note on what is known about DirectWrite
(`DIRECTWRITE-NOTES.md`, where the status of `rlig` for Latin text, Type 8 support and context caps are all
"unknown" or "inferred"). The kit contains the multiplication cases `12×34=`, `512*512=` and 20 digits by 20 digits.
The multiplication grid needs `IgnoreLigatures IgnoreMarks` on Type 8 lookups and a backtrack of 42 glyphs, neither of
which has been checked there [D43]. The results will be a D-entry `[[v2: Windows DirectWrite results]]`.

### 5.2.14 Performance measurements

The suites record median shaping time per line class in microseconds (HarfBuzz 15.0, in-process, this Mac):
`12+30=` 78.4 (Regular) and 79.2 (Strict); 20-digit plus 20-digit 536.5 and 537.0; random `×` 397.5 and 400.1; `512*512=`
359.2 and 359.6; 20 digits by 20 digits 4,644.5 and 4,582.0; `÷` 73.2 and 73.4 [report: harfbuzz-Regular.json,
harfbuzz-Strict.json]. These are measurements, not tests: no assertion depends on them. They are on a machine
that other work was also using (Section 5.5). Chrome layout times from D43 are 0.33 ms for `512*512=` and 3.8 ms for
20 by 20. The performance claim is limited to "inside the limits"; the thesis makes no speed claim (Chapter 1).

### 5.2.15 Red-team process

The tests are only as good as the questions put to them. The project used three attack rounds, each by an agent told
to break the plan [DECISION-LOG, "Red-team round"]:

- **RT1, platforms and deployment** produced the run-split result (a wrong answer under inline markup in all three
  browsers), notation misreads, guard bypasses, forced-colours, subsetting and reach. It changed the product: two
  fonts, and the RT1 cases (`rt1_cases.py`).
- **RT2, robustness** patched six HarfBuzz versions to measure the sanitizer, found the glyph-order lever and the
  Arabic double result, and its follow-up re-attacked the shipped v1 fonts on six versions. It produced the version
  matrix as a CI step, per-expression cost as a metric, and the packed-run and subsetting tests.
- **RT3, research and method** produced the test-coverage objection ("38% of PAD rules never ran at N = 50"), which
  led to the exhaustive small cases, the coverage tracer, the independent outline decoder and the no-abort assertion
  [RT3-9, RT3-10, RT3-12].

Objections are recorded in the form objection, defense, verdict (CONCEDED, PARTLY CONCEDED, REFUTED), plan change. The
verdicts are the author's. A reviewer can read the objections with the defences, which is the reason they are in
the log and not only the conclusions. A red team of the final build is planned `[[v2: final red-team round]]`.

---

## 5.3 Results

All counts are for the build at `70b5a0f`. "Report" files are in `glyphcalc/tests/reports/`. Machine: macOS 14.6.1,
uharfbuzz with HarfBuzz 15.0.0 in process, `hb-shape` 14.2.1, Chrome 159, Firefox 151, WebKit through `WKWebView`
(Safari 17.6 engine).

| Check | Regular | Strict | Source |
|---|---|---|---|
| HarfBuzz suites, all cases, every shaping asserted abort-free | 267,574 / 267,574, 0 aborts | 267,618 / 267,618, 0 aborts | harfbuzz-{Regular,Strict}.json (`total_cases`) |
| of which: exhaustive over the bounded sub-domain (5.2.4) | 224,700 | 224,700 | same, `suites.exhaustive` |
| of which: random 4 x 3,000, length pairs 10,425, max-length 60, edge 776, RT1 83, multi 1,000, guard 9,000, text 1,000, noise 3,000 | all pass | all pass, plus 44 strict-split lines | same |
| of which: `hb-shape` 14.2.1 sample, `ss01` bead lines, feature variants | 2,500 + 3,000 + 30 | 2,500 + 3,000 + 30 | same |
| CoreText: oracle match; glyph streams identical to HarfBuzz | 2,402 / 2,402; 2,311 / 2,311 | 2,402 / 2,402; 2,311 / 2,311 | coretext-{Regular,Strict}.json |
| CoreText worst growth (limit 64x, cap 128x) | 43.5x (`1+1=`, 174 glyphs) | 35.0x (`=1+1=`, 175 glyphs) | same |
| Outline decoder, full fonts | 13,944 / 13,944 | 13,988 / 13,988 | outline-decoder.json |
| Outline decoder, subset copies (pyftsubset, hb-subset) | 208 / 208 each | 208 / 208 each | same |
| Forced-abort sweep: aborted shapings | 15,626 | 15,626 | abort-safety-*.json |
| ... CORRECT / NO_RESULT / PARTIAL / WRONG | 614 / 15,002 / 10 / **0** | 611 / 15,006 / 9 / **0** | same |
| ... verdict | fail-closed | fail-closed | same |
| Positive control (v1 font): same sweep | 607 / 14,229 / 0 / **790**, UNSAFE | | abort-safety-v1-control.json |
| Coverage at D44: mappings observed; proven unreachable; reachable coverage | 9,281 / 10,767; 1,486; 9,281 / 9,281 = 100% | 9,281 / 10,767; 1,486; 9,281 / 9,281 = 100% | coverage-*.json (D44) |
| Coverage at D44: lines traced, wrong, aborted | 68,564, 0, 0 | 68,608, 0, 0 | same |
| Version matrix: runs passing (6 versions, 2 fonts) | 6 / 6 | 6 / 6 | hb-versions.json (verdict PASS) |
| ... correctness per version | 4,635 / 4,635, 0 aborts | 4,679 / 4,679, 0 aborts | same |
| ... packed lines per version | 132 / 132 correct | 132 / 132 correct | same |
| ... sanitizer use, worst (2.6.4, 8x formula) | 6.362% | 6.377% | same |
| ... sanitizer use, 3.4.0 / 8.0.0 to 14.2.1 / 15.2.0 | 3.446 / 2.454 / 2.458% | 3.456 / 2.457 / 2.461% | same |
| ... Arabic-script lines (183) outcomes, 3.4.0 to 15.2.0 | all correct | 10 correct, 173 no result, 0 wrong | same |
| ... Arabic-script lines on 2.6.4 | 173 no result, **10 WRONG** (known limit) | 10 correct, 173 no result, 0 wrong | same |
| Sanitizer headroom (subtable cap, 5.2.9) | 2.44% (40 walks fit) | 2.45% (40 walks fit) | sanitizer_budget*.json |
| Chrome, width rows passed (one test page, not split by font) | 56 / 56 | | browsers.json |
| Firefox, width rows passed | 55 / 55, plus 1 known (row 43, other width) | | same |
| WebKit, width rows passed | 51 / 51, plus 3 known (rows 42, 50 other width; 54 no result) | | same |
| Chrome live typing: genuine cases / control cases failing | 72 pass, 0 genuine failures; 28 control failures (GLUE removed) | | live-typing.json |

Notes on reading the table.

- The headline 267,574 and 267,618 are the totals of everything the HarfBuzz test runs, not only the exhaustive suite. The
  exhaustive suite is 224,700 for each font. Both numbers are in the report. Where a document says "exhaustive Regular
  267,574 / 267,574" [D43], the exhaustive part is 224,700 of it.
- The version-matrix verdict PASS includes ten lines that are classified WRONG in Regular on HarfBuzz 2.6.4. They are
  expressions typed **backwards** after right-to-left-script text (`=99+21` reaches the font as `12+99=` and shows
  `111=99+21`). They are counted as `reversed_wrong_known_limit` and are not a failure of the run, by design of the
  test [D41]. The matrix requires 0 WRONG on 2.8 and later and 0 WRONG for Strict on every version. They are a
  documented platform limit of Regular on HarfBuzz 2.7 and older, which no browser ships. The README states it; this
  chapter should not summarise the matrix as "0 wrong everywhere".
- Counts of packed lines and the Arabic family are per run (one font on one version), not per font over all versions.
- D43 records further figures that no report file in the tree contains: HarfBuzz 2.6.4 nested calls per character
  (`1×1=` 19.5%, `512*512=` 12.3%, 20 by 20 6.1%, worst line `17/5=` 23.1%), a HarfBuzz 14.2.1 ops peak of 42.2% of its
  budget, and a maximum growth of 21.9x for multiplication. Those come from sub-agent runs recorded in the decision log
  and `research/v2-multiply.md`. I cite them as D43 values, not as report values.
- Two older files are still in the reports folder: `harfbuzz.json` (66,032 cases) and `coretext.json` (1,592 cases), both
  from the v1-era runs of the morning of 2026-12-23. They do not belong to the current build and are not used here.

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

---

## 5.5 Threats to validity

What the evidence does not show. These are ordered roughly by how much a reader could be misled.

**1. DirectWrite is untested.** No result for any Windows text stack, nor for Android. "Works in unmodified browsers"
(contribution 3) is established for Chrome, Firefox and WebKit on macOS, and for HarfBuzz and CoreText directly. Chrome and
Firefox on Windows use HarfBuzz, so the Windows browsers are probably covered, and that is an inference. Native Windows apps,
Word included, are an open question [research/02 §6; D15; Chapter 6, Section 6.1 row 26]. `[[v2: Windows DirectWrite results]]`

**2. Safari is one version.** v2 was checked in real Safari 17.6 (macOS 14.6.1) 51/51 + 3 known, the same rows as WebKit (2026-12-23, `run_browsers.py --no-demo` on main `c3d29e9`) [report: browsers.json].
Safari 17.6 on macOS 14.6.1 is one version; newer CoreText may differ.

**3. The browser checks are width checks.** A width row cannot tell digits apart (Section 5.2.10). The page has
62 rows. Six are look-only (no automatic check). WebKit's counted rows plus its known rows give 54, so two more rows are
not counted there; the page code skips rows of check type `width-not-webkit` in WebKit, which I take to be the two, but
I did not list them. Live typing is Chrome only.

**4. The oracle shares the author's policy and constants.** Section 5.2.3. The oracle can show that the font does what the
policy says, not that the policy is right. D42 is a case where both were wrong together. The same risk applies to the
syntax extensions in progress (decimals, a negative first operand, chains), where each new rule is a new place for the
oracle and the font to share an error `[[v2: syntax extension tests]]`.

**5. "Exhaustive" is exhaustive over small operands.** 224,700 cases per font cover operands of 1 to 2 digits (and 3 by 1 or
3 by 2 for the multiplier). The 169-digit sums and the 20 by 20 products are covered by random sampling, the maximum-length
suite and the length-pair coverage. Random operands reach long carry chains only by chance. The maximum-length suite and the edge suite add
deliberate cases at the boundary widths. Correctness at large widths is
supported by the structure of the argument (Chapter 4) and by the length-pair, maximum-length and random suites, not
by enumeration.

**6. Coverage rests on a reachability argument and a corpus.** At D44, 9,281 of 10,767 mappings are observed and the
other 1,486 are listed as unreachable in 8 families, each with a reason (Section 5.2.12); reachable coverage is 100% in
both fonts. Two limits remain. First, the unreachability reasons are arguments, checked by simulation and by the test
failing if an "unreachable" mapping is ever observed, not machine-checked proofs; MUL_CSA's 1,350 rest on the row
induction (carry-in ≤ 9 + a). Second, observing every mapping is not observing every combination of mappings, and the
result depends on the default corpus size: a much smaller corpus fails the test [D44]. The numbers are those at D44.

**7. The abort sweep samples abort points.** The sweep covers 600 burner counts above the largest abort-free count for each of 26
lines. By a rough estimate (2 operations per glyph per burner pass [research/01 §7.3]) 600 burner passes on a short line cost
more than the whole program, so the sweep would span the pipeline there. For long lines the cost per burner is larger,
and whether 600 steps reach back to the start of the program was not checked. The sweep also forces aborts through the HarfBuzz 12.0 or later budget (HarfBuzz 15.0 in process). The
behaviour of HarfBuzz before 12.0, where a refused nested call is silent and no flag is set, is covered by the packed lines
on 2.6.4 (Section 5.2.8) and not by the burner sweep. CoreText's growth cap is checked as a ratio on the worst input, not
by forcing it. No other abort mechanism (HarfBuzz buffer cap overflow, 2.x output cap) is forced; it is
documented as whole-line blank, "never wrong", from probes [D38 correction].

**8. Version coverage is six builds.** 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0. Versions between them (2.8 to 3.3, 4 to 7, 9 and 10,
12 to 14.1, 15.0 and 15.1) are inferred from the code reading of research/01, not run. In-process shaping is 15.0.0 and the
CLI is 14.2.1. The Chromium, Firefox and WebKit builds each contain their own HarfBuzz or CoreText; only the major browsers
tested above are covered. Chrome's experimental HarfRust shaper was observed once, not run in the suite (Chapter 6, row 7).

**9. Timing is noisy.** The median times in Section 5.2.14 come from a Mac that other processes were also using, and
the README notes that a run on a different load does not compare with another (its v1 versus v2 figures differ by up
to a factor of 2 with load). Nothing in the verification depends on timing, but any statement of speed in the thesis must
carry that caveat.

**10. Canary and OTS leave no artefacts.** Their results are visible only as a step of `run_all.sh` passing; the reports
directory has no file for them.

**11. Some invariants have no direct test** (Section 5.1.6): glyph order and contiguous wildcard classes, the GDEF class
contents, and the absence of `morx` and COLR. Each would fail some other test if it broke badly. A subtle regression in glyph order that
moved the sanitizer use on HarfBuzz 2.6.4 from 6% to, say, 20% would still pass, because the limit is 25%. The sanitizer
percentage is the only guard on glyph order.

**12. The shared machine and the single author.** All runs are on one Mac. The tests were largely written and the suite run by
agents under one orchestrator, and the orchestrator re-ran and spot-checked after merges [D35, D43]. That is a process
safeguard, not independent replication. No one outside the project has run the suite.

**13. LCD is lightly tested.** The LCD font is covered by the canary only, relying on its GSUB being identical to Regular's.

**14. Everything is about version 2 at the D43 build.** Decimals, negatives and chains are not built; `÷` is by one digit
only. `[[v2: final numbers]]`.

---

## 5.6 Formal verification: the route not yet taken

Testing establishes the absence of known failures over sampled inputs. The structure of the program offers a stronger
route. Each fixed font computes a rational function (a finite composition of finite-state transducer passes, Chapter 3),
and **equivalence of rational transductions is decidable** [RT3-10; research/05 Corollary 2c]. A reference transducer for
the policy (the oracle written as a transducer on a bounded width) could be compared against the composed GSUB passes.
Two obstacles are known and are why this has not been done:

- the width is large (169 digits and a 173-glyph context), so the state space of the composed transducer is large,
  and an explicit product construction is not obviously feasible. A proof by induction over columns plus local rule checks
  is the roadmap form of the argument (RT3-9, HANDOFF §3)
- the passes have view semantics (`IgnoreLigatures`, `IgnoreMarks`) and output-visible context, which must be
  modelled exactly as in Chapter 3

This is future work and is listed as an open problem in Chapter 8. No claim in this chapter depends on it. The tests
should be read as strong, structured, differential testing with a positive control, and not as a proof.

---

## 5.7 Summary

- The generator is Python to feature-file text to feaLib to fontTools post-processing, with every name and limit in one
  constants module. It produces three fonts, of which Regular and Strict carry the evidence.
- Verification is layered: an independent oracle and hand-written cases, an independent outline decoder, HarfBuzz
  (in-process, CLI, six patched versions), CoreText with glyph-stream comparison, forced aborts with a positive
  control, browser width checks and a live-typing test with a negative control, coverage tracing, a canary, OTS and
  subsetting.
- At the D43 build, the suites report 0 failures and 0 aborts over 267,574 (Regular) and 267,618 (Strict) HarfBuzz cases,
  0 wrong answers over 15,626 forced aborts per font while the v1 control shows 790, and a PASS on the six-version matrix
  with the documented Regular limit on HarfBuzz 2.6.4.
- The evidence does not cover DirectWrite, real Safari for v2, unobserved mappings (14.3%), shared policy between oracle
  and font, or large-width enumeration. Those are Section 5.5.
