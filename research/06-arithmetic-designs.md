# 06: Arithmetic designs beyond the baseline (×, ÷, decimals, signs, chains, framework)

Status: design + empirical validation (HarfBuzz 14.2.1 and CoreText, macOS 14.6), 2026-12-23.
Author track: arithmetic architecture. Builds on `00-baseline-design.md`.

---

## 0. Headline result: the "fixed-stride" layout removes the per-column transport passes

The baseline needs about N+1 transport passes because digit *i* of A and digit *i* of B sit a
*variable* distance apart (the distance depends on |A| and |B|). Pairing has to be done one column per
pass.

**Fix: make the distance constant.** The right-to-left TAG pass already labels every operand digit
with its position from the right, p. So the operand's first digit can be replaced, with one Type 2
multiple substitution, by `(N - p)` invisible zero-width "pad" zeros followed by itself. After this
**PAD** step every operand is exactly N glyphs wide. The same Type 2 lookup inserts the fixed-width
result-slot block after `=`. From then on, every result slot is at a **constant backtrack distance** D
from the operand digit of its own column: D = 2N+3 for A and N+2 for B (addition, N+1 slots).
One chain rule per digit value then reads every column at once:

```
sub aV7 @LAYOUT @LAYOUT ... (D-1 wildcards) ... slot' by sa7;      # 10 such rules = whole COPY pass
```

So **addition is 7 top-level lookups for any N**, not about 2N+8. The steps are TAG, CONFIRM, PAD,
COPY_A, COPY_B, CARRY (one Type 8 pass) and ZEROS. The same trick turns ÷1-digit and ×1-digit into
O(1) lookups, and N×N multiplication into 3N+5 (instead of ≈N²). All four designs were built and
passed every test (section 7):

| validated font | top-level lookups | N tested | random + edge + noise lines | pass | CoreText == HarfBuzz |
|---|---|---|---|---|---|
| `A/d=` → `Q[rR]` / `E` (÷ single digit) | 7 | 5, 8, 20, 50, 120 | 1,018 per N | **100%** | 700/700 lines identical |
| `A+B=` (N-digit + N-digit) | 7 (shared font: 11) | 8, 20, 50 | 600 add + 50 edge + 300 mixed + 600 noise per N | **100%** | 600/600 identical |
| `A*d=` (×1 digit) | 3 more on top of the shared front end | 8, 20, 50 | 600 per N | **100%** | (in the same runs) |
| `A*B=` (N×N, M2) | 3N+5 | 3, 5, 10, 20 | 937 per N | **100%** | 210/210 identical |

Engine assumptions this depends on, all confirmed in HarfBuzz 14.2.1 *and* CoreText:
1. Backtrack sequences can be long. The N=120 divider uses a 123-glyph backtrack. HarfBuzz's
   `HB_MAX_CONTEXT_LENGTH` = 64 caps the *input* sequence only, not backtrack or lookahead.
2. Backtrack in a forward Type 6 lookup sees glyphs already substituted in the same pass.
3. Lookahead in a Type 8 lookup sees glyphs already substituted in the same pass.
4. Type 2 can insert sequences of 120+ glyphs.

Cross-check from the coretext-dwrite track (`02-coretext-directwrite.md` §0, §5):
* Backtrack and lookahead of **1,000 glyphs** fire in both CoreText and HarfBuzz.
* The *input* sequence is capped at **64 glyphs in both engines**, and longer inputs fail silently.
  Rule: long windows always go in backtrack or lookahead, never in the marked input. Every design
  here follows that rule.
* **CoreText growth cap: 128 × input length.** Once the glyph count exceeds 128 × the input length,
  CoreText silently skips every later lookup. What matters is the **peak glyph count of the shortest
  valid expression** (4 characters, so 512 glyphs). The input length counted is that of the whole
  text being shaped, so surrounding text only loosens the limit. A 4-character expression shaped on
  its own is the worst case. Confirmed here:
  * `1/1=` on the ÷1 font at N=250 (peak 503 glyphs) computes in CoreText.
  * At N=260 (peak 524) it stops at `eq1 slot×260`, while HarfBuzz still computes.

  Per-operator ceilings (peak for a 4-character expression must be ≤ 512):

  | operator | peak glyphs | max N |
  |---|---|---|
  | ÷1 | 2N+4 | 254 |
  | ×1 | 2N+5 | 253 |
  | + / − | 3N+4 | 169 |
  | N×N (M2) | 4N+3 | 127 |
  | long division | ≈ (11M+N)+N+4 (scratch registers count too) | M=N gives N ≤ 39 |

  Every recommended configuration (N ≤ 50 for +/÷1, N ≤ 20 for ×) is far below these ceilings. A long
  line of many tiny expressions keeps the same per-expression ratio, so it is no worse. Long division
  at large N would need workarounds: pad in proportion to the input, insert the scratch region
  gradually, or require a minimum expression length.
