# GlyphCalc: a font that does arithmetic

**Status:** v1.0 of the plan. Research is complete (8 tracks), two of three red-team attacks have been answered
(the third is pending), and the v1 font is built (fixes in progress).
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
        17/5=                    -->      17/5=3r2
        1+1=2                    -->      1+1=2        (= already followed by a digit: left alone)
```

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

---

## 4. What each operation costs

N = maximum digits per number. "Passes" = top-level lookups.

| Operation | Example | Best design | Passes | Tested | Practical max N |
|---|---|---|---|---|---|
| Add / subtract | `129+871=` | **v2 built (D36):** rod adder, FETCH_B + FETCH_A read at fixed distance, B hidden by GDEF ligatures | 2 fetch lookups, 19 `rlig` lookups in all | HarfBuzz 267,574 / 267,574 (Regular, `tests/reports/harfbuzz-Regular.json`); research adder 100% to N = 32,000 | **169 built** (CoreText growth 43.5x for `1+1=`); ~230 within one 16 ms frame (est.) |
| × one digit | `1234*7=` | fixed frame (06); **v1 path, removed by D43** (a one-digit B now goes through the grid below) | ~9 (shared) | 100% (v1) | ~253 (Safari) |
| ÷ one digit, remainder | `17/5=3r2` | fixed frame (06) | ~9 (shared) | 100% to N = 120 | ~254 (Safari) |
| Full × | `123*456=` | soroban grid (08) or 2/digit (05) | 7, or 2N+2 | 100% to 16 (grid), 32 (2/digit); **N = 20 grid built (D43): 5 Type 8 lookups, HarfBuzz 267,574 / 267,574 Regular** | ~16–32 (N = 20 built, N = 24 verified in the prototype) |
| Long ÷ | `1000/37=` | SRT grid (conjectured) or 4N+7 | ~8 (conjectured) | design only | ~39 (Safari) |
| Precedence, brackets | `2+3*4=` | chained stages | many | design only | small |

Speed (HarfBuzz 15, my run on `90c18a4`): `12+30=` 56 µs, 20+20 digits 330 µs, 169+169 digits 2.6 ms. The cost
of one expression is O(W²) in the rods' backtrack scans (D38); a cheaper fetch is a v2.x item. A 20 × 20 digit
product takes 4.6 ms to shape (median, `harfbuzz-Regular.json`, D43 build) and `512*512=` 0.36 ms; the cost is O(q·N²).

---

## 5. Roadmap

```
  v1  (built tonight)   + - , x and / by one digit, negatives, E for /0, N = 20
        |               GlyphCalc-Regular (natural syntax) + GlyphCalc-Strict (start marker)
        |
  v2                    DONE: rod adder W = 169 (D36), cost per expression (D38), ss01 beads (D39),
        |                     space runs of any length (D40), Strict off in RTL scripts (D41)
        |                     N x N multiply, N = 20 (D43), signed answer after = guarded (D42)
        |               IN PROGRESS: syntax: decimals 1.5+2.25=, negative first number, 1+2+3= (being integrated)
        |
  v3  (research)        long division (SRT grid), precedence, brackets, formal verification,
                        DirectWrite study, multi-board fallback for engines that cap reach
```

v1 pipeline (lookup order):

```
  GLUE (Chrome typing fix) -> TAG(R->L) -> CONFIRM(L->R) -> PAD + RODS(insert)
     -> READ A, READ B -> LOCAL (+,-,x,/ per column) -> RIPPLE(R->L) -> REMAINDER -> ZEROS / SIGN
     -> draw: 7-segment digits, result digits underlined
