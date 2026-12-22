# 08: Abacus arithmetic and unconventional number representations

Track: the "out-of-the-box" question, "does abacus math work?"
Prototype: `prototype-abacus/` (build scripts, tests, results JSON, demo pages, Chrome screenshots).
Toolchain: python3.12, fontTools 4.53.1 (feaLib), hb-shape 14.2.1 (Homebrew), uharfbuzz 0.57.0
(bundles HarfBuzz 15.0.0), CoreText via `hb-shape --shaper=coretext` (macOS 14.6.1),
and headless Google Chrome.

Status labels: **VERIFIED** = built and tested against Python big integers. **SOURCED** = read in
HarfBuzz 14.2.1 source. **ANALYSIS** = argued on paper, not built.

---

## 0. Summary

| Question | Answer |
|---|---|
| Does the abacus "fixed frame" beat the baseline's N+1 transport passes? | **Yes. VERIFIED.** It needs a constant 5, 7 or 8 GSUB passes for `+` and `-` (negative results included), independent of N and W. All of the variable-distance pairing collapses into constant-offset windows. |
| Max frame width W | **No engine limit in HarfBuzz.** `HB_MAX_CONTEXT_LENGTH = 64` limits only the *input* sequence, never backtrack or lookahead (SOURCED). We tested up to **W = 1024** (backtrack 1026). Practical limits: shaping cost about O(W²) per expression (2 ms at W=128, 30–60 ms at W=512, 110 ms at W=1024); glyph IDs (W ≤ ~3,200); feaLib build time and memory (W=512: 83 s, 3 GB). **CoreText:** long backtracks work (514 tested), but it **aborts GSUB once glyphs > 128 × input characters**, so W ≤ 507 for `0+0=`. |
| Bi-quinary / soroban encoding, complement rules | **They only change the picture.** No reduction in passes, glyphs or rules (§5). The real abacus lesson is "every rod always holds a single digit; overflow goes to the neighbour". That is the carry-save closure that makes multiplication work (§6). |
| Multiplication in constant passes? | **Yes, with a 2-D soroban grid. VERIFIED.** 7 passes. Exhaustive at W=2 and W=3 (1.23 M cases), random up to W=16. A single "rod k sums all a_i·b_j" pass is impossible with poly rules. The grid replaces it with W² hidden cells and constant-distance windows. Binding limit: **HarfBuzz `max_ops`**, W ≲ 22 for worst-case inputs. |
| Multi-board ("two abacus boards": W = B boards × W_b rods, per-board mark-filtered reads) | **Works. VERIFIED** on HarfBuzz 15, hb-shape 14.2.1 and CoreText, exhaustive at W=3 with 3 one-rod boards. It costs **2B + 6 passes** (not B + const), and every lookup's visible window is W_b. It buys bounded context, insurance against an engine that caps backtrack, but only 1.1–1.4× speed: filtering still walks the skipped glyphs. Not needed on HarfBuzz or CoreText (§6A). |
| Residue number system | No. Carry-free `+` and `×`, but converting back to decimal costs more than the whole adder. |
| Casting out nines | Cheap (1–2 passes) as an optional visible check digit. Low value. |
| Unary / tally | No. 10^W glyphs. |
| Slide rule / number line with GPOS | A novelty: an approximate or tiny-range answer, drawn rather than computed. Not built. |
| Result drawn as a soroban | **Built** (`ss01`). One Type 1 lookup, 10 bead glyphs. Works in Chrome (screenshot). |