* Safari turns `calt` off under `font-variant-ligatures: none` or `text-rendering: optimizeSpeed`, so
  register the lookups under `rclt` as well.
* A U+0020 space splits the shaping context, so expressions must not contain spaces.

**DirectWrite is untested**, and no published limit was found either way. If some engine caps
backtrack length at L, there is a fallback: a relay COPY that hops the digit in ceil(D/L) passes
through ×10 "carrying" variants of the traversed glyphs. Its cost sits between the fixed-stride and
baseline numbers.

---

## 1. Model and notation

* A *pass* is one top-level GSUB lookup (one entry in the LookupList applied by the feature). A
  forward Type 6 pass is a left-to-right finite-state transducer whose state is the identity of
  already-processed glyphs. A Type 8 pass is the right-to-left equivalent. Nested lookups (called
  from chain rules) cost no passes.
* N = maximum digits per operand. "Glyphs" = total glyph count of the font. "Rules" = chain rules or
  Type 8 subtables in the hot pass. "Long rule" = a rule whose backtrack runs about N..3N glyphs
  through wildcards.
* Wildcards are **not** `@ANY`. They are `@LAYOUT_<op>`: only glyphs that can occur *inside* a
  validated expression of that operator. A long read therefore cannot run past a separator (space,
  letter) into a neighbouring expression. It also cannot pick up another operator's glyphs. This is
  the isolation mechanism (see §8). The ÷1 test font uses whole-font `@ANY`. That is safe there only
  because its reads never reach outside the expression.
* Information bound: in one pass, the information that crosses a cut is limited to the backtrack
  window's glyph identities (forward) or the lookahead window's (Type 8). Fixed stride does not
  break this bound. It works because each output position needs only O(1) digits *from a fixed
  offset*, so no state has to carry many digits across the cut.

---

## 2. Shared framework

### 2.1 Glyph families (op-agnostic unless noted)

| family | meaning | count |
|---|---|---|
| raw `zero..nine`, `+ - * / = . space` | cmap glyphs, also what reverted chains return to | ~20 |
| `aT{x}_{p}`, `bT{x}_{p}` | TAG output: digit x at position p from the right | 10N per operand |
| `aO{x}`, `bO{x}` | (N+1)-th digit: operand overflow | 10 per operand |
| `aF{x}_{p}`, `bF{x}_{p}` | CONFIRM: first (leftmost) digit, still carrying p for PAD | 10N per operand |
| `aV{x}`, `bV{x}` | CONFIRM: confirmed digit, position no longer needed | 10 per operand |
| `pad`, `padB` | zero-width invisible zero (value 0 for every read) | 2 |
| `opT/opV`, `eqT/eqV`, `eq{op}{d}` | tagged/confirmed operator and equals (÷1/×1: `eq` carries the digit) | ~30 |
| `slot<op>` | empty result slot, **typed by operator** (it gates which back end runs) | 1 per op |
| per-op state glyphs | see each design | varies |
| `bq` | blank (zero-width) leading-zero result digit | 1 |
| `err`, `remsign`, `rd{x}`, `minus_r` | result decorations | ~13 |

Every glyph is a composite (or a zero-width empty glyph) of the visible character it stands for, so
shaping state never changes appearance except where intended.

### 2.2 Stage list

```
                 +-------------------- FRONT END (shared, O(1) passes) --------------------+
 typed text ---> | TAG          Type 8, R->L  guard '=' followed by digit-like; tag '=', B   |
                 |                            digits (pos p), operator, A digits (pos p)   |
                 | CONFIRM      Type 6, L->R  left boundary check; revert chains; first    |
                 |                            digit -> *F_p, rest -> *V; op/eq confirmed   |
                 | [OPSELECT]   Type 6, L->R  only with signed operands: effective op       |
                 | PAD+SLOTS    Type 2        *F_p -> pad^(N-p) *V ; eq -> eq slot<op>^K    |
                 +--------------------------------------------------------------------------+
                        | slot<op> glyph identity routes each expression to ONE back end
   +----------+---------+--------+-------------------------+---------------+--------------------+
   | ADD/SUB  | MUL x 1          | MUL N x N               | DIV / 1-digit | LONG DIV (M digits) |
   | COPY_A   | COPY             | BCAST_j  FETCH_j  MAC_j | COPY          | MULTIPLES x2        |
   | COPY_B   | BCAST            |   ... repeated j=0..N-1 | DIVIDE (L->R) | [SHIFT CMP SEL SUB] |
   | [SIGN]   | CARRY (T8)       | RESOLVE (T8)            | REMAINDER     |   x N               |
   | CARRY(T8)|                  |                         |               |                     |
   +----------+------------------+-------------------------+---------------+--------------------+
                        |
                 +-------------- BACK END (shared) ---------------+
                 | ZEROS/MINUS  Type 6 L->R  blank leading zeros;  |
                 |                           last blank -> '-'     |
                 | DEC-TRIM     Type 8 R->L  trailing fraction 0s  |
                 +-------------------------------------------------+
```