```

---

## 6. Where it works

| Place | Engine | Status |
|---|---|---|
| Chrome, Edge, Brave, Opera | HarfBuzz | **works**: v1 30/30; v2 56/56 (`browsers.json`) |
| Firefox | HarfBuzz | **works**: v1 30/30; v2 55/55 + 1 known width row |
| Safari | WebKit + CoreText | **works** with rule 2 below: v1 28/28; v2: WebKit 51/51 + 3 known, CoreText 2,402/2,402 with 2,311/2,311 glyph streams identical to HarfBuzz. v2 in real Safari 17.6 (macOS 14.6.1) 51/51 + 3 known, the same rows as WebKit (2026-12-23, `run_browsers.py --no-demo` on main `c3d29e9`) |
| TextEdit, Pages, Keynote | CoreText | engine-level tests pass; not yet tried inside the apps |
| Figma, InDesign, LibreOffice, Android | HarfBuzz | expected to work (same engine); untested |
| Word, native Windows apps | DirectWrite | **unknown**: no Windows machine; probably ignores `rlig` by default |
| Native apps on HarfBuzz 2.7 or older (e.g. Ubuntu 22.04 ships 2.7.4) | HarfBuzz | **limit (D41)**: a right-to-left-script run reaches the font reversed. Strict never computes there; Regular shows a false line for an expression typed backwards after RTL text (10 of 10 test lines on 2.6.4). Fine from HarfBuzz 2.8 (3.4.0 to 15.2.0 tested) |
| Any app on HarfBuzz 2.x (output cap 32 x length, 3.x: 64 x) | HarfBuzz | **limit (D38)**: a line of many one-digit sums (`1+1= ` x 48 to 51, x 71 to 77 on 2.6.4) shows no result at all, never a wrong one |
| Gmail, Google Docs, Tor / Lockdown Mode | none | **cannot work**: no custom web fonts |

**Rules any page using the font must follow** (each was found by testing):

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

Font-side rules (built in):
- register everything under `rlig` only (survives letter-spacing and `font-variant-ligatures: none`;
  using `calt` as well made answers print twice next to Arabic text)
- a first "glue" lookup so Chrome reshapes the whole sum while you type
- no Apple `morx` table (it disables GSUB everywhere)
- no colour layers in the default font (Chrome's high-contrast mode drops colour fonts).

---

## 7. Biggest risks, and what we do about them

| Risk | What happens | What we do |
|---|---|---|
| **Formatting splits a number** (RT1-1) | The font sees only part of the first number, e.g. `29+871=`, and shows a believable **wrong** answer (900). It happens in all 3 browsers. | No font can see across a style change. We ship **two fonts**: Regular (natural syntax, the default the user chose) and Strict (needs `=129+871=` or a leading space, so it gives no answer instead of a wrong one) |
| **Silent GSUB drop** (D21, D23) | ≥ 16,384 rule tables, or too many repeated passes for the table size, and HarfBuzz throws away ALL rules, so the text shows unanswered | Few passes; budget checks in the build; v2 uses 2.19% of the subtable cap (`sanitizer_budget.json`) and 11.6% on HarfBuzz 2.6.4, the tightest of six versions (`hb-versions.json`); a canary test fails the build if `1+1=` does not compute (also after OTS, WOFF2 and subsetting) |
| **Engine gives up mid-way** (D23, D33) | Work budget runs out: forward passes stop, backward passes still run | Every font must be **abort-exact** (still correct) or **fail-closed** (no answer), **never unsafe** (wrong). This is checked by tests |
| **Safari growth cap** (D29) | If the glyph count passes 128 × the input length, Safari skips all remaining rules | Per-operation N limits (169 for +); short inputs such as `1+1=` are tested |
| **Number formats** (RT1-2) | `1 000+1=`, `0x10+1=`, `4:30+1=` were misread | A digit then space blocks the match; all keyboard characters are drawn by the font so they block the match too |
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

1. Finish the v1 fixes (rlig only, Chrome typing, the Strict font, the RT1 blockers, no COLR) and re-verify in all browsers.
2. Answer red team 2 (robustness and GSUB drop).
3. v2: the 4-pass adder engine, the soroban-grid multiplier, decimals, chains, the bead display.
4. Windows/DirectWrite test run, and tests inside TextEdit and Pages.
5. Thesis write-up: model and theorems (research/05), constructions (06, 08), engine limits (01–03), ethics.
