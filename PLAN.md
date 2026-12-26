# GlyphCalc: a font that does arithmetic

**Status:** v1.0, v2.0, v2.1, v3.0, v3.1, v3.2 and v3.3 are released (tags; v3.0 on 2026-12-24, D61; v3.1 on 2026-12-24, D62; v3.2 on 2026-12-24, D63; v3.3 on 2026-12-25, D64); v3.4 (faster long multiplication, D65) has release date 2026-12-25, tag `v3.4` set at release; v4.0 (D66 to D68) is released (2026-12-26, tag `v4.0`). Red-team rounds RT1 to RT10 are
answered and fixed or documented; RT12 (v4.0): SHIP on correctness; RT11 (v3.4): SHIP (MEASURED): 228,520 operand lines and 160,000 mixed lines with 0 differences from v3.3 and 0 wrong products; 163,258 forced cuts on HarfBuzz 2.6.4 to 15.2.0 with 0 WRONG; worst 14.2.1 op share 36.62%; CoreText passes in both styles (research/artifacts/rt11/report.md). Next is the Windows DirectWrite check. The v2 notes below are history.
**History of every decision:** [research/DECISION-LOG.md](research/DECISION-LOG.md) records what each
decision was before, what changed and why, including every red-team objection and our reply.
**Evidence:**
- `research/01` to `08`: the research reports
- `research/RT1` to `RT3`: the red-team attacks
- `research/artifacts/`: scripts, test fonts and cases
- `prototype/`, `prototype-abacus/`, `glyphcalc/`: working fonts.

---

## 1. The idea in one picture

You type ordinary text. The font works out the answer while the text is being drawn.

```
   what you type (the real text)      what you see on screen
   -----------------------------      ----------------------
        129+871=                 -->      129+871=1000
        3-5=                     -->      3-5=-2
        1234*7=                  -->      1234*7=8638
        17/5=                    -->      17/5=3.4   (v2.1; ss02: 3r2)
        1.5+2.25-0.75=           -->      1.5+2.25-0.75=3.00   (decimals and chains, v2)
        1+1=2                    -->      1+1=2        (= already followed by a digit: left alone)
```

**The promise (D51):** an expression shows its correct result, nothing, or pending blocks (▮) possibly followed by the true last digits of its result. It never shows a number that isn't its result.
Blocks appear only on HarfBuzz 15.2 and newer, when a very long line stops partway.

The answer is **drawn by the font**. It is not in the text. Copying the line gives `129+871=`.
No JavaScript and no server, only the font file.

---

## 2. How a font can "compute" at all

When a browser draws text, it sends the characters through a **shaping engine**
(HarfBuzz in Chrome and Firefox, CoreText in Safari). The engine applies the font's **GSUB rules**:
"replace this glyph with that glyph when the neighbours look like this". Fonts normally use these
rules for ligatures (f + i becomes fi) and for Arabic letter shapes.

We use the same rules as a tiny computer:

```
  characters --> [ pass 1 ] --> [ pass 2 ] --> ... --> [ pass L ] --> glyphs on screen
                  one lookup    one lookup             one lookup

  each pass walks along the line once and swaps glyphs according to nearby glyphs
  a glyph's NAME is its memory: "digit 7 in column 3 with carry 1" is just one more glyph
```

Four facts make it work. All of them were tested in HarfBuzz and CoreText (research/01, research/02):

| Fact | Plain English | Why we need it |
|---|---|---|
| A left-to-right pass sees its own earlier changes | like reading a line while remembering what you already wrote | passing information along |
| A right-to-left pass (Type 8) does the same backwards | the carry ripples from the ones column leftwards in ONE pass | carrying the 1 |
| A rule can look 1,000+ glyphs back or ahead, but can change at most 64 at once | long arms, small hands | reading a digit that is far away |
| A pass can temporarily treat chosen glyphs as invisible | "skip everything that isn't a digit of A" | making distances constant |