The order of lookups is the LookupList order. Every back-end lookup runs over every expression
on the line in the same pass, and it is a no-op wherever its typed slot glyph is absent (that costs
one coverage miss per glyph). **Total passes = sum over enabled operators, not max.** That is fine
because almost all operators are O(1).

### 2.3 Front-end rule tables (as validated)

TAG (Type 8, subtables in this order; first match wins):

| # | rule (feaLib `rsub`) | purpose |
|---|---|---|
| 1 | `rsub equal' @DIGIT_LIKE by equal;` | guard: `=` followed by a digit, raw *or already tagged* (lookahead is processed!) |
| 2 | `rsub @RAW_DIGIT <op> @RAW_DIGIT equal' by eqT;` | ÷1/×1 form; the +/− form is `rsub @RAW_DIGIT equal' by eqT;` |
| 3 | `rsub @RAW_DIGIT' eqT by @BT_1;` / `rsub @RAW_DIGIT' @BT_p by @BT_{p+1};` | B positions, (N+1)-th → `bO` |
| 4 | `rsub @RAW_DIGIT <op>' @BT_any by opT;` | operator |
| 5 | `rsub @RAW_DIGIT' opT by @AT_1;` ... `@AT_N → @AO` | A positions |

Bug found in testing (fixed): if the guard lists only raw digits, `8/2=9/3=` breaks. Right-to-left
processing has already turned the `9` into `aT9_1`, so the guard misses and the first `=` gets a
result. The guard class must include every tagged digit form.

CONFIRM (forward, rules in order):

| # | rule | effect |
|---|---|---|
| 1 | `sub @AO' by @RAW_DIGIT;` | overflow digit reverts (and the revert then cascades, see 2) |
| 2 | `sub @BAD @ALL_AT' by @RAW;` with `@BAD = [raw digits, aO, . - / = + *, eq*, op*]` | a bad left neighbour reverts. Because backtrack is *processed*, one reverted digit reverts the next: the revert propagates along the whole chain in the same pass |
| 3 | `sub @A_VALID @ALL_AT' by @AV;` | continuation |
| 4 | `sub @ALL_AT' by @AF_p;` | first digit (keeps p for PAD) |
| 5.. | op / B digits / `=`: "preceded by raw → raw, else confirm" | the revert cascades to `=` |

PAD (Type 2): `aF{x}_{p} → pad×(N−p) aV{x}` (10N entries), same for B, `eq<op> → eq<op> slot<op>×K`.

ZEROS (forward): `sub [eq* bq] @R_ZERO' @R_ANY by bq;`. The lookahead "another result glyph follows"
keeps the last digit, so 0 renders as `0`.

Front-end cost: TAG + CONFIRM + PAD = **3 passes (4 with OPSELECT)**. The validated +/×1 font
splits TAG into two lookups, which is a convenience only. glyphs ≈ 20N per padded operand + ~60;
rules ≈ N + 15 (TAG) + ~30 (CONFIRM) + 10N (PAD entries).

---

## 3. Addition and subtraction

### 3.1 ADD, fixed stride (validated)

Layout after PAD (positions inside the expression):

```
 A: 0..N-1 | op: N | B: N+1..2N | '=': 2N+1 | slots q=0..N : 2N+2+q      (slot q = column k=N-q)
 a_k at N-1-k  -> distance slot->a = 2N+3      b_k at 2N-k -> distance slot->b = N+2   (constants)
```

| pass | type | rules | state glyphs |
|---|---|---|---|
| COPY_A | T6 fwd, long (2N+3) | 10 | `sa{x}` 10 |
| COPY_B | T6 fwd, long (N+2) + nested `ADD_y` | 10 rules, 10 nested × 10 | `s{0..18}` 19 |
| CARRY | **one** Type 8 | 4 subtables (19-glyph arrays) | `r{d}_{c}` 20 |
| ZEROS | T6 fwd | 1 | `bq` |

Slot 0 (the overflow column) reads nothing. It becomes `r1_0` or `r0_0` from the carry alone.

### 3.2 SUB and signed results (design)

