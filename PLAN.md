# GlyphCalc: a font that does arithmetic

**Status:** DRAFT v0.9. Research is mostly done. The red team is attacking it now. The v1 build has started.
**History of every decision:** [research/DECISION-LOG.md](research/DECISION-LOG.md) (what was there
before, what changed, why).
**Evidence:** `research/01` to `08` (agent reports), `research/RT1-3` (red-team attacks),
`research/artifacts/` (scripts, test fonts, test cases).

---

## 1. The idea in one picture

You type ordinary text. The font itself works out the answer while the text is being drawn.

```
   what you type (the real text)      what you see on screen
   -----------------------------      ----------------------
        129+871=                 -->      129+871=1000
        3-5=                     -->      3-5=-2
        1234*7=                  -->      1234*7=8638
        17/5=                    -->      17/5=3r2
        1+1=2                    -->      1+1=2        (= followed by a digit: left alone)
```

The answer is **drawn by the font**. It is not in the text. Copying the line gives `129+871=`.
No JavaScript, no server: only the font file.

---

## 2. How a font can "compute" at all

When a browser draws text, it sends the characters through a **shaping engine**
(HarfBuzz in Chrome and Firefox, CoreText in Safari). The engine applies the font's **GSUB rules**:
"replace this glyph with that glyph when the neighbours look like this". Fonts normally use
these rules for ligatures (f + i -> fi) and for Arabic letter shapes.

We use the same rules as a tiny computer:

```
  characters --> [ rule pass 1 ] --> [ rule pass 2 ] --> ... --> [ rule pass L ] --> glyphs on screen
                  one "lookup"        one "lookup"                one "lookup"

  each pass walks along the line once and swaps glyphs based on nearby glyphs
  a glyph's NAME is its memory: e.g. "digit 7, column 3, carry 1" is just one more glyph
```

Three facts make it work. All were tested in HarfBuzz and CoreText (research/01, research/02):

| Fact | Plain English | Why we need it |
|---|---|---|
| A left-to-right pass can see its own earlier changes | like reading a line and remembering what you already wrote | passing information along a number |
| A right-to-left pass (Type 8) can do the same, backwards | carry ripples from the ones column leftwards in ONE pass | carrying 1 in addition |
| A rule can look far back or ahead (1,000+ glyphs) but can only change ≤ 64 at once | long arms, small hands | reading a digit that sits far away |

There is no loop. The number of passes is fixed when the font is built. So the font is **not** a
general computer. It is a fixed pipeline, a bit like a circuit with a fixed number of layers.

---

## 3. The hard problem, and the abacus trick

Carrying is easy (one backwards pass). The hard part is **lining up the columns**:

```
   1 2 9 + 8 7 1 =
       ^       ^          the ones digits are far apart, and how far depends on the
                          lengths of the numbers, which change with every input
```

**First design (baseline): move one digit per pass.** It works (research/07: 6,902/6,902 tests in
Chrome and Firefox), but it needs one pass per digit, slows down as N², and with many identical passes the font
can be silently rejected (see section 7).

**Abacus trick (adopted).** An abacus has fixed rods, so columns always line up. We do the same:

```
 step 1  TAG       count each digit's position, from the right (one backwards pass)

                   1   2   9   +   8   7   1   =
                   A3  A2  A1  op  B3  B2  B1  eq

 step 2  PAD       pad both numbers to the same width W with invisible zeros,
                   and add W+1 empty answer "rods" after =

                   0 0 ... 1 2 9  +  0 0 ... 8 7 1  =  [ ][ ] ... [ ][ ][ ]
                   |<---- W ---->|   |<---- W ---->|     |<---- W+1 ---->|

 step 3  SUM       every rod looks back a FIXED distance to its two digits
                   (same distance for every rod: that's the point)

                        a_k ------------- 2W+2 glyphs back ----------------+
                        b_k ------------- W+1 glyphs back -----------+     |
                                                                     v     v
                                                                   rod k = a_k + b_k

 step 4  CARRY     one backwards pass ripples the carries, like a soroban

 step 5  TIDY      hide leading zeros; for negatives take the ten's complement and draw "-"
```

Result: **addition takes about 7 passes, whatever the number of digits** (verified at 8, 20, 50 and 100 digits;
research/01 §11, research/06). The cost moves from "more passes" to "longer reach", and reach is cheap.

---

## 4. What each operation costs

N = maximum digits per number. "Passes" = rule passes (lookups).

| Operation | Example | Passes | Tested | Speed |
|---|---|---|---|---|
| Add / subtract | `129+871=` | ~7, any N | 100% at N = 8–100 | 50 digits ≈ 0.9 ms |
| × one digit | `1234*7=` | setup + 3 | 100% at N = 8–50 | fast |
| ÷ one digit (with remainder) | `17/5=3r2` | ~7, any N | 100% at N = 5–120 | fast |
| Full × (N by N) | `123*456=` | 3N+5 | 100% at N = 3–30 | 20×20 ≈ 22 ms (grows like N³) |
| Long ÷ (multi-digit divisor) | `1000/37=` | ~4N+7 | design only | unknown |
| Precedence, brackets | `2+3*4=` | many | design only | unknown |