There is no loop. The number of passes is fixed when the font is built, so the font is **not** a
general computer (proven, research/05). It is a fixed pipeline, like a circuit with a fixed number of layers.

---

## 3. The hard problem, and the abacus trick

Carrying is easy (one backwards pass). The hard part is **lining up the columns**:

```
   1 2 9 + 8 7 1 =
       ^       ^          the ones digits are far apart, and the distance depends on
                          the lengths of the numbers, which change with every input
```

**First design (baseline): move one digit per pass.** It works (6,902/6,902 tests in Chrome and Firefox),
but it needs one pass per digit, slows down as N², and with many near-identical passes the font is
silently thrown away by HarfBuzz (section 7).

**Abacus trick (adopted, the user's idea).** An abacus has fixed rods, so the columns always line up:

```
 TAG     mark every digit with its position from the right (one backwards pass)

             1   2   9   +   8   7   1   =
             A3  A2  A1  op  B3  B2  B1  eq

 RODS    insert a fixed number of answer rods after =   (W = max digits)

             1 2 9 + 8 7 1 = [ ][ ][ ] ... [ ][ ][ ]
                             |<------ W+1 rods ------>|

 READ    each rod looks back a FIXED distance to its own two digits.
         Two ways to make the distance fixed:
           (a) pad both numbers with invisible zeros to width W   (research/06, v1)
           (b) temporarily make the other number "invisible"     (research/05, 08, v2)
               so every rod is exactly W+1 visible glyphs from its digit

                 a_k <------------- fixed distance ---------------+
                 b_k <---------- fixed distance ------------+     |
                                                            v     v
                                                          rod k = a_k + b_k

 CARRY   one backwards pass ripples the carries, like a soroban

 TIDY    hide leading zeros; for negatives take the ten's complement and draw "-"
```

Result: **addition takes 4 to 9 passes, whatever the number of digits.** The best adder uses 4 passes, 106 glyphs and
62 rules, and was correct on every test up to **32,000 digits** (research/05). The cost moves from "more
passes" to "longer reach", and reach is cheap.

**Proven trade-off (research/05, Theorem 4):** total reach summed over all passes must be at least about 0.2 × N.
So you can have few passes with long reach (the abacus) or short reach with many passes (the baseline),
but not both. Both of our designs sit at the optimal ends of that curve.

### Multiplication: a soroban worksheet in one sweep

```
   12*34=   -->  the font builds a hidden grid, one row per digit of the multiplier

        row for 4:   [ partial products of 12 x 4, shifted ]
        row for 3:   [ partial products of 12 x 3, shifted ]
                                  |
   one left-to-right pass fills EVERY cell, because each cell only needs cells
   above it or to its left, which that pass has already written ("raster-scan lemma",
   PROVEN in research/05 §6.3)
                                  |
   one backwards carry pass  -->  408
```

7 passes for any size (research/08). It is limited by HarfBuzz's work budget to about 16–22 digits.
Above that, use the 2-passes-per-digit multiplier (safe to 32 digits).

**Built (D43):** N = 20 with 5 Type 8 passes, a version of this grid that works from the last digit (LSB first)
and uses GDEF views to keep every read at a fixed distance; see `research/v2-multiply.md`.

### Decimals and chains (D52, D53)

```
   1.5+2.25-0.75=

   PAD_OPERANDS  pad every fraction to 8 digits, so the points line up
   FRAME         169 rods after the =  (160 integer digits + the point + 8 fraction digits)
   FETCH_1..4    each pass adds ONE operand's digit into every rod as a signed column sum,
                 then hides that operand (GDEF ligature), so the next pass reads at a fixed distance
   NORMALIZE     signed column sums -> a digit and a carry
   RIPPLE, ZEROS, SEAL, REVEAL   as before        --> 3.00
```

---

## 4. What each operation costs

N = maximum digits per number. "Passes" = top-level lookups.

| Operation | Example | Best design | Passes | Tested | Practical max N |
|---|---|---|---|---|---|
| Add / subtract | `129+871=`, `1.5+2.25-0.75=` | **v2 built (D36, D52, D53):** rod adder on a 169-rod frame; FETCH_1..FETCH_4 read one operand each at a fixed distance, earlier operands hidden by GDEF ligatures; NORMALIZE | 4 fetch lookups + NORMALIZE, 23 `rlig` lookups in all | HarfBuzz 287,320 / 287,320 (Regular, `tests/reports/harfbuzz-Regular.json`); research adder 100% to N = 32,000 | **160 digits before the point, 8 after, 4 operands built** (CoreText growth 48.25x for `1+1=`); 160 + 160 digits about 9 ms (D53) |
| × one digit | `1234*7=` | fixed frame (06); **v1 path, removed by D43** (a one-digit B now goes through the grid below) | ~9 (shared) | 100% (v1) | superseded by the grid |
| ÷ one digit, exact decimal with repetend bar (v2.1, D55); `ss02` gives the remainder form | `17/5=3.4` (`3r2` under `ss02`) | fixed frame (06) | ~9 (shared) | 100% to N = 120 | ~254 (Safari) |
| Full × | `123*456=` | soroban grid (08) or 2/digit (05) | 7, or 2N+2 | 100% to 16 (grid), 32 (2/digit); **N = 20 grid built (D43): 5 Type 8 lookups, HarfBuzz 287,320 / 287,320 Regular (D53)** | ~16–32 (N = 20 built, N = 24 verified in the prototype) |
| Long ÷ | `1000/37=` | SRT grid (conjectured) or 4N+7 | ~8 (conjectured) | design only | ~39 (Safari) |
| Precedence, brackets | `2+3*4=` | chained stages | many | design only | small |

Speed (HarfBuzz 15, median per line; `+` and `−` from D53, the rest from `harfbuzz-Regular.json`): `1+1=` 208 µs, `12+30=` 238 µs (v1: 35 µs), 160 + 160 digits 9.0 ms. A 20 × 20 digit product takes 4.4 ms to shape and `512*512=` 0.35 ms (the cost is O(q·N²));
`÷` 75 µs. Before the chain passes (D36 to D43) a short sum took 51 to 58 µs; the four FETCH passes cost the difference. Tiered rods (D46, v3) measured `12+30=` at 81 µs falling to 14 µs.

---

## 5. Roadmap

```
  v1  (built tonight)   + - , x and / by one digit, negatives, E for /0, N = 20
        |               GlyphCalc-Regular (natural syntax) + GlyphCalc-Strict (start marker)
        |
  v2  (release candidate)  DONE: rod adder (D36), cost per expression (D38), ss01 beads (D39),
        |                     space runs of any length (D40), Strict off in RTL scripts (D41),
        |                     signed answer after = guarded (D42), N x N multiply, N = 20 (D43),
        |                     coverage, invariants, abort sweep (D44, D45, D47),
        |                     RT4 round 1 (D48): PDF text layer, small caps, vertical metrics (D49),
        |                     misread fixes (D50), pending blocks on HarfBuzz 15.2 (D51),
        |                     syntax: decimals 1.5+2.25=, signed first operand, chains 1+2+3= (D52, D53)
        |               DONE: RT5 (second red-team round, D54), and the orchestrator's full re-run (ALL GREEN)
        |               PENDING: release (tag v2.0); Windows (DirectWrite) results
        |
  v3.0 (RELEASED 2026-12-24, tag v3.0, D56 to D61)
        |               DONE: tiered rods (D56), =? (D57), division by two digits (D58), keycap fix, proof re-run (D59), RT6/RT7 (D60)
        |               DONE: RT7 F1 fix, host-rules README, dates compute (12/25=0.48), real Safari ALL GREEN, OFL 1.1, tag v3.0
        |
  v3.1 (RELEASED 2026-12-24, tag v3.1, D62)
        |               DONE: 3-digit division (grid trims + GSUB compaction), unique short post glyph names (shared names rejected), RT8
        |
  v3.2 (RELEASED 2026-12-24, tag v3.2, D63)
        |               DONE: frequency subtable order (1000/37= 845 -> 495 us), tests scratch path (testlib.scratch_dir); divisor-sized grid investigated, not built
        |
  v3.3 (RELEASED 2026-12-25, tag v3.3, D64)
        |               DONE: null-slot pre-pass (KDIV_NULLS), K = 2 dummy column; same output, faster division
        |
  v3.4 (release date 2026-12-25, tag v3.4, D65)
        |               DONE: row-ripple multiplication (MUL_CARRY removed, four lookups), MUL_CSA rules in frequency order; same output, faster long x
        |
  v4.0 (release date 2026-12-26, tag v4.0, D66 to D68)
        |               DONE: 80 subtables freed (D66); x running-total register, 20 x 20 about 4.5 times faster (D67);
        |               shared glyph-ID layout; serial long division by 2 to 20 digits (D68); test_coverage 4.3 times
        |               faster and run_parallel.py's memory guard re-reads free RAM
        |
  next                  Windows DirectWrite check; v4.0 close-out (the op-share figures from RT12 in docs/releases/v4.0.md); profile the register's next costs (the nested calls in
                        MUL_SHIFT_p and MUL_XB_p drive the 38% op share on HarfBuzz 2.6.4);
                        optional: deduplication of the
                        thesis chapters 5/6 passages
  v4.1 item             raise the HarfBuzz 2.6.4 margin for long-divisor lines (`8/0000000000009=` uses 99.41% of the 1,024-op minimum;
                        2- and 3-digit divisors peak at 58.79%)
  v4.1 item             speed up the abort-engines sweep: it took 77 min wall on v4.0, mostly truncated_fonts() saving 368 prefix
                        copies per style serially (367 rlig lookups, against 48 in v3.4); build the copies in parallel or cache them
  v4.1 item             per-pass profile of the x register on 20 x 20 with lookup_time.py (research/artifacts/v4-mul/layout/);
                        v4.0 has only whole-line timings
  v4.1 item             win back the 8th sanitizer walk (v4.0 has 7, accepted; note: research/artifacts/v4-rc/sanitizer-v41.md): KS_RIPPLE trim (trial-0 trial glyphs, last-subtable
                        identity entries; measured 8 walks on a patched copy, 0 of 100,000 division shapes different) and a
                        possible MUL_ACC entry reduction (MUL_ACC about 804 KB walk work per walk vs 74 KB for MUL_CSA, ESTIMATE)
  v4.1 idea             long-divisor speed: the rival is faster on 20-digit by 20-digit division (515 against 670 µs plain,
                        509 against 608 µs with ss02); look at divisors over about 15 digits
  v4.1 idea             prose with features on costs about 8.6 times features-off (228 us per 2,000 characters, MEASURED by the
                        smartfonts audit; the same in v3.4): the digest skip checks of 373 top-level lookups; see item 6 below
  v4.1 idea             non-computing x lines (an x with no `=`, or invalid operands) are 3 to 36% slower than in v3.4
                        (RT12 phase 1, low severity)
  future                precedence, brackets, DirectWrite study, multi-board fallback
```

Pipeline (lookup order; the v1 shape with the v2 fetch passes):

```
  GLUE (Chrome typing fix) -> TAG(R->L) -> CONFIRM(L->R) -> PAD_OPERANDS -> PAD + RODS(insert)
     -> FETCH_1..4 + NORMALIZE (+,-) / grid (x) / COPY_A (/) -> LOCAL -> RIPPLE(R->L) -> REMAINDER -> ZEROS
     -> SEAL -> REVEAL (pending blocks on HarfBuzz 15.2) -> draw: 7-segment digits, result digits underlined
```

---

## 6. Where it works

| Place | Engine | Status |
|---|---|---|
| Chrome, Edge, Brave, Opera | HarfBuzz | **works**: v1 30/30; v2 release candidate 97/97 (`browsers.json`; Chrome canvas needs `ctx.textRendering = "optimizeLegibility"`, D49) |
| Firefox | HarfBuzz | **works**: v1 30/30; v2 release candidate 89/89 + 2 known width rows. Shapes runs in 32,760-character pieces, and splits at NBSP (no ordinary space on the line) and ZWSP: use Strict there (D50, D51) |
| Safari | WebKit + CoreText | **works** with rule 2 below: v1 28/28; v2 release candidate: WebKit 86/86, CoreText 3,163/3,163 with 3,154/3,154 glyph streams identical to HarfBuzz. Real Safari 17.6 (macOS 14.6.1): 86/86. WebKit splits at SHY and ZWSP too (Regular can show 900 for `1`, SHY, `29+871=`; Strict shows nothing), and draws this font sideways in upright vertical text (cosmetic) |
| TextEdit, Pages, Keynote | CoreText | engine-level tests pass; not yet tried inside the apps |
| Figma, InDesign, LibreOffice, Android | HarfBuzz | expected to work (same engine); untested |
| Printing to PDF | Skia (Chrome), Quartz (WebKit, Safari, Firefox on macOS) | **works (D49)**: the PDF text layer holds the typed text, never the result. Chrome's tagged PDFs carry `/ActualText`; Quartz PDFs read the glyph post names (WebKit 16/16, Firefox 16/16, PDFKit exact). pdfminer and pypdf ignore ActualText and show NULs (no font can fix that) |
| HarfBuzz 15.2 and newer, any very long line | HarfBuzz | **limit (D51)**: an abort stops every lookup, so unrevealed digits draw as pending blocks (▮); never a wrong digit. Keep lines that hold expressions under 10,000 characters |
| CoreText, lines over 10,240 UTF-16 units | CoreText | **limit (D51, RT4 F6)**: no GSUB runs at all: blank, never wrong |
| Word, native Windows apps | DirectWrite | **unknown**: no Windows machine; probably ignores `rlig` by default |
| Native apps on HarfBuzz 2.7 or older (e.g. Ubuntu 22.04 ships 2.7.4) | HarfBuzz | **limit (D41)**: a right-to-left-script run reaches the font reversed. Strict never computes there; Regular shows a false line for an expression typed backwards after RTL text (10 of 10 test lines on 2.6.4). Fine from HarfBuzz 2.8 (3.4.0 to 15.2.0 tested) |
| Any app on HarfBuzz 2.x (output cap 32 x length, 3.x: 64 x) | HarfBuzz | **limit (D38, D52)**: a line of 43 or more packed one-digit sums (`1+1= ` x 43 or more on 2.x) shows no result at all, never a wrong one; v3.0 tiered rods remove this for short sums (a packed line of 172 sums works on 2.6.4); about 23 to 28 or more short two-digit divisions on one line still show nothing |
| Gmail, Google Docs, Tor / Lockdown Mode | none | **cannot work**: no custom web fonts |

**Rules any page using the font must follow** (each was found by testing; rules 7 to 11 were added by RT4, D49 to D51):

1. No normal spaces inside a sum (every browser shapes words separately).
2. Keep a sum on one line and unbroken: `white-space: nowrap; word-break: keep-all`.
   - Without `keep-all`, Safari splits after every `-`, so `3-5=` gives nothing.
   - A sum broken across lines can show a WRONG answer in Chrome.
3. A sum must be one plain text node, with no `<span>`, bold, italic, size change, link, padding or border
   inside it. Safari even splits at colour-only spans. A split inside the first number can show a WRONG
   answer (section 7); use GlyphCalc-Strict where that matters.
4. In right-to-left text, isolate the sum: `unicode-bidi: isolate; direction: ltr`. Use Strict if the page may run on HarfBuzz 2.7 or older.
5. Load the font with `font-display: block` and use the regular weight (synthetic bold leaves gaps in Safari).
6. Do not subset the font with a feature whitelist (it strips the rules).
7. Ship one font file and never slice it by `unicode-range` (it removes the blockers for full-width digits and combining marks). Set `font-synthesis: none`. (D49 C-4)
8. Chrome canvas: set `ctx.textRendering = "optimizeLegibility"` (or `"geometricPrecision"`); by default canvas shapes word by word and every space guard is blind (`2+2= 5` shows 4). (D49 C-5)
9. Join an answer to its `=` with a no-break space, or use `white-space: nowrap`: WebKit shapes each wrapped line alone and drops the trailing space. (D49 C-6)
10. Keep lines that hold expressions under 10,000 characters: Firefox cuts shaping at 32,760, CoreText runs nothing over 10,240 units, dense lines cost about 0.1 ms per character, and HarfBuzz 15.2 shows pending blocks on very long lines. (D51)
11. Printing: use a tagged PDF and an ActualText-aware reader; the result is never in the text layer. (D49 C-1)
12. Strict for untrusted text and for any host that splits runs (Firefox at NBSP and ZWSP; WebKit at elements, SHY and ZWSP).

Font-side rules (built in):
- register every computing lookup under `rlig` only (survives letter-spacing and `font-variant-ligatures: none`;
  using `calt` as well made answers print twice next to Arabic text); display features (`ss01`, `smcp`, `pcap`, `c2sc`, `c2pc`) hold only display lookups
- a first "glue" lookup so Chrome reshapes the whole sum while you type
- no Apple `morx` table (it disables GSUB everywhere)
- no colour layers in the default font (Chrome's high-contrast mode drops colour fonts)
- every internal glyph has zero advance, except the 14 pending-block glyphs (D51); every glyph the cmap does not reach has a `uniXXXX.` post name so PDF text stays clean (D49).

---

## 7. Biggest risks, and what we do about them

| Risk | What happens | What we do |
|---|---|---|
| **Formatting splits a number** (RT1-1) | The font sees only part of the first number, e.g. `29+871=`, and shows a believable **wrong** answer (900). It happens in all 3 browsers. | No font can see across a style change. We ship **two fonts**: Regular (natural syntax, the default the user chose) and Strict (needs `=129+871=` or a leading space, so it gives no answer instead of a wrong one) |
| **Silent GSUB drop** (D21, D23) | ≥ 16,384 rule tables, or too many repeated passes for the table size, and HarfBuzz throws away ALL rules, so the text shows unanswered | Few passes; budget checks in the build; v2 uses 3.79% of the subtable cap (`sanitizer_budget.json`, 621 subtables per walk, 26 spare re-walks) and 8.15% on HarfBuzz 2.6.4, the tightest of six versions (`hb-versions.json`); a canary test fails the build if `1+1=` does not compute (also after OTS, WOFF2 and subsetting) |
| **Engine gives up mid-way** (D23, D33, D51) | Work budget runs out: forward passes stop; backward (Type 8) passes still run up to HarfBuzz 15.1, but **from 15.2 nothing runs after an abort** | Every font must be **abort-exact** (still correct) or **fail-closed** (no answer), **never unsafe** (wrong). Sealed digits that were not revealed draw as pending blocks (▮). Checked by tests on the real engines 2.6.4 to 15.2.0 |
| **Safari growth cap** (D29) | If the glyph count passes 128 × the input length, Safari skips all remaining rules | Per-operation N limits (160 digits for +, 8 fraction digits, 4 operands); `1+1=` grows 48.25x (D53), under the 64x target and the 128x cap |
| **Number formats and look-alikes** (RT1-2, RT4 A) | `1 000+1=`, `0x10+1=`, `4:30+1=`, `10 - 3+2=`, `2·3+4=`, `𝟏29+871=`, `2+2≠5` were misread | A digit then space blocks the match; all keyboard characters, and 162 look-alike signs and foreign digits, are drawn by the font so they block the match too; letters are drawn at least a full stroke from digits; dates and phone numbers are inert (two ASCII `-` in a chain give no result) |
| **Accessibility** (RT1-5) | Screen readers, copy, find-in-page and PDF text never see the answer (fails WCAG 1.3.1) | Inherent. Stated plainly. Not for content where the number matters to assistive technology or as data |
| **DirectWrite unknown** | Office and native Windows apps may not compute | Test on Windows; listed as unsupported until then |

---

## 8. Ethics and dual use

A font that draws numbers which are not in the text can deceive. An invoice could show a total that differs
from its data, and font-based phishing already exists (2019). Our position:
- **Visible by design:** computed digits are always drawn differently from typed ones (underlined).
- **Honest scope:** the README and the thesis say clearly that the answer is not text: copy, search,
  screen readers and PDF text layers see only the typed expression.
- **Dual-use section in the thesis:** a data-dependent display is a new capability compared with ordinary
  "lying glyph" fonts. Describe it, and suggest that renderers or validators could flag fonts whose
  substitutions insert digit glyphs.
- The research question is about **what deployed text engines can compute**. The calculator is the vehicle,
  not a product for financial or safety-critical documents.

---

## 9. The research contribution (after red-team narrowing)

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
   - 7-pass multiplication
   - multi-board (limbs) for engines that cap reach.
3. **The first width-N calculator font that works in unmodified browsers** (Chrome, Firefox, Safari). The only
   earlier adder font (Litherum, 2019) needed a patched HarfBuzz.
4. **A map of the real engine limits, and where engines disagree.** It covers:
   - the sanitizer budgets that silently drop GSUB
   - partial aborts and the three abort-safety classes
   - Safari's 128× growth cap
   - run-splitting rules in each browser
   - the spec's silence on backtrack semantics.

Not claimed: Turing completeness (it is not), arbitrary-size numbers (every font has a maximum N), speed
(both designs take Θ(N²) time for full-width inputs; constant passes buy robustness inside the limits).

---

## 10. Red team: objections and defenses (summary)

The full detail is in the "Red-team round" section of `research/DECISION-LOG.md`.

| # | Objection | Verdict | What changed |
|---|---|---|---|
| RT1-1 | Formatting inside a number gives WRONG answers | CONCEDED | Strict font; host rule 3; the user chose Regular as the default |
| RT1-2 | Number formats misread (`1 000`, `0x10`) | CONCEDED | Blocker rules; full keyboard glyph set |
| RT1-3 | `=` guard bypassed (`2+2= 5`) | PARTLY | Guard extended; worksheets showing answers is intended |
| RT1-5 | Invisible to screen readers and copy | CONCEDED | Ethics and scope statements |
| RT1-6 | High-contrast mode kills colour fonts | CONCEDED | No COLR in the default font |
| RT1-7 | Deception risk | CONCEDED | Ethics section (§8) |
| RT1-8 | Subsetting kills the GSUB | REFUTED for v1 | Canary after subsetting; README warning |
| RT3-1 | "Arbitrary precision" overclaims | CONCEDED | Reworded to "width-N" |
| RT3-2 | Fixed frame is prior art | PARTLY | Contribution narrowed and prior art cited |
| RT3-3 | Formal model not new | PARTLY | Claim becomes "new theorems" |
| RT3-4 | Constant passes do not buy speed | PARTLY | Argued as robustness, not speed |
| RT3-7 | Multiplier compared against a strawman | REFUTED | 7-pass grid; matches Atrubin |
| RT3-9 | Tests miss rules | PARTLY | Exhaustive and coverage tests, independent oracle, no-abort checks |
| RT2 GSUB drop | 6 HarfBuzz versions measured: add 5–7%, N×N multiply 25–33%, transport 86–98% (dropped on 2.6.4); glyph order is the main lever | PARTLY | v1 at 2.2%; CI asserts < 25% on the worst formula; contiguous glyph-ID ranges; transport demoted |
| RT2-1 | Arabic context prints results twice | CONCEDED | `rlig` only, with a regression test |
| RT2-2/3 | Packed runs exhaust the budget; 1,000 multiplications freeze Chrome | PARTLY | Aborts show "?" (fail-closed); N×N multiply not in v1; per-expression cost tracked |
| RT2-4 | hb-subset breaks long operands | CONCEDED | Never wrong (no result); README: pyftsubset only |
| RT2-7 | Canary misses context-dependent failures | CONCEDED | CI adds Arabic, packed-run, subset and misread suites across 6 HarfBuzz versions |

---

## 11. How the plan changed (before -> after)

| Topic | Before (the pasted memo / my first draft) | After (evidence) |
|---|---|---|
| Carry | one lookup per digit | one Type 8 pass for any length (D1) |
| Hard part | carrying | lining up the columns (D2) |
| Syntax | `=129+871;` replaces the text | `129+871=` keeps it and appends the answer (D3) |
| Alignment | N+1 transport passes | abacus frame: 4–9 passes (D4, D19, D28, D31) |
| Reach limit | "~30 digits (64-glyph cap)" | the cap applies only to changed glyphs; reach of 32,000 works (D5, D28) |
| Feature tag | calt | `rlig` only (D7 to D17 to D25) |
| Safari | "may not support Type 8" | supports everything we need; its own limits are documented (D10, D15, D29) |
| Biggest risk | browser support | silent GSUB drop, partial aborts, formatting splits (D21, D23, D33, RT1-1) |
| Two boards | an idea | built and verified; kept as insurance, little speed gain (D6, D33) |
| Multiplication | "~N² passes" | 7 passes (soroban grid) (D30) |
| Contribution | "first formal model, arbitrary precision" | narrowed: new theorems, width-N, cited prior art (RT3) |

---

## 12. Next steps

1. **Done:** the v1 fixes, red teams 1 to 3, and v2: the rod adder with decimals, a signed first number and chains, the soroban-grid multiplier, the bead display, RT4 round 1 and its fixes (D36 to D54).
2. **Done:** RT5, the second red-team round on the fixed build (engines and syntax), fixed in D54, and the orchestrator's full `run_all.sh` re-run on merged main (ALL GREEN, 2,415 s).
3. **Done:** v2.1, exact decimal division (D55, D55a; the orchestrator's full run, real Safari included, ALL GREEN). **Pending:** the `v2.1` tag; Windows/DirectWrite test run (the multiplication grid and the chain passes included), and tests inside TextEdit and Pages.
4. Thesis write-up: model and theorems (research/05), constructions (06, 08), engine limits (01–03), ethics.
5. v3.0 (released 2026-12-24; D56 to D61): tiered rods, `=?`, division by two digits. v3.1 (released 2026-12-24; D62): 3-digit division, unique short glyph names. v3.2 (released 2026-12-24; D63): frequency subtable order, division about 41% faster; the tests' scratch path fixed (`testlib.scratch_dir`); the divisor-sized grid not built. v3.3 (released 2026-12-24; D64): null-slot pre-pass and K = 2 dummy column, division speed, same output. v3.4 (release date 2026-12-25; D65): row-ripple multiplication, MUL_CARRY removed, same output, faster long `×`. v4.0 (released 2026-12-26; D66 to D68): 80 subtables freed, the `×` running-total register, serial long division by 2 to 20 digits, same output for the old range. Next: the Windows DirectWrite check; optional: deduplication of the thesis chapters 5/6 passages. Still research: precedence and brackets.
6. v4 follow-up (optional, after the RC): every top-level lookup costs a digest skip check on every line, about 2 ns each (research/v4-glyph-blocks.md §2; v4-mul has 106 in `rlig`, v3.4 48, the combined font about 373). Nesting the register's top-level passes (one top-level chain calling nested MUL_SHIFT/XB/ACC steps, as D68's KS_SLIDE does) would cut that fixed cost on short lines. Not part of the layout and not a release gate (the gate is the exact walk set plus at most about 3 µs fixed overhead per line).