Use **sign-magnitude, decided before borrowing** instead of the baseline's ten's-complement pass:
1. COPY_A, COPY_B → `d{−9..9}` (19 glyphs).
2. SIGN (T6 forward, most significant first): state ∈ {undecided, A>B, A<B}. The first nonzero
   difference decides, and every later glyph inherits it: `d{v}_{s}`, 19×3 = 57 glyphs, ~60 rules.
   Leading undecided columns have difference 0, so the sign does not matter for them.
3. BORROW (Type 8): compute `A−B` if s = A≥B, else `B−A` (negate the digit difference). Borrow ∈
   {0,1}. The pass also carries the sign leftward into undecided columns. That is 2×2×19 subtables.
4. ZEROS/MINUS: the last blank before the first nonzero digit becomes `−`. Slot 0 of a subtraction is
   always 0, so a blank always exists.

Cost: front end + 5 passes (COPY_A, COPY_B, SIGN, BORROW, ZEROS). Glyphs ≈ 40N + 450.

---

## 4. Multiplication

### 4.1 M×1, multi-digit × single digit (validated)

Layout: `A(N) * d = slots(N+1)`. The distance from slot to `a_k` is N+4.

| pass | type | rules | states |
|---|---|---|---|
| COPY_M | T6 fwd long | 10 | `ma{x}` |
| BCAST | T6 fwd: `eqm{d}` or `sm*_d` to the left ⇒ `sm{x}_{d}` | 20 rules, 10 nested × 11 | 100 |
| CARRY_MUL | one Type 8: carry 0..8 | 9×10 + 10 subtables (10-glyph arrays) | `rm{d}_{c}` 90 |

**3 passes on top of the shared front end.** Glyphs +200.

### 4.2 Design M0: schoolbook with baseline transport (for comparison only)

For each B digit, transport A column by column (N passes), multiply-accumulate into the shifted
slots, then a carry pass. That is ≈ N·(N+2) passes, which is not viable beyond N≈8.

### 4.3 Design M2: fixed-stride schoolbook, carry-save accumulator (validated, §7.4)

Layout: `A(N) * B(N) = P-slots(2N)`, slot q = column k = 2N−1−q.
* Slot q needs `a_{k−j}` in round j. It sits at a **constant distance 3N+2−j** (constant within
  round j).
* Slot q needs `b_j` at distance q+2+j. That distance **varies with q**, so b_j must be
  *broadcast*. This is unavoidable on a 1-D line: if one operand is at a fixed offset from every
  column, the other is at a column-dependent offset.
* Cheapest place to broadcast: the A region (N glyphs, 100 states), not the 2N slots.

Per B digit j (rounds j = 0..N−1), three passes:

| pass | type | rule summary | rules |
|---|---|---|---|
| BCAST_j | Type 8 | `op` whose lookahead at distance N−j is `b=y` → `opb{y}`; A glyph followed by `opb{y}`/`ab*_y` → `ab{a}_{y}` | 10 + 10 |
| FETCH_j | T6 fwd, long (3N+2−j) | slot `P{d}_{c}` with `ab` of product p (36 nonzero distinct products) at that distance → `F{d}_{c}_{p}` (nested `SETP_p`, shared across rounds) | 36 |
| MAC_j | T6 fwd, local | slot (P or F) whose **lookahead** neighbour (still unprocessed, so the *old* carry) has carry c → `P{(d+p+c)%10}_{(d+p+c)//10}` (nested `ADDC_c`, shared) | 11 |

The carry is bounded: d + p + c ≤ 9 + 81 + 9 = 99, so the carry stays in 0..9. Carries ripple only
one column per round (carry-save), so no Type 8 pass is needed inside the loop.

Finish with **RESOLVE** (one Type 8): output `R{digit}_{t}`, where t = c_k + ⌊(d_k + t_{k+1})/10⌋
≤ 10. That is 11 subtables. Then ZEROS. Out-of-range reads (k−j outside 0..N−1) land on op/B glyphs
or outside the expression. They simply don't match, which is the same as adding 0.

Totals: passes = **3N + 5** (incl. front end). Glyphs ≈ 40N + 100 (`ab`) + 10 + 100 (P) +
3,600 (F) + 110 (R) + front-end constants ≈ **40N + 3,990** (measured). Nested lookups: 36 SETP × 100 entries + 11 ADDC ×
3,700 entries (shared). Per-round long rules: 36.
Shaping work (long-rule coverage tests) ≈ 2N slots × 36 rules × 3N positions × N rounds ≈ **216 N³**.