Other agents reached constant-pass **addition** independently: see `05-theory-and-bounds.md` §0.1 (a
4-lookup adder with only 106 glyphs, which beats this prototype's 20W position tags) and
`01-harfbuzz-semantics.md` row A. This document adds:
- the abacus framing, and the GDEF-mark trick that makes the second distance constant without padding;
- three fully validated add/sub variants. The 5-pass subtraction with negative results is *built*
  here, while `05` §5 has it as CONSTRUCTED;
- the CoreText 128× growth cap;
- a **verified constant-pass multiplier** (`05` §6.2 lists O(1)-pass multiplication only as
  "Barrington, impractical");
- the HarfBuzz `max_ops` limit on that multiplier;
- verdicts on the unconventional representations.

---

## 1. Why an abacus helps: rods give constant distances

The baseline needs one "transport" pass per column. In `A op B =`, the distance between a_k and b_k
is `|B| + 1`, which varies from one input to the next. A GSUB rule has a fixed shape: its backtrack
and lookahead are fixed-length sequences of glyph classes. So no single rule can pair a_k with b_k
for every input length.

An abacus has a fixed number of rods, and the rod for column k is always in the same place. We copy
that: insert exactly **W+1 result rods** after `=`, however long A and B are. Then:

```
text order  ─────────────────────────────────────────────────────────────────────────────▶
            a_{L-1} … a_1  a_0   op   b_{M-1} … b_1  b_0   =   R_W  R_{W-1} … R_c … R_1  R_0
            \___ A (1..W) ___/        \___ B (1..W) ___/       \______ W+1 rods (fixed) ______/
```

**Distance rod → b (always W+2).** Counting back from R_c: W−c rods, then `=`, then c digits of B,
then b_c.

```
   b_c  b_{c-1} … b_0   =   R_W … R_{c+1}   R_c
    ▲   \__ c glyphs _/  1   \_ W-c rods _/   │
    └──────────────── W+2 back ───────────────┘          (independent of |A|, |B| and c)
```

**Distance rod → a (always W+1, if B, op and = are invisible).** During the computation the B digits,
the tagged operator and the tagged `=` are GDEF class 3 (marks). An `IgnoreMarks` lookup skips them,
so it sees only `a_{L-1} … a_0 R_W … R_0`:

```
   a_c  a_{c-1} … a_0   [op B… = skipped]   R_W … R_{c+1}   R_c
    ▲   \__ c glyphs _/                     \_ W-c rods _/   │
    └───────────────────── W+1 back (marks skipped) ─────────┘
```

So **one chain-context rule per digit value reads column c for every c at once**. The rod's own glyph
records which operator and which b digit it has. A missing digit (c ≥ |A| or c ≥ |B|) means the
window lands on a glyph outside the class, so a fallback rule with no context supplies 0. Neither
operand needs padding.

The marks are temporary. The FINAL pass maps every internal glyph back to a base glyph, so no mark
survives to positioning. That matters because HarfBuzz zeroes mark advances by GDEF at positioning
time (`05` §1, VERIFIED there).

Real trace, compact variant, W = 4, `129+871=` (`hb-shape --trace`):

```
TAG      [A.1.p3|A.2.p2|A.9.p1|op.plus|B.8.p3|B.7.p2|B.1.p1|eq.tag]
CONFIRM  [… |eq.tag|rod.plus|rod.plus|rod.plus|rod.plus|rod.plus]                 (+W+1 rods)
READ_B   [… |eq.tag|rb.plus.0|rb.plus.0|rb.plus.8|rb.plus.7|rb.plus.1]            (b_c onto rod c)
COMPUTE  [… |eq.tag|k.c0.z0.0|k.c0.z0.1|k.c1.z0.0|k.c1.z0.0|k.c1.z1.0]           (a_c, carry ripple R→L)
FINAL    [one|two|nine|plus|eight|seven|one|equal|res.blank|res.1|res.0|res.0|res.0]
```

`5-7=` (negative result, compact):

```
COMPUTE  [A.5.p1|op.minus|Bm.7.p1|eq.tag|k.cn1.z0.9|k.cn1.z0.9|k.cn1.z0.9|k.cn1.z0.9|k.cn1.z0.8]
FINAL    [five|hyphen|seven|equal|res.minus|res.blank.N|res.blank.N|res.blank.N|res.2.N]   →  "5-7=-2"
```

---

## 2. Engine facts that decide the maximum W

### 2.1 HarfBuzz (SOURCED, 14.2.1)

| Fact | Source |
|---|---|
| `HB_MAX_CONTEXT_LENGTH = 64` | `src/hb-limits.hh:57-58` |
| Applied to the **input** count only: `match_input` | `hb-ot-layout-gsubgpos.hh:1384` |
| Applied to the input count only: `context_apply_lookup` and `chain_context_apply_lookup` | `:2064`, `:3209` |
| `match_backtrack` and `match_lookahead` loop over `count` with no cap | `:1621-1690` |
| Also limited: the growth of nested-lookup positions (`delta + count`) | `:1936` |
| `max_ops = max(4096·len, 65536)` and `max_len = max(256·len, 65536)`, where `len` = input characters | `hb-buffer.cc:326-339`, `hb-limits.hh:31-48` |
| `max_ops` is charged per nested-lookup call | `hb-ot-layout-gsubgpos.hh:701` |
| `max_ops` is also charged per unsafe-to-break flagging of a matched span (`end-start`), but **spans > 255 are skipped and cost nothing** | `hb-buffer.hh:499, 659` |

Empirical results:
- HarfBuzz 15.0 (uharfbuzz): backtrack length 1026 at W=1024.
- HarfBuzz 14.2.1 (hb-shape): backtrack 66 at W=64, and 255/256 at W=253/254 (probe fonts).

All results were correct.

### 2.2 OpenType format and toolchain

- Backtrack and lookahead counts are uint16. A Format 3 subtable stores 2 bytes per position and uses
  16-bit offsets, so a single window can be at most about 32 K positions.
- A lookup's subtables must fit in 64 KB unless the lookup is an Extension (Type 7). fontTools
  promoted the big lookups to Type 7 automatically at save time. W=512 compact and W=1024 split both
  contain Type 7 lookups and work.
- **fontTools bug (4.53.1):** when one chain lookup's candidate subtables exceed 64 KB,
  `otlLib.builder.ChainContextualBuilder.getCompiledSize_` crashes with
  `'OTTableWriter' object has no attribute 'name'` *before* the Extension promotion happens. Our first
  READ_A (400 rules, one per (a,b,prev)) hit it at W=100. Fix: class-to-class rules (input class =
  the ten rb glyphs, output class = the ten results) cut it to 46 rules. The `split` variant cuts it
  to 11.
- Glyph IDs ≤ 65,535. The add/sub fonts use 20W position-tagged operand glyphs (30W in compact),
  which gives W ≤ ~3,250 (merged/split) or ~2,170 (compact). `05`'s 106-glyph adder shows the tags
  can be avoided.
- Build cost (feaLib): W=128 takes 1.3–4.5 s. W=512: 23 s (split), 53 s (compact), 83 s and 3.0 GB
  RSS (merged). W=1024 split: 93 s.

### 2.3 CoreText (VERIFIED, new)

- **Long backtracks work.** These all pass:
  - W=16/64, all variants: 1000–2000 valid cases plus invalid, multi-expression and fuzz cases;
  - W=128, merged and compact: 200 valid cases each;
  - W=256, split: 60 cases;
  - multiplication W=8 and W=16.
- **Growth cap: CoreText stops applying GSUB lookups once the glyph count exceeds 128 × the number of
  input characters.**
  - With W=507, `0+0=` grows from 4 characters to 512 glyphs and works. With W=508 it grows to 513:
    the insertion happens, then *every later lookup is skipped* and the raw internal glyphs are
    displayed.
  - `00+0=` with W=508 (514 glyphs from 5 characters) works, so the cap is a ratio, not an absolute
    count.
  - Consequence: add/sub W ≤ 507. Multiplication, whose growth is about 2W for `9*999…9=`, should
    stay below W ≈ 60 on Apple platforms (estimate; verified only to 16).
- Characters the font lacks behave differently, as expected: font fallback splits the run. So under
  CoreText, `x1+2=` computes (`1+2=` is a separate run) while HarfBuzz alone treats the `.notdef` as a
  blocker. Browsers behave like CoreText here. The tests use `--no-unmapped` for that reason.

### 2.4 What if an engine *did* cap backtrack at 64?

Not HarfBuzz or CoreText. DirectWrite is untested, and this is a defensive design note.

- The widest window is READ_B's W+2, so a single frame allows W ≤ 62.
- **Mark-filtering groups raise this. Now BUILT and VERIFIED as the multi-board variant, §6A.**
  - Make all A tags and rods marks, and split them into k groups by position. Position tags already
    make these different glyphs, and the Type 2 insertion can emit `rod.g1 … rod.gk`.
  - Run each READ pass once per group with `UseMarkFilteringSet = group g`. Group g's window then
    contains only group g's A digits and rods, so the distance is W/k + 1.
  - Result: W ≈ 62·k with 2k read passes. Still constant for fixed k.
- Interleaving or "relay" rods do *not* help. In the sequence `[A digits][rods]`, a_c and R_c are
  always separated by the W other columns, so a relay row inserted elsewhere inherits the same gap.

---

## 3. The prototype

### 3.1 Syntax and validation (all variants)

- An expression is `A op B =`. A and B are maximal digit runs of 1..W digits (leading zeros allowed),
  and op is `+` or `-` (`*`/`×` in AbacusMul).
- `=` must not be followed by a digit, and A must start the text or follow a space.
- Anything else stays **untouched**, including:
  - `1+2`, `1+2=3`, `+1=`, `1+=`, `1++2=`, `1+2+3=`, `1.5+2=`, `-1+2=`, `1 + 2 =`, `1+2=3+4=`;
  - operands of W+1 digits.
- Several expressions can share a line (`12+3= 45-67= 7-7=`).
- Validation uses two passes:
  - **TAG** (Type 8, right to left) tags `=`, then B digits with their position from the right
    (p = 1..W, so a (W+1)-th digit stays raw), the operator, and A digits;
  - **CONFIRM** (Type 6, left to right) reverts the whole chain to raw glyphs unless every element's
    predecessor is the right kind. "Blocker" = every glyph except space and A tags.

### 3.2 Three variants (all VERIFIED)

| Pass | merged (7) | split (8) | compact (5) |
|---|---|---|---|
| 1 | TAG (T8) | TAG | TAG |
| 2 | CONFIRM (T6) | CONFIRM | **CONFIRM + rods**: B digits after a valid `-` are re-tagged `Bm`, so `=` sees its operator in its predecessor and calls the Type 2 rod insertion in the same pass |
| 3 | RODS: T6, `UseMarkFilteringSet [op =]`, so B is skipped and `=` sees op directly; calls the Type 2 insertion | RODS | READ_B (T6, window W+2) |
| 4 | READ_B (T6, window W+2) | READ_B | **COMPUTE** (T8, IgnoreMarks): reads a_c W+1 back, b from its own glyph, carry/borrow and an "all lower digits are 0" flag from the right neighbour (lookahead), all in one pass |
| 5 | **READ_A + sign** (T6, IgnoreMarks, window W+1): 46 class-to-class rules keyed by (a, previous rod's sign mode U/P/N) | READ_A (11 rules: copies a) | **FINAL**: top borrow −1 gives `−` on the top rod and negative mode; digit = (10−d) mod 10 if all lower digits are 0, else 9−d (ten's complement, chosen per digit); blank leading zeros; clean up |
| 6 | CARRY (T8): ripple, sign flag propagates left, top rod becomes `−` | COMBINE (T6, window 1): s = a±b, sign | |
| 7 | FINAL: blank leading zeros (zero width), clean up | CARRY | |
| 8 | | FINAL | |
| + | BEADS (`ss01`, T1) | BEADS | BEADS |

The sign for subtraction (merged and split) comes from a left-to-right automaton over the rods. The
first non-zero column s_k = a_k − b_k decides the sign: |Σ_{j<k} s_j·10^j| < 10^k, so the most
significant non-zero column always wins. In negative mode the rod stores −s, so CARRY always
computes a magnitude. The compact variant replaces this with a borrow ripple plus a per-digit ten's
complement selection. Every digit's complement depends only on (its digit, "are all lower digits
zero?"), and the right-to-left COMPUTE pass already knows the second.

### 3.3 Display

- Operands keep their glyphs (the tagged forms are composites of the plain digits).
- Result digits are separate glyphs with an underline.
- Leading zeros become a zero-width blank, so `=  1000` renders as `=1000`. A negative result puts `−`
  on the top rod, followed by zero-width blanks.
- Feature `ss01` maps result digits *and* the leading blanks to soroban rods, giving one bead rod per
  frame column. So the W+1 fixed rods literally appear as an abacus (screenshot §4.4).

---

## 4. Results

### 4.1 Correctness

- Reference model: `test_font.reference_render`, a Python reimplementation of the syntax that uses
  big integers.
- Each random run mixes four groups: valid `+`/`-` (with 15% leading-zero operands and max-width
  edge cases such as `9…9+9…9=`, `0-9…9=`, `1-10…0=`), the invalid list, multi-expression lines,
  and fuzz strings over `0-9 + - = . x space`.
- Result JSON for every run is in `prototype-abacus/results/`.

| Engine | Variant / W | Cases | Pass |
|---|---|---|---|
| uharfbuzz (HB 15.0) | merged, split, compact × W = 4, 16, 32, 64 | 4,827 each (3000 valid incl. edge cases + 27 invalid + 300 multi + 1500 fuzz) | **100%** |
| uharfbuzz | merged/split W=128 (827), compact W=128 (507), all three at W=256 (184–507), W=512 (82–127), split **W=1024** (67) | 3,500 total | **100%** |
| uharfbuzz, **exhaustive** | W=2, every operand string of 1–2 digits incl. leading zeros, both ops, all 3 variants | 3 × 24,200 | **100%** |
| uharfbuzz, **exhaustive** | W=3 compact (every pair of 1–3-digit strings, both ops) | **2,464,200** | **100%** |
| hb-shape 14.2.1 | merged W=16, 64; split W=64; compact W=16, 64 | 1,627–3,225 each | **100%** |
| CoreText | merged and compact W=16; all variants W=64; merged and compact W=128; split W=256 | 125–3,225 each (W=128: 345, W=256: 125) | **100%** with `--no-unmapped`. Without it, only `.notdef`-prefixed cases differ (font fallback, §2.3) |
| CoreText | merged W=512 | 65 | 62: the 3 failures are short inputs over the 128× growth cap |
| Chrome (headless, HarfBuzz) | compact W=16 + AbacusMul W=8 | visual | correct, see `prototype-abacus/demo/chrome-W16-compact.png` |

### 4.2 Size and pass metrics

"Lookups" counts LookupList entries. That is the top-level passes, plus the Type 2 insertions, plus
the anonymous single-substitution lookups that feaLib generates for inline `by` in chain rules. Only
the top-level ones are passes over the buffer.

| Variant | W | Passes | Lookups | Subtables | Glyphs | TTF bytes |
|---|---|---|---|---|---|---|
| merged | 16 | 7 | 53 | 158 | 492 | 25,392 |
| merged | 64 | 7 | 53 | 254 | 1,452 | 69,168 |
| merged | 128 | 7 | 53 | 382 | 2,732 | 128,116 |
| merged | 512 | 7 | 53 | 1,150 | 10,412 | 507,336 |
| split | 16 | 8 | 37 | 110 | 692 | 27,992 |
| split | 64 | 8 | 37 | 206 | 1,652 | 68,888 |
| split | 1024 | 8 | 37 | 2,126 | 20,852 | 964,392 |
| compact | 16 | **5** | 26 | 174 | 615 | 34,280 |
| compact | 64 | **5** | 26 | 270 | 2,055 | 102,536 |
| compact | 512 | **5** | 26 | 1,166 | 15,495 | 794,160 |
| AbacusMul | 8 | 7 | 61 | 513 | 1,048 | 70,492 |
| AbacusMul | 16 | 7 | 61 | 529 | 1,208 | 98,288 |
| AbacusMul | 32 | 7 | 61 | 561 | 1,528 | 170,140 |

The subtable count grows with W only because TAG has one Type 8 subtable per position (2W+6).

### 4.3 Shaping time (uharfbuzz, mean µs per expression `A±B=` with N-digit operands)

| W | N=1 merged | N=W merged | N=1 split | N=W split | N=1 compact | N=W compact | no-expression control, N=W |
|---|---|---|---|---|---|---|---|
| 8 | 17 | 20 | 16 | 20 | 28 | 33 | 5 |
| 16 | 42 | 51 | 39 | 52 | 80 | 93 | 16 |
| 32 | 119 | 161 | 114 | 164 | 258 | 298 | 58 |
| 64 | 392 | 545 | 380 | 542 | 903 | 1,034 | 224 |
| 128 | 1,430 | 1,995 | 1,399 | 1,993 | 3,375 | 3,900 | 855 |

- The cost is about **O(W²) per expression and almost independent of N**. Every rod scans its window
  for every candidate rule, whatever the operand length.
- The control column is TAG's cost: one Type 8 subtable per position makes it O(N·W) for digit runs
  even when no expression is present.
- Compact has the fewest passes but is the slowest. Its Type 8 core has 88 long subtables, and every
  rod walks the window for about 44 of them.

**Versus the baseline prototype** (`prototype/build/GlyphCalc-N*.ttf`, read only, same harness).

| W = N | baseline, 1-digit operands | baseline, N-digit operands | abacus merged, 1 digit | abacus merged, N digits |
|---|---|---|---|---|
| 10 | 19 µs | 60 µs | 20 µs | 24 µs |
| 20 | 37 µs | 193 µs | 53 µs | 67 µs |
| 50 | 99 µs | 1,086 µs | 247 µs | 338 µs |
| 100 | 219 µs | 4,234 µs | 888 µs | 1,232 µs |

The fixed frame is **3.4× faster for full-width operands** at N=100 (7 passes vs 2N+9 lookups in the
feature). It is **4× slower for short operands**, because the frame is always fully computed (the
abacus has all its rods even for 2+2). The baseline has a constant 869 glyphs. The abacus fonts
grow by 20W because of the position tags.

### 4.4 Demo

`prototype-abacus/demo/chrome-W16-compact.png` is headless Chrome with a fresh profile. It shows:
- `129+871=1000`, `5-7=-2`, `100-99=1`, `0-9999999999999999=-9999999999999999`;
- `9999999999999999+9999999999999999=19999999999999998`, three expressions on one line, and an
  invalid `1+2=3` left alone;
- soroban rods (`ss01`) for `129+871=`, `5-7=`, `4096+4096=`;
- AbacusMul: `12*34=408`, `129×871=112359`, `99999999*99999999=9999999800000001`,
  `31415926*27182818=853973398759468`.

All are correct.

---

## 5. Bi-quinary (soroban) encoding and complement rules: an honest verdict

In GSUB, a digit's internal state is a glyph identity, an arbitrary symbol. Costs come from four
places:
1. the number of passes;
2. the number of distinct state glyphs;
3. rules × window length per pass;
4. glyph-sequence length (which sets every window).

| Abacus feature | Effect in GSUB |
|---|---|
| **Bi-quinary in one glyph** (state named "heaven bead + k earth beads") | Pure renaming. Still 10 states per digit, same rules. **Picture only.** |
| **Bi-quinary as two glyphs per rod** (a 2-state 5-bead glyph and a 5-state 1-bead glyph) | Doubles the sequence length, so every window and the Type 2 insertion double. A column update must now rewrite two positions. The tagged-digit inventory drops from 10W to 7W glyphs, but the operands still need position tags, and the windows cost more than the glyphs saved. **Worse.** |
| **Complement rules** ("+7 = +10 −3", "+4 = +5 −1") | They let a human avoid memorising a 10×10 table, and they keep every rod at ≤ 9 *immediately*. The "+10" is a write-back to the rod on the left, which is already processed. GSUB cannot write back: a pass only rewrites the glyph under the cursor. So the "+10" still has to travel as a carry, which is exactly the Type 8 ripple we already have. The addition table costs 10 class-to-class rules per read pass in this font, so there is nothing to save. **Picture only.** |
| **Fixed number of rods** | **The real win.** It is the whole fixed-frame construction (§1). |
| **"A rod never holds more than one digit; overflow moves to the neighbour"** | **The second real win.** As a *carry-save pair* (low ≤ 9, high ≤ 9, and low + a·b + high ≤ 99) it keeps the multiplication grid's state space at 100 per cell, however many partial products a column sums (§6). |

---

## 6. Abacus multiplication

### 6.1 Why "rod k sums all a_i·b_j with i+j=k" cannot be a single pass

- The rod for product column k depends on 2(k+1) digits and on all lower columns through the carries.
- A chain rule is a product of per-position classes, so one rule tests one "cube".
- Expressing Σ_{i+j=k} a_i·b_j mod 10, with its carry-in, as a union of cubes needs exponentially many
  cubes in k. The function is not even locally decomposable: it contains the parity of k products.
  `05` makes the same point for its Conjecture 2.
- Read windows of fixed length per *row* exist: in row j, a_{k−j} is a constant distance from rod k.
  But b_j is not, because it is a variable distance from rod k. A soroban user keeps b_j "in the
  head"; a font has no head.

### 6.2 The 2-D soroban grid. VERIFIED, 7 passes

The trick: give each partial-product row its own rods, as a soroban user does when laying out the
partial products. **Every B digit b_j inserts a row of 2W hidden cells after itself** (Type 2, in the
CONFIRM pass). Cell (j, k′) holds a_{k′}·b_j, which belongs to product column k′+j. With a row length
of 2W+1 (the cells plus the B digit), every dependency is at a constant distance:

```
 A   op   b_{M-1} [c c c … c]  …  b_1 [c c c … c]   b_0 [c c c … c]   =   R_{2W-1} … R_0
                  k'=2W-1 … 0                          (last row, parity L)   \__ 2W rods __/

 cell (j,k') reads:                                   distance back
   a_{k'}   from the cell straight above (j+1,k')      2W+1
   a_{k'}   from A itself if j is the top row          2W+2   (through b_top and op)
   b_j      from its left neighbour (row head/cell)     1
   low  of column k   from (j+1, k'-1)                 2W
   high of column k-1 from (j+1, k'-2)                 2W-1
 rod R_K reads last-row cell (0,K)                     2W+1
```

Rows alternate between three glyph families: L (j=0), O (odd j) and E (even j ≥ 2). Then the
window for "row above" can never match a cell of the current row at the row boundary.

| Pass | Type | Does |
|---|---|---|
| TAG | 8 | as for addition, op ∈ {`*`, `×`} |
| CONFIRM | 6 | validates; every valid B digit gets its row (Type 2); `=` gets 2W rods |
| FILL_B | 6 | cell gets b_j from its left neighbour (window 1, 10 rules) |
| FILL_A | 6 | cell gets a_{k′} from above (2W+1) or from A (2W+2) (63 rules) |
| CSA | 6 | carry-save: (low′, high′) = divmod(low_above + a·b + high_aboveright, 10), which is ≤ 99 (333 rules) |
| GRID_CARRY | 8 | last row: digit = low_K + high_{K−1} + carry (21 subtables) |
| FINAL | 6 | rods read the last row (2W+1 back), leading zeros blank, grid hidden (zero width) |

Trace, W=2, `12*34=`:

```
CONFIRM    …|B.3.p2|cell.O cell.O cell.O cell.O|B.4.p1|cell.L cell.L cell.L cell.L|eq.tag|rod×4
FILL_A     …|B.3.p2|fa.O.0.3 fa.O.0.3 fa.O.1.3 fa.O.2.3|B.4.p1|fa.L.0.4 fa.L.0.4 fa.L.1.4 fa.L.2.4|…
CSA        …|s.O.0.0 s.O.0.0 s.O.3.0 s.O.6.0|…|s.L.0.0 s.L.3.0 s.L.0.1 s.L.8.0|…
GRID_CARRY …|t.0.c0.h0 t.4.c0.h0 t.0.c0.h1 t.8.c0.h0|…
FINAL      one two asterisk three hid×4 four hid.0 hid.4 hid.0 hid.8 equal res.blank res.4 res.0 res.8   → 12*34=408
```

**Results.**

| Test | Cases | Result |
|---|---|---|
| Exhaustive W=2 | 12,100 | 100% |
| Exhaustive W=3 (every pair of 1–3-digit strings) | 1,232,100 | 100% |
| Random W=4, 8 | 3,213 each | 100% |
| Random W=16 | 813 | 100% |
| hb-shape 14.2.1, W=8 and W=16 | 493 each | 100% |
| CoreText, W=8 and W=16 | 423 and 389 (unmapped-character cases removed) | 100% |

Time: about 0.8 ms per expression at W=8 and about 5 ms at W=16.

**Limits.**
- **HarfBuzz `max_ops`** is the binding limit:
  - Each matched span ≤ 255 is charged its length. FILL_A and CSA match at every cell, so the cost is
    about 8W²·|B| against a budget of 4096·len.
  - At **W=24, 13 of 493** inputs abort (worst case `1*999…9=`). At **W=32, 69 of 173** abort.
  - An abort is `buffer->successful = false`. uharfbuzz raises `MemoryError`, and hb-shape prints a
    half-processed buffer. **No wrong digit was ever produced**: all 82 failures were aborts.
  - Practical W ≲ 22 for arbitrary inputs.
- **What an abort looks like.** Example: `hb-shape --trace` of `0*9…9=` at W=32. The budget runs out *inside* CSA: only 122 of 2048 cells were summed. After an abort HarfBuzz skips forward lookups but still runs Type 8 ones (`05` §1.2).
  - GRID_CARRY (Type 8) matches nothing, because the last row is still `fa.*`.
  - FINAL (forward) is skipped, so the hidden zero-width grid stays and the answer is simply missing.
  - That makes the font **fail closed**. Making FINAL a Type 8 pass so that it survives aborts would be *worse*: it would print digits computed from a half-summed grid. Rule: every pass after the expensive ones that can show digits should be forward, so an abort can only hide the answer, never falsify it.
- **Abort classes** (`05` §1.2): *abort-exact* means only Type 8 passes run after the last point where an abort can happen; *fail-closed* means digits appear only through a forward pass; *unsafe* means a Type 8 pass writes visible digits from a forward pass that was cut short. HarfBuzz checks for an abort on every iteration of a forward pass, so a pass can stop partway through. All fonts here are **fail-closed**: in merged, split, multi-board and the grid, FINAL is forward and is the only pass that makes result digits visible; in compact, the forward FINAL turns COMPUTE's glyphs into digits. Add/sub never came near the budget in any test.
- Spans longer than 255 are not charged (`hb-buffer.hh:499`). So padding rows to ≥ 254 cells would
  dodge the budget, at the price of about 10× more cells and much slower CSA. ANALYSIS, not built.
- `max_len` (256·len) allows about 2W² ≤ 65,536, so W ≤ ~180.
- CoreText's 128× growth cap allows W ≲ 60. Estimate; verified only to 16.

Compared with `05` §6.1 (2 Type 8 passes per multiplier digit, 1,261 glyphs, verified 50×50):
- the grid wins on passes (7 vs 2W+2);
- it loses on expansion (W² hidden glyphs vs linear) and on the max_ops range.

It also gives a *practical* point in the O(1)-pass regime, which `05` §6.2 lists only as "Barrington /
NC¹, impractical". It does not settle `05`'s Conjecture 2, which assumes linear expansion.

---

## 6A. Multi-board: "what if we had two abacus boards?" (VERIFIED)

**Idea.** Split the frame of W rods into B boards of W_b rods (W = B·W_b), as when two sorobans sit
side by side. Board g (1 = least significant) owns operand positions p ∈ [(g−1)·W_b+1, g·W_b] and the
rods of the same columns.
- Because TAG already gives every digit its position, the board is a static property of the glyph.
  No new operand glyphs are needed.
- While the font computes, all operand digits, the operator, `=`, all rods and all rab glyphs are GDEF
  marks.
- A lookup with `UseMarkFilteringSet = board g` therefore sees only board g's glyphs, plus base glyphs
  such as the space between expressions.

**Layout** (B=2, W_b=4, `129+871=`; filtered views underneath):

```
raw:      A.1.p3 A.2.p2 A.9.p1 op B.8.p3 B.7.p2 B.1.p1 =  T  [g2 g2 g2 g2] [g1 g1 g1 g1]
                                                          ▲top rod (rab.op.0.0, no reads)
READ_B_G1 sees (set = B digits p1..p4 + rod.g1):
                               B.8.p3 B.7.p2 B.1.p1          g1 g1 g1 g1
                                 b_2 ◄─────────── 4 ───────────── rod 2       (always W_b back)
READ_A_G1 sees (set = A digits p1..p4 + rb.g1.*):
          A.1.p3 A.2.p2 A.9.p1                               rb rb rb rb
            a_2 ◄─────────────────────── 4 ──────────────────── rod 2       (always W_b back)
```

Both reads are **Type 8**. Its backtrack sees the *unprocessed* input, so the rods to the left of rod c
are still board-g rods inside the filter set, and the distance is the constant W_b. A forward pass would
already have turned them into rab glyphs. Those lie outside the set, so the distance would vary with c.
When a digit is missing, the window runs into the space before the expression (a base glyph, never
filtered) or into the start of the buffer, and the fallback rule supplies 0.

**Passes:**

| Pass | What it does |
|---|---|
| TAG, CONFIRM | as for the single frame |
| RODS | inserts the top rod, then B·W_b board rods, board B first |
| READ_B_G1, READ_A_G1, …, READ_B_GB, READ_A_GB | the per-board reads |
| COMBINE | a ± b, window 1 |
| CARRY | **one** Type 8 ripple across all boards (no window) |
| FINAL | as for the single frame |

That gives **2B + 6** top-level passes. The team-lead's estimate was B + const. Two lookups per board are
needed because a lookup has a single filter set. Within one set, a_c sits W_b + n_g(B) back, where n_g(B)
is the number of B digits present on board g, and that varies. The two operands therefore need different
sets.

**Results** (`prototype-abacus/fea_boards.py`, `build_boards.py`, `bench_boards.py`;
`results/test-*-boards-*.json`):

| Test | Configs | Cases | Result |
|---|---|---|---|
| uharfbuzz (HB 15.0), random | 2×4, 4×2, 2×8, 4×4, 2×16, 4×8, 8×4, 4×16, 2×32 | 3,227 each (2000 valid + 27 invalid + 200 multi + 1000 fuzz) | 100% |
| uharfbuzz, random | 4×25 | 827 | 100% |
| uharfbuzz, random | 4×64, 8×32, 16×16 | 327 each | 100% |
| **exhaustive** | 2×1 (W=2) | 24,200 | 100% |
| **exhaustive** | **3×1 (W=3, every column its own board)** | **2,464,200** | 100% |
| hb-shape 14.2.1 | 2×4, 4×8, 2×32 (1000 valid each), 4×25 (300) | | 100% |
| CoreText | 2×4, 4×8, 2×32 (`--no-unmapped`) | | 100% |

Font size and shaping time (uharfbuzz µs per expression; "1×W" is the single-frame split font):

| W | Config | Passes | Glyphs | Bytes | µs, 1-digit operands | µs, W-digit operands |
|---|---|---|---|---|---|---|
| 64 | 1×64 (single) | 8 | 1,652 | 68,888 | 389 | 539 |
| 64 | 2×32 | 10 | 1,696 | 70,196 | 494 | 652 |
| 64 | 4×16 | 14 | 1,740 | 72,772 | 335 | 515 |
| 64 | 8×8 | 22 | 1,828 | 77,928 | 248 | 439 |
| 100 | 1×100 (single) | 8 | 2,372 | 99,580 | 893 | 1,244 |
| 100 | **4×25** | **14** | 2,460 | 103,464 | 787 | 1,175 |
| 100 | 10×10 | 26 | 2,592 | 111,220 | 511 | 949 |
| 128 | 1×128 (single) | 8 | 2,932 | 123,996 | 1,412 | 1,976 |
| 128 | 4×32 | 14 | 3,020 | 127,880 | 1,272 | 1,895 |
| 128 | 16×8 | 38 | 3,284 | 143,504 | 684 | 1,400 |
| 256 | 1×256 (single) | 8 | 5,492 | 235,612 | 5,330 | 7,521 |
| 256 | 8×32 | 22 | 5,668 | 244,652 | 3,408 | 6,089 |
| 256 | 16×16 | 38 | 5,844 | 257,440 | 2,525 | 5,331 |

**Reading the numbers honestly.**

- **Mark-filtered skipping works exactly as intended** in HarfBuzz 14.2.1, HarfBuzz 15 and CoreText.
  The `hb-shape --trace` of `129+871=` on 2×4 shows board 1's rods reading b and a through 4-glyph
  filtered windows while board 2's rods are untouched.
- **For 100 digits:** 4×25 uses **14 passes**, against 8 for the single frame and 2N+9 = 209
  feature lookups in the baseline `GlyphCalc-N100`. It is **3.6× faster than the baseline** for
  100-digit operands (1.17 ms vs 4.23 ms), but only 6% faster than the single frame.
- **Speed gain is small** (1.1–1.4× for full-width operands, up to 2× for 1-digit operands, with 8–16
  boards). HarfBuzz's skippy iterator still steps over every filtered glyph, so a matching attempt walks
  about W raw glyphs whatever W_b is. Filtering bounds the *logical* context, not the work. Very small
  boards add passes, and each pass costs at least one walk over the buffer.
- **max_ops is unchanged.** The unsafe-to-break span is measured in raw glyphs, and the total charge is
  about 2·W·(raw span), the same as for the single frame.
- **When it matters:**
  - neither HarfBuzz nor CoreText limits backtrack length (§2.1, §2.3, and `02` §0.7 up to 1000);
  - multi-board is therefore **insurance**: it keeps every visible window at W_b + 1 for an engine or
    validator that rejects long contexts (DirectWrite is untested; some font validators flag long
    contexts);
  - against a hypothetical 64-glyph cap: W = B·63 with 2B+6 passes, e.g. 4 boards → 252 digits in 14
    passes.
- **Consistent with `05`'s lower bound.** Σ_ℓ C_ℓ = 2B·W_b = 2W ≥ 0.2·N. Boards trade window length
  for passes along the bound; they do not escape it.

**The multiplication angle** ("one board as scratch, one as accumulator"). ANALYSIS.

- *Scratch board + accumulator board, row by row.* This is the human soroban method: compute
  a·b_j on the scratch board, then add it into the accumulator, shifted by j.
  - b_j sits a variable distance from the accumulator, so each multiplier digit needs its own pass
    pair, giving Θ(W) passes. That is `05` §6.1's two-view multiplier, with boards as the two views.
  - Filtering helps only by keeping each pass's window at about 2W instead of 3W.
- *The 2-D grid of §6.2 already is "W boards"*: one partial-product board per multiplier digit,
  stacked in the text.
  - Mark-filtering its rows so that each board's windows see only itself and the board above would
    need per-row glyph families and per-row passes. Passes would go back to Θ(W).
  - The constant-pass grid works *because* all boards are processed by one forward pass in raster
    order (theory's raster-scan lemma, `05` §6.3).
- *Boards would help the grid's real limit only indirectly.* That limit is HarfBuzz's `max_ops`, which
  charges raw spans. Filtering does not shorten raw spans.
  - What would help is padding rows so that spans exceed 255, which HarfBuzz does not charge.
  - Alternatively, split one big multiplication into B×B board-pair products, each a small grid, then
    add them with the adder above. That costs O(B²) grids, each fitting the budget, plus about 2B+6
    passes to add. CONSTRUCTED, not built.

---

## 7. Other unconventional ideas

**Residue number system. No.**
- Computing a mod m is a one-pass left-to-right automaton (state = residue), and `+`, `−`, `×` act per
  residue with no carries.
- The catch is converting back to decimal. Every decimal output digit depends on *all* residues
  (CRT or mixed-radix conversion), so either a table of size M = Π m_i per output digit, or a
  sequential mixed-radix conversion (Θ(k²) passes for k moduli).
- Our fixed-frame adder already costs a constant 5–8 passes with plain decimal. RNS adds cost without
  removing any. Its one real advantage, carry-free multiplication, is cancelled by the conversion.

**Casting out nines (check digit). Optional, low value.**
- The digit sum mod 9 is a single-pass automaton over each number. Checking that
  (a mod 9) ± (b mod 9) ≡ r (mod 9) and showing a tiny check mark costs 1–2 passes.
- It catches 8/9 of random errors but not transposed digits. Our exhaustive tests already rule out
  logic errors.
- The failure mode that matters in the field is an engine aborting mid-pipeline: the HarfBuzz budget
  or the CoreText 128× cap. In that case the check pass does not run either.
- A better safeguard: draw every internal glyph as a visible "?" box, so an aborted pipeline is
  obvious instead of silently blank. Ours are empty.

**Unary / tally. No.**
- Addition becomes concatenation, but representing a W-digit number needs up to 10^W tally glyphs.
- Per-column unary (d strokes per digit) is just a picture of a digit. Normalising it needs counting,
  which is the carry logic again.

**Slide rule / number line with GPOS. Novelty only, not built.**
- A chain-context positioning lookup can give a marker glyph an x-offset that is the sum of
  per-digit contributions. This is an analog adder whose "answer" is a position on a printed ruler.
- Exact addition this way overflows 16-bit adjustment values past 4 digits.
- A logarithmic version (advance ∝ log10 of the leading-digit pair) gives a 2–3-significant-digit
  slide-rule product.
- It is cute and visual, but it produces no digits to copy, and GSUB already computes exact digits.

**Result drawn as an abacus. Built.**
- `ss01` maps the result digits, and the zero-width leading blanks, to 10 soroban-rod glyphs:
  - one 5-bead and four 1-beads per rod;
  - beads pushed to the beam = active;
  - the frame and beam join across glyphs.
- Because the frame has exactly W+1 rods, the display *is* a W+1-rod abacus. Cost: one Type 1 lookup
  and 11 glyphs.
- The bead glyphs work identically in the multiplication font (2W rods).

---

## 8. Recommendations for the main design

1. **Adopt constant-offset fetching (fixed frame) instead of per-column transport.** Our results agree
   with `05`/`01`. Pick the lowest-glyph version, `05` §4.1 (106 glyphs), for addition. Take from
   this document:
   - the **GDEF-mark trick**: transient marks plus IgnoreMarks; or IgnoreLigatures as in `05`;
   - the **compact subtraction** (one Type 8 core with an all-lower-zero flag, plus a forward
     ten's-complement selection);
   - the **validation pair** TAG/CONFIRM, which leaves invalid input untouched;
   - the `ss01` bead display.
2. **Choose W with the engines in mind:**
   - HarfBuzz has no context limit; cost is about O(W²) per expression, so keep W ≤ 128 for
     interactive text (≤ 2–4 ms per expression);
   - CoreText needs (W + |input|) ≤ 128·|input| for every valid input. W ≤ 507 for add/sub;
   - multiplication grids need W ≲ 22 under HarfBuzz's `max_ops`, or a different layout.
3. **Make aborts visible.** Draw internal glyphs as "?" boxes. Both HarfBuzz (budget) and CoreText
   (growth cap) fail by stopping partway, not by crashing.
4. **Report passes and lookups separately.** feaLib's inline `by` creates many anonymous Type 1
   lookups (26–61 LookupList entries here for 5–8 passes). Use class-to-class chain rules to keep
   subtables under 64 KB, and avoid the fontTools `getCompiledSize_` overflow crash.

---

## 9. Reproduction (files in `prototype-abacus/`)

```sh
python3.12 build_font.py --width 16 --variant compact          # or merged / split
python3.12 test_font.py  --width 16 --variant compact --count 3000 [--backend hb-shape|coretext --no-unmapped]
python3.12 exhaustive_test.py --width 3 --variant compact      # 2,464,200 cases
python3.12 bench.py --widths 8 16 32 64 128 --variant merged
python3.12 build_multiply.py --width 8 && python3.12 test_multiply.py --width 8 [--exhaustive]
python3.12 build_boards.py --boards 4 --board-width 25 && python3.12 test_font.py --width 100 --font build/AbacusBoards-4x25.ttf
python3.12 exhaustive_test.py --width 3 --font build/AbacusBoards-3x1.ttf
python3.12 bench_boards.py --configs 1x64 2x32 4x16 8x8
python3.12 make_demo.py --width 16 --variant compact --multiply-width 8 --screenshot --profile-dir <fresh dir>
```

| File | Content |
|---|---|
| `fea_abacus.py` | add/sub generator (3 variants) |
| `fea_multiply.py` | grid multiplier |
| `fea_boards.py`, `build_boards.py`, `bench_boards.py` | multi-board variant (§6A) |
| `constants.py` | all shared names |
| `results/*.json` | every test and benchmark result quoted above |
| `demo/chrome-W16-compact.png` | browser screenshot |
| `build/*.fea` | generated feature files (readable) |