Speed baseline: each pass costs about 0.17 microseconds per glyph in HarfBuzz.

---

## 5. Roadmap

```
  v1  (tonight)  + - , x and / by one digit, negatives, E for /0, N = 20
        |
  v2             full x (N <= 20), decimals 1.5+2.25=, negative first number, 1+2+3=
        |
  v3  (research) long division, precedence 2+3*4=, brackets, multi-board (limbs) for huge N,
                 abacus/bead display mode, formal proofs
```

v1 pipeline (lookup order):

```
  TAG(R->L) -> CONFIRM(L->R) -> PAD+SLOTS(insert) -> SUM/MUL/DIV(L->R) -> CARRY(R->L)
            -> SIGN(L->R, R->L) -> LEADING ZEROS(L->R) -> draw (7-segment digits, COLR "LCD" colour)
```

---

## 6. Where it works

| Place | Engine | Status |
|---|---|---|
| Chrome, Edge, Brave, Opera | HarfBuzz | works (screenshots checked) |
| Firefox | HarfBuzz | works (screenshots checked) |
| Safari, macOS/iOS apps | CoreText | GSUB behaves identically (65/66 cases); full font being tested |
| Figma, InDesign, LibreOffice, Android | HarfBuzz | expected to work (same engine), untested |
| Word, native Windows apps | DirectWrite | **unknown**: no Windows machine; Type 8 and long reach unconfirmed |

**Rules any page using the font must follow** (each one was found by testing):

1. No normal spaces inside a sum. Every browser shapes words separately (a no-break space is fine).
2. Keep a sum on one line: `white-space: nowrap` **and** `word-break: keep-all`. A sum broken across lines
   can show a WRONG answer in Chrome. Without `keep-all`, Safari splits the sum after every `-`, so `3-5=`
   gives no answer.
3. In right-to-left text, isolate the sum: `unicode-bidi: isolate; direction: ltr`.
4. The rules are registered under `rlig` **only**. It survives letter-spacing and
   `font-variant-ligatures: none` in every browser. Registering under `calt` too made the answer print twice
   next to Arabic text (D25).
5. Never add an Apple `morx` table to the font: it makes Safari and HarfBuzz ignore all GSUB.
6. Inside a sum, change only colour or background. Bold, italic, size, padding or a border cut the sum in two.
7. The font's first rule "glues" neighbouring sum characters together. Without it, Chrome never shows the
   answer while you are typing, because it only reshapes the end of the text (D26).

---

## 7. Biggest risks (and what we do about them)

| Risk | What happens | Mitigation |
|---|---|---|
| **Silent GSUB drop** (D21, D23) | If the font has ≥ 16,384 rule tables, or too many repeated passes for its size, HarfBuzz throws away ALL rules. The text then shows with no answer and no error. | Few passes (abacus design); budget checks in the build; a "canary" test that fails the build if `1+1=` doesn't compute |
| **Half-finished computation** (D23) | If an internal limit is hit mid-way, forward passes stop but backward passes still run. That can produce a WRONG answer. | Large headroom (more than 10×); stress tests with huge inputs |
| **The font "lies"** | The screen shows a number that isn't in the text (copy/paste, screen readers, search all see the source) | Document clearly; research ethics section; the answer is visually distinct (LCD style) |
| **DirectWrite unknown** | Office and native Windows apps may not compute | Test on Windows; mark as unsupported until then |
| **Line breaks** | Wrapped sums are reshaped in pieces | `white-space: nowrap` (rule 2) |

The red team is attacking all of these, plus novelty and theory. See section 9.

---

## 8. The research contribution (thesis framing, to be challenged)

1. **A formal model.** A font = a fixed chain of finite-state "transducer" passes, so it computes a bounded
   (rational) function. No peer-reviewed work formalises this yet (research/04, research/05).
2. **The fixed-frame (abacus) construction.** Padding to fixed width turns variable-distance pairing into
   fixed-distance pairing, so + − ÷1 take a constant number of passes and N×N × takes O(N) instead of O(N²).
3. **The first working arbitrary-length (up to N) calculator font in unmodified browsers.** The only earlier
   adder font (Litherum, 2019) needed a patched HarfBuzz.
4. **An engineering map of real limits.** Sanitizer budgets, silent failure modes and cross-engine
   agreement, all measured.

Not claimed: Turing completeness (it is not), arbitrary-size numbers (there is always a maximum N).

---

## 9. Red team and defense

_Filled in after the red-team round: each objection, our defense, the verdict, and what changed._
_See research/RT1-3 and the "Red-team round" section of research/DECISION-LOG.md._

---

## 10. Still pending

- research/03 browser integration (Chrome/Firefox details), research/05 theory and bounds,
  research/08 abacus and multi-board results.
- v1 build + tests (glyphcalc/), demo page and README.