Alternative M2-UT (smaller state): split each product into units (read at distance D_j) and tens (read
at D_j−1) in one rule. Then the carry is ≤ 2, the states are (d, c≤2) = 30 glyphs, and there is no F
family. The price is 270 long rules per round instead of 36+11. Use it if the glyph budget matters
more than shaping time.

### 4.4 Design M3: "digit-serial convolution"

Column k = Σ_{i+j=k} a_i·b_j. On a line, one pass can add only **one term per column**, and the
terms added in the same pass form a diagonal (fixed j or fixed i), which is exactly schoolbook. A
"sum the whole column in one pass" rule would have to enumerate 10^(2N) contexts. So convolution
reduces to M2, and there is no separate cheaper design. Counter-flow systolic tricks (shift B one
cell per pass with a cheap Type 8 delay transducer) give i+j = const + 2t, not k, so they don't help.

### 4.5 Multiplication cost table

| design | formula | N=5 | N=10 | N=20 | N=50 |
|---|---|---|---|---|---|
| M×1 passes (incl. front end) | 7 | 7 | 7 | 7 | 7 |
| M×1 glyphs | 40N+350 (shared font with +) | 550 | 750 | 1,150 | 2,350 |
| M0 passes | ≈ N(N+2)+6 | 41 | 126 | 446 | 2,606 |
| **M2 passes** | 3N+5 | 20 | 35 | 65 | 155 |
| M2 glyphs (measured fit) | ≈ 40N+3,990 | 4,186 | 4,386 | 4,786 | ≈5,990 |
| M2 subtables (measured fit) | ≈ 69N + 80 | 425 | 770 | 1,460 | ≈3,530 |
| M2 long-rule bytes | ≈ 36·(6N+24)·N | 9.4 KB | 30 KB | 104 KB | 583 KB |
| M2 shaping work (coverage tests) | ≈ 216N³ | 27k | 216k | 1.7M | 27M |
| M2 measured net time, one max-length product | — | <1 ms | ≈4–7 ms | ≈23 ms | ≈200–360 ms (extrapolated) |

---

## 5. Division

### 5.1 ÷ single digit (validated, 7 passes for any N)

Single-digit division is a left-to-right remainder transducer, r ∈ [0, d). The only real problem is
putting each quotient digit *after* `=`. Fixed stride solves it: slot i is exactly N+3 glyphs after
`a_i`.

Layout: `A(N) / d = slots(N)`.

| pass | type | rules | notes |
|---|---|---|---|
| TAG | T8 | N + 5 | `/` only if exactly one divisor digit |
| CONFIRM | T6 | ~16 + 10 | `dV{x} eqT' → eq{x}` (eq carries d; `eq0` = error) |
| PAD | T2 | 10N + 10 | `eq{d} → eq{d} slot×N`; `eq0 → eq0 err` (renders `E`) |
| COPY | T6, backtrack N+3 | 10 | `sub aV7 @ANY×(N+2) slot' by sa7;` |
| DIVIDE | T6 fwd | **54 rules**, 45 nested lookups × 10 | `sub eq{d} @SA' lookup DIV_d_0;` `sub @Q_{d}_{r} @SA' lookup DIV_d_r;`, where `DIV_d_r: sa{x} → q{d}_{(10r+x)%d}_{(10r+x)//d}` |
| REMAINDER | T6 + T2 | 2 rules, 360-entry T2 | `ignore sub @Q' @Q; sub @Q' lookup REM_INSERT;` inserts `r` + digit when r ≠ 0 |
| ZEROS | T6 | 1 | `sub [eq1..eq9 bq] @QZERO' @Q by bq;` |

State glyph `q{d}_{r}_{q}`: 9 divisors × r<d × 10 = 450. Measured: **glyphs = 20N + 545**, lookups
= 75 (7 top-level + 46 nested + 22 feaLib-generated single substitutions). GSUB bytes are in the
table in §7.1.

Decimal quotient (`7/2=3.5`, `1/3=0.333333`): append K fraction slots after a `.` glyph. The fraction
slots simply continue the DIVIDE transducer with a_i = 0. Rule count is unchanged, glyphs +2, passes
unchanged. This is the cheapest decimal feature of all.

### 5.2 ÷ up to 2-digit divisor, single-pass transducer (design D2a)

Generalise the state to (B, r) for B ≤ 99. The remainder transducer is still one pass. But the states
number Σ_{B=1..99} B = 4,950 (`q` emitted separately by a second local pass that reads
`(state_prev, a)`), and the rules are ≈ 49,500 per pass. That is O(1) passes but heavy (about
5k glyphs, about 1 MB GSUB). For 3+ digits it is infeasible (≈ 500k states).

### 5.3 Long division, M-digit divisor (design D2b)

Fixed stride also applies to an invisible zero-width **scratch region** inserted by PAD after the
quotient slots. It holds:
* W, the working remainder (M+1 digits)
* nine multiple registers X_m = m·B (M+1 digits each)

Every region has a fixed position, so every cross-region read is a constant distance (constant per
round where it depends on i).

| step | passes | rules | notes |
|---|---|---|---|
| MULTIPLES | 2 (once) | 90 long + 81 T8 subtables | all nine ×1 products in parallel (M×1 per register) |
| per quotient digit i: SHIFT_i | 1 | 20 | W ← 10W + a_i (forward pass reads the unprocessed right neighbour; last W digit reads a_i at a fixed distance) |
| CMP_i | 1 | ≈ 270 long | lexicographic X_m vs W for all m at once (L→R state eq/lt/gt) |
| SEL_i | 1 | ≈ 20 | q = max{m : X_m ≤ W}; write q into quotient slot i; broadcast q along W |
| SUB_i | 1 (T8) | ≈ 180 long | W ← W − X_q with borrow |
| final | 2 | — | show W as `r…`, blank zeros |

Passes = **4N + 7**; glyphs ≈ 40N + 9·120 (registers × states) + 200 (W) + 300 ≈ 40N + 1,600.

### 5.4 Division cost table

| design | passes | N=5 | N=10 | N=20 | N=50 | glyphs N=20 |
|---|---|---|---|---|---|---|
| **÷1 (validated)** | 7 | 7 | 7 | 7 | 7 | 945 |
| ÷1 with baseline transport | ≈ 2N+6 | 16 | 26 | 46 | 106 | ≈1,600 |
| ÷≤99 (D2a) | 8 | 8 | 8 | 8 | 8 | ≈ 5,500 |
| long division (D2b, M=N) | 4N+7 | 27 | 47 | 87 | 207 | ≈ 2,400 |

---

## 6. Other features, ranked by cost

| feature | design | added passes | added glyphs | verdict |
|---|---|---|---|---|
| **Fixed-point decimals** `1.5+2.25=` | TAG gives integer-part positions (right-to-left from `.`). CONFIRM gives fraction positions (left-to-right). PAD pads the integer part on the left to N_I and the fraction on the right to N_F (Type 2 on the last fraction digit). The points then align at a constant distance, so COPY is unchanged. DEC-TRIM (T8) blanks trailing fraction zeros and a bare `.` | +1 | ≈ +20·N_F | **cheap** |
| Decimals for × | the product has 2N_F fraction digits at a fixed position | +0 | +few | cheap |
| Decimals for ÷1 | continue the remainder transducer into K fraction slots | +0 | +2 | cheapest |
| **Negative first operand** `-5+3=` | TAG/CONFIRM tag a leading `-` (preceded by a non-digit) as a sign. OPSELECT (T6) computes the effective op from (sign, op) (+,+→add; +,−→sub; −,+→sub swapped; −,−→add negative), retypes `=`, and PAD inserts that op's slots | +1 (+SUB's 2) | ≈ +40 | cheap |
| Negative B (`5*-3=`) | allow `-` right after the operator; same OPSELECT table | +0 | +10 | cheap |
| **Chained + / −** `1+2+3=` | Pad *every* operand to N. COPY_j for operand j counted from the right: distance j(N+1)+… is a constant per j. Operands carry an ordinal tag so a short chain never reads past its first operand (with `@LAYOUT` wildcards it can't escape the expression anyway). The column sum ranges over [−9(K−1), 9K], with carry/borrow range ±K, then one SIGN + one T8 | K_max + 3 | ≈ 20·K·N | moderate (linear in K_max) |
| **Precedence, products of ×1 terms** `2+3*4=` | each `×`/`÷1` term gets its own padded result region (Type 2 at the term's end). ×1/÷1 back ends run on all terms in parallel, then the additive chain reads term results at fixed distances | 3 + (K_max+3) | ≈ +500 | moderate |
| Precedence, general (`12*34+5*67=`) | as above but M2 per term (terms in parallel) | 3N + K_max + 6 | ≈ +5k | expensive |
| **Parentheses, depth ≤ D** | DEPTH (T6 forward bounded counter: tag glyphs × D). Evaluate the innermost level first. Each level's result region is padded to N, so it *is* an operand for the next level. Stages repeat D times | D × (per-level cost) | × D tags | expensive. Research / v3 |

---

## 7. Empirical validation

All code is in `/private/tmp/claude-501/s/953631655332/scratchpad/arith-design/` (scratch; nothing
was added to the project except this document). Tooling: python3.12 + fontTools 4.53.1 (feaLib),
`hb-shape` 14.2.1, CoreText via the coretext-dwrite track's `ctshape`.

* `build_divider.py` / `test_divider.py`: ÷1 font and differential tester.
* `build_addmul.py` / `test_addmul.py`: + and ×1 in one font. Built by a Sonnet sub-agent from the
  spec in §3.1/§4.1, then re-run independently.
* `build_mulnn.py` / `test_mulnn.py`: M2 (§7.4).
* `measure_fonts.py`: table sizes and stress timing. `compare_coretext.py`: HarfBuzz vs CoreText.

How the testers work: one `hb-shape --text-file` process per suite. Output glyph names are mapped to
displayed text (pads and blanks map to empty strings) and compared character-for-character against a
Python oracle. The oracle uses Python big-int arithmetic and a regex that states the input policy:

`(?<![0-9.\-+*/=])([0-9]{1,N})<op>([0-9]{…})=(?![0-9])`

That is, an expression is not preceded by a digit or `.`, `-`, an operator or `=`, and is not
followed by a digit. Anything else must render untouched.

### 7.1 ÷ single digit

| N | lines (500 random valid incl. d=0, 18 edge, 500 noise) | pass | glyphs | lookups | subtables | GSUB bytes | backtrack length |
|---|---|---|---|---|---|---|---|
| 5 | 1,018 | 100% | 645 | 75 | 112 | 10,688 | 8 |
| 8 | 1,018 | 100% | 705 | 75 | 115 | 12,116 | 11 |
| 20 | 1,018 | 100% | 945 | 75 | 127 | 19,628 | 23 |
| 50 | 1,018 | 100% | 1,545 | 75 | 157 | 51,008 | 53 |
| 120 | 1,018 | 100% | 2,945 | 75 | 229 | 194,844 | 123 |

More data points: N = 40, 58–64, 80 each passed 418/418. That covers backtracks of 61–67, which
straddle the 64 constant. CoreText vs HarfBuzz gave identical glyph streams on 300 lines (N=8),
300 (N=50) and 100 (N=120).

Edge cases covered: `12/34=`, `8/2=4`, `1.5/2=`, `/3=`, `7/=`, `7/3`, `-7/3=` (untouched: `-` is a bad
predecessor until signed operands exist), `0/5=`, `0000/3=`, `3/7=` (→ `0r3`), `9/1=`, max-length
and (N+1)-length dividends, two expressions per line, `8/2=9/3=` (both untouched).

Two bugs found and fixed during validation:
1. The `=` guard has to match *tagged* digits.
2. The CONFIRM bad-predecessor class has to include `- / =`.

### 7.2 + and ×1 (Sonnet sub-agent build, re-run by me with seed 4242)

| N | add | mul×1 | edge | mixed lines | noise | glyphs | lookups | subtables | GSUB bytes |
|---|---|---|---|---|---|---|---|---|---|
| 8 | 600/600 | 600/600 | 50/50 | 300/300 | 600/600 | 670 | 63 | 260 | 15,372 |
| 20 | 600/600 | 600/600 | 50/50 | 300/300 | 600/600 | 1,150 | 63 | 296 | 30,732 |
| 50 | 600/600 | 600/600 | 50/50 | 300/300 | 600/600 | 2,350 | 63 | 386 | 94,340 |

CoreText == HarfBuzz on 300/300 lines each for N=20 and N=50.

### 7.3 Performance and buffer-growth stress (HarfBuzz, wall time including ~10–15 ms process start)

| font | line | input chars → glyphs | time |
|---|---|---|---|
| addmul20 | 1 × (20-digit + 1) | 23 → 63 | 9.7 ms |
| addmul20 | 1,000 expressions | 23,999 → 63,999 | 183 ms |
| addmul50 | 1,000 × (50-digit + 1) | 53,999 → 153,999 | 916 ms (≈0.9 ms per expression) |
| addmul50 | 2,000 × `1+1=` | 9,999 → 307,999 (×30.8) | 337 ms, all correct |
| div120 | 1,000 × `1/1=` | 4,999 → 243,999 (×48.8) | all correct |

The expansion ratio reached 48.8× with no truncation. So HarfBuzz 14.2.1's buffer `max_len` / `max_ops`
limits were not hit at these sizes. Glyph growth is about 2N per expression, so a very large N with
many tiny expressions per paragraph is the theoretical risk (hb-semantics track owns those limits).

### 7.4 M2 (N×N multiplication)

Built by the Sonnet sub-agent from the §4.3 spec (`build_mulnn.py`, `test_mulnn.py`). I re-ran
it independently in a separate folder with new seeds. Before that, the pass semantics (carry-save MAC
reading the *old* right-neighbour carry, then RESOLVE) were checked in pure Python
(`simulate_m2.py`). That run gave 2,000/2,000 products correct for each N ∈ {1, 2, 5, 10, 20, 50},
and the asserted bounds held: MAC total ≤ 99, RESOLVE transfer ≤ 10.

| N | valid (random lengths, leading zeros, all-9s) | edge | mixed lines | noise | glyphs | lookups (top-level 3N+5) | subtables | GSUB bytes | net shaping time, one max-length N×N | CoreText == HarfBuzz |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 400/400 | 37/37 | 100/100 | 400/400 | 4,106 | 64 (14) | 287 | 90,194 | ≈1 ms | — |
| 5 | 400/400 | 37/37 | 100/100 | 400/400 | 4,186 | 70 (20) | 425 | 97,254 | <1 ms | — |
| 10 | 400/400 | 37/37 | 100/100 | 400/400 | 4,386 | 85 (35) | 770 | 126,044 | ≈4–7 ms | 150/150 |
| 20 | 400/400 | 37/37 | 100/100 | 400/400 | 4,786 | 115 (65) | 1,460 | 209,796 | ≈23 ms | 60/60 |

Net time = median hb-shape wall time minus the same font shaping `x` (font load included in both).
Twenty 20×20 products in one line take ≈465 ms net. Going from N=10 to N=20 costs ≈5× (the N³ model
predicts 8×), so **M2 is interactive up to N≈20 and should not be shipped at N=50 as is**. Cap × at N≈20, or cut the long-rule
count per round first. Measured fits: glyphs ≈ 40N + 3,990; subtables ≈ 69N + 80; GSUB bytes
≈ 96 KB + long-rule bytes (≈ 36·(6N+24)·N), giving ≈ 680 KB extrapolated at N=50.

---

## 8. Error and edge-case policy (implemented in the validated fonts)

| case | behaviour | mechanism |
|---|---|---|
| division by zero | `5/0=E` | CONFIRM produces `eq0`; PAD maps `eq0 → eq0 err`; no slots, so no back end fires |
| operand longer than N | untouched (raw) | TAG emits `aO`/`bO`; CONFIRM reverts it, and the revert cascades left-to-right through `=` |
| optional overflow marker | `…=` rendered as `=⚠` | give the cascade a distinct "reverted-by-overflow" raw-lookalike family (+10 glyphs); `=` preceded by it → `eq_ovf` + inserted marker. Not built; +1 rule group |
| result overflow | impossible by construction | slots are sized to the maximum result (N+1 for +/−, 2N for ×, N for ÷) |
| malformed (`12/34=`, `/3=`, `7/=`, `1.5/2=` before decimals exist) | untouched | TAG pattern fails, or CONFIRM reverts |
| `=` followed by a digit | untouched (user is still typing, or the result is already written) | TAG guard rule 1 (must include tagged digits) |
| multiple expressions per line | each computed independently | separators are not in `@LAYOUT_*`, so long reads cannot cross them |
| expression immediately after another (`1+1=2+2=`) | both untouched | the first `=` is guarded; the second chain has a bad predecessor (`=`) |
| leading zeros in operands | shown as typed; the result is normalised (`0007/2=3r1`) | pads and typed zeros both read as 0; ZEROS blanks result zeros |
| zero result | `0` | ZEROS lookahead keeps the final digit |

---

## 9. Recommended roadmap

| version | scope | passes (top-level) | glyphs @N=20 | status |
|---|---|---|---|---|
| **v1** | + (and −), ×1-digit, ÷1-digit with remainder or K decimals, `E` for ÷0, untouched malformed input, N = 20 (any N ≤ 120 tested) | 3 front + 3 (+) + 4 (−) + 3 (×1) + 3 (÷1) + 1 (zeros) ≈ **17** | ≈ 1,800 | +, ×1, ÷1 validated at 100% in HarfBuzz and CoreText; − is a small extension (§3.2) |
| **v2** | N×N multiplication (M2), fixed-point decimals for + − ×, a negative first operand, chained +/− (K ≤ 4) | + (3N+1) + 1 + 1 + 7 ≈ **87 at N=20** | ≈ 7,500 | M2 validated at 100% for N=3/5/10/20 (≈23 ms per 20×20 product); the rest is design |
| **v3** | long division (D2b), precedence with ×/÷ terms, parentheses with depth ≤ 2 | + 4N+7 + term stages; × depth | ≈ 10–15k | design only; highest risk is pass count and shaping time at N=20 |

Keep N per operator independent: e.g. N=50 for +, N=20 for ×. Fixed-stride costs grow only in
backtrack length (+) or linearly in passes (×, long ÷).
